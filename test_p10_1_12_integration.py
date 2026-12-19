# -*- coding: utf-8 -*-
"""P10.1.12 — integração com o executor REAL (run_send do Órbita) usando cliente do Claude FALSO: o desfecho e o relatório final da execução
do Brain chegam ao prompt_runs pelos eventos do executor (ResultMessage), sem polling e sem chamar o Brain.

Rodar:  python -m pytest test_p10_1_12_integration.py -q
"""
import asyncio
import os

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock
from starlette.testclient import TestClient

import claude_web as cw
from cw.run_tracker import RunTracker
from test_p1_1_runtime import FakeClient


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def result_msg(text, is_error=False):
    return ResultMessage(subtype="success", duration_ms=10, duration_api_ms=8, is_error=is_error, num_turns=1, session_id="sess-abc",
                         total_cost_usd=0.0, usage=None, result=text)


@pytest.fixture
def be(monkeypatch, tmp_path):
    proj = tmp_path / "Lowtax"
    proj.mkdir()
    key = f"{cw.norm(str(proj))}::s1"
    events = []
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path / "d"))
    os.makedirs(tmp_path / "d", exist_ok=True)
    monkeypatch.setattr(cw, "_OB_SVC", None)
    monkeypatch.setitem(cw.S.paths, key, str(proj))
    monkeypatch.setattr(cw, "emit", lambda k, ev: events.append(dict(ev, key=k)))
    monkeypatch.setattr(cw, "broadcast", lambda ev: events.append(dict(ev)))
    monkeypatch.setattr(cw, "touch_session_meta", lambda k: None)
    monkeypatch.setattr(cw, "flush_transcripts", lambda force=False: None)
    monkeypatch.setattr(cw, "_record_cost", lambda *a, **k: None)
    monkeypatch.setattr(cw, "_ensure_idle_listener", lambda k: None)
    monkeypatch.setattr(cw, "_cancel_idle_listener", lambda k: asyncio.sleep(0))
    monkeypatch.setattr(cw, "_build_fixed_context_prefix", lambda *a, **k: "")
    monkeypatch.setattr(cw, "claude_model_for_key", lambda k: "claude-sonnet-5-5")
    monkeypatch.setattr(cw, "_session_cli", lambda: ("/fake/claude", "externo"))
    monkeypatch.setattr(cw, "_cli_version", lambda p, fresh=False: "2.1.337")
    monkeypatch.setattr(cw, "RUNS", RunTracker())
    cw.S.busy.pop(key, None)
    svc = cw._obrain_service()
    svc.set_emit(events.append)
    svc.sync_projects([{"path": str(proj), "name": "Lowtax"}])
    return type("B", (), dict(key=key, events=events, mp=monkeypatch, svc=svc, k=svc.norm(str(proj)), tmp=tmp_path))


def new_run(be, code="P3", mode="review"):
    be.svc.create_prompt(be.k, "obj", "corpo", code=code)
    r = be.svc.exec_prepare(be.k, code, return_mode=mode)["run"]
    be.svc.store.update_prompt_run(r["id"], tab_key=be.key, state="sent")
    return r["id"]


def drive(be, rid, script, before=None):
    cli = FakeClient(script)
    be.mp.setitem(cw.S.clients, be.key, cli)
    cw.RUNS.accept(be.key, rid)
    if before:
        before()

    async def go():
        await cw._run_send_locked("texto do prompt", be.key, extra_emit={"msg_id": rid})
        await asyncio.sleep(0.6)
    run(go())
    return be.svc.store.get_prompt_run(rid)


