"""P12 — endurecimento por ambiente (ALLOW_REGISTER, ALLOW_RESET_PASSWORD,
COOKIE_SECURE, CLAUDE_WEB_TOKEN / HIDE_TOKEN).

Rodar:  python -m pytest test_auth_hardening.py -q
Não precisa de servidor nem de Postgres (o módulo de DB é simulado).
"""
import asyncio
import importlib
import json
import subprocess
import sys

import claude_web as cw


class _URL:
    scheme = "http"


class _Client:
    def __init__(self, host):
        self.host = host


class _Req:
    def __init__(self, body=None, host="172.18.0.1", headers=None):
        self._body = body if body is not None else {}
        self.client = _Client(host)
        self.headers = headers or {}
        self.cookies = {}
        self.url = _URL()
        self.query_params = {}

    async def json(self):
        return self._body


def _run(coro):
    return asyncio.run(coro)


def _fake_db(monkeypatch, users):
    created = []

    async def count_users():
        return users

    async def get_user_by_email(e):
        return None

    async def create_user(email, name, pw, is_admin=False):
        created.append((email, is_admin))
        return {"id": 1, "email": email, "name": name, "is_admin": is_admin}

    async def create_user_session(*a, **k):
        return "sid123"

    async def touch_last_login(*a, **k):
        return None

    monkeypatch.setattr(cw._db, "db_enabled", lambda: True)
    monkeypatch.setattr(cw._db, "count_users", count_users)
    monkeypatch.setattr(cw._db, "get_user_by_email", get_user_by_email)
    monkeypatch.setattr(cw._db, "create_user", create_user)
    monkeypatch.setattr(cw._db, "create_user_session", create_user_session)
    monkeypatch.setattr(cw._db, "touch_last_login", touch_last_login)
    monkeypatch.setattr(cw._db, "validate_password", lambda p: None)
    return created


_OLD_TOKEN = "mlute-" + "7q2x9k"  # token legado removido (montado para não reaparecer no grep)
_NEW = {"email": "a@b.com", "name": "A", "password": "senha-forte-123"}


def test_register_default_fechado_com_usuarios(monkeypatch):
    """P49: cadastro desligado por padrao -> 403 quando ja existe usuario."""
    created = _fake_db(monkeypatch, users=3)
    monkeypatch.setattr(cw, "ALLOW_REGISTER", True)
    monkeypatch.setattr(cw, "ALLOW_SIGNUP", False)
    r = _run(cw.api_auth_register(_Req(_NEW)))
    assert r.status_code == 403 and not created


def test_register_aberto_quando_admin_permite(monkeypatch):
    created = _fake_db(monkeypatch, users=3)
    monkeypatch.setattr(cw, "ALLOW_REGISTER", True)
    monkeypatch.setattr(cw, "ALLOW_SIGNUP", True)
    r = _run(cw.api_auth_register(_Req(_NEW)))
    assert r.status_code == 200 and created


def test_register_env_proibe_mesmo_com_permitir_cadastro(monkeypatch):
    created = _fake_db(monkeypatch, users=3)
    monkeypatch.setattr(cw, "ALLOW_REGISTER", False)
    monkeypatch.setattr(cw, "ALLOW_SIGNUP", True)
    r = _run(cw.api_auth_register(_Req(_NEW)))
    assert r.status_code == 403 and not created


def test_register_fechado_depois_do_admin(monkeypatch):
    created = _fake_db(monkeypatch, users=1)
    monkeypatch.setattr(cw, "ALLOW_REGISTER", False)
    r = _run(cw.api_auth_register(_Req(_NEW)))
    assert r.status_code == 403
    assert not created


def test_register_fechado_ainda_cria_o_primeiro_admin(monkeypatch):
    created = _fake_db(monkeypatch, users=0)
    monkeypatch.setattr(cw, "ALLOW_REGISTER", False)
    r = _run(cw.api_auth_register(_Req(_NEW)))
    assert r.status_code == 200
    assert created == [("a@b.com", True)]


def test_reset_password_desativado(monkeypatch):
    _fake_db(monkeypatch, users=1)
    monkeypatch.setattr(cw, "ALLOW_RESET_PASSWORD", False)
    # mesmo vindo de localhost
    r = _run(cw.api_auth_reset_password(_Req({"email": "a@b.com", "new_password": "x"}, host="127.0.0.1")))
    assert r.status_code == 403
    assert "desativad" in json.loads(r.body)["error"]


