"""P54 — login atrás do túnel: cookie Secure só em https, IP real (CF-Connecting-IP só de
proxy confiável) no rate-limit/sessão/reset-password/"só local".

Rodar:  python -m pytest test_p54.py -q      (sem servidor nem Postgres)
"""
import asyncio
import ipaddress
import json

import claude_web as cw
from cw import client_ip as ci

GATEWAY = "172.16.13.1"          # o que o app enxerga de TODA conexão vinda do cloudflared
LAN = "192.168.1.50"              # cliente da rede de casa (peer não confiável)
TAILSCALE = "100.101.102.103"
USER_A = "8.8.8.8"
USER_B = "1.1.1.1"


class _URL:
    def __init__(self, scheme="http"):
        self.scheme = scheme


class _Client:
    def __init__(self, host):
        self.host = host


class _Req:
    """Request mínimo; headers em minúsculas (como o Starlette entrega via .get)."""
    def __init__(self, body=None, peer=GATEWAY, headers=None, scheme="http"):
        self._body = body or {}
        self.client = _Client(peer)
        self.headers = {k.lower(): v for k, v in (headers or {}).items()}
        self.cookies = {}
        self.url = _URL(scheme)
        self.query_params = {}
        self.state = type("S", (), {"user": None})()

    async def json(self):
        return self._body


def _run(c):
    return asyncio.run(c)


def _cookie(resp):
    return " | ".join(v for k, v in resp.raw_headers_as_str() if k == "set-cookie") if hasattr(resp, "raw_headers_as_str") \
        else " | ".join(v.decode() for k, v in resp.raw_headers if k == b"set-cookie")


def _trust_gateway(monkeypatch):
    monkeypatch.setattr(ci, "TRUSTED_PROXIES", ci.load_trusted_proxies("", GATEWAY))


def _login_db(monkeypatch, sessions=None):
    async def verify_password(e, p):
        return {"id": 2, "email": e, "name": "A", "is_admin": True} if p == "certa-1234" else None

    async def create_user_session(uid, ua, ip, *a, **k):
        if sessions is not None:
            sessions.append(ip)
        return "sid123"

    async def touch_last_login(*a, **k):
        return None
    monkeypatch.setattr(cw._db, "db_enabled", lambda: True)
    monkeypatch.setattr(cw._db, "verify_password", verify_password)
    monkeypatch.setattr(cw._db, "create_user_session", create_user_session)
    monkeypatch.setattr(cw._db, "touch_last_login", touch_last_login)
    monkeypatch.setattr(cw, "COOKIE_SECURE", False)
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def _login(email="a@b.com", pw="certa-1234", **kw):
    return _run(cw.api_auth_login(_Req({"email": email, "password": pw}, **kw)))


# ── cookie: Secure só quando a requisição chegou por https ───────────────────
def test_login_por_https_dominio_cookie_secure(monkeypatch):
    _login_db(monkeypatch)
    for hdr in ({"X-Forwarded-Proto": "https"}, {"CF-Visitor": '{"scheme":"https"}'}):
        r = _login(headers=hdr)
        assert r.status_code == 200
        c = _cookie(r)
        assert "auth_sid=" in c and "Secure" in c and "HttpOnly" in c and "SameSite=lax" in c, c


def test_login_por_http_tailscale_cookie_sem_secure(monkeypatch):
    _login_db(monkeypatch)
    for peer, hdr in ((TAILSCALE, {}), (LAN, {}), (GATEWAY, {"X-Forwarded-Proto": "http"}),
                      (GATEWAY, {"CF-Visitor": '{"scheme":"http"}'})):
        r = _login(peer=peer, headers=hdr)
        assert r.status_code == 200
        c = _cookie(r)
        assert "auth_sid=" in c and "Secure" not in c, (peer, hdr, c)


def test_cookie_secure_env_continua_forcando(monkeypatch):
    _login_db(monkeypatch)
    monkeypatch.setattr(cw, "COOKIE_SECURE", True)
    assert "Secure" in _cookie(_login(peer=TAILSCALE))


def test_cookie_legado_sid_tambem_segue_a_regra():
    assert cw._cookie_secure(_Req(headers={"X-Forwarded-Proto": "https"})) is True
    assert cw._cookie_secure(_Req(peer=TAILSCALE)) is False


# ── IP real e rate-limit ─────────────────────────────────────────────────────
def test_todos_aparecem_como_o_gateway_sem_cf_header_do_proxy(monkeypatch):
    _trust_gateway(monkeypatch)
    assert ci.client_ip(_Req(peer=GATEWAY)) == GATEWAY            # sem header: o próprio par


def test_cf_connecting_ip_vindo_do_proxy_local_vira_o_ip_real(monkeypatch):
    _trust_gateway(monkeypatch)
    assert ci.client_ip(_Req(peer=GATEWAY, headers={"CF-Connecting-IP": USER_A})) == USER_A
    assert ci.client_ip(_Req(peer="127.0.0.1", headers={"CF-Connecting-IP": USER_B})) == USER_B


