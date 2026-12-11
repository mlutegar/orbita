# -*- coding: utf-8 -*-
"""Órbita P1.2.1 — revisão de segurança do encerramento forçado, diário persistente, corridas, provedores e atualizador.

Processos REAIS descartáveis (nenhum teste encerra processo que não criou). Rodar: python -m pytest test_p1_2_1.py -q
"""
import asyncio
import json
import os
import subprocess
import sys
import textwrap
import time

import pytest

import claude_web as cw
from cw import exec_journal as ej
from cw import exec_recovery as er
from cw import lifecycle as lc
from cw.nowindow import NOWIN
from test_p1_2_backend import (HungClient, Req, SLEEP, TREE, _M, body, dead, env, run, spawn, start_run)  # noqa: F401

ROOT = os.path.dirname(os.path.abspath(__file__))
LISTEN_TREE = textwrap.dedent("""
    import subprocess, sys, time
    code = "import socket,time;s=socket.socket();s.bind(('127.0.0.1',0));s.listen();print(s.getsockname()[1],flush=True);time.sleep(180)"
    c = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    print(c.pid, c.stdout.readline().strip(), flush=True)
    time.sleep(180)
""")


@pytest.fixture
def procs():
    made = []
    yield made
    for p in made:
        try:
            p.kill()
        except Exception:
            pass


# ═══ 1. Segurança do encerramento: identidade verificada no próprio ato ══════════════════════════════════
def test_kill_verified_recusa_token_errado_e_processo_continua_vivo(procs):
    p = spawn(SLEEP)
    procs.append(p)
    tok = er.proc_start_token(p.pid)
    assert tok
    assert er.kill_verified(p.pid, tok + "9") is False             # "PID reutilizado": identidade diferente
    assert er.kill_verified(p.pid, "") is False and er.kill_verified(0, tok) is False
    assert lc.pid_alive(p.pid)                                      # nada foi tocado
    assert er.kill_verified(p.pid, tok) is True
    assert dead(p.pid)


def test_kill_verified_processo_inexistente_nao_atinge_ninguem():
    assert er.kill_verified(2 ** 22 + 12345, "123") in (True, False)   # não existe: nunca levanta
    assert er.proc_start_token(2 ** 22 + 12345) is None


def test_autoteste_da_plataforma_real_passa():
    cap = er.force_capability(refresh=True)
    assert cap["ok"], cap                                           # em CI: Windows, Linux, macOS arm64 e Intel


def test_pai_reutilizado_com_horario_de_inicio_incoerente_nao_forma_cadeia():
    """Tabela falsa: o "filho" (pid 30) é MAIS VELHO que o "pai" (pid 20) -> o PID do pai foi reutilizado -> não é dela."""
    table = {20: 10, 30: 20, 10: 1}
    toks = {10: "100", 20: "500", 30: "200"}
    own = er.Ownership(table_fn=lambda: table, token_fn=lambda pid: toks.get(pid), alive_fn=lambda pid: pid in toks,
                       listen_fn=lambda: {})
    assert own._tree(10, "100", table) == [] or 30 not in own._tree(10, "100", table)
    toks[30] = "600"
    assert 30 in own._tree(10, "100", table)


def test_servico_em_escuta_dentro_da_arvore_e_preservado(procs):
    parent = spawn(LISTEN_TREE)
    procs.append(parent)
    child_pid, port = parent.stdout.readline().split()
    child_pid = int(child_pid)
    own = er.Ownership()
    own.record("tab", parent.pid)
    plan = own.plan("tab", parent.pid)
    assert child_pid not in {o["pid"] for o in plan["owned"]}
    assert any(x["pid"] == child_pid and "serviço em escuta" in x["reason"] for x in plan["preserved"])
    res = own.force_kill("tab", parent.pid)
    assert dead(parent.pid)                                         # a raiz da execução foi encerrada...
    assert lc.pid_alive(child_pid)                                  # ...o servidor (banco/dev server) NÃO
    lc.kill_pids([child_pid], force=True)


