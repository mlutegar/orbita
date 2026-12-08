# -*- coding: utf-8 -*-
"""Brain-P1b - gateway de agentes (cw/agent_gateway.py + /api/v1/agents/*).

Rodar:  python -m pytest test_p1b_agent_gateway.py -q
Cliente do SDK FALSO e MCP sintético: nenhuma chamada ao modelo, nenhum dado real do ERP.
"""
import asyncio
import json
import logging

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import agent_gateway as AG

SECRET_TOOL_TEXT = "RESULTADO-PRIVADO-123"


# ── MCP sintético (catálogo do "ERP de mentira") ─────────────────────────────────────────
def schema(**props):
    return {"type": "object", "properties": {k: {"type": "string"} for k in props}, "required": list(props)}


CATALOGO = [
    {"name": "listar_projetos", "description": "Lista projetos", "input_schema": schema()},
    {"name": "consultar_projeto", "description": "Consulta um projeto", "input_schema": schema(id=1)},
    {"name": "consultar_financeiro", "description": "Financeiro", "input_schema": schema(id=1)},
    {"name": "criar_registro", "description": "Cria registro (escrita)", "input_schema": schema(nome=1), "write": True},
]
OUTRA_FERRAMENTA = {"name": "ferramenta_nao_autorizada", "description": "x", "input_schema": schema()}


class Msg:
    def __init__(self, kind, **kw):
        self.__class__ = type(kind, (), {})
        self.__dict__.update(kw)


def assistant(text):
    class B:
        pass
    b = B()
    b.text = text
    return Msg("AssistantMessage", content=[b], session_id=None)


def result(text="", is_error=False, subtype="success", sid="sess-1", turns=1):
    return Msg("ResultMessage", result=text, is_error=is_error, subtype=subtype, session_id=sid, num_turns=turns)


class FakeClient:
    """Faz o papel do modelo: `script(handlers, opts)` é uma corrotina que devolve a lista de mensagens."""

    def __init__(self, opts, run, script):
        self.opts, self.run, self.script = opts, run, script

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def query(self, message):
        self.message = message

    async def receive_response(self):
        for m in await self.script(self.run.handlers, self.opts, self):
            yield m


def make_gw(tmp_path, script, **kw):
    return AG.AgentGateway(str(tmp_path), env_fn=lambda: {"X": "1"},
                           client_factory=lambda o, r: FakeClient(o, r, script), **kw)


def make_integ(gw, iid="erp", models=("claude-sonnet-5-5",), tools=CATALOGO, limits=None):
    it, key = gw.registry.create(iid, iid.upper(), models, tools, limits)
    return gw.registry.get(iid), key


def run(coro):
    return asyncio.run(coro)


def body(**kw):
    b = {"message": "oi", "user_ref": "u1", "model": "claude-sonnet-5-5"}
    b.update(kw)
    return b


async def script_leitura(handlers, opts, cl):
    r = await handlers["listar_projetos"]({})
    assert r["is_error"] is False
    return [assistant("Há 2 projetos."), result("Há 2 projetos.")]


# ═══ 1. cadastro e autenticação ══════════════════════════════════════════════════════════
def test_cadastro_guarda_so_hash_e_autentica(tmp_path):
    gw = make_gw(tmp_path, script_leitura)
    it, key = make_integ(gw)
    raw = (tmp_path / "agent_integrations.json").read_text(encoding="utf-8")
    assert key not in raw and it["key_hash"] in raw
    assert gw.registry.authenticate(key)["id"] == "erp"
    assert gw.registry.authenticate(key + "x") is None
    assert gw.registry.authenticate("") is None
    assert gw.registry.authenticate("qualquer-token-legado") is None


