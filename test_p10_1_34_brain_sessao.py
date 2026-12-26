# -*- coding: utf-8 -*-
"""P10.1.34 — erro interno no Brain (diagnóstico seguro, contexto opcional que degrada) e reinício de sessão sem perda.
CLI do Claude FALSO; dados sintéticos; nenhuma chamada real de IA.

Rodar:  python -m pytest test_p10_1_34_brain_sessao.py -q
"""
import asyncio
import json
import logging
import os
import sys

import pytest

from cw.obrain import claude_cli, diagnostics
from cw.obrain import engine as eng
from cw.obrain import service as svcmod

FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts", "fake_claude.py")
SEGREDO = "sk-ABCDEF1234567890SEGREDO"
CONTEUDO = "CONTEUDO-PRIVADO-DO-RELATORIO"


_REAL_BOOT = svcmod.ctx.assemble_bootstrap


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


async def settle(svc, extra=0.8):
    for _ in range(100):
        pend = [t for t in list(svc._tasks.values()) if not t.done()]
        if not pend:
            break
        await asyncio.gather(*pend, return_exceptions=True)
    await asyncio.sleep(extra)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_HOME", str(tmp_path / "fakehome"))
    from cw import gateway_errors
    e = claude_cli.ClaudeCliSessionEngine(lambda: [sys.executable, FAKE], lambda: dict(os.environ), str(tmp_path / "wd"), classify=gateway_errors.classify)
    reg = eng.Registry()
    reg.register(e)
    svc = svcmod.BrainService(str(tmp_path / "data"), reg)
    evs = []
    svc.set_emit(evs.append)
    pa, pb = tmp_path / "ProjA", tmp_path / "ProjB"
    pa.mkdir()
    pb.mkdir()
    svc.sync_projects([{"path": str(pa), "name": "ProjA"}, {"path": str(pb), "name": "ProjB"}])
    ka, kb = svc.norm(str(pa)), svc.norm(str(pb))
    ca, cb = svc.open_conversation(ka)["conversation"]["id"], svc.open_conversation(kb)["conversation"]["id"]
    prompts = []
    orig = e.stream_turn

    async def spy(**kw):
        prompts.append(kw["prompt"])
        return await orig(**kw)
    monkeypatch.setattr(e, "stream_turn", spy)
    return type("E", (), dict(svc=svc, e=e, tp=tmp_path, ka=ka, kb=kb, ca=ca, cb=cb, evs=evs, prompts=prompts))


def send(env, cid, text):
    return run(env.svc.start_run(cid, text, wait=True))


def boom(msg="x"):
    def f(*a, **k):
        raise ValueError(msg)
    return f


def snapshot(env, cid):
    return json.dumps([(m["id"], m["seq"], m["role"], m["content"], m["status"]) for m in env.svc.store.messages(cid, limit=500)], ensure_ascii=False)


# ───────────────────────── diagnóstico ─────────────────────────
def test_diagnostico_redige_segredos_caminhos_e_conteudo():
    try:
        raise ValueError(f"falhou com '{CONTEUDO}' token={SEGREDO} em C:\\Users\\maria\\proj dono a@b.com")
    except ValueError as ex:
        d = diagnostics.diagnose_exception(ex, stage="teste", run_id="r1")
    txt = diagnostics.diagnostic_text(d)
    for ruim in (SEGREDO, CONTEUDO, "maria", "a@b.com"):
        assert ruim not in txt and ruim not in d["traceback"], ruim
    assert d["code"].startswith("BRN-ValueError-") and d["type"] == "ValueError"
    assert "test_p10_1_34_brain_sessao.py" in d["where"] or d["where"]            # onde ocorreu (arquivo:linha função)


def test_codigo_do_diagnostico_e_estavel_para_o_mesmo_defeito():
    def f():
        raise ValueError("a")
    codes = set()
    for _ in range(3):
        try:
            f()
        except ValueError as ex:
            codes.add(diagnostics.diagnose_exception(ex)["code"])
    assert len(codes) == 1


def test_valueerror_critico_vira_mensagem_amigavel_com_codigo_e_log(env, monkeypatch, caplog):
    monkeypatch.setattr(svcmod.ctx, "assemble_bootstrap", boom(f"'{CONTEUDO}' {SEGREDO}"))
    with caplog.at_level(logging.ERROR, logger="orbita.brain"):
        r = send(env, env.ca, "oi")
    assert not r["ok"] and r["code"] == "internal_error" and r["diagnostic"]["code"].startswith("BRN-ValueError-")
    msgs = env.svc.store.messages(env.ca)
    sysm = [m for m in msgs if m["role"] == "system"]
    assert len(sysm) == 1 and "Erro interno (ValueError)" not in sysm[0]["content"]
    assert r["diagnostic"]["code"] in sysm[0]["content"] and "Reiniciar sessão do Brain" in sysm[0]["content"] and "Nada foi perdido" in sysm[0]["content"]
    d = env.svc.store.get_diagnostic_by_code(env.ca, r["diagnostic"]["code"])
    assert d and SEGREDO not in d["text"] and CONTEUDO not in d["text"] and "ValueError" in d["text"]
    assert "Traceback" in caplog.text and "ValueError" in caplog.text                    # antes: nenhum rastro no log
    assert SEGREDO not in caplog.text and CONTEUDO not in caplog.text
    assert env.svc.store.recent_internal_failures(env.ca, 1)[0]["error_code"] == "internal_error"


