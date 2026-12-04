"""P56 — Administração dentro de Configurações: rotas /api/users* e /api/admin/gateway.

Rodar:  python -m pytest test_p56.py -q     (SQLite real em pasta temporária; sem servidor nem Postgres)
"""
import asyncio
import json

import pytest

import claude_web as cw


class _Req:
    def __init__(self, body=None, user=None):
        self._body = body if body is not None else {}
        self.state = type("S", (), {"user": user})()
        self.cookies = {}
        self.query_params = {}

    async def json(self):
        return self._body


def _run(c):
    return asyncio.run(c)


def _j(r):
    return json.loads(r.body)


@pytest.fixture()
def db(tmp_path):
    d = cw._db
    old = (d.SQLITE_PATH, d.BACKEND, d.DATABASE_URL)
    d.DATABASE_URL = ""
    d.SQLITE_PATH = str(tmp_path / "t.db")
    d.BACKEND = None
    assert asyncio.run(d.init_db(""))
    yield d
    asyncio.run(d.close_db())
    d.SQLITE_PATH, d.BACKEND, d.DATABASE_URL = old


def _mk(db, email, admin=False, pw="senha-boa-123"):
    return _run(db.create_user(email, email.split("@")[0], pw, is_admin=admin))


def test_usuario_comum_leva_403_em_todas_as_rotas(db):
    _mk(db, "adm@x.com", True)
    ana = _mk(db, "ana@x.com")
    for fn, body in [(cw.api_users_list, {}), (cw.api_users_create, {"email": "z@x.com", "password": "senha-boa-123"}),
                     (cw.api_users_delete, {"id": 1}), (cw.api_users_set_admin, {"id": 1, "is_admin": False}),
                     (cw.api_users_allow_signup, {"enabled": True}),
                     (cw.api_users_reset_password, {"id": 1, "password": "senha-boa-123"}),
                     (cw.api_users_end_sessions, {"id": 1}), (cw.api_admin_gateway, {})]:
        r = _run(fn(_Req(body, user=ana)))
        assert r.status_code == 403, fn.__name__
    assert _run(cw.api_users_list(_Req({}, user=None))).status_code == 403


def test_admin_cria_e_senha_curta_e_recusada(db):
    adm = _mk(db, "adm@x.com", True)
    r = _run(cw.api_users_create(_Req({"email": "n@x.com", "name": "N", "password": "curta"}, user=adm)))
    assert r.status_code == 400 and "8" in _j(r)["error"]
    r = _run(cw.api_users_create(_Req({"email": "n@x.com", "name": "N", "password": "senha-boa-123", "is_admin": False}, user=adm)))
    assert r.status_code == 200
    out = _j(r)
    assert out["user"]["email"] == "n@x.com" and "password" not in json.dumps(out)
    r = _run(cw.api_users_create(_Req({"email": "n@x.com", "password": "senha-boa-123"}, user=adm)))
    assert r.status_code == 409
    listed = _j(_run(cw.api_users_list(_Req(user=adm))))["users"]
    assert {u["email"] for u in listed} == {"adm@x.com", "n@x.com"}


def test_nao_remove_nem_rebaixa_o_ultimo_admin(db):
    a1 = _mk(db, "a1@x.com", True)
    ana = _mk(db, "ana@x.com")
    # ana (comum) não tem poder; a1 não se remove/rebaixa
    assert _run(cw.api_users_delete(_Req({"id": a1["id"]}, user=a1))).status_code == 400
    assert _run(cw.api_users_set_admin(_Req({"id": a1["id"], "is_admin": False}, user=a1))).status_code == 400
    # a1 promove ana; agora há 2 admins
    assert _run(cw.api_users_set_admin(_Req({"id": ana["id"], "is_admin": True}, user=a1))).status_code == 200
    ana["is_admin"] = True
    # token legado (id 0) tentando remover um admin quando só resta 1 -> recusa
    assert _run(cw.api_users_set_admin(_Req({"id": ana["id"], "is_admin": False}, user=a1))).status_code == 200
    legacy = {"id": 0, "email": "local", "name": "Admin", "is_admin": True}
    r = _run(cw.api_users_delete(_Req({"id": a1["id"]}, user=legacy)))
    assert r.status_code == 400 and "administrador" in _j(r)["error"]
    r = _run(cw.api_users_set_admin(_Req({"id": a1["id"], "is_admin": False}, user=legacy)))
    assert r.status_code == 400
    assert any(u["id"] == a1["id"] for u in _run(db.list_users()))
    # remover o comum continua possível
    assert _run(cw.api_users_delete(_Req({"id": ana["id"]}, user=legacy))).status_code == 200


