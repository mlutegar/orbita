"""Órbita P1.1 - compatibilidade Claude Code x modelo, estados de mensagem e recuperacao de sessao.

Rodar:  python -m pytest test_p1_1_runtime.py -q
Sem Claude Code instalado: funcoes puras + backend com clientes falsos. Prompts sinteticos.
"""
import asyncio
import os
import subprocess
import sys

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import claude_runtime as rt
from cw.run_tracker import RunTracker, stuck_reason
from claude_agent_sdk import AssistantMessage, ToolUseBlock, TextBlock, CLIConnectionError

ERR_MARINA = ("Prompt is too long · automatic compaction failed: API Error: 400 Claude Code 2.1.251 does not "
              "support this model; version 2.1.280 or newer is required. Run 'claude update', or update the "
              "Claude desktop app, then try again.")


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


# ═══ compatibilidade ═══════════════════════════════════════════════════════════════════════
def test_claude_2_1_251_com_opus_5_5_e_incompativel():
    r = rt.check_compat("2.1.251 (Claude Code)", "claude-opus-5-5")
    assert r["status"] == "incompativel" and not r["ok"] and r["required"] == "2.1.280"


def test_runtime_compativel_com_o_modelo():
    assert rt.check_compat("2.1.337", "claude-opus-5-5")["status"] == "ok"
    assert rt.check_compat("2.1.280", "claude-opus-5-5")["status"] == "ok"


def test_requisito_so_reportado_avisa_mas_nao_bloqueia():
    r = rt.check_compat("2.1.282", "claude-sonnet-5-5")
    assert r["status"] == "aviso" and r["ok"] is True       # fonte secundaria: nao bloqueia
    assert rt.check_compat("2.1.282", "claude-opus-5-5")["status"] == "ok"   # minimos NAO sao unicos


def test_versao_ilegivel_ou_modelo_desconhecido_nao_bloqueia():
    assert rt.check_compat("", "claude-opus-5-5")["ok"]
    assert rt.check_compat("2.1.1", "modelo-futuro-x")["status"] == "desconhecido"


def test_minimo_aprendido_do_erro_da_api_vira_bloqueante():
    learned = {}
    assert rt.learn_from_error(ERR_MARINA, "claude-opus-5-5", learned) == {"current": "2.1.251", "required": "2.1.280"}
    assert rt.learn_from_error("API Error: 400 Claude Code 2.1.300 does not support this model; version 2.1.400 or newer is required.",
                               "claude-novo-9", learned)
    assert rt.check_compat("2.1.350", "claude-novo-9", learned)["status"] == "incompativel"
    assert rt.check_compat("2.1.400", "claude-novo-9", learned)["status"] == "ok"


def test_normaliza_ids_com_data_e_sufixo():
    assert rt.normalize_model("claude-opus-5-5-20260101") == "claude-opus-5-5"
    assert rt.normalize_model("claude-opus-5-5[1m]") == "claude-opus-5-5"


# ═══ classificacao de erros ═════════════════════════════════════════════════════════════════
def test_erro_da_marina_e_versao_incompativel_nao_contexto_nem_compactacao():
    c = rt.classify_error(ERR_MARINA)
    assert c["kind"] == "version_incompatible"
    assert "histórico foi preservado" in c["message"] and "2.1.280" in c["message"]


@pytest.mark.parametrize("txt,kind", [
    ("Prompt is too long", "context_exhausted"),
    ("automatic compaction failed: something", "compaction_failed"),
    ("Please run /login · Invalid API key", "auth"),
    ("API Error: 429 rate_limit_error: usage limit reached", "usage_limit"),
    ("getaddrinfo ENOTFOUND api.anthropic.com", "network"),
    ("request timed out after 120s", "timeout"),
    ("Command failed with exit code 1", "subprocess"),
    ("model: claude-x not_found_error", "model_unavailable"),
    ("algo totalmente diferente", "unknown"),
])
def test_classificacao_distingue_tipos(txt, kind):
    assert rt.classify_error(txt)["kind"] == kind


def test_erro_que_nao_e_limite_nao_e_rotulado_como_limite():
    for txt in (ERR_MARINA, "Prompt is too long", "terminated process"):
        assert rt.classify_error(txt)["kind"] != "usage_limit"


