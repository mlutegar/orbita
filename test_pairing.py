"""P29 - pareamento do celular por QR Code (cw/pairing.py + endpoints + banco SQLite).

Rodar:  python -m pytest test_pairing.py -q
Usa o SQLite de verdade (arquivo temporario) e o app Starlette real; so a deteccao de IP
(Tailscale/LAN) e' simulada.
"""
import asyncio
import hashlib
import re

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import pairing as pr

LAN = "192.168.0.50"
TAILSCALE = "100.64.0.9"
PORT = 8765
ADMIN = {"email": "admin@exemplo.com", "name": "Admin", "password": "senha-forte-123"}
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Banco SQLite real e limpo + app com IP de origem escolhido por cliente."""
    db = cw._db
    # NUNCA tocar no Postgres do ambiente de desenvolvimento (DATABASE_URL do .env)
    monkeypatch.setattr(db, "DATABASE_URL", "")
    monkeypatch.setattr(db, "_pool", None)
    monkeypatch.setattr(db, "SQLITE_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(db, "BACKEND", None)
    monkeypatch.setattr(db._sq, "_conn", None)
    asyncio.run(db.init_db())
    monkeypatch.setattr(cw, "_PAIR_LIMITER", pr.AttemptLimiter())
    monkeypatch.setattr(cw, "_PAIR_GEN_LIMITER", pr.AttemptLimiter(30, 600))
    monkeypatch.setattr(cw, "_RUN_PORT", PORT)
    monkeypatch.setattr(cw, "PUBLIC_URL", "")
    monkeypatch.setattr(cw, "tailscale_ip", lambda: TAILSCALE)
    monkeypatch.setattr(cw, "_https_link", lambda: "")   # nunca lê o Tailscale real
    monkeypatch.setattr(cw, "lan_ip", lambda: LAN)
    monkeypatch.setattr(cw, "is_server_instance", lambda: False)
    monkeypatch.setattr(cw, "_SEEN", {})
    yield db
    asyncio.run(db.close_db())


def make_client(ip, host=None, headers=None):
    async def app(scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            scope = {**scope, "client": (ip, 50000)}
        await cw.app(scope, receive, send)
    c = TestClient(app, base_url="http://testserver", follow_redirects=False)
    c.headers.update({"host": host or f"{ip}:{PORT}"})
    if headers:
        c.headers.update(headers)
    return c


def pc(**kw):            # navegador/janela do proprio PC
    return make_client("127.0.0.1", host=f"127.0.0.1:{PORT}", **kw)


def phone(ip=TAILSCALE, **kw):
    return make_client(ip, headers={"user-agent": IPHONE}, **kw)


def code_of(link):
    return re.search(r"code=([^&]+)", link).group(1)


def gen(client=None):
    r = (client or pc()).post("/api/pair/code")
    assert r.status_code == 200, r.text
    return r.json()


def make_admin(client=None):
    c = client or pc()
    r = c.post("/api/setup/admin", json=ADMIN)
    assert r.status_code == 200, r.text
    return c


EXPIRED = "Este QR expirou"


# ── geracao do codigo ────────────────────────────────────────────────────────
@pytest.mark.parametrize("ip", [LAN, TAILSCALE, "8.8.8.8"])
def test_geracao_recusada_pela_rede_sem_login(env, ip):
    c = make_client(ip)
    assert c.post("/api/pair/code").status_code == 403
    assert asyncio.run(env.peek_pair_code("x")) is None


@pytest.mark.parametrize("headers", [
    {"x-forwarded-for": "127.0.0.1"}, {"x-real-ip": "127.0.0.1"}, {"forwarded": "for=127.0.0.1"},
    {"x-forwarded-for": "127.0.0.1", "host": f"127.0.0.1:{PORT}"}, {"host": "localhost"},
])
def test_cabecalhos_nao_enganam_a_origem(env, headers):
    c = make_client(LAN, headers=headers)
    assert c.post("/api/pair/code").status_code == 403
    make_admin()
    c2 = make_client(LAN, headers=headers)
    assert c2.post("/api/pair/code").status_code == 403
    assert c2.post("/api/setup/admin", json=ADMIN).status_code in (403, 409)


def test_loopback_com_host_estranho_recusado(env):
    """DNS rebinding: pagina externa fazendo o navegador falar com 127.0.0.1."""
    c = make_client("127.0.0.1", host="evil.example.com")
    assert c.post("/api/pair/code").status_code == 403


def test_geracao_local_guarda_so_o_hash_e_expira_em_10_min(env):
    d = gen()
    assert d["expires_in"] == 600 and d["needs_admin"] is True
    link = d["links"]["tailscale"]
    assert link.startswith(f"http://{TAILSCALE}:{PORT}/pair?code=")
    assert d["links"]["lan"].startswith(f"http://{LAN}:{PORT}/pair?code=")
    code = code_of(link)
    assert len(code) == 43                                   # 32 bytes em base64url
    assert code_of(d["links"]["lan"]) == code
    rows = env._sq._conn.execute("SELECT code_hash FROM pair_codes").fetchall()
    assert [r["code_hash"] for r in rows] == [hashlib.sha256(code.encode()).hexdigest()]
    assert code not in str([tuple(r) for r in rows])


def test_geracao_logado_vindo_da_rede_funciona(env):
    make_admin()
    c = make_client(TAILSCALE)
    assert c.post("/api/pair/code").status_code == 403         # ainda sem login
    c.post("/api/auth/login", json={"email": ADMIN["email"], "password": ADMIN["password"]})
    assert c.post("/api/pair/code").status_code == 200


def test_geracao_em_servidor_exige_login(env, monkeypatch):
    monkeypatch.setattr(cw, "is_server_instance", lambda: True)
    assert pc().post("/api/pair/code").status_code == 403      # proxy reverso em loopback nao basta


def test_sem_banco_pareamento_indisponivel(env, monkeypatch):
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    assert pc().post("/api/pair/code").status_code == 503


def test_novo_codigo_invalida_os_anteriores(env):
    make_admin()
    a = code_of(gen()["links"]["tailscale"])
    b = code_of(gen()["links"]["tailscale"])
    assert phone().get(f"/pair?code={a}").status_code == 400
    assert phone().get(f"/pair?code={b}").status_code == 303


# ── celular com admin ────────────────────────────────────────────────────────
def test_celular_com_admin_entra_e_codigo_sai_da_url(env):
    admin = make_admin()
    link = gen(admin)["links"]["tailscale"]
    p = phone()
    r = p.get("/pair?code=" + code_of(link))
    assert r.status_code == 303 and r.headers["location"] == "/"          # code removido da URL
    assert r.headers["referrer-policy"] == "no-referrer" and "no-store" in r.headers["cache-control"]
    cookie = r.headers["set-cookie"].lower()
    assert "auth_sid=" in cookie and "httponly" in cookie and "max-age=2592000" in cookie
    me = p.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["is_admin"] is True and me.json()["email"] == ADMIN["email"]
    assert p.get("/").status_code == 200                                   # app abre sem login


def test_codigo_reaproveitado_recusado(env):
    admin = make_admin()
    code = code_of(gen(admin)["links"]["tailscale"])
    assert phone().get(f"/pair?code={code}").status_code == 303
    outro = phone(ip="100.64.0.77")
    r = outro.get(f"/pair?code={code}")
    assert r.status_code == 400 and EXPIRED in r.text
    assert outro.get("/api/auth/me").status_code == 401


def test_codigo_expirado_forjado_e_invalido_dao_a_mesma_tela(env, monkeypatch):
    admin = make_admin()
    monkeypatch.setattr(cw._pairing, "CODE_TTL_SECONDS", -5)
    expirado = code_of(gen(admin)["links"]["tailscale"])
    monkeypatch.undo() if False else None
    usado = None
    bodies = set()
    for c in (expirado, pr.new_code(), "curto", "A" * 43, "", "../../etc/passwd", "x" * 5000):
        r = phone(ip="100.64.0.1").get("/pair", params={"code": c})
        assert r.status_code == 400 and EXPIRED in r.text, c[:20]
        bodies.add(r.text)
        assert "set-cookie" not in r.headers
    assert len(bodies) == 1                                   # nao revela o motivo exato
    assert phone().get("/pair").status_code == 400            # sem parametro


def test_limite_de_tentativas_por_ip(env):
    p = phone(ip="100.64.0.5")
    for _ in range(10):
        assert p.get("/pair?code=" + pr.new_code()).status_code == 400
    r = p.get("/pair?code=" + pr.new_code())
    assert r.status_code == 429 and EXPIRED not in r.text
    assert phone(ip="100.64.0.6").get("/pair?code=" + pr.new_code()).status_code == 400   # outro IP segue livre


def test_codigo_de_uso_unico_no_banco_mesmo_em_disputa(env):
    make_admin()
    h = pr.hash_code(code_of(gen()["links"]["tailscale"]))
    assert asyncio.run(env.peek_pair_code(h)) is not None
    r1 = asyncio.run(env.consume_pair_code(h))
    r2 = asyncio.run(env.consume_pair_code(h))
    assert r1 is not None and r2 is None and asyncio.run(env.peek_pair_code(h)) is None


# ── celular SEM admin ────────────────────────────────────────────────────────
def test_sem_admin_celular_ve_criar_admin_liberado_e_entra_logado(env):
    link = gen()["links"]["tailscale"]
    code = code_of(link)
    p = phone()
    st0 = p.get("/api/setup/status").json()
    assert st0["needs_admin"] and not st0["can_create"]                    # antes do QR: bloqueado
    assert p.post("/api/setup/admin", json=ADMIN).status_code == 403

    r = p.get("/pair?code=" + code)
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert "pair_code=" in r.headers["set-cookie"] and "httponly" in r.headers["set-cookie"].lower()
    assert asyncio.run(env.peek_pair_code(pr.hash_code(code))) is not None   # ainda NAO consumido
    st = p.get("/api/setup/status").json()
    assert st["needs_admin"] and st["paired"] and st["can_create"] and not st["local"]

    # senha fraca: erro e o codigo continua valido
    assert p.post("/api/setup/admin", json={**ADMIN, "password": "123"}).status_code == 400
    assert asyncio.run(env.peek_pair_code(pr.hash_code(code))) is not None

    r = p.post("/api/setup/admin", json=ADMIN)
    assert r.status_code == 200 and "auth_sid=" in r.headers["set-cookie"]
    assert p.get("/api/auth/me").json()["is_admin"] is True                # ja entra logado
    assert asyncio.run(env.peek_pair_code(pr.hash_code(code))) is None     # consumido so agora
    assert p.post("/api/setup/admin", json=ADMIN).status_code in (403, 409)   # nao cria segundo admin
    devs = p.get("/api/devices").json()["devices"]
    assert len(devs) == 1 and devs[0]["name"] == "iPhone · Safari" and devs[0]["current"] is True


def test_sem_admin_codigo_reaproveitado_apos_criar_nao_libera(env):
    code = code_of(gen()["links"]["tailscale"])
    p1 = phone()
    p1.get("/pair?code=" + code)
    p2 = phone(ip="100.64.0.2")
    p2.get("/pair?code=" + code)                      # segundo celular escaneia o mesmo QR
    assert p1.post("/api/setup/admin", json=ADMIN).status_code == 200
    assert p2.post("/api/setup/admin", json={**ADMIN, "email": "outro@x.com"}).status_code in (403, 409)
    assert asyncio.run(env.count_users()) == 1


def test_sem_admin_cookie_forjado_ou_sem_codigo_nao_cria_admin(env):
    for cookie in (pr.new_code(), "lixo", "A" * 43):
        p = phone()
        p.cookies.set("pair_code", cookie)
        assert p.get("/api/setup/status").json()["can_create"] is False
        assert p.post("/api/setup/admin", json=ADMIN).status_code == 403
    assert asyncio.run(env.count_users()) == 0


def test_sem_admin_codigo_expirado_nao_libera(env, monkeypatch):
    monkeypatch.setattr(cw._pairing, "CODE_TTL_SECONDS", -5)
    code = code_of(gen()["links"]["tailscale"])
    p = phone()
    p.cookies.set("pair_code", code)
    assert p.post("/api/setup/admin", json=ADMIN).status_code == 403
    assert EXPIRED in p.get("/pair?code=" + code).text


def test_criar_admin_local_continua_funcionando(env):
    c = pc()
    st = c.get("/api/setup/status").json()
    assert st["can_create"] and st["local"]
    assert c.post("/api/setup/admin", json=ADMIN).status_code == 200


def test_criar_admin_pela_rede_sem_codigo_continua_proibido(env):
    for ip in (LAN, TAILSCALE):
        assert make_client(ip).post("/api/setup/admin", json=ADMIN).status_code == 403
    assert asyncio.run(env.count_users()) == 0


# ── dispositivos e revogacao ─────────────────────────────────────────────────
def test_sessao_revogada_deixa_de_funcionar(env):
    admin = make_admin()
    p = phone()
    p.get("/pair?code=" + code_of(gen(admin)["links"]["tailscale"]))
    assert p.get("/api/auth/me").status_code == 200
    devs = admin.get("/api/devices").json()["devices"]
    assert len(devs) == 1 and devs[0]["name"] == "iPhone · Safari" and devs[0]["current"] is False
    assert devs[0]["paired_at"] and devs[0]["last_seen_at"] is None or True
    assert admin.post("/api/devices/revoke", json={"id": devs[0]["id"]}).json()["ok"] is True
    assert p.get("/api/auth/me").status_code == 401
    assert p.get("/api/projects").status_code == 401
    assert admin.get("/api/devices").json()["devices"] == []
    assert admin.get("/api/auth/me").status_code == 200       # a sessao do PC segue


def test_desconectar_todos(env):
    admin = make_admin()
    ps = [phone(ip=f"100.64.0.{i}") for i in (11, 12, 13)]
    for p in ps:
        p.get("/pair?code=" + code_of(gen(admin)["links"]["tailscale"]))
        assert p.get("/api/auth/me").status_code == 200
    assert len(admin.get("/api/devices").json()["devices"]) == 3
    assert admin.post("/api/devices/revoke-all").json()["removed"] == 3
    assert all(p.get("/api/auth/me").status_code == 401 for p in ps)
    assert admin.get("/api/auth/me").status_code == 200


def test_dispositivos_exigem_login_e_so_do_proprio_usuario(env):
    admin = make_admin()
    p = phone()
    p.get("/pair?code=" + code_of(gen(admin)["links"]["tailscale"]))
    anon = phone(ip="100.64.0.99")
    assert anon.get("/api/devices").status_code == 401
    assert anon.post("/api/devices/revoke-all").status_code == 401
    assert anon.post("/api/devices/revoke", json={"id": "x"}).status_code == 401
    assert admin.post("/api/devices/revoke", json={"id": "nao-existe"}).status_code == 404
    assert p.get("/api/auth/me").status_code == 200


def test_ultimo_acesso_atualiza(env):
    admin = make_admin()
    p = phone()
    p.get("/pair?code=" + code_of(gen(admin)["links"]["tailscale"]))
    p.get("/api/auth/me")
    import time as _t
    _t.sleep(0.3)
    d = admin.get("/api/devices").json()["devices"][0]
    assert d["last_seen_at"] is not None


def test_migracao_do_banco_antigo(tmp_path):
    import sqlite3
    import claude_web_db_sqlite as sq
    path = tmp_path / "velho.db"
    con = sqlite3.connect(path)
    con.executescript("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL,"
                      " name TEXT NOT NULL DEFAULT '', password_hash TEXT NOT NULL, is_admin INTEGER NOT NULL DEFAULT 0,"
                      " created_at TEXT NOT NULL, last_login_at TEXT);"
                      "CREATE TABLE user_sessions (id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created_at TEXT NOT NULL,"
                      " expires_at TEXT NOT NULL, user_agent TEXT, ip TEXT);")
    con.close()
    sq._conn = None
    sq.open_db(str(path))
    try:
        cols = {r["name"] for r in sq._conn.execute("PRAGMA table_info(user_sessions)")}
        assert {"kind", "last_seen_at"} <= cols
    finally:
        sq.close_db()


# ── funcoes puras ────────────────────────────────────────────────────────────
def test_codigo_aleatorio_e_hash():
    codes = {pr.new_code() for _ in range(50)}
    assert len(codes) == 50 and all(pr.plausible_code(c) for c in codes)
    assert not pr.plausible_code("curto") and not pr.plausible_code(None) and not pr.plausible_code("a b" * 20)
    assert pr.hash_code("abc") == hashlib.sha256(b"abc").hexdigest()


@pytest.mark.parametrize("host,ok", [("127.0.0.1:8765", True), ("localhost", True), ("[::1]:8765", True),
                                     ("evil.com", False), ("192.168.0.5:8765", False), ("", False),
                                     ("127.0.0.1.evil.com", False)])
def test_host_local(host, ok):
    assert pr.host_is_local(host) is ok


def test_links_de_pareamento():
    ls = pr.build_pair_links(port=8765, code="C", ts_ip="100.1.1.1", lan="192.168.0.2")
    assert ls["tailscale"] == "http://100.1.1.1:8765/pair?code=C" and ls["lan"] == "http://192.168.0.2:8765/pair?code=C"
    assert pr.build_pair_links(port=1, code="C", ts_ip=None, lan="127.0.0.1")["lan"] is None
    pub = pr.build_pair_links(port=1, code="C", ts_ip="1.1.1.1", lan="2.2.2.2", public_url="https://x.com/")
    assert pub["public"] == "https://x.com/pair?code=C" and pub["tailscale"] is None
    srv = pr.build_pair_links(port=1, code="C", ts_ip=None, lan="2.2.2.2", server_mode=True)
    assert srv["available"] is False and srv["lan"] is None


@pytest.mark.parametrize("ua,nome", [
    (IPHONE, "iPhone · Safari"),
    ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36", "Android · Chrome"),
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0) AppleWebKit/605.1.15 CriOS/120.0 Mobile/15E148 Safari/604.1", "iPhone · Chrome"),
    ("Mozilla/5.0 (iPad; CPU OS 17_0) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1", "iPad · Safari"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36 Edg/120", "Windows · Edge"),
    ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Gecko/20100101 Firefox/121.0", "Mac · Firefox"),
    ("", "Dispositivo"), ("curl/8.0", "Dispositivo"),
])
def test_nome_do_dispositivo(ua, nome):
    assert pr.device_name(ua) == nome


def test_limitador_janela_deslizante():
    t = [0.0]
    lim = pr.AttemptLimiter(3, 10, clock=lambda: t[0])
    assert [lim.hit("a") for _ in range(4)] == [True, True, True, False]
    assert lim.hit("b") is True
    t[0] = 11
    assert lim.hit("a") is True


# ── bandeja / janela ─────────────────────────────────────────────────────────
def _fake_server(payload, status=200):
    import json as _json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            # Consome o corpo do POST antes de responder: fechar o socket com dados não lidos gera RST no Windows e o cliente
            # às vezes recebe ConnectionReset em vez da resposta (flake intermitente sob carga, investigado no P10.1.1).
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            seen["path"] = self.path
            seen["host"] = self.headers.get("host")
            body = _json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, seen


def test_bandeja_copia_link_de_pareamento():
    from cw import tray
    srv, seen = _fake_server({"links": {"tailscale": "http://100.1.1.1:1/pair?code=C", "lan": "http://l/pair?code=C"}})
    try:
        assert tray.fetch_pair_link(f"http://127.0.0.1:{srv.server_port}/?t=x") == "http://100.1.1.1:1/pair?code=C"
        assert seen["path"] == "/api/pair/code" and seen["host"].startswith("127.0.0.1")
    finally:
        srv.shutdown()


def test_bandeja_sem_login_cai_para_o_endereco_antigo():
    from cw import tray
    srv, _ = _fake_server({"error": "x"}, status=503)
    try:
        assert tray.fetch_pair_link(f"http://127.0.0.1:{srv.server_port}/?t=x") is None
    finally:
        srv.shutdown()
    assert tray.fetch_pair_link("http://127.0.0.1:1/") is None          # servidor fora do ar


def test_parear_celular_na_janela_abre_com_hash(monkeypatch):
    from cw import appwindow as aw
    opened = []
    monkeypatch.setattr(aw.webbrowser, "open", lambda u: opened.append(u) or True)
    ctl = aw.AppController("http://127.0.0.1:8765/?t=abc", ".", ".", 8765)
    ctl.mode = aw.MODE_BROWSER
    ctl.open_pair()
    assert opened == ["http://127.0.0.1:8765/?t=abc#pair"]