def test_sem_saber_quem_escuta_so_a_raiz_pode_ser_encerrada(procs):
    parent = spawn(TREE)
    procs.append(parent)
    kid = int(parent.stdout.readline())

    def boom():
        raise OSError("sem netstat")
    own = er.Ownership(listen_fn=boom)
    own.record("tab", parent.pid)
    plan = own.plan("tab", parent.pid)
    assert [o["pid"] for o in plan["owned"]] == [parent.pid]
    assert any("verificar" in u["reason"] for u in plan["unproven"])
    own.force_kill("tab", parent.pid)
    assert dead(parent.pid) and lc.pid_alive(kid)
    lc.kill_pids([kid], force=True)


def test_processo_registrado_por_outra_aba_nunca_e_encerrado(procs):
    shared = spawn(SLEEP)
    procs.append(shared)
    own = er.Ownership()
    own.record("tab-B", shared.pid)                                 # a aba B é dona deste processo
    mine = spawn(TREE)
    procs.append(mine)
    int(mine.stdout.readline())
    own.record("tab-A", mine.pid)
    own._reg["tab-A"][shared.pid] = own._reg["tab-B"][shared.pid]   # defeito hipotético: registro duplicado
    plan = own.plan("tab-A", mine.pid)
    assert shared.pid not in {o["pid"] for o in plan["owned"]}
    assert any(u["pid"] == shared.pid and "outra aba" in u["reason"] for u in plan["unproven"])
    own.force_kill("tab-A", mine.pid)
    assert lc.pid_alive(shared.pid)


def test_force_kill_so_orfaos_nao_derruba_a_raiz(procs):
    parent = spawn(TREE)
    procs.append(parent)
    kid = int(parent.stdout.readline())
    own = er.Ownership()
    own.record("tab", parent.pid)
    res = own.force_kill("tab", parent.pid, exclude_root=True)
    assert lc.pid_alive(parent.pid) and kid in res["killed"] and dead(kid)


# ═══ 2. Portões de permissão ══════════════════════════════════════════════════════════════════════
def _force(req):
    return run(cw.api_exec_force(req))


def test_telegram_e_clientes_internos_nao_podem_forcar(env):
    cw.S.clients[env.key] = HungClient()
    r = _force(Req({"key": env.key, "confirm": True}, headers={"x-orbita-internal": "agent"}))
    assert r.status_code == 403 and body(r)["code"] == "internal_client"
    r = run(cw.api_exec_kill_orphan(Req({"key": env.key, "pid": 1, "confirm": True}, headers={"x-orbita-internal": "agent"})))
    assert r.status_code == 403


def test_usuario_nao_administrador_nao_pode_forcar(env):
    cw.S.clients[env.key] = HungClient()
    r = _force(Req({"key": env.key, "confirm": True}, user={"id": 7, "is_admin": False}))
    assert r.status_code == 403 and body(r)["code"] == "admin_only"
    assert _force(Req({"key": env.key, "confirm": True}, user={})).status_code == 403


def test_origem_diferente_e_recusada(env):
    cw.S.clients[env.key] = HungClient()
    r = _force(Req({"key": env.key, "confirm": True}, headers={"origin": "http://evil.example", "host": "127.0.0.1:8765"}))
    assert r.status_code == 403 and body(r)["code"] == "bad_origin"


def test_token_legado_remoto_nao_forca_mas_no_proprio_computador_sim(env):
    cw.S.clients[env.key] = HungClient()
    legacy = {"id": 0, "is_admin": True, "email": "local"}
    env.mp.setattr(cw, "_strict_local", lambda request: False)
    r = _force(Req({"key": env.key, "confirm": True}, user=legacy))
    assert r.status_code == 403 and body(r)["code"] == "device_not_authorized"
    env.mp.setattr(cw, "_strict_local", lambda request: True)
    r = _force(Req({"key": env.key, "confirm": True}, user=legacy))
    assert r.status_code != 403                                      # passou pelo portão (decide o resto)


