# -*- coding: utf-8 -*-
"""P10.1.45 — não concluir nem fechar sessão com trabalho pendente; relatório = última resposta final; envio com prazo.

Motor SIMULADO (nenhum Claude real): um cliente falso entrega o turno por `receive_response` e o que vem depois
(task_notification, turno automático) por `receive_messages`, pelo mesmo caminho do servidor.

Rodar:  python -m pytest test_p10_1_45_conclusao_real.py -q
"""
import asyncio
import json
import os
import time

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, SystemMessage, TextBlock, ToolUseBlock

import claude_web as cw
from cw.obrain import session_state as ss
from cw.obrain import session_wrap as sw
from cw.obrain.service import ServiceError
from cw.run_tracker import RunTracker

GRACE = 0.3


def asst(text):
    return AssistantMessage(content=[TextBlock(text=text)], model="m")


def result(text, is_error=False):
    return ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=is_error, num_turns=1, session_id="sess-abc",
                         total_cost_usd=0.0, usage=None, result=text)


def bg(sub, **data):
    return SystemMessage(subtype=sub, data=data)


def start_bg(tid="b1", desc="Suíte completa"):
    return [AssistantMessage(content=[ToolUseBlock(id="tu-" + tid, name="Bash", input={"command": "pytest -q", "run_in_background": True})], model="m"),
            bg("task_started", task_id=tid, tool_use_id="tu-" + tid, description=desc, task_type="local_bash")]


def end_bg(tid="b1", status="completed"):
    return bg("task_notification", task_id=tid, status=status, summary=f'Background command "x" {status} (exit code 0)')


class Client(cw.ClaudeSDKClient):
    """Turno = `turn`; o que chega depois é empurrado com push() enquanto a escuta está viva."""
    def __init__(self, turn=()):
        self.turn, self.queries, self.alive = list(turn), [], True
        self.q = asyncio.Queue()

    async def query(self, text):
        self.queries.append(text)

    async def receive_response(self):
        for m in self.turn:
            yield m

    async def receive_messages(self):
        while True:
            yield await self.q.get()

    async def disconnect(self):
        return None

    def push(self, *msgs):
        for m in msgs:
            self.q.put_nowait(m)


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
    for name, fn in (("emit", lambda k, ev: events.append(dict(ev, key=k))), ("broadcast", lambda ev: events.append(dict(ev))),
                     ("touch_session_meta", lambda k: None), ("flush_transcripts", lambda force=False: None),
                     ("_record_cost", lambda *a, **k: None), ("_build_fixed_context_prefix", lambda *a, **k: ""),
                     ("claude_model_for_key", lambda k: "claude-sonnet-5-5"), ("_session_cli", lambda: ("/fake/claude", "externo")),
                     ("_cli_version", lambda p, fresh=False: "2.1.337"), ("save_open_tabs", lambda: None),
                     ("_broadcast_closed_tabs", lambda: None), ("save_closed_tabs", lambda t: None),
                     ("_process_alive", lambda k: cw.S.clients.get(k).alive if isinstance(cw.S.clients.get(k), Client) else None)):
        monkeypatch.setattr(cw, name, fn)

    async def noflush():
        return None
    monkeypatch.setattr(cw, "_flush_turn_end", noflush)
    monkeypatch.setattr(cw, "IDLE_GRACE_SECONDS", GRACE)
    monkeypatch.setattr(cw, "EXEC_POLL_S", 0.05)
    monkeypatch.setattr(cw, "RUNS", RunTracker())
    monkeypatch.setattr(cw, "BG", cw._bg.BgTasks())
    for d in (cw._PENDING_END, cw._LAST_RUN, cw._CUR_RUN, cw._IDLE_LISTENERS):
        d.clear()
    cw.S.busy.pop(key, None)
    cw.S.send_locks.pop(key, None)
    svc = cw._obrain_service()
    svc.set_emit(events.append)
    svc.sync_projects([{"path": str(proj), "name": "Lowtax"}])
    yield type("B", (), dict(key=key, events=events, mp=monkeypatch, svc=svc, k=svc.norm(str(proj)), tmp=tmp_path, proj=str(proj)))
    cw._PENDING_END.clear()
    cw._IDLE_LISTENERS.clear()
    cw.S.closed_tabs.pop(key, None)
    cw.S.clients.pop(key, None)


def new_run(be, code="P3", state="sent"):
    be.svc.create_prompt(be.k, "obj", "corpo " + code, code=code)
    r = be.svc.exec_prepare(be.k, code, return_mode="review")["run"]
    if state != "prepared":
        be.svc.store.update_prompt_run(r["id"], tab_key=be.key, state=state, claude_session_id="sess-abc12345")
    return r["id"]


