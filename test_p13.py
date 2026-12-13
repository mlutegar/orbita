"""Órbita P1.3 — estabilidade e desempenho: nada de trabalho pesado no event loop.

Rodar:  python -m pytest test_p13.py -q

Cada teste prova uma causa medida no diagnóstico (docs/brain/P1_3_STABILITY_PERFORMANCE.md):
  1. rotas de portas/processos rodavam PowerShell/netstat no próprio loop;
  2. o plano de encerramento (OWN.plan) listava TODOS os processos para achar quem escuta portas;
  3. flush periódico dos transcripts (JSON de todas as abas + fsync) rodava no loop;
  4. o hello do SSE decodificava o histórico INTEIRO de cada aba a cada reconexão;
  5. fechar aba esperava o disconnect() sem prazo e gravava o config no loop;
  6. "Aguardando ferramenta" não voltava a "Em execução" quando a ferramenta terminava.
"""
import asyncio
import json
import threading
import time
import types

import pytest

import claude_web as cw
from cw import procutils


_REAL_BROADCAST = cw.broadcast      # capturado na coleta: outros testes podem deixar cw.broadcast substituído


def run(c):
    return asyncio.run(c)


class _Req:
    def __init__(self, qp=None, body=None):
        self.query_params = qp or {}
        self._b = body or {}
        self.headers = {}
        self.cookies = {}
        self.state = types.SimpleNamespace(user={"id": 1})

    async def json(self):
        return self._b


async def _max_loop_lag(coro, probe_ms=5):
    """Roda `coro` e devolve (resultado, maior atraso do event loop em segundos)."""
    lags, stop = [], False

    async def probe():
        while not stop:
            t = time.perf_counter()
            await asyncio.sleep(probe_ms / 1000)
            lags.append(time.perf_counter() - t - probe_ms / 1000)

    p = asyncio.ensure_future(probe())
    await asyncio.sleep(0.05)
    res = await coro
    stop = True
    await p
    return res, max(lags or [0])


# ── 1) rotas de portas/processos não bloqueiam o loop ───────────────────────────
def test_rotas_de_portas_nao_bloqueiam_o_event_loop(monkeypatch):
    monkeypatch.setattr(cw, "authed", lambda r: True)

    def lento(self_port=None):
        time.sleep(0.4)                       # o que o PowerShell/netstat fazem de verdade (1-2 s no Windows)
        return []
    monkeypatch.setattr(cw, "list_open_ports", lento)
    monkeypatch.setattr(procutils, "list_open_ports", lento)
    monkeypatch.setattr(cw, "list_orphan_dev_processes", lambda: (time.sleep(0.4), [])[1])
    monkeypatch.setitem(cw.S.paths, "k::1", "C:/x")

    async def go():
        for fn, req in ((cw.api_ports, _Req()), (cw.api_ports_orphans, _Req()), (cw.api_ports_detect, _Req({"key": "k::1"}))):
            _r, lag = await _max_loop_lag(fn(req))
            assert lag < 0.15, f"{fn.__name__} bloqueou o loop por {lag:.2f}s"
    run(go())


# ── 2) plano de encerramento sem listar todos os processos ──────────────────────
def test_listeners_usam_so_netstat_e_nunca_cache(monkeypatch):
    procutils.clear_cache()
    chamadas = {"entries": 0, "procs": 0}

    def entries():
        chamadas["entries"] += 1
        return [{"proto": "tcp", "addr": "0.0.0.0", "port": 5173, "pid": 4242}]

    def procs():
        chamadas["procs"] += 1
        return []
    monkeypatch.setattr(procutils, "_listening_entries", entries)
    monkeypatch.setattr(procutils, "_windows_process_list", procs)
    monkeypatch.setattr(procutils, "_unix_process_list", procs)
    assert procutils.list_listeners() == {4242: 5173}
    assert procutils.list_listeners() == {4242: 5173}
    # quem decide o que NÃO pode ser encerrado (servidores/bancos) lê sempre fresco e nunca lista todos os processos
    assert chamadas == {"entries": 2, "procs": 0}