def test_forcar_sem_confirmacao_e_com_plataforma_sem_suporte(env):
    cw.S.clients[env.key] = HungClient()
    assert _force(Req({"key": env.key})).status_code == 400
    env.mp.setattr(er, "force_capability", lambda refresh=False: {"ok": False, "reason": "teste", "platform": "x"})
    r = _force(Req({"key": env.key, "confirm": True}))
    assert r.status_code == 409 and body(r)["code"] == "platform_unsupported"
    h = cw._exec_health(env.key, True)
    assert h["force"]["supported"] is False and h["force"]["allowed"] is False and "indisponível" in h["force"]["reason"]


def test_recuperar_force_tambem_passa_pelo_portao(env):
    cw.S.clients[env.key] = HungClient()
    cw.S.busy[env.key] = True
    r = run(cw.api_session_recover(Req({"key": env.key, "action": "force", "confirm": True}, headers={"x-orbita-internal": "agent"})))
    assert r.status_code == 403 and cw.S.busy[env.key]


def test_encerrar_orfao_so_com_posse_comprovada(env, procs):
    async def go():
        mine = spawn(TREE)
        procs.append(mine)
        kid = int(mine.stdout.readline())
        stranger = spawn(SLEEP)
        procs.append(stranger)
        cw.S.clients[env.key] = HungClient(mine)
        cw.S.busy[env.key] = True
        await cw._exec_monitor_once()
        r = await cw.api_exec_kill_orphan(Req({"key": env.key, "pid": stranger.pid, "confirm": True}))
        assert r.status_code == 409 and body(r)["code"] == "ownership_not_proven" and lc.pid_alive(stranger.pid)
        r = await cw.api_exec_kill_orphan(Req({"key": env.key, "pid": mine.pid, "confirm": True}))   # a raiz não é "órfão"
        assert r.status_code == 409 and lc.pid_alive(mine.pid)
        assert (await cw.api_exec_kill_orphan(Req({"key": env.key, "pid": kid}))).status_code == 400   # sem confirmação
        r = await cw.api_exec_kill_orphan(Req({"key": env.key, "pid": kid, "confirm": True}))
        assert r.status_code == 200 and dead(kid) and lc.pid_alive(mine.pid)
    run(go())


# ═══ 3. Provedores ════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize("prov", ["codex", "antigravity"])
def test_encerramento_forcado_e_recuperacao_de_estado_so_existem_para_claude(env, prov):
    env.mp.setattr(cw, "provider_for_key", lambda k: prov)
    cw.S.busy[env.key] = True
    h = cw._exec_health(env.key, True)
    assert h["force"]["supported"] is False and h["force"]["allowed"] is False and "force" not in h["recommend"]
    assert _force(Req({"key": env.key, "confirm": True})).status_code == 409
    r = body(run(cw.api_session_recover(Req({"key": env.key}))))
    ids = {o["id"] for o in r["options"]}
    assert "force" not in ids and "recover_state" not in ids
    assert ("cancel" in ids) == (prov == "codex")                    # nada de botão que não funciona
    rr = run(cw.api_session_recover(Req({"key": env.key, "action": "recover_state", "confirm": True})))
    assert rr.status_code == 409


def test_cancelar_antigravity_e_recusado_sem_liberar_a_aba(env):
    env.mp.setattr(cw, "provider_for_key", lambda k: "antigravity")
    cw.S.busy[env.key] = True
    r = run(cw.api_exec_cancel(Req({"key": env.key})))
    assert r.status_code == 409 and body(r)["code"] == "unsupported_provider" and cw.S.busy[env.key]
    assert cw.CANCELS.get(env.key) is None