def test_classificacao_nao_vaza_segredos():
    c = rt.classify_error("401 Authorization: Bearer sk-ant-api03-ABCDEFGHIJKLMNOP user ana@x.com C:\\Users\\ana\\proj")
    assert "sk-ant-api03-ABC" not in c["details"] and "ana@x.com" not in c["details"] and "\\ana\\" not in c["details"]


# ═══ diagnostico ════════════════════════════════════════════════════════════════════════════
def test_diagnostico_so_campos_permitidos_e_sem_conteudo():
    txt = rt.build_session_diagnostic({"orbita_version": "0.2.0", "cli_version": "2.1.251", "model": "claude-opus-5-5",
                                       "last_error": "token=abc123secret Bearer xyz", "conversation": "SEGREDO DO CLIENTE",
                                       "api_key": "sk-ant-abcdef123456"})
    assert "2.1.251" in txt and "claude-opus-5-5" in txt
    assert "SEGREDO DO CLIENTE" not in txt and "abc123secret" not in txt and "sk-ant" not in txt


# ═══ rastreio de execucoes ═══════════════════════════════════════════════════════════════════
def test_msg_id_duplicado_nao_cria_outra_execucao():
    t = RunTracker()
    a, d1 = t.accept("k", "m1")
    b, d2 = t.accept("k", "m1")
    assert not d1 and d2 and a["run_id"] == b["run_id"]


def test_execucao_terminada_nao_ressuscita_e_orfas_viram_desconhecidas():
    t = RunTracker()
    r, _ = t.accept("k", "m1")
    t.set_state("m1", "done")
    t.set_state("m1", "running")
    assert t.get("m1")["state"] == "done"
    t.accept("k", "m2")
    assert t.mark_orphans_unknown() == 1 and t.get("m2")["state"] == "unknown"


def test_processo_morto_com_aba_ocupada_e_travada():
    assert stuck_reason(True, 100, 110, False) == "process_dead"
    assert stuck_reason(True, 100, 1000, True, stale_s=300) == "no_activity"
    assert stuck_reason(False, 100, 1000, False) == ""
    assert stuck_reason(True, 100, 110, True) == ""


# ═══ pacote distribuido (CI) ════════════════════════════════════════════════════════════════
def _fake_pkg(tmp_path, with_exe):
    d = tmp_path / "pkg"
    (d / "_internal").mkdir(parents=True)
    if with_exe:
        with open(d / "_internal" / "claude.exe", "wb") as f:
            f.seek(6_000_000)
            f.write(b"0")
    return str(d)


def test_instalador_com_executavel_incompativel_falha(tmp_path):
    root = _fake_pkg(tmp_path, True)
    res = rt.inspect_package(root, lambda p: "2.1.251 (Claude Code)", ["claude-opus-5-5"])
    assert res["status"] == "incompativel" and res["problems"]


def test_instalador_com_executavel_compativel_passa(tmp_path):
    res = rt.inspect_package(_fake_pkg(tmp_path, True), lambda p: "2.1.337", ["claude-opus-5-5", "claude-sonnet-5-5"])
    assert res["status"] == "ok"


def test_embutido_abaixo_de_minimo_reportado_reprova(tmp_path):
    res = rt.inspect_package(_fake_pkg(tmp_path, True), lambda p: "2.1.282", ["claude-opus-5-5", "claude-sonnet-5-5"])
    assert res["status"] == "incompativel"


def test_pacote_sem_runtime_e_registrado(tmp_path):
    assert rt.inspect_package(_fake_pkg(tmp_path, False), lambda p: "", ["claude-opus-5-5"])["status"] == "sem-runtime"


def test_script_de_ci_falha_com_pacote_incompativel(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))
    import check_runtime_package as crp
    root = _fake_pkg(tmp_path, True)
    monkeypatch.setattr(crp, "compiled_modules", lambda r: set(crp.REQUIRED_MODULES))
    monkeypatch.setattr(crp, "run_version", lambda p: "2.1.251 (Claude Code)")
    assert crp.main([root]) == 1
    monkeypatch.setattr(crp, "run_version", lambda p: "2.1.337 (Claude Code)")
    assert crp.main([root]) == 1                       # P10.1.30: Opus/Sonnet 5.6 exigem >= 2.1.354 (doc oficial)
    monkeypatch.setattr(crp, "run_version", lambda p: "2.1.358 (Claude Code)")
    assert crp.main([root]) == 0                       # CLI embutido compativel com todos os modelos
    monkeypatch.setattr(crp, "run_version", lambda p: "2.1.282 (Claude Code)")
    assert crp.main([root]) == 1                       # embutido abaixo de um minimo so "reportado" tambem reprova