def test_valueerror_em_contexto_opcional_nao_derruba_a_analise(env, monkeypatch):
    monkeypatch.setattr(svcmod.BrainService, "access_begin", boom("caminho estranho"))
    r = send(env, env.ca, "analise C:\\x|y\\z.py por favor")
    assert r["ok"] and r["assistant_message"]["content"]
    notes = [m for m in env.svc.store.messages(env.ca) if m["role"] == "system"]
    assert len(notes) == 1 and "BRN-ValueError-" in notes[0]["content"] and "leitura de arquivos citados" in notes[0]["content"]


def test_valueerror_na_memoria_automatica_preserva_a_resposta(env, monkeypatch):
    monkeypatch.setattr(svcmod.BrainService, "_auto_prompts", boom("registro"))
    r = send(env, env.ca, "oi")
    assert r["ok"]
    msgs = env.svc.store.messages(env.ca)
    assert [m["status"] for m in msgs if m["role"] == "assistant"] == ["ok"]
    assert any(m["role"] == "system" and "registro automático de prompts" in m["content"] for m in msgs)


def test_tentar_analisar_novamente_apos_falha_sem_duplicar(env, monkeypatch):
    svc, key = env.svc, env.ka
    svc.create_prompt(key, "obj", "corpo", code="P0")
    r = svc.exec_prepare(key, "P0")["run"]
    svc.store.update_prompt_run(r["id"], tab_key=f"{key}::t1", state="sent")
    svc.exec_finalize(r["id"], outcome="done", report=f"Relatório {CONTEUDO} | tabela | `código`", complete=True, source="result_message")
    monkeypatch.setattr(svcmod.ctx, "assemble_bootstrap", boom("x"))

    async def go():
        a = await svc.report_forward(r["id"])
        await settle(svc)
        return a
    run(go())
    cur = svc.store.get_prompt_run(r["id"])
    assert cur["report_state"] == "analysis_failed" and "Erro interno" in (cur["analysis_error"] or "")
    monkeypatch.setattr(svcmod.ctx, "assemble_bootstrap", svcmod.ctx.assemble_bootstrap.__wrapped__ if hasattr(svcmod.ctx.assemble_bootstrap, "__wrapped__") else _REAL_BOOT)

    async def retry2():
        a, b = await asyncio.gather(svc.report_retry(r["id"]), svc.report_retry(r["id"]), return_exceptions=True)
        await settle(svc)
        return a, b
    a, b = run(retry2())
    assert sum(1 for x in (a, b) if isinstance(x, dict) and x.get("forwarded")) == 1            # duas janelas: só uma análise nasce
    cur = svc.store.get_prompt_run(r["id"])
    assert cur["report_state"] == "analyzed"
    att = svc.report_attempts(r["id"])
    assert [x["state"] for x in att] == ["failed", "analyzed"]
    assert run(svc.report_retry(r["id"])).get("duplicate")                                       # já analisado: nada a refazer
    assert len(svc.report_attempts(r["id"])) == 2
    cv = svc.store.get_or_create_conversation(key, "Brain", "claude-code")["id"]
    assert sum(1 for m in svc.store.messages(cv) if m["role"] == "user") == 2                   # uma mensagem por tentativa (falha + nova análise)
    n_exec = [x for x in svc.store.list_prompt_runs(key, "P0")]
    assert len(n_exec) == 1                                                                      # o prompt técnico NÃO é reexecutado


# ───────────────────────── reinício de sessão ─────────────────────────
def test_reiniciar_preserva_historico_byte_a_byte_e_reconstroi_contexto(env):
    send(env, env.ca, "meu codinome é Zebu")
    send(env, env.ca, "e tenho um cachorro chamado Rex")
    before = snapshot(env, env.ca)
    old = env.svc.session_info(env.ca)["active"]
    out = run(env.svc.restart_brain_session(env.ca, expected_session_id=old["id"]))
    assert out["restarted"] and out["session"]["active"]["id"] != old["id"] and out["session"]["active"]["turns"] == 0
    after = json.loads(snapshot(env, env.ca))
    assert json.dumps(after[:-1], ensure_ascii=False) == before[:-1] + "]" or after[:-1] == json.loads(before)       # histórico idêntico
    assert after[-1][2] == "system" and "reiniciada" in after[-1][3] and old["claude_session_id"][:8] in after[-1][3]      # evento discreto + id antigo
    prev = {s["id"]: s for s in env.svc.store.list_sessions(env.ca)}
    assert prev[old["id"]]["status"] == "restarted" and prev[old["id"]]["claude_session_id"] == old["claude_session_id"]
    env.prompts.clear()
    r = send(env, env.ca, "qual é meu codinome?")
    assert r["ok"] and "Zebu" in r["assistant_message"]["content"]                               # contexto veio do histórico do Órbita
    assert "Zebu" in env.prompts[0] and "Rex" in env.prompts[0] and "RETOMADA" in env.prompts[0]      # o motor simulado recebeu o contexto reconstruído
    assert env.svc.session_info(env.ca)["active"]["turns"] == 1


