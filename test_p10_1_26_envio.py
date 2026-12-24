"""P10.1.26 — estabilidade do envio e da fila (executor SIMULADO; nenhum Claude real, nenhum dado real).

Causas comprovadas na reprodução (antes da correção):
  R3  exceção no preparo (antes do try) deixava a mensagem em 'received' para sempre, sem erro visível;
  R4  exceção em api_send após aceitar deixava 'received' e o reenvio com o mesmo msg_id devolvia 'duplicate' (nunca executava);
  R5  etapa de preparo pendurada segurava a trava da aba: a seguinte ficava 'Na fila' sem motivo e sem fim;
  R6  /api/queue/send tirava o item da fila e, se o envio falhava SEM exceção (sem cliente/CLI incompatível), o texto sumia.
"""
import asyncio
import time

import pytest

import claude_web as cw
from test_p1_2_backend import env, Req, body, HungClient, run  # noqa: F401
from claude_agent_sdk import AssistantMessage, TextBlock


class QuickClient(HungClient):
    async def receive_response(self):
        yield AssistantMessage(content=[TextBlock(text="ok")], model="claude-sonnet-5-5")


class ErrClient(HungClient):
    async def receive_response(self):
        raise RuntimeError("falha simulada do executor")
        yield  # pragma: no cover


async def send(e, text, mid, key=None):
    return body(await cw.api_send(Req({"key": key or e.key, "text": text, "msg_id": mid})))


async def wait_state(mid, want, t=3.0):
    end = time.time() + t
    while time.time() < end:
        if cw.RUNS.get(mid)["state"] in want:
            break
        await asyncio.sleep(0.01)
    return cw.RUNS.get(mid)["state"]


@pytest.fixture(autouse=True)
def _limpa():
    for d in (cw.SEND_TASKS, cw.SEND_META, cw.SEND_STAGE):
        d.clear()
    yield
    # tarefas simuladas penduradas ao fim do teste não podem vazar estado global para os testes seguintes
    cw.UPDATE_GATE.admitted = 0
    cw.UPDATE_GATE.frozen = False
    for d in (cw.SEND_TASKS, cw.SEND_META, cw.SEND_STAGE):
        d.clear()


def test_excecao_no_preparo_falha_com_motivo_e_libera_a_aba(env):
    def boom(*a, **k):
        raise RuntimeError("falha no prefixo")
    env.mp.setattr(cw, "_build_fixed_context_prefix", boom)

    async def go():
        cw.S.clients[env.key] = QuickClient()
        await send(env, "oi", "mB")
        st = await wait_state("mB", ("failed",))
        return st, cw.S.busy.get(env.key), cw.S.send_locks[env.key].locked()
    st, busy, locked = run(go())
    assert st == "failed" and not busy and not locked
    assert any(ev.get("type") == "error" and ev.get("msg_id") == "mB" and ev.get("recoverable") for ev in env.events)


