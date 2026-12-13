# -*- coding: utf-8 -*-
"""Órbita P1.2 — execuções travadas, cancelamento confiável e encerramento forçado SEGURO.

Peças puras/testáveis (sem depender do servidor):

  * CancelOps      — UMA operação de cancelamento por aba, com prazos explícitos e estados claros
                     (cancelamento SOLICITADO não é cancelamento CONCLUÍDO). Cliques repetidos reutilizam a operação.
  * classify()     — saúde da execução: ativa / longa legítima / possivelmente travada / processo encerrado / desconhecida.
                     Só SUGERE; nunca encerra nada sozinho (uma suíte de testes longa não é uma execução travada).
  * Ownership      — prova de posse de processos: só é encerrado o que (a) descende do CLI desta aba AGORA, ou (b) foi
                     registrado como descendente dela com o mesmo "token de início" (contra reuso de PID). Nunca por nome
                     (claude/bash/node/python), nunca o próprio Órbita, seus ancestrais, processos protegidos ou de outra aba.
  * force_kill()   — encerra só os comprovados, folhas primeiro, e VERIFICA que morreram.
"""
import os
import subprocess
import sys
import time

from cw import lifecycle as _lc
from cw.nowindow import NOWIN

# ── cancelamento ─────────────────────────────────────────────────────────────
REQUESTED, INTERRUPTING, WAITING = "requested", "interrupting", "waiting"
UNANSWERED, FORCE_AVAILABLE = "unanswered", "force_available"
CANCELLED, UNKNOWN = "cancelled", "unknown"
CANCEL_TERMINAL = (CANCELLED, UNKNOWN)
CANCEL_LABEL = {
    REQUESTED: "Cancelamento solicitado",
    INTERRUPTING: "Solicitando interrupção ao agente",
    WAITING: "Aguardando encerramento",
    UNANSWERED: "Interrupção não respondida",
    FORCE_AVAILABLE: "Encerramento forçado disponível",
    CANCELLED: "Execução cancelada",
    UNKNOWN: "Cancelada — resultado desconhecido",
}
INTERRUPT_TIMEOUT = 8.0      # prazo para o SDK aceitar o pedido de interrupção
WAIT_GRACE = 20.0            # depois do pedido, prazo para a execução realmente terminar


class CancelOps:
    """Uma operação por aba. `request()` é idempotente enquanto a operação não terminou."""

    def __init__(self, clock=time.time, interrupt_timeout=INTERRUPT_TIMEOUT, wait_grace=WAIT_GRACE):
        self._ops = {}
        self._clock = clock
        self.interrupt_timeout = interrupt_timeout
        self.wait_grace = wait_grace

    def request(self, key):
        """(op, created). Clique repetido -> mesma operação (attempts += 1), sem cancelamento concorrente."""
        op = self._ops.get(key)
        now = self._clock()
        if op is not None and op["state"] not in CANCEL_TERMINAL:
            op["attempts"] += 1
            op["last_click"] = now
            return op, False
        op = {"id": "cx_%x" % int(now * 1000), "key": key, "state": REQUESTED, "requested_at": now,
              "last_click": now, "attempts": 1, "interrupt_sent_at": None, "interrupt_done_at": None,
              "unanswered_at": None, "finished_at": None, "detail": "", "history": [(REQUESTED, now)]}
        self._ops[key] = op
        return op, True

    def get(self, key):
        return self._ops.get(key)

    def active(self, key):
        op = self._ops.get(key)
        return op if op is not None and op["state"] not in CANCEL_TERMINAL else None

    def _set(self, op, state, detail=""):
        if op["state"] in CANCEL_TERMINAL:
            return op
        if state != op["state"]:
            op["state"] = state
            op["history"].append((state, self._clock()))
        if detail:
            op["detail"] = detail
        return op

    def mark_interrupting(self, key):
        op = self._ops.get(key)
        if op:
            op["interrupt_sent_at"] = self._clock()
            self._set(op, INTERRUPTING)
        return op

    def mark_interrupt_returned(self, key, ok=True, detail=""):
        op = self._ops.get(key)
        if op:
            op["interrupt_done_at"] = self._clock()
            self._set(op, WAITING, detail if not ok else "")
        return op

    def finish(self, key, state=CANCELLED, detail=""):
        op = self._ops.get(key)
        if op and op["state"] not in CANCEL_TERMINAL:
            op["finished_at"] = self._clock()
            self._set(op, state, detail)
        return op

    def tick(self, key, run_active):
        """Avalia os prazos. Se a execução já terminou -> cancelada; senão, passado o prazo -> não respondida e
        encerramento forçado disponível. Devolve a operação (ou None)."""
        op = self._ops.get(key)
        if op is None or op["state"] in CANCEL_TERMINAL:
            return op
        now = self._clock()
        if not run_active and op["state"] in (WAITING, UNANSWERED, FORCE_AVAILABLE):
            return self.finish(key, CANCELLED)
        base = op["interrupt_done_at"] or op["interrupt_sent_at"] or op["requested_at"]
        limit = self.wait_grace if op["interrupt_done_at"] else (self.interrupt_timeout + self.wait_grace)
        if op["state"] in (REQUESTED, INTERRUPTING, WAITING) and now - base > limit:
            op["unanswered_at"] = now
            self._set(op, UNANSWERED, "o agente não respondeu ao pedido de interrupção no prazo")
        if op["state"] == UNANSWERED:
            self._set(op, FORCE_AVAILABLE)
        return op

    @staticmethod
    def public(op, now=None):
        if not op:
            return None
        now = now or time.time()
        return {"id": op["id"], "state": op["state"], "label": CANCEL_LABEL.get(op["state"], op["state"]),
                "attempts": op["attempts"], "requested_at": op["requested_at"],
                "since_s": int(now - op["requested_at"]), "detail": op["detail"],
                "force_available": op["state"] in (UNANSWERED, FORCE_AVAILABLE),
                "terminal": op["state"] in CANCEL_TERMINAL,
                "history": [{"state": s, "at": t} for s, t in op["history"]]}


