# -*- coding: utf-8 -*-
"""Ciclo de vida do app instalado (P38): encerrar de verdade e instancia unica sem "trava presa".

Antes: "Sair" so pedia ao servidor para parar e fechar a janela; qualquer coisa que
travasse no caminho (loop Cocoa, thread do uvicorn, processo `claude` filho) deixava o
processo vivo. No Mac, o Cmd+Q ainda era engolido pelo "fechar so esconde" da janela.

Aqui ficam as pecas que nao dependem de GUI e tem teste:
  - shutdown_all(): para o servidor, mata TODOS os processos filhos e, passado o prazo
    (5 s), sai na marra com os._exit - a janela/bandeja nunca seguram o encerramento;
  - lock de instancia unica (orbita_instance.json: pid, porta, exe): trava orfa
    (processo morto, ou vivo mas sem responder em /api/ping) e' assumida;
  - Windows: Job Object com KILL_ON_JOB_CLOSE - se o Orbita morrer (ate por "Finalizar
    tarefa"), o sistema derruba os filhos junto.
"""
import json
import logging
import os
import subprocess
import sys
import threading
import time
import urllib.request

from cw.nowindow import NOWIN

log = logging.getLogger("orbita.lifecycle")

LOCK_FILE = "orbita_instance.json"
QUIT_DEADLINE = 5.0          # segundos ate o encerramento forcado

_shutdown_lock = threading.Lock()
_shutdown_started = False

# PIDs que o encerramento NAO pode matar (e nem os filhos deles): o auxiliar da atualizacao
# (P48). Ele e' filho do Orbita, e o `kill_children` do P38 o matava junto com o app antes
# de instalar - o "Fechando o Orbita" que nunca terminava (rc10-rc12).
_protected_pids = set()


def protect_pid(pid) -> None:
    """Marca `pid` como imune ao kill_children()/shutdown_all()."""
    try:
        _protected_pids.add(int(pid))
    except (TypeError, ValueError):
        pass


# ── processos ────────────────────────────────────────────────────────────────

def _process_table():
    """{pid: ppid} de todos os processos (sem psutil)."""
    table = {}
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PE(ctypes.Structure):
                _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                            ("th32ProcessID", wintypes.DWORD),
                            ("th32DefaultHeapID", ctypes.c_size_t),
                            ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                            ("th32ParentProcessID", wintypes.DWORD),
                            ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                            ("szExeFile", ctypes.c_wchar * 260)]
            k32 = ctypes.windll.kernel32
            k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
            snap = k32.CreateToolhelp32Snapshot(0x2, 0)
            pe = PE()
            pe.dwSize = ctypes.sizeof(PE)
            ok = k32.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                table[int(pe.th32ProcessID)] = int(pe.th32ParentProcessID)
                ok = k32.Process32NextW(snap, ctypes.byref(pe))
            k32.CloseHandle(snap)
        else:
            out = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True,
                                 text=True, timeout=5, **NOWIN).stdout
            for line in out.splitlines():
                a = line.split()
                if len(a) == 2 and a[0].isdigit() and a[1].isdigit():
                    table[int(a[0])] = int(a[1])
    except Exception:
        log.exception("lifecycle: nao leu a tabela de processos")
    return table


def descendants(pid=None, table=None):
    """PIDs de todos os descendentes de `pid` (padrao: este processo)."""
    pid = pid or os.getpid()
    table = _process_table() if table is None else table
    kids = {}
    for p, pp in table.items():
        kids.setdefault(pp, []).append(p)
    out, todo = [], [pid]
    while todo:
        cur = todo.pop()
        for c in kids.get(cur, []):
            if c in _protected_pids:          # nem ele nem a descendencia dele
                continue
            if c != pid and c not in out:
                out.append(c)
                todo.append(c)
    return out


def pid_alive(pid) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            k32 = ctypes.windll.kernel32
            h = k32.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return False
            code = ctypes.c_ulong()
            k32.GetExitCodeProcess(h, ctypes.byref(code))
            k32.CloseHandle(h)
            return code.value == 259                      # STILL_ACTIVE
        except Exception:
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def kill_pids(pids, force=False) -> None:
    for pid in pids:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True,
                               timeout=5, **NOWIN)
            else:
                import signal
                os.kill(pid, signal.SIGKILL if force else signal.SIGTERM)
        except Exception:
            pass


def kill_children(grace: float = 1.5) -> list:
    """Encerra todos os descendentes (claude, terminais, node...). Devolve os PIDs tentados."""
    pids = descendants()
    if not pids:
        return []
    kill_pids(pids, force=(os.name == "nt"))
    if os.name != "nt":
        end = time.time() + grace
        while time.time() < end and any(pid_alive(p) for p in pids):
            time.sleep(0.1)
        kill_pids([p for p in pids if pid_alive(p)], force=True)
    return pids


