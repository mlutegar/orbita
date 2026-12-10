"""Brain-P3 - Tailscale Connect (integração LOCAL com a CLI oficial do Tailscale).

Princípios (ver docs/brain/P3_TAILSCALE_CONNECT.md):
  * Só roda no COMPUTADOR DO USUÁRIO (app instalado). Nunca na VPS/servidor: o gate fica em claude_web.py.
  * Só comandos de uma lista fixa (`version`, `status --json`, `ping`, `up` sem flags). Nada vindo do frontend
    entra em argv, exceto um IP que precisa ser de um dispositivo listado pelo próprio `status --json`.
  * Sem shell, sem credenciais: nenhuma auth key/cookie/senha é lida, guardada ou logada.
  * `up` é chamado SEM flags: preserva as preferências atuais (não usamos --reset nem redefinimos nada).
  * Funções puras + `run` injetável: os testes nunca tocam a rede nem o Tailscale real.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit

from cw.nowindow import NOWIN

# ── estados ─────────────────────────────────────────────────────────────────────────────────────
NOT_INSTALLED = "not_installed"
DISCONNECTED = "disconnected"
NEEDS_AUTH = "needs_auth"
CONNECTING = "connecting"
CONNECTED = "connected"
SERVICE_UNAVAILABLE = "service_unavailable"
PERMISSION_DENIED = "permission_denied"
UNVERIFIABLE = "unverifiable"
ERROR = "error"
UNSUPPORTED = "unsupported"          # navegador/PWA/servidor: sem integração local

STATE_LABEL = {
    NOT_INSTALLED: "Não instalado",
    DISCONNECTED: "Instalado e desconectado",
    NEEDS_AUTH: "Aguardando autenticação",
    CONNECTING: "Conectando",
    CONNECTED: "Conectado",
    SERVICE_UNAVAILABLE: "Serviço indisponível",
    PERMISSION_DENIED: "Permissão insuficiente",
    UNVERIFIABLE: "Estado não verificável",
    ERROR: "Erro",
    UNSUPPORTED: "Sem integração local",
}

OFFICIAL_LINKS = {
    "download": "https://tailscale.com/download",
    "cli": "https://tailscale.com/docs/reference/tailscale-cli",
    "up": "https://tailscale.com/docs/reference/tailscale-cli/up",
    "tailscaled": "https://tailscale.com/docs/reference/tailscaled",
    "web": "https://tailscale.com/docs/features/client/device-web-interface",
    "android": "https://play.google.com/store/apps/details?id=com.tailscale.ipn",
    "ios": "https://apps.apple.com/app/tailscale/id1470499037",
    "admin": "https://login.tailscale.com/admin/machines",
}

# Caminhos oficiais da CLI (docs: tailscaled / download). Windows não documenta o caminho; este é o do instalador.
_BIN_CANDIDATES = {
    "win32": [
        r"{PROGRAMFILES}\Tailscale\tailscale.exe",
        r"{PROGRAMFILES(X86)}\Tailscale\tailscale.exe",
    ],
    "darwin": [
        "/Applications/Tailscale.app/Contents/MacOS/Tailscale",   # App Store / standalone (documentado)
        "/usr/local/bin/tailscale",                                 # launcher do standalone (documentado)
        "/opt/homebrew/bin/tailscale",                              # Homebrew (Apple Silicon)
    ],
    "linux": ["/usr/bin/tailscale", "/usr/sbin/tailscale", "/usr/local/bin/tailscale"],
}
_WIN_APP = r"{PROGRAMFILES}\Tailscale\tailscale-ipn.exe"          # GUI oficial (Windows)
_MAC_APP = "Tailscale"                                             # `open -a Tailscale`

CMD_TIMEOUT = 8.0
PING_TIMEOUT = 15.0
CONNECT_WINDOW = 120.0               # tempo máximo que o `up` fica aguardando login
_URL_RE = re.compile(r"https://[^\s\"'<>]+")
_IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")


def platform_key(plat: str | None = None) -> str:
    p = plat or sys.platform
    return "win32" if p.startswith("win") else "darwin" if p == "darwin" else "linux" if p.startswith("linux") else p


def is_ts_ip(ip: str) -> bool:
    """100.64.0.0/10 (CGNAT usado pelo Tailscale)."""
    if not isinstance(ip, str) or not _IPV4_RE.match(ip):
        return False
    o = [int(x) for x in ip.split(".")]
    return all(0 <= x <= 255 for x in o) and o[0] == 100 and 64 <= o[1] <= 127


# ── localizar executável ────────────────────────────────────────────────────────────────────────
def locate(plat=None, env=None, isfile=os.path.isfile, which=shutil.which):
    """(caminho|None, origem). Procura nos caminhos oficiais e, por último, no PATH."""
    env = os.environ if env is None else env
    pk = platform_key(plat)
    for tpl in _BIN_CANDIDATES.get(pk, []):
        p = tpl
        for k in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            p = p.replace("{%s}" % k, env.get(k) or env.get(k.title()) or "")
        if p and not p.startswith(("\\", "{")) and isfile(p):
            return p, "official_path"
    w = which("tailscale")
    if w:
        return w, "path"
    return None, ""


# ── execução (única porta de entrada para subprocessos) ─────────────────────────────────────────
def _real_run(argv, timeout):
    """(rc, stdout, stderr). Sem shell. Levanta FileNotFoundError/PermissionError/TimeoutError."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, shell=False, stdin=subprocess.DEVNULL, **NOWIN)
    except subprocess.TimeoutExpired:
        raise TimeoutError("timeout") from None
    return r.returncode, r.stdout or "", r.stderr or ""