def test_cancelar_codex_sem_resposta_nao_libera_a_aba_nem_oferece_forcar(env):
    async def go():
        env.mp.setattr(cw, "provider_for_key", lambda k: "codex")

        class Turn:
            async def interrupt(self):
                await asyncio.Event().wait()
        cw.S.codex_turns[env.key] = Turn()
        cw.S.clients[env.key] = object()
        cw.S.busy[env.key] = True
        try:
            await cw.api_exec_cancel(Req({"key": env.key}))
            for _ in range(100):
                await asyncio.sleep(0.05)
                if cw.CANCELS.get(env.key)["state"] == er.FORCE_AVAILABLE:
                    break
            h = cw._exec_health(env.key, True)
            assert cw.S.busy[env.key] is True                        # nunca liberada por suposição
            assert h["cancel"]["force_available"] is False           # e sem botão de forçar que não funciona
        finally:
            cw.S.codex_turns.pop(env.key, None)
    run(go())


# ═══ 4. Corridas: conclusão natural x cancelamento x encerramento forçado x nova mensagem ═══════════════
def test_corrida_conclusao_natural_x_forcar_nao_derruba_a_sessao_ociosa(env, procs):
    async def go():
        p = spawn(TREE)
        procs.append(p)
        kid = int(p.stdout.readline())
        cli = HungClient(p)
        t = await start_run(env, cli)
        await cw._exec_monitor_once()
        cli._stop.set()                                              # a execução termina sozinha...
        await asyncio.wait_for(t, 5)
        res = await cw._do_force(env.key)                            # ...e o clique em "forçar" chega tarde
        assert res["ok"] and res.get("noop") is True
        assert lc.pid_alive(p.pid) and lc.pid_alive(kid)             # o Claude da aba ociosa NÃO foi encerrado
        assert not isinstance(cw.S.clients[env.key], cw.SuspendedClaude)
        lc.kill_pids([kid], force=True)
    run(go())


def test_corrida_dois_cliques_em_forcar_so_uma_operacao(env, procs):
    async def go():
        p = spawn(TREE)
        procs.append(p)
        kid = int(p.stdout.readline())
        t = await start_run(env, HungClient(p, interrupt_mode="hang"))
        await cw._exec_monitor_once()
        a, b = await asyncio.gather(cw._do_force(env.key), cw._do_force(env.key))
        done = [x for x in (a, b) if not x.get("in_progress")]
        busy_ = [x for x in (a, b) if x.get("in_progress")]
        assert len(done) == 1 and len(busy_) == 1 and done[0]["ok"]
        await asyncio.wait_for(t, 5)
        assert dead(p.pid)
        lc.kill_pids([kid], force=True)
    run(go())


def test_corrida_nova_mensagem_durante_o_cancelamento_nao_duplica(env):
    async def go():
        cli = HungClient(interrupt_mode="ok")
        t1 = await start_run(env, cli, "m1")
        await cw.api_exec_cancel(Req({"key": env.key}))
        cw.RUNS.accept(env.key, "m2")
        t2 = asyncio.ensure_future(cw.run_send("segunda", env.key, extra_emit={"msg_id": "m2"}))   # espera o lock
        await asyncio.wait_for(asyncio.gather(t1, t2), 10)
        assert cli.queries == ["faça algo", "segunda"]               # cada mensagem executou UMA vez
        assert cw.RUNS.get("m1")["state"] == "cancelled" and cw.RUNS.get("m2")["state"] == "done"
        assert not cw.S.busy[env.key] and cw.UPDATE_GATE.admitted == 0
    run(go())