def test_script_de_ci_arquitetura_com_cli_externo_passa_sem_embutido(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))
    import check_runtime_package as crp
    root = _fake_pkg(tmp_path, False)
    monkeypatch.setattr(crp, "compiled_modules", lambda r: set(crp.REQUIRED_MODULES))
    assert crp.main([root]) == 0                       # NAO exige CLI embutido
    assert crp.main([root, "--require-bundled"]) == 1  # so se a arquitetura passar a exigir


def test_script_de_ci_reprova_sem_modulos_de_recuperacao_no_pacote(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))
    import check_runtime_package as crp
    root = _fake_pkg(tmp_path, False)
    monkeypatch.setattr(crp, "compiled_modules", lambda r: {"cw.claude_locator", "claude_agent_sdk"})
    assert crp.main([root]) == 1                       # falta cw.claude_runtime/cw.run_tracker
    monkeypatch.setattr(crp, "compiled_modules", lambda r: None)
    assert crp.main([root]) == 1                       # nao conseguiu ler o pacote: nao presume ok
    assert crp.main([root, "--allow-unverified-modules"]) == 0


def test_leitor_de_pyz_acha_modulos_num_pacote_pyinstaller_real():
    """Se existir um dist/Orbita compilado (e o PyInstaller), o leitor enxerga modulos de verdade."""
    pytest.importorskip("PyInstaller")
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))
    import check_runtime_package as crp
    dist = os.path.join(os.path.dirname(__file__), "dist", "Orbita")
    if not os.path.isdir(dist):
        pytest.skip("sem dist/Orbita compilado")
    mods = crp.compiled_modules(dist)
    assert mods and "claude_agent_sdk" in mods


def test_script_de_ci_le_os_modelos_oferecidos():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))
    import check_runtime_package as crp
    assert "claude-opus-5-5" in crp.models_offered()


# ═══ backend ═════════════════════════════════════════════════════════════════════════════════
class FakeClient(cw.ClaudeSDKClient):
    """Subclasse sem __init__: so o necessario para o backend."""
    def __init__(self, script=None):
        self.queries, self.script, self.interrupted = [], script or [], False
        self._transport = type("T", (), {"_process": type("P", (), {"returncode": None})()})()

    async def query(self, text):
        self.queries.append(text)

    async def receive_response(self):
        for item in self.script:
            if isinstance(item, BaseException):
                raise item
            yield item

    async def interrupt(self):
        self.interrupted = True

    async def disconnect(self):
        pass


@pytest.fixture
def be(monkeypatch, tmp_path):
    key = "C:/proj-p11::s1"
    events = []
    monkeypatch.setitem(cw.S.paths, key, str(tmp_path))
    monkeypatch.setattr(cw, "emit", lambda k, ev: events.append(dict(ev, key=k)))
    monkeypatch.setattr(cw, "broadcast", lambda ev: events.append(dict(ev)))
    monkeypatch.setattr(cw, "touch_session_meta", lambda k: None)
    monkeypatch.setattr(cw, "flush_transcripts", lambda force=False: None)
    monkeypatch.setattr(cw, "_record_cost", lambda *a, **k: None)
    monkeypatch.setattr(cw, "_ensure_idle_listener", lambda k: None)
    monkeypatch.setattr(cw, "_cancel_idle_listener", lambda k: asyncio.sleep(0))
    monkeypatch.setattr(cw, "_build_fixed_context_prefix", lambda *a, **k: "")
    monkeypatch.setattr(cw, "claude_model_for_key", lambda k: "claude-opus-5-5")
    monkeypatch.setattr(cw, "_session_cli", lambda: ("/fake/claude", "externo"))
    monkeypatch.setattr(cw, "RUNS", RunTracker())
    cw._LEARNED_MIN.clear()
    cw.S.busy.pop(key, None)
    c = TestClient(cw.app, base_url="http://testserver")
    c.cookies.set("sid", cw.TOKEN)
    return type("B", (), dict(key=key, events=events, c=c, mp=monkeypatch, tmp=tmp_path))