def cmd_version(exe):
    return [exe, "version"]


def cmd_status(exe):
    return [exe, "status", "--json"]


def cmd_up(exe):
    # Deliberadamente SEM flags: "Running `tailscale up` without any flags connects to Tailscale".
    # Não usamos --reset/--auth-key/--exit-node/--ssh/--advertise-*/--accept-*: nada é redefinido.
    return [exe, "up"]


def cmd_ping(exe, ip):
    if not is_ts_ip(ip):
        raise ValueError("ip inválido")
    return [exe, "ping", "--c", "3", "--timeout", "5s", ip]


# ── classificação de erros da CLI ───────────────────────────────────────────────────────────────
def classify_failure(rc, out, err):
    """Mapeia saída de erro da CLI para um estado. Os textos não são contrato documentado; é heurística."""
    t = ((err or "") + "\n" + (out or "")).lower()
    if any(s in t for s in ("access denied", "permission denied", "operation not permitted", "not permitted",
                            "checkprefs access denied", "requires root", "run as administrator")):
        return PERMISSION_DENIED
    if any(s in t for s in ("failed to connect to local tailscaled", "tailscaled is not running", "is not running",
                            "cannot connect", "connection refused", "no such file", "the tailscale service",
                            "is tailscale running", "server not running", "unreachable")):
        return SERVICE_UNAVAILABLE
    return ERROR


_FRIENDLY = {
    SERVICE_UNAVAILABLE: "O serviço do Tailscale não está respondendo. Abra o aplicativo do Tailscale (ou inicie o serviço) e verifique de novo.",
    PERMISSION_DENIED: "Sem permissão para controlar o Tailscale. No Linux, use `sudo tailscale set --operator=$USER` uma vez (ação sua, fora do Órbita); no Windows/macOS, abra o aplicativo do Tailscale.",
    ERROR: "O Tailscale respondeu com erro.",
    UNVERIFIABLE: "Não foi possível interpretar a resposta do Tailscale.",
}


def friendly(state):
    return _FRIENDLY.get(state, "")


# ── interpretação do status ─────────────────────────────────────────────────────────────────────
def _s(v, n=120):
    return v[:n] if isinstance(v, str) else ""


def _dns(v):
    return _s(v).rstrip(".")


def _ips(v):
    return [x for x in (v or []) if isinstance(x, str) and _IPV4_RE.match(x)][:4] if isinstance(v, list) else []


