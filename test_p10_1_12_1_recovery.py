# -*- coding: utf-8 -*-
"""P10.1.12.1 — recuperação e reanálise de relatórios. Estado da execução técnica ≠ estado da análise.
CLI do Claude FALSO (scripts/fake_claude.py); dados sintéticos; nenhuma chamada real de IA.

Rodar:  python -m pytest test_p10_1_12_1_recovery.py -q
"""
import asyncio
import os
import sqlite3
import time

import pytest

from cw.obrain import engine as eng
from cw.obrain import service as svcmod
from cw.obrain import store as storemod
from test_p10_1_12_exec_loop import _loop, env, http, mkrun, settle, _prep  # noqa: F401  (fixtures reaproveitadas)
import claude_web as cw


def flag(env, name, on=True):
    d = (getattr(env, "tp", None) or env.tmp) / "fakehome"
    d.mkdir(exist_ok=True)
    f = d / name
    if on:
        f.write_text("1")
    elif f.exists():
        f.unlink()


def _done(env, code="P5", report="Relatório sintético", **kw):
    r = mkrun(env, code, return_mode="review", **kw)
    env.svc.exec_finalize(r["id"], outcome="done", report=report, complete=True, source="result_message")
    return r


def _row(env, r):
    return env.svc.store.get_prompt_run(r["id"])


def _tech_snapshot(env, r):
    x = _row(env, r)
    return {k: x[k] for k in ("state", "outcome", "finished_at", "report_text", "report_sha", "tab_key", "claude_session_id", "run_msg_id")}


def test_limite_de_uso_vira_falha_de_analise_e_preserva_tudo(env):
    r = _done(env, report="relatório LIMITE pesado")
    flag(env, "force_limit")

    async def go():
        await env.svc.report_forward(r["id"])
        await settle(env.svc, 1.0)
    before = _tech_snapshot(env, r)
    _loop().run_until_complete(go())
    row = _row(env, r)
    assert row["report_state"] == "analysis_failed" and row["analysis_code"] == "usage_limit" and "Limite" in row["analysis_error"]
    assert _tech_snapshot(env, r) == before                      # execução técnica intacta: nada de nova execução
    at = env.svc.report_attempts(r["id"])
    assert len(at) == 1 and at[0]["state"] == "failed" and at[0]["code"] == "usage_limit" and at[0]["brain_run_id"] == row["forward_run_id"]
    assert env.svc.report_view(r["id"])["report_text"] == "relatório LIMITE pesado"          # original preservado


def test_retry_analisa_de_novo_sem_reexecutar_nem_duplicar(env):
    r = _done(env, report="relatório LIMITE pesado")
    flag(env, "force_limit")

    async def go():
        await env.svc.report_forward(r["id"])
        await settle(env.svc, 1.0)
        n_runs = None
        flag(env, "force_limit", False)                    # o limite de uso passou; o usuário revisa o texto e tenta novamente
        out = await env.svc.report_forward(r["id"], text="relatório revisado sem marcador", retry=True)
        await settle(env.svc, 1.0)
        return out, n_runs
    before = _tech_snapshot(env, r)
    out, _ = _loop().run_until_complete(go())
    row = _row(env, r)
    assert out["forwarded"] and out["attempt"] == 2
    assert row["report_state"] == "analyzed" and row["analysis_attempts"] == 2 and row["analysis_code"] is None
    snap = _tech_snapshot(env, r)
    assert {k: v for k, v in snap.items() if k != "report_text"} == {k: v for k, v in before.items() if k != "report_text"}
    assert row["report_text"] == "relatório LIMITE pesado" and row["report_edited"] == "relatório revisado sem marcador"   # original + edição
    at = env.svc.report_attempts(r["id"])
    assert [a["state"] for a in at] == ["failed", "analyzed"] and at[0]["brain_run_id"] != at[1]["brain_run_id"]
    assert at[0]["client_msg_id"] != at[1]["client_msg_id"]
    cv = env.svc.store.get_or_create_conversation(env.ka, "Brain", "claude")
    users = [m for m in env.svc.store.messages(cv["id"]) if m["role"] == "user"]
    assert len(users) == 2 and "análise nº 2" in users[1]["content"] and "não foi reexecutado" in users[1]["content"]
    assert _loop().run_until_complete(env.svc.report_retry(r["id"])).get("duplicate") is True   # já analisado: nada duplica
    again = _loop().run_until_complete(env.svc.report_forward(r["id"]))
    assert again.get("duplicate") is True


