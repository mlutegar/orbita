"""P39 — tarefas em segundo plano visíveis (estado de todas as abas) e notificação ao terminar.

SDK simulado (mensagens reais do claude_agent_sdk, sem CLI nem rede). Rode: python -m pytest test_p39.py
"""
import asyncio
import types

import pytest
from claude_agent_sdk import SystemMessage, ToolUseBlock, AssistantMessage

import bg_tasks
import claude_web as cw

KEY = "proj-a::p39"
KEY2 = "proj-b::p39"


def _sys(sub, **data):
    return SystemMessage(subtype=sub, data=dict(data, uuid="u", session_id="s"))


@pytest.fixture
def env(monkeypatch):
    clock = [1000.0]
    sent, tray = [], []
    monkeypatch.setattr(cw, "broadcast", lambda ev: sent.append(ev))
    monkeypatch.setattr(cw, "emit", lambda key, ev: None)
    monkeypatch.setattr(cw, "NOTIFY_ON_DONE", False)
    monkeypatch.setattr(cw, "BG", bg_tasks.BgTasks(clock=lambda: clock[0]))
    monkeypatch.setattr(cw, "proj_name_for_key", lambda k: "Minha aba")
    import cw.tray as tray_mod
    monkeypatch.setattr(tray_mod, "_TRAY_NOTIFIER", lambda title, text: tray.append((title, text)))
    cw.S.busy = {}
    cw.S.current_tool = {}
    return types.SimpleNamespace(clock=clock, sent=sent, tray=tray)


def _start(env, key=KEY, tid="t1", cmd="pytest -q"):
    cw.BG.note_tool_use(key, ToolUseBlock(id="tu-" + tid, name="Bash",
                                          input={"command": cmd, "run_in_background": True}))
    cw._handle_bg_system(key, _sys("task_started", task_id=tid, tool_use_id="tu-" + tid,
                                   description=cmd, task_type="local_bash"))


def _finish(env, key=KEY, tid="t1", code=0, after=30):
    env.clock[0] += after
    status = "completed" if code == 0 else "failed"
    cw._handle_bg_system(key, _sys("task_notification", task_id=tid, status=status,
                                   summary=f'Background command "x" completed (exit code {code})'))


def test_indicator_data_running_task_has_start_time_and_command(env):
    _start(env)
    st = cw._bg_state_event(KEY)
    assert st["type"] == "bg_tasks" and len(st["tasks"]) == 1
    t = st["tasks"][0]
    assert t["status"] == "running" and t["command"] == "pytest -q" and t["started"] == 1000.0


def test_all_endpoint_lists_every_tab_with_tasks(env, monkeypatch):
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setattr(cw.S, "paths", {KEY: "a", KEY2: "b", "sem": "c"})
    _start(env, KEY)
    _start(env, KEY2, tid="t2", cmd="npm run build")
    resp = asyncio.run(cw.api_bg_tasks_all(types.SimpleNamespace()))
    import json
    tabs = {t["key"]: t for t in json.loads(resp.body)["tabs"]}
    assert set(tabs) == {KEY, KEY2}
    assert tabs[KEY2]["tasks"][0]["command"] == "npm run build"


def test_finish_notifies_tray_with_tab_command_and_result(env):
    _start(env)
    _finish(env, code=0)
    assert env.tray == [("Concluída · Minha aba", "pytest -q — concluída (código 0)")]


def test_finish_failure_notice_is_red_and_has_code(env):
    _start(env)
    _finish(env, code=2)
    title, text = env.tray[0]
    assert title.startswith("Falhou") and "falhou" in text and "código 2" in text


def test_short_task_does_not_notify(env):
    _start(env)
    _finish(env, after=2)
    assert env.tray == []


def test_notice_helper_stopped():
    t = {"status": "stopped", "exit_code": None, "command": "npm run dev", "description": "x"}
    title, text = cw.bg_finish_notice("Aba", t)
    assert title == "Parada · Aba" and text == "npm run dev — parada"


def test_versao_rc9():
    import re
    root = __import__("os").path.dirname(__file__)
    # (a versao atual avancou para rc10 no P42; a secao rc9 continua unica e completa)
    cl = open(root + "/CHANGELOG.md", encoding="utf-8").read()
    assert len(re.findall(r"^## 0\.2\.0-rc9\s*$", cl, re.M)) == 1
    sec = cl.split("## 0.2.0-rc9")[1].split("## 0.2.0-rc10")[0]
    for k in ("engrenagem", "ponto verde", "Fechar a aba original", "/api/bg_tasks/all"):
        assert k in sec, k