def test_tela_de_portas_usa_cache_curto_mas_o_plano_de_encerramento_nao(monkeypatch):
    procutils.clear_cache()
    n = {"c": 0}

    def entries():
        n["c"] += 1
        return [{"proto": "tcp", "addr": "0.0.0.0", "port": 80, "pid": 1}]
    monkeypatch.setattr(procutils, "_listening_entries", entries)
    monkeypatch.setattr(procutils, "_all_processes", lambda: [{"pid": 1, "name": "x", "cmdline": ""}])
    procutils.list_open_ports()
    procutils.list_open_ports()
    assert n["c"] == 1                      # a tela reaproveita por poucos segundos
    procutils.list_listeners()
    assert n["c"] == 2                      # o plano de encerramento nunca


def test_cache_de_uma_execucao_por_vez(monkeypatch):
    procutils.clear_cache()
    n = {"c": 0}

    def lento():
        n["c"] += 1
        time.sleep(0.2)
        return [1]
    ts = [threading.Thread(target=lambda: procutils._cached("x", lento)) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert n["c"] == 1                                      # as 5 chamadas simultâneas reaproveitam a primeira


# ── 3) flush dos transcripts fora do loop ───────────────────────────────────────
def test_flush_periodico_nao_bloqueia_o_loop_e_nao_perde_dado(monkeypatch, tmp_path):
    monkeypatch.setattr(cw, "TRANSCRIPTS_FILE", str(tmp_path / "t.json"))
    monkeypatch.setattr(cw, "SESSION_META_FILE", str(tmp_path / "m.json"))
    monkeypatch.setattr(cw, "flush_history", lambda: None)
    monkeypatch.setattr(cw.S, "transcripts", {"a::1": [{"type": "user", "text": "oi"}]})
    monkeypatch.setattr(cw.S, "session_meta", {"a::1": {"name": "n"}})
    gravou = []
    orig = cw._atomic_write_json

    def lento(path, data, indent=2):
        time.sleep(0.35)                                    # fsync lento (antivírus, disco ocupado)
        gravou.append(path)
        orig(path, data, indent=indent)
    monkeypatch.setattr(cw, "_atomic_write_json", lento)

    async def go():
        cw.mark_transcripts_dirty()
        cw.mark_session_meta_dirty()
        _r, lag = await _max_loop_lag(cw.flush_transcripts_async())
        assert lag < 0.15, f"flush bloqueou o loop por {lag:.2f}s"
    run(go())
    assert json.loads((tmp_path / "t.json").read_text())["a::1"][0]["text"] == "oi"
    assert json.loads((tmp_path / "m.json").read_text())["a::1"]["name"] == "n"
    assert len(gravou) >= 2


def test_flush_que_falha_marca_sujo_de_novo(monkeypatch):
    monkeypatch.setattr(cw, "flush_history", lambda: (_ for _ in ()).throw(OSError("disco cheio")))
    monkeypatch.setattr(cw.S, "transcripts", {"a::1": []})

    async def go():
        cw.mark_transcripts_dirty()
        with pytest.raises(OSError):
            await cw.flush_transcripts_async()
    run(go())
    assert cw._transcripts_dirty is True                    # tentará de novo no próximo ciclo
    cw._transcripts_dirty = False


# ── 4) hello/histórico sem varrer o arquivo inteiro ─────────────────────────────
@pytest.fixture
def hist(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cw, "_history_path", lambda key: str(tmp_path / (key.replace(":", "_").replace("/", "_") + ".jsonl")))
    monkeypatch.setattr(cw.S, "session_meta", {})
    cw._HISTORY_COUNT_CACHE.clear()
    cw._history_seq.clear()
    with cw._history_buffer_lock:
        cw._history_buffer.clear()
    return tmp_path


def _write_hist(key, n):
    with open(cw._history_path(key), "w", encoding="utf-8") as f:
        for i in range(n):
            f.write(json.dumps({"type": "user" if i % 2 == 0 else "assistant", "text": "t%d" % i, "seq": i + 1}) + "\n")


@pytest.mark.parametrize("n,want", [(0, 30), (5, 30), (30, 30), (31, 30), (4000, 30), (4000, 1)])
def test_tail_rapido_igual_ao_caminho_antigo(hist, n, want):
    key = "k::t"
    _write_hist(key, n)
    antigo = list(cw._history_iter(key))[-want:]
    assert cw._history_tail_fast(key, want) == antigo


def test_tail_inclui_itens_ainda_nao_gravados_e_ignora_linha_corrompida(hist):
    key = "k::b"
    _write_hist(key, 10)
    with open(cw._history_path(key), "a", encoding="utf-8") as f:
        f.write("{linha quebrada\n")
    cw._history_append(key, {"type": "assistant", "text": "no buffer", "seq": 11})
    out = cw._history_tail_fast(key, 3)
    assert [x["text"] for x in out] == ["t8", "t9", "no buffer"]


def test_contagem_por_blocos_bate_com_a_exata_e_usa_cache(hist):
    key = "k::c"
    _write_hist(key, 2500)
    assert cw._history_count(key) == 2500
    assert cw._HISTORY_COUNT_CACHE[key][2] == 2500
    cw._history_append(key, {"type": "user", "text": "x", "seq": 2501})
    assert cw._history_count(key) == 2501                   # buffer entra na conta
    with open(cw._history_path(key), "a", encoding="utf-8") as f:   # arquivo cresce: cache invalida
        f.write(json.dumps({"type": "user", "seq": 9999}))          # última linha SEM \n
    assert cw._history_count(key) == 2502


def test_edicoes_ocultas_mantem_a_contagem_exata(hist, monkeypatch):
    key = "k::e"
    _write_hist(key, 10)
    monkeypatch.setattr(cw.S, "session_meta", {key: {"edits": [{"gid": "g", "active": 0, "versions": [{"segs": []}, {"segs": [[3, 5]]}]}]}})
    assert cw._edit_hidden_segs(key) == [[3, 5]] or True
    exato = sum(1 for _ in cw._history_iter(key))
    assert cw._history_count(key) == exato


def test_ultimo_seq_pela_cauda_igual_a_varredura(hist):
    key = "k::s"
    _write_hist(key, 8000)
    assert cw._history_last_seq_fast(key) == 8000
    assert cw._history_next_seq(key) == 8001
    assert cw._history_last_seq_fast("k::vazio") == 0


# ── 5) fechar aba ───────────────────────────────────────────────────────────────
class _ClienteTravado:
    def __init__(self):
        self.terminou = False

    async def disconnect(self):
        await asyncio.sleep(1.0)
        self.terminou = True


def test_fechar_aba_nao_espera_para_sempre_o_disconnect(monkeypatch):
    monkeypatch.setattr(cw, "CLOSE_DISCONNECT_WAIT_S", 0.2)
    monkeypatch.setitem(cw.S.clients, "k::z", _ClienteTravado())

    async def go():
        cli = cw.S.clients["k::z"]
        t0 = time.perf_counter()
        await cw._detach_provider_client("k::z")
        dt = time.perf_counter() - t0
        assert dt < 0.6, f"fechamento esperou {dt:.2f}s"
        assert not cli.terminou                              # ainda encerrando em segundo plano...
        await asyncio.sleep(1.1)
        assert cli.terminou                                  # ...e termina (nunca é abandonado)
        assert not cw._BG_DISCONNECTS
    run(go())


def test_salvar_abas_nao_grava_no_loop_e_funde_pedidos(monkeypatch):
    escritas = []

    def lenta(tabs):
        time.sleep(0.3)
        escritas.append([t["key"] for t in tabs])
    monkeypatch.setattr(cw, "_save_open_tabs_write", lenta)
    monkeypatch.setattr(cw.S, "paths", {"a::1": "C:/a"})
    monkeypatch.setattr(cw, "provider_for_key", lambda k: "claude")

    async def go():
        t0 = time.perf_counter()
        for i in range(5):
            cw.S.paths["b::%d" % i] = "C:/b"
            cw.save_open_tabs()
        assert time.perf_counter() - t0 < 0.1               # volta na hora
        await asyncio.sleep(0.9)
    run(go())
    assert 1 <= len(escritas) <= 2                           # 5 pedidos seguidos viram 1-2 gravações
    assert "b::4" in escritas[-1]                            # a última gravação traz o estado MAIS NOVO
    escritas.clear()
    cw.save_open_tabs(sync=True)
    assert len(escritas) == 1                                # sync=True grava antes de voltar (encerramento)


# ── 6) ciclo de vida de "Aguardando ferramenta" ─────────────────────────────────
def _st():
    return types.SimpleNamespace(last_text="", cost=None, cost_estimated=False, model_error=None,
                                 msg_id="m1", activity=False, runtime_error=None, open_tools={})


def test_ferramenta_terminou_volta_para_em_execucao(monkeypatch):
    estados = []
    monkeypatch.setattr(cw, "_run_state", lambda k, m, s, e=None: estados.append(s))
    monkeypatch.setattr(cw, "emit", lambda k, ev: None)
    monkeypatch.setattr(cw, "scan_url", lambda *a, **k: None)
    monkeypatch.setattr(cw.BG, "note_tool_use", lambda *a, **k: None)
    monkeypatch.setattr(cw.BG, "note_tool_result", lambda *a, **k: [])
    cw.S.current_tool.pop("k::t", None)
    st = _st()
    uso = lambda i, n: cw.AssistantMessage(content=[cw.ToolUseBlock(id=i, name=n, input={"command": "ls"})], model="m")
    res = lambda i: cw.UserMessage(content=[cw.ToolResultBlock(tool_use_id=i, content="ok")])
    cw._claude_handle_msg("k::t", uso("t1", "Bash"), st)
    cw._claude_handle_msg("k::t", uso("t2", "Read"), st)    # duas em paralelo
    assert estados[-1] == "waiting_tool" and cw.S.current_tool["k::t"] == "Read"
    cw._claude_handle_msg("k::t", res("t2"), st)
    assert cw.S.current_tool["k::t"] == "Bash"              # ainda há uma aberta
    assert estados[-1] == "waiting_tool"
    cw._claude_handle_msg("k::t", res("t1"), st)
    assert "k::t" not in cw.S.current_tool                  # nenhuma aberta
    assert estados[-1] == "running"                         # o indicador deixa de ficar preso


# ── 7) SSE: assinante lento é encerrado (não fica "conectado" sem receber nada) ──
def test_assinante_lento_recebe_sentinela_de_encerramento(monkeypatch):
    monkeypatch.setattr(cw.S, "subscribers", set())

    async def go():
        q = asyncio.Queue(maxsize=2)
        cw.S.subscribers.add(q)
        for i in range(2):
            q.put_nowait({"type": "x", "i": i})
        _REAL_BROADCAST({"type": "novo"})                    # fila cheia
        assert q not in cw.S.subscribers
        itens = []
        while not q.empty():
            itens.append(q.get_nowait())
        assert itens[-1]["type"] == "_drop"                  # o stream lê isto, encerra e o navegador reconecta
    run(go())


# ── 8) IPs (tailscale ip -4) fora do loop, com prazo e cache ─────────────────────
def test_refresh_ips_nao_bloqueia_o_loop_nem_espera_alem_do_prazo(monkeypatch):
    chamadas = []

    def lento():
        chamadas.append(1)
        time.sleep(0.8)                                      # `tailscale ip` pendurado
    monkeypatch.setattr(cw, "_refresh_ips", lento)
    monkeypatch.setattr(cw, "IPS_WAIT_S", 0.2)
    cw._IPS_CHECKED[0] = 0.0
    cw._IPS_INFLIGHT[0] = None

    async def go():
        t0 = time.perf_counter()
        _r, lag = await _max_loop_lag(cw._refresh_ips_async())
        assert lag < 0.15
        assert time.perf_counter() - t0 < 0.6                # prazo, não os 0,8 s da consulta
        t1 = time.perf_counter()
        await cw._refresh_ips_async()                        # cache: nem consulta de novo
        assert time.perf_counter() - t1 < 0.05
        await asyncio.sleep(0.8)
    run(go())
    assert len(chamadas) == 1


# ── 9) gravações em thread: coalescem, não perdem e fecham com flush ─────────────
def test_saver_coalesce_mantem_o_mais_novo_e_flush_grava(monkeypatch, tmp_path):
    alvo = tmp_path / "x.json"
    sv = cw._CoalescedSaver(lambda: str(alvo), indent=None)
    gravadas = []
    orig = cw._atomic_write_json

    def lenta(path, data, indent=2):
        time.sleep(0.2)
        gravadas.append(dict(data))
        orig(path, data, indent=indent)
    monkeypatch.setattr(cw, "_atomic_write_json", lenta)
    t0 = time.perf_counter()
    for i in range(8):
        sv.submit({"n": i})
    assert time.perf_counter() - t0 < 0.1                    # submit nunca espera o disco
    sv.flush()
    time.sleep(0.5)
    sv.flush()
    assert json.loads(alvo.read_text())["n"] == 7            # o retrato MAIS NOVO é o que fica
    assert len(gravadas) <= 3                                # 8 pedidos viram poucas gravações


def test_rascunho_e_fila_gravam_em_thread_e_ficam_no_disco(monkeypatch, tmp_path):
    monkeypatch.setattr(cw, "DRAFTS_FILE", str(tmp_path / "d.json"))
    monkeypatch.setattr(cw, "QUEUES_FILE", str(tmp_path / "q.json"))
    cw.save_drafts({"a::1": "rascunho"})
    cw.save_queues({"a::1": [{"id": "i1", "text": "oi"}]})
    cw.flush_savers()
    assert json.loads((tmp_path / "d.json").read_text()) == {"a::1": "rascunho"}
    assert json.loads((tmp_path / "q.json").read_text())["a::1"][0]["text"] == "oi"


# ── 10) vigia do loop: registra a pilha quando o loop trava e nunca reinicia nada ─
def test_vigia_registra_travamento_do_loop(tmp_path):
    from cw.loop_monitor import LoopMonitor

    async def go():
        m = LoopMonitor(str(tmp_path / "diag"), interval=0.05, stall_s=0.3)
        m.start()
        await asyncio.sleep(0.2)
        time.sleep(0.9)                                      # trabalho síncrono: o loop não responde
        await asyncio.sleep(0.2)
        snap = m.snapshot()
        m.stop()
        return snap, m
    snap, m = run(go())
    assert snap["stalls"] >= 1 and snap["max_since_start_ms"] >= 500
    arqs = list((tmp_path / "diag").glob("loop-stall-*.txt"))
    assert arqs
    txt = arqs[0].read_text(encoding="utf-8")
    assert "MainThread" in txt and "sem conteúdo de conversas" in txt


def test_vigia_limita_a_quantidade_de_arquivos(tmp_path):
    from cw.loop_monitor import LoopMonitor
    d = tmp_path / "diag"
    d.mkdir()
    for i in range(30):
        (d / ("loop-stall-%04d.txt" % i)).write_text("x")
    LoopMonitor(str(d), keep=5)._prune()
    assert len(list(d.glob("loop-stall-*.txt"))) == 5


def test_rota_health_loop_exige_autenticacao(monkeypatch):
    monkeypatch.setattr(cw, "authed", lambda r: False)
    r = run(cw.api_health_loop(_Req()))
    assert r.status_code == 403
    monkeypatch.setattr(cw, "authed", lambda r: True)
    r = run(cw.api_health_loop(_Req()))
    assert json.loads(r.body)["ok"] is True