# ── classificação de saúde ───────────────────────────────────────────────────
ST_IDLE, ST_ACTIVE, ST_LONG = "idle", "active", "long_running"
ST_STUCK, ST_DEAD, ST_UNKNOWN = "possibly_stuck", "process_dead", "unknown"
STATUS_LABEL = {
    ST_IDLE: "Ociosa", ST_ACTIVE: "Em execução", ST_LONG: "Execução longa (ferramenta em andamento)",
    ST_STUCK: "Possível execução travada", ST_DEAD: "Processo encerrado",
    ST_UNKNOWN: "Estado desconhecido",
}
STALE_SECONDS = 300


def classify(busy, process_alive, idle_s, cancel_state=None, has_tool=False, bg_running=0,
             children_alive=0, stale_s=STALE_SECONDS):
    """-> {"status","reason","recommend":[...]}.  Nunca decide matar: só recomenda.
    Ferramenta/subprocesso/tarefa em andamento = execução LONGA legítima, não travada."""
    if not busy:
        return {"status": ST_IDLE, "reason": "", "recommend": []}
    if process_alive is False:
        return {"status": ST_DEAD, "reason": "o processo do Claude terminou e a execução nunca vai concluir",
                "recommend": ["recover_state", "resume"]}
    if process_alive is None:
        return {"status": ST_UNKNOWN, "reason": "não foi possível confirmar se o processo está vivo",
                "recommend": ["recheck", "diagnostic"]}
    if cancel_state in (UNANSWERED, FORCE_AVAILABLE):
        return {"status": ST_STUCK, "reason": "o agente não respondeu ao pedido de cancelamento",
                "recommend": ["force", "diagnostic"]}
    if idle_s is None or idle_s <= stale_s:
        return {"status": ST_ACTIVE, "reason": "", "recommend": ["cancel"]}
    if children_alive or bg_running:
        return {"status": ST_LONG,
                "reason": "sem texto há bastante tempo, mas há processo(s) filho(s)/tarefa(s) em andamento",
                "recommend": ["cancel", "diagnostic"]}
    if has_tool:
        return {"status": ST_STUCK, "reason": "uma ferramenta consta como em andamento, mas não há processo filho vivo",
                "recommend": ["cancel", "force", "diagnostic"]}
    return {"status": ST_STUCK, "reason": "sem nenhuma atividade e sem processo filho há bastante tempo",
            "recommend": ["cancel", "force", "diagnostic"]}


