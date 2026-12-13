"""P62 — pastas de projeto em volume persistente e aba que não é descartada quando a pasta some.

Rodar:  python -m pytest test_p62.py -q
"""
import asyncio
import json
import os

import pytest

import claude_web as cw


class _Req:
    def __init__(self, body=None):
        self._b = body or {}

    async def json(self):
        return self._b


def run(c):
    return asyncio.run(c)


def body(r):
    return json.loads(r.body)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "authed", lambda r: True)
    sent = []
    monkeypatch.setattr(cw, "broadcast", lambda m: sent.append(m))
    monkeypatch.setattr(cw, "emit", lambda k, m: sent.append((k, m)))
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cw, "save_closed_tabs", lambda c: None)
    monkeypatch.setattr(cw, "_broadcast_closed_tabs", lambda: None)
    monkeypatch.setattr(cw, "save_session_meta", lambda m: None)
    monkeypatch.setattr(cw, "save_labels", lambda m: None)
    monkeypatch.setattr(cw, "save_tags", lambda m: None)
    for a in ("paths", "transcripts", "session_meta", "closed_tabs", "busy", "labels", "clients", "providers", "tags", "drafts"):
        monkeypatch.setattr(cw.S, a, {}, raising=False)
    monkeypatch.setattr(cw.S, "groups", {"groups": {}, "assign": {}, "order": []}, raising=False)
    cw.MISSING_TABS.clear()
    (tmp_path / "claude_web_config.json").write_text("{}")
    return tmp_path, sent


# ── 3) projetos em volume ───────────────────────────────────────────────────
def test_projetos_vira_raiz_padrao_e_permitida(env, monkeypatch):
    tmp, _ = env
    pd = tmp / "projetos"
    pd.mkdir()
    home = tmp / "home"
    home.mkdir()
    monkeypatch.setenv("ORBITA_PROJECTS_DIR", str(pd))
    monkeypatch.setattr(cw, "SCAN_ROOTS", [str(home)])
    monkeypatch.setattr(cw, "USER_SCAN_ROOTS", [])
    cw._ensure_projects_dir()
    cw._ensure_projects_dir()                        # idempotente
    assert cw.SCAN_ROOTS == [str(pd), str(home)] and cw.USER_SCAN_ROOTS == [str(pd)]
    assert cw._folder_creation_allowed(str(pd))
    r = run(cw.api_create_folder(_Req({"parent_path": str(pd), "name": "novo"})))
    d = body(r)
    assert d["ok"] and d["warning"] == "" and os.path.isdir(d["path"])


def test_aviso_quando_cria_fora_do_volume(env, monkeypatch):
    tmp, _ = env
    pd = tmp / "projetos"
    pd.mkdir()
    monkeypatch.setenv("ORBITA_PROJECTS_DIR", str(pd))
    assert cw.ephemeral_warning(str(pd / "a")) == ""
    w = cw.ephemeral_warning(str(tmp / "home" / "x"))
    assert "rebuild" in w and str(pd) in w


def test_sem_container_nao_ha_aviso(env, monkeypatch):
    monkeypatch.delenv("ORBITA_PROJECTS_DIR", raising=False)
    assert cw.ephemeral_warning("/qualquer") == "" and cw.projects_dir() == ""


# ── 4) aba com pasta sumida ─────────────────────────────────────────────────
def _restore(tmp, path, key="/x/psc::abc123"):
    (tmp / "claude_web_config.json").write_text(json.dumps({"open_tabs": [{"path": path, "key": key, "provider": "claude"}]}))
    run(cw.restore_open_tabs())
    return key


def test_pasta_sumida_nao_descarta_a_aba(env):
    tmp, _ = env
    gone = str(tmp / "psc")
    key = _restore(tmp, gone)
    assert cw.S.paths[key] == gone and key in cw.MISSING_TABS
    assert isinstance(cw.S.clients[key], cw.SuspendedClaude)
    cw.save_open_tabs(sync=True)                             # continua na lista salva: sobrevive a novo reinício
    saved = json.loads((tmp / "claude_web_config.json").read_text())["open_tabs"]
    assert [t["key"] for t in saved] == [key]