def test_conclusao_real_grava_desfecho_resposta_final_e_pede_confirmacao(be):
    rid = new_run(be)
    r = drive(be, rid, [AssistantMessage(content=[TextBlock(text="trecho intermediário"), ToolUseBlock(id="t1", name="Bash", input={"command": "pytest"})], model="m"),
                        AssistantMessage(content=[TextBlock(text="Relatório parcial na tela")], model="m"),
                        result_msg("## Relatório final\n- escopo ok\n- 12 testes passaram\n- commit abc1234\nCaminho: C:\\proj\\é.txt")])
    assert r["outcome"] == "done" and r["state"] == "completed" and r["report_complete"] == 1 and r["report_source"] == "result_message"
    assert r["report_text"].startswith("## Relatório final") and "12 testes passaram" in r["report_text"] and "é.txt" in r["report_text"]     # não é o "último trecho"
    assert r["tool_count"] == 1 and r["duration_s"] is not None and r["report_state"] == "pending_review" and r["model"]
    assert cw.RUNS.get(rid)["state"] == "done"
    brain_msgs = be.svc.store.get_or_create_conversation(be.k, "Brain", "claude")
    assert be.svc.store.messages(brain_msgs["id"]) == []                                  # acompanhar NÃO chama o Brain


def test_modo_manual_deixa_disponivel_e_nao_pede_confirmacao(be):
    rid = new_run(be, "P4", "manual")
    r = drive(be, rid, [AssistantMessage(content=[TextBlock(text="x")], model="m"), result_msg("Final manual")])
    assert r["report_state"] == "available" and r["report_text"] == "Final manual"


def test_sem_resultado_final_o_relatorio_e_marcado_incompleto(be):
    rid = new_run(be, "P5")
    r = drive(be, rid, [AssistantMessage(content=[TextBlock(text="só isto foi dito")], model="m")])
    assert r["outcome"] == "done" and r["report_complete"] == 0 and r["report_source"] == "last_assistant_text" and r["report_state"] == "available"


def test_nenhuma_resposta_nao_fabrica_relatorio(be):
    rid = new_run(be, "P6")
    r = drive(be, rid, [])
    assert r["has_report"] if False else not (r["report_text"] or "").strip()
    assert r["report_state"] == "none"


def test_falha_do_executor_nao_vira_sucesso(be):
    rid = new_run(be, "P7")
    r = drive(be, rid, [AssistantMessage(content=[TextBlock(text="API Error: 500 internal")], model="m", error="server_error")])
    assert r["outcome"] == "failed" and r["state"] == "failed" and r["report_state"] != "pending_review"


def test_cancelamento_preserva_parcial_e_nao_gera_novo_prompt(be):
    rid = new_run(be, "P8")
    r = drive(be, rid, [AssistantMessage(content=[TextBlock(text="fiz metade")], model="m")], before=lambda: cw.RUNS.set_state(rid, "cancelled"))
    assert r["outcome"] == "cancelled" and r["state"] == "cancelled" and "fiz metade" in r["report_text"] and r["report_complete"] == 0
    assert r["report_state"] == "available"
    assert [x["code"] for x in be.svc.store.list_prompt_runs(be.k)] == ["P8"]             # nenhum prompt/execução novo


def test_mensagem_comum_da_aba_nao_toca_prompt_runs(be):
    cli = FakeClient([AssistantMessage(content=[TextBlock(text="oi")], model="m"), result_msg("oi")])
    be.mp.setitem(cw.S.clients, be.key, cli)
    cw.RUNS.accept(be.key, "m_navegador123")
    run(cw._run_send_locked("oi", be.key, extra_emit={"msg_id": "m_navegador123"}))
    assert be.svc.store.list_prompt_runs(be.k) == []


def test_eventos_terminais_repetidos_nao_duplicam_nem_reescrevem(be):
    rid = new_run(be, "P9")
    first = drive(be, rid, [result_msg("primeiro")])
    cli = FakeClient([result_msg("segundo (reentrega)")])
    be.mp.setitem(cw.S.clients, be.key, cli)

    async def again():
        cw._obrain_exec_done(be.key, rid, "failed", type("S", (), dict(final_result="tarde", last_text="", result_is_error=False, tool_count=0, started_at=0))())
        await asyncio.sleep(0.4)
    run(again())
    r = be.svc.store.get_prompt_run(rid)
    assert r["report_text"] == "primeiro" and r["outcome"] == "done" and r["finished_at"] == first["finished_at"]