def test_reset_password_default_continua_so_localhost(monkeypatch):
    _fake_db(monkeypatch, users=1)
    monkeypatch.setattr(cw, "ALLOW_RESET_PASSWORD", True)
    r = _run(cw.api_auth_reset_password(_Req({}, host="172.18.0.1")))
    assert r.status_code == 403
    assert "localhost" in json.loads(r.body)["error"]


def _cookie_header(resp):
    return " ".join(v.decode() for k, v in resp.raw_headers if k == b"set-cookie")


def test_cookie_secure_forcado(monkeypatch):
    from starlette.responses import JSONResponse
    monkeypatch.setattr(cw, "COOKIE_SECURE", True)
    resp = JSONResponse({})
    cw._set_auth_cookie(resp, _Req(), "sid")  # http puro, sem x-forwarded-proto
    assert "Secure" in _cookie_header(resp)


def test_cookie_secure_atras_de_https(monkeypatch):
    from starlette.responses import JSONResponse
    monkeypatch.setattr(cw, "COOKIE_SECURE", False)
    resp = JSONResponse({})
    cw._set_auth_cookie(resp, _Req(headers={"x-forwarded-proto": "https"}), "sid")
    assert "Secure" in _cookie_header(resp)


def test_cookie_sem_secure_no_http_local(monkeypatch):
    from starlette.responses import JSONResponse
    monkeypatch.setattr(cw, "COOKIE_SECURE", False)
    resp = JSONResponse({})
    cw._set_auth_cookie(resp, _Req(), "sid")
    assert "Secure" not in _cookie_header(resp)


def test_token_do_ambiente_e_banner_sem_token(tmp_path):
    """Subprocesso: CLAUDE_WEB_TOKEN vence o config; HIDE_TOKEN não vaza o token."""
    import os
    (tmp_path / "claude_web_config.json").write_text(json.dumps({"token": "TOKEN-VELHO-DO-CONFIG"}))
    env = dict(os.environ, CLAUDE_WEB_DATA_DIR=str(tmp_path), CLAUDE_WEB_TOKEN="novo-token-de-teste",
               CLAUDE_WEB_HIDE_TOKEN="true", DATABASE_URL="")
    code = ("import claude_web as c; c.load_config() if hasattr(c,'load_config') else None; "
            "print('TOK=' + c.TOKEN, 'HIDE=' + str(c.HIDE_TOKEN))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env=env, cwd=os.path.dirname(os.path.abspath(__file__)), timeout=120)
    assert "TOK=novo-token-de-teste" in out.stdout, out.stdout + out.stderr
    assert "TOKEN-VELHO-DO-CONFIG" not in out.stdout
    assert "HIDE=True" in out.stdout


def _run_import(tmp_path, extra_env=None):
    import os
    env = {k: v for k, v in os.environ.items() if k != "CLAUDE_WEB_TOKEN"}
    env.update(CLAUDE_WEB_DATA_DIR=str(tmp_path), DATABASE_URL="")
    env.update(extra_env or {})
    code = "import claude_web as c; print('TOK=' + c.TOKEN)"
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env,
                          cwd=os.path.dirname(os.path.abspath(__file__)), timeout=120)


def test_sem_env_gera_token_aleatorio_grava_e_reusa(tmp_path):
    a = _run_import(tmp_path)
    tok_a = [l for l in a.stdout.splitlines() if l.startswith("TOK=")][0][4:]
    assert len(tok_a) >= 24
    assert tok_a != _OLD_TOKEN            # nao existe mais token padrao
    f = tmp_path / "claude_web_token.txt"
    assert f.read_text().strip() == tok_a
    # o token gerado nunca vai para stderr/log (so o print controlado do teste)
    assert tok_a not in a.stderr
    assert tok_a not in "".join(p.read_text(errors="ignore") for p in tmp_path.glob("*.log"))
    b = _run_import(tmp_path)                  # segundo startup reusa o mesmo
    assert f"TOK={tok_a}" in b.stdout


def test_token_de_ambiente_nao_grava_arquivo(tmp_path):
    out = _run_import(tmp_path, {"CLAUDE_WEB_TOKEN": "token-de-ambiente-123"})
    assert "TOK=token-de-ambiente-123" in out.stdout
    assert not (tmp_path / "claude_web_token.txt").exists()


