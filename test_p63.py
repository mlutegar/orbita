# -*- coding: utf-8 -*-
"""P63 - gateway no Sonnet 5.5: padrão novo, apelidos, modelo inválido (400), id explícito antigo
e bot com haiku + fallback para sonnet.

Rodar:  python -m pytest test_p63.py -q
O Claude CLI é simulado (nenhuma chamada real).
"""
import asyncio
import json
import logging
import types

import pytest

import claude_web as cw
from cw import gateway_models as gwm
from cw import orbita_gateway as og
from cw import telegram_agent as ag


class _Req:
    method = "POST"

    def __init__(self, body=None):
        self._body = body or {}
        self.query_params = {}
        self.state = types.SimpleNamespace(user=None)

    async def json(self):
        return self._body


class _Proc:
    returncode = 0

    async def communicate(self, data=None):
        return b"resposta simulada", b""


@pytest.fixture
def gw(monkeypatch):
    """Captura os argumentos do CLI; sem chamada real."""
    calls = []

    async def fake_exec(*cmd, **kw):
        calls.append(list(cmd))
        return _Proc()
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setattr(cw, "get_claude_cmd", lambda: "claude")
    monkeypatch.setattr(cw.asyncio, "create_subprocess_exec", fake_exec)
    monkeypatch.delenv("GATEWAY_DEFAULT_MODEL", raising=False)
    monkeypatch.setattr(cw.MODEL_STATUS, "is_unavailable", lambda m: cw._mstatus.norm_model_id(m) in cw._mstatus.RETIRED)
    return calls


def _ask(model=None, **extra):
    body = {"message": "oi", **extra}
    if model is not None:
        body["model"] = model
    resp = asyncio.run(cw.api_ask(_Req(body)))
    return resp.status_code, json.loads(resp.body)


def _model_arg(cmd):
    return cmd[cmd.index("--model") + 1]


# ── 1a. padrão novo e variável ───────────────────────────────────────────────────────────────
def test_padrao_e_sonnet_5_5(gw):
    st, j = _ask()
    assert st == 200 and j["ok"] and j["model"] == "claude-sonnet-5-5"
    assert _model_arg(gw[0]) == "claude-sonnet-5-5"


def test_padrao_pela_variavel(gw, monkeypatch):
    monkeypatch.setenv("GATEWAY_DEFAULT_MODEL", "claude-opus-5-5")
    assert _ask()[1]["model"] == "claude-opus-5-5"
    monkeypatch.setenv("GATEWAY_DEFAULT_MODEL", "haiku")           # a variável aceita apelido
    assert _ask()[1]["model"] == "claude-haiku-5-5"


def test_variavel_invalida_cai_no_padrao_embutido(gw, monkeypatch):
    monkeypatch.setenv("GATEWAY_DEFAULT_MODEL", "claude-inventado-9")
    assert _ask()[1]["model"] == "claude-sonnet-5-5"


# ── 1b. apelidos ─────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("alias,real", [("sonnet", "claude-sonnet-5-5"), ("opus", "claude-opus-5-5"),
                                        ("haiku", "claude-haiku-5-5"), ("Sonnet", "claude-sonnet-5-5")])
def test_apelidos(gw, alias, real):
    st, j = _ask(alias)
    assert st == 200 and j["model"] == real and _model_arg(gw[0]) == real