def test_reiniciar_inclui_relatorio_pendente_no_contexto(env, monkeypatch):
    svc, key = env.svc, env.ka
    send(env, env.ca, "olá")
    svc.create_prompt(key, "obj", "corpo", code="P0")
    r = svc.exec_prepare(key, "P0")["run"]
    svc.store.update_prompt_run(r["id"], tab_key=f"{key}::t1", state="sent")
    svc.exec_finalize(r["id"], outcome="done", report="rel", complete=True, source="result_message")
    run(svc.restart_brain_session(env.ca))
    env.prompts.clear()
    send(env, env.ca, "o que está pendente?")
    assert "PENDÊNCIAS DE ANÁLISE" in env.prompts[0] and "P0" in env.prompts[0]


def test_reiniciar_em_duas_janelas_cria_uma_unica_sessao(env):
    send(env, env.ca, "oi")
    old = env.svc.session_info(env.ca)["active"]["id"]

    async def go():
        return await asyncio.gather(env.svc.restart_brain_session(env.ca, expected_session_id=old), env.svc.restart_brain_session(env.ca, expected_session_id=old))
    a, b = run(go())
    assert sorted([a["restarted"], b["restarted"]]) == [False, True]
    sess = env.svc.store.list_sessions(env.ca)
    assert len(sess) == 2 and sum(1 for s in sess if s["status"] == "active") == 1
    assert sum(1 for m in env.svc.store.messages(env.ca) if "reiniciada" in m["content"]) == 1
    run(env.svc.restart_brain_session(env.ca))                         # sem expected: ainda idempotente enquanto a nova não foi usada
    assert len(env.svc.store.list_sessions(env.ca)) == 2


def test_reiniciar_recusa_durante_resposta_e_aceita_com_force(env):
    async def go():
        r = await env.svc.start_run(env.ca, "[[SLOW 40]] oi", wait=False)
        await asyncio.sleep(0.4)
        with pytest.raises(svcmod.ServiceError) as ei:
            await env.svc.restart_brain_session(env.ca)
        assert ei.value.code == "busy"
        out = await env.svc.restart_brain_session(env.ca, force=True)
        await settle(env.svc)
        return out
    out = run(go())
    assert out["session"]["active"]["turns"] == 0


def test_falhas_repetidas_sugerem_reinicio_sem_reiniciar_sozinho(env, monkeypatch):
    send(env, env.ca, "oi")
    assert env.svc.session_info(env.ca)["suggest_restart"] is None
    monkeypatch.setattr(svcmod.ctx, "assemble_turn", boom("x"))
    send(env, env.ca, "a")
    assert env.svc.session_info(env.ca)["suggest_restart"] is None                      # 1 erro só: sem sugestão
    send(env, env.ca, "b")
    info = env.svc.session_info(env.ca)
    assert info["suggest_restart"]["reason"] == "repeated_internal_error"
    assert len(env.svc.store.list_sessions(env.ca)) == 1 and info["active"]["status"] == "active"      # sugerir ≠ reiniciar
    run(env.svc.restart_brain_session(env.ca))
    assert env.svc.session_info(env.ca)["suggest_restart"] is None


def test_falha_de_resume_sugere_reinicio(env):
    send(env, env.ca, "oi")
    run_, _ = env.svc.store.begin_run(env.ca, None, "cm-resume-1", "claude-code")
    env.svc.store.update_run(run_["id"], status="error", ended_at=__import__("time").time() + 1, error_code="session_missing")
    assert env.svc.session_info(env.ca)["suggest_restart"]["reason"] == "resume_failed"


def test_isolamento_entre_projetos(env):
    send(env, env.ca, "segredo do projeto A: Zebu")
    send(env, env.cb, "segredo do projeto B: Rex")
    b_before, b_sess = snapshot(env, env.cb), env.svc.store.list_sessions(env.cb)
    run(env.svc.restart_brain_session(env.ca))
    assert snapshot(env, env.cb) == b_before and env.svc.store.list_sessions(env.cb) == b_sess
    env.prompts.clear()
    send(env, env.ca, "oi de novo")
    assert "Rex" not in env.prompts[0] and "projeto B" not in env.prompts[0]


def test_nada_e_apagado_ao_reiniciar_memoria_e_prompts(env):
    svc = env.svc
    svc.create_prompt(env.ka, "obj", "corpo", code="P0")
    svc.store.add_memory(env.ka, "decision", "decisão importante XYZ", status="active")
    n_mem, n_pr = len(svc.store.list_memory(env.ka)), len(svc.store.list_prompts(env.ka))
    send(env, env.ca, "oi")
    run(svc.restart_brain_session(env.ca))
    assert len(svc.store.list_memory(env.ka)) == n_mem and len(svc.store.list_prompts(env.ka)) == n_pr
