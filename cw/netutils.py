"""Utilitários de rede puros (sem estado global do app)."""
import socket
import subprocess
from cw.nowindow import NOWIN
import shutil

# Onde procurar o CLI do Tailscale. No macOS o app da App Store nao poe nada
# no PATH — o binario mora dentro do bundle.
_TS_BINS = [
    "tailscale",
    "/Applications/Tailscale.app/Contents/MacOS/Tailscale",
    "/usr/local/bin/tailscale",
    "/opt/homebrew/bin/tailscale",
]


def _is_ts_ip(ip):
    """True se `ip` esta na faixa 100.64.0.0/10 usada pelo Tailscale."""
    o = ip.split(".")
    try:
        return len(o) == 4 and o[0] == "100" and 64 <= int(o[1]) <= 127
    except ValueError:
        return False


def lan_ip():
    """IP local na LAN (o que aparece como 192.168.x.x)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def tailscale_ip():
    """IP do Tailscale (100.x) - o que funciona pra acessar de fora de casa."""
    for exe in _TS_BINS:
        if exe != "tailscale" and not shutil.which(exe):
            continue
        try:
            out = subprocess.run([exe, "ip", "-4"], capture_output=True,
                                 text=True, timeout=4, **NOWIN)
            for line in out.stdout.splitlines():
                line = line.strip()
                if _is_ts_ip(line):
                    return line
        except Exception:
            continue
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if _is_ts_ip(ip):
                return ip
    except Exception:
        pass
    # Ultimo recurso: varre as interfaces atras do endereco 100.x (o utun do
    # Tailscale). Pega o caso do macOS sem o CLI acessivel.
    try:
        out = subprocess.run(["ifconfig"], capture_output=True, text=True,
                             timeout=4, **NOWIN)
        for line in out.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] == "inet" and _is_ts_ip(parts[1]):
                return parts[1]
    except Exception:
        pass
    return None


def is_server_instance():
    """True em container/servidor (sem Tailscale no host): Docker ou ORBITA_SERVER=1."""
    import os
    return os.path.exists("/.dockerenv") or         os.environ.get("ORBITA_SERVER", "").strip() == "1"


def build_mobile_links(*, port, token, db_mode, hide_token, ts_ip, lan,
                       public_url="", server_mode=False, https_url=""):
    """Monta os links para abrir o Orbita no celular.

    Mesma regra do banner/bandeja, mas separada do estado global (testavel):
      - modo login (banco ativo): link SEM token — a pessoa faz login no celular;
      - modo token: link com ?t=TOKEN (a rota so atende usuario autenticado);
      - hide_token (CLAUDE_WEB_HIDE_TOKEN): nunca devolve o token.
    Com `public_url` (instancia de servidor) devolve so ela.
    """
    with_token = bool(token) and not db_mode and not hide_token
    suffix = f"/?t={token}" if with_token else "/"

    def mk(host):
        return f"http://{host}:{port}{suffix}"

    out = {
        "mode": "login" if db_mode else "token",
        "token_included": with_token,
        "needs_token": (not db_mode) and not with_token,
        "tailscale": None, "lan": None, "local": None, "public": None,
        # Instancia de servidor (Docker) sem PUBLIC_URL: nao ha o que mostrar.
        "available": bool(public_url) or not server_mode,
    }
    if server_mode and not public_url:
        return out
    if public_url:
        out["public"] = public_url.rstrip("/") + suffix
        return out
    if https_url:
        out["https"] = https_url.rstrip("/") + suffix
    out["tailscale"] = mk(ts_ip) if ts_ip else None
    out["lan"] = mk(lan) if lan and lan != "127.0.0.1" else None
    out["local"] = mk("127.0.0.1")
    return out
