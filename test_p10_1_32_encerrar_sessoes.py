# -*- coding: utf-8 -*-
"""P10.1.32 — sugestão de encerramento de sessões concluídas (nunca fecha sozinho).

Matriz de critérios/bloqueios, git (limpo/sujo/não-git/falha), "Manter aberta" persistente, atividade nova, idempotência
entre janelas, preferência, rotas HTTP e a ponte com o fechamento/reabertura reais de abas (executor simulado).

Rodar:  python -m pytest test_p10_1_32_encerrar_sessoes.py -q
"""
import asyncio
import os
import shutil
import subprocess
import sys
import time

import pytest
from starlette.applications import Starlette
from starlette.testclient import TestClient

from cw.obrain import session_wrap as sw
from cw.obrain.service import ServiceError
from test_p10_1_20_1_orquestracao import make_svc, done_run, OPEN

DONE = "Tudo pronto. Testes passaram."
GIT = shutil.which("git")


class Tabs:
    """Sinais simulados das abas + fechamento simulado (registra cada chamada)."""
    def __init__(self):
        self.s = {}
        self.closed = []

    def set(self, key, **kw):
        base = {"open": True, "busy": False, "bg": False, "pending": False, "last_activity": 0.0, "path": ""}
        self.s[key] = {**self.s.get(key, base), **kw}

    def signals(self, key):
        return dict(self.s.get(key, {"open": False}))

    async def close_tab(self, key):
        await asyncio.sleep(0)
        self.closed.append(key)
        self.s[key] = {"open": False}

    def state(self, key):
        return {"state": "open" if self.s.get(key, {}).get("open") else "closed", "busy": False}


@pytest.fixture
def env(tmp_path, monkeypatch):
    svc, ka, kb = make_svc(tmp_path, monkeypatch)
    tabs = Tabs()
    return type("E", (), dict(svc=svc, ka=ka, kb=kb, tmp=tmp_path, tabs=tabs))


def run_(env, code="P1", report=DONE, complete=True, tab="T1", path=None, **tabkw):
    r = done_run(env, code=code, report=report, tab=tab, complete=complete)
    tk = r["tab_key"]
    env.tabs.set(tk, path=path if path is not None else str(env.tmp / "A"), **tabkw)
    return r


def items(env, key=None):
    return {i["run_id"]: i for i in env.svc.wrap_list(key or env.ka, env.tabs.signals, env.tabs.state)["items"]}


def one(env, r):
    return items(env)[r["id"]]


def codes(it):
    return [b["code"] for b in it["blockers"]]


# ── critérios: caminho feliz ────────────────────────────────────────────────────────────────────────────────────────
def test_eligible_when_all_criteria_met_non_git_warns(env):
    r = run_(env)
    it = one(env, r)
    assert it["eligible"] and it["suggest"] and it["blockers"] == []
    assert it["warn"] == "alterações não verificáveis"            # pasta temporária não é repositório Git


# ── matriz: cada critério falhando ISOLADAMENTE impede a sugestão ───────────────────────────────────────────────────
def test_block_failed(env):
    r = run_(env)
    env.svc.store.update_prompt_run(r["id"], state="failed")
    with env.svc.store.tx(write=True) as c:
        c.execute("UPDATE prompt_runs SET outcome='failed' WHERE id=?", (r["id"],))
    it = one(env, r)
    assert not it["eligible"] and not it["suggest"] and "failed" in codes(it)


def test_block_cancelled_and_interrupted_and_running(env):
    for n, (oc, want) in enumerate((("cancelled", "cancelled"), ("unknown", "interrupted"), (None, "running"))):
        r = run_(env, code=f"P{n + 5}", tab=f"T{n + 5}")
        with env.svc.store.tx(write=True) as c:
            c.execute("UPDATE prompt_runs SET outcome=?, state=? WHERE id=?", (oc, "cancelled" if oc == "cancelled" else "sent", r["id"]))
        assert want in codes(one(env, r)), (oc, codes(one(env, r)))


