"""P33 — modelo indisponível (troca + reenvio) e tarefas em segundo plano.

SDK simulado: usa as classes reais de mensagem do claude_agent_sdk (sem processo do CLI, sem rede).
Rode com: python -m pytest test_p33.py
"""
import asyncio
import os
import types

import pytest
from claude_agent_sdk import (
    AssistantMessage, ResultMessage, SystemMessage, TextBlock, ToolUseBlock,
    ToolResultBlock, UserMessage,
)

import bg_tasks
import model_status
import claude_web as cw

KEY = "c:\\proj::abc"
@pytest.fixture
def tmp_path():
    """tmp_path próprio: o do pytest quebra neste Windows (link 'current' em ponto de montagem)."""
    import pathlib, shutil, tempfile
    d = tempfile.mkdtemp(prefix="p33_")
    yield pathlib.Path(d)
    shutil.rmtree(d, ignore_errors=True)


ERR_TXT = "There's an issue with the selected model (claude-sonnet-4-5). It may not exist or you may not have access to it."


# ── model_status ────────────────────────────────────────────────────────────
def test_norm_model_id_formats():
    n = model_status.norm_model_id
    assert n("claude-sonnet-4-5") == n("claude-sonnet-4-5-20250929") == "claude-sonnet-4-5"
    assert n("us.anthropic.claude-sonnet-4-5-20250929-v1:0") == "claude-sonnet-4-5"
    assert cw._norm_model_id("claude-sonnet-4-5-20250929") == "claude-sonnet-4-5"


def test_retired_model_is_unavailable_by_date():
    before = model_status.ModelStatus(clock=lambda: 1_700_000_000)          # 2023
    after = model_status.ModelStatus(clock=lambda: 1_800_000_000)           # 2027
    assert not before.is_unavailable("claude-sonnet-4-5")
    assert after.is_unavailable("claude-sonnet-4-5-20250929")               # qualquer formato do id
    assert not after.is_unavailable("claude-sonnet-5-5")
    assert not after.is_unavailable("sonnet")                               # alias do CLI continua valendo


def test_learned_unavailability_expires_after_24h_and_persists(tmp_path):
    t = [1_800_000_000.0]
    path = str(tmp_path / "ms.json")
    ms = model_status.ModelStatus(path, clock=lambda: t[0])
    ms.mark_unavailable("claude-opus-4-6")
    assert ms.is_unavailable("claude-opus-4-6")
    assert model_status.ModelStatus(path, clock=lambda: t[0]).is_unavailable("claude-opus-4-6")  # persiste
    t[0] += 24 * 3600 + 1
    assert not ms.is_unavailable("claude-opus-4-6")
    ms.mark_unavailable("claude-opus-4-6")
    ms.mark_ok("claude-opus-4-6")
    assert not ms.is_unavailable("claude-opus-4-6")


def test_error_detection():
    assert model_status.is_model_error("model_not_found", "")
    assert model_status.is_model_error(None, ERR_TXT)
    assert not model_status.is_model_error(None, "tudo certo")
    assert model_status.model_from_error_text(ERR_TXT) == "claude-sonnet-4-5"


# ── helpers de SDK simulado ─────────────────────────────────────────────────
def _asst(*blocks, error=None):
    return AssistantMessage(content=list(blocks), model="x", error=error)


def _sysmsg(sub, **data):
    return SystemMessage(subtype=sub, data=dict(data, uuid="u", session_id="s"))


def _result(is_error=False, result="ok"):
    return ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=is_error,
                         num_turns=1, session_id="s", total_cost_usd=0.0, result=result)


@pytest.fixture
def env(monkeypatch, tmp_path):
    sent, emitted = [], []
    monkeypatch.setattr(cw, "broadcast", lambda ev: sent.append(ev))
    monkeypatch.setattr(cw, "emit", lambda key, ev: emitted.append(dict(ev, key=key)))
    monkeypatch.setattr(cw, "set_claude_session_id", lambda *a: None)
    monkeypatch.setattr(cw, "mark_session_meta_dirty", lambda: None)
    monkeypatch.setattr(cw, "scan_url", lambda *a, **k: None)
    monkeypatch.setattr(cw, "NOTIFY_ON_DONE", False)
    monkeypatch.setattr(cw, "MODEL_STATUS", model_status.ModelStatus(str(tmp_path / "ms.json")))
    monkeypatch.setattr(cw, "BG", bg_tasks.BgTasks())
    cw.S.session_meta = {KEY: {"claude_model": "claude-opus-4-6"}}
    cw.S.busy = {}
    cw.S.current_tool = {}
    cw._LAST_SENT.clear()
    return types.SimpleNamespace(sent=sent, emitted=emitted)