def test_codigo_nao_tem_token_padrao():
    import os
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude_web.py"), encoding="utf-8").read()
    assert _OLD_TOKEN not in src


# ── P49: "Manter conectado", contagem do rate-limit e "Permitir cadastro" ─────

def _login_db(monkeypatch):
    async def verify_password(e, p):
        return {"id": 1, "email": e, "name": "A", "is_admin": False} if p == "certa-1234" else None

    async def create_user_session(*a, **k):
        return "sid123"

    async def touch_last_login(*a, **k):
        return None
    monkeypatch.setattr(cw._db, "db_enabled", lambda: True)
    monkeypatch.setattr(cw._db, "verify_password", verify_password)
    monkeypatch.setattr(cw._db, "create_user_session", create_user_session)
    monkeypatch.setattr(cw._db, "touch_last_login", touch_last_login)
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def test_login_manter_conectado_cookie_de_30_dias(monkeypatch):
    _login_db(monkeypatch)
    r = _run(cw.api_auth_login(_Req({"email": "a@b.com", "password": "certa-1234"})))
    assert r.status_code == 200 and "Max-Age=2592000" in _cookie_header(r)


def test_login_sem_manter_conectado_cookie_de_sessao(monkeypatch):
    _login_db(monkeypatch)
    r = _run(cw.api_auth_login(_Req({"email": "a@b.com", "password": "certa-1234", "remember": False})))
    assert r.status_code == 200
    ck = _cookie_header(r)
    assert "auth_sid=sid123" in ck and "Max-Age" not in ck and "expires" not in ck.lower()


def test_login_bloqueio_devolve_retry_after(monkeypatch):
    _login_db(monkeypatch)
    for _ in range(cw._LOGIN_MAX_FAILS):
        r = _run(cw.api_auth_login(_Req({"email": "a@b.com", "password": "errada"})))
        assert r.status_code == 401
    r = _run(cw.api_auth_login(_Req({"email": "a@b.com", "password": "errada"})))
    assert r.status_code == 429
    assert json.loads(r.body)["retry_after"] > 0
    assert int(dict(r.headers)["retry-after"]) > 0
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def test_allow_signup_so_admin_e_persiste(monkeypatch, tmp_path):
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cw, "ALLOW_SIGNUP", False)
    monkeypatch.setattr(cw, "ALLOW_REGISTER", True)
    req = _Req({"enabled": True})
    req.state = type("S", (), {"user": {"id": 1, "is_admin": False}})()
    assert _run(cw.api_users_allow_signup(req)).status_code == 403
    req.state = type("S", (), {"user": {"id": 1, "is_admin": True}})()
    r = _run(cw.api_users_allow_signup(req))
    assert r.status_code == 200 and cw.ALLOW_SIGNUP is True and cw._signup_open()
    assert json.load(open(tmp_path / "claude_web_config.json", encoding="utf-8"))["allow_signup"] is True


# ── rc15: contrato 403 do gateway /api/ask* (Mnemo / bot do Telegram) ─────────
class _MwURL:
    def __init__(self, path):
        self.path = path
        self.scheme = "http"


class _MwState:
    pass


class _MwReq:
    def __init__(self, path, t=None):
        self.url = _MwURL(path)
        self.query_params = {"t": t} if t is not None else {}
        self.cookies = {}
        self.headers = {}
        self.client = _Client("127.0.0.1")
        self.state = _MwState()


def _mw(path, t=None):
    async def call_next(_r):
        return cw.JSONResponse({"ok": True}, status_code=200)
    r = _run(cw.auth_middleware(_MwReq(path, t), call_next))
    return r.status_code, json.loads(r.body)


def test_gateway_ask_sem_token_ou_errado_da_403_forbidden():
    for path in ("/api/ask", "/api/ask/stream", "/api/ask-image"):
        for t in (None, "errado", ""):
            assert _mw(path, t) == (403, {"error": "forbidden"}), (path, t)


def test_gateway_ask_com_token_legado_passa():
    for path in ("/api/ask", "/api/ask/stream", "/api/ask-image"):
        assert _mw(path, cw.TOKEN)[0] == 200


def test_outras_rotas_protegidas_continuam_401():
    assert _mw("/api/tabs", "errado") == (401, {"error": "não autenticado"})
    assert _mw("/api/asking", None)[0] == 401   # prefixo parecido, não é o gateway
