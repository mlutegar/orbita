# -*- coding: utf-8 -*-
"""P10.1.48 — "Não esperar esta tarefa" e atualizador com execução em "Aguardando tarefa em segundo plano". Motor SIMULADO."""
import json

import claude_web as cw
from test_p10_1_45_conclusao_real import FINAL, WAIT, asst, be, end_bg, new_run, real, result, row, run, settle, start_bg, turn  # noqa: F401


class Req:
    def __init__(self, **body):
        self.body = body

    async def json(self):
        return self.body


def test_ignored_task_concludes_keeps_process_and_updater_sees_waiting(be):
    be.mp.setattr(cw, "authed", lambda r: True)
    rid = new_run(be)

    async def go():
        cli = await turn(be, rid, start_bg("dev", "Dev server") + start_bg("s", "Suíte") + [asst(WAIT), result(WAIT)])
        # atualizador: execução aguardando conta como ativa e é listada
        snap = cw._ru_activity()
        assert not snap["idle"] and len(snap["waiting_bg"]) == 1 and "Dev server" in snap["waiting_bg"][0]
        assert sorted(cw._bg_state_event(be.key)["holding"]) == ["dev", "s"]

        # ignorada uma, a outra ainda segura a conclusão
        for _ in range(2):                                       # idempotente
            assert (await cw.api_bg_task_ignore(Req(key=be.key, id="dev"))).status_code == 200
        await settle(lambda: cw._bg_state_event(be.key)["holding"] == ["s"])
        assert row(be, rid)["outcome"] is None and real(be, rid)["state"] == "waiting_bg"

        await cw.api_bg_task_ignore(Req(key=be.key, id="s"))
        await settle(lambda: row(be, rid)["outcome"] == "done")
        assert [t["id"] for t in cw.BG.active(be.key)] == ["dev", "s"] and cli.alive      # nada foi encerrado
        assert cw.work_pending(be.key)                           # fechar/suspender continuam protegendo o processo
        assert cw._ru_activity()["waiting_bg"] == []

        # a tarefa ignorada termina depois: a escuta continua viva e a reação atualiza o relatório
        cli.push(end_bg("s"), asst(FINAL), result(FINAL))
        await settle(lambda: row(be, rid)["report_text"] == FINAL)
    run(go())
    assert row(be, rid)["report_complete"] == 1
    assert be.svc.run_view(row(be, rid))["bg_ignored"] == ["Dev server", "Suíte"]
    be.svc.store._bg_ignored = None                              # persistido (relido do banco)
    assert be.svc.store.ignored_bg_tasks(rid) == ["Dev server", "Suíte"]