def test_depois_de_forcar_uma_nova_mensagem_retoma_a_sessao_sem_reexecutar_nada(env, procs):
    async def go():
        p = spawn(TREE)
        procs.append(p)
        kid = int(p.stdout.readline())
        old = HungClient(p, interrupt_mode="hang")
        t = await start_run(env, old)
        await cw._exec_monitor_once()
        cw.S.queues[env.key] = [{"id": "q1", "text": "fila pendente"}]
        res = await cw._do_force(env.key)
        await asyncio.wait_for(t, 5)
        assert res["ok"] and env.key in cw.S.queue_hold
        fresh = HungClient()
        fresh._stop.set()

        async def fake_reconnect(key):
            cw.S.clients[key] = fresh
            return fresh
        env.mp.setattr(cw, "_reconnect_client", fake_reconnect)
        cw.RUNS.accept(env.key, "m9")
        await cw.run_send("nova mensagem do usuário", env.key, extra_emit={"msg_id": "m9"})
        assert fresh.queries == ["nova mensagem do usuário"]         # só o que o usuário mandou agora
        assert old.queries == ["faça algo"]                          # a execução antiga NÃO foi repetida
        assert cw.S.queues[env.key][0]["text"] == "fila pendente"    # fila preservada, sem duplicar, ainda retida
        assert env.key in cw.S.queue_hold
        r = await cw.api_queue_send(Req({"key": env.key}))
        assert r.status_code == 409
        lc.kill_pids([kid], force=True)
    run(go())


def test_corrida_cancelar_execucao_que_termina_na_hora_fica_consistente(env):
    async def go():
        cli = HungClient(interrupt_mode="ok")
        t = await start_run(env, cli)
        cli._stop.set()
        await cw.api_exec_cancel(Req({"key": env.key}))
        await asyncio.wait_for(t, 5)
        for _ in range(60):
            await asyncio.sleep(0.05)
            op = cw.CANCELS.get(env.key)
            if op is None or op["state"] in er.CANCEL_TERMINAL:
                break
        op = cw.CANCELS.get(env.key)
        assert op is None or op["state"] in er.CANCEL_TERMINAL
        assert not cw.S.busy[env.key] and cw.UPDATE_GATE.admitted == 0
        assert cw.RUNS.get("m1")["state"] in ("done", "cancelled")
    run(go())


# ═══ 5. Diário persistente ═══════════════════════════════════════════════════════════════════════
def J(tmp_path, **kw):
    return ej.Journal(str(tmp_path / "j"), **kw)


def test_diario_so_grava_campos_permitidos_e_sem_segredos(tmp_path):
    j = J(tmp_path)
    assert j.record("run_start", run="r1", sess="s1", kh="abc", prov="claude", model="claude-sonnet-5-5",
                    prompt="SEGREDO DO CLIENTE", env={"API": "x"}, output="saida privada", token="sk-ant-api03-ABCDEFGHIJKLMNOP",
                    reason="falha com Bearer sk-ant-api03-ABCDEFGHIJKLMNOP em C:\\Users\\ana\\proj")
    raw = open(j.path, encoding="utf-8").read()
    for s in ("SEGREDO DO CLIENTE", "saida privada", "sk-ant", "\\ana\\", "env", "prompt"):
        assert s not in raw
    assert not j.record("evento_inventado", run="r1")
    assert json.loads(raw.splitlines()[0])["ev"] == "run_start"


def test_diario_sobrevive_a_reinicio_e_nao_presume_sucesso(tmp_path):
    j = J(tmp_path)
    j.record("run_start", run="r1", sess="s1", kh="k1", prov="claude", proj="meu-app")
    j.heartbeat("k1", force=True, run="r1", kh="k1", tool="Bash", last_event="ToolUse", bg_running=2)
    j.record("run_start", run="r2", sess="s2", kh="k2", prov="claude")
    j.record("run_end", run="r2", kh="k2", outcome="done")
    # "reinício": outra instância sobre o mesmo diretório
    j2 = J(tmp_path)
    open_runs = j2.open_runs()
    assert [r["run"] for r in open_runs] == ["r1"]
    assert j2.recover_after_restart()[0]["run"] == "r1"
    inc = j2.incidents()
    assert len(inc) == 1 and inc[0]["outcome"] == "unknown_after_restart" and "unknown_after_restart" in inc[0]["kinds"]
    assert inc[0]["tool"] == "Bash" and inc[0]["last_event"] == "ToolUse"     # o último estado conhecido foi preservado
    assert not any(e.get("outcome") == "done" and e.get("run") == "r1" for e in j2.read_all())
    assert j2.recover_after_restart() == []                                    # idempotente: não fecha duas vezes