def test_retry_concorrente_so_uma_analise_ativa(env):
    r = _done(env, report="x LIMITE")
    flag(env, "force_limit")

    async def go():
        await env.svc.report_forward(r["id"])
        await settle(env.svc, 1.0)
        flag(env, "force_limit", False)
        res = await asyncio.gather(*[env.svc.report_forward(r["id"], text="ok revisado", retry=True) for _ in range(8)], return_exceptions=True)
        await settle(env.svc, 1.0)
        return res
    res = _loop().run_until_complete(go())
    assert sum(1 for x in res if isinstance(x, dict) and x.get("forwarded")) == 1
    assert all((isinstance(x, dict) and (x.get("forwarded") or x.get("duplicate"))) or isinstance(x, svcmod.ServiceError) for x in res)
    row = _row(env, r)
    assert row["analysis_attempts"] == 2 and len(env.svc.report_attempts(r["id"])) == 2
    cv = env.svc.store.get_or_create_conversation(env.ka, "Brain", "claude")
    assert len([m for m in env.svc.store.messages(cv["id"]) if m["role"] == "user"]) == 2


def test_cancelamento_da_analise_vira_cancelada_e_permite_nova_tentativa(env):
    r = _done(env, report="relatório LENTO longo")
    flag(env, "force_slow")

    async def go():
        out = await env.svc.report_forward(r["id"])
        await asyncio.sleep(0.4)
        assert await env.svc.cancel_run(out["conv_id"]) is True
        await settle(env.svc, 1.0)
        mid = _row(env, r)
        flag(env, "force_slow", False)
        out2 = await env.svc.report_retry(r["id"])
        await settle(env.svc, 1.5)
        return mid, out2
    mid, out2 = _loop().run_until_complete(go())
    assert mid["report_state"] == "analysis_cancelled" and mid["analysis_code"] == "cancelled"
    assert out2["forwarded"] and _row(env, r)["report_state"] in ("analyzed", "forwarded")
    assert [a["state"] for a in env.svc.report_attempts(r["id"])][0] == "cancelled"


def test_reinicio_durante_analise_vira_incerto_sem_reenvio_automatico(env):
    r = _done(env)
    st = env.svc.store
    cv = st.get_or_create_conversation(env.ka, "Brain", "claude")
    run, _ = st.begin_run(cv["id"], None, "meuidcmid1", "claude")                    # resposta do Brain "em andamento" quando o app caiu
    st.report_cas(r["id"], ("available", "pending_review"), "forwarded", 1, forward_run_id=run["id"], forwarded_at=time.time())
    st.attempt_start(r["id"], 1, cv["id"], "meuidcmid1", "sha")
    st.attempt_set(r["id"], 1, brain_run_id=run["id"], state="sent")
    svc2 = svcmod.BrainService(str(env.tp / "data"), env.svc.engines)                # novo processo (recover_interrupted roda no construtor)
    svc2.set_emit(lambda e: None)
    svc2.reconcile_exec_runs()
    row = svc2.store.get_prompt_run(r["id"])
    assert row["report_state"] == "analysis_uncertain" and row["analysis_code"] == "interrupted"
    assert svc2.store.attempts_list(r["id"])[0]["state"] == "uncertain"
    n0 = len(svc2.store.messages(cv["id"]))

    async def go():
        await settle(svc2, 0.5)
        with pytest.raises(svcmod.ServiceError) as e:
            await svc2.report_retry(r["id"])                                           # sem confirmação explícita, nada acontece
        assert e.value.code == "needs_confirmation"
        assert len(svc2.store.messages(cv["id"])) == n0
        out = await svc2.report_retry(r["id"], confirm_uncertain=True)
        await settle(svc2, 1.0)
        return out
    out = _loop().run_until_complete(go())
    assert out["forwarded"] and svc2.store.get_prompt_run(r["id"])["analysis_attempts"] == 2


def test_forwarded_cuja_resposta_ja_terminou_e_resolvida_na_subida(env):
    st = env.svc.store
    cv = st.get_or_create_conversation(env.ka, "Brain", "claude")
    for code, rs, want in (("P6", "done", "analyzed"), ("P7", "error", "analysis_failed"), ("P8", "cancelled", "analysis_cancelled")):
        r = _done(env, code)
        run, _ = st.begin_run(cv["id"], None, "idx" + code + "abc", "claude")
        st.update_run(run["id"], status=rs, ended_at=time.time(), error_code="usage_limit" if rs == "error" else None)
        st.report_cas(r["id"], ("pending_review",), "forwarded", 1, forward_run_id=run["id"], forwarded_at=time.time())
        st.attempt_start(r["id"], 1, cv["id"], "idx" + code + "abc", "s")
        env.svc._exec_reconciled = False
        env.svc.reconcile_exec_runs()
        assert _row(env, r)["report_state"] == want, code


