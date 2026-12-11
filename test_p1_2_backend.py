# -*- coding: utf-8 -*-
"""Órbita P1.2 — cancelamento confiável, execução travada, encerramento forçado, fila retida e atualizador.

Usa clientes falsos para o SDK, mas SUBPROCESSOS REAIS descartáveis como "processo do Claude Code" e seus filhos.
Rodar:  python -m pytest test_p1_2_backend.py -q
"""
import asyncio
import json
import subprocess
import sys
import textwrap
import time

import pytest

import claude_web as cw
from cw import exec_recovery as er
from cw import lifecycle as lc
from cw.nowindow import NOWIN
from cw.run_tracker import RunTracker
from claude_agent_sdk import AssistantMessage, TextBlock

SLEEP = "import time; time.sleep(180)"
TREE = textwrap.dedent("""
    import subprocess, sys, time
    c = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(180)"])
    print(c.pid, flush=True)
    time.sleep(180)
""")


def spawn(code):
    return subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, **NOWIN)


def dead(pid, t=6):
    end = time.time() + t
    while time.time() < end and er.pid_alive(pid):     # zumbi (morto, não colhido pelo pai) conta como morto
        time.sleep(0.05)
    return not er.pid_alive(pid)


class Req:
    """Requisição de um administrador com login (aparelho pareado/janela do app): id != 0, sem cabeçalhos especiais."""
    def __init__(self, body=None, qs=None, user=None, headers=None):
        import types as _t
        self._b = body or {}
        self.query_params = {"t": cw.TOKEN, **(qs or {})}
        self.cookies = {}
        self.headers = headers or {}
        self.state = _t.SimpleNamespace(user=user if user is not None else {"id": 5, "is_admin": True, "email": "a@x"})

    async def json(self):
        return self._b


def body(resp):
    return json.loads(resp.body)


class Proc:
    """Imita o processo do CLI (`returncode`/`pid`) por cima de um subprocesso real."""
    def __init__(self, popen=None):
        self.p = popen

    @property
    def returncode(self):
        return None if self.p is None else self.p.poll()

    @property
    def pid(self):
        return self.p.pid if self.p else 0


class HungClient(cw.ClaudeSDKClient):
    """receive_response() não termina sozinho. `interrupt_mode`: 'ok' (encerra), 'hang' (nunca responde)."""
    def __init__(self, popen=None, interrupt_mode="ok"):
        self.queries, self.interrupts, self.mode = [], 0, interrupt_mode
        self._stop = asyncio.Event()
        self._transport = type("T", (), {"_process": Proc(popen)})()

    async def query(self, text):
        self.queries.append(text)

    async def receive_response(self):
        yield AssistantMessage(content=[TextBlock(text="começando")], model="claude-sonnet-5-5")
        await self._stop.wait()

    async def interrupt(self):
        self.interrupts += 1
        if self.mode == "hang":
            await asyncio.Event().wait()
        self._stop.set()

    async def disconnect(self):
        self._stop.set()


@pytest.fixture
def env(monkeypatch, tmp_path):
    events = []
    k = "C:/proj-p12::s1"
    monkeypatch.setitem(cw.S.paths, k, str(tmp_path))
    monkeypatch.setattr(cw, "emit", lambda key, ev: events.append(dict(ev, key=key)))
    monkeypatch.setattr(cw, "broadcast", lambda ev: events.append(dict(ev)))
    for n, v in (("touch_session_meta", lambda k: None), ("flush_transcripts", lambda force=False: None),
                 ("_record_cost", lambda *a, **kw: None), ("_ensure_idle_listener", lambda k: None),
                 ("_build_fixed_context_prefix", lambda *a, **kw: ""),
                 ("claude_model_for_key", lambda k: "claude-sonnet-5-5"),
                 ("_session_cli", lambda: ("/fake/claude", "externo")),
                 ("_cli_version", lambda p, fresh=False: "2.1.337")):
        monkeypatch.setattr(cw, n, v)
    monkeypatch.setattr(cw, "_cancel_idle_listener", lambda k: asyncio.sleep(0))
    monkeypatch.setattr(cw, "RUNS", RunTracker())
    monkeypatch.setattr(cw, "CANCELS", er.CancelOps(interrupt_timeout=0.4, wait_grace=0.8))
    monkeypatch.setattr(cw, "OWN", er.Ownership())
    monkeypatch.setattr(cw, "EXEC_POLL_S", 0.1)
    monkeypatch.setattr(cw, "EXEC_DEAD_GRACE_S", 0.3)
    for d in (cw._EXEC, cw.RUN_DRIVES, cw.S.queue_hold):
        d.clear()
    cw.S.busy.pop(k, None)
    cw.S.queues.pop(k, None)
    cw.S.send_locks.pop(k, None)
    monkeypatch.setattr(cw, "save_queues", lambda q: None)
    e = type("E", (), dict(key=k, events=events, mp=monkeypatch, tmp=tmp_path))
    yield e
    cw.S.clients.pop(k, None)
    cw.S.busy.pop(k, None)
    cw.S.queues.pop(k, None)
    cw.S.queue_hold.pop(k, None)
    cw.BG.tasks.pop(k, None)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