def _node(n):
    ips = _ips(n.get("TailscaleIPs"))
    return {
        "name": _s(n.get("HostName")),
        "dns": _dns(n.get("DNSName")),
        "os": _s(n.get("OS"), 32),
        "ip": ips[0] if ips else "",
        "online": bool(n.get("Online")),
        "last_seen": _s(n.get("LastSeen"), 40),
    }


def parse_status(text):
    """JSON de `status --json` -> visão mínima e segura. Só campos de uma lista branca (nada de chaves/IDs).
    Levanta ValueError se inválido."""
    try:
        d = json.loads(text)
    except (TypeError, ValueError):
        raise ValueError("json inválido") from None
    if not isinstance(d, dict) or "BackendState" not in d:
        raise ValueError("json inesperado")
    bs = _s(d.get("BackendState"), 32)
    me = d.get("Self") if isinstance(d.get("Self"), dict) else {}
    peers = []
    pr = d.get("Peer")
    if isinstance(pr, dict):
        for p in pr.values():
            if isinstance(p, dict):
                n = _node(p)
                if n["ip"]:
                    peers.append(n)
    peers.sort(key=lambda x: (not x["online"], x["name"].lower()))
    ct = d.get("CurrentTailnet") if isinstance(d.get("CurrentTailnet"), dict) else {}
    health = [_s(h, 160) for h in (d.get("Health") or []) if isinstance(h, str)][:5]
    return {
        "backend_state": bs,
        "auth_url": _s(d.get("AuthURL"), 300),
        "version": _s(d.get("Version"), 40),
        "self": _node(me) if me else None,
        "tailnet_suffix": _dns(ct.get("MagicDNSSuffix") or d.get("MagicDNSSuffix")),
        "peers": peers[:200],
        "health": health,
    }


def state_from_backend(bs):
    return {
        "Running": CONNECTED, "Starting": CONNECTING, "Stopped": DISCONNECTED,
        "NeedsLogin": NEEDS_AUTH, "NeedsMachineAuth": NEEDS_AUTH, "NoState": DISCONNECTED,
    }.get(bs, UNVERIFIABLE)


def safe_auth_url(u):
    """Só https, sem credencial embutida. Não restringe o host (pode haver servidor de controle próprio)."""
    try:
        p = urlsplit(u or "")
    except ValueError:
        return ""
    if p.scheme != "https" or not p.hostname or p.username or p.password:
        return ""
    return u


def collect(plat=None, env=None, run=_real_run, locate_fn=locate):
    """Foto atual do Tailscale local. Só leitura (`version`, `status --json`)."""
    pk = platform_key(plat)
    out = {
        "platform": pk, "supported": pk in _BIN_CANDIDATES, "installed": False, "exe": "", "exe_source": "",
        "state": UNVERIFIABLE, "version": "", "self": None, "peers": [], "tailnet_suffix": "",
        "auth_url": "", "health": [], "checked_at": time.time(), "message": "",
    }
    if not out["supported"]:
        out["state"] = UNSUPPORTED
        out["message"] = "Este sistema não tem integração local suportada. Use o guia."
        return out
    exe, src = locate_fn(plat, env)
    if not exe:
        out["state"] = NOT_INSTALLED
        out["message"] = "Tailscale não encontrado nos caminhos oficiais nem no PATH."
        return out
    out.update(installed=True, exe=exe, exe_source=src)
    try:
        rc, so, se = run(cmd_version(exe), CMD_TIMEOUT)
        if rc == 0:
            m = re.search(r"\d+\.\d+(?:\.\d+)?\S*", so)
            out["version"] = m.group(0) if m else ""
    except (OSError, TimeoutError):
        pass
    try:
        rc, so, se = run(cmd_status(exe), CMD_TIMEOUT)
    except TimeoutError:
        out.update(state=UNVERIFIABLE, message="O Tailscale não respondeu a tempo.")
        return out
    except PermissionError:
        out.update(state=PERMISSION_DENIED, message=friendly(PERMISSION_DENIED))
        return out
    except OSError:
        out.update(state=ERROR, message="Não foi possível executar o Tailscale.")
        return out
    if rc != 0 and not (so or "").lstrip().startswith("{"):
        st = classify_failure(rc, so, se)
        out.update(state=st, message=friendly(st))
        return out
    try:
        v = parse_status(so)
    except ValueError:
        out.update(state=UNVERIFIABLE, message=friendly(UNVERIFIABLE))
        return out
    out["state"] = state_from_backend(v["backend_state"])
    out["backend_state"] = v["backend_state"]
    out["version"] = out["version"] or v["version"]
    out["self"], out["peers"] = v["self"], v["peers"]
    out["tailnet_suffix"], out["health"] = v["tailnet_suffix"], v["health"]
    out["auth_url"] = safe_auth_url(v["auth_url"]) if out["state"] == NEEDS_AUTH else ""
    if out["state"] == UNVERIFIABLE:
        out["message"] = friendly(UNVERIFIABLE)
    if out["state"] != CONNECTED:
        out["peers"] = []        # dispositivos só quando conectado (sem dados velhos/enganosos)
    return out


