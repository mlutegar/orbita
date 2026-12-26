"""rc40 — P10.1.33 × P10.1.34: a sessão da CONVERSA do Brain (reiniciar sessão) e a sessão das EXECUÇÕES de prompts
(vínculo/estado real) são independentes: mexer em uma não altera a outra. Dados sintéticos, motor/abas simulados."""
import asyncio
import json

import pytest

from test_p10_1_33_estado_sessoes import TAB, env, new_run, restart, write_tx, U, A  # noqa: F401  (fixture `env` reutilizada)


def _run_row(env, rid):
    r = env.svc.store.get_prompt_run(rid)
    keep = ("id", "state", "outcome", "tab_key", "claude_session_id", "stop_reason", "link_source", "resume_count", "report_state", "closed_reason")
    return json.dumps({k: r.get(k) for k in keep}, sort_keys=True)


def test_reiniciar_sessao_do_brain_nao_mexe_nas_execucoes(env):
    conv = env.svc.open_conversation(env.ka)["conversation"]["id"]
    r = new_run(env, sid="sess-xxxxxxxx-r40")
    env.tabs.open_.add(f"{env.ka}::{TAB}")
    env.tabs.sids[f"{env.ka}::{TAB}"] = "sess-xxxxxxxx-r40"
    antes = _run_row(env, r["id"])
    real_antes = env.svc.exec_real(env.svc.store.get_prompt_run(r["id"]))["state"]
    out = asyncio.run(env.svc.restart_brain_session(conv))
    assert out["ok"] and out["restarted"]
    assert _run_row(env, r["id"]) == antes                                       # vínculo e estado da execução intactos
    assert env.svc.exec_real(env.svc.store.get_prompt_run(r["id"]))["state"] == real_antes
    assert env.tabs.closed_calls == [] and f"{env.ka}::{TAB}" in env.tabs.open_  # nenhuma aba de execução foi fechada
    assert env.svc.store.get_prompt_run(r["id"])["claude_session_id"] == "sess-xxxxxxxx-r40"


def test_acoes_de_execucao_nao_mexem_na_sessao_do_brain(env):
    conv = env.svc.open_conversation(env.ka)["conversation"]["id"]
    asyncio.run(env.svc.restart_brain_session(conv))                             # cria uma sessão ativa conhecida
    ativa = env.svc.store.active_session(conv)
    n_msgs = len(env.svc.store.messages(conv, limit=500))
    r = new_run(env, sid="sess-xxxxxxxx-r41")
    write_tx(env.pdir, env.cwd, "sess-xxxxxxxx-r41", [U("corpo do prompt P1"), A("ok")])
    restart(env)                                                                 # queda + reabertura: reconcilia execuções
    env.svc.reconcile_sessions(env.ka, force=True)
    asyncio.run(env.svc.prompt_delete(env.ka, "P1", session="keep", confirm=True))
    assert env.svc.store.active_session(conv)["id"] == ativa["id"]               # sessão da conversa continua a mesma
    assert env.svc.store.active_session(conv)["claude_session_id"] == ativa["claude_session_id"]
    assert len(env.svc.store.messages(conv, limit=500)) == n_msgs
    assert [s["status"] for s in env.svc.store.list_sessions(conv)].count("active") == 1