def test_block_report_incomplete(env):
    r = run_(env, complete=False)
    it = one(env, r)
    assert not it["eligible"] and "report_incomplete" in codes(it)


def test_block_no_report(env):
    r = run_(env, report=None)
    it = one(env, r)
    assert not it["eligible"] and "no_report" in codes(it)


def test_block_report_in_transit(env):
    r = run_(env)
    with env.svc.store.tx(write=True) as c:
        c.execute("UPDATE prompt_runs SET report_state='forwarding' WHERE id=?", (r["id"],))
    assert "report_in_transit" in codes(one(env, r))


def test_block_background_task(env):
    r = run_(env, bg=True)
    it = one(env, r)
    assert not it["eligible"] and "bg_task" in codes(it)


def test_block_pending_auth_or_question(env):
    r = run_(env, pending=True)
    assert "pending_auth" in codes(one(env, r))


def test_block_busy(env):
    r = run_(env, busy=True)
    assert "busy" in codes(one(env, r))


def test_block_activity_after_completion_and_removes_suggestion(env):
    r = run_(env)
    assert one(env, r)["suggest"] is True
    env.tabs.set(r["tab_key"], last_activity=time.time() + 60)        # mensagem nova na aba depois da conclusão
    it = one(env, r)
    assert not it["suggest"] and "activity_after" in codes(it)


def test_activity_before_completion_does_not_block(env):
    r = run_(env, last_activity=1.0)
    assert one(env, r)["eligible"]


def test_block_unanswered_agent_question(env):
    r = run_(env, report="Terminei.\n\nPosso prosseguir com a próxima etapa?")
    it = one(env, r)
    assert not it["eligible"] and "agent_question" in codes(it)


def test_tab_not_open_is_not_listed(env):
    r = run_(env)
    env.tabs.s[r["tab_key"]] = {"open": False}
    assert r["id"] not in items(env)


# ── git ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _repo(path):
    os.makedirs(path, exist_ok=True)
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    for a in (["init", "-q"], ["config", "commit.gpgsign", "false"]):
        subprocess.run(["git", "-C", path] + a, check=True, env=env, capture_output=True)
    with open(os.path.join(path, "a.txt"), "w") as f:
        f.write("x")
    subprocess.run(["git", "-C", path, "add", "."], check=True, env=env, capture_output=True)
    subprocess.run(["git", "-C", path, "commit", "-qm", "i"], check=True, env=env, capture_output=True)
    return env


@pytest.mark.skipif(not GIT, reason="git indisponível")
def test_git_clean_suggests_without_warning(env):
    p = str(env.tmp / "repo")
    _repo(p)
    r = run_(env, path=p)
    it = one(env, r)
    assert it["eligible"] and it["warn"] == "" and it["git"]["state"] == "clean"


@pytest.mark.skipif(not GIT, reason="git indisponível")
def test_git_dirty_blocks_and_runs_once(env, monkeypatch):
    p = str(env.tmp / "repo")
    _repo(p)
    with open(os.path.join(p, "novo.txt"), "w") as f:
        f.write("y")
    calls = []
    real = sw.git_dirty
    monkeypatch.setattr(sw, "git_dirty", lambda path, timeout=6: (calls.append(path), real(path, timeout))[1])
    r = run_(env, path=p)
    it = one(env, r)
    assert not it["eligible"] and "uncommitted" in codes(it) and it["git"]["count"] == 1
    one(env, r), one(env, r)
    assert len(calls) == 1, "git status roda UMA vez por execução (sem polling)"
    # o usuário commita e pede para reverificar (ação explícita)
    subprocess.run(["git", "-C", p, "add", "."], check=True, capture_output=True)
    subprocess.run(["git", "-C", p, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "n"], check=True, capture_output=True)
    rc = env.svc.wrap_recheck(env.ka, r["id"], env.tabs.signals, env.tabs.state)["items"][0]
    assert rc["eligible"] and len(calls) == 2


