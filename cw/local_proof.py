"""Órbita P3.2 — prova de que a requisição vem de um navegador/app NESTE computador, e não de um proxy/túnel local.

Par TCP em loopback NÃO basta: cloudflared, ngrok, nginx, `ssh -R`, `tailscale serve` etc. rodam no mesmo PC e entregam
requisições remotas por 127.0.0.1, e podem remover/reescrever cabeçalhos. A prova usada aqui é o DONO do outro lado da conexão
loopback (processo que abriu a porta de origem): só navegadores conhecidos, a janela do próprio Órbita ou o próprio processo
do servidor valem. Qualquer dúvida (comando ausente, saída estranha, processo desconhecido) => NÃO é local (falha fechada).
Sem dependências externas: netstat/tasklist (Windows) ou lsof (macOS/Linux), argv fixo, sem shell.
"""
import os
import re
import subprocess
import sys

try:                                                   # sem janela de console no Windows
    from cw.nowindow import NOWIN
except Exception:  # noqa: BLE001
    NOWIN = {}

# Nomes (minúsculos, sem .exe) de processos que representam uma pessoa usando o Órbita neste PC.
ALLOWED = frozenset({
    "chrome", "google chrome", "chromium", "msedge", "microsoft edge", "msedgewebview2", "firefox", "brave", "brave browser",
    "opera", "vivaldi", "arc", "safari", "com.apple.webkit.networking", "orbita",
})
# Intermediários conhecidos (documentação/diagnóstico; a decisão é por lista de permitidos, não por esta).
KNOWN_PROXIES = frozenset({"cloudflared", "ngrok", "nginx", "caddy", "haproxy", "ssh", "tailscaled", "tailscale", "frpc", "lt", "node", "httpd"})


def _norm(name):
    n = (name or "").strip().lower()
    return n[:-4] if n.endswith(".exe") else n


def name_allowed(name):
    return _norm(name) in ALLOWED


def _run(argv, run=subprocess.run):
    r = run(argv, capture_output=True, text=True, timeout=6, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, **NOWIN)
    return r.stdout or ""


_NETSTAT = re.compile(r"^\s*TCP\s+(\S+):(\d+)\s+(\S+):(\d+)\s+ESTABLISHED\s+(\d+)\s*$", re.I)


def _owner_windows(cport, sport, run):
    pid = None
    for line in _run(["netstat", "-ano", "-p", "tcp"], run).splitlines():
        m = _NETSTAT.match(line)
        if m and int(m.group(2)) == cport and int(m.group(4)) == sport:
            pid = int(m.group(5))
            break
    if pid is None:
        return None
    if pid == os.getpid():
        return "orbita"
    out = _run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], run).strip()
    m = re.match(r'^"([^"]+)","(\d+)"', out)
    return m.group(1) if m and int(m.group(2)) == pid else None


def _owner_posix(cport, sport, run):
    out = _run(["lsof", "-nP", f"-iTCP:{cport}", "-sTCP:ESTABLISHED", "-Fpc"], run)
    owners, pid = [], None
    for line in out.splitlines():
        if line.startswith("p") and line[1:].isdigit():
            pid = int(line[1:])
        elif line.startswith("c") and pid is not None:
            owners.append((pid, line[1:]))
    others = [(p, c) for p, c in owners if p != os.getpid()]
    if others:
        return others[0][1]
    return "orbita" if any(p == os.getpid() for p, _ in owners) else None


def client_process_name(client_port, server_port, plat=None, run=subprocess.run):
    """Nome do processo dono da ponta cliente da conexão loopback, ou None (desconhecido)."""
    try:
        cport, sport = int(client_port), int(server_port)
        if (plat or sys.platform) == "win32":
            return _owner_windows(cport, sport, run)
        return _owner_posix(cport, sport, run)
    except Exception:  # noqa: BLE001  (falha fechada)
        return None


def peer_is_local_app(client_port, server_port, **kw):
    n = client_process_name(client_port, server_port, **kw)
    return bool(n) and name_allowed(n)