def test_redefinir_senha_e_encerrar_sessoes(db):
    adm = _mk(db, "adm@x.com", True)
    ana = _mk(db, "ana@x.com", pw="senha-antiga-1")
    _run(db.create_user_session(ana["id"], "ua", "1.2.3.4"))
    _run(db.create_user_session(ana["id"], "ua", "1.2.3.5"))
    assert {u["email"]: u["active_sessions"] for u in _run(db.list_users())}["ana@x.com"] == 2
    # senha curta recusada; a própria senha não passa por aqui
    assert _run(cw.api_users_reset_password(_Req({"id": ana["id"], "password": "curta"}, user=adm))).status_code == 400
    assert _run(cw.api_users_reset_password(_Req({"id": adm["id"], "password": "senha-boa-123"}, user=adm))).status_code == 400
    assert _run(cw.api_users_reset_password(_Req({"id": 999, "password": "senha-boa-123"}, user=adm))).status_code == 404
    r = _run(cw.api_users_reset_password(_Req({"id": ana["id"], "password": "senha-nova-456"}, user=adm)))
    assert r.status_code == 200 and _j(r)["sessions_ended"] == 2
    assert _run(db.verify_password("ana@x.com", "senha-antiga-1")) is None
    assert _run(db.verify_password("ana@x.com", "senha-nova-456"))
    # encerrar sessões
    _run(db.create_user_session(ana["id"], "ua", "1.2.3.4"))
    r = _run(cw.api_users_end_sessions(_Req({"id": ana["id"]}, user=adm)))
    assert r.status_code == 200 and _j(r)["sessions_ended"] == 1
    assert _run(cw.api_users_end_sessions(_Req({"id": adm["id"]}, user=adm))).status_code == 400
    assert _run(cw.api_users_end_sessions(_Req({"id": 999}, user=adm))).status_code == 404


def test_gateway_so_ultimos_4_e_so_admin(db, monkeypatch):
    adm = _mk(db, "adm@x.com", True)
    monkeypatch.setattr(cw, "TOKEN", "segredo-ABCDEFGH-wxyz")
    d = _j(_run(cw.api_admin_gateway(_Req(user=adm))))
    assert (d["legacy_active"], d["legacy_last4"], d["per_consumer"]) == (True, "wxyz", False)   # P63: + modelo padrão e apelidos
    assert "segredo" not in json.dumps(d)
    monkeypatch.setattr(cw, "TOKEN", "")
    assert _j(_run(cw.api_admin_gateway(_Req(user=adm))))["legacy_active"] is False


def test_auth_me_traz_is_admin(db):
    adm = _mk(db, "adm@x.com", True)
    r = _run(cw.api_auth_me(type("R", (), {"state": type("S", (), {"user": adm})(), "cookies": {}, "query_params": {}})()))
    # sem cookie de sessão, /me não autentica; o campo existe na rota autenticada pelo token legado
    assert r.status_code == 401
    legacy = type("R", (), {"state": None, "cookies": {"sid": cw.TOKEN}, "query_params": {}})()
    if cw.TOKEN:
        assert _j(_run(cw.api_auth_me(legacy)))["is_admin"] is True