def fmt_duration(sec):
    if sec is None:
        return "—"
    sec = int(max(0, sec))
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    if h:
        return "%dh%02dmin" % (h, m)
    if m:
        return "%dmin%02ds" % (m, s)
    return "%ds" % s


# ── processos: token de início, nome, posse ──────────────────────────────────

def proc_start_token(pid):
    """Texto estável que identifica ESTA instância do processo (muda se o PID for reutilizado). None se inexistente."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.windll.kernel32
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            h = k32.OpenProcess(0x1000, False, pid)
            if not h:
                return None
            try:
                c, e, k, u = (wintypes.FILETIME() for _ in range(4))
                if not k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
                    return None
                if e.dwLowDateTime or e.dwHighDateTime:       # já terminou
                    return None
                return "%d" % ((c.dwHighDateTime << 32) | c.dwLowDateTime)
            finally:
                k32.CloseHandle(h)
        if os.path.exists("/proc/%d/stat" % pid):
            with open("/proc/%d/stat" % pid, "rb") as f:
                raw = f.read().decode("utf-8", "replace")
            return raw.rsplit(")", 1)[1].split()[19]            # starttime (campo 22)
        out = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True,
                             timeout=4, **NOWIN).stdout.strip()
        return out or None
    except Exception:
        return None


def proc_name(pid):
    """Só o nome do executável (sem argumentos, que podem ter segredos)."""
    try:
        pid = int(pid)
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.windll.kernel32
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                       ctypes.POINTER(wintypes.DWORD)]
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            h = k32.OpenProcess(0x1000, False, pid)
            if not h:
                return ""
            try:
                buf = ctypes.create_unicode_buffer(520)
                n = wintypes.DWORD(520)
                if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
                    return os.path.basename(buf.value)
            finally:
                k32.CloseHandle(h)
            return ""
        if os.path.exists("/proc/%d/comm" % pid):
            with open("/proc/%d/comm" % pid) as f:
                return f.read().strip()
        return os.path.basename(subprocess.run(["ps", "-o", "comm=", "-p", str(pid)], capture_output=True,
                                               text=True, timeout=4, **NOWIN).stdout.strip())
    except Exception:
        return ""


def _ancestors(pid, table):
    out, cur, guard = set(), pid, 0
    while cur in table and guard < 64:
        cur = table[cur]
        if not cur or cur in out:
            break
        out.add(cur)
        guard += 1
    return out


def pid_alive(pid):
    """Vivo de verdade: um ZUMBI (já morto, só não colhido pelo pai) conta como morto (Linux/macOS)."""
    if not _lc.pid_alive(pid):
        return False
    if os.name == "nt":
        return True
    try:
        pid = int(pid)
        if os.path.exists("/proc/%d/stat" % pid):
            with open("/proc/%d/stat" % pid, "rb") as f:
                return f.read().decode("utf-8", "replace").rsplit(")", 1)[1].split()[0] != "Z"
        out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True,
                             timeout=4, **NOWIN).stdout.strip()
        return not out.startswith("Z") if out else False
    except Exception:
        return True


def _num(tok):
    try:
        return int(tok)
    except (TypeError, ValueError):
        return None


def kill_verified(pid, token):
    """Encerra `pid` SOMENTE se ainda for a MESMA instância de processo (`token`). True se encerrou/não existe mais.
    Windows: o token é lido e o processo terminado pelo MESMO handle (sem janela de corrida de PID).
    Linux: pidfd (o sinal só vai para o processo aberto; PID reutilizado nunca é atingido).
    macOS/BSD: reconfere o token imediatamente antes do sinal (a janela restante exigiria reaproveitar o PID no mesmo
    segundo da criação do original — o token tem o horário de início)."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if not token or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        k32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
        k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k32.OpenProcess(0x1 | 0x1000 | 0x100000, False, pid)      # TERMINATE | QUERY_LIMITED | SYNCHRONIZE
        if not h:
            return not pid_alive(pid)
        try:
            c, e, k, u = (wintypes.FILETIME() for _ in range(4))
            if not k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
                return False
            if "%d" % ((c.dwHighDateTime << 32) | c.dwLowDateTime) != token:
                return False                                          # outro processo: NÃO encerra
            k32.TerminateProcess(h, 1)
            return k32.WaitForSingleObject(h, 3000) == 0
        finally:
            k32.CloseHandle(h)
    import signal
    if hasattr(os, "pidfd_open") and hasattr(signal, "pidfd_send_signal"):
        try:
            fd = os.pidfd_open(pid)
        except OSError:
            return not pid_alive(pid)
        try:
            if proc_start_token(pid) != token:
                return False
            signal.pidfd_send_signal(fd, signal.SIGKILL)
            return True
        except OSError:
            return not pid_alive(pid)
        finally:
            os.close(fd)
    if proc_start_token(pid) != token:
        return False
    try:
        os.kill(pid, signal.SIGKILL)
        return True
    except ProcessLookupError:
        return True
    except OSError:
        return False