def test_mensagem_recusada_pelo_backend_nao_parece_enviada(be):
    r = be.c.post("/api/send", json={"key": "nao-existe::x", "text": "oi", "msg_id": "m1"})
    assert r.status_code == 404 and r.json()["ok"] is False and r.json()["code"] == "session_not_found"
    assert be.c.post("/api/send", json={"key": be.key, "text": "  "}).status_code == 400


def test_reenvio_com_mesmo_msg_id_nao_duplica(be):
    calls = []

    async def fake_run_send(text, key, **kw):
        calls.append(text)
    be.mp.setattr(cw, "run_send", fake_run_send)
    a = be.c.post("/api/send", json={"key": be.key, "text": "oi", "msg_id": "m-dup"}).json()
    b = be.c.post("/api/send", json={"key": be.key, "text": "oi", "msg_id": "m-dup"}).json()
    assert a["ok"] and b["duplicate"] is True and a["run_id"] == b["run_id"] and len(calls) == 1


def test_cli_incompativel_nao_envia_e_preserva_historico(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.251")
    cli = FakeClient()
    be.mp.setitem(cw.S.clients, be.key, cli)
    rec, _ = cw.RUNS.accept(be.key, "m1")
    run(cw._run_send_locked("mensagem curta", be.key, extra_emit={"msg_id": "m1", "run_id": rec["run_id"]}))
    assert cli.queries == []                                   # NAO foi ao CLI: sem ciclo de erros 400
    assert any(e["type"] == "user" and e["text"] == "mensagem curta" for e in be.events)   # preservada
    err = [e for e in be.events if e["type"] == "error"][0]
    assert err["kind"] == "version_incompatible" and "Atualize" in err["next_step"]
    assert cw.RUNS.get("m1")["state"] == "failed" and not cw.S.busy.get(be.key)


def test_runtime_compativel_envia_e_conclui(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")
    cli = FakeClient([AssistantMessage(content=[TextBlock(text="ola")], model="claude-opus-5-5")])
    be.mp.setitem(cw.S.clients, be.key, cli)
    cw.RUNS.accept(be.key, "m2")
    run(cw._run_send_locked("oi", be.key, extra_emit={"msg_id": "m2"}))
    assert cli.queries and cw.RUNS.get("m2")["state"] == "done"
    assert any(e["type"] == "msg_state" and e["state"] == "running" for e in be.events)


def test_erro_400_de_versao_vindo_do_cli_vira_mensagem_clara_e_aprende_minimo(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")   # preflight passa; a API recusa
    cli = FakeClient([AssistantMessage(content=[TextBlock(text=ERR_MARINA)], model="x", error="invalid_request")])
    be.mp.setitem(cw.S.clients, be.key, cli)
    cw.RUNS.accept(be.key, "m3")
    run(cw._run_send_locked("oi", be.key, extra_emit={"msg_id": "m3"}))
    err = [e for e in be.events if e["type"] == "error"][0]
    assert err["kind"] == "version_incompatible"
    assert not any(e["type"] == "assistant" for e in be.events)        # texto cru do CLI nao aparece
    assert cw._LEARNED_MIN.get("claude-opus-5-5") == "2.1.280"
    assert cw.RUNS.get("m3")["state"] == "failed"


def test_sessao_longa_com_mensagem_curta_contexto_esgotado(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")
    cli = FakeClient([AssistantMessage(content=[TextBlock(text="Prompt is too long")], model="x", error="invalid_request")])
    be.mp.setitem(cw.S.clients, be.key, cli)
    run(cw._run_send_locked("ok", be.key))
    assert [e for e in be.events if e["type"] == "error"][0]["kind"] == "context_exhausted"


def test_falha_na_compactacao_nao_inutiliza_a_sessao(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")
    cli = FakeClient([AssistantMessage(content=[TextBlock(text="Prompt is too long · automatic compaction failed")], model="x", error="x")])
    be.mp.setitem(cw.S.clients, be.key, cli)
    run(cw._run_send_locked("ok", be.key))
    assert [e for e in be.events if e["type"] == "error"][0]["kind"] == "compaction_failed"
    assert not cw.S.busy.get(be.key)                                   # liberada: da para recuperar/tentar de novo
    r = be.c.post("/api/session/recover", json={"key": be.key}).json()
    assert r["ok"] and any(o["id"] == "draft" for o in r["options"])


def test_processo_morto_apos_ferramenta_nao_reenvia(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")
    tool = AssistantMessage(content=[ToolUseBlock(id="t1", name="Bash", input={"command": "rm -rf x"})], model="x")
    cli = FakeClient([tool, CLIConnectionError("terminated process")])
    be.mp.setitem(cw.S.clients, be.key, cli)
    recon = []

    async def fake_recon(k):
        recon.append(k)
        return FakeClient()
    be.mp.setattr(cw, "_reconnect_client", fake_recon)
    cw.RUNS.accept(be.key, "m4")
    run(cw._run_send_locked("faça algo", be.key, extra_emit={"msg_id": "m4"}))
    assert recon == [] and len(cli.queries) == 1                       # NENHUMA reexecucao automatica
    assert any(e["type"] == "sys" and "Nada foi reenviado" in e["text"] for e in be.events)
    assert cw.RUNS.get("m4")["state"] == "failed" and not cw.S.busy.get(be.key)


def test_processo_morto_antes_de_qualquer_atividade_reconecta_uma_vez(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")
    cli = FakeClient([CLIConnectionError("terminated process")])
    new = FakeClient([AssistantMessage(content=[TextBlock(text="ok")], model="x")])
    be.mp.setitem(cw.S.clients, be.key, cli)

    async def fake_recon(k):
        return new
    be.mp.setattr(cw, "_reconnect_client", fake_recon)
    cw.RUNS.accept(be.key, "m5")
    run(cw._run_send_locked("oi", be.key, extra_emit={"msg_id": "m5"}))
    assert len(new.queries) == 1 and cw.RUNS.get("m5")["state"] == "done"


def test_runs_consulta_estado_real_apos_reconexao_e_reinicio(be):
    cw.RUNS.accept(be.key, "m6")
    cw.S.busy[be.key] = True
    r = be.c.get("/api/runs", params={"key": be.key}).json()
    assert r["busy"] and r["pending"] and r["pending"][0]["msg_id"] == "m6"
    cw.S.busy[be.key] = False
    # "reinicio do Orbita": tracker novo -> o msg_id some; o navegador trata como resultado desconhecido
    be.mp.setattr(cw, "RUNS", RunTracker())
    r2 = be.c.get("/api/runs", params={"key": be.key}).json()
    assert r2["runs"] == [] and r2["pending"] == []


def test_execucao_travada_processo_morto_e_detectada_e_cancelada_com_confirmacao(be):
    cli = FakeClient()
    cli._transport._process.returncode = 1                           # processo morreu
    be.mp.setitem(cw.S.clients, be.key, cli)
    cw.S.busy[be.key] = True
    cw.RUNS.accept(be.key, "m7")
    r = be.c.post("/api/session/recover", json={"key": be.key}).json()
    assert r["stuck"] == "process_dead" and any(o["id"] == "cancel" for o in r["options"])
    assert "NÃO as repete" in r["warning"] or "NÃO" in r["warning"]
    assert be.c.post("/api/session/recover", json={"key": be.key, "action": "cancel"}).status_code == 400   # sem confirmar
    ok = be.c.post("/api/session/recover", json={"key": be.key, "action": "cancel", "confirm": True}).json()
    assert ok["ok"] and not cw.S.busy[be.key] and cw.RUNS.get("m7")["state"] == "cancelled"
    assert cli.interrupted is False                                  # processo morto: nada a matar


def test_retomar_bloqueado_enquanto_runtime_incompativel(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.251")
    be.mp.setitem(cw.S.clients, be.key, FakeClient())
    r = be.c.post("/api/session/recover", json={"key": be.key, "action": "reconnect"})
    assert r.status_code == 409 and r.json()["code"] == "version_incompatible"
    i = be.c.post("/api/session/recover", json={"key": be.key}).json()
    assert i["incompatible"]["kind"] == "version_incompatible" and i["options"][0]["id"] == "update_runtime"


def test_recuperacao_apos_atualizar_retoma_sem_reenviar(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")
    be.mp.setitem(cw.S.clients, be.key, FakeClient())
    new = FakeClient()

    async def fake_recon(k):
        return new
    be.mp.setattr(cw, "_reconnect_client", fake_recon)
    r = be.c.post("/api/session/recover", json={"key": be.key, "action": "reconnect"}).json()
    assert r["ok"] and new.queries == []


def test_rascunho_de_recuperacao_preserva_historico(be):
    hist = [{"type": "user", "text": "pedido original"}, {"type": "assistant", "text": "resposta " * 400}]
    be.mp.setitem(cw.S.transcripts, be.key, list(hist))
    r = be.c.post("/api/session/recover", json={"key": be.key, "action": "draft"}).json()
    assert "pedido original" in r["draft"] and "cortado" in r["draft"]   # corte avisado, nunca silencioso
    assert cw.S.transcripts[be.key] == hist                              # historico intacto


def _local(be, v=True):
    be.mp.setattr(cw, "_is_local_request", lambda req: v)
    be.mp.setattr(cw, "is_server_instance", lambda: False)
    be.c.headers["host"] = "localhost:8765"                  # P3.2: o gate estrito exige Host local


def test_atualizar_claude_via_proxy_ou_tunel_em_loopback_e_negado(be):
    be.mp.setattr(cw, "_admin_gate", lambda req: None)
    _local(be)
    calls = []
    be.mp.setattr(subprocess, "run", lambda *a, **k: calls.append(a))
    for hdr in ({"x-forwarded-for": "203.0.113.7"}, {"cf-connecting-ip": "203.0.113.7"}, {"via": "1.1 nginx"}):
        r = be.c.post("/api/claude-runtime/update", json={"confirm": True}, headers=hdr)
        assert r.status_code == 403 and r.json()["code"] == "local_only", hdr
    be.c.headers["host"] = "orbita.exemplo.com"              # túnel que mantém o Host público
    assert be.c.post("/api/claude-runtime/update", json={"confirm": True}).json()["code"] == "local_only"
    assert calls == []


def test_atualizar_claude_com_proxy_que_limpa_cabecalhos_e_negado_pela_prova_do_processo(be):
    be.mp.setattr(cw, "_admin_gate", lambda req: None)
    _local(be)
    be.mp.setattr(cw, "_peer_proven_local", lambda req: False)   # o dono do socket é cloudflared/ngrok/nginx...
    calls = []
    be.mp.setattr(subprocess, "run", lambda *a, **k: calls.append(a))
    r = be.c.post("/api/claude-runtime/update", json={"confirm": True})
    assert r.status_code == 403 and r.json()["code"] == "local_only" and calls == []


def test_atualizar_claude_remoto_e_negado_mesmo_sendo_admin_e_confirmando(be):
    be.mp.setattr(cw, "_admin_gate", lambda req: None)      # admin "valido"
    _local(be, False)                                        # mas a requisicao vem de fora do computador
    calls = []
    be.mp.setattr(subprocess, "run", lambda *a, **k: calls.append(a))
    r = be.c.post("/api/claude-runtime/update", json={"confirm": True})
    assert r.status_code == 403 and r.json()["code"] == "local_only" and calls == []


def test_atualizar_claude_em_servidor_vps_e_negado(be):
    be.mp.setattr(cw, "_admin_gate", lambda req: None)
    be.mp.setattr(cw, "_is_local_request", lambda req: True)
    be.mp.setattr(cw, "is_server_instance", lambda: True)
    assert be.c.post("/api/claude-runtime/update", json={"confirm": True}).json()["code"] == "local_only"


def test_atualizar_claude_exige_admin(be):
    _local(be)
    be.mp.setattr(cw, "_is_admin_req", lambda req: False)
    r = be.c.post("/api/claude-runtime/update", json={"confirm": True})
    assert r.status_code == 403 and r.json()["code"] == "admin_only"


def test_envio_e_bloqueado_enquanto_o_claude_esta_sendo_atualizado(be):
    be.mp.setitem(cw._RUNTIME_STATE, "updating", True)
    cli = FakeClient()
    be.mp.setitem(cw.S.clients, be.key, cli)
    run(cw._run_send_locked("oi", be.key))
    assert cli.queries == [] and any(e["type"] == "error" and "Atualizando" in e["title"] for e in be.events)


def test_atualizar_claude_exige_confirmacao_nao_roda_com_sessao_ativa_nem_no_embutido(be):
    _local(be)
    be.mp.setattr(cw, "_admin_gate", lambda req: None)
    assert be.c.post("/api/claude-runtime/update", json={}).status_code == 400
    cw.S.busy[be.key] = True
    assert be.c.post("/api/claude-runtime/update", json={"confirm": True}).json()["code"] == "sessions_active"
    cw.S.busy[be.key] = False
    be.mp.setattr(cw, "_session_cli", lambda: ("/x/_bundled/claude", "sdk-embutido"))
    assert be.c.post("/api/claude-runtime/update", json={"confirm": True}).json()["code"] == "bundled_runtime"


def test_atualizar_claude_externo_roda_claude_update_e_le_versao_nova(be, monkeypatch):
    _local(be)
    be.mp.setattr(cw, "_admin_gate", lambda req: None)
    vers = iter(["2.1.251", "2.1.337"])
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: next(vers))
    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, "Updated", "")
    monkeypatch.setattr(subprocess, "run", fake_run)
    r = be.c.post("/api/claude-runtime/update", json={"confirm": True}).json()
    assert seen["cmd"][-1] == "update" and r["ok"] and r["before"] == "2.1.251" and r["after"] == "2.1.337" and r["changed"]


def test_snapshot_mostra_cli_externo_diferente_do_embutido(be):
    be.mp.setattr(cw, "_session_cli", lambda: ("/usr/bin/claude", "externo"))
    be.mp.setattr(cw, "_sdk_bundled_path", lambda: "/sdk/_bundled/claude")
    be.mp.setattr(cw, "claude_cli_effective", lambda: {"path": "/usr/bin/claude", "source": "path"})
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.251" if p == "/usr/bin/claude" else "2.1.337")
    s = cw._runtime_snapshot()
    assert s["differs"] and s["external"]["version"] == "2.1.251" and s["bundled"]["version"] == "2.1.337"
    assert s["effective"]["origin"] == "externo" and "claude-opus-5-5" in s["incompatible"]
    assert s["actions"]["update_claude_code"] is True


def test_diagnostico_da_sessao_nao_contem_conversa(be):
    be.mp.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.251")
    be.mp.setitem(cw.S.transcripts, be.key, [{"type": "user", "text": "DADO PRIVADO DO CLIENTE"}])
    cw._LAST_ERROR[be.key] = {"kind": "auth", "details": "Bearer sk-ant-api03-SEGREDOSEGREDO", "ts": 0}
    cw.RUNS.accept(be.key, "m8")
    txt = be.c.get("/api/session/diagnostic", params={"key": be.key}).json()["text"]
    assert "2.1.251" in txt and "claude-opus-5-5" in txt and "run_" in txt
    assert "DADO PRIVADO" not in txt and "SEGREDOSEGREDO" not in txt


def test_cache_de_versao_e_invalidado_quando_o_executavel_muda(tmp_path, monkeypatch):
    exe = tmp_path / "claude"
    exe.write_text("v1")
    seq = iter(["2.1.251", "2.1.337"])
    monkeypatch.setattr(cw, "_loc", lambda: type("L", (), {"run_version": staticmethod(lambda p, timeout=10: {"ok": True, "version": next(seq)})}))
    cw._CLI_VERSIONS.clear()
    assert cw._cli_version(str(exe)) == "2.1.251"
    assert cw._cli_version(str(exe)) == "2.1.251"            # cache enquanto nada muda
    exe.write_text("v2-atualizado")                          # `claude update` troca o arquivo
    os.utime(exe, ns=(10**18, 10**18))
    assert cw._cli_version(str(exe)) == "2.1.337"


def test_snapshot_so_oferece_atualizar_localmente(be):
    _local(be, False)
    r = be.c.get("/api/claude-runtime").json()
    assert r["local"] is False
    _local(be, True)
    assert be.c.get("/api/claude-runtime").json()["local"] is True