def test_git_not_run_when_other_criteria_fail(env, monkeypatch):
    calls = []
    monkeypatch.setattr(sw, "git_dirty", lambda path, timeout=6: (calls.append(path), {"state": "clean", "count": 0, "why": ""})[1])
    r = run_(env, bg=True)
    one(env, r)
    assert calls == []


def test_git_failure_and_timeout_are_unverifiable(env, monkeypatch):
    g = sw.git_dirty(str(env.tmp / "naoexiste"))
    assert g["state"] == "unverifiable"
    p = str(env.tmp / "plain")
    os.makedirs(p)
    assert sw.git_dirty(p)["state"] == "unverifiable"          # diretório não Git

    def boom(*a, **k):
        raise subprocess.TimeoutExpired("git", 1)
    monkeypatch.setattr(sw.subprocess, "run", boom)
    assert sw.git_dirty(p)["state"] == "unverifiable"
    r = run_(env, path=p)
    it = one(env, r)
    assert it["eligible"] and it["warn"] == "alterações não verificáveis"


# ── "Manter aberta", preferência ────────────────────────────────────────────────────────────────────────────────────
def test_dismiss_is_persistent_and_per_run(env):
    r = run_(env)
    assert one(env, r)["suggest"]
    env.svc.wrap_dismiss(env.ka, r["id"])
    it = one(env, r)
    assert it["dismissed"] and not it["suggest"] and it["eligible"]
    assert items(env)[r["id"]]["dismissed"]                   # persistido no banco (não só em memória)
    with pytest.raises(ServiceError):
        env.svc.wrap_dismiss(env.ka, "run_inexistente0000")
    with pytest.raises(ServiceError):                         # de outro projeto
        env.svc.wrap_dismiss(env.kb, r["id"])


def test_pref_default_suggest_and_manual_silences(env):
    assert env.svc.wrap_pref_get() == {"mode": "suggest"}
    r = run_(env)
    assert one(env, r)["suggest"]
    assert env.svc.wrap_pref_set("manual") == {"mode": "manual"}
    assert env.svc.wrap_pref_get()["mode"] == "manual"
    out = env.svc.wrap_list(env.ka, env.tabs.signals, env.tabs.state)
    assert out["mode"] == "manual" and out["items"] == []
    with pytest.raises(ServiceError):
        env.svc.wrap_pref_set("auto")                          # modo automático NÃO existe nesta entrega
    env.svc.wrap_pref_set("suggest")
    assert one(env, r)["suggest"]


# ── fechamento: nunca sem clique, revalidado, idempotente ──────────────────────────────────────────────────────────
def test_listing_never_closes(env):
    r = run_(env)
    for _ in range(3):
        one(env, r)
    assert env.tabs.closed == []


def test_close_only_the_eligible_tab_and_keeps_prompt_state(env):
    a, b = run_(env, code="P1", tab="T1"), run_(env, code="P2", tab="T2", bg=True)
    before = env.svc.store.get_prompt(env.ka, "P1")["status"]
    res = asyncio.run(env.svc.wrap_close(env.ka, [a["id"], b["id"]], env.tabs.close_tab, env.tabs.signals, env.tabs.state))
    by = {x["run_id"]: x["result"] for x in res["results"]}
    assert by[a["id"]] == "closed" and by[b["id"]] == "not_eligible" and res["closed"] == 1
    assert env.tabs.closed == [a["tab_key"]]
    # nada do prompt/relatório muda
    assert env.svc.store.get_prompt(env.ka, "P1")["status"] == before
    ra = env.svc.store.get_prompt_run(a["id"])
    assert ra["outcome"] == "done" and ra["report_text"] and not ra.get("closed_at") and ra["tab_key"] == a["tab_key"]