def test_mantem_o_historico(env):
    tmp, _ = env
    key = "/x/psc::abc123"
    cw.S.transcripts[key] = [{"type": "user", "text": "oi"}, {"type": "assistant", "text": "olá"}]
    _restore(tmp, str(tmp / "psc"), key)
    assert [i["text"] for i in cw.S.transcripts[key]] == ["oi", "olá"]


def test_enviar_mensagem_nao_sobe_processo(env):
    tmp, sent = env
    key = _restore(tmp, str(tmp / "psc"))
    run(cw.run_send("oi", key))
    assert any(isinstance(m, tuple) and m[1]["type"] == "error" and "não foi encontrada" in m[1]["text"] for m in sent)
    assert run(cw._wake_session(key)) is None


def test_tentar_de_novo_com_a_pasta_de_volta(env):
    tmp, sent = env
    gone = tmp / "psc"
    key = _restore(tmp, str(gone))
    assert run(cw.api_tab_retry(_Req({"key": key}))).status_code == 409 and key in cw.MISSING_TABS
    gone.mkdir()
    assert body(run(cw.api_tab_retry(_Req({"key": key}))))["ok"] and key not in cw.MISSING_TABS
    assert {"type": "tab_missing", "key": key, "missing": False} in sent


def test_fechar_aba_sem_pasta(env, monkeypatch):
    tmp, _ = env
    monkeypatch.setattr(cw, "_detach_provider_client", _noop)
    monkeypatch.setattr(cw, "term_kill", lambda k: None)
    monkeypatch.setattr(cw, "save_open_tabs", lambda: None)
    key = _restore(tmp, str(tmp / "psc"))
    run(cw._close_tab_state(key, force_snapshot=True))
    assert key not in cw.S.paths and key not in cw.MISSING_TABS and key in cw.S.closed_tabs


async def _noop(*a, **k):
    return None


def test_reapontar_abre_aba_nova_com_o_historico(env, monkeypatch):
    tmp, _ = env
    monkeypatch.setattr(cw, "_detach_provider_client", _noop)
    monkeypatch.setattr(cw, "term_kill", lambda k: None)
    monkeypatch.setattr(cw, "save_open_tabs", lambda: None)
    monkeypatch.setattr(cw, "migrate_history", lambda *a, **k: None)
    monkeypatch.setattr(cw, "_protected_paths", lambda: [])
    novo = tmp / "projetos" / "psc"
    novo.mkdir(parents=True)
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(tmp)])
    opened = []

    async def fake_open(path, session_id=None, provider=None, **k):
        key = f"{cw.norm(path)}::{session_id}"
        cw.S.paths[key] = path
        cw.S.clients[key] = object()
        opened.append(key)
    monkeypatch.setattr(cw, "open_provider_session", fake_open)
    old = "/x/psc::abc123"
    cw.S.transcripts[old] = [{"type": "user", "text": "oi"}, {"type": "assistant", "text": "olá"}]
    cw.S.labels[old] = "PSC"
    _restore(tmp, str(tmp / "psc"), old)
    d = body(run(cw.api_tab_repoint(_Req({"key": old, "path": str(novo)}))))
    new = d["key"]
    assert new == opened[0] and cw.S.paths[new] == str(novo)
    assert [i["text"] for i in cw.S.transcripts[new] if i["type"] != "sys"] == ["oi", "olá"]
    assert cw.S.labels[new] == "PSC"
    assert old not in cw.S.paths and old in cw.S.closed_tabs      # a antiga vai para "Fechadas recentemente"


def test_reapontar_recusa_pasta_inexistente(env):
    tmp, _ = env
    key = _restore(tmp, str(tmp / "psc"))
    assert run(cw.api_tab_repoint(_Req({"key": key, "path": str(tmp / "nao")}))).status_code == 400