def _parse_lsof_listen(out):
    """Saída de `lsof -nP -iTCP -sTCP:LISTEN -Fpn` -> {pid: porta}."""
    res, pid = {}, None
    for line in (out or "").splitlines():
        if line.startswith("p") and line[1:].isdigit():
            pid = int(line[1:])
        elif line.startswith("n") and pid is not None:
            port = line.rsplit(":", 1)[-1].strip()
            if port.isdigit():
                res.setdefault(pid, int(port))
    return res


def _default_listeners():
    """{pid: porta} dos processos que ESCUTAM portas TCP (servidores de desenvolvimento, bancos, serviços).
    macOS não tem `ss` nem `netstat -p`: usa `lsof` (vem com o sistema). Qualquer falha propaga (o chamador falha fechado)."""
    if sys.platform == "darwin":
        out = subprocess.run(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fpn"], capture_output=True, text=True,
                             timeout=10, check=False, **NOWIN).stdout
        return _parse_lsof_listen(out)
    from cw import procutils
    return procutils.list_listeners()      # P1.3: só netstat/ss, sempre fresco (antes listava TODOS os processos via PowerShell, ~1,3 s)


class Ownership:
    """Registro (por aba) dos processos que comprovadamente pertencem à execução.

    Prova de posse (todas exigidas; ancestralidade sozinha NÃO basta):
      raiz    = o processo `claude` que ESTE Órbita iniciou (pid do transporte do SDK), ainda a mesma instância;
      filho   = cadeia de pais até a raiz com horário de início crescente (PID reutilizado como "pai" é recusado) e, onde o
                horário não é comparável (macOS), token igual ao registrado enquanto o processo era dela;
      órfão   = registrado como dela com token de início idêntico.
    Nunca encerra: o próprio Órbita e seus ancestrais, processos protegidos, processos de outras abas, processos que
    ESCUTAM portas (servidores/bancos) nem os pais deles dentro da árvore (isso derrubaria o serviço)."""

    def __init__(self, table_fn=None, token_fn=None, alive_fn=None, listen_fn=None):
        self._reg = {}                       # key -> {pid: token}
        self._table = table_fn or _lc._process_table
        self._token = token_fn or proc_start_token
        self._alive = alive_fn or pid_alive
        self._listen = listen_fn or _default_listeners

    def record(self, key, root_pid):
        """Registra a raiz (CLI) e os descendentes VIVOS agora (cadeia válida). Chamado enquanto a aba executa."""
        if not root_pid:
            return {}
        reg = self._reg.setdefault(key, {})
        tok = self._token(root_pid)
        if tok is None:
            return reg
        if reg.get(root_pid) not in (None, tok):          # PID reutilizado: esquece o antigo
            reg.clear()
        reg[root_pid] = tok
        table = self._table()
        for pid in self._tree(root_pid, tok, table):
            t = self._token(pid)
            if t is not None:
                reg[pid] = t
        return reg

    def _tree(self, root_pid, root_tok, table):
        """Descendentes com cadeia de pais VÁLIDA (cada filho iniciou depois do pai)."""
        out = []
        for pid in _lc.descendants(root_pid, table):
            cur, ok, guard = pid, True, 0
            while cur != root_pid and guard < 64:
                par = table.get(cur)
                ct, pt = self._token(cur), (root_tok if par == root_pid else self._token(par))
                if par is None or ct is None or pt is None:
                    ok = False
                    break
                a, b = _num(ct), _num(pt)
                if a is not None and b is not None and a < b:
                    ok = False                              # "filho" mais velho que o pai: PID do pai foi reutilizado
                    break
                cur, guard = par, guard + 1
            if ok and cur == root_pid:
                out.append(pid)
        return out

    def forget(self, key):
        self._reg.pop(key, None)

    def registered(self, key):
        return dict(self._reg.get(key, {}))

    def all_registered_pids(self, except_key=None):
        return {p for k, r in self._reg.items() if k != except_key for p in r}

    def plan(self, key, root_pid, exclude=()):
        """owned = comprovados; unproven = vistos mas NÃO encerrados (com o motivo); preserved = serviços em escuta."""
        table = self._table()
        me = os.getpid()
        refused = {me} | _ancestors(me, table) | set(_lc._protected_pids)
        other = set(int(p) for p in exclude) | self.all_registered_pids(except_key=key)
        reg = self._reg.get(key, {})
        root_alive = bool(root_pid) and self._alive(root_pid)
        root_tok = self._token(root_pid) if root_alive else None
        # a raiz só vale se for a MESMA instância registrada (ou ainda não registrada: acabou de ser criada por nós)
        if root_alive and (root_tok is None or reg.get(root_pid) not in (None, root_tok)):
            root_alive = False
        tree = self._tree(root_pid, root_tok, table) if root_alive else []
        try:
            listeners = self._listen()
        except Exception:  # noqa: BLE001  falha fechada: sem saber quem escuta, só a raiz pode ser encerrada
            listeners = None
        protected = set(listeners or {})
        for lp in list(protected):                          # os pais do serviço, dentro da árvore, também ficam
            protected |= (_ancestors(lp, table) & (set(tree) | set(reg)))
        owned, unproven, preserved = [], [], []
        for pid in sorted(set(tree) | set(reg) | ({root_pid} if root_alive else set())):
            if not self._alive(pid):
                continue
            tok = self._token(pid)
            if pid in refused:
                unproven.append({"pid": pid, "reason": "protegido (o próprio Órbita ou um ancestral dele)"})
                continue
            if pid in other:
                unproven.append({"pid": pid, "reason": "pertence a outra aba"})
                continue
            is_root = root_alive and pid == root_pid
            if not is_root and listeners is None:
                unproven.append({"pid": pid, "reason": "não foi possível verificar se é um serviço em escuta"})
                continue
            if not is_root and pid in protected:
                port = (listeners or {}).get(pid)
                preserved.append({"pid": pid, "name": proc_name(pid), "port": port,
                                  "reason": "serviço em escuta" + (" (porta %s)" % port if port else "") + ": preservado"})
                continue
            if is_root:
                owned.append({"pid": pid, "token": tok, "proof": "processo do Claude iniciado por este Órbita",
                              "name": proc_name(pid), "root": True})
            elif pid in tree and tok is not None and (reg.get(pid) in (None, tok)) and \
                    (_num(tok) is not None or reg.get(pid) == tok):
                owned.append({"pid": pid, "token": tok, "proof": "descendente do processo desta execução (cadeia verificada)",
                              "name": proc_name(pid), "root": False})
            elif reg.get(pid) is not None and tok is not None and reg.get(pid) == tok:
                owned.append({"pid": pid, "token": tok, "proof": "órfão registrado como filho desta execução",
                              "name": proc_name(pid), "root": False})
            else:
                unproven.append({"pid": pid, "reason": "posse não comprovada (PID reutilizado ou sem registro)"})
        depth = {}
        ids = {x["pid"] for x in owned}
        for o in owned:
            d, cur, g = 0, o["pid"], 0
            while cur in table and table[cur] in ids and g < 64:
                cur, d, g = table[cur], d + 1, g + 1
            depth[o["pid"]] = d
        owned.sort(key=lambda o: -depth.get(o["pid"], 0))          # folhas primeiro
        return {"owned": owned, "unproven": unproven, "preserved": preserved}

    def force_kill(self, key, root_pid, exclude=(), verify_wait=3.0, sleep=time.sleep, only_pid=None, exclude_root=False):
        """Encerra SÓ os comprovados (revalida a identidade no próprio ato de encerrar); verifica o resultado."""
        pl = self.plan(key, root_pid, exclude)
        targets = [o for o in pl["owned"] if (only_pid is None or o["pid"] == int(only_pid)) and not (exclude_root and o.get("root"))]
        killed, survivors, refused = [], [], []
        for o in targets:
            if not kill_verified(o["pid"], o["token"]):
                if self._alive(o["pid"]) and self._token(o["pid"]) == o["token"]:
                    survivors.append(o["pid"])                   # era dela e continua viva
                else:
                    refused.append(o["pid"])                     # a identidade mudou: NÃO foi tocada
        end = time.time() + verify_wait
        while time.time() < end and any(self._alive(o["pid"]) and self._token(o["pid"]) == o["token"] for o in targets):
            sleep(0.1)
        for o in targets:
            if o["pid"] in refused:
                continue
            if self._alive(o["pid"]) and self._token(o["pid"]) == o["token"]:
                if o["pid"] not in survivors:
                    survivors.append(o["pid"])
            else:
                killed.append(o["pid"])
        if not survivors and only_pid is None and not exclude_root:
            self.forget(key)
        return {"killed": killed, "survivors": survivors, "refused": refused, "unproven": pl["unproven"],
                "preserved": pl["preserved"], "verified": not survivors,
                "found": [o["pid"] for o in pl["owned"]]}