async def start_run(e, client, msg_id="m1"):
    cw.S.clients[e.key] = client
    cw.RUNS.accept(e.key, msg_id)
    t = asyncio.ensure_future(cw.run_send("faça algo", e.key, extra_emit={"msg_id": msg_id}))
    for _ in range(100):
        await asyncio.sleep(0.02)
        if cw.S.busy.get(e.key) and cw.RUN_DRIVES.get(e.key):
            break
    return t


# ── cancelamento ─────────────────────────────────────────────────────────────────────────
def test_cancelamento_bem_sucedido_so_conclui_quando_a_execucao_termina(env):
    async def go():
        cli = HungClient(interrupt_mode="ok")
        t = await start_run(env, cli)
        r = body(await cw.api_exec_cancel(Req({"key": env.key})))
        assert r["created"] and r["cancel"]["state"] in (er.REQUESTED, er.INTERRUPTING, er.WAITING, er.CANCELLED)
        await asyncio.wait_for(t, 5)
        for _ in range(50):
            await asyncio.sleep(0.05)
            if cw.CANCELS.get(env.key)["state"] == er.CANCELLED:
                break
        assert cw.CANCELS.get(env.key)["state"] == er.CANCELLED
        assert not cw.S.busy[env.key] and cw.RUNS.get("m1")["state"] == "cancelled"
        assert cw.UPDATE_GATE.admitted == 0
    run(go())


def test_cancelamento_que_nunca_responde_nao_mente_e_oferece_encerramento_forcado(env):
    async def go():
        cli = HungClient(interrupt_mode="hang")
        t = await start_run(env, cli)
        for _ in range(3):                                        # cliques repetidos em Parar
            r = body(await cw.api_exec_cancel(Req({"key": env.key})))
        assert r["created"] is False and r["cancel"]["attempts"] == 3
        for _ in range(100):
            await asyncio.sleep(0.05)
            if cw.CANCELS.get(env.key)["state"] == er.FORCE_AVAILABLE:
                break
        assert cli.interrupts == 1                                # UMA operação, UM interrupt
        h = cw._exec_health(env.key, True)
        assert h["cancel"]["state"] == er.FORCE_AVAILABLE and h["cancel"]["force_available"]
        assert h["busy"] is True and cw.S.busy[env.key] is True   # solicitado NÃO é concluído: segue ocupada
        assert h["status"] == er.ST_STUCK and "force" in h["recommend"]
        t.cancel()
        await asyncio.gather(t, return_exceptions=True)
    run(go())


def test_parar_sem_nada_em_execucao_nao_cria_operacao(env):
    cw.S.clients[env.key] = HungClient()
    cw.S.busy[env.key] = False
    r = body(run(cw.api_exec_cancel(Req({"key": env.key}))))
    assert r["ok"] and r["cancel"] is None and cw.CANCELS.get(env.key) is None


def test_endpoint_legado_interrupt_usa_o_mesmo_fluxo(env):
    async def go():
        t = await start_run(env, HungClient(interrupt_mode="ok"))
        r = body(await cw.api_interrupt(Req({"key": env.key})))
        assert "cancel" in r and r["cancel"]["state"]
        await asyncio.wait_for(t, 5)
    run(go())


# ── processo morto sem evento final / busy incorreto ──────────────────────────────────────────
def test_processo_encerrado_sem_evento_final_nao_deixa_a_aba_presa(env):
    async def go():
        p = spawn(SLEEP)
        try:
            cli = HungClient(p)
            t = await start_run(env, cli)
            p.kill()
            p.wait(timeout=5)
            await asyncio.wait_for(t, 10)                         # antes do P1.2: esperava para sempre
            assert not cw.S.busy[env.key]
            assert cw.RUNS.get("m1")["state"] in ("failed", "unknown", "done")
            assert cw.UPDATE_GATE.admitted == 0 and not cw.S.send_locks[env.key].locked()
        finally:
            p.kill()
    run(go())


