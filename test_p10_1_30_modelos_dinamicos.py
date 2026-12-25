"""P10.1.30 - catálogo dinâmico de modelos. Tudo simulado: nenhuma chamada real ao Claude."""
import asyncio
import json
import os

import pytest

from cw import model_catalog as mc

# Resposta REAL (recortada e sem conta) do `initialize` do CLI 2.1.358.
CLI_MODELS = [
    {"value": "default", "resolvedModel": "claude-opus-5-6", "displayName": "Default (recommended)",
     "description": "Opus 5.6 · For complex work", "supportsEffort": True},
    {"value": "opus", "resolvedModel": "claude-opus-5-6", "displayName": "Opus 5.6", "description": "For complex work and everyday tasks", "supportsEffort": True},
    {"value": "fable", "resolvedModel": "claude-fable-5-2", "displayName": "Fable 5.2", "description": "For your toughest challenges"},
    {"value": "sonnet", "resolvedModel": "claude-sonnet-5-6", "displayName": "Sonnet 5.6", "description": "Most efficient for simpler tasks"},
    {"value": "haiku", "resolvedModel": "claude-haiku-5-5", "displayName": "Haiku 5.5", "description": "Fastest"},
    {"value": "claude-opus-5-5", "resolvedModel": "claude-opus-5-5", "displayName": "Opus 5.5", "description": "x"},
    {"value": "claude-haiku-4-5-20251001", "resolvedModel": "claude-haiku-4-5-20251001", "displayName": "Haiku 4.5", "description": "x"},
]
BASE = [{"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "description": "d"},
        {"id": "claude-haiku-4-5", "name": "Claude Haiku 4.5", "description": "d"},
        {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "description": "d"}]


class Clock:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


# ── validação do ID personalizado ────────────────────────────────────────────
@pytest.mark.parametrize("good", ["claude-opus-5-6", "opus", "claude-opus-4-8[1m]", "claude-haiku-4-5@20251001",
                                  "us.anthropic.claude-opus-4-5-20251101-v1:0"])
def test_id_valido(good):
    ok, mid, err = mc.validate_model_id("  " + good + " ")
    assert ok and mid == good and not err


@pytest.mark.parametrize("bad", ["", "   ", "claude opus", "a;rm -rf /", "a && b", "$(whoami)", "`id`", "a|b", "a>b", "a<b",
                                 "-p", "--dangerously-skip-permissions", "a\nb", "a\x00b", "\"x\"", "'x'", "a\\b", "a/b",
                                 "x" * 101, "(x)", "a,b", "é", None, 5])
def test_id_invalido_injecao(bad):
    ok, mid, err = mc.validate_model_id(bad)
    assert not ok and mid == "" and err


# ── parsing do initialize ────────────────────────────────────────────────────
def test_parse_ids_5_6_dedup_e_aliases():
    p = mc.parse_cli_models(CLI_MODELS)
    ids = [m["id"] for m in p["models"]]
    assert ids[:4] == ["claude-opus-5-6", "claude-fable-5-2", "claude-sonnet-5-6", "claude-haiku-5-5"]
    assert len(ids) == len(set(ids)) and "default" not in ids
    assert p["aliases"]["opus"] == "claude-opus-5-6" and p["aliases"]["sonnet"] == "claude-sonnet-5-6"
    assert p["models"][0]["name"] == "Claude Opus 5.6"


def test_parse_descarta_id_malicioso_e_lixo():
    p = mc.parse_cli_models([{"value": "x", "resolvedModel": "a; rm -rf /", "displayName": "Z"}, CLI_MODELS[1]])
    assert [m["id"] for m in p["models"]] == ["claude-opus-5-6"]
    for bad in (None, [], "x", {"a": 1}, [1, 2], [{"resolvedModel": "a b"}]):
        with pytest.raises(ValueError):
            mc.parse_cli_models(bad)


def test_parse_nao_vaza_conta():
    p = mc.parse_cli_models(CLI_MODELS)
    assert "email" not in json.dumps(p).lower() and "account" not in json.dumps(p).lower()


# ── mesclagem: verificado / novo / aviso de versão / preservação ────────────
def _req(mid):
    from cw.claude_runtime import requirement_for
    return requirement_for(mid)


def test_merge_novos_no_topo_e_ids_gravados_preservados():
    d = mc.parse_cli_models(CLI_MODELS)["models"]
    out = mc.merge_models(BASE, d, first_seen={"claude-opus-5-6": 1_000_000.0}, now=1_000_100.0,
                          requirement=_req, cli_version="2.1.358 (Claude Code)")
    ids = [m["id"] for m in out]
    assert ids[0] == "claude-opus-5-6" and "claude-fable-5-2" in ids
    assert "claude-haiku-4-5" in ids and "claude-haiku-4-5-20251001" not in ids      # id antigo preservado
    by = {m["id"]: m for m in out}
    assert by["claude-opus-5-6"]["verified"] and by["claude-opus-5-6"]["is_new"] and by["claude-opus-5-6"]["source"] == "cli"
    assert by["claude-haiku-4-5"]["verified"] and not by["claude-haiku-4-5"]["is_new"]
    assert by["claude-opus-5-6"]["min_cli"] == "2.1.354" and "cli_warning" not in by["claude-opus-5-6"]
    assert len(ids) == len(set(ids))


def test_merge_sem_cli_nada_e_verificado_e_5_6_so_no_personalizado():
    out = mc.merge_models(BASE, [], custom=["claude-opus-9-9"], requirement=_req)
    assert not any(m["verified"] for m in out)
    c = [m for m in out if m["id"] == "claude-opus-9-9"][0]
    assert c["source"] == "custom" and not c["verified"]


def test_merge_aviso_versao_minima():
    d = mc.parse_cli_models(CLI_MODELS)["models"]
    out = mc.merge_models(BASE, d, requirement=_req, cli_version="2.1.299")
    w = {m["id"]: m for m in out}["claude-sonnet-5-6"]["cli_warning"]
    assert "2.1.354" in w and "2.1.299" in w and "Motor Claude" in w


def test_novo_expira_em_14_dias():
    d = mc.parse_cli_models(CLI_MODELS)["models"]
    out = mc.merge_models(BASE, d, first_seen={"claude-opus-5-6": 0.0}, now=15 * 86400.0, requirement=_req)
    assert not [m for m in out if m["id"] == "claude-opus-5-6"][0]["is_new"]


# ── descoberta: sucesso, falha, timeout, cache, backoff, dedup ──────────────
def run(coro):
    return asyncio.run(coro)


def test_sucesso_grava_cache_e_recarrega(tmp_path):
    path = str(tmp_path / "cat.json")
    clock = Clock()
    cat = mc.ModelCatalog(path, clock)

    async def probe():
        return CLI_MODELS, "2.1.358"
    st = run(cat.refresh(probe, builtin_ids=[b["id"] for b in BASE]))
    assert st["source"] == "cli" and st["count"] == 6 and not st["error"] and st["cli_version"] == "2.1.358"
    # recarrega do disco (outro "processo")
    cat2 = mc.ModelCatalog(path, clock)
    assert [m["id"] for m in cat2.discovered][0] == "claude-opus-5-6" and cat2.aliases["sonnet"] == "claude-sonnet-5-6"
    # "novo" só para o que o Órbita não conhecia
    assert "claude-opus-5-6" in cat2.data["first_seen"] and "claude-opus-5-5" not in cat2.data["first_seen"]
    assert not cat2.due()                      # próxima consulta só em ~6h


def test_falha_mantem_ultima_lista_boa_e_faz_backoff(tmp_path):
    clock = Clock()
    cat = mc.ModelCatalog(str(tmp_path / "c.json"), clock)

    async def ok():
        return CLI_MODELS, "2.1.358"

    async def boom():
        raise RuntimeError("cli quebrou")
    run(cat.refresh(ok))
    clock.t += mc.REFRESH_OK_SECONDS + 1
    st = run(cat.refresh(boom))
    assert st["count"] == 6 and "cli quebrou" in st["error"] and st["fails"] == 1      # lista boa preservada
    gaps = []
    for _ in range(8):
        before = clock.t
        nxt = cat.data["next_try"]
        gaps.append(nxt - before)
        clock.t = nxt + 1
        run(cat.refresh(boom))
    assert gaps[0] == mc.BACKOFF_BASE_SECONDS and gaps[1] == mc.BACKOFF_BASE_SECONDS * 2 and gaps == sorted(gaps) and max(gaps) <= mc.BACKOFF_MAX_SECONDS
    clock.t = cat.data["next_try"] - 5
    calls = []

    async def spy():
        calls.append(1)
        return CLI_MODELS, "x"
    run(cat.refresh(spy))                       # dentro do backoff e sem force: nem chama
    assert calls == []
    clock.t += 100
    run(cat.refresh(spy))
    assert calls == [1] and cat.status()["fails"] == 0 and cat.status()["error"] == ""


def test_timeout_vira_falha_sem_travar(tmp_path):
    cat = mc.ModelCatalog(str(tmp_path / "c.json"), Clock())

    async def lento():
        await asyncio.sleep(5)
    st = run(cat.refresh(lento, timeout=0.05))
    assert st["fails"] == 1 and "tempo esgotado" in st["error"] and st["count"] == 0


def test_resposta_invalida_conta_como_falha(tmp_path):
    cat = mc.ModelCatalog(str(tmp_path / "c.json"), Clock())

    async def lixo():
        return {"nao": "lista"}, ""
    assert run(cat.refresh(lixo))["fails"] == 1


def test_dedup_chamadas_simultaneas_e_intervalo_manual(tmp_path):
    clock = Clock()
    cat = mc.ModelCatalog(str(tmp_path / "c.json"), clock)
    n = []

    async def probe():
        n.append(1)
        await asyncio.sleep(0.05)
        return CLI_MODELS, "v"

    async def many():
        return await asyncio.gather(*[cat.refresh(probe, force=True) for _ in range(6)])
    run(many())
    assert len(n) == 1
    run(cat.refresh(probe, force=True))          # dentro dos 15 s: ignorado
    assert len(n) == 1
    clock.t += mc.MANUAL_MIN_GAP_SECONDS + 1
    run(cat.refresh(probe, force=True))
    assert len(n) == 2


def test_cache_corrompido_ou_adulterado_e_ignorado(tmp_path):
    p = tmp_path / "c.json"
    p.write_text("{nao é json", encoding="utf-8")
    assert mc.ModelCatalog(str(p)).discovered == []
    p.write_text(json.dumps({"models": [{"id": "ok-1"}, {"id": "a; rm -rf /"}, "x"], "custom": ["b c", "good-1"]}), encoding="utf-8")
    c = mc.ModelCatalog(str(p))
    assert [m["id"] for m in c.discovered] == ["ok-1"] and c.custom == ["good-1"]


def test_add_custom_valida_e_deduplica(tmp_path):
    c = mc.ModelCatalog(str(tmp_path / "c.json"))
    assert c.add_custom("claude-x-1") and c.add_custom("claude-x-1") and not c.add_custom("a b")
    assert c.custom == ["claude-x-1"]
    assert c.add_custom("claude-opus-5-5", known_ids=["claude-opus-5-5"]) and c.custom == ["claude-x-1"]


# ═══ integração com claude_web (SDK/CLI simulados) ═══════════════════════════
import types

import claude_web as cw


class _Req:
    def __init__(self, body=None, qp=None):
        self._body = body or {}
        self.state = types.SimpleNamespace(user=None)
        self.query_params = qp or {}

    async def json(self):
        return self._body


@pytest.fixture
def api(monkeypatch, tmp_path):
    cat = mc.ModelCatalog(str(tmp_path / "cat.json"))
    monkeypatch.setattr(cw, "_CATALOG", cat)
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setattr(cw, "broadcast", lambda *a, **k: None)
    monkeypatch.setattr(cw, "mark_session_meta_dirty", lambda: None)
    monkeypatch.setattr(cw, "save_open_tabs", lambda *a, **k: None)
    monkeypatch.setattr(cw, "_installed_cli_version", lambda: "2.1.358")
    monkeypatch.setattr(cw, "_MODELS_CACHE", {"data": None, "ts": 0.0})
    monkeypatch.setattr(cw, "ANTH", types.SimpleNamespace(effective=("subscription",), api_key=lambda: ("", "")))
    monkeypatch.setattr(cw.S, "session_meta", {"k1": {"claude_model": "claude-sonnet-5-5"}})
    monkeypatch.setattr(cw.S, "paths", {"k1": "C:/x"})
    monkeypatch.setattr(cw.S, "busy", {"k1": True})        # ocupada: só persiste, não reabre sessão
    monkeypatch.setattr(cw, "provider_for_key", lambda k: "claude")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return cat


def _models():
    resp = asyncio.run(cw.api_models(_Req()))
    return json.loads(resp.body)["claude"]


def test_api_sem_cli_lista_embutida_marca_nao_verificado(api):
    c = _models()
    by = {m["id"]: m for m in c["models"]}
    assert "claude-opus-5-6" in by and by["claude-opus-5-6"]["verified"] is False       # só não verificado
    assert by["claude-opus-5-6"].get("input_mtok") is None                               # sem preço inventado
    assert c["catalog"]["source"] == "none"


def test_api_depois_da_descoberta_5_6_e_verificado_e_novo(api, monkeypatch):
    async def probe():
        return CLI_MODELS, "2.1.358"
    monkeypatch.setattr(cw, "_probe_cli_models", probe)
    st = asyncio.run(cw.refresh_model_catalog(force=True))
    assert st["source"] == "cli" and not st["error"]
    c = _models()
    by = {m["id"]: m for m in c["models"]}
    assert by["claude-opus-5-6"]["verified"] and by["claude-sonnet-5-6"]["verified"]
    assert by["claude-sonnet-5-5"]["verified"] is False         # o CLI deste teste não o listou
    assert by["claude-opus-5-5"]["verified"] is True
    assert c["catalog"]["last_ok"] and c["catalog"]["installed_cli"] == "2.1.358"
    assert len([m for m in c["models"] if m["id"] == "claude-opus-5-6"]) == 1            # sem duplicar embutido+CLI


def test_novo_descoberto_nao_troca_preferencia(api, monkeypatch):
    monkeypatch.setattr(cw, "DEFAULT_TAB_MODEL_ID", "claude-sonnet-5-5")
    async def probe():
        return CLI_MODELS, "2.1.358"
    monkeypatch.setattr(cw, "_probe_cli_models", probe)
    asyncio.run(cw.refresh_model_catalog(force=True))
    assert cw.claude_model_for_key("k1") == "claude-sonnet-5-5"                     # aba antiga intacta
    assert cw.DEFAULT_TAB_MODEL_ID == "claude-sonnet-5-5"


def test_aba_antiga_com_alias_ou_id_gravado_continua_conhecida(api):
    assert cw._model_is_known("opus") and cw._model_is_known("sonnet")
    assert cw._model_is_known("claude-sonnet-5-5") and cw._model_is_known("claude-haiku-4-5-20251001")


def test_refresh_endpoint_falha_nao_quebra_e_mantem_lista(api, monkeypatch):
    async def probe():
        raise RuntimeError("sem cli")
    monkeypatch.setattr(cw, "_probe_cli_models", probe)
    resp = asyncio.run(cw.api_models_refresh(_Req()))
    j = json.loads(resp.body)["claude"]
    assert resp.status_code == 200 and j["catalog"]["error"] and len(j["models"]) >= 10


def test_tab_model_id_personalizado_valido_e_lembrado(api):
    r = asyncio.run(cw.api_tab_model(_Req({"key": "k1", "model": "claude-opus-5-7", "custom": True})))
    j = json.loads(r.body)
    assert r.status_code == 200 and j["unknown"] is True and j["deferred"] is True
    assert cw.claude_model_for_key("k1") == "claude-opus-5-7"
    ids = [m["id"] for m in _models()["models"]]
    assert "claude-opus-5-7" in ids
    row = [m for m in _models()["models"] if m["id"] == "claude-opus-5-7"][0]
    assert row["source"] == "custom" and row["verified"] is False


@pytest.mark.parametrize("bad", ["claude opus", "x; calc.exe", "$(id)", "--model", "a|b", "`x`", "a\nb"])
def test_tab_model_rejeita_injecao_sem_gravar(api, bad):
    r = asyncio.run(cw.api_tab_model(_Req({"key": "k1", "model": bad, "custom": True})))
    assert r.status_code == 400 and json.loads(r.body)["error"]
    assert cw.claude_model_for_key("k1") == "claude-sonnet-5-5" and api.custom == []


def test_default_model_custom_so_com_flag_e_formato_valido(api):
    r = asyncio.run(cw.api_default_model_set(_Req({"model": "claude-zzz-9"})))
    assert r.status_code == 400
    r = asyncio.run(cw.api_default_model_set(_Req({"model": "a b", "custom": True})))
    assert r.status_code == 400 and api.custom == []


def test_erro_de_modelo_com_id_personalizado_vira_acao_motor_claude(api):
    api.add_custom("claude-opus-7-0")
    ev = cw._model_unavailable_event("k1", "claude-opus-7-0")
    assert ev["action"] == "claude_runtime"
    assert "não é suportado por esta versão do Claude Code" in ev["text"] and "Diagnóstico → Motor Claude" in ev["text"]


def test_erro_de_modelo_com_cli_antigo_e_modelo_5_6_indica_atualizar(api, monkeypatch):
    monkeypatch.setattr(cw, "_installed_cli_version", lambda: "2.1.299")
    assert cw._model_unavailable_event("k1", "claude-sonnet-5-6")["action"] == "claude_runtime"


def test_erro_de_modelo_comum_nao_vira_acao(api):
    ev = cw._model_unavailable_event("k1", "claude-sonnet-5-5")
    assert "action" not in ev and "sua conta" in ev["text"]


def test_cli_rejeitando_modelo_texto_real_e_detectado():
    import model_status as ms
    txt = "There's an issue with the selected model (claude-opus-7-0). It may not exist or you may not have access to it."
    assert ms.is_model_error(text=txt) and ms.model_from_error_text(txt) == "claude-opus-7-0"


def test_probe_nao_envia_prompt_e_descarta_conta(monkeypatch, tmp_path):
    """O sondador só conecta e lê `models`; nunca chama query/receive; a conta não sai dele."""
    calls = []

    class FakeClient:
        def __init__(self, opts):
            calls.append(("opts", opts.setting_sources))
        async def connect(self): calls.append("connect")
        async def get_server_info(self):
            return {"models": CLI_MODELS, "claude_code_version": "2.1.358", "account": {"email": "x@y"}}
        async def disconnect(self): calls.append("disconnect")
        async def query(self, *a, **k): raise AssertionError("inferência proibida")

    monkeypatch.setattr(cw, "ClaudeSDKClient", FakeClient)
    monkeypatch.setattr(cw, "_session_cli", lambda: ("C:/claude.exe", "externo"))
    monkeypatch.setattr(cw, "_sdk_kwargs", lambda: {})
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    models, ver = asyncio.run(cw._probe_cli_models())
    assert ver == "2.1.358" and models is CLI_MODELS
    assert calls == [("opts", []), "connect", "disconnect"]
