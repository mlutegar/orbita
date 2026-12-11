# -*- coding: utf-8 -*-
"""Órbita P1.2 — testes do núcleo (cw/exec_recovery.py) com SUBPROCESSOS REAIS descartáveis.

Nenhum teste encerra processo que não tenha sido criado por ele mesmo. Os 'decoys' (processos de outra aba /
serviço compartilhado) provam que o encerramento forçado não atinge o que não pertence à execução."""
import os
import subprocess
import sys
import textwrap
import time

import pytest

from cw import exec_recovery as er
from cw import lifecycle as lc
from cw.nowindow import NOWIN

SLEEP = "import time; time.sleep(120)"
TREE = textwrap.dedent("""
    import subprocess, sys, time
    kw = {}
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    print(child.pid, flush=True)
    time.sleep(120)
""")
ORPHAN_MAKER = textwrap.dedent("""
    import subprocess, sys
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    print(child.pid, flush=True)
""")


def _spawn(code):
    return subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True, **NOWIN)


def _wait_dead(pid, t=5):
    end = time.time() + t
    while time.time() < end:
        if not er.pid_alive(pid):            # zumbi (morto, não colhido pelo pai) conta como morto
            return True
        time.sleep(0.05)
    return not er.pid_alive(pid)


@pytest.fixture
def procs():
    made = []
    yield made
    for p in made:
        try:
            p.kill()
        except Exception:
            pass
    for p in made:
        try:
            p.wait(timeout=5)
        except Exception:
            pass


# ── cancelamento: estados, prazos, idempotência ────────────────────────────────
class Clk:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_cancelamento_cliques_repetidos_reutilizam_a_mesma_operacao():
    c = Clk()
    ops = er.CancelOps(clock=c)
    a, created_a = ops.request("k")
    b, created_b = ops.request("k")
    d, created_d = ops.request("k")
    assert created_a and not created_b and not created_d
    assert a is b is d and a["attempts"] == 3
    assert a["state"] == er.REQUESTED


def test_cancelamento_solicitado_nao_e_concluido_e_tem_prazo():
    c = Clk()
    ops = er.CancelOps(clock=c, interrupt_timeout=8, wait_grace=20)
    ops.request("k")
    ops.mark_interrupting("k")
    c.t += 5
    ops.mark_interrupt_returned("k")
    assert ops.get("k")["state"] == er.WAITING
    c.t += 10
    assert ops.tick("k", run_active=True)["state"] == er.WAITING        # dentro do prazo: segue aguardando
    c.t += 15                                                            # estourou o prazo (25s > 20s)
    op = ops.tick("k", run_active=True)
    assert op["state"] == er.FORCE_AVAILABLE and op["unanswered_at"]
    assert [s for s, _ in op["history"]][-2:] == [er.UNANSWERED, er.FORCE_AVAILABLE]
    assert er.CancelOps.public(op, c.t)["force_available"] is True


def test_cancelamento_concluido_quando_a_execucao_realmente_termina():
    c = Clk()
    ops = er.CancelOps(clock=c)
    ops.request("k")
    ops.mark_interrupting("k")
    ops.mark_interrupt_returned("k")
    c.t += 3
    assert ops.tick("k", run_active=False)["state"] == er.CANCELLED


def test_interrupcao_que_nunca_retorna_tambem_estoura_o_prazo():
    c = Clk()
    ops = er.CancelOps(clock=c, interrupt_timeout=8, wait_grace=20)
    ops.request("k")
    ops.mark_interrupting("k")
    c.t += 29
    assert ops.tick("k", run_active=True)["state"] == er.FORCE_AVAILABLE


def test_nova_operacao_so_depois_da_anterior_terminar():
    c = Clk()
    ops = er.CancelOps(clock=c)
    first, _ = ops.request("k")
    ops.finish("k", er.UNKNOWN)
    second, created = ops.request("k")
    assert created and second is not first


# ── classificação: execução longa legítima não é travada ────────────────────────
def test_classificacao():
    f = er.classify
    assert f(False, True, 9999)["status"] == er.ST_IDLE
    assert f(True, True, 10)["status"] == er.ST_ACTIVE
    assert f(True, False, 10)["status"] == er.ST_DEAD
    assert f(True, None, 10)["status"] == er.ST_UNKNOWN
    # suíte de testes/build longos: sem texto há 2h MAS com processo filho => longa, nunca travada
    assert f(True, True, 7200, children_alive=3)["status"] == er.ST_LONG
    assert f(True, True, 7200, bg_running=1)["status"] == er.ST_LONG
    assert f(True, True, 7200, has_tool=True)["status"] == er.ST_STUCK
    assert f(True, True, 7200)["status"] == er.ST_STUCK
    assert "force" in f(True, True, 5, cancel_state=er.FORCE_AVAILABLE)["recommend"]
    assert f(True, True, 5, cancel_state=er.FORCE_AVAILABLE)["status"] == er.ST_STUCK