def test_diario_com_processo_real_morto_no_meio_da_escrita(tmp_path):
    d = str(tmp_path / "j")
    code = ("import sys,os;sys.path.insert(0,sys.argv[1]);from cw.exec_journal import Journal;j=Journal(sys.argv[2]);"
            "j.record('run_start',run='rX',sess='s',kh='kz',prov='claude');"
            "open(j.path,'ab').write(b'{\"ts\": 1, \"ev\": \"hb\", \"run\"');"      # linha parcial: queda no meio
            "os._exit(1)")
    subprocess.run([sys.executable, "-c", code, ROOT, d], check=False, **NOWIN)
    j = ej.Journal(d)
    assert [r["run"] for r in j.open_runs()] == ["rX"]
    assert j.record("run_end", run="rX", outcome="unknown")                    # a linha parcial é isolada, não contamina a nova
    evs = j.read_all()
    assert [e["ev"] for e in evs] == ["run_start", "run_end"] and j.corrupt_lines == 1


def test_diario_arquivo_ilegivel_vai_para_quarentena_e_recomeca(tmp_path):
    j = J(tmp_path)
    os.makedirs(j.dir, exist_ok=True)
    open(j.path, "wb").write(b"\x00\xff\xfe lixo binario \x00" * 50)
    assert j.read_all() == []
    assert os.path.exists(j.path + ".corrupt") and not os.path.exists(j.path)
    assert j.record("run_start", run="r1") and len(j.read_all()) == 1


def test_diario_retencao_limitada_por_tamanho_e_por_idade(tmp_path):
    clk = [1_000_000.0]
    j = J(tmp_path, clock=lambda: clk[0], max_bytes=4000, retention_days=2)
    for i in range(400):
        j.record("run_start", run="r%d" % i, sess="s", kh="k")
        clk[0] += 1
    files = [f for f in os.listdir(j.dir) if f.startswith(ej.FILE)]
    assert len(files) <= ej.KEEP_FILES
    assert sum(os.path.getsize(os.path.join(j.dir, f)) for f in files) < 4000 * (ej.KEEP_FILES + 1)
    clk[0] += 3 * 86400                                                         # 3 dias depois, tudo está fora da retenção
    assert j.read_all() == []


def test_lista_de_incidentes_e_limitada_e_cobre_os_tipos_pedidos(tmp_path):
    j = J(tmp_path)
    j.record("run_start", run="a", kh="k1", sess="s1", prov="claude", proj="app")
    j.record("cancel_state", run="a", kh="k1", state="force_available")
    j.record("stuck", run="a", kh="k1", reason="sem atividade")
    j.record("force", run="a", kh="k1", killed=2, survivors=0)
    j.record("recovered", run="a", kh="k1")
    j.record("run_end", run="a", kh="k1", outcome="unknown", duration=29000)
    j.record("run_start", run="b", kh="k2", prov="codex")
    j.record("run_end", run="b", kh="k2", outcome="done")                       # execução normal: NÃO é incidente
    j.record("run_start", run="c", kh="k3")
    j.record("run_end", run="c", kh="k3", outcome="failed", reason="timeout")
    inc = {i["run"]: i for i in j.incidents()}
    assert set(inc) == {"a", "c"}
    assert {"cancel_unanswered", "stuck", "force", "recovered", "unknown"} <= set(inc["a"]["kinds"])
    assert "failed" in inc["c"]["kinds"]
    assert len(j.incidents(limit=1)) == 1