def test_busy_incorreto_com_processo_morto_e_liberado_pelo_monitor_com_fila_retida(env):
    async def go():
        env.mp.setattr(cw, "EXEC_STALE_RELEASE_S", 0)
        p = spawn("pass")
        p.wait(timeout=10)
        cw.S.clients[env.key] = HungClient(p)
        cw.S.busy[env.key] = True
        cw.RUNS.accept(env.key, "m9")
        cw.S.queues[env.key] = [{"id": "q1", "text": "segunda tarefa"}]
        await cw._exec_monitor_once()
        assert not cw.S.busy[env.key]
        assert cw.RUNS.get("m9")["state"] == "unknown"           # nunca presumir "concluída"
        assert env.key in cw.S.queue_hold                        # não executa a fila sozinho
        r = await cw.api_queue_send(Req({"key": env.key}))
        assert r.status_code == 409 and body(r)["held"] is True
        assert cw.S.queues[env.key][0]["text"] == "segunda tarefa"   # preservada, sem duplicar
    run(go())


def test_fila_retida_editar_continuar_e_descartar(env):
    async def go():
        cw.S.paths[env.key] = str(env.tmp)
        cw.S.queues[env.key] = [{"id": "a", "text": "um"}, {"id": "b", "text": "dois"}]
        cw._hold_queue(env.key, "teste")
        e = body(await cw.api_queue_edit(Req({"key": env.key, "id": "b", "text": "dois (revisado)"})))
        assert [x["text"] for x in e["queue"]] == ["um", "dois (revisado)"]
        assert (await cw.api_queue_edit(Req({"key": env.key, "id": "zzz", "text": "x"}))).status_code == 404
        r = body(await cw.api_queue_hold_release(Req({"key": env.key, "action": "continue"})))
        assert env.key not in cw.S.queue_hold and len(r["queue"]) == 2
        cw._hold_queue(env.key, "teste")
        r = body(await cw.api_queue_hold_release(Req({"key": env.key, "action": "discard"})))
        assert r["queue"] == [] and env.key not in cw.S.queue_hold
    run(go())


# ── execução longa legítima ────────────────────────────────────────────────────────────────────
def test_execucao_longa_com_processo_filho_nao_e_travada_nem_encerrada(env):
    async def go():
        env.mp.setattr(cw, "EXEC_STALE_RELEASE_S", 0)
        p = spawn(TREE)
        child = int(p.stdout.readline())
        try:
            cw.S.clients[env.key] = HungClient(p)
            cw.S.busy[env.key] = True
            cw._EXEC[env.key] = {"started": time.time() - 7200, "last_event": "ToolResult", "ts": time.time() - 7000}
            h = cw._exec_health(env.key)
            assert h["status"] == er.ST_LONG and h["process"]["children_alive"] >= 1
            assert h["duration_s"] > 7000 and h["idle_s"] > 6900
            await cw._exec_monitor_once()                          # o monitor NUNCA mata nada
            assert cw.S.busy[env.key] and lc.pid_alive(p.pid) and lc.pid_alive(child)
        finally:
            p.kill()
            lc.kill_pids([child], force=True)
    run(go())