# ── conexão (ação explícita) ────────────────────────────────────────────────────────────────────
class ConnectJob:
    """Um único `tailscale up` por vez. Lê a saída para capturar a URL oficial de login; nunca guarda outra coisa."""

    def __init__(self, popen=subprocess.Popen, window=CONNECT_WINDOW):
        self._popen, self._window = popen, window
        self._lock = threading.Lock()
        self.proc = None
        self.reset()

    def reset(self):
        self.state, self.auth_url, self.error, self.started, self.finished = "idle", "", "", 0.0, 0.0

    def snapshot(self):
        with self._lock:
            return {"state": self.state, "auth_url": self.auth_url, "error": self.error,
                    "started": self.started, "finished": self.finished}

    def start(self, exe):
        with self._lock:
            if self.state == "running":
                return False
            self.reset()
            try:
                self.proc = self._popen(cmd_up(exe), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        text=True, encoding="utf-8", errors="replace", shell=False, **NOWIN)
            except PermissionError:
                self.state, self.error, self.finished = "failed", friendly(PERMISSION_DENIED), time.time()
                return True
            except OSError:
                self.state, self.error, self.finished = "failed", "Não foi possível executar o Tailscale.", time.time()
                return True
            self.state, self.started = "running", time.time()
        threading.Thread(target=self._watch, args=(self.proc,), daemon=True, name="ts-up").start()
        threading.Thread(target=self._deadline, args=(self.proc,), daemon=True, name="ts-up-dl").start()
        return True

    def _watch(self, proc):
        tail = []
        try:
            for line in proc.stdout:
                tail = (tail + [line.strip()])[-6:]
                m = _URL_RE.search(line)
                if m and safe_auth_url(m.group(0).rstrip(".,)")):
                    with self._lock:
                        self.auth_url = m.group(0).rstrip(".,)")
        except (ValueError, OSError):
            pass
        rc = proc.wait()
        with self._lock:
            if self.state != "running":
                return
            self.finished = time.time()
            if rc == 0:
                self.state = "done"
            else:
                self.state = "failed"
                st = classify_failure(rc, "\n".join(tail), "")
                self.error = friendly(st) + (" " if friendly(st) else "") + _redact(" | ".join(tail))[:300]

    def _deadline(self, proc):
        end = time.time() + self._window
        while time.time() < end:
            if proc.poll() is not None:
                return
            time.sleep(0.5)
        with self._lock:
            if self.state == "running":
                self.state, self.finished = "timeout", time.time()
                self.error = "Tempo esgotado aguardando o login. Conclua a autenticação e verifique o status."
        try:
            proc.terminate()
        except OSError:
            pass

    def cancel(self):
        with self._lock:
            p, was = self.proc, self.state == "running"
            if was:
                self.state, self.finished, self.error = "cancelled", time.time(), "Conexão cancelada."
        if was and p:
            try:
                p.terminate()
            except OSError:
                pass
        return was