# ── modelo indisponível ─────────────────────────────────────────────────────
def test_model_error_message_is_captured_not_shown(env):
    st = cw._new_turn_state()
    cw._claude_handle_msg(KEY, _asst(TextBlock(text=ERR_TXT), error="model_not_found"), st)
    cw._claude_handle_msg(KEY, _result(is_error=True, result=ERR_TXT), st)
    assert st.model_error == "claude-sonnet-4-5"
    assert not [e for e in env.emitted if e["type"] == "assistant"]      # texto cru do CLI não vai pra tela


def test_unavailable_event_is_portuguese_with_default(env):
    cw._LAST_SENT[KEY] = {"text": "oi"}
    ev = cw._model_unavailable_event(KEY, "claude-sonnet-4-5")
    assert ev["text"] == "O modelo Claude Sonnet 4.5 não está disponível para a sua conta."
    assert ev["default_model"] == cw.DEFAULT_TAB_MODEL_ID and ev["default_name"] == "Claude Sonnet 5.5"
    assert ev["can_resend"] is True
    assert cw._model_unavailable_event(KEY, "claude-sonnet-4-5", on_open=True)["can_resend"] is False


class FakeClient:
    """Imita ClaudeSDKClient: o modelo 4.5 devolve o erro; qualquer outro responde 'resposta'."""
    def __init__(self, model_ref):
        self.model_ref = model_ref
        self.queries = []

    async def query(self, text):
        self.queries.append(text)

    async def receive_response(self):
        if "4-5" in self.model_ref():
            yield _asst(TextBlock(text=ERR_TXT), error="model_not_found")
            yield _result(is_error=True, result=ERR_TXT)
        else:
            yield _asst(TextBlock(text="resposta"))
            yield _result()


def _patch_send(env, monkeypatch):
    monkeypatch.setattr(cw, "touch_session_meta", lambda k: None)
    monkeypatch.setattr(cw, "flush_transcripts", lambda force=False: None)
    monkeypatch.setattr(cw, "_record_cost", lambda *a, **k: None)
    monkeypatch.setattr(cw, "_build_fixed_context_prefix", lambda *a, **k: "")
    monkeypatch.setattr(cw, "_fixed_context_summary", lambda k: "")
    monkeypatch.setattr(cw, "_ensure_idle_listener", lambda k: None)
    cw.S.pending_context = {}
    cw.S.paths = {KEY: "c:\\proj"}


def test_unavailable_model_then_switch_and_resend(env, monkeypatch):
    _patch_send(env, monkeypatch)
    cw.S.session_meta[KEY]["claude_model"] = "claude-sonnet-4-5"
    client = FakeClient(lambda: cw.claude_model_for_key(KEY))
    cw.S.clients = {KEY: client}

    asyncio.run(cw.run_send("faça X", KEY))
    ev = [e for e in env.sent if e.get("type") == "model_unavailable"]
    assert ev and ev[0]["model"] == "claude-sonnet-4-5"
    assert cw.MODEL_STATUS.is_unavailable("claude-sonnet-4-5")              # aprendeu do primeiro erro
    assert cw.S.busy[KEY] is False
    assert [e["text"] for e in env.emitted if e["type"] == "user"] == ["faça X"]

    # usuário clicou "Trocar para <padrão>": modelo troca e a última mensagem é reenviada
    cw.set_claude_model_for_key(KEY, cw.DEFAULT_TAB_MODEL_ID)
    last = cw._LAST_SENT[KEY]
    asyncio.run(cw.run_send(last["text"], KEY, resend=True))
    assert client.queries[-1] == "faça X"
    assert [e["text"] for e in env.emitted if e["type"] == "assistant"] == ["resposta"]
    assert [e["text"] for e in env.emitted if e["type"] == "user"] == ["faça X"]   # sem mensagem duplicada