def test_id_duplicado_e_catalogo_invalido(tmp_path):
    gw = make_gw(tmp_path, script_leitura)
    make_integ(gw)
    with pytest.raises(ValueError):
        make_integ(gw)
    with pytest.raises(ValueError):
        gw.registry.create("x", "x", [], [{"name": "bash; rm", "input_schema": schema()}])
    with pytest.raises(ValueError):
        gw.registry.create("y", "y", [], [{"name": "ok", "input_schema": {"type": "string"}}])


def test_limites_respeitam_teto(tmp_path):
    gw = make_gw(tmp_path, script_leitura)
    it, _ = make_integ(gw, limits={"max_turns": 9999, "timeout_s": 99999, "concurrency": 0})
    assert it["limits"]["max_turns"] == AG.CEILING["max_turns"]
    assert it["limits"]["timeout_s"] == AG.CEILING["timeout_s"]
    assert it["limits"]["concurrency"] == AG.DEFAULT_LIMITS["concurrency"]


# ═══ 2. fluxo completo: ferramenta de leitura ════════════════════════════════════════════
def test_agente_com_ferramenta_de_leitura(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body(conversation_id="c1"))
        assert http == 200 and r["status"] == "requires_action"
        calls = r["pending_tool_calls"]
        assert [c["name"] for c in calls] == ["listar_projetos"]
        http, r2 = await gw.tool_results(integ, r["run_id"], {"results": [
            {"call_id": calls[0]["call_id"], "content": SECRET_TOOL_TEXT}]})
        assert http == 200 and r2["status"] == "completed" and r2["response"] == "Há 2 projetos."
        assert r2["tools_used"][0]["name"] == "listar_projetos" and r2["tools_used"][0]["ok"] is True
        assert SECRET_TOOL_TEXT not in json.dumps(r2["tools_used"])      # sem conteúdo nem argumentos
        assert r2["request_id"] and r2["duration_ms"] >= 0
    run(go())


def test_varias_chamadas_em_sequencia(tmp_path):
    async def script(h, o, c):
        await h["consultar_projeto"]({"id": "1"})
        await h["consultar_financeiro"]({"id": "1"})
        return [assistant("ok"), result("ok", turns=3)]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body())
        names = []
        while r["status"] == "requires_action":
            c = r["pending_tool_calls"][0]
            names.append(c["name"])
            http, r = await gw.tool_results(integ, r["run_id"], {"results": [{"call_id": c["call_id"], "content": "{}"}]})
        assert names == ["consultar_projeto", "consultar_financeiro"] and r["status"] == "completed"
        assert [t["name"] for t in r["tools_used"]] == names
    run(go())


def test_escrita_recusada_pelo_consumidor_chega_ao_modelo(tmp_path):
    visto = {}

    async def script(h, o, c):
        r = await h["criar_registro"]({"nome": "x"})
        visto["is_error"] = r["is_error"]
        visto["text"] = r["content"][0]["text"]
        return [assistant("Não criei."), result("Não criei.")]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body())
        c = r["pending_tool_calls"][0]
        # o ERP exige confirmação do usuário: devolve is_error + texto; o Órbita só repassa
        http, r = await gw.tool_results(integ, r["run_id"], {"results": [
            {"call_id": c["call_id"], "content": "Operação recusada: o usuário não confirmou.", "is_error": True}]})
        assert r["status"] == "completed" and visto["is_error"] is True and "não confirmou" in visto["text"]
        assert r["tools_used"][0]["ok"] is False
    run(go())


def test_allow_write_false_esconde_ferramentas_de_escrita(tmp_path):
    capturado = {}

    async def script(h, o, c):
        capturado["tools"] = sorted(h)
        return [assistant("ok"), result("ok")]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body(allow_write=False))
        assert r["status"] == "completed" and "criar_registro" not in capturado["tools"]
    run(go())


# ═══ 3. ferramentas não autorizadas / inexistentes ═══════════════════════════════════════
def test_ferramenta_fora_do_catalogo_e_rejeitada(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw)
        for nome in ("ferramenta_nao_autorizada", "Bash", "mcp__outro__x"):
            http, r = await gw.start(integ, body(tools=[nome]))
            assert http == 403 and r["error"]["code"] == "tool_not_allowed" and r["ok"] is False
    run(go())


