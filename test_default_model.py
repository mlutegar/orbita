"""P32 — modelo padrão para abas novas (por usuário, no banco).

Rodar:  python -m pytest test_default_model.py -q
"""
import asyncio
import importlib
import json
import types

import pytest

import claude_web as cw
import claude_web_db as db


class _Req:
    def __init__(self, body=None, user=None):
        self._body = body or {}
        self.state = types.SimpleNamespace(user=user)

    async def json(self):
        return self._body


@pytest.fixture
def env(monkeypatch, tmp_path):
    """Banco SQLite temporário + usuário real; isola estado global."""
    importlib.reload(db)
    db.DATABASE_URL = ""
    db.SQLITE_PATH = str(tmp_path / "t.db")
    assert asyncio.run(db.init_db())
    monkeypatch.setattr(cw, "_db", db)
    uid = asyncio.run(db.create_user("a@b.c", "A", "senha-forte-123"))
    user = {"id": uid["id"] if isinstance(uid, dict) else uid, "email": "a@b.c"}
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setattr(cw, "broadcast", lambda *a, **k: None)
    monkeypatch.setattr(cw, "_LEGACY_PREFS_FILE", str(tmp_path / "prefs.json"))
    monkeypatch.setattr(cw, "mark_session_meta_dirty", lambda: None)
    monkeypatch.setattr(cw, "save_tags", lambda t: None)
    monkeypatch.setattr(cw.S, "session_meta", {})
    monkeypatch.setattr(cw.S, "tags", {})
    monkeypatch.setattr(cw, "_claude_cli_available", lambda: True)
    proj = tmp_path / "proj"
    proj.mkdir()
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [str(tmp_path)])
    monkeypatch.setattr(cw, "SCAN_ROOTS", [])

    async def _noop(*a, **k):
        return None
    monkeypatch.setattr(cw, "open_provider_session", _noop)
    yield types.SimpleNamespace(user=user, proj=str(proj))
    asyncio.run(db.close_db()) if asyncio.iscoroutinefunction(db.close_db) else db.close_db()


def _open(env, **body):
    body.setdefault("path", env.proj)
    resp = asyncio.run(cw.api_open(_Req(body, env.user)))
    return json.loads(resp.body)


def _set_default(env, model):
    return asyncio.run(cw.api_default_model_set(_Req({"model": model}, env.user)))


def _get_default(env):
    return json.loads(asyncio.run(cw.api_default_model_get(_Req({}, env.user))).body)


def test_padrao_inicial_e_sonnet_5_5(env):
    d = _get_default(env)
    assert d["model"] == "claude-sonnet-5-5" and d["warning"] is None


def test_padrao_salvo_por_usuario_no_banco(env):
    assert _set_default(env, "claude-haiku-5-5").status_code == 200
    assert asyncio.run(db.get_user_default_model(env.user["id"])) == "claude-haiku-5-5"
    assert _get_default(env)["model"] == "claude-haiku-5-5"


def test_padrao_de_outro_usuario_nao_vaza(env):
    _set_default(env, "claude-haiku-5-5")
    outro = asyncio.run(db.create_user("x@y.z", "X", "senha-forte-123"))
    outro = {"id": outro["id"] if isinstance(outro, dict) else outro}
    d = json.loads(asyncio.run(cw.api_default_model_get(_Req({}, outro))).body)
    assert d["model"] == "claude-sonnet-5-5"


def test_modelo_desconhecido_e_recusado(env):
    assert _set_default(env, "modelo-que-nao-existe").status_code == 400
    assert _get_default(env)["model"] == "claude-sonnet-5-5"


def test_aba_nova_nasce_no_modelo_padrao(env):
    _set_default(env, "claude-opus-5-5")
    r = _open(env)
    assert r["model"] == "claude-opus-5-5"
    assert cw.S.session_meta[r["key"]]["claude_model"] == "claude-opus-5-5"
    assert cw.claude_model_for_key(r["key"]) == "claude-opus-5-5"


def test_aba_duplicada_nasce_no_padrao_ou_no_modelo_do_modal(env):
    _set_default(env, "claude-opus-5-5")
    assert _open(env)["model"] == "claude-opus-5-5"                              # sem model no corpo
    assert _open(env, model="claude-haiku-5-5")["model"] == "claude-haiku-5-5"   # trocou no modal


def test_modelo_invalido_no_corpo_cai_no_padrao(env):
    _set_default(env, "claude-opus-5-5")
    assert _open(env, model="lixo")["model"] == "claude-opus-5-5"


def test_aba_existente_mantem_modelo_ao_mudar_padrao(env):
    _set_default(env, "claude-opus-5-5")
    antiga = _open(env)["key"]
    _set_default(env, "claude-haiku-5-5")
    nova = _open(env)["key"]
    assert cw.claude_model_for_key(antiga) == "claude-opus-5-5"
    assert cw.claude_model_for_key(nova) == "claude-haiku-5-5"


def test_aba_legada_sem_modelo_continua_no_fallback_global(env, monkeypatch):
    """Abas antigas (sem claude_model gravado) não mudam com o padrão do usuário."""
    monkeypatch.setattr(cw, "CLAUDE_MODEL", "claude-sonnet-4-5")
    cw.S.session_meta["velha::1"] = {"path": "x"}
    _set_default(env, "claude-opus-5-5")
    assert cw.claude_model_for_key("velha::1") == "claude-sonnet-4-5"


def test_modelo_padrao_retirado_cai_para_sonnet_5_5_e_avisa(env):
    _set_default(env, "claude-haiku-5-5")
    # simula a retirada: o modelo some da lista conhecida
    asyncio.run(db.set_user_default_model(env.user["id"], "claude-modelo-retirado-9"))
    d = _get_default(env)
    assert d["model"] == "claude-sonnet-5-5"
    assert "claude-modelo-retirado-9" in d["warning"]
    r = _open(env)
    assert r["model"] == "claude-sonnet-5-5"
    assert r["model_warning"] and "claude-modelo-retirado-9" in r["model_warning"]
    assert cw.claude_model_for_key(r["key"]) == "claude-sonnet-5-5"


def test_aba_duplicada_herda_tag_e_grupo(env, monkeypatch):
    monkeypatch.setattr(cw, "assign_tab_to_group", lambda k, g: True)
    r = _open(env, tag="testando", group_id="g1", label="API (cópia)")
    assert cw.S.tags[r["key"]] == "testando"
    assert cw.S.labels[r["key"]] == "API (cópia)"