_job_handle = None


def bind_children_to_job() -> bool:
    """Windows: coloca este processo num Job Object que mata os filhos quando ele morre."""
    global _job_handle
    if os.name != "nt" or _job_handle is not None:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        # sem argtypes o handle de 64 bits estourava ("int too long to convert") e o Job
        # Object NUNCA era criado - o aviso "Job Object nao configurado" do orbita.log.
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k32.GetCurrentProcess.restype = wintypes.HANDLE

        class BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                        ("SchedulingClass", wintypes.DWORD)]

        class IOC(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in
                        ("a", "b", "c", "d", "e", "f")]

        class EXT(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", BASIC), ("IoInfo", IOC),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return False
        info = EXT()
        # KILL_ON_JOB_CLOSE | BREAKAWAY_OK (o auxiliar da atualizacao precisa sair do Job)
        info.BasicLimitInformation.LimitFlags = 0x2000 | 0x0800
        if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            return False
        if not k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()):
            return False      # ja esta em outro job (ex.: terminal) sem aninhamento: segue sem
        _job_handle = job
        return True
    except Exception:
        log.exception("lifecycle: Job Object nao configurado")
        return False


# ── encerramento ─────────────────────────────────────────────────────────────

_pre_exit = []


def register_pre_exit(fn) -> None:
    """P1.3: gravações que agora rodam em thread (rascunhos, fila, abas) precisam terminar antes do os._exit."""
    _pre_exit.append(fn)


def run_pre_exit() -> None:
    for fn in list(_pre_exit):
        try:
            fn()
        except Exception:
            log.exception("lifecycle: gravação final falhou")


def hard_exit(code: int = 0) -> None:
    run_pre_exit()
    try:
        logging.shutdown()
    except Exception:
        pass
    os._exit(code)


def arm_watchdog(deadline: float = QUIT_DEADLINE) -> None:
    """Passado o prazo, sai na marra - nada (Cocoa, thread, filho) segura o encerramento."""
    def _w():
        time.sleep(deadline)
        log.warning("lifecycle: encerramento passou de %.0fs - saindo na forca", deadline)
        try:
            release_lock()
            kill_children(grace=0.2)
        finally:
            hard_exit(0)
    threading.Thread(target=_w, name="orbita-quit-watchdog", daemon=True).start()


def shutdown_all(stop_server=None, exit_process: bool = True, deadline: float = QUIT_DEADLINE) -> None:
    """Encerra servidor + processos filhos + trava, com fallback forcado em `deadline` s.
    Idempotente. Com exit_process=True termina o processo ao final."""
    global _shutdown_started
    with _shutdown_lock:
        first = not _shutdown_started
        _shutdown_started = True
    if not first:
        return
    arm_watchdog(deadline)

    def _run():
        try:
            if stop_server is not None:
                t = threading.Thread(target=stop_server, name="orbita-stop-server", daemon=True)
                t.start()
                t.join(timeout=max(1.0, deadline - 2.0))
        except Exception:
            log.exception("lifecycle: parar servidor")
        try:
            kill_children()
        except Exception:
            log.exception("lifecycle: matar filhos")
        release_lock()
        release_instance_mutex()
        if exit_process:
            hard_exit(0)
    threading.Thread(target=_run, name="orbita-shutdown", daemon=True).start()


def reset_for_tests() -> None:
    global _shutdown_started
    _shutdown_started = False


# ── instancia unica ──────────────────────────────────────────────────────────

def _lock_path(data_dir: str) -> str:
    return os.path.join(data_dir, LOCK_FILE)


def read_lock(data_dir: str) -> dict:
    try:
        with open(_lock_path(data_dir), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


_my_lock_dir = None


def write_lock(data_dir: str, port: int, public: int = None) -> None:
    global _my_lock_dir
    try:
        tmp = _lock_path(data_dir) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "port": port, "public": public or port, "started": time.time(),
                       "exe": os.path.basename(sys.executable).lower()}, f)
        os.replace(tmp, _lock_path(data_dir))
        _my_lock_dir = data_dir
    except Exception:
        log.exception("lifecycle: nao gravou a trava de instancia")


def locked_port(data_dir: str, public: int) -> int:
    """Porta local do Orbita que atende a porta publica `public` (diferem quando
    outro programa ocupava o 127.0.0.1 - ver cw/porta.py)."""
    lk = read_lock(data_dir)
    if lk.get("public") == public and isinstance(lk.get("port"), int):
        return lk["port"]
    return public