def test_modelo_nao_autorizado(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body(model="claude-opus-5-5"))
        assert http == 403 and r["error"]["code"] == "model_not_allowed"
    run(go())


def test_modelo_indisponivel_usa_resolver(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura, model_resolver=lambda m: (None, m))
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body())
        assert http == 400 and r["error"]["code"] == "model_unavailable"
    run(go())


def test_superficie_de_seguranca_das_opcoes(tmp_path):
    captured = {}

    async def script(h, o, c):
        captured["o"] = o
        return [assistant("ok"), result("ok")]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw, tools=CATALOGO)
        await gw.start(integ, body(tools=["listar_projetos"]))
        o = captured["o"]
        assert o.tools == []                                           # nenhuma ferramenta nativa
        assert o.allowed_tools == ["mcp__tools__listar_projetos"]
        assert {"Bash", "Read", "Write", "Edit"} <= set(o.disallowed_tools)
        assert o.strict_mcp_config is True and o.setting_sources == []
        assert list(o.mcp_servers) == ["tools"]
        assert o.permission_mode == "default"
        assert str(tmp_path) in o.cwd and "agent_cwd" in o.cwd         # cwd próprio e vazio, não o repositório
        import os
        assert os.listdir(o.cwd) == []
        # defesa em profundidade: o callback nega qualquer coisa fora da lista
        from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny
        assert isinstance(await o.can_use_tool("mcp__tools__listar_projetos", {}), PermissionResultAllow)
        for n in ("Bash", "Read", "mcp__tools__criar_registro", "mcp__outro__x"):
            assert isinstance(await o.can_use_tool(n, {}), PermissionResultDeny)
    run(go())


# ═══ 4. falhas ═══════════════════════════════════════════════════════════════════════════
def test_timeout_do_consumidor_nao_devolver_resultado(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw, limits={"tool_wait_s": 1, "timeout_s": 5})
        integ["limits"]["tool_wait_s"] = 1
        http, r = await gw.start(integ, body())
        assert r["status"] == "requires_action"
        await asyncio.sleep(1.6)
        http, r = gw.get(integ, r["run_id"])
        assert r["status"] == "failed" and r["error"]["code"] == "tool_timeout"
    run(go())


def test_timeout_total_da_execucao(tmp_path):
    async def lento(h, o, c):
        await asyncio.sleep(5)
        return []

    async def go():
        gw = make_gw(tmp_path, lento)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body(timeout=1))
        assert http == 504 and r["status"] == "failed" and r["error"]["code"] == "timeout"
        assert r["error"]["retryable"] is True
    run(go())


def test_cancelamento(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body())
        http, c = await gw.cancel(integ, r["run_id"])
        assert c["status"] == "cancelled" and c["error"]["code"] == "cancelled"
        http, again = await gw.tool_results(integ, r["run_id"], {"results": [{"call_id": "x", "content": "y"}]})
        assert http == 409
        assert gw._active.get("erp", 0) == 0                             # liberou a vaga de concorrência
    run(go())


@pytest.mark.parametrize("texto,code", [
    ("You've hit your weekly limit · resets Dec 9, 4pm (UTC)", "usage_limit"),
    ("API Error: 429 rate_limit_error", "rate_limited"),
    ("Invalid API key · Please run /login", "auth_invalid"),
    ("OAuth token has expired", "session_expired"),
    ("API Error: 529 overloaded_error", "provider_overloaded"),
    ("getaddrinfo ENOTFOUND api.anthropic.com", "network_error"),
    ("algo desconhecido", "internal_error"),
])
def test_erros_do_provedor_classificados(tmp_path, texto, code):
    async def script(h, o, c):
        return [result(texto, is_error=True)]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body())
        assert r["status"] == "failed" and r["error"]["code"] == code and r["ok"] is False
        assert texto not in json.dumps(r)                                # texto cru nunca sai
    run(go())


