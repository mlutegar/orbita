"""Tela 'criar administrador': so e aceita de loopback (request.client.host).

Rodar:  python -m pytest test_setup_admin.py -q
Usa o app real (Starlette TestClient) com SQLite temporario. O TestClient
permite escolher o IP de origem da conexao (client=(host, porta)); os headers
X-Forwarded-For / Host / X-Real-IP NAO podem mudar o resultado.
"""
import asyncio

import pytest
from starlette.testclient import TestClient

import claude_web as cw
import claude_web_db as db

ADMIN = {"email": "dono@exemplo.com", "name": "Dono", "password": "senha-forte-1"}


@pytest.fixture()
def make_client(tmp_path):
    clients = []

    def _make(host):
        # Esta versao do TestClient nao aceita client=...; um wrapper ASGI fixa o
        # IP de origem da conexao (o mesmo campo que o uvicorn preenche).
        async def app(scope, receive, send):
            if scope["type"] in ("http", "websocket"):
                scope = {**scope, "client": (host, 50000)}
            await cw.app(scope, receive, send)

        c = TestClient(app, base_url="http://testserver")
        clients.append(c)
        return c

    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "setup.db")
    cw._db.DATABASE_URL = ""
    cw._db.SQLITE_PATH = str(tmp_path / "setup.db")
    yield _make
    for c in clients:
        c.close()


def _with_app(make_client, host, fn):
    """Roda fn(client). Sem lifespan do app (lento e irrelevante aqui): o banco
    SQLite e aberto/fechado diretamente."""
    asyncio.run(cw._db.init_db())
    try:
        return fn(make_client(host))
    finally:
        asyncio.run(cw._db.close_db())


LOCAL_HOSTS = ["127.0.0.1", "::1"]
# IP do Tailscale (CGNAT 100.64/10), IP da rede de casa e um IP publico.
REMOTE_HOSTS = ["100.101.102.103", "192.168.0.15", "10.0.0.7", "203.0.113.9",
                "fd7a:115c:a1e0::1", "127.0.0.2", "localhost"]


@pytest.mark.parametrize("host", LOCAL_HOSTS)
def test_local_pode_criar_admin(make_client, host):
    def run(c):
        st = c.get("/api/setup/status").json()
        assert {k: st[k] for k in ("needs_admin", "local", "paired", "can_create")} == {"needs_admin": True, "local": True, "paired": False, "can_create": True}
        r = c.post("/api/setup/admin", json=ADMIN)
        assert r.status_code == 200, r.text
        assert r.json()["user"]["is_admin"] is True
        assert "auth_sid" in r.cookies
        # depois de criado, a tela deixa de ser necessaria e nao cria 2o admin
        assert c.get("/api/setup/status").json()["needs_admin"] is False
        r2 = c.post("/api/setup/admin", json={**ADMIN, "email": "outro@x.com"})
        assert r2.status_code == 409
    _with_app(make_client, host, run)


@pytest.mark.parametrize("host", REMOTE_HOSTS)
def test_remoto_e_recusado(make_client, host):
    def run(c):
        st = c.get("/api/setup/status").json()
        assert {k: st[k] for k in ("needs_admin", "local", "paired", "can_create")} == {"needs_admin": True, "local": False, "paired": False, "can_create": False}
        r = c.post("/api/setup/admin", json=ADMIN)
        assert r.status_code == 403
        assert "auth_sid" not in r.cookies
        # o registro generico tambem nao pode virar bootstrap do admin remoto
        r = c.post("/api/auth/register", json=ADMIN)
        assert r.status_code == 403
        assert asyncio.run(_count()) == 0
    _with_app(make_client, host, run)


async def _count():
    return await cw._db.count_users()


@pytest.mark.parametrize("host", REMOTE_HOSTS[:4])
@pytest.mark.parametrize("headers", [
    {"X-Forwarded-For": "127.0.0.1"},
    {"X-Forwarded-For": "::1", "X-Real-IP": "127.0.0.1"},
    {"Forwarded": "for=127.0.0.1;host=localhost"},
    {"Host": "localhost"},
    {"Host": "127.0.0.1:8765", "X-Forwarded-Host": "localhost"},
])
def test_headers_forjados_nao_enganam(make_client, host, headers):
    def run(c):
        assert c.get("/api/setup/status", headers=headers).json()["local"] is False
        r = c.post("/api/setup/admin", json=ADMIN, headers=headers)
        assert r.status_code == 403
        r = c.post("/api/auth/register", json=ADMIN, headers=headers)
        assert r.status_code == 403
    _with_app(make_client, host, run)


def test_tailscale_ip_real_detectado_e_recusado(make_client):
    """Usa o IP de Tailscale/LAN que o proprio app detectou nesta maquina."""
    ips = [ip for ip in {getattr(cw, "TS_IP", None), getattr(cw, "LAN_IP", None)}
           if ip and ip not in ("127.0.0.1", "::1")]
    if not ips:
        pytest.skip("sem IP de LAN/Tailscale detectado")
    for ip in ips:
        def run(c):
            assert c.post("/api/setup/admin", json=ADMIN).status_code == 403
        _with_app(make_client, ip, run)


def test_validacao_local(make_client):
    def run(c):
        assert c.post("/api/setup/admin", json={**ADMIN, "email": "x"}).status_code == 400
        assert c.post("/api/setup/admin", json={**ADMIN, "password": "curta"}).status_code == 400
        assert c.post("/api/setup/admin", content="nao-json").status_code == 400
        assert asyncio.run(_count()) == 0
    _with_app(make_client, "127.0.0.1", run)


def test_apos_admin_remoto_nao_cria_via_setup(make_client):
    def run(c):
        assert c.post("/api/setup/admin", json=ADMIN).status_code == 200
    _with_app(make_client, "127.0.0.1", run)
    # reabre (mesmo SQLite): remoto agora recebe 409/403, nunca cria
    def run2(c):
        r = c.post("/api/setup/admin", json={**ADMIN, "email": "z@z.com"})
        assert r.status_code == 403
    _with_app(make_client, "100.101.102.103", run2)
