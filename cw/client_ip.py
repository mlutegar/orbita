"""IP real do cliente atrás do túnel do Cloudflare (P54) e regra do cookie Secure.

Atrás do cloudflared + docker-proxy, TODA conexão chega ao app com o IP do gateway
da rede Docker (ex.: 172.16.13.1). Sem tratamento, o limite de login e o "só local"
enxergam um único cliente. O Cloudflare informa o IP real em CF-Connecting-IP.

Regra de confiança: CF-Connecting-IP SÓ vale se o par TCP (request.client.host) for um
proxy confiável (loopback, gateway Docker do container, ou TRUSTED_PROXY_IPS) e o valor
for um IP público. De qualquer outro par (LAN, Tailscale, internet direta) o header é
ignorado, porque quem o controla é o cliente.

Sem dependências do restante do app (testável isolado).
"""
import ipaddress
import json
import os
import socket
import struct

_LOOPBACK = ("127.0.0.0/8", "::1/128")


def _docker_gateway(route_file: str = "/proc/net/route") -> str:
    """IP do gateway padrão do container (linux), ou '' se não achar."""
    try:
        with open(route_file, "r", encoding="ascii") as f:
            next(f, None)
            for line in f:
                p = line.split()
                if len(p) >= 3 and p[1] == "00000000" and int(p[3], 16) & 2:
                    return socket.inet_ntoa(struct.pack("<L", int(p[2], 16)))
    except Exception:
        pass
    return ""


def load_trusted_proxies(env_value: str = None, gateway: str = None) -> list:
    """Lista de redes confiáveis: loopback + gateway Docker + TRUSTED_PROXY_IPS (CSV de IP/CIDR)."""
    if env_value is None:
        env_value = os.environ.get("TRUSTED_PROXY_IPS", "")
    if gateway is None:
        gateway = _docker_gateway()
    nets = []
    for item in list(_LOOPBACK) + ([gateway] if gateway else []) + [x for x in env_value.split(",")]:
        item = (item or "").strip()
        if not item:
            continue
        try:
            nets.append(ipaddress.ip_network(item, strict=False))
        except ValueError:
            continue
    return nets


TRUSTED_PROXIES = load_trusted_proxies()


def is_trusted_peer(peer: str, trusted=None) -> bool:
    trusted = TRUSTED_PROXIES if trusted is None else trusted
    try:
        ip = ipaddress.ip_address((peer or "").strip())
    except ValueError:
        return False
    return any(ip in n for n in trusted)


def client_ip(request, trusted=None) -> str:
    """IP real: CF-Connecting-IP (se o par é proxy confiável e o valor é público) ou o par TCP."""
    client = getattr(request, "client", None)
    peer = client.host if client else ""
    if not is_trusted_peer(peer, trusted):
        return peer
    raw = (request.headers.get("cf-connecting-ip") or "").strip()
    if not raw:
        return peer
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return peer
    return str(ip) if ip.is_global else peer


def request_is_https(request) -> bool:
    """A requisição do navegador chegou por https? (esquema, X-Forwarded-Proto ou CF-Visitor)."""
    try:
        if request.url.scheme == "https":
            return True
    except Exception:
        pass
    if (request.headers.get("x-forwarded-proto", "") or "").split(",")[0].strip().lower() == "https":
        return True
    cfv = request.headers.get("cf-visitor", "")
    if cfv:
        try:
            return str(json.loads(cfv).get("scheme", "")).lower() == "https"
        except Exception:
            return False
    return False


# Cabeçalhos que só aparecem com proxy/túnel/Tailscale Serve na frente. Conexão loopback + algum deles NÃO é o
# navegador do próprio PC (P10.1.13.5: o Serve entrega a requisição do celular ao backend pelo loopback).
PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "x-forwarded-port", "forwarded",
                 "x-real-ip", "via", "cf-connecting-ip", "cf-ray", "cf-visitor", "cf-ipcountry", "true-client-ip",
                 "x-original-forwarded-for", "tailscale-user-login", "tailscale-user-name", "x-tunnel",
                 "ngrok-skip-browser-warning")


def has_proxy_headers(request) -> bool:
    h = request.headers
    return any(h.get(k) is not None for k in PROXY_HEADERS)
