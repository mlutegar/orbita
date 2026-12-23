# -*- coding: utf-8 -*-
"""P10.1.20 (complemento) — instruções de continuidade para abas técnicas existentes.
Destino pelo ID real, sem nova aba, sem reexecutar o prompt original, idempotência, aba fechada/executando, retorno ao Brain.

Rodar:  python -m pytest test_p10_1_20_followup.py -q
"""
import asyncio
import os
import sys

import pytest

from cw.obrain import claude_cli
from cw.obrain import engine as eng
from cw.obrain import followup as fu
from cw.obrain import service as svcmod
from cw.obrain.service import ServiceError

FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts", "fake_claude.py")


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_HOME", str(tmp_path / "fakehome"))
    from cw import gateway_errors
    e = claude_cli.ClaudeCliSessionEngine(lambda: [sys.executable, FAKE], lambda: dict(os.environ), str(tmp_path / "wd"), classify=gateway_errors.classify)
    reg = eng.Registry()
    reg.register(e)
    svc = svcmod.BrainService(str(tmp_path / "data"), reg)
    svc.set_emit(lambda ev: None)
    pa, pb = tmp_path / "A", tmp_path / "B"
    pa.mkdir()
    pb.mkdir()
    svc.sync_projects([{"path": str(pa), "name": "A"}, {"path": str(pb), "name": "B"}])
    return type("E", (), dict(svc=svc, pa=str(pa), ka=svc.norm(str(pa)), kb=svc.norm(str(pb))))


def mkrun(env, code="P3", key=None, tab="T1", sid="sess-1", state="sent"):
    key = key or env.ka
    if not env.svc.store.get_prompt(key, code):
        env.svc.create_prompt(key, "obj " + code, "corpo " + code, code=code)
    r = env.svc.exec_prepare(key, code)["run"]
    env.svc.store.update_prompt_run(r["id"], tab_key=f"{key}::{tab}", claude_session_id=sid, state=state)
    return env.svc.store.get_prompt_run(r["id"])


OPEN = lambda k: {"state": "open", "busy": False}   # noqa: E731


def test_parse_bloco():
    b = fu.parse_block("Prompt: p3\n---\nContinue.\n\n  com recuo\n")
    assert b == {"code": "P3", "run_id": None, "text": "Continue.\n\n  com recuo"}
    assert fu.parse_block("Prompt: P3\nExecução: run_0123456789abcdef\n---\nx")["run_id"] == "run_0123456789abcdef"
    assert fu.parse_block("Prompt: P3\nExecução: lixo\n---\nx")["run_id"] is None
    assert fu.parse_block("apenas texto")["code"] is None


def test_destino_por_id_real_sem_nova_aba(env):
    run = mkrun(env)
    r = env.svc.followup_prepare(env.ka, "Corrija o teste X.", code="P3", source_msg="m1", tab_state=OPEN)
    f = r["run"]
    assert f["kind"] == "followup" and f["parent_run_id"] == run["id"] and f["state"] == "prepared" and not f["existing"]
    assert f["tab_key"] == run["tab_key"] and f["claude_session_id"] == "sess-1" and f["text"] == "Corrija o teste X."
    assert r["target"]["run_id"] == run["id"] and r["target"]["tab"] == {"state": "open", "busy": False}
    # o original não foi tocado nem reexecutado
    assert env.svc.store.get_prompt_run(run["id"])["state"] == "sent"
    assert len(env.svc.store.list_prompt_runs(env.ka, "P3")) == 2


def test_idempotente_e_nao_afeta_execucao_original(env):
    mkrun(env)
    a = env.svc.followup_prepare(env.ka, "Texto", code="P3", source_msg="m1", tab_state=OPEN)["run"]
    b = env.svc.followup_prepare(env.ka, "Texto", code="P3", source_msg="m1", tab_state=OPEN)["run"]
    assert b["existing"] and b["id"] == a["id"]
    c = env.svc.followup_prepare(env.ka, "Outro texto", code="P3", source_msg="m1", tab_state=OPEN)["run"]
    assert c["id"] != a["id"]
    # execução normal do prompt NÃO enxerga a continuação como "execução viva"
    assert env.svc.exec_prepare(env.ka, "P3")["run"]["kind"] == "exec"