def test_mapa_de_apelidos_fica_num_lugar_so():
    assert gwm.ALIASES == {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5", "haiku": "claude-haiku-5-5"}
    ids = {m["id"] for m in cw._CLAUDE_MODELS_FALLBACK}
    assert set(gwm.ALIASES.values()) <= ids                          # todo apelido aponta para um modelo que existe


# ── 1c. modelo inválido: 400, sem fallback ───────────────────────────────────────────────────
@pytest.mark.parametrize("bad", ["claude-inventado-9", "gpt-4", "claude-sonnet-4-5"])   # desconhecido, de outra família, aposentado
def test_modelo_invalido_da_400_e_nao_chama_o_cli(gw, bad):
    st, j = _ask(bad)
    assert st == 400 and j == {"ok": False, "error": f"modelo indisponível: {bad}"}
    assert gw == []


def test_modelo_invalido_no_ask_image(gw):
    class Form(dict):
        def getlist(self, k):
            return []

    class R(_Req):
        async def form(self):
            f = Form(model="claude-inventado-9")
            f.getlist = lambda k: [cw.UploadFile(file=__import__("io").BytesIO(b"x"), filename="a.png")] if k == "files" else []
            return f
    resp = asyncio.run(cw.api_ask_image(R()))
    assert resp.status_code == 400
    assert json.loads(resp.body) == {"ok": False, "error": "modelo indisponível: claude-inventado-9"}
    assert gw == []


def test_modelo_invalido_no_stream(gw):
    resp = asyncio.run(cw.api_ask_stream(_Req({"message": "oi", "model": "claude-inventado-9"})))
    assert resp.status_code == 400 and json.loads(resp.body)["error"] == "modelo indisponível: claude-inventado-9"


def test_codex_nao_e_validado_pelo_mapa_do_claude(gw):
    assert cw._gw_resolve_model("o3", "codex") == ("o3", None)


# ── consumidor com id explícito antigo continua funcionando enquanto o modelo existir ───────
def test_id_explicito_claude_sonnet_4_6_continua(gw):
    st, j = _ask("claude-sonnet-4-6")
    assert st == 200 and j["model"] == "claude-sonnet-4-6" and _model_arg(gw[0]) == "claude-sonnet-4-6"


def test_id_com_data_e_aceito(gw):
    assert _ask("claude-sonnet-4-6-20260101")[0] == 200


# ── 1d. log: modelo efetivo, sem conteúdo nem token ──────────────────────────────────────────
def test_log_tem_modelo_efetivo_e_nenhum_conteudo(gw, caplog):
    caplog.set_level(logging.INFO)
    _ask("haiku", message="SEGREDO-NO-PROMPT")
    line = [r.getMessage() for r in caplog.records if "gateway /api/ask" in r.getMessage()][0]
    assert "modelo=claude-haiku-5-5" in line and "status=200" in line
    assert "SEGREDO" not in "".join(r.getMessage() for r in caplog.records)


# ── tela de administração ────────────────────────────────────────────────────────────────────
def test_admin_gateway_mostra_modelo_padrao_e_apelidos(monkeypatch):
    monkeypatch.setattr(cw, "_require_admin", lambda r: {"id": 1})
    monkeypatch.delenv("GATEWAY_DEFAULT_MODEL", raising=False)
    d = json.loads(asyncio.run(cw.api_admin_gateway(_Req())).body)
    assert d["default_model"] == "claude-sonnet-5-5" and d["default_from_env"] is False
    assert d["aliases"]["haiku"] == "claude-haiku-5-5"
    monkeypatch.setenv("GATEWAY_DEFAULT_MODEL", "opus")
    d = json.loads(asyncio.run(cw.api_admin_gateway(_Req())).body)
    assert d["default_model"] == "claude-opus-5-5" and d["default_from_env"] is True


# ── 2. bot: haiku para interpretar, sonnet só depois de duas falhas ───────────────────────────
CFG = {"provider": "gateway", "url": "u", "token": "t", "model": "haiku", "fallback_model": "sonnet"}


def test_padroes_do_bot():
    c = og.resolve_config({})
    assert c["model"] == "haiku" and c["fallback_model"] == "sonnet"
    assert og.resolve_config({"model": "opus", "fallback_model": "claude-sonnet-4-6"})["fallback_model"] == "claude-sonnet-4-6"


def _llm(replies, cfg=None):
    used = []

    class Client:
        def generate_chat(self, h, m, s, model=None):
            used.append(model or "haiku")
            return replies.pop(0)

    async def local(system, text):
        used.append("local")
        return "{}"
    return ag.AgentLLM(lambda: cfg or CFG, local, client_factory=lambda c: Client()), used


def test_agentllm_fallback_usa_o_segundo_modelo():
    llm, used = _llm(["a", "b"])
    asyncio.run(llm.chat([], "x", "s"))
    asyncio.run(llm.chat([], "x", "s", fallback=True))
    assert used == ["haiku", "sonnet"]


def test_can_escalate():
    llm, _ = _llm([])
    assert llm.can_escalate()
    assert not _llm([], dict(CFG, fallback_model="haiku"))[0].can_escalate()
    assert not _llm([], dict(CFG, provider="local"))[0].can_escalate()
    assert not _llm([], dict(CFG, token=""))[0].can_escalate()


def _agent(tmp_path, llm):
    import test_p46 as t46
    return t46.mk(tmp_path, llm)


def test_bot_usa_haiku_e_nao_chama_sonnet_quando_funciona(tmp_path):
    import test_p46 as t46
    llm, used = _llm([t46.J([], "oi!")])
    assert _agent(tmp_path, llm).say("oi") == "oi!"
    assert used == ["haiku"]


def test_bot_escala_para_sonnet_depois_de_duas_falhas(tmp_path):
    import test_p46 as t46
    llm, used = _llm(["blá", '{"acoes": "nada"}', t46.J([], "agora entendi")])
    assert _agent(tmp_path, llm).say("faz um negócio") == "agora entendi"
    assert used == ["haiku", "haiku", "sonnet"]


def test_bot_se_sonnet_tambem_falha_responde_nao_entendi(tmp_path):
    llm, used = _llm(["blá", "blá", "blá"])
    out = _agent(tmp_path, llm).say("faz um negócio")
    assert "Não entendi" in out and used == ["haiku", "haiku", "sonnet"]


def test_bot_sem_fallback_mantem_duas_tentativas(tmp_path):
    llm, used = _llm(["blá", "blá", "blá"], dict(CFG, fallback_model="haiku"))
    assert "Não entendi" in _agent(tmp_path, llm).say("faz um negócio") and used == ["haiku", "haiku"]
