"""Gera os payloads de /api/exec/health e /api/session/recover a partir do CÓDIGO REAL do backend (com subprocessos
descartáveis reais), para o e2e visual não usar números inventados.   python frontend/e2e/p1-2/make_fixtures.py"""
import asyncio, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import claude_web as cw
from cw import exec_recovery as er
import test_p1_2_backend as T

K = "C:/proj-e2e::s1"
cw.S.paths[K] = ROOT
cw.emit = lambda *a, **k: None
cw.broadcast = lambda *a, **k: None
cw.CANCELS = er.CancelOps(interrupt_timeout=0.2, wait_grace=0.4)
OUT = os.path.dirname(__file__)


def dump(name, obj):
    json.dump(obj, open(os.path.join(OUT, name), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


async def main():
    # A) travada: Claude vivo, sem filhos, 8h02 em execução, última atividade há 7h48, cancelamento sem resposta, 2 tarefas em 2º plano
    cw.S.clients[K] = T.HungClient(interrupt_mode="hang")
    cw.S.busy[K] = True
    now = time.time()
    cw._EXEC[K] = {"started": now - (8 * 3600 + 120), "ts": now - (7 * 3600 + 48 * 60), "last_event": "ToolResult", "reconnects": 1}
    cw.S.current_tool[K] = "Bash"
    for tid in ("b1", "b2"):
        cw.BG.handle_system(K, T._M("task_started", {"task_id": tid, "description": "npm run dev (servidor)", "task_type": "local_bash"}))
    cw.S.queues[K] = [{"id": "q1", "text": "rodar a suíte de testes completa"}, {"id": "q2", "text": "gerar o relatório final"}]
    for t in cw.BG.tasks[K].values():                       # as tarefas também estão paradas há 7h48 (estado do incidente)
        t["started"], t["updated"] = now - (8 * 3600), now - (7 * 3600 + 48 * 60)
    op, _ = cw.CANCELS.request(K)
    op["requested_at"] = now - (7 * 3600 + 30 * 60); op["attempts"] = 3
    cw.CANCELS.mark_interrupting(K); cw.CANCELS.mark_interrupt_returned(K, False)
    op["interrupt_done_at"] = now - 7 * 3600
    h = cw._exec_health(K, True)
    assert h["status"] == "possibly_stuck" and h["cancel"]["force_available"], h["status"]
    assert h["idle_s"] > 7 * 3600 and h["duration_s"] > 8 * 3600
    dump("health_stuck.json", h)
    class R:
        query_params = {"t": cw.TOKEN}; cookies = {}
        async def json(self): return {"key": K}
    dump("recover_inspect.json", json.loads((await cw.api_session_recover(R())).body))
    cw._hold_queue(K, "execução encerrada à força")
    dump("queue_held.json", cw.S.queue_hold[K])
    dump("bg_tasks_orphan.json", [dict(cw.BG.public(t)) for t in cw.BG.tasks[K].values()])
    for ev in cw.BG.reconcile(K, False):
        pass
    dump("bg_tasks_after.json", cw.BG.public_list(K))
    # B) longa legítima: filho vivo real
    p = T.spawn(T.TREE); int(p.stdout.readline())
    cw.S.queue_hold.clear(); cw.CANCELS._ops.clear(); cw.BG.tasks.clear()
    cw.S.clients[K] = T.HungClient(p)
    cw._EXEC[K] = {"started": now - 5400, "ts": now - 1800, "last_event": "ToolUse (pytest)"}
    cw.S.current_tool[K] = "Bash"
    hl = cw._exec_health(K, True)
    assert hl["status"] == "long_running", hl["status"]
    dump("health_long.json", hl)
    p.kill()
    from cw import lifecycle as lc
    lc.kill_pids(lc.descendants(p.pid) or [], force=True)

def incidents():
    import tempfile
    from cw import exec_journal as ej
    d = tempfile.mkdtemp()
    j = ej.Journal(d)
    t = time.time()
    seq = [("a", "Cancelamento sem resposta + encerramento forçado", 29000)]
    j.record("run_start", run="r_a1", kh="k1", sess="s1", prov="claude", model="claude-sonnet-5-5", proj="projeto-exemplo")
    j.record("hb", run="r_a1", kh="k1", tool="Bash", last_event="ToolResult", bg_running=2)
    j.record("stuck", run="r_a1", kh="k1", reason="sem atividade e sem processo filho")
    j.record("cancel_state", run="r_a1", kh="k1", state="force_available", attempts=3)
    j.record("force", run="r_a1", kh="k1", killed=2, survivors=0)
    j.record("run_end", run="r_a1", kh="k1", outcome="unknown", duration=29000, reason="encerramento forçado")
    j.record("run_start", run="r_b1", kh="k2", sess="s2", prov="claude", model="claude-sonnet-5-5", proj="outro-projeto")
    j.record("hb", run="r_b1", kh="k2", tool="Bash", last_event="ToolUse")
    j.recover_after_restart()
    j.record("run_start", run="r_c1", kh="k3", sess="s3", prov="codex", proj="projeto-exemplo")
    j.record("run_end", run="r_c1", kh="k3", outcome="failed", duration=61, reason="timeout")
    dump("incidents.json", {"incidents": j.incidents(), "retention_days": 30, "max": 200, "corrupt_lines": 0,
                            "force": er.force_capability()})
    dump("incidents_diag.json", {"text": j.diagnostic_text()})


incidents()
asyncio.run(main())
print("fixtures ok")