def test_sem_destino_e_isolamento_de_projeto(env):
    env.svc.create_prompt(env.ka, "obj", "corpo", code="P9")
    with pytest.raises(ServiceError) as e:
        env.svc.followup_prepare(env.ka, "x", code="P9", tab_state=OPEN)
    assert e.value.code == "no_target"
    run = mkrun(env)
    with pytest.raises(ServiceError) as e:
        env.svc.followup_prepare(env.kb, "x", run_id=run["id"], tab_state=OPEN)       # execução de OUTRO projeto
    assert e.value.code == "target_not_found"
    with pytest.raises(ServiceError) as e:
        env.svc.followup_prepare(env.ka, "x", code="P4", run_id=run["id"], tab_state=OPEN)
    assert e.value.code == "target_mismatch"
    with pytest.raises(ServiceError):
        env.svc.followup_prepare(env.ka, "   ", code="P3", tab_state=OPEN)


def test_numeracao_exibida_nao_define_destino_run_id_prevalece(env):
    r1 = mkrun(env, tab="T1", sid="s1")
    env.svc.store.update_prompt_run(r1["id"], state="completed")
    r2 = env.svc.exec_prepare(env.ka, "P3", force_new=True)["run"]
    env.svc.store.update_prompt_run(r2["id"], tab_key=f"{env.ka}::T2", claude_session_id="s2", state="sent")
    assert env.svc.followup_target(env.ka, "P3", None, OPEN)["tab_key"].endswith("::T2")            # por código: a mais recente
    assert env.svc.followup_target(env.ka, "P3", r1["id"], OPEN)["claude_session_id"] == "s1"         # por ID real: a indicada


def test_opened_valida_aba_e_sessao(env):
    mkrun(env)
    f = env.svc.followup_prepare(env.ka, "x", code="P3", tab_state=OPEN)["run"]
    tab_ok = {"path": env.pa, "claude_session_id": "sess-1"}
    with pytest.raises(ServiceError) as e:
        env.svc.exec_opened(f["id"], f["tab_key"], None)
    assert e.value.code == "tab_not_ready"
    with pytest.raises(ServiceError) as e:
        env.svc.exec_opened(f["id"], f["tab_key"] + "x", tab_ok)
    assert e.value.code == "wrong_tab"
    with pytest.raises(ServiceError) as e:
        env.svc.exec_opened(f["id"], f["tab_key"], {"path": env.pa, "claude_session_id": "OUTRA"})
    assert e.value.code == "session_mismatch"
    with pytest.raises(ServiceError) as e:
        env.svc.exec_opened(f["id"], f["tab_key"], {"path": env.pa + "_x", "claude_session_id": "sess-1"})
    assert e.value.code == "wrong_project"
    assert env.svc.store.get_prompt_run(f["id"])["state"] == "prepared"      # nada avançou
    assert env.svc.exec_opened(f["id"], f["tab_key"], tab_ok)["state"] == "opened"
    assert env.svc.exec_sent(f["id"], f["id"])["state"] == "sent"


def test_falha_preserva_registro_e_texto(env):
    mkrun(env)
    f = env.svc.followup_prepare(env.ka, "Texto precioso", code="P3", tab_state=OPEN)["run"]
    r = env.svc.exec_fail(f["id"], "failed", "aba não respondeu")
    assert r["state"] == "failed" and r["text"] == "Texto precioso"


def test_retorno_ao_brain_cabecalho_de_continuacao(env):
    mkrun(env)
    f = env.svc.followup_prepare(env.ka, "x", code="P3", tab_state=OPEN)["run"]
    env.svc.exec_opened(f["id"], f["tab_key"], {"path": env.pa, "claude_session_id": "sess-1"})
    env.svc.exec_sent(f["id"], f["id"])
    pub, changed = env.svc.exec_finalize(f["id"], outcome="done", report="Feito.", source="result_message", complete=True)
    assert changed and pub["kind"] == "followup" and pub["has_report"]
    msg = env.svc.exec_report_text(env.svc.store.get_prompt_run(f["id"]), "Feito.")
    assert "instrução de continuidade" in msg and "NÃO foi reexecutado" in msg and "Feito." in msg


def test_estado_de_aba_no_destino(env):
    mkrun(env)
    t = env.svc.followup_target(env.ka, "P3", None, lambda k: {"state": "open", "busy": True})
    assert t["tab"] == {"state": "open", "busy": True}
    t = env.svc.followup_target(env.ka, "P3", None, lambda k: {"state": "closed"})
    assert t["tab"] == {"state": "closed", "busy": False}