_AUTHKEY_RE = re.compile(r"tskey-[A-Za-z0-9_\-]+")


def _redact(s):
    return _AUTHKEY_RE.sub("tskey-***", s or "")


# ── abrir o aplicativo oficial ──────────────────────────────────────────────────────────────────
def open_app_argv(plat=None, env=None, isfile=os.path.isfile):
    """argv fixo para abrir a GUI oficial, ou None (Linux: sem GUI oficial; use `tailscale web`/guia)."""
    pk = platform_key(plat)
    env = os.environ if env is None else env
    if pk == "win32":
        pf = env.get("PROGRAMFILES") or env.get("ProgramFiles") or ""
        p = _WIN_APP.replace("{PROGRAMFILES}", pf)
        return [p] if pf and isfile(p) else None
    if pk == "darwin":
        return ["open", "-a", _MAC_APP]
    return None


def open_app(plat=None, popen=subprocess.Popen, env=None, isfile=os.path.isfile):
    argv = open_app_argv(plat, env, isfile)
    if not argv:
        return False, "Não há aplicativo gráfico oficial para abrir neste sistema."
    try:
        popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False, **NOWIN)
    except OSError:
        return False, "Não foi possível abrir o aplicativo do Tailscale."
    return True, ""


# ── ping e diagnóstico (somente dispositivo escolhido, que conste do status) ──────────────────────
def known_peer(snapshot, ip):
    for p in snapshot.get("peers") or []:
        if p["ip"] == ip:
            return p
    return None


def ping_device(exe, ip, run=_real_run):
    """{'ok':bool,'detail':str}. `ip` precisa ter sido validado contra o status (known_peer) pelo chamador."""
    try:
        argv = cmd_ping(exe, ip)
    except ValueError:
        return {"ok": False, "detail": "endereço inválido"}
    try:
        rc, so, se = run(argv, PING_TIMEOUT)
    except TimeoutError:
        return {"ok": False, "detail": "sem resposta a tempo"}
    except OSError:
        return {"ok": False, "detail": "não foi possível executar o ping"}
    txt = (so or se or "").strip().splitlines()
    ok = rc == 0 and any("pong" in l.lower() for l in txt)
    return {"ok": ok, "detail": (txt[-1] if txt else "")[:160]}


def probe_orbita(ip, port, timeout=4.0, connect=socket.create_connection, http=None):
    """Testa TCP + `GET /api/ping` (rota pública do Órbita) num IP Tailscale escolhido pelo usuário.
    Retorna {'stage','ok','code'} com code ∈ ok | port_closed | timeout | not_orbita | unreachable | bad_target."""
    if not is_ts_ip(ip) or not isinstance(port, int) or not (1 <= port <= 65535):
        return {"ok": False, "code": "bad_target"}
    try:
        s = connect((ip, port), timeout=timeout)
    except socket.timeout:
        return {"ok": False, "code": "timeout"}
    except ConnectionRefusedError:
        return {"ok": False, "code": "port_closed"}
    except OSError:
        return {"ok": False, "code": "unreachable"}
    try:
        s.settimeout(timeout)
        s.sendall(("GET /api/ping HTTP/1.1\r\nHost: %s:%d\r\nConnection: close\r\nUser-Agent: orbita-tailscale-connect\r\n\r\n"
                   % (ip, port)).encode("ascii"))
        buf = b""
        while len(buf) < 4096:
            c = s.recv(1024)
            if not c:
                break
            buf += c
    except socket.timeout:
        return {"ok": False, "code": "timeout"}
    except OSError:
        return {"ok": False, "code": "unreachable"}
    finally:
        try:
            s.close()
        except OSError:
            pass
    txt = buf.decode("utf-8", "replace")
    if txt.startswith("HTTP/") and '"ok"' in txt and '"ts"' in txt:
        return {"ok": True, "code": "ok"}
    return {"ok": False, "code": "not_orbita"}


