"""P10.1.12.2 - instrumentação de desempenho (SÓ para benchmark/soak; nada disso roda no app instalado).

Importado por scripts/p101222_server.py ANTES do claude_web. Não registra conteúdo, segredos nem corpos: só rota (sem query),
status, tempos e contadores. Saída: <ORBITA_PERF_TRACE>/trace.json (agregado, regravado a cada 30 s) + slow.jsonl (requisições lentas).

Mede por requisição: tempo total no servidor, espera no pool de threads (submit→início), espera na fila FIFO de escritores,
conexão, BEGIN, tempo segurando a transação, COMMIT, nº de transações, 'database is locked'.
Global: atraso do event loop, CPU/RSS/threads/E-S do processo, tamanho do banco e do WAL, requisições em andamento (para
correlacionar timeouts do cliente com a operação).
"""
import asyncio
import contextvars
import json
import os
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

OUT = os.environ.get("ORBITA_PERF_TRACE", "")
SLOW_S = float(os.environ.get("ORBITA_PERF_SLOW_S", "2"))
LOCK = threading.Lock()
CUR = contextvars.ContextVar("perf_req", default=None)
LAT = {}            # op -> [dict(total, pool, lockw, conn, begin, hold, commit, ntx, locked)]
POOLWAIT = []
LAG = []
SAMPLES = []
INFLIGHT = {}       # id -> (op, t0)
TXSTAT = {"n": 0, "locked": 0}
SLOW_F = None
T0 = time.time()
_started = [False]


def _pct(a, q):
    a = sorted(a)
    return round(a[min(len(a) - 1, int(len(a) * q))], 2) if a else 0.0


def _summ(v):
    return dict(n=len(v), p50=_pct(v, .5), p95=_pct(v, .95), p99=_pct(v, .99), max=round(max(v), 2) if v else 0.0)


# ── transações ──────────────────────────────────────────────────────────────────────────────────────────────────────
def patch_store():
    from cw.obrain import store as storemod
    from contextlib import contextmanager
    orig_connect = storemod.Store._connect

    @contextmanager
    def tx(self, write=True):
        rq = CUR.get()
        t00 = time.perf_counter()
        if write:
            self._wlock.acquire()
        t0 = time.perf_counter()
        c = None
        try:
            c = orig_connect(self)
            t1 = time.perf_counter()
            try:
                c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            except sqlite3.OperationalError as e:
                if "locked" in str(e) or "busy" in str(e):
                    with LOCK:
                        TXSTAT["locked"] += 1
                    if rq is not None:
                        rq["locked"] += 1
                raise
            t2 = time.perf_counter()
            try:
                yield c
                t3 = time.perf_counter()
                c.execute("COMMIT")
                t4 = time.perf_counter()
            except BaseException:
                try:
                    c.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise
            if rq is not None:
                rq["ntx"] += 1
                if write:
                    rq["lockw"] += (t0 - t00) * 1000
                    rq["hold"] += (t4 - t2) * 1000
                    rq["commit"] += (t4 - t3) * 1000
                rq["conn"] += (t1 - t0) * 1000
                rq["begin"] += (t2 - t1) * 1000
            with LOCK:
                TXSTAT["n"] += 1
        finally:
            if c is not None:
                c.close()
            if write:
                self._wlock.release()
    storemod.Store.tx = tx


# ── pool de threads (espera na fila) ────────────────────────────────────────────────────────────────────────────────
RUNNING = {}        # id -> (nome da função, início)


def _fname(fn):
    f = fn
    while True:
        if hasattr(f, "func"):                  # functools.partial (to_thread = partial(ctx.run, fn, ...))
            if getattr(f.func, "__qualname__", "") == "Context.run" and f.args:
                f = f.args[0]
                continue
            f = f.func
            continue
        break
    code = getattr(f, "__code__", None)
    base = getattr(f, "__qualname__", type(f).__name__)
    return f"{base}@{os.path.basename(code.co_filename)}:{code.co_firstlineno}" if code else base


