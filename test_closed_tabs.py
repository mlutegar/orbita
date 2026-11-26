"""P08 — recuperar abas fechadas.

Rodar:  python -m pytest test_closed_tabs.py -q
"""
import asyncio
import json
import os

import claude_web as cw


class _Req:
    def __init__(self, body=None, qs=None):
        self._body = body or {}
        self.query_params = qs or {}

    async def json(self):
        return self._body


class _FakeClient:
    async def disconnect(self):
        pass


def _run(coro):
    return asyncio.run(coro)


def _body(resp):
    return json.loads(resp.body)


def _env(monkeypatch, tmp_path):
    """Isola todo o estado/IO do módulo em tmp_path."""
    proj = tmp_path / "proj"
    proj.mkdir()
    key = cw.norm(str(proj)) + "::abc123"
    monkeypatch.setattr(cw, "CLOSED_TABS_FILE", str(tmp_path / "closed.json"))
    monkeypatch.setattr(cw, "HISTORY_DIR", str(tmp_path / "hist"))
    monkeypatch.setattr(cw, "HISTORY_ARCHIVE_DIR", str(tmp_path / "hist_arch"))
    os.makedirs(cw.HISTORY_DIR, exist_ok=True)
    monkeypatch.setattr(cw, "TRANSCRIPTS_ARCHIVE_FILE", str(tmp_path / "arch.json"))
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [str(tmp_path)])
    monkeypatch.setattr(cw, "SCAN_ROOTS", [])
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setattr(cw, "broadcast", lambda *a, **k: None)
    for fn in ("save_session_meta", "save_labels", "save_tags", "save_groups",
               "save_transcripts", "save_open_tabs", "term_kill"):
        monkeypatch.setattr(cw, fn, lambda *a, **k: None)
    monkeypatch.setattr(cw.S, "closed_tabs", {})
    monkeypatch.setattr(cw.S, "clients", {})
    monkeypatch.setattr(cw.S, "paths", {})
    monkeypatch.setattr(cw.S, "providers", {})
    monkeypatch.setattr(cw.S, "transcripts", {})
    monkeypatch.setattr(cw.S, "session_meta", {})
    monkeypatch.setattr(cw.S, "labels", {})
    monkeypatch.setattr(cw.S, "tags", {})
    monkeypatch.setattr(cw.S, "drafts", {})
    monkeypatch.setattr(cw.S, "groups", {"groups": {"g1": {"name": "Low-Tex", "color": "#fff"}},
                                          "assign": {}, "order": [], "collapsed": [],
                                          "tab_order": [], "active_key": None})

    async def fake_open(path, session_id=None, provider=None, reset=False):
        k = f"{cw.norm(path)}::{session_id}"
        cw.S.clients[k] = _FakeClient()
        cw.S.paths[k] = path
    monkeypatch.setattr(cw, "open_provider_session", fake_open)

    # aba aberta com conversa, sessão do SDK, grupo, tag e modelo
    cw.S.clients[key] = _FakeClient()
    cw.S.paths[key] = str(proj)
    cw.S.session_meta[key] = {"created_at": 1, "last_active": 2, "path": str(proj), "name": "proj",
                              "claude_session_id": "sdk-uuid-1111", "claude_model": "claude-opus-4"}
    cw.S.labels[key] = "Terminal Low-Tex - Prompt 8"
    cw.S.tags[key] = "testando"
    cw.S.groups["assign"][key] = "g1"
    cw.S.transcripts[key] = [{"type": "user", "text": "ola mundo secreto", "ts": 1},
                             {"type": "assistant", "text": "oi", "ts": 2}]
    return key, proj


def test_fechar_reabrir_mantem_sessao_nome_grupo_modelo(monkeypatch, tmp_path):
    key, proj = _env(monkeypatch, tmp_path)
    r = _run(cw.api_close(_Req({"key": key})))
    assert _body(r)["recoverable"] is True
    assert key not in cw.S.clients and key not in cw.S.paths
    rec = cw.S.closed_tabs[key]
    assert rec["session_id"] == "sdk-uuid-1111"
    assert rec["name"] == "Terminal Low-Tex - Prompt 8"
    assert rec["path"] == str(proj) and rec["group_id"] == "g1"
    assert rec["model"] == "claude-opus-4" and rec["tag"] == "testando" and rec["closed_at"]
    assert cw.S.transcripts[key]            # conversa NÃO foi apagada
    # o front limpa o assign ao fechar e empurra /api/groups: o snapshot deve bastar
    cw.S.groups["assign"].pop(key, None)
    cw.S.session_meta[key].pop("claude_session_id")   # simula meta perdida
    cw.S.labels.pop(key)

    out = _body(_run(cw.api_closed_reopen(_Req({}))))      # sem key = a última fechada
    assert out["ok"] and out["group_restored"] is True
    assert key in cw.S.clients
    assert cw.S.session_meta[key]["claude_session_id"] == "sdk-uuid-1111"   # MESMA sessão
    assert cw.S.session_meta[key]["claude_model"] == "claude-opus-4"
    assert cw.S.labels[key] == "Terminal Low-Tex - Prompt 8"
    assert cw.S.groups["assign"][key] == "g1"
    assert cw.S.tags[key] == "testando"
    assert key not in cw.S.closed_tabs


