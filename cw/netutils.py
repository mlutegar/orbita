"""Utilitários de rede puros (sem estado global do app)."""
import socket
import subprocess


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
    try:
        out = subprocess.run(["tailscale", "ip", "-4"], capture_output=True,
                             text=True, timeout=4)
        for line in out.stdout.splitlines():
            line = line.strip()
            if line.startswith("100."):
                return line
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            o = ip.split(".")
            if o[0] == "100" and 64 <= int(o[1]) <= 127:
                return ip
    except Exception:
        pass
    return None