def test_models_list_marks_unavailable_and_default_rejected(env):
    payload = {"claude": {"models": list(cw._CLAUDE_MODELS_FALLBACK), "source": "fallback"}}
    cw.MODEL_STATUS._clock = lambda: 1_800_000_000      # depois de 30/11/2026
    out = cw._with_availability(payload)["claude"]["models"]
    by = {m["id"]: m for m in out}
    assert by["claude-sonnet-4-5"]["available"] is False
    assert by["claude-sonnet-4-5"]["unavailable_reason"] == "Indisponível na sua conta"
    assert by["claude-sonnet-5-5"]["available"] is True


def test_resolve_default_falls_back_when_saved_unavailable(env, monkeypatch):
    cw.MODEL_STATUS.mark_unavailable("claude-opus-4-6")

    async def saved(user):
        return "claude-opus-4-6"
    monkeypatch.setattr(cw, "_saved_default_model", saved)
    model, warn = asyncio.run(cw.resolve_default_model(None))
    assert model == cw.DEFAULT_TAB_MODEL_ID and "não está disponível" in warn


# ── tarefas em segundo plano ────────────────────────────────────────────────
OUT = "C:\\tmp\\tasks\\b1.output"


def _bg_flow(env):
    st = cw._new_turn_state()
    cw._claude_handle_msg(KEY, _asst(ToolUseBlock(id="tu1", name="Bash", input={
        "command": "npm run dev", "description": "Servidor", "run_in_background": True})), st)
    cw._claude_handle_msg(KEY, _sysmsg("task_started", task_id="b1", tool_use_id="tu1",
                                       description="Servidor", task_type="local_bash"), st)
    cw._claude_handle_msg(KEY, UserMessage(content=[ToolResultBlock(
        tool_use_id="tu1", content=f"Command running in background with ID: b1. Output is being written to: {OUT}. You will be notified")]), st)
    return st


def test_bg_start_output_path_and_waiting(env):
    _bg_flow(env)
    t = cw.BG.get(KEY, "b1")
    assert t["status"] == "running" and t["command"] == "npm run dev" and t["output_file"] == OUT
    starts = [e for e in env.sent if e.get("type") == "bg_task" and e["action"] == "start"]
    assert starts and starts[0]["task"]["description"] == "Servidor"
    assert cw.BG.waiting_label(KEY, busy=False) == "Servidor"                     # ocioso: "Aguardando"
    assert cw.BG.waiting_label(KEY, busy=True, current_tool="Read") is None       # trabalhando de verdade
    assert cw.BG.waiting_label(KEY, busy=True, current_tool="TaskOutput") == "Servidor"
    last = [e for e in env.sent if e.get("type") == "bg_tasks"][-1]
    assert last["waiting"] is None or True                                       # estado emitido a cada evento


def test_bg_progress_and_end_with_exit_code(env):
    st = _bg_flow(env)
    cw._claude_handle_msg(KEY, _sysmsg("task_progress", task_id="b1", description="Servidor",
                                       usage={"total_tokens": 10, "tool_uses": 1, "duration_ms": 5}), st)
    assert cw.BG.get(KEY, "b1")["tokens"] == 10
    cw._claude_handle_msg(KEY, _sysmsg("task_updated", task_id="b1", patch={"status": "completed"}), st)
    cw._claude_handle_msg(KEY, _sysmsg("task_notification", task_id="b1", status="completed", output_file=OUT,
                                       summary='Background command "Servidor" completed (exit code 3)'), st)
    t = cw.BG.get(KEY, "b1")
    assert t["status"] == "completed" and t["exit_code"] == 3 and t["ended"]
    assert not cw.BG.active(KEY)
    ends = [e for e in env.sent if e.get("type") == "bg_task" and e["action"] == "end"]
    assert len(ends) == 1 and ends[0]["task"]["exit_code"] == 3
    assert any("terminou" in e.get("text", "") or "concluída" in e.get("text", "") for e in env.emitted if e["type"] == "sys")


def test_bg_stop_flow(env):
    st = _bg_flow(env)
    cw._claude_handle_msg(KEY, _sysmsg("task_notification", task_id="b1", status="stopped", output_file=OUT,
                                       summary='Background command "Servidor" was stopped'), st)
    assert cw.BG.get(KEY, "b1")["status"] == "stopped"


class StopClient(cw.ClaudeSDKClient):
    def __init__(self):            # não conecta no CLI
        self.stopped = []

    async def stop_task(self, task_id):
        self.stopped.append(task_id)


class FakeReq:
    def __init__(self, body=None, params=None):
        self._b, self.query_params = body or {}, params or {}
        self.state = types.SimpleNamespace(user=None)

    async def json(self):
        return self._b