_CAP = {}


def force_capability(refresh=False):
    """Autoteste REAL desta plataforma (cacheado): cria um processo descartável, lê o token, prova que o encerramento
    verificado funciona e que um token errado é recusado. Se falhar, o encerramento forçado fica INDISPONÍVEL aqui."""
    if _CAP and not refresh:
        return dict(_CAP)
    import sys as _sys
    res = {"ok": False, "reason": "", "platform": _sys.platform}
    p = None
    try:
        p = subprocess.Popen([_sys.executable, "-c", "import time; time.sleep(60)"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, **NOWIN)
        tok = None
        for _ in range(40):
            tok = proc_start_token(p.pid)
            if tok:
                break
            time.sleep(0.05)
        if not tok:
            res["reason"] = "não foi possível ler a identidade (horário de início) de um processo"
        elif kill_verified(p.pid, tok + "x") or p.poll() is not None:
            res["reason"] = "o encerramento atingiu um processo com identidade diferente"
        elif not kill_verified(p.pid, tok):
            res["reason"] = "o encerramento verificado não funcionou"
        else:
            try:
                p.wait(timeout=5)
                res["ok"] = True
            except Exception:  # noqa: BLE001
                res["reason"] = "o processo de teste não encerrou"
        if not res["ok"] and not res["reason"]:
            res["reason"] = "falha desconhecida no autoteste"
    except Exception as e:  # noqa: BLE001
        res["reason"] = "autoteste falhou: %s" % type(e).__name__
    finally:
        if p is not None and p.poll() is None:
            try:
                p.kill()
            except Exception:  # noqa: BLE001
                pass
    _CAP.clear()
    _CAP.update(res)
    return dict(res)


# ── diagnóstico sanitizado ───────────────────────────────────────────────────

def build_exec_diag_lines(h):
    """Linhas de diagnóstico a partir do payload de saúde (campos permitidos; sem conversa, sem comandos)."""
    c = h.get("cancel") or {}
    p = h.get("process") or {}
    lines = [
        "exec_status: %s" % h.get("status", ""),
        "exec_reason: %s" % h.get("reason", ""),
        "duracao: %s" % fmt_duration(h.get("duration_s")),
        "ultima_atividade: ha %s" % fmt_duration(h.get("idle_s")),
        "ultimo_evento: %s" % (h.get("last_event") or "—"),
        "ferramenta_atual: %s" % (h.get("current_tool") or "—"),
        "processo: %s (pid %s), filhos vivos: %s, orfaos registrados: %s" % (
            {True: "vivo", False: "encerrado", None: "desconhecido"}.get(p.get("alive")), p.get("pid") or "—",
            p.get("children_alive", 0), p.get("orphans", 0)),
        "tarefas_em_segundo_plano: rodando=%s orfas=%s total=%s" % (h.get("bg_running", 0), h.get("bg_orphans", 0),
                                                                     h.get("bg_total", 0)),
        "fila: pendentes=%s retida=%s" % ((h.get("queue") or {}).get("pending", 0), (h.get("queue") or {}).get("held", False)),
        "cancelamento: %s tentativas=%s" % (c.get("state", "nenhum"), c.get("attempts", 0)),
        "reconexoes_sse: %s" % h.get("reconnects", 0),
    ]
    return lines