class TracedExecutor(ThreadPoolExecutor):
    def submit(self, fn, /, *a, **k):
        ts = time.perf_counter()
        rq = CUR.get()
        name = _fname(fn)

        def run():
            w = (time.perf_counter() - ts) * 1000
            if rq is not None:
                rq["pool"] += w
                rq["nthread"] += 1
            tid = threading.get_ident()
            RUNNING[tid] = (name, time.time(), rq["op"] if rq else "-")
            with LOCK:
                POOLWAIT.append(w)
            try:
                return fn(*a, **k)
            finally:
                RUNNING.pop(tid, None)
        return super().submit(run)


# ── ASGI ────────────────────────────────────────────────────────────────────────────────────────────────────────────
class TraceMW:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in ("/api/events",) or scope["path"].startswith("/assets/"):
            return await self.app(scope, receive, send)
        if not _started[0]:
            _started[0] = True
            loop = asyncio.get_running_loop()
            loop.set_default_executor(TracedExecutor(max_workers=min(32, (os.cpu_count() or 1) + 4), thread_name_prefix="asyncio"))
            loop.create_task(_lag_task())
        qs = scope.get("query_string", b"").decode("latin-1")
        op = f"{scope['method']} {scope['path']}" + ("?code" if "code=" in qs else "")
        rq = dict(op=op, pool=0.0, lockw=0.0, conn=0.0, begin=0.0, hold=0.0, commit=0.0, ntx=0, locked=0, nthread=0, status=0, t_start=time.time())
        tok = CUR.set(rq)
        rid = id(rq)
        t0 = time.perf_counter()
        INFLIGHT[rid] = (op, time.time())

        async def snd(m):
            if m["type"] == "http.response.start":
                rq["status"] = m["status"]
            return await send(m)
        try:
            return await self.app(scope, receive, snd)
        finally:
            CUR.reset(tok)
            INFLIGHT.pop(rid, None)
            rq["total"] = (time.perf_counter() - t0) * 1000
            with LOCK:
                LAT.setdefault(op, []).append(rq)
            if rq["total"] >= SLOW_S * 1000 and SLOW_F:
                try:
                    SLOW_F.write(json.dumps({k: (round(v, 1) if isinstance(v, float) else v) for k, v in rq.items()}) + "\n")
                    SLOW_F.flush()
                except Exception:
                    pass


_TICK = [time.perf_counter()]
_MAIN = [None]


async def _lag_task():
    _MAIN[0] = threading.get_ident()
    while True:
        t = time.perf_counter()
        await asyncio.sleep(0.05)
        _TICK[0] = time.perf_counter()
        LAG.append((_TICK[0] - t - 0.05) * 1000)


def _stall_watch():
    """Se o event loop não anda há >200 ms, registra ONDE a thread do loop está (função:linha, sem dados) — causa dos travamentos."""
    f = open(os.path.join(OUT, "stalls.jsonl"), "a", encoding="utf-8")
    last = 0.0
    while True:
        time.sleep(0.05)
        age = time.perf_counter() - _TICK[0]
        if age > 0.2 and _MAIN[0] and time.perf_counter() - last > 0.25:
            fr = sys._current_frames().get(_MAIN[0])
            st = []
            while fr and len(st) < 14:
                st.append(f"{os.path.basename(fr.f_code.co_filename)}:{fr.f_lineno}:{fr.f_code.co_name}")
                fr = fr.f_back
            f.write(json.dumps({"t": round(time.time() - T0, 1), "age_ms": round(age * 1000), "stack": st}) + "\n")
            f.flush()
            last = time.perf_counter()