def test_grupo_removido_reabre_em_sem_grupo(monkeypatch, tmp_path):
    key, _ = _env(monkeypatch, tmp_path)
    _run(cw.api_close(_Req({"key": key})))
    cw.S.groups["groups"].pop("g1")
    out = _body(_run(cw.api_closed_reopen(_Req({"key": key}))))
    assert out["ok"] and out["group_restored"] is False and out["group_fallback"] is True
    assert key not in cw.S.groups["assign"]


def test_fechar_recarregar_continua_em_fechadas(monkeypatch, tmp_path):
    key, _ = _env(monkeypatch, tmp_path)
    _run(cw.api_close(_Req({"key": key})))
    cw.S.closed_tabs = {}                      # "reinício": perde a memória
    cw.S.closed_tabs = cw.load_closed_tabs()   # relê do disco
    items = _body(_run(cw.api_closed_list(_Req())))["items"]
    assert [i["key"] for i in items] == [key]
    assert items[0]["name"] == "Terminal Low-Tex - Prompt 8"


def test_busca_de_conteudo_acha_aba_fechada(monkeypatch, tmp_path):
    key, _ = _env(monkeypatch, tmp_path)
    _run(cw.api_close(_Req({"key": key})))
    cw.S.transcripts.pop(key)                  # só no JSONL durável / arquivado
    cw._history_append(key, {"type": "user", "text": "ola mundo secreto", "ts": 5})
    cw.flush_history()
    res = _body(_run(cw.api_search_transcripts(_Req(qs={"q": "secreto"}))))
    assert res["total"] == 1 and res["results"][0]["closed"] is True


def test_excluir_remove_de_vez(monkeypatch, tmp_path):
    key, _ = _env(monkeypatch, tmp_path)
    _run(cw.api_close(_Req({"key": key})))
    cw._history_append(key, {"type": "user", "text": "x", "ts": 5})
    cw.flush_history()
    assert os.path.exists(cw._history_path(key))
    assert _run(cw.api_closed_delete(_Req({"key": key}))).status_code == 200
    assert key not in cw.S.closed_tabs and key not in cw.S.transcripts
    assert key not in cw.S.session_meta and key not in cw.S.labels
    assert not os.path.exists(cw._history_path(key))
    assert key not in cw.load_closed_tabs()
    assert _run(cw.api_closed_reopen(_Req({"key": key}))).status_code == 404


def test_excluir_recusa_aba_aberta(monkeypatch, tmp_path):
    key, _ = _env(monkeypatch, tmp_path)
    assert _run(cw.api_closed_delete(_Req({"key": key}))).status_code == 400


def test_aba_vazia_nao_gera_registro(monkeypatch, tmp_path):
    key, _ = _env(monkeypatch, tmp_path)
    cw.S.session_meta[key].pop("claude_session_id")
    cw.S.transcripts[key] = [{"type": "sys", "text": "Pronto."}]
    assert _body(_run(cw.api_close(_Req({"key": key}))))["recoverable"] is False
    assert not cw.S.closed_tabs


def test_importar_sessao_externa(monkeypatch, tmp_path):
    key, proj = _env(monkeypatch, tmp_path)
    base = tmp_path / "claude_projects" / "enc-proj"
    base.mkdir(parents=True)
    sid = "11111111-2222-3333-4444-555555555555"
    lines = [
        {"type": "user", "cwd": str(proj), "timestamp": "2026-01-01T10:00:00Z",
         "message": {"role": "user", "content": "Prompt 8 da Low-Tex"}},
        {"type": "assistant", "cwd": str(proj), "timestamp": "2026-01-01T10:00:05Z",
         "message": {"role": "assistant", "content": [{"type": "text", "text": "Feito."}]}},
    ]
    (base / f"{sid}.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    monkeypatch.setattr(cw, "CLAUDE_PROJECTS_DIR", str(tmp_path / "claude_projects"))

    ext = _body(_run(cw.api_closed_external(_Req())))["items"]
    assert [e["session_id"] for e in ext] == [sid] and ext[0]["path_exists"]

    out = _body(_run(cw.api_closed_import(_Req({"session_id": sid}))))
    assert out["ok"] and out["imported_messages"] == 2
    nk = out["key"]
    assert cw.S.session_meta[nk]["claude_session_id"] == sid and nk in cw.S.clients
    assert [i["text"] for i in cw.S.transcripts[nk]] == ["Prompt 8 da Low-Tex", "Feito."]
    # já importada: some da lista de externas e não importa 2x
    assert _body(_run(cw.api_closed_external(_Req())))["items"] == []
    assert _run(cw.api_closed_import(_Req({"session_id": sid}))).status_code == 409