def test_falha_de_uma_analise_nao_trava_a_fila(env):
    flag(env, "force_limit")

    async def go():
        a, b = _done(env, "P20", report="ruim LIMITE"), _done(env, "P21", report="boa B")
        cv = env.svc.store.get_or_create_conversation(env.ka, "Brain", "claude")
        rn, _ = env.svc.store.begin_run(cv["id"], None, "ocupado999", "claude")
        assert (await env.svc.report_forward(a["id"])).get("queued")
        assert (await env.svc.report_forward(b["id"])).get("queued")
        env.svc.store.update_run(rn["id"], status="done", ended_at=time.time())
        await env.svc.after_brain_run(cv["id"], rn["id"], True)
        await settle(env.svc, 3.0)
        return a, b
    a, b = _loop().run_until_complete(go())
    assert _row(env, a)["report_state"] == "analysis_failed"
    assert _row(env, b)["report_state"] in ("analysis_failed", "forwarded", "analyzed") and _row(env, b)["forward_run_id"]     # a fila seguiu


def test_retry_so_para_estados_de_falha_e_nao_mexe_em_manual_nunca_automatico(env):
    r = _done(env)

    async def go():
        with pytest.raises(svcmod.ServiceError) as e:
            await env.svc.report_retry(r["id"])
        assert e.value.code == "nothing_to_retry"
    _loop().run_until_complete(go())
    # modo automático e análise falhada: nada reenvia sozinho
    env.svc.report_pref_set("review", True)
    flag(env, "force_limit")
    r2 = mkrun(env, "P9", return_mode="review", auto_analyze=True)

    async def go2():
        await env.svc.exec_finalize_async(r2["id"], outcome="done", report="auto LIMITE", complete=True, source="result_message")
        await settle(env.svc, 1.5)
        await asyncio.sleep(0.5)
        await settle(env.svc, 1.0)
    _loop().run_until_complete(go2())
    row = _row(env, r2)
    assert row["report_state"] == "analysis_failed" and row["analysis_attempts"] == 1               # sem tentativa automática extra


def test_falha_ao_iniciar_devolve_tentativa_e_nao_deixa_forwarding(env, monkeypatch):
    r = _done(env)

    async def boom(*a, **k):
        raise RuntimeError("transporte caiu")
    monkeypatch.setattr(env.svc, "start_run", boom)

    async def go():
        with pytest.raises(RuntimeError):
            await env.svc.report_forward(r["id"])
    _loop().run_until_complete(go())
    row = _row(env, r)
    assert row["report_state"] == "pending_review" and row["analysis_attempts"] == 0
    assert env.svc.report_attempts(r["id"])[0]["state"] == "failed"


def test_migracao_v8_para_v9_preserva_dados_faz_backup_e_rollback_por_backup(tmp_path, monkeypatch):
    db = str(tmp_path / "b" / "brain.sqlite3")
    monkeypatch.setattr(storemod, "SCHEMA_VERSION", 8)
    st = storemod.Store(db)
    c = sqlite3.connect(db)
    c.execute("INSERT INTO prompt_runs(id,project_key,code,attempt,prompt_sha,prompt_rev,text,state,created_at,updated_at,report_state) "
              "SELECT 'run_x','k','P0',1,'s',1,'t','sent',1,1,'forwarded' WHERE 1") if False else None
    cols = [r[1] for r in c.execute("PRAGMA table_info(prompt_runs)")]
    vals = {"id": "run_x", "project_key": "k", "code": "P0", "attempt": 1, "prompt_sha": "s", "prompt_rev": 1, "text": "t", "state": "sent",
            "created_at": 1.0, "updated_at": 1.0, "report_state": "forwarded", "report_text": "original"}
    use = [k for k in cols if k in vals]
    miss = [r[1] for r in c.execute("PRAGMA table_info(prompt_runs)") if r[3] and r[4] is None and r[1] not in vals]
    for m in miss:
        vals[m] = "x"
    use = [k for k in cols if k in vals]
    c.execute(f"INSERT INTO prompt_runs({','.join(use)}) VALUES({','.join('?' * len(use))})", [vals[k] for k in use])
    c.commit()
    c.close()
    monkeypatch.setattr(storemod, "SCHEMA_VERSION", 9)
    st9 = storemod.Store(db)
    r = st9.get_prompt_run("run_x")
    assert r["report_state"] == "forwarded" and r["report_text"] == "original" and r["analysis_attempts"] == 0
    bk = os.path.join(os.path.dirname(db), "backups", "pre-migracao")
    files = [f for f in os.listdir(bk) if f.startswith("brain-v8-")]
    assert files
    old = sqlite3.connect(os.path.join(bk, files[0]))                                  # rollback = restaurar o backup v8
    assert old.execute("PRAGMA user_version").fetchone()[0] == 8
    assert old.execute("SELECT report_text FROM prompt_runs WHERE id='run_x'").fetchone()[0] == "original"
    old.close()