def _pool_watch():
    """Quando o pool fica cheio, registra QUEM o ocupa (função, rota de origem, idade) — a causa dos esperas longas."""
    f = open(os.path.join(OUT, "pool.jsonl"), "a", encoding="utf-8")
    mx = min(32, (os.cpu_count() or 1) + 4)
    while True:
        time.sleep(1)
        snap = list(RUNNING.values())
        if len(snap) >= mx:
            now = time.time()
            agg = {}
            for n, t0, op in snap:
                a = agg.setdefault(f"{n} <- {op}", [0, 0.0])
                a[0] += 1
                a[1] = max(a[1], now - t0)
            stacks = {}
            names = {t.ident: t.name for t in threading.enumerate()}
            for ident, fr in sys._current_frames().items():
                if ident in RUNNING:
                    st = []
                    while fr and len(st) < 16:
                        st.append(f"{os.path.basename(fr.f_code.co_filename)}:{fr.f_lineno}:{fr.f_code.co_name}")
                        fr = fr.f_back
                    k = " < ".join(st)
                    stacks[k] = stacks.get(k, 0) + 1
            f.write(json.dumps({"t": round(now - T0, 1), "busy": len(snap), "stacks": dict(sorted(stacks.items(), key=lambda kv: -kv[1])[:4]), "by": {k: [v[0], round(v[1], 1)] for k, v in sorted(agg.items(), key=lambda kv: -kv[1][0])}}) + "\n")
            f.flush()


def _sampler():
    try:
        import psutil
        pr = psutil.Process()
    except Exception:
        pr = None
    prev = None
    while True:
        time.sleep(5)
        s = dict(t=round(time.time() - T0, 1))
        try:
            if pr:
                s["cpu_pct"] = pr.cpu_percent(interval=None)
                s["rss_mb"] = round(pr.memory_info().rss / 1e6, 1)
                s["threads"] = pr.num_threads()
                io = pr.io_counters()
                s["io_r_mb"] = round(io.read_bytes / 1e6, 1)
                s["io_w_mb"] = round(io.write_bytes / 1e6, 1)
            data = os.environ.get("CLAUDE_WEB_DATA_DIR", "")
            for root, _, fs in os.walk(os.path.join(data, "orbita_brain")) if data else []:
                for f in fs:
                    if f.endswith((".sqlite3", ".db", ".sqlite")):
                        s["db_mb"] = round(os.path.getsize(os.path.join(root, f)) / 1e6, 1)
                    if f.endswith("-wal"):
                        s["wal_mb"] = round(os.path.getsize(os.path.join(root, f)) / 1e6, 2)
            s["inflight"] = len(INFLIGHT)
            s["inflight_max_age_s"] = round(max([time.time() - t for _, t in list(INFLIGHT.values())] or [0]), 1)
            s["pool_q"] = None
        except Exception:
            pass
        SAMPLES.append(s)
        if len(SAMPLES) % 6 == 0:
            dump()


def dump():
    try:
        with LOCK:
            ops = {}
            for op, v in LAT.items():
                ops[op] = dict(n=len(v), total=_summ([x["total"] for x in v]), pool=_summ([x["pool"] for x in v]),
                               lock_wait=_summ([x["lockw"] for x in v]), hold=_summ([x["hold"] for x in v]),
                               commit=_summ([x["commit"] for x in v]), ntx=round(sum(x["ntx"] for x in v) / max(1, len(v)), 2),
                               locked=sum(x["locked"] for x in v), status5xx=sum(1 for x in v if x["status"] >= 500),
                               slow_gt_2s=sum(1 for x in v if x["total"] > 2000))
            out = dict(elapsed_s=round(time.time() - T0, 1), ops=ops, pool_wait_ms=_summ(POOLWAIT), loop_lag_ms=dict(**_summ(LAG), stalls_gt_250=sum(1 for x in LAG if x > 250)),
                       tx=dict(TXSTAT), samples=SAMPLES[-400:], inflight=[(o, round(time.time() - t, 1)) for o, t in list(INFLIGHT.values())])
        tmp = os.path.join(OUT, "trace.json.tmp")
        json.dump(out, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(OUT, "trace.json"))
    except Exception:
        pass


def install(cw):
    """Chamar depois de importar claude_web e antes de iniciar o servidor."""
    global SLOW_F
    if not OUT:
        return
    os.makedirs(OUT, exist_ok=True)
    SLOW_F = open(os.path.join(OUT, "slow.jsonl"), "a", encoding="utf-8")
    patch_store()
    cw.app.add_middleware(TraceMW)
    threading.Thread(target=_sampler, daemon=True).start()
    threading.Thread(target=_pool_watch, daemon=True).start()
    threading.Thread(target=_stall_watch, daemon=True).start()
    import atexit
    atexit.register(dump)

