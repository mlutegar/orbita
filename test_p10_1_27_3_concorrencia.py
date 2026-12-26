# -*- coding: utf-8 -*-
"""rc39 — escrita concorrente no MENSAGENS.md: sem perda silenciosa de dados e sem arquivo corrompido. Dados sintéticos.

Cobre: (A) clientes alterando mensagens DIFERENTES; (B) clientes alterando a MESMA mensagem (com e sem controle de revisão);
(C) registro automático do Brain simultâneo a edição manual; (D) dois processos (dois Órbitas) no mesmo arquivo.

Rodar:  python -m pytest test_p10_1_27_3_concorrencia.py -q
"""
import os
import subprocess
import sys
import threading

from cw.obrain import messages as M
from test_p10_1_27_mensagens import env, fpath  # noqa: F401  (fixture reutilizada)

N = 8


def _run(fns):
    """Dispara as funções ao mesmo tempo (barreira) e devolve [(ok, resultado|exceção)]."""
    bar = threading.Barrier(len(fns))
    out = [None] * len(fns)

    def w(i, fn):
        bar.wait()
        try:
            out[i] = (True, fn())
        except Exception as e:  # noqa: BLE001
            out[i] = (False, e)
    ts = [threading.Thread(target=w, args=(i, f)) for i, f in enumerate(fns)]
    [t.start() for t in ts]
    [t.join(60) for t in ts]
    return out


def _novas(env, n):
    return [env.svc.msg_create(env.ka, {"to": f"Pessoa {i}", "subject": f"Assunto {i}", "body": f"Texto original {i}"}) for i in range(n)]


def _integro(env):
    fp = fpath(env)
    segs = M.read_segments(fp)  # não levanta
    ms = M.messages_of(segs)
    ids = [m["id"] for m in ms]
    assert len(ids) == len(set(ids)), "ID duplicado"
    assert not [f for f in os.listdir(os.path.dirname(fp)) if f.startswith(".tmp-") or f.endswith(".lock")], "sobra temporário/lock"
    return {m["id"]: m for m in ms}


def test_a_mensagens_diferentes_nao_se_perdem(env):
    ms = _novas(env, N)
    res = _run([(lambda m=m, i=i: env.svc.msg_update(env.ka, m["id"], {"body": f"EDITADO {i}"}, m["rev"])) for i, m in enumerate(ms)])
    assert all(ok for ok, _ in res), res
    cur = _integro(env)
    assert len(cur) == N
    for i, m in enumerate(ms):
        assert cur[m["id"]]["suggested"] == f"EDITADO {i}", "edição perdida"


def test_a2_criacoes_simultaneas_geram_ids_unicos_sem_perda(env):
    res = _run([(lambda i=i: env.svc.msg_create(env.ka, {"to": f"P{i}", "subject": f"S{i}", "body": f"corpo {i}"})) for i in range(N)])
    assert all(ok for ok, _ in res), res
    cur = _integro(env)
    assert len(cur) == N and sorted(m["to"] for m in cur.values()) == sorted(f"P{i}" for i in range(N))


def test_b_mesma_mensagem_com_revisao_so_um_vence_e_os_outros_recebem_conflito(env):
    m = _novas(env, 1)[0]
    res = _run([(lambda i=i: env.svc.msg_update(env.ka, m["id"], {"body": f"VERSAO {i}"}, m["rev"])) for i in range(N)])
    oks = [r for ok, r in res if ok]
    erros = [r for ok, r in res if not ok]
    assert len(oks) == 1, f"deveria vencer exatamente 1 (venceram {len(oks)})"
    assert len(erros) == N - 1 and all(getattr(e, "code", "") == "conflict" for e in erros), erros   # nada silencioso: os outros SABEM que falharam
    cur = _integro(env)[m["id"]]
    assert cur["suggested"] == oks[0]["suggested"] and int(cur["rev"]) == int(m["rev"]) + 1
    assert "Texto original 0" in str(cur["versions"]), "versão anterior do texto não foi preservada"