def test_duracao_formatada():
    assert er.fmt_duration(8 * 3600 + 120) == "8h02min"
    assert er.fmt_duration(65) == "1min05s"
    assert er.fmt_duration(None) == "—"


# ── processos REAIS ───────────────────────────────────────────────────────────
def test_encerramento_forcado_mata_a_arvore_da_execucao_e_poupa_os_decoys(procs):
    parent = _spawn(TREE)
    procs.append(parent)
    child = int(parent.stdout.readline())
    decoy_other_tab = _spawn(TREE)                     # "outra aba": outro Claude + filho
    procs.append(decoy_other_tab)
    decoy_child = int(decoy_other_tab.stdout.readline())
    shared_service = _spawn(SLEEP)                     # servidor de desenvolvimento / banco
    procs.append(shared_service)

    own = er.Ownership()
    own.record("tab-A", parent.pid)
    plan = own.plan("tab-A", parent.pid)
    pids = {o["pid"] for o in plan["owned"]}
    assert {parent.pid, child} <= pids          # (no Windows o lançador do Python pode adicionar um intermediário)
    assert decoy_other_tab.pid not in pids and decoy_child not in pids and shared_service.pid not in pids

    res = own.force_kill("tab-A", parent.pid)
    assert res["verified"] and set(res["killed"]) == pids
    assert _wait_dead(parent.pid) and _wait_dead(child)
    # nada mais foi tocado
    for p in (decoy_other_tab.pid, decoy_child, shared_service.pid):
        assert lc.pid_alive(p)


def test_orfao_registrado_e_encerrado_mesmo_depois_do_pai_morrer(procs):
    maker = _spawn(TREE)
    procs.append(maker)
    orphan = int(maker.stdout.readline())
    own = er.Ownership()
    own.record("tab-A", maker.pid)                    # registra pai + filho enquanto o pai vive
    maker.kill()
    maker.wait(timeout=5)
    assert _wait_dead(maker.pid)
    assert lc.pid_alive(orphan)                       # o filho sobreviveu (órfão)
    plan = own.plan("tab-A", maker.pid)
    got = {o["pid"] for o in plan["owned"]}
    assert orphan in got and got <= set(own.registered("tab-A"))      # só o que foi registrado como dela
    assert all("órfão registrado" in o["proof"] for o in plan["owned"])
    res = own.force_kill("tab-A", maker.pid)
    assert res["verified"] and _wait_dead(orphan)


def test_processo_sem_prova_de_posse_nao_e_encerrado(procs):
    stranger = _spawn(SLEEP)
    procs.append(stranger)
    own = er.Ownership()
    # a aba nunca registrou nem descende de nada: o plano é vazio, mesmo existindo "python" rodando
    plan = own.plan("tab-A", None)
    assert plan["owned"] == []
    res = own.force_kill("tab-A", None)
    assert res["killed"] == [] and lc.pid_alive(stranger.pid)


def test_pid_reutilizado_nao_e_encerrado(procs):
    p = _spawn(SLEEP)
    procs.append(p)
    own = er.Ownership()
    own.record("tab-A", p.pid)
    # simula "outro processo assumiu o mesmo PID": token registrado deixa de bater
    for k in own._reg["tab-A"]:
        own._reg["tab-A"][k] = "token-antigo"
    other_root = None
    plan = own.plan("tab-A", other_root)
    assert plan["owned"] == []
    assert any("PID reutilizado" in u["reason"] for u in plan["unproven"])
    own.force_kill("tab-A", other_root)
    assert lc.pid_alive(p.pid)


def test_nunca_encerra_o_proprio_orbita_nem_ancestrais(procs):
    own = er.Ownership()
    plan = own.plan("tab-A", os.getpid())            # pedir para encerrar "a raiz = o Órbita" não pode valer
    assert all(o["pid"] != os.getpid() for o in plan["owned"]) or plan["owned"][0]["pid"] != os.getpid()
    assert any(u["pid"] == os.getpid() for u in plan["unproven"])


def test_processo_de_outra_aba_excluido_explicitamente(procs):
    parent = _spawn(TREE)
    procs.append(parent)
    child = int(parent.stdout.readline())
    own = er.Ownership()
    own.record("tab-A", parent.pid)
    plan = own.plan("tab-A", parent.pid, exclude=[child])          # o filho é raiz de outra aba
    assert child not in {o["pid"] for o in plan["owned"]}
    assert any(u["pid"] == child for u in plan["unproven"])


def test_diagnostico_sem_dados_sensiveis():
    h = {"status": "possibly_stuck", "duration_s": 29000, "idle_s": 28000, "last_event": "AssistantMessage",
         "current_tool": "Bash", "process": {"alive": True, "pid": 1, "children_alive": 2, "orphans": 0},
         "bg_running": 2, "bg_total": 22, "queue": {"pending": 1, "held": True},
         "cancel": {"state": "force_available", "attempts": 3}, "reconnects": 1}
    txt = "\n".join(er.build_exec_diag_lines(h))
    assert "8h" in txt and "force_available" in txt and "tentativas=3" in txt
    assert "command" not in txt.lower()
