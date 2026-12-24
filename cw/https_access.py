"""P10.1.13.5 — HTTPS privado (Tailscale Serve) para liberar o microfone no celular.

Somente LEITURA: lê `tailscale status --json` e `tailscale serve status --json` e devolve (a) o endereço HTTPS já
configurado que aponta para ESTE Órbita, ou (b) uma configuração assistida (comandos para o usuário rodar).
Nunca executa `serve`/`cert`/`funnel`, nunca altera a tailnet. Nunca usa Funnel. Nunca confia no cabeçalho Host da
requisição: o destino vem do nome MagicDNS da própria máquina (CertDomains) e de uma rota Serve que de fato aponta
para a porta local do Órbita.
"""
import json
import re
from urllib.parse import urlparse

HTTPS_PORTS = (443, 8443, 10000)          # únicas portas HTTPS que o Tailscale Serve aceita
LOOPBACK = ("127.0.0.1", "localhost", "[::1]", "::1")
_DNS_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")

READY = "ready"                    # há rota HTTPS tailnet-only para este Órbita
NEEDS_SERVE = "needs_serve"        # MagicDNS+certificado ok, falta a rota (configuração assistida)
NEEDS_CERTS = "needs_certs"        # HTTPS/MagicDNS não habilitado na tailnet (ação no painel admin)
UNAVAILABLE = "unavailable"        # Tailscale ausente/desconectado/sem permissão/sem leitura
FUNNEL_BLOCKED = "funnel_blocked"  # a rota existente está pública (Funnel): nunca oferecer


def _dns_name(v):
    s = str(v or "").strip().rstrip(".").lower()
    return s if _DNS_RE.match(s) else ""


def parse_status(text):
    """`status --json` -> {state, dns, cert_domains}. ValueError se inválido."""
    try:
        d = json.loads(text)
    except (TypeError, ValueError):
        raise ValueError("json inválido") from None
    if not isinstance(d, dict) or "BackendState" not in d:
        raise ValueError("json inesperado")
    me = d.get("Self") if isinstance(d.get("Self"), dict) else {}
    certs = [_dns_name(x) for x in (d.get("CertDomains") or []) if isinstance(x, str)]
    return {"backend": str(d.get("BackendState") or "")[:32], "dns": _dns_name(me.get("DNSName")),
            "cert_domains": [c for c in certs if c]}


def parse_serve(text):
    """`serve status --json` -> {web: {host:porta: {path: proxy}}, https_ports:set, funnel:set(host:porta)}.
    Texto vazio/`{}` = sem configuração. ValueError se inválido."""
    t = (text or "").strip()
    if not t:
        return {"web": {}, "https_ports": set(), "funnel": set()}
    try:
        d = json.loads(t)
    except ValueError:
        raise ValueError("json inválido") from None
    if not isinstance(d, dict):
        raise ValueError("json inesperado")
    web = {}
    for hp, cfg in (d.get("Web") or {}).items():
        hs = {}
        for path, h in ((cfg or {}).get("Handlers") or {}).items():
            if isinstance(h, dict):
                hs[str(path)] = str(h.get("Proxy") or "")
        web[str(hp).lower()] = hs
    ports = set()
    for p, cfg in (d.get("TCP") or {}).items():
        if isinstance(cfg, dict) and cfg.get("HTTPS"):
            try:
                ports.add(int(p))
            except ValueError:
                pass
    fun = {str(k).lower() for k, v in (d.get("AllowFunnel") or {}).items() if v}
    return {"web": web, "https_ports": ports, "funnel": fun}


def _proxy_targets_port(proxy, port):
    try:
        u = urlparse(proxy)
        return u.scheme in ("http", "https") and (u.hostname or "").lower() in ("127.0.0.1", "localhost", "::1") and u.port == port
    except ValueError:
        return False


def _split_hp(hp):
    host, _, p = hp.rpartition(":")
    try:
        return host, int(p)
    except ValueError:
        return hp, 443


def build_url(dns, https_port):
    return "https://%s/" % dns if https_port == 443 else "https://%s:%d/" % (dns, https_port)


def analyze(status, serve, local_port):
    """Decisão pura (testável). `status`/`serve`: saídas de parse_status/parse_serve (ou None se não leu)."""
    out = {"state": UNAVAILABLE, "https_url": "", "dns": "", "port": local_port, "https_port": 0, "commands": None, "reason": ""}
    if not status or status["backend"] != "Running":
        out["reason"] = "tailscale_not_running"
        return out
    dns = status["dns"]
    out["dns"] = dns
    if not dns or dns not in status["cert_domains"]:
        out.update(state=NEEDS_CERTS, reason="https_not_enabled")
        return out
    if serve is None:
        out["reason"] = "serve_unreadable"
        return out
    for hp, handlers in serve["web"].items():
        host, hport = _split_hp(hp)
        if host != dns or "/" not in handlers or not _proxy_targets_port(handlers["/"], local_port):
            continue
        if hp in serve["funnel"]:
            out.update(state=FUNNEL_BLOCKED, reason="funnel_public")     # pública: nunca expor como "privada"
            return out
        out.update(state=READY, https_port=hport, https_url=build_url(dns, hport))
        return out
    # Falta a rota: escolher uma porta HTTPS LIVRE (nunca sobrescrever as existentes).
    free = next((p for p in (443, 8443, 10000) if p not in serve["https_ports"]), 0)
    out.update(state=NEEDS_SERVE, https_port=free, reason="no_orbita_route" if free else "no_free_https_port")
    if free:
        out["commands"] = {
            "backup": "tailscale serve status --json > serve-backup.json",
            "apply": "tailscale serve --bg --https=%d http://127.0.0.1:%d" % (free, local_port),
            "verify": "tailscale serve status",
            "rollback": "tailscale serve --https=%d off" % free,
        }
        out["https_url"] = ""          # só vira endereço válido depois que a rota existir
        out["planned_url"] = build_url(dns, free)
    return out


def validate_target(url, info):
    """O destino do botão só é aceito se for exatamente https://<DNS da máquina>[:porta Serve]/ ."""
    try:
        u = urlparse(url)
    except ValueError:
        return False
    if info.get("state") != READY or u.scheme != "https" or u.username or u.password:
        return False
    return (u.hostname or "").lower() == info["dns"] and (u.port or 443) == info["https_port"] and u.path in ("", "/") and not u.query


def collect(local_port, exe, run, timeout=8.0):
    """Lê (somente leitura) e devolve analyze(). `run(argv, timeout) -> (rc, out, err)`."""
    status = serve = None
    try:
        rc, out, _ = run([exe, "status", "--json"], timeout)
        if rc == 0:
            status = parse_status(out)
    except (OSError, TimeoutError, ValueError):
        status = None
    if status and status["backend"] == "Running":
        try:
            rc, out, _ = run([exe, "serve", "status", "--json"], timeout)
            if rc == 0:
                serve = parse_serve(out)
        except (OSError, TimeoutError, ValueError):
            serve = None
    return analyze(status, serve, local_port)