def test_b2_mesma_mensagem_sem_revisao_nao_perde_acrescimos(env):
    """Respostas simultâneas (sem rev): todas devem ficar, em IDs distintos; o resultado é serializado."""
    m = _novas(env, 1)[0]
    env.svc.msg_action(env.ka, m["id"], "sent", {"await": True}, None)
    res = _run([(lambda i=i: env.svc.msg_reply(env.ka, m["id"], {"text": f"resposta {i}", "from": "Ana"})) for i in range(N)])
    assert all(ok for ok, _ in res), res
    cur = _integro(env)[m["id"]]
    assert sorted(r["text"] for r in cur["replies"]) == sorted(f"resposta {i}" for i in range(N))
    assert len({r["id"] for r in cur["replies"]}) == N and cur["status"] == "respondida"


def test_c_registro_automatico_do_brain_junto_com_edicao_manual(env):
    base = _novas(env, 3)
    blocos = [f"Aqui:\n```orbita-mensagem\nPara: Cliente {i}\nCanal: e-mail\nAssunto: Auto {i}\n---\nTexto auto {i}\n```\n" for i in range(N)]
    fns = []
    for i, b in enumerate(blocos):
        fns.append(lambda b=b, i=i: env.svc._auto_mensagens(env.ka, {"id": f"msg-{i}", "content": b, "conversation_id": "c1"}))
    for i, m in enumerate(base):
        fns.append(lambda m=m, i=i: env.svc.msg_update(env.ka, m["id"], {"body": f"MANUAL {i}"}, m["rev"]))
        fns.append(lambda m=m: env.svc.msg_action(env.ka, m["id"], "copied", {}, None))
    res = _run(fns)
    # as edições com revisão podem conflitar com a ação "copied" (409 explícito); nada além disso pode falhar
    for ok, r in res:
        assert ok or getattr(r, "code", "") == "conflict", r
    cur = _integro(env)
    autos = [m for m in cur.values() if m["subject"].startswith("Auto ")]
    assert sorted(m["subject"] for m in autos) == sorted(f"Auto {i}" for i in range(N)), "registro automático perdido"
    assert all(m["status"] == "pendente" for m in autos)
    # cada edição manual que retornou sucesso está no arquivo (nenhuma "vitória" silenciosamente apagada)
    for i, m in enumerate(base):
        okm = [ok for ok, r in res[N + 2 * i: N + 2 * i + 1]]
        if okm[0]:
            assert cur[m["id"]]["suggested"] == f"MANUAL {i}", "edição manual confirmada, mas ausente do arquivo"
    # o registro automático repetido não duplica
    env.svc._auto_mensagens(env.ka, {"id": "msg-0", "content": blocos[0], "conversation_id": "c1"})
    assert len([m for m in _integro(env).values() if m["subject"] == "Auto 0"]) == 1


_FILHO = r"""
import sys
from cw.obrain import service as svcmod
data, key, mid, tag, n = sys.argv[1:6]
svc = svcmod.BrainService(data, None)
svc.set_emit(lambda ev: None)
for i in range(int(n)):
    svc.msg_reply(key, mid, {"text": f"{tag}-{i}", "from": "X"})
    svc.msg_create(key, {"to": tag, "subject": f"{tag} nova {i}", "body": "x"})
"""


def test_d_dois_processos_no_mesmo_arquivo(env):
    m = _novas(env, 1)[0]
    env.svc.msg_action(env.ka, m["id"], "sent", {"await": True}, None)
    data = str(env.tmp / "data")
    n = 6
    procs = [subprocess.Popen([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, %r)\n" % os.path.dirname(os.path.abspath(__file__)) + _FILHO,
                               data, env.ka, m["id"], tag, str(n)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for tag in ("PA", "PB")]
    outs = [p.communicate(timeout=120)[0] for p in procs]
    assert all(p.returncode == 0 for p in procs), outs
    cur = _integro(env)
    textos = sorted(r["text"] for r in cur[m["id"]]["replies"])
    assert textos == sorted(f"{t}-{i}" for t in ("PA", "PB") for i in range(n)), "resposta perdida entre processos"
    assert len([x for x in cur.values() if x["to"] in ("PA", "PB")]) == 2 * n