# ── encerramento forçado ──────────────────────────────────────────────────────────────────────
def test_encerramento_forcado_real_preserva_historico_libera_a_aba_e_isola_outros_projetos(env):
    async def go():
        mine = spawn(TREE)
        my_child = int(mine.stdout.readline())
        other = spawn(TREE)                                         # OUTRA aba (outro projeto)
        other_child = int(other.stdout.readline())
        dev_server = spawn(SLEEP)                                   # servidor de desenvolvimento/banco compartilhado
        other_key = "C:/outro-projeto::s2"
        cw.S.paths[other_key] = str(env.tmp)
        cw.S.clients[other_key] = HungClient(other)
        try:
            cw.S.transcripts.setdefault(env.key, []).append({"type": "user", "text": "histórico a preservar"})
            cw.S.queues[env.key] = [{"id": "q1", "text": "pendente"}]
            cli = HungClient(mine, interrupt_mode="hang")
            t = await start_run(env, cli)
            await cw._exec_monitor_once()                           # registra a posse (como no app em execução)
            await cw.api_exec_cancel(Req({"key": env.key}))
            for _ in range(100):
                await asyncio.sleep(0.05)
                if cw.CANCELS.get(env.key)["state"] == er.FORCE_AVAILABLE:
                    break
            # sem confirmação: recusa
            assert (await cw.api_exec_force(Req({"key": env.key}))).status_code == 400
            r = await cw.api_exec_force(Req({"key": env.key, "confirm": True}))
            res = body(r)
            assert res["ok"] and res["verified"] and res["released"]
            assert dead(mine.pid) and dead(my_child)
            # nada de fora foi tocado
            for pid in (other.pid, other_child, dev_server.pid):
                assert lc.pid_alive(pid)
            await asyncio.wait_for(t, 5)
            assert not cw.S.busy[env.key] and isinstance(cw.S.clients[env.key], cw.SuspendedClaude)
            assert cw.RUNS.get("m1")["state"] in ("unknown", "failed", "cancelled")
            assert cw.UPDATE_GATE.admitted == 0 and not cw.S.send_locks[env.key].locked()
            assert cw.S.transcripts[env.key][0]["text"] == "histórico a preservar"       # histórico preservado
            assert cw.S.queues[env.key][0]["text"] == "pendente" and env.key in cw.S.queue_hold
            assert cw.CANCELS.get(env.key)["state"] == er.UNKNOWN
            assert any("NÃO desfaz" in (ev.get("text") or "") for ev in env.events)
            assert lc.pid_alive(other.pid)
            assert cw._exec_health(other_key)["process"]["alive"] is True
        finally:
            for p in (mine, other, dev_server):
                p.kill()
            lc.kill_pids([my_child, other_child], force=True)
            cw.S.clients.pop(other_key, None)
            cw.S.paths.pop(other_key, None)
    run(go())


def test_encerramento_forcado_exige_confirmacao_e_sessao_claude(env):
    cw.S.clients[env.key] = HungClient()
    assert run(cw.api_exec_force(Req({"key": env.key}))).status_code == 400
    assert run(cw.api_exec_force(Req({"key": "nao-existe", "confirm": True}))).status_code == 404


def test_orfao_de_segundo_plano_e_encerrado_junto_com_a_execucao(env):
    async def go():
        mine = spawn(TREE)
        orphan = int(mine.stdout.readline())
        try:
            cw.S.clients[env.key] = HungClient(mine)
            cw.S.busy[env.key] = True
            await cw._exec_monitor_once()                           # registra pai + filho
            mine.kill()
            mine.wait(timeout=5)                                    # o CLI morre; o Bash em 2º plano sobrevive
            assert lc.pid_alive(orphan)
            h = cw._exec_health(env.key, True)
            assert h["process"]["orphans"] >= 1 and any(o["pid"] == orphan for o in h["force"]["owned"])
            res = await cw._do_force(env.key)
            assert res["verified"] and dead(orphan)
        finally:
            mine.kill()
            lc.kill_pids([orphan], force=True)
    run(go())


# ── tarefas em segundo plano ──────────────────────────────────────────────────────────────────
class _M:
    def __init__(self, sub, data):
        self.subtype, self.data = sub, data


def test_tarefas_em_segundo_plano_de_processo_inexistente_viram_orfas(env):
    async def go():
        cw.BG.handle_system(env.key, _M("task_started", {"task_id": "t1", "description": "pytest -x", "task_type": "local_bash"}))
        cw.BG.handle_system(env.key, _M("task_started", {"task_id": "t2", "description": "npm run dev", "task_type": "local_bash"}))
        cw.BG.handle_system(env.key, _M("task_notification", {"task_id": "t2", "status": "completed", "summary": "exit code 0"}))
        cw.S.clients[env.key] = cw.SuspendedClaude("forced")
        await cw._exec_monitor_once()
        st = {t["id"]: t for t in cw.BG.public_list(env.key)}
        assert st["t1"]["status"] == "lost" and st["t1"]["orphan"] is True      # não fica "rodando" para sempre
        assert st["t2"]["status"] == "completed"
        assert st["t1"]["updated"] and st["t1"]["started"]
        assert body(await cw.api_bg_task_dismiss(Req({"key": env.key, "id": "t1"})))["ok"]
        assert (await cw.api_bg_task_dismiss(Req({"key": env.key, "id": "t1"}))).status_code == 404
    run(go())


def test_reconcile_nao_mexe_quando_o_estado_do_processo_e_desconhecido(env):
    cw.BG.handle_system(env.key, _M("task_started", {"task_id": "t1", "description": "x", "task_type": "local_bash"}))
    assert cw.BG.reconcile(env.key, None) == [] and cw.BG.reconcile(env.key, True) == []
    assert cw.BG.get(env.key, "t1")["status"] == "running"