def test_excecao_do_sdk_vira_erro_estruturado_sem_texto_cru(tmp_path):
    class Boom(Exception):
        stderr = "Error: Not logged in. token sk-ant-api03-SEGREDOSEGREDOSEGREDO"

    async def script(h, o, c):
        raise Boom("falhou")

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body())
        assert r["error"]["code"] == "auth_invalid" and "SEGREDO" not in json.dumps(r)
    run(go())


def test_logs_sem_segredos(tmp_path, caplog):
    class Boom(Exception):
        stderr = "falha estranha sk-ant-api03-SEGREDOSEGREDOSEGREDO user@empresa.com"

    async def script(h, o, c):
        raise Boom("x")

    async def go():
        gw = make_gw(tmp_path, script)
        integ, key = make_integ(gw)
        with caplog.at_level(logging.DEBUG):
            await gw.start(integ, body(message="CPF 123.456.789-09 da Maria"))
        txt = "\n".join(r.getMessage() for r in caplog.records)
        for proibido in ("SEGREDOSEGREDO", "123.456.789-09", "Maria", "user@empresa.com", key):
            assert proibido not in txt
    run(go())


def test_limite_de_chamadas_de_ferramenta(tmp_path):
    async def script(h, o, c):
        for _ in range(5):
            await h["listar_projetos"]({})
        return [assistant("x"), result("x")]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body(max_tool_calls=2))
        n = 0
        while r["status"] == "requires_action" and n < 10:
            n += 1
            c = r["pending_tool_calls"][0]
            http, r = await gw.tool_results(integ, r["run_id"], {"results": [{"call_id": c["call_id"], "content": "ok"}]})
        assert r["status"] == "failed" and r["error"]["code"] == "limit_exceeded" and n == 2
    run(go())


def test_limite_de_turnos_do_sdk(tmp_path):
    async def script(h, o, c):
        assert o.max_turns == 3                                          # pedido só pode REDUZIR
        return [result("", is_error=True, subtype="error_max_turns")]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body(max_turns=3))
        assert r["error"]["code"] == "limit_exceeded"
        http, r = await gw.start(integ, body(max_turns=9999))            # tenta passar do limite da integração
    run(go())


def test_limites_de_tamanho_e_concorrencia(tmp_path):
    async def lento(h, o, c):
        await asyncio.sleep(0.5)
        return [assistant("ok"), result("ok")]

    async def go():
        gw = make_gw(tmp_path, lento)
        integ, _ = make_integ(gw, limits={"message_chars": 10, "concurrency": 1})
        http, r = await gw.start(integ, body(message="x" * 11))
        assert http == 413 and r["error"]["code"] == "too_large"
        t1 = asyncio.create_task(gw.start(integ, body()))
        await asyncio.sleep(0.1)
        http, r = await gw.start(integ, body())
        assert http == 429 and r["error"]["code"] == "busy" and r["error"]["retryable"] is True
        http, ok = await t1
        assert http == 200
        http, ok = await gw.start(integ, body())                         # vaga liberada
        assert http == 200
    run(go())


def test_resultado_de_ferramenta_grande_demais(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw, limits={"tool_result_chars": 20})
        http, r = await gw.start(integ, body())
        c = r["pending_tool_calls"][0]
        http, r2 = await gw.tool_results(integ, r["run_id"], {"results": [{"call_id": c["call_id"], "content": "x" * 21}]})
        assert http == 413
    run(go())