def test_close_revalidates_server_side_after_new_activity(env):
    r = run_(env)
    assert one(env, r)["suggest"]
    env.tabs.set(r["tab_key"], busy=True)                      # a tela estava velha; o backend revalida
    res = asyncio.run(env.svc.wrap_close(env.ka, [r["id"]], env.tabs.close_tab, env.tabs.signals, env.tabs.state))
    assert res["results"][0]["result"] == "not_eligible" and env.tabs.closed == []


def test_close_is_idempotent_two_windows_at_once(env):
    r = run_(env)

    async def both():
        return await asyncio.gather(*[env.svc.wrap_close(env.ka, [r["id"]], env.tabs.close_tab, env.tabs.signals, env.tabs.state) for _ in range(3)])
    outs = asyncio.run(both())
    kinds = sorted(o["results"][0]["result"] for o in outs)
    assert kinds.count("closed") == 1 and all(k in ("closed", "already_closed", "not_eligible") for k in kinds)
    assert env.tabs.closed == [r["tab_key"]], "um único fechamento"
    again = asyncio.run(env.svc.wrap_close(env.ka, [r["id"]], env.tabs.close_tab, env.tabs.signals, env.tabs.state))
    assert again["results"][0]["result"] == "already_closed" and len(env.tabs.closed) == 1


def test_close_rejects_other_project_and_garbage(env):
    r = run_(env)
    res = asyncio.run(env.svc.wrap_close(env.kb, [r["id"], "xx", 5], env.tabs.close_tab, env.tabs.signals, env.tabs.state))
    assert [x["result"] for x in res["results"]] == ["not_found", "not_found"] and env.tabs.closed == []
    with pytest.raises(ServiceError):
        asyncio.run(env.svc.wrap_close(env.ka, [], env.tabs.close_tab, env.tabs.signals, env.tabs.state))


def test_batch_lists_only_suggested(env):
    a, b, c = run_(env, code="P1", tab="T1"), run_(env, code="P2", tab="T2"), run_(env, code="P3", tab="T3", bg=True)
    env.svc.wrap_dismiss(env.ka, b["id"])
    sug = [i["run_id"] for i in items(env).values() if i["suggest"]]
    assert sug == [a["id"]]


# ── HTTP ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_http_flow(env):
    from cw.obrain import routes as obroutes
    r = run_(env)
    app = Starlette(routes=obroutes.build_routes(env.svc, authed=lambda q: True, is_admin=lambda q: True, same_origin=lambda q: True,
                                                 projects=lambda: [], project_ok=lambda p: True, norm=env.svc.norm,
                                                 tab_state=env.tabs.state, tab_signals=env.tabs.signals, close_tab=env.tabs.close_tab))
    c = TestClient(app)
    j = c.get("/api/obrain/session-wrap", params={"project": env.ka}).json()
    assert j["ok"] and j["mode"] == "suggest" and j["items"][0]["suggest"]
    assert c.get("/api/obrain/session-wrap/pref").json()["pref"]["mode"] == "suggest"
    assert c.post("/api/obrain/session-wrap/pref", json={"mode": "bogus"}).status_code == 400
    assert c.post("/api/obrain/session-wrap/dismiss", json={"project": env.ka, "run_id": r["id"]}).json()["dismissed"]
    assert not c.get("/api/obrain/session-wrap", params={"project": env.ka}).json()["items"][0]["suggest"]
    j = c.post("/api/obrain/session-wrap/close", json={"project": env.ka, "run_ids": [r["id"]]}).json()
    assert j["closed"] == 1 and env.tabs.closed == [r["tab_key"]]
    assert c.post("/api/obrain/session-wrap/close", json={"project": env.ka, "run_ids": [r["id"]]}).json()["closed"] == 0