def test_rate_limit_por_ip_real_dois_ips_diferentes(monkeypatch):
    _trust_gateway(monkeypatch)
    _login_db(monkeypatch)
    ha, hb = {"CF-Connecting-IP": USER_A}, {"CF-Connecting-IP": USER_B}
    for _ in range(cw._LOGIN_MAX_FAILS):
        assert _login(pw="errada", headers=ha).status_code == 401
    assert _login(pw="errada", headers=ha).status_code == 429           # A bloqueado...
    assert _login(pw="certa-1234", headers=ha).status_code == 429       # ...mesmo com a senha certa
    assert _login(pw="errada", headers=hb).status_code == 401           # B não é afetado
    assert _login(pw="certa-1234", headers=hb).status_code == 200       # e entra normalmente
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def test_sem_cf_header_o_limite_e_compartilhado_comportamento_antigo(monkeypatch):
    """Documenta a causa: sem IP real, A e B viram o mesmo cliente (o gateway)."""
    _trust_gateway(monkeypatch)
    _login_db(monkeypatch)
    for _ in range(cw._LOGIN_MAX_FAILS):
        _login(pw="errada")
    assert _login(pw="certa-1234").status_code == 429
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def test_sessao_grava_o_ip_real(monkeypatch):
    _trust_gateway(monkeypatch)
    sessions = []
    _login_db(monkeypatch, sessions)
    _login(headers={"CF-Connecting-IP": USER_A})
    _login(peer=TAILSCALE)
    assert sessions == [USER_A, TAILSCALE]


# ── CF-Connecting-IP forjado vindo de fora é ignorado ────────────────────────
def test_header_forjado_de_peer_nao_confiavel_e_ignorado(monkeypatch):
    _trust_gateway(monkeypatch)
    for peer in (LAN, TAILSCALE, "203.0.113.7", "9.9.9.9"):
        assert ci.client_ip(_Req(peer=peer, headers={"CF-Connecting-IP": USER_A})) == peer
        assert ci.client_ip(_Req(peer=peer, headers={"CF-Connecting-IP": "127.0.0.1"})) == peer


def test_forjar_header_nao_burla_o_rate_limit(monkeypatch):
    """Atacante da LAN troca o CF-Connecting-IP a cada tentativa: continua sendo UM cliente."""
    _trust_gateway(monkeypatch)
    _login_db(monkeypatch)
    for i in range(cw._LOGIN_MAX_FAILS):
        _login(pw="errada", peer=LAN, headers={"CF-Connecting-IP": f"8.8.{i}.{i + 1}"})
    assert _login(pw="errada", peer=LAN, headers={"CF-Connecting-IP": "8.8.200.200"}).status_code == 429
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def test_valor_invalido_ou_nao_publico_do_proxy_cai_no_par(monkeypatch):
    _trust_gateway(monkeypatch)
    for bad in ("lixo", "127.0.0.1", "::1", "10.0.0.5", "192.168.0.9", "", "8.8.8.8, 1.1.1.1"):
        got = ci.client_ip(_Req(peer=GATEWAY, headers={"CF-Connecting-IP": bad}))
        assert got == GATEWAY, (bad, got)


# ── reset-password e "só local" por IP real ──────────────────────────────────
def test_reset_password_atras_do_tunel_continua_so_local(monkeypatch):
    _trust_gateway(monkeypatch)
    monkeypatch.setattr(cw, "ALLOW_RESET_PASSWORD", True)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    body = {"email": "a@b.com", "new_password": "nova-senha-123"}
    # cloudflared no gateway: cliente real é público -> 403
    r = _run(cw.api_auth_reset_password(_Req(body, peer=GATEWAY, headers={"CF-Connecting-IP": USER_A})))
    assert r.status_code == 403
    # cloudflared rodando direto no host (peer 127.0.0.1) + IP público do header -> 403 (antes passava!)
    r = _run(cw.api_auth_reset_password(_Req(body, peer="127.0.0.1", headers={"CF-Connecting-IP": USER_A})))
    assert r.status_code == 403
    # header forjado "127.0.0.1" por quem está fora -> 403
    r = _run(cw.api_auth_reset_password(_Req(body, peer=LAN, headers={"CF-Connecting-IP": "127.0.0.1"})))
    assert r.status_code == 403
    # acesso local de verdade (127.0.0.1, sem header) passa da checagem de localhost (503 = sem banco)
    r = _run(cw.api_auth_reset_password(_Req(body, peer="127.0.0.1")))
    assert r.status_code == 503


def test_primeiro_admin_so_de_localhost(monkeypatch):
    _trust_gateway(monkeypatch)
    assert cw._is_local_request(_Req(peer="127.0.0.1")) is True
    assert cw._is_local_request(_Req(peer="::1")) is True
    assert cw._is_local_request(_Req(peer=GATEWAY, headers={"CF-Connecting-IP": USER_A})) is False
    assert cw._is_local_request(_Req(peer="127.0.0.1", headers={"CF-Connecting-IP": USER_A})) is False
    assert cw._is_local_request(_Req(peer=LAN, headers={"CF-Connecting-IP": "127.0.0.1"})) is False
    assert cw._is_local_request(_Req(peer=GATEWAY, headers={"CF-Connecting-IP": "127.0.0.1"})) is False


# ── gateway padrão do container e TRUSTED_PROXY_IPS ──────────────────────────
def test_gateway_lido_de_proc_net_route(tmp_path):
    f = tmp_path / "route"
    f.write_text("Iface\tDestination\tGateway\tFlags\tRefCnt\tUse\tMetric\tMask\n"
                 "eth0\t00000000\t010D10AC\t0003\t0\t0\t0\t00000000\n"
                 "eth0\t000D10AC\t00000000\t0001\t0\t0\t0\x00FFFFFF\n")
    assert ci._docker_gateway(str(f)) == "172.16.13.1"
    assert ci._docker_gateway(str(tmp_path / "nao-existe")) == ""


def test_trusted_proxy_ips_aceita_cidr_e_ignora_lixo():
    nets = ci.load_trusted_proxies("10.1.0.0/16, lixo, ,2001:db8::/32", "")
    assert ci.is_trusted_peer("127.0.0.1", nets) and ci.is_trusted_peer("10.1.2.3", nets)
    assert not ci.is_trusted_peer("10.2.0.1", nets) and not ci.is_trusted_peer("", nets)
    assert all(isinstance(n, (ipaddress.IPv4Network, ipaddress.IPv6Network)) for n in nets)