def test_excecao_em_api_send_apos_aceitar_nao_deixa_received(env):
    env.mp.setattr(cw, "record_prompt", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disco")))

    async def go():
        cw.S.clients[env.key] = QuickClient()
        r = await cw.api_send(Req({"key": env.key, "text": "oi", "msg_id": "mC"}))
        return r.status_code, body(r), cw.RUNS.get("mC")["state"]
    code, b, st = run(go())
    assert code == 500 and b["ok"] is False and b["state"] == "failed" and b["recoverable"]
    assert st == "failed"


def test_etapa_pendurada_falha_no_teto_e_a_proxima_segue_com_motivo_da_espera(env):
    env.mp.setattr(cw, "SEND_STAGE_TIMEOUT_S", 0.4)
    calls = {"n": 0}

    async def preflight(key):
        calls["n"] += 1
        if calls["n"] == 1:
            await asyncio.sleep(30)
        return None
    env.mp.setattr(cw, "_runtime_preflight", preflight)

    async def go():
        cw.S.clients[env.key] = QuickClient()
        await send(env, "um", "m1")
        await asyncio.sleep(0.1)
        await send(env, "dois", "m2")
        wait = cw.RUNS.get("m2")["wait"]
        st_before = cw.RUNS.get("m1")["state"]
        s2 = await wait_state("m2", ("done", "failed"))
        return wait, st_before, cw.RUNS.get("m1")["state"], cw.RUNS.get("m1")["error"], s2
    wait, before, s1, err, s2 = run(go())
    assert "Preparando" in wait and "verificando o Claude Code" in wait     # motivo explícito, nada mudo
    assert before in ("received", "queued") and s1 == "failed" and err == "stage_timeout"
    assert s2 == "done"                                                      # a fila andou sozinha após a falha


def test_cancelar_item_preso_no_preparo_solta_a_trava_e_devolve_o_texto(env):
    async def hang(key):
        await asyncio.sleep(30)
    env.mp.setattr(cw, "_runtime_preflight", hang)

    async def go():
        cw.S.clients[env.key] = QuickClient()
        await send(env, "meu texto importante", "m1")
        await asyncio.sleep(0.15)
        r = await cw.api_run_cancel(Req({"key": env.key, "msg_id": "m1"}))
        await asyncio.sleep(0.1)
        return body(r), cw.RUNS.get("m1")["state"], cw.S.send_locks[env.key].locked()
    b, st, locked = run(go())
    assert b["ok"] and b["text"] == "meu texto importante" and st == "cancelled" and not locked


def test_cancelar_na_fila_nao_toca_a_execucao_em_andamento(env):
    async def go():
        h = HungClient()
        cw.S.clients[env.key] = h
        await send(env, "um", "m1")
        await wait_state("m1", ("running",))
        await send(env, "dois", "m2")
        assert cw.RUNS.get("m2")["state"] == "queued" and "executando" in cw.RUNS.get("m2")["wait"]
        r = body(await cw.api_run_cancel(Req({"key": env.key, "msg_id": "m2"})))
        await asyncio.sleep(0.1)
        still = cw.RUNS.get("m1")["state"]
        r_run = await cw.api_run_cancel(Req({"key": env.key, "msg_id": "m1"}))
        h._stop.set()
        await wait_state("m1", ("done", "failed"))
        return r, still, r_run.status_code, h.queries
    r, still, code, queries = run(go())
    assert r["ok"] and r["text"] == "dois" and still == "running" and code == 409
    assert queries == [queries[0]] and len(queries) == 1          # "dois" nunca chegou ao executor


def test_clique_repetido_com_mesmo_msg_id_nao_duplica(env):
    async def go():
        c = QuickClient()
        cw.S.clients[env.key] = c
        a = await send(env, "oi", "mX")
        b = await send(env, "oi", "mX")
        await wait_state("mX", ("done",))
        return a, b, c.queries
    a, b, queries = run(go())
    assert not a.get("duplicate") and b["duplicate"] is True and len(queries) == 1


def test_erro_do_executor_libera_a_trava_e_a_seguinte_executa(env):
    async def go():
        cw.S.clients[env.key] = ErrClient()
        await send(env, "um", "m1")
        s1 = await wait_state("m1", ("failed", "done"))
        cw.S.clients[env.key] = QuickClient()
        await send(env, "dois", "m2")
        return s1, await wait_state("m2", ("done", "failed")), cw.S.busy.get(env.key)
    s1, s2, busy = run(go())
    assert s1 == "failed" and s2 == "done" and not busy


def test_fila_do_servidor_mantem_ordem_e_drena_um_por_vez(env):
    async def go():
        c = QuickClient()
        cw.S.clients[env.key] = c
        cw.S.queues[env.key] = [{"id": "a", "text": "A"}, {"id": "b", "text": "B"}, {"id": "c", "text": "C"}]
        for _ in range(3):
            r = body(await cw.api_queue_send(Req({"key": env.key})))
            await wait_state(r["msg_id"], ("done", "failed"))
        return [q.split("\n")[-1] for q in c.queries], cw.S.queues.get(env.key)
    queries, rest = run(go())
    assert queries == ["A", "B", "C"] and rest == []


def test_fila_sem_cliente_devolve_o_item_e_retem_a_fila(env):
    async def go():
        cw.S.clients.pop(env.key, None)
        cw.S.queues[env.key] = [{"id": "i1", "text": "meu texto", "attachments": []}, {"id": "i2", "text": "outro"}]
        r = body(await cw.api_queue_send(Req({"key": env.key, "id": "i1"})))
        await asyncio.sleep(0.3)
        return r, [x["id"] for x in cw.S.queues[env.key]], cw.S.queue_hold.get(env.key)
    r, ids, hold = run(go())
    assert ids == ["i1", "i2"] and hold and "não iniciou" in hold["reason"]     # nada perdido; ordem preservada; usuário decide


def test_fila_clique_repetido_na_mesma_tentativa_nao_duplica(env):
    async def go():
        c = HungClient()
        cw.S.clients[env.key] = c
        cw.S.queues[env.key] = [{"id": "a", "text": "A"}]
        r1 = body(await cw.api_queue_send(Req({"key": env.key, "id": "a"})))
        r2 = body(await cw.api_queue_send(Req({"key": env.key, "id": "a"})))
        await wait_state(r1["msg_id"], ("running",))
        await asyncio.sleep(0.2)
        n = len(c.queries)
        c._stop.set()
        await wait_state(r1["msg_id"], ("done", "failed"))
        return r1, r2, n
    r1, r2, n = run(go())
    assert r1["sent"] and r2["sent"] is None and n == 1


def test_orfa_recebida_sem_tarefa_e_fechada_com_erro(env):
    async def go():
        cw.RUNS.accept(env.key, "orf")
        rec = cw.RUNS.get("orf")
        rec["updated"] -= cw.SEND_ORPHAN_AFTER_S + 5
        n = cw._reap_orphan_runs()
        return n, cw.RUNS.get("orf")["state"], cw.RUNS.get("orf")["error"]
    n, st, err = run(go())
    assert n == 1 and st == "failed" and err == "orphan_pending"


def test_orfa_recente_ou_com_tarefa_viva_nao_e_tocada(env):
    async def go():
        cw.RUNS.accept(env.key, "novo")
        t = asyncio.ensure_future(asyncio.sleep(5))
        cw.SEND_TASKS["vivo"] = t
        cw.RUNS.accept(env.key, "vivo")
        cw.RUNS.get("vivo")["updated"] -= 999
        n = cw._reap_orphan_runs()
        t.cancel()
        return n
    assert run(go()) == 0


def test_diagnostico_leve_mostra_etapa_e_trava_sem_sondar_processo(env):
    async def hang(key):
        await asyncio.sleep(30)
    env.mp.setattr(cw, "_runtime_preflight", hang)
    env.mp.setattr(cw, "_process_alive", lambda k: (_ for _ in ()).throw(AssertionError("não pode sondar processo")))

    async def go():
        cw.S.clients[env.key] = QuickClient()
        await send(env, "um", "m1")
        await asyncio.sleep(0.15)
        r = body(await cw.api_send_state(Req(qs={"key": env.key})))
        await cw.api_run_cancel(Req({"key": env.key, "msg_id": "m1"}))
        return r
    r = run(go())
    assert r["lock_held"] and r["stage"]["stage"] == "preflight" and r["runs"][-1]["cancellable"]


def test_latencia_aba_livre_independe_de_abas_ocupadas_e_de_carga(env):
    """Medição: 6 abas ocupadas (execução longa) + 20 abas livres enviando ao mesmo tempo."""
    busy_keys = ["C:/proj-p12::b%d" % i for i in range(6)]
    free_keys = ["C:/proj-p12::f%d" % i for i in range(20)]
    for k in busy_keys + free_keys:
        env.mp.setitem(cw.S.paths, k, str(env.tmp))

    async def go():
        hs = []
        for i, k in enumerate(busy_keys):
            h = HungClient()
            hs.append(h)
            cw.S.clients[k] = h
            await send(env, "longa", "b%d" % i, key=k)
        for k in free_keys:
            cw.S.clients[k] = QuickClient()
        t0 = time.time()
        await asyncio.gather(*[send(env, "x", "f%d" % i, key=k) for i, k in enumerate(free_keys)])
        t_ack = time.time() - t0
        lat = []
        for i in range(len(free_keys)):
            await wait_state("f%d" % i, ("done", "failed"), 5)
            lat.append(time.time() - t0)
        for h in hs:
            h._stop.set()
        states = [cw.RUNS.get("f%d" % i)["state"] for i in range(len(free_keys))]
        return t_ack, max(lat), states
    t_ack, t_all, states = run(go())
    print("LATENCIA ack_20=%.3fs todas_concluidas=%.3fs" % (t_ack, t_all))
    assert set(states) == {"done"} and t_all < 3.0
    for k in busy_keys + free_keys:
        cw.S.clients.pop(k, None)
        cw.S.busy.pop(k, None)