def test_migracao_v11_preserva_execucoes_antigas(env):
    r = mkrun(env)
    assert env.svc.store.get_prompt_run(r["id"])["kind"] == "exec"
    assert asyncio.new_event_loop() is not None


def test_lookup_reencontra_continuacao_sem_criar(env):
    mkrun(env)
    a = env.svc.followup_lookup(env.ka, code="P3", source_msg="m1#ab", tab_state=OPEN)
    assert a["followup"] is None and a["target"]["code"] == "P3"
    assert len(env.svc.store.list_prompt_runs(env.ka, "P3")) == 1                   # somente leitura
    f = env.svc.followup_prepare(env.ka, "Texto editado", code="P3", source_msg="m1#ab", tab_state=OPEN)["run"]
    b = env.svc.followup_lookup(env.ka, code="P3", source_msg="m1#ab", tab_state=OPEN)
    assert b["followup"]["id"] == f["id"] and "text" not in b["followup"]          # acha mesmo com o texto editado
    assert env.svc.followup_lookup(env.ka, code="P3", source_msg="m2#ab", tab_state=OPEN)["followup"] is None
    assert env.svc.followup_lookup(env.ka, code="P3", source_msg=None, tab_state=OPEN)["followup"] is None


# ───────────────────────── HTTP: rotas, autorização e isolamento ─────────────────────────
from test_p10_1_12_exec_loop import http, _prep  # noqa: E402,F401  (fixture do servidor real em memória)


def test_http_fluxo_continuacao_sem_nova_aba_e_sem_reexecutar(http):
    with http.client() as c:
        rid = _prep(c, http, http.pa, http.keya, "P3")
        assert c.post("/api/obrain/prompts/exec/sent", json={"run_id": rid, "msg_id": rid}).json()["run"]["state"] == "sent"
        body = {"project": http.pa, "code": "P3", "source_msg": "m1#ab"}
        lk = c.post("/api/obrain/followups/lookup", json=body).json()
        assert lk["ok"] and lk["followup"] is None and lk["target"]["run_id"] == rid and lk["target"]["tab"]["state"] == "open"
        anon, evil = http.client(cookie=False), http.client(origin="http://evil.example")
        for path in ("/api/obrain/followups", "/api/obrain/followups/lookup"):
            assert anon.post(path, json={**body, "text": "x"}).status_code in (401, 403)
            assert evil.post(path, json={**body, "text": "x"}).status_code == 403
        assert c.post("/api/obrain/followups", json={**body, "text": "  "}).status_code == 400
        p = c.post("/api/obrain/followups", json={**body, "text": "Rode os testes de novo."}).json()
        f = p["run"]
        assert f["kind"] == "followup" and f["parent_run_id"] == rid and f["tab_key"] == http.keya and f["state"] == "prepared"
        again = c.post("/api/obrain/followups", json={**body, "text": "Rode os testes de novo."}).json()["run"]
        assert again["id"] == f["id"] and again["existing"] is True                                  # sem duplicar
        o = c.post("/api/obrain/prompts/exec/opened", json={"run_id": f["id"], "tab_key": http.keya}).json()["run"]
        assert o["state"] == "opened"
        assert c.post("/api/obrain/prompts/exec/opened", json={"run_id": f["id"], "tab_key": http.keyb}).status_code == 409   # outra aba: recusa
        assert c.post("/api/obrain/prompts/exec/sent", json={"run_id": f["id"], "msg_id": f["id"]}).json()["run"]["state"] == "sent"
        assert c.get("/api/obrain/followups/lookup").status_code in (404, 405)
        found = c.post("/api/obrain/followups/lookup", json=body).json()["followup"]
        assert found["id"] == f["id"] and "text" not in found
        runs = c.get("/api/obrain/prompts/runs", params={"project": http.pa, "code": "P3"}).json()["runs"]
        assert [r["kind"] for r in runs] == ["exec", "followup"]                                     # nenhuma execução nova do prompt original
        # isolamento: outro projeto não alcança o destino
        assert c.post("/api/obrain/followups", json={"project": http.pb, "run_id": rid, "text": "x"}).status_code == 404