def test_diagnostico_copiavel_nao_expoe_pasta_nem_conteudo(tmp_path):
    j = J(tmp_path)
    j.record("run_start", run="a", kh="k1", sess="s1", prov="claude", proj="cliente-acme", model="claude-sonnet-5-5")
    j.record("run_end", run="a", kh="k1", outcome="unknown", reason="falha token=abc123secret")
    txt = j.diagnostic_text()
    assert "cliente-acme" not in txt and "abc123secret" not in txt and "Bearer" not in txt
    assert "a" in txt and "unknown" in txt and "sem prompts" in txt


def test_reinicio_mantem_a_fila_retida_e_nao_reexecuta(env, tmp_path):
    jr = ej.Journal(str(tmp_path / "jj"))
    env.mp.setattr(cw, "JOURNAL", jr)
    kh = ej.key_hash(env.key)
    jr.record("run_start", run="rZ", sess="s1", kh=kh, prov="claude")
    cw.S.queues[env.key] = [{"id": "q1", "text": "pendente 1"}, {"id": "q2", "text": "pendente 2"}]
    sent = []
    env.mp.setattr(cw, "run_send", lambda *a, **k: sent.append(a))
    assert cw._journal_startup() == 1                                           # 1ª subida: execução sem fim
    assert env.key in cw.S.queue_hold and [i["text"] for i in cw.S.queues[env.key]] == ["pendente 1", "pendente 2"]
    assert any("DESCONHECIDO" in (e.get("text") or "") for e in env.events) and sent == []
    cw.S.queue_hold.clear()                                                     # 2ª subida (outro reinício): a retenção volta
    assert cw._journal_startup() == 0
    assert env.key in cw.S.queue_hold
    r = body(run(cw.api_queue_hold_release(Req({"key": env.key, "action": "continue"}))))
    assert env.key not in cw.S.queue_hold
    cw.S.queue_hold.clear()
    assert cw._journal_startup() == 0 and env.key not in cw.S.queue_hold         # liberada de propósito: não volta


def test_execucao_real_gera_inicio_batimento_cancelamento_e_fim_no_diario(env, tmp_path):
    async def go():
        jr = ej.Journal(str(tmp_path / "jr"))
        env.mp.setattr(cw, "JOURNAL", jr)
        t = await start_run(env, HungClient(interrupt_mode="ok"))
        await cw._exec_monitor_once()
        await cw.api_exec_cancel(Req({"key": env.key}))
        await asyncio.wait_for(t, 5)
        for _ in range(40):
            await asyncio.sleep(0.05)
            if cw.CANCELS.get(env.key)["state"] == er.CANCELLED:
                break
        evs = [e["ev"] for e in jr.read_all()]
        assert evs[0] == "run_start" and "hb" in evs and "cancel_request" in evs and "cancel_state" in evs and evs[-1] in ("run_end", "cancel_state")
        end = [e for e in jr.read_all() if e["ev"] == "run_end"][0]
        assert end["outcome"] == "cancelled" and end.get("duration") is not None
        assert "faça algo" not in open(jr.path, encoding="utf-8").read()        # conteúdo da conversa nunca vai ao diário
    run(go())


def test_api_de_incidentes_e_diagnostico(env, tmp_path):
    jr = ej.Journal(str(tmp_path / "ji"))
    env.mp.setattr(cw, "JOURNAL", jr)
    jr.record("run_start", run="a", kh="k", prov="claude")
    jr.record("run_end", run="a", kh="k", outcome="unknown")
    d = body(run(cw.api_exec_incidents(Req())))
    assert d["incidents"][0]["run"] == "a" and d["max"] == ej.MAX_INCIDENTS and d["force"]["ok"] in (True, False)
    assert "Histórico" in body(run(cw.api_exec_incidents_diagnostic(Req())))["text"]