def test_manual_mode_never_returns_suggestions_over_http(env):
    from cw.obrain import routes as obroutes
    run_(env)
    env.svc.wrap_pref_set("manual")
    app = Starlette(routes=obroutes.build_routes(env.svc, authed=lambda q: True, is_admin=lambda q: True, same_origin=lambda q: True,
                                                 projects=lambda: [], project_ok=lambda p: True, norm=env.svc.norm,
                                                 tab_state=env.tabs.state, tab_signals=env.tabs.signals, close_tab=env.tabs.close_tab))
    j = TestClient(app).get("/api/obrain/session-wrap", params={"project": env.ka}).json()
    assert j["mode"] == "manual" and j["items"] == []


# ── ponte com o servidor real: fechar → "closed" (não "missing") → reabrir com resume, sem reexecutar ───────────────
def test_real_close_then_state_closed_then_reopen_resumes_without_rerun(monkeypatch, tmp_path):
    import claude_web as cw
    import test_closed_tabs as tc
    key, proj = tc._env(monkeypatch, tmp_path)
    monkeypatch.setattr(cw.S, "busy", {})
    monkeypatch.setattr(cw.S, "pending_info", {})
    sent = []
    async def detach(k):
        cw.S.clients.pop(k, None)
    monkeypatch.setattr(cw, "_detach_provider_client", detach)
    assert cw._obrain_tab_state(key) == {"state": "open", "busy": False}
    sig = cw._obrain_tab_signals(key)
    assert sig["open"] and not sig["busy"] and not sig["bg"] and not sig["pending"]
    # fechar pelo MESMO mecanismo (só esta aba) — duas janelas: o segundo fechamento é inofensivo
    asyncio.run(cw._obrain_close_tab(key))
    asyncio.run(cw._obrain_close_tab(key))
    assert key not in cw.S.paths and key in cw.S.closed_tabs
    assert cw._obrain_tab_state(key)["state"] == "closed"                # antes aparecia "missing" quando não havia snapshot
    assert cw._obrain_tab_signals(key) == {"open": False}
    rec = cw.S.closed_tabs[key]
    assert rec["session_id"] == "sdk-uuid-1111" and rec["msg_count"] == 2
    assert cw.S.transcripts[key], "a conversa não é apagada"
    # reabrir com resume (motor simulado): mesma sessão, nenhuma mensagem enviada
    r = asyncio.run(cw.api_closed_reopen(tc._Req({"key": key})))
    assert tc._body(r)["ok"] is True and cw._obrain_tab_state(key)["state"] == "open"
    assert cw.S.session_meta[key]["claude_session_id"] == "sdk-uuid-1111"
    assert sent == [] and len(cw.S.transcripts[key]) == 2


def test_real_close_of_tab_without_conversation_is_still_reopenable(monkeypatch, tmp_path):
    """Causa do "aba missing": aba sem mensagem/sessão não gerava snapshot e o vínculo virava 'missing'. O fechamento da sugestão força o snapshot."""
    import claude_web as cw
    import test_closed_tabs as tc
    key, proj = tc._env(monkeypatch, tmp_path)
    monkeypatch.setattr(cw.S, "busy", {})
    monkeypatch.setattr(cw, "_detach_provider_client", lambda k: asyncio.sleep(0))
    cw.S.transcripts[key] = []
    cw.S.session_meta[key].pop("claude_session_id")
    asyncio.run(cw._close_tab_state(key))                               # fechar comum de aba vazia: sem registro
    assert cw._obrain_tab_state(key)["state"] == "missing"
    key2 = cw.norm(str(proj)) + "::zzz999"
    cw.S.clients[key2] = tc._FakeClient()
    cw.S.paths[key2] = str(proj)
    cw.S.session_meta[key2] = {"created_at": 1, "last_active": 2, "path": str(proj), "name": "proj"}
    asyncio.run(cw._obrain_close_tab(key2))                             # fechamento do P10.1.32: snapshot forçado
    assert cw._obrain_tab_state(key2)["state"] == "closed"