# ═══ 5. replay, isolamento ═══════════════════════════════════════════════════════════════
def test_replay_e_duplicata_de_resultado(tmp_path):
    async def script(h, o, c):
        await h["listar_projetos"]({})
        await asyncio.sleep(0.3)
        return [assistant("ok"), result("ok")]

    async def go():
        gw = make_gw(tmp_path, script)
        integ, _ = make_integ(gw)
        http, r = await gw.start(integ, body())
        c = r["pending_tool_calls"][0]
        res = {"results": [{"call_id": c["call_id"], "content": "a"}]}
        http, _ = await gw.tool_results(integ, r["run_id"], res)
        assert http == 200
        http, again = await gw.tool_results(integ, r["run_id"], res)     # mesmo call_id de novo
        assert http == 409 and again["error"]["code"] == "run_conflict"
        http, bad = await gw.tool_results(integ, r["run_id"], {"results": [{"call_id": "call_inexistente", "content": "a"}]})
        assert http == 409
        http, dup = await gw.tool_results(integ, r["run_id"], {"results": []})
        assert http == 400
    run(go())


def test_isolamento_entre_projetos(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        a, _ = make_integ(gw, "projeto_a")
        b, _ = make_integ(gw, "projeto_b")
        http, r = await gw.start(a, body())
        rid, cid = r["run_id"], r["pending_tool_calls"][0]["call_id"]
        # B não enxerga, não responde, não cancela a execução de A
        assert gw.get(b, rid)[0] == 404
        assert (await gw.tool_results(b, rid, {"results": [{"call_id": cid, "content": "x"}]}))[0] == 404
        assert (await gw.cancel(b, rid))[0] == 404
        assert gw.get(a, rid)[1]["status"] == "requires_action"
        # catálogo de A não vale para B
        a2, _ = make_integ(gw, "projeto_c", tools=[OUTRA_FERRAMENTA])
        assert (await gw.start(a2, body(tools=["listar_projetos"])))[0] == 403
    run(go())


def test_isolamento_de_sessoes_entre_projetos_e_usuarios(tmp_path):
    usados = []

    async def script(h, o, c):
        usados.append(getattr(o, "resume", None))
        return [assistant("ok"), result("ok", sid="S-" + str(len(usados)))]

    async def go():
        gw = make_gw(tmp_path, script)
        a, _ = make_integ(gw, "pa")
        b, _ = make_integ(gw, "pb")
        await gw.start(a, body(conversation_id="conv", user_ref="u1"))    # cria S-1
        await gw.start(a, body(conversation_id="conv", user_ref="u1"))    # retoma S-1
        assert usados[1] == "S-1"
        await gw.start(a, body(conversation_id="conv", user_ref="u2"))    # outro usuário: sessão nova
        await gw.start(b, body(conversation_id="conv", user_ref="u1"))    # outro projeto: sessão nova
        assert usados[2] is None and usados[3] is None
        await gw.start(a, body(conversation_id="outra", user_ref="u1"))
        assert usados[4] is None
    run(go())


def test_sessoes_sobrevivem_a_reinicio_e_expiram(tmp_path):
    async def script(h, o, c):
        return [assistant("ok"), result("ok", sid="S-9")]

    async def go():
        gw = make_gw(tmp_path, script)
        a, _ = make_integ(gw, "pa")
        await gw.start(a, body(conversation_id="c"))
        gw2 = make_gw(tmp_path, script)                                  # "container reiniciado"
        assert gw2.sessions.get("pa", "u1", "c", 100) == "S-9"
        assert gw2.sessions.get("pa", "u1", "c", -1) is None             # expirada
    run(go())


def test_integracao_inativa_e_dados_invalidos(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw)
        for ruim in (body(message=""), body(user_ref=""), body(user_ref="a b/../c"), body(conversation_id="x" * 200),
                     body(tools="listar_projetos"), "texto"):
            assert (await gw.start(integ, ruim))[0] == 400
        gw.registry.set_active("erp", False)
        http, r = await gw.start(gw.registry.get("erp"), body())
        assert http == 403 and r["error"]["code"] == "integration_inactive"
    run(go())


def test_ids_de_execucao_nao_sao_previsiveis(tmp_path):
    async def go():
        gw = make_gw(tmp_path, script_leitura)
        integ, _ = make_integ(gw)
        ids = {(await gw.start(integ, body()))[1]["run_id"] for _ in range(2)}
        assert len(ids) == 2 and all(len(i) >= 28 for i in ids)
    run(go())


# ═══ 6. HTTP: autenticação e compatibilidade ═════════════════════════════════════════════
@pytest.fixture
def http(tmp_path, monkeypatch):
    gw = make_gw(tmp_path, script_leitura)
    integ, key = make_integ(gw)
    monkeypatch.setattr(cw, "AGENTS", gw)
    return TestClient(cw.app, base_url="http://testserver"), key, gw


def test_http_exige_bearer_proprio(http):
    c, key, gw = http
    for h in ({}, {"Authorization": "Bearer " + cw.TOKEN}, {"Authorization": "Bearer nada"}, {"Authorization": key}):
        r = c.post("/api/v1/agents/run", json=body(), headers=h)
        assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"
    # token legado na URL ou no cookie NÃO autoriza a API de agentes
    assert c.post("/api/v1/agents/run?t=" + cw.TOKEN, json=body()).status_code == 401
    c.cookies.set("sid", cw.TOKEN)
    assert c.post("/api/v1/agents/run", json=body()).status_code == 401
    # a chave do agente na URL também não vale
    assert c.post("/api/v1/agents/run?t=" + key, json=body()).status_code == 401


def test_http_chave_de_agente_nao_abre_apis_legadas(http):
    c, key, gw = http
    h = {"Authorization": "Bearer " + key}
    assert c.post("/api/ask", json={"message": "oi"}, headers=h).status_code == 403
    assert c.post("/api/ask?t=" + key, json={"message": "oi"}).status_code == 403
    assert c.post("/api/ask-image", data={"message": "x"}, headers=h).status_code == 403
    assert c.get("/api/sessions", headers=h).status_code in (401, 403, 404)


def test_http_corpo_invalido_e_recurso_alheio(http):
    c, key, gw = http
    h = {"Authorization": "Bearer " + key}
    assert c.post("/api/v1/agents/run", content=b"nao-json", headers=h).status_code == 400
    assert c.get("/api/v1/agents/runs/run_inexistente", headers=h).status_code == 404
    assert c.post("/api/v1/agents/runs/run_x/cancel", headers=h).status_code == 404


def test_http_legado_continua_exigindo_token(http):
    c, key, gw = http
    r = c.post("/api/ask", json={"message": "oi"})
    assert r.status_code == 403 and r.json() == {"error": "forbidden"}
    assert c.get("/api/auth/me").status_code in (200, 401)


def test_contrato_legado_inalterado():
    import inspect
    src = inspect.getsource(cw.api_ask)
    assert "api/v1/agents" not in src and "AGENTS" not in src
    assert "_ask_parse_params" in src


def test_cli_de_administracao(tmp_path, monkeypatch, capsys):
    import importlib.util
    import os
    spec = importlib.util.spec_from_file_location("agent_integration", os.path.join(os.path.dirname(__file__), "scripts", "agent_integration.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setenv("CLAUDE_WEB_DATA_DIR", str(tmp_path))
    tf = tmp_path / "t.json"
    tf.write_text(json.dumps(CATALOGO), encoding="utf-8")
    m.main(["create", "erp", "--name", "ERP", "--models", "claude-sonnet-5-5", "--tools", str(tf)])
    key = [l for l in capsys.readouterr().out.splitlines() if l.startswith(AG.KEY_PREFIX)][0]
    reg = AG.Registry(str(tmp_path / "agent_integrations.json"))
    assert reg.authenticate(key)["id"] == "erp"
    m.main(["rotate-key", "erp"])
    new = [l for l in capsys.readouterr().out.splitlines() if l.startswith(AG.KEY_PREFIX)][0]
    reg.reload(); reg._mtime = None
    assert reg.authenticate(key) is None and reg.authenticate(new)["id"] == "erp"
