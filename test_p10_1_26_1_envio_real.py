"""P10.1.26.1 - servidor livre durante a gravação dos históricos e abertura de aba idempotente (executor SIMULADO, sem Claude real)."""
import asyncio
import re
import time
from pathlib import Path

import claude_web as cw
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock
from test_p1_2_backend import HungClient, Req, body, env, run  # noqa: F401

SRC = Path(cw.__file__).read_text(encoding="utf-8")


class AutoTurn(HungClient):
    """O Claude reage sozinho ao fim de uma tarefa em 2º plano (turno automático na escuta ociosa)."""
    async def receive_messages(self):
        yield AssistantMessage(content=[TextBlock(text="reagi")], model="claude-sonnet-5-5")
        yield ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1, session_id="s")


async def _max_gap(coro):
    gap, stop = [0.0], False

    async def tick():
        last = time.perf_counter()
        while not stop:
            await asyncio.sleep(0.005)
            now = time.perf_counter()
            gap[0] = max(gap[0], now - last)
            last = now
    t = asyncio.ensure_future(tick())
    await asyncio.sleep(0.02)
    await coro
    stop = True
    await t
    return gap[0]


def test_turno_automatico_com_disco_lento_nao_para_o_servidor(env):
    saved = []

    def disco_lento(tr):
        time.sleep(0.6)
        saved.append(list(tr))
    env.mp.setattr(cw, "save_transcripts", disco_lento)
    env.mp.setattr(cw, "save_session_meta", lambda m: None)
    env.mp.setattr(cw, "flush_history", lambda: None)
    env.mp.setattr(cw, "flush_transcripts", lambda force=False: disco_lento({}))     # o caminho antigo, se voltar, reprova o teste

    async def go():
        cw.S.clients[env.key] = AutoTurn()
        return await _max_gap(cw._idle_listen(env.key))
    gap = run(go())
    assert len(saved) == 1                       # durabilidade preservada: gravou antes de terminar
    assert gap < 0.3, f"event loop parado por {gap:.2f}s"
    assert not cw.S.busy.get(env.key)
    assert any(e.get("type") == "busy" and e.get("busy") is False for e in env.events)


def test_falha_na_gravacao_nao_derruba_o_turno_e_fica_pendente(env):
    def boom(tr):
        raise OSError("disco cheio")
    env.mp.setattr(cw, "save_transcripts", boom)
    env.mp.setattr(cw, "flush_history", lambda: None)

    async def go():
        cw.S.clients[env.key] = AutoTurn()
        await cw._idle_listen(env.key)
    run(go())
    assert not cw.S.busy.get(env.key)
    assert cw._transcripts_dirty is True         # o laço periódico tenta de novo
    cw._transcripts_dirty = cw._session_meta_dirty = False


def test_nenhuma_corrotina_grava_historico_de_forma_sincrona():
    """flush_transcripts() síncrono só pode existir no encerramento (lifespan/_final_flush), nunca durante o uso."""
    lines = SRC.splitlines()
    calls = [i for i, l in enumerate(lines) if re.search(r"(?<!def )(?<!_)flush_transcripts\(force=True\)", l)]
    assert len(calls) == 2, [lines[i].strip() for i in calls]


def _open(env, rid):
    return cw.api_open(Req({"path": str(env.tmp), "request_id": rid}))


def _prep_open(env):
    opened = []

    async def fake(cwd, sid, provider):
        opened.append(sid)
    env.mp.setattr(cw, "open_provider_session", fake)
    env.mp.setattr(cw, "_allowed_open_roots", lambda: [str(env.tmp)])
    env.mp.setattr(cw._folders, "is_never_listed", lambda p, prot: False)
    env.mp.setattr(cw, "_model_is_known", lambda m: True)

    async def model(u):
        return "claude-sonnet-5-5", None
    env.mp.setattr(cw, "resolve_default_model", model)
    return opened


def test_repetir_pedido_sem_resposta_nao_duplica_aba(env):
    opened = _prep_open(env)
    env.mp.setattr(cw, "_claude_cli_available", lambda: True)

    async def go():
        a = body(await _open(env, "p101261-r1"))
        b = body(await _open(env, "p101261-r1"))
        await asyncio.sleep(0)
        return a, b
    a, b = run(go())
    assert a["key"] == b["key"] and b["duplicate"] and len(opened) == 1


def test_abertura_recusada_nao_vira_sucesso_na_repeticao(env):
    opened = _prep_open(env)
    env.mp.setattr(cw, "_claude_cli_available", lambda: False)

    async def go():
        r1 = await _open(env, "p101261-r2")
        r2 = await _open(env, "p101261-r2")
        return r1.status_code, r2.status_code
    assert run(go()) == (409, 409) and opened == []