def row(be, rid):
    return be.svc.store.get_prompt_run(rid)


def real(be, rid):
    return be.svc.exec_real(row(be, rid))


async def settle(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("condição não atingida")


async def turn(be, rid, script):
    cli = Client(script)
    be.mp.setitem(cw.S.clients, be.key, cli)
    cw.RUNS.accept(be.key, rid)
    await cw._run_send_locked("texto do prompt", be.key, extra_emit={"msg_id": rid})
    await asyncio.sleep(0.15)
    return cli


def run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        for t in asyncio.all_tasks(loop):
            t.cancel()
        loop.run_until_complete(asyncio.sleep(0))
        loop.close()


WAIT = "Aguardo a suíte em segundo plano."
FINAL = "Relatório final: tudo passou, commit e push feitos."


# ── sequência principal ─────────────────────────────────────────────────────────────────────────────────────────────
def test_turn_end_with_background_task_is_not_completion_and_last_answer_wins(be):
    rid = new_run(be)

    async def go():
        cli = await turn(be, rid, start_bg() + [asst(WAIT), result(WAIT)])
        r = row(be, rid)
        assert r["outcome"] is None and not r["report_text"] and "Suíte completa" in r["pending_task"]
        rl = real(be, rid)
        assert rl["state"] == "waiting_bg" and rl["label"] == "Aguardando tarefa em segundo plano" and "Suíte completa" in rl["reason"]
        assert cw._can_suspend(be.key, time.time() + 9999, 1) is False
        cli.push(end_bg())
        await asyncio.sleep(0.1)                                            # notificação entregue, resposta ainda não
        assert row(be, rid)["outcome"] is None and real(be, rid)["state"] in ("waiting_bg", "running")
        cli.push(asst(FINAL), result(FINAL))
        await settle(lambda: row(be, rid)["outcome"] == "done")
    run(go())
    r = row(be, rid)
    assert r["report_text"] == FINAL and r["report_complete"] == 1 and r["pending_task"] is None
    assert real(be, rid)["state"] == "completed" and be.svc.store.report_versions(rid) == []


def test_no_background_work_still_concludes_immediately(be):
    rid = new_run(be)
    run(turn(be, rid, [asst(FINAL), result(FINAL)]))
    assert row(be, rid)["outcome"] == "done" and be.key not in cw._PENDING_END


def test_task_without_reaction_concludes_after_grace_with_the_only_answer(be):
    rid = new_run(be)

    async def go():
        cli = await turn(be, rid, start_bg() + [asst(WAIT), result(WAIT)])
        cli.push(end_bg(status="stopped"))
        await settle(lambda: row(be, rid)["outcome"] == "done")
    run(go())
    assert row(be, rid)["report_text"] == WAIT


def test_continuation_after_capture_replaces_report_once_and_keeps_previous(be):
    rid = new_run(be)
    forwarded = []

    async def no_forward(*a, **k):
        forwarded.append(a)
    be.mp.setattr(be.svc, "report_forward", no_forward)

    async def go():
        cli = await turn(be, rid, [asst(WAIT), result(WAIT)])               # capturado (nenhuma tarefa visível)
        assert row(be, rid)["report_text"] == WAIT
        be.svc.store.report_cas(rid, ("pending_review",), "forwarded", forwarded_at=time.time())
        cw.BG.handle_system(be.key, start_bg()[1])                          # a sessão continua: há tarefa e ela termina
        cw._ensure_idle_listener(be.key)
        cli.push(end_bg(), asst(FINAL), result(FINAL))
        await settle(lambda: row(be, rid)["report_text"] == FINAL)
        await settle(lambda: be.key not in cw._IDLE_LISTENERS)
    run(go())
    r = row(be, rid)
    assert r["report_updated_at"] and r["report_state"] == "pending_review" and not forwarded
    v = be.svc.store.report_versions(rid)
    assert [(x["text"], x["status"]) for x in v] == [(WAIT, "substituída")]
    assert be.svc.report_view(rid)["versions"][0]["text"] == WAIT
    pub, changed = be.svc.exec_supersede(rid, report=FINAL)                 # mesmo conteúdo: idempotente
    assert not changed and len(be.svc.store.report_versions(rid)) == 1
    assert "RELATÓRIO ATUALIZADO" in be.svc.exec_report_text(row(be, rid), FINAL)


def test_manual_conversation_after_conclusion_does_not_replace_the_report(be):
    rid = new_run(be)

    async def go():
        cli = await turn(be, rid, [asst(FINAL), result(FINAL)])
        cli.turn = start_bg() + [asst("conversa solta"), result("conversa solta")]
        await cw._run_send_locked("outra coisa", be.key)
        cli.push(end_bg(), asst("resposta da conversa"), result("resposta da conversa"))
        await settle(lambda: be.key not in cw._IDLE_LISTENERS)
    run(go())
    assert row(be, rid)["report_text"] == FINAL


def test_manual_question_while_waiting_keeps_the_run_and_takes_the_last_real_answer(be):
    rid = new_run(be)

    async def go():
        cli = await turn(be, rid, start_bg() + [asst(WAIT), result(WAIT)])
        cli.turn = [asst("Ainda rodando."), result("Ainda rodando.")]
        await cw._run_send_locked("e aí?", be.key)
        await asyncio.sleep(0.1)
        assert row(be, rid)["outcome"] is None                              # a tarefa continua: nada concluído
        cli.push(end_bg(), asst(FINAL), result(FINAL))
        await settle(lambda: row(be, rid)["outcome"] == "done")
    run(go())
    assert row(be, rid)["report_text"] == FINAL


def test_followup_while_waiting_leaves_previous_run_incomplete(be):
    first = new_run(be, "P1")
    second = new_run(be, "P2")

    async def go():
        cli = await turn(be, first, start_bg() + [asst(WAIT), result(WAIT)])
        cli.turn = [asst(FINAL), result(FINAL)]
        cw.RUNS.accept(be.key, second)
        await cw._run_send_locked("continue", be.key, extra_emit={"msg_id": second})
        await settle(lambda: row(be, first)["outcome"] == "done")
        cli.push(end_bg())
        await settle(lambda: row(be, second)["outcome"] == "done")
    run(go())
    assert row(be, first)["report_text"] == WAIT and row(be, first)["report_complete"] == 0
    assert row(be, second)["report_text"] == FINAL


# ── fechamento, lote e suspensão ────────────────────────────────────────────────────────────────────────────────────
class Req:
    def __init__(self, body=None, params=None):
        self._b, self.query_params = body or {}, params or {}

    async def json(self):
        return self._b


def test_close_needs_confirmation_and_becomes_interrupted_incomplete(be):
    be.mp.setattr(cw, "authed", lambda r: True)
    be.mp.setattr(cw, "_snapshot_closed_tab", lambda k, force=False: cw.S.closed_tabs.setdefault(k, {"key": k}))
    rid = new_run(be)

    async def go():
        await turn(be, rid, start_bg() + [asst(WAIT), result(WAIT)])
        sig = cw._obrain_tab_signals(be.key)
        assert sig["bg"] and "Suíte" in sig["bg_label"]
        assert "bg_task" in sw.evaluate(row(be, rid), sig)                  # sugestão e "Fechar concluídas" bloqueados
        assert await cw._suspend_idle_once(now=time.time() + 99999, minutes=1) == []
        res = await cw.api_close(Req({"key": be.key}))
        body = json.loads(res.body)
        assert res.status_code == 409 and body["code"] == "work_pending" and be.key in cw.S.paths
        res = await cw.api_close(Req({"key": be.key, "force": True}))
        assert res.status_code == 200 and be.key not in cw.S.paths
        await asyncio.sleep(0.1)
    run(go())
    r = row(be, rid)
    assert r["outcome"] == "unknown" and r["stop_reason"] == "closed_pending" and not r["report_text"]
    rl = real(be, rid)
    assert rl["state"] == "interrupted" and rl["label"] == "Interrompido · incompleto" and rl["can_resume"]


def test_process_death_with_pending_task_is_interrupted_incomplete(be):
    rid = new_run(be)

    async def go():
        cli = await turn(be, rid, start_bg() + [asst(WAIT), result(WAIT)])
        cli.alive = False
        await settle(lambda: row(be, rid)["outcome"] is not None)
    run(go())
    r = row(be, rid)
    assert r["outcome"] == "unknown" and r["stop_reason"] == "process_died" and r["pending_task"]
    assert real(be, rid)["label"] == "Interrompido · incompleto" and not cw.BG.active(be.key)


def test_orbita_restart_keeps_the_incomplete_mark(be):
    rid = new_run(be)
    be.svc.store.set_pending(rid, "Suíte completa")
    be.svc.store.finalize_prompt_run(rid, outcome="unknown")
    be.svc.store.mark_stop(rid, "orbita_restart")
    assert real(be, rid)["label"] == "Interrompido · incompleto"


# ── recuperar relatório (execuções antigas) ─────────────────────────────────────────────────────────────────────────
def test_recover_report_takes_the_last_final_answer_of_this_execution_only(be):
    rid = new_run(be)
    be.svc.exec_finalize(rid, outcome="done", report=WAIT, source="result_message", complete=True)
    pdir = be.tmp / "claude" / ss.encode_cwd(row(be, rid)["cwd"])
    pdir.mkdir(parents=True)

    def u(t):
        return {"type": "user", "message": {"content": t}}

    def a(i, t):
        return {"type": "assistant", "message": {"id": i, "content": [{"type": "text", "text": t}], "stop_reason": "end_turn"}}
    prompt = row(be, rid)["text"]
    lines = [u(prompt), a("1", WAIT), u("<task-notification>fim</task-notification>"), a("2", FINAL)]
    (pdir / "sess-abc12345.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    be.svc.set_session_env(projects_dir=lambda: str(be.tmp / "claude"))
    assert real(be, rid)["can_recover"] and row(be, rid)["report_text"] == WAIT       # nada é reclassificado sozinho
    out = run(be.svc.report_recover(rid))
    assert out["changed"] and row(be, rid)["report_text"] == FINAL
    assert be.svc.store.report_versions(rid)[0]["text"] == WAIT
    assert run(be.svc.report_recover(rid))["changed"] is False


# ── envio com prazo ─────────────────────────────────────────────────────────────────────────────────────────────────
def later():
    return time.time() + cw.SEND_DEADLINE_S + 1


def test_never_sent_becomes_failed_before_start_with_cause(be):
    rid = new_run(be, state="prepared")
    assert cw._expire_unsent_once() == []                                    # dentro do prazo
    assert real(be, rid)["label"] == "Preparado · não enviado"
    assert [r["id"] for r in cw._expire_unsent_once(now=later())] == [rid]
    rl = real(be, rid)
    assert rl["state"] == "failed" and rl["label"] == "Falhou antes de começar" and "a aba não abriu" in rl["reason"]
    with pytest.raises(ServiceError):                                        # aviso tardio do navegador nunca vira envio
        be.svc.exec_opened(rid, be.key, {"path": be.proj})


@pytest.mark.parametrize("cli_ok,kind,cause", [(False, None, "Claude Code não iniciou"), (True, "auth", "sem login"), (True, None, "causa desconhecida")])
def test_prepared_tab_not_sent_names_the_cause(be, cli_ok, kind, cause):
    rid = new_run(be, state="opened")
    be.mp.setattr(cw, "_claude_cli_available", lambda: cli_ok)
    be.mp.setattr(cw, "_LAST_ERROR", {be.key: {"kind": kind}} if kind else {})
    cw._expire_unsent_once(now=later())
    assert cause in row(be, rid)["error"]


def test_old_runs_are_not_reclassified_and_received_message_counts_as_sent(be):
    old = new_run(be, "P1", state="prepared")
    with be.svc.store.tx() as c:
        c.execute("UPDATE prompt_runs SET created_at=?, updated_at=? WHERE id=?", (be.svc._boot_ts - 100, be.svc._boot_ts - 100, old))
    got = new_run(be, "P2", state="opened")
    cw.RUNS.accept(be.key, got)
    cw._expire_unsent_once(now=later())
    assert row(be, old)["state"] == "prepared" and row(be, got)["state"] == "sent"


def test_message_rejected_by_server_before_start_fails_the_run(be):
    rid = new_run(be)
    be.svc.store.update_prompt(be.k, "P3", None, status="sent")

    async def go():
        cw.RUNS.accept(be.key, rid)
        be.mp.setitem(cw.S.clients, be.key, None)
        await cw._run_send_locked("texto", be.key, extra_emit={"msg_id": rid})
        await settle(lambda: row(be, rid)["state"] == "failed")
    run(go())
    be.svc.exec_sent(rid, rid)                 # o navegador confirma o envio DEPOIS da recusa: não ressuscita
    assert row(be, rid)["state"] == "failed"
    assert "o Claude Code não iniciou" in row(be, rid)["error"] and row(be, rid)["outcome"] is None
    assert be.svc.store.get_prompt(be.k, "P3")["status"] == "ready"


def test_retry_reuses_prepared_tab_and_never_duplicates(be):
    rid = new_run(be, state="opened")
    cw._expire_unsent_once(now=later())
    be.svc.set_session_env(tab_signals=lambda k: {"open": k == be.key, "busy": False, "path": be.proj})
    a = be.svc.exec_retry(rid)
    b = be.svc.exec_retry(rid)                                               # duplo toque / outra janela
    assert not a["run"]["existing"] and a["reuse_tab_key"] == be.key
    assert b["run"]["existing"] and b["run"]["id"] == a["run"]["id"] and b["reuse_tab_key"] is None
    assert [r["state"] for r in be.svc.store.list_prompt_runs(be.k, "P3")] == ["failed", "prepared"]
    with pytest.raises(ServiceError):
        be.svc.exec_retry(a["run"]["id"])                                    # recém-preparada: ainda dentro do prazo