def test_http_retry_isolamento_e_seguranca(http):
  with http.client() as c:
      rid = _prep(c, http, http.pa, http.keya, "P8")
      flag(http, "force_limit")
      svc = cw._obrain_service()
      svc.exec_finalize(rid, outcome="done", report="rel LIMITE", complete=True, source="result_message")
      anon, evil = http.client(cookie=False), http.client(origin="http://evil.example")
      for path in ("/api/obrain/prompts/runs/report/retry",):
          assert anon.post(path, json={"run_id": rid}).status_code in (401, 403)
          assert evil.post(path, json={"run_id": rid}).status_code == 403
      assert c.post("/api/obrain/prompts/runs/report/retry", json={"run_id": rid}).status_code == 409      # nada a refazer ainda
      assert c.post("/api/obrain/prompts/runs/report/forward", json={"run_id": rid}).json()["forwarded"] is True
      deadline = time.time() + 15
      while time.time() < deadline:
          run = c.get("/api/obrain/prompts/runs", params={"project": http.pa, "code": "P8"}).json()["runs"][0]
          if run["report_state"] == "analysis_failed":
              break
          time.sleep(0.3)
      assert run["report_state"] == "analysis_failed" and run["analysis_code"] == "usage_limit"
      assert "forward" and c.post("/api/obrain/prompts/runs/report/forward", json={"run_id": rid}).status_code == 409   # exige o caminho explícito de retry
      flag(http, "force_limit", False)
      ok = c.post("/api/obrain/prompts/runs/report/retry", json={"run_id": rid, "text": "revisado"}).json()
      assert ok["forwarded"] is True and ok["attempt"] == 2
      at = c.get("/api/obrain/prompts/runs/report/attempts", params={"run_id": rid}).json()["attempts"]
      assert len(at) == 2
      assert c.post("/api/obrain/prompts/runs/report/retry", json={"run_id": "run_nao_existe"}).status_code == 404
      time.sleep(1.0)


def test_migracao_v9_para_v10_indices_preserva_dados_backup_e_rollback(tmp_path, monkeypatch):
    db = str(tmp_path / "b" / "brain.sqlite3")
    monkeypatch.setattr(storemod, "SCHEMA_VERSION", 9)
    st = storemod.Store(db)
    st.create_prompt("k", "obj", "corpo", code="P0")
    # create_prompt_run já usa a coluna `kind` (v11): num banco v9 a linha é inserida direto, como uma execução legada
    with st.tx() as _c:
        _c.execute("INSERT INTO prompt_runs(id,project_key,code,prompt_rev,prompt_sha,attempt,text,text_sha,cwd,state,created_at,updated_at,return_mode)"
                   " VALUES('run_0000000000000001','k','P0',1,'s',1,'t','h','k','sent',1,1,'review')")
    r = {"id": "run_0000000000000001"}
    st.finalize_prompt_run(r["id"], outcome="done", report="rel", complete=True, source="result_message")
    monkeypatch.setattr(storemod, "SCHEMA_VERSION", 10)
    st10 = storemod.Store(db)
    assert st10.get_prompt_run(r["id"])["report_text"] == "rel" and st10.get_prompt("k", "P0")["body"] == "corpo"
    c = sqlite3.connect(db)
    idx = {x[1] for x in c.execute("PRAGMA index_list(prompts)")} | {x[1] for x in c.execute("PRAGMA index_list(prompt_runs)")}
    assert {"idx_prompts_sha", "idx_pr_live", "idx_pr_proj_created"} <= idx
    assert c.execute("PRAGMA user_version").fetchone()[0] == 10 and c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    c.close()
    bk = os.path.join(os.path.dirname(db), "backups", "pre-migracao")
    old = [f for f in os.listdir(bk) if f.startswith("brain-v9-")]
    assert old and sqlite3.connect(os.path.join(bk, old[0])).execute("PRAGMA user_version").fetchone()[0] == 9
    monkeypatch.setattr(storemod, "SCHEMA_VERSION", 14)       # a listagem leve já lê colunas das v11 (kind/parent_run_id), v12, v13 (P10.1.33) e v14 (P10.1.34)
    st10 = storemod.Store(db)
    light = st10.list_prompt_runs_light("k")
    assert light and "text" not in light[0] and light[0]["_has_report"] == 1