def release_lock() -> None:
    d = _my_lock_dir
    if not d:
        return
    try:
        cur = read_lock(d)
        if cur.get("pid") == os.getpid():
            os.remove(_lock_path(d))
    except Exception:
        pass


def ping(port: int, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _is_orbita_process(pid: int, exe_name: str) -> bool:
    """Confere se o PID ainda e' um processo do mesmo executavel gravado na trava (PID reaproveitado)."""
    if not exe_name:
        return False
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                                 capture_output=True, text=True, timeout=5, **NOWIN).stdout.lower()
        else:
            out = subprocess.run(["ps", "-p", str(pid), "-o", "comm="], capture_output=True,
                                 text=True, timeout=5, **NOWIN).stdout.lower()
        base = exe_name.lower().rsplit(".", 1)[0]
        return base in out
    except Exception:
        return False


def evaluate_lock(data_dir: str, ping_fn=ping, alive_fn=pid_alive) -> str:
    """Estado da trava: 'none' (sem trava), 'live' (dono vivo e respondendo), 'orphan_dead'
    (dono nao existe mais) ou 'orphan_hung' (dono vivo, porta sem resposta ao /api/ping)."""
    lk = read_lock(data_dir)
    if not lk:
        return "none"
    pid, port = lk.get("pid"), lk.get("port")
    if pid == os.getpid():
        return "none"
    if not alive_fn(pid):
        return "orphan_dead"
    if isinstance(port, int) and ping_fn(port):
        return "live"
    return "orphan_hung"


def take_over_orphan(data_dir: str, state: str) -> None:
    """Limpa a trava orfa; se o dono esta vivo mas travado, encerra ele (so se for mesmo o Orbita)."""
    lk = read_lock(data_dir)
    if state == "orphan_hung" and lk:
        pid = lk.get("pid")
        if isinstance(pid, int) and _is_orbita_process(pid, lk.get("exe", "")):
            log.warning("lifecycle: instancia anterior (PID %s) nao responde - encerrando", pid)
            kill_pids(descendants(pid), force=True)
            kill_pids([pid], force=True)
            time.sleep(0.5)
    try:
        os.remove(_lock_path(data_dir))
    except OSError:
        pass


def free_port_posix(port: int) -> list:
    """macOS/Linux: se a porta esta ocupada por algo que NAO responde ao /api/ping, encerra o dono."""
    if os.name == "nt" or ping(port, 1.5):
        return []
    try:
        out = subprocess.run(["lsof", "-ti", f"tcp:{port}", "-sTCP:LISTEN"], capture_output=True,
                             text=True, timeout=5, **NOWIN).stdout
    except Exception:
        return []
    pids = [int(x) for x in out.split() if x.isdigit() and int(x) != os.getpid()]
    if pids:
        log.warning("lifecycle: porta %s presa por %s sem responder - encerrando", port, pids)
        kill_pids(pids, force=True)
        time.sleep(0.8)
    return pids


# ── exclusao atomica por perfil (P10.1.18) ───────────────────────────────────
# O par evaluate_lock + write_lock tem janela de corrida: duas inicializacoes simultaneas veem "none" e sobem dois
# backends. Um mutex nomeado do Windows (namespace da sessao do usuario) e' atomico e e' liberado pelo SO se o
# processo morrer de qualquer jeito - sem trava presa. O nome deriva da pasta de dados: perfil de teste = outro mutex.

_instance_mutex = None


def mutex_name(data_dir: str) -> str:
    import hashlib
    norm = os.path.normcase(os.path.abspath(data_dir))
    return "Local\\OrbitaInstance-" + hashlib.sha1(norm.encode("utf-8")).hexdigest()[:16]


def acquire_instance_mutex(data_dir: str) -> bool:
    """True = este processo e' o dono (ou a plataforma nao tem mutex: a trava em arquivo continua valendo)."""
    global _instance_mutex
    if os.name != "nt":
        return True
    if _instance_mutex is not None:
        return True
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        h = k32.CreateMutexW(None, False, mutex_name(data_dir))
        err = ctypes.get_last_error()
        if not h:
            log.warning("lifecycle: mutex de instancia indisponivel (erro %s) - segue so com a trava em arquivo", err)
            return True
        if err == 183:                      # ERROR_ALREADY_EXISTS: outro processo e' o dono
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            k32.CloseHandle(h)
            return False
        _instance_mutex = h
        return True
    except Exception:
        log.exception("lifecycle: mutex de instancia falhou - segue so com a trava em arquivo")
        return True


def release_instance_mutex() -> None:
    global _instance_mutex
    h, _instance_mutex = _instance_mutex, None
    if h and os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32")
            k.CloseHandle.argtypes = [wintypes.HANDLE]
            k.CloseHandle(h)
        except Exception:
            pass