# ── atualização remota (UpdateGate) ──────────────────────────────────────────────────────────
def test_atualizador_distingue_ativa_travada_morta_e_desconhecida(env):
    # sem execuções: ociosa
    base = cw._ru_activity()
    # 1) ativa (processo vivo): bloqueia
    p = spawn(SLEEP)
    try:
        cw.S.clients[env.key] = HungClient(p)
        cw.S.busy[env.key] = True
        cw._EXEC[env.key] = {"started": time.time(), "ts": time.time(), "last_event": "x"}
        a = cw._ru_activity()
        assert a["known"] and not a["idle"] and a["busy_tabs"] == 1
        # 2) travada (cancelamento sem resposta): bloqueia e explica
        cw.S.clients[env.key] = HungClient()                      # vivo, sem processo filho, sem atividade há >1h
        cw._EXEC[env.key]["ts"] = time.time() - 4000
        a = cw._ru_activity()
        assert not a["idle"] and any("travada" in r for r in a["reasons"])
    finally:
        p.kill()
    # 3) processo comprovadamente inexistente: NÃO segura o atualizador
    cw.S.clients[env.key] = cw.SuspendedClaude("forced")
    a = cw._ru_activity()
    assert a["busy_tabs"] == 0
    # 4) estado desconhecido (cliente ausente): nunca ignorado
    cw.S.clients.pop(env.key, None)
    a = cw._ru_activity()
    assert a["known"] is False and not a["idle"]
    # 5) ociosa de verdade
    cw.S.busy[env.key] = False
    assert cw._ru_activity()["idle"] == base["idle"]


def test_porta_de_atualizacao_nao_foi_enfraquecida(env):
    ok, snap = cw.UPDATE_GATE.try_freeze(lambda: {"known": False, "idle": False, "reasons": ["x"]}, force=True)
    assert not ok                                                  # desconhecido nunca congela, nem com force
    cw.UPDATE_GATE.unfreeze()


# ── recuperar sessão / diagnóstico ─────────────────────────────────────────────────────────────
def test_recuperar_sessao_oferece_acoes_e_recupera_estado_de_processo_morto(env):
    async def go():
        p = spawn("pass")
        p.wait(timeout=10)
        cw.S.clients[env.key] = HungClient(p)
        cw.S.busy[env.key] = True
        cw.RUNS.accept(env.key, "m5")
        cw.S.queues[env.key] = [{"id": "q", "text": "pendente"}]
        r = body(await cw.api_session_recover(Req({"key": env.key})))
        ids = {o["id"] for o in r["options"]}
        assert {"recheck", "cancel", "recover_state", "reconnect", "draft"} <= ids
        assert r["health"]["status"] == er.ST_DEAD
        assert (await cw.api_session_recover(Req({"key": env.key, "action": "recover_state"}))).status_code == 400
        out = body(await cw.api_session_recover(Req({"key": env.key, "action": "recover_state", "confirm": True})))
        assert out["ok"] and not cw.S.busy[env.key]
        assert cw.RUNS.get("m5")["state"] == "unknown"             # resultado desconhecido: NÃO reexecutado
        assert env.key in cw.S.queue_hold and cw.S.queues[env.key][0]["text"] == "pendente"
    run(go())


def test_recover_state_recusa_processo_vivo(env):
    async def go():
        p = spawn(SLEEP)
        try:
            cw.S.clients[env.key] = HungClient(p)
            cw.S.busy[env.key] = True
            r = await cw.api_session_recover(Req({"key": env.key, "action": "recover_state", "confirm": True}))
            assert r.status_code == 409 and cw.S.busy[env.key]
        finally:
            p.kill()
    run(go())


def test_diagnostico_inclui_execucao_e_nao_vaza_conteudo(env):
    cw.S.clients[env.key] = HungClient()
    cw.S.busy[env.key] = True
    cw._EXEC[env.key] = {"started": time.time() - 29000, "ts": time.time() - 28000, "last_event": "AssistantMessage", "reconnects": 2}
    cw.S.transcripts.setdefault(env.key, []).append({"type": "user", "text": "SEGREDO-DO-CLIENTE sk-ant-api03-ABCDEFGHIJKLMNOP"})
    op, _ = cw.CANCELS.request(env.key)
    txt = cw._session_diag_text(env.key)
    assert "duracao: 8h" in txt and "reconexoes_sse: 2" in txt and "cancelamento:" in txt and "tentativas=1" in txt
    assert "SEGREDO-DO-CLIENTE" not in txt and "sk-ant" not in txt