_STEP_HELP = {
    "not_installed": "Instale o Tailscale (https://tailscale.com/download) neste computador.",
    "service_unavailable": "Abra o aplicativo do Tailscale ou inicie o serviço (Windows: serviço “Tailscale”; Linux: `sudo systemctl start tailscaled`).",
    "needs_auth": "Entre na sua conta Tailscale (botão Conectar Tailscale abre o fluxo oficial de login).",
    "disconnected": "O Tailscale está desligado: use Conectar Tailscale.",
    "permission_denied": "Sem permissão para a CLI. Use o aplicativo do Tailscale, ou (Linux) `sudo tailscale set --operator=$USER`.",
    "peer_offline": "O dispositivo remoto está offline: ligue o computador, confirme que o Tailscale está conectado nele e que ele não está dormindo.",
    "peer_unknown": "Dispositivo não consta na sua rede Tailscale. Entre na mesma conta/rede nos dois aparelhos.",
    "ping_fail": "Sem caminho de rede até o dispositivo. Verifique a internet dos dois lados e as ACLs da sua rede Tailscale (restrição de acesso).",
    "dns": "Problema de DNS: use o IP 100.x em vez do nome, ou ative o MagicDNS no painel do Tailscale (o Órbita não altera DNS).",
    "port_closed": "O Órbita não está escutando nessa porta. Abra o Órbita no computador remoto e confira a porta; o app só escuta no próprio computador por padrão, então verifique a configuração de escuta.",
    "timeout": "A porta não respondeu (provável firewall do computador remoto bloqueando a entrada). O Órbita não altera o firewall: libere a porta só para a interface do Tailscale, manualmente.",
    "not_orbita": "Algo respondeu na porta, mas não parece ser o Órbita. Confira a porta.",
    "unreachable": "Rede inacessível até o dispositivo.",
    "auth_orbita": "O Órbita remoto responde; entre com seu login do Órbita (a autenticação do Órbita continua valendo).",
    "ok": "Tudo certo: o Órbita remoto está acessível pela rede Tailscale.",
}


def help_for(code):
    return _STEP_HELP.get(code, "")


def diagnose(snapshot, target_ip=None, port=None, exe=None, run=_real_run, probe=probe_orbita, ping=ping_device):
    """Lista de passos {id,ok,code,help}. Não altera nada. Sem alvo: só diagnostica o Tailscale local."""
    steps = []

    def add(i, ok, code, extra=""):
        steps.append({"id": i, "ok": ok, "code": code, "help": help_for(code) if not ok else "", "detail": extra})
        return ok

    st = snapshot.get("state")
    if not add("install", st != NOT_INSTALLED, NOT_INSTALLED):
        return steps
    if st in (SERVICE_UNAVAILABLE, PERMISSION_DENIED, UNVERIFIABLE, ERROR):
        add("service", False, st if st != ERROR else "service_unavailable", snapshot.get("message", ""))
        return steps
    add("service", True, "ok")
    if st == NEEDS_AUTH:
        add("login", False, "needs_auth")
        return steps
    add("login", True, "ok")
    if not add("connected", st == CONNECTED, "disconnected"):
        return steps
    if not target_ip:
        return steps
    peer = known_peer(snapshot, target_ip)
    if not add("peer", peer is not None, "peer_unknown"):
        return steps
    if not add("peer_online", peer["online"], "peer_offline", peer["last_seen"]):
        return steps
    pr = ping(exe, target_ip, run=run) if exe else {"ok": False, "detail": ""}
    if not add("ping", pr["ok"], "ping_fail", pr.get("detail", "")):
        return steps
    port = port if isinstance(port, int) else 8765
    r = probe(target_ip, port)
    add("orbita", r["ok"], r["code"], "porta %d" % port)
    return steps


def access_address(snapshot, port, with_dns=False):
    """Endereço http do Órbita DESTE computador pela Tailscale (para copiar). None se desconectado."""
    me = snapshot.get("self") or {}
    if snapshot.get("state") != CONNECTED or not me.get("ip"):
        return None
    host = me["dns"] if (with_dns and me.get("dns")) else me["ip"]
    return "http://%s:%d/" % (host, port)