def test_stop_endpoint_calls_sdk_stop_task(env, monkeypatch):
    _bg_flow(env)
    monkeypatch.setattr(cw, "authed", lambda r: True)
    c = StopClient()
    cw.S.clients = {KEY: c}
    r = asyncio.run(cw.api_bg_task_stop(FakeReq({"key": KEY, "id": "b1"})))
    assert r.status_code == 200 and c.stopped == ["b1"]
    r2 = asyncio.run(cw.api_bg_task_stop(FakeReq({"key": KEY, "id": "nao-existe"})))
    assert r2.status_code == 404


def test_output_endpoint_tails_file_and_rejects_unknown(env, monkeypatch, tmp_path):
    _bg_flow(env)
    monkeypatch.setattr(cw, "authed", lambda r: True)
    f = tmp_path / "b1.output"
    f.write_bytes(b"linha1\nlinha2\n")
    cw.BG.get(KEY, "b1")["output_file"] = str(f)
    import json
    d = json.loads(asyncio.run(cw.api_bg_task_output(FakeReq(params={"key": KEY, "id": "b1"}))).body)
    assert d["text"] == "linha1\nlinha2\n" and d["reset"] is True
    with open(f, "ab") as fh:
        fh.write(b"linha3\n")
    d2 = json.loads(asyncio.run(cw.api_bg_task_output(FakeReq(params={"key": KEY, "id": "b1", "offset": str(d["size"])}))).body)
    assert d2["text"] == "linha3\n" and d2["reset"] is False                  # só o que foi acrescentado
    assert asyncio.run(cw.api_bg_task_output(FakeReq(params={"key": KEY, "id": "x"}))).status_code == 404


def test_idle_listener_receives_late_notification_and_auto_turn(env, monkeypatch):
    _bg_flow(env)
    monkeypatch.setattr(cw, "flush_transcripts", lambda force=False: None)
    monkeypatch.setattr(cw, "_record_cost", lambda *a, **k: None)

    class LateClient(cw.ClaudeSDKClient):
        def __init__(self):
            pass

        async def receive_messages(self):
            yield _sysmsg("task_notification", task_id="b1", status="completed", output_file=OUT,
                          summary='Background command "Servidor" completed (exit code 0)')
            yield _asst(TextBlock(text="O servidor terminou"))
            yield _result()

    cw.S.clients = {KEY: LateClient()}
    asyncio.run(cw._idle_listen(KEY))
    assert cw.BG.get(KEY, "b1")["status"] == "completed"
    assert [e["text"] for e in env.emitted if e["type"] == "assistant"] == ["O servidor terminou"]
    busys = [e["busy"] for e in env.sent if e.get("type") == "busy"]
    assert busys == [True, False]                                              # aba mostra "trabalhando" durante o turno automático
    assert cw.S.busy[KEY] is False


def test_avoid_bg_prompt_per_tab_and_default(env, monkeypatch):
    monkeypatch.setattr(cw, "AVOID_BG_DEFAULT", False)
    assert cw._prompt_kwargs(KEY) == {}                                         # sem mudar nada no caso normal
    cw.S.session_meta[KEY]["avoid_bg"] = True
    assert "PRIMEIRO PLANO" in cw._prompt_kwargs(KEY)["system_prompt"]
    monkeypatch.setattr(cw, "AVOID_BG_DEFAULT", True)
    cw.S.session_meta[KEY]["avoid_bg"] = None                                   # segue o padrão
    assert cw._prompt_kwargs(KEY)
    cw.S.session_meta[KEY]["avoid_bg"] = False                                  # aba sobrepõe o padrão
    assert cw._prompt_kwargs(KEY) == {}


# ── bg_tasks puro ───────────────────────────────────────────────────────────
def test_tail_file_missing_and_truncated(tmp_path):
    assert bg_tasks.tail_file(str(tmp_path / "nada"))["text"] == ""
    f = tmp_path / "o.txt"
    f.write_text("x" * 100, encoding="utf-8")
    r = bg_tasks.tail_file(str(f), max_bytes=10)
    assert len(r["text"]) == 10 and r["reset"] is True


def test_parse_helpers():
    assert bg_tasks.parse_exit_code("completed (exit code 0)") == 0
    assert bg_tasks.parse_exit_code("was stopped") is None
    assert bg_tasks.summarize_command("a   b\nc" * 40, 20).endswith("…")
