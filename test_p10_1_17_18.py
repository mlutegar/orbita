# -*- coding: utf-8 -*-
"""Órbita P10.1.17/18 — interrupção por identidade da execução e instância única por perfil.
Só processos/mutex DESCARTÁVEIS criados aqui (nenhum processo por nome). Rodar: python -m pytest test_p10_1_17_18.py -q"""
import asyncio
import os
import subprocess
import sys
import textwrap
import time

import pytest

import claude_web as cw
from cw import lifecycle as lc
from cw.nowindow import NOWIN
from test_p1_2_backend import (HungClient, Req, body, env, run, start_run)  # noqa: F401

ROOT = os.path.dirname(os.path.abspath(__file__))


def test_cancelar_so_a_execucao_pedida_e_outra_aba_fica_intacta(env):
    async def go():
        other = env.key + "-outra"
        cw.S.busy[other] = True                       # outra sessão ativa: não pode ser tocada
        cli = HungClient(interrupt_mode="ok")
        t = await start_run(env, cli, "m1")
        r = await cw.api_exec_cancel(Req({"key": env.key, "msg_id": "velho"}))   # clique atrasado: execução antiga
        assert body(r).get("stale_run") and cw.CANCELS.get(env.key) is None and cw.S.busy[env.key]
        r = await cw.api_exec_cancel(Req({"key": env.key, "msg_id": "m1"}))
        assert body(r)["ok"] and body(r)["created"]
        r2 = await cw.api_exec_cancel(Req({"key": env.key, "msg_id": "m1"}))     # repetido: mesma operação
        assert body(r2)["created"] is False
        await asyncio.wait_for(t, 10)
        assert cw.RUNS.get("m1")["state"] == "cancelled" and not cw.S.busy[env.key]
        assert cw.S.busy[other] is True and cw.CANCELS.get(other) is None
        # retoma: novo envio na mesma aba executa uma vez
        cw.RUNS.accept(env.key, "m2")
        cli2 = HungClient(interrupt_mode="ok"); cli2._stop.set()
        cw.S.clients[env.key] = cli2
        await asyncio.wait_for(cw.run_send("de novo", env.key, extra_emit={"msg_id": "m2"}), 10)
        assert cli2.queries == ["de novo"] and cw.RUNS.get("m2")["state"] == "done"
        cw.S.busy.pop(other, None)
    run(go())


def test_cancelar_apos_termino_natural_nao_erra(env):
    r = run(cw.api_exec_cancel(Req({"key": env.key, "msg_id": "m1"})))
    assert r.status_code == 200 and body(r)["cancel"] is None


HOLD = textwrap.dedent("""
    import sys, time
    sys.path.insert(0, sys.argv[2])
    from cw import lifecycle as lc
    print("own" if lc.acquire_instance_mutex(sys.argv[1]) else "busy", flush=True)
    time.sleep(120)
""")


def _hold(data_dir):
    p = subprocess.Popen([sys.executable, "-c", HOLD, data_dir, ROOT], stdout=subprocess.PIPE, text=True, **NOWIN)
    return p, p.stdout.readline().strip()


@pytest.mark.skipif(os.name != "nt", reason="mutex nomeado é do Windows")
def test_instancia_unica_por_perfil_simultanea_e_recuperacao(tmp_path):
    a, b = str(tmp_path / "perfilA"), str(tmp_path / "perfilB")
    os.makedirs(a); os.makedirs(b)
    p1, s1 = _hold(a)
    try:
        assert s1 == "own"
        p2, s2 = _hold(a)                       # segunda inicialização do MESMO perfil
        try:
            assert s2 == "busy"
        finally:
            p2.kill(); p2.wait()
        p3, s3 = _hold(b)                       # ambiente de teste isolado (outro perfil) sobe normalmente
        try:
            assert s3 == "own"
        finally:
            p3.kill(); p3.wait()
        p1.kill(); p1.wait()                    # encerramento inesperado do dono (PID próprio)
        deadline = time.time() + 5
        while time.time() < deadline:
            p4, s4 = _hold(a)
            p4.kill(); p4.wait()
            if s4 == "own":
                break
            time.sleep(0.2)
        assert s4 == "own"                      # SO liberou o mutex: sem trava presa (cobre também a atualização)
    finally:
        if p1.poll() is None:
            p1.kill()