# ═══ 6. Tarefas em segundo plano: remover da lista != cancelar ═════════════════════════════════════════
def test_remover_da_lista_nao_e_apresentado_como_encerramento(env):
    cw.BG.handle_system(env.key, _M("task_started", {"task_id": "t1", "description": "x", "task_type": "local_bash"}))
    cw.BG.handle_system(env.key, _M("task_notification", {"task_id": "t1", "status": "failed", "summary": "exit code 2"}))
    r = body(run(cw.api_bg_task_dismiss(Req({"key": env.key, "id": "t1"}))))
    assert r["ok"] and r["removed_from_list_only"] is True and "NÃO encerra" in r["note"]


def test_tarefa_rodando_nao_pode_ser_removida_da_lista(env):
    cw.BG.handle_system(env.key, _M("task_started", {"task_id": "t1", "description": "x", "task_type": "local_bash"}))
    assert run(cw.api_bg_task_dismiss(Req({"key": env.key, "id": "t1"}))).status_code == 404


# ═══ 7. Atualizador: agendada enquanto a sessão está travada e depois recuperada ═══════════════════════════
def test_atualizacao_aguarda_sessao_travada_e_prossegue_depois_da_recuperacao(env):
    p = spawn(SLEEP)
    try:
        cw.S.clients[env.key] = HungClient()                         # viva, sem filhos, sem atividade há > 1h
        cw.S.busy[env.key] = True
        cw._EXEC[env.key] = {"started": time.time() - 9000, "ts": time.time() - 4000, "last_event": "x"}
        ok, snap = cw.UPDATE_GATE.try_freeze(cw._ru_activity)
        assert not ok and any("travada" in r for r in snap["reasons"])            # bloqueia e explica
        ok, snap = cw.UPDATE_GATE.try_freeze(cw._ru_activity, force=True)          # nem com "forçar" ignora execução ativa? (force só do usuário local)
        cw.UPDATE_GATE.unfreeze()
        # recuperação: processo encerrado e aba liberada
        cw.S.clients[env.key] = cw.SuspendedClaude("forced")
        cw._release_busy(env.key, "unknown", "teste")
        ok, snap = cw.UPDATE_GATE.try_freeze(cw._ru_activity)
        assert ok and snap["idle"], snap                                          # agora pode instalar
    finally:
        cw.UPDATE_GATE.unfreeze()
        p.kill()


def test_atualizacao_nunca_inicia_com_estado_desconhecido_nem_com_force(env):
    cw.S.busy[env.key] = True
    cw.S.clients.pop(env.key, None)                                              # busy sem cliente: desconhecido
    for f in (False, True):
        ok, snap = cw.UPDATE_GATE.try_freeze(cw._ru_activity, force=f)
        assert not ok and snap["known"] is False
    cw.UPDATE_GATE.unfreeze()


def test_servico_compartilhado_em_escuta_nao_conta_como_execucao_do_atualizador(env, procs):
    srv = spawn(LISTEN_TREE)
    procs.append(srv)
    srv.stdout.readline()
    cw.S.clients[env.key] = cw.SuspendedClaude("forced")
    cw.S.busy[env.key] = False
    a = cw._ru_activity()
    assert a["busy_tabs"] == 0 and lc.pid_alive(srv.pid)                       # o atualizador não toca nem espera por ele
    lc.kill_pids(lc.descendants(srv.pid), force=True)


def test_lsof_macos_saida_e_interpretada_e_falha_fecha():
    """macOS não tem `ss`/`netstat -p`: a lista de quem escuta vem do `lsof` (o parser é testado em todas as plataformas;
    o comportamento real é validado no runner macOS pelo teste do serviço em escuta)."""
    out = "p101\nn*:3000\nn[::1]:3000\np202\nn127.0.0.1:5432\nf9\nn*:80\np303\nnlocalhost:abc\n"
    assert er._parse_lsof_listen(out) == {101: 3000, 202: 5432}
    assert er._parse_lsof_listen("") == {} and er._parse_lsof_listen(None) == {}
