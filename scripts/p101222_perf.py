"""P10.1.12.2 (derivado do p101121_perf.py) — benchmark de desempenho do Brain (SQLite) sob carga, em processo, com dados sintéticos e isolados.

  python scripts/p101222_perf.py --profile representativo|extremo --seconds 30 --out C:\\tmp\\perf --label antes

Mede, por operação: n, throughput, p50/p95/p99/max (ms); por transação: espera do lock (BEGIN IMMEDIATE), tempo de conexão,
tempo segurando a transação; event loop (atraso p50/p95/max); CPU/RSS (psutil se existir); erros (incl. 'database is locked').
Usa o MESMO código do app (Store/BrainService); só adiciona instrumentação por fora (monkeypatch dentro deste script).
"""
import argparse
import asyncio
import json
import os
import random
import shutil
import sqlite3
import statistics
import sys
import tempfile
import threading
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from cw.obrain import engine as eng            # noqa: E402
from cw.obrain import service as svcmod        # noqa: E402
from cw.obrain import store as storemod        # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--profile", choices=["representativo", "extremo", "milhares"], default="representativo")
ap.add_argument("--seconds", type=float, default=30)
ap.add_argument("--out", required=True)
ap.add_argument("--label", default="run")
ap.add_argument("--writers", type=int, default=6)
ap.add_argument("--readers", type=int, default=6)
ap.add_argument("--think", type=float, default=None, help="pausa média entre operações de cada cliente (s); padrão: representativo=0.1, extremo=0")
ap.add_argument("--sync", default="", help="EXPERIMENTO: PRAGMA synchronous (NORMAL/FULL) aplicado só neste script")
ap.add_argument("--paged", action="store_true", help="leitores usam a lista PAGINADA (P10.1.12.2) em vez da lista completa")
ap.add_argument("--plan", action="store_true", help="imprime EXPLAIN QUERY PLAN das consultas principais")
A = ap.parse_args()
PROFILES = {"representativo": dict(projects=5, prompts=150, runs_per_prompt=2), "extremo": dict(projects=1, prompts=1500, runs_per_prompt=2), "milhares": dict(projects=1, prompts=5000, runs_per_prompt=1)}
P = PROFILES[A.profile]
THINK = A.think if A.think is not None else (0.1 if A.profile == "representativo" else 0.0)
os.makedirs(A.out, exist_ok=True)
tmp = tempfile.mkdtemp(prefix="perf-", dir=A.out)

LAT, TXW, TXH, CONN, ERR = {}, [], [], [], {}
LOCK = threading.Lock()


def rec(op, dt):
    with LOCK:
        LAT.setdefault(op, []).append(dt * 1000)


def pct(a, q):
    a = sorted(a)
    return round(a[min(len(a) - 1, int(len(a) * q))], 2) if a else 0.0


# ── instrumentação de transações (por fora) ──
_orig_tx = storemod.Store.tx


class _Tx:
    def __init__(self, store, write):
        self.store, self.write = store, write

    def __enter__(self):
        t00 = time.perf_counter()
        wl = getattr(self.store, "_wlock", None)            # código novo: fila FIFO de escritores; código antigo: não existe
        if self.write and wl:
            wl.acquire()
        t0 = time.perf_counter()
        self.c = self.store._connect()
        t1 = time.perf_counter()
        self.c.execute("BEGIN IMMEDIATE" if self.write else "BEGIN")
        t2 = time.perf_counter()
        t1 -= (t0 - t00)                                    # a espera na fila conta como espera de lock
        with LOCK:
            CONN.append((t1 - t0) * 1000)
            if self.write:
                TXW.append((t2 - t1) * 1000)
        self.t2 = t2
        return self.c

    def __exit__(self, et, ev, tb):
        try:
            if et is None:
                self.c.execute("COMMIT")
            else:
                try:
                    self.c.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
        finally:
            self.c.close()
            if self.write and getattr(self.store, "_wlock", None):
                self.store._wlock.release()
        if self.write:
            with LOCK:
                TXH.append((time.perf_counter() - self.t2) * 1000)
        return False


storemod.Store.tx = lambda self, write=True: _Tx(self, write)
if A.sync:
    _oc = storemod.Store._connect

    def _conn(self):
        c = _oc(self)
        c.execute(f"PRAGMA synchronous={A.sync}")
        return c
    storemod.Store._connect = _conn

reg = eng.Registry()
TPL = os.path.join(A.out, f"template_{A.profile}")        # banco semeado (esquema v8) reaproveitado entre rodadas: antes/depois partem do MESMO dado
have_tpl = os.path.isdir(TPL)
if have_tpl:
    shutil.copytree(os.path.join(TPL, "data"), os.path.join(tmp, "data"))
    for i in range(P["projects"]):
        os.makedirs(os.path.join(A.out, "projs", f"proj{i}"), exist_ok=True)
else:
    for i in range(P["projects"]):
        os.makedirs(os.path.join(A.out, "projs", f"proj{i}"), exist_ok=True)
svc = svcmod.BrainService(os.path.join(tmp, "data"), reg)
svc.set_emit(lambda e: None)
keys = [svc.norm(os.path.join(A.out, "projs", f"proj{i}")) for i in range(P["projects"])]
svc.sync_projects([{"path": os.path.join(A.out, "projs", f"proj{i}"), "name": f"proj{i}"} for i in range(P["projects"])])

# ── dados sintéticos ──
t0 = time.time()
body = "Corpo sintético do prompt. " * 60       # ~1,6 KB, como prompts reais
codes = {k: [] for k in keys}
runs = []
if have_tpl:
    for k in keys:
        codes[k] = [f"P{n}" for n in range(1, P["prompts"] + 1)]
        runs += [(k, r["code"], r["id"]) for r in svc.store.list_prompt_runs(k)]
else:
    for k in keys:
        for n in range(1, P["prompts"] + 1):
            code = f"P{n}"
            svc.store.create_prompt(k, f"objetivo {code}", body + code, code=code)
            codes[k].append(code)
    for k in keys:
        for code in codes[k]:
            for a in range(P["runs_per_prompt"]):
                r = svc.store.create_prompt_run(k, code, text=body, cwd=k, force_new=True, return_mode="review")
                svc.store.update_prompt_run(r["id"], tab_key=f"{k}::t", state="sent")
                svc.store.finalize_prompt_run(r["id"], outcome="done", report="rel " * 1500, complete=True, source="result_message")
                runs.append((k, code, r["id"]))
    sqlite3.connect(svc.store.path).execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    os.makedirs(TPL, exist_ok=True)
    shutil.copytree(os.path.join(tmp, "data"), os.path.join(TPL, "data"))
seed_s = time.time() - t0
sz = os.path.getsize(svc.store.path)
print(f"[seed] {sum(len(v) for v in codes.values())} prompts, {len(runs)} execuções em {seed_s:.1f}s; banco {sz/1e6:.1f} MB", flush=True)

if A.plan:
    cx = sqlite3.connect(svc.store.path)
    qs = {"list_prompts": ("SELECT * FROM prompts WHERE project_key=?", (keys[0],)),
          "create_prompt:codes": ("SELECT code FROM prompts WHERE project_key=?", (keys[0],)),
          "reuse_same_body": ("SELECT * FROM prompts WHERE project_key=? AND sha=? ORDER BY created_at LIMIT 1", (keys[0], "x")),
          "prompt_runs(project,code)": ("SELECT * FROM prompt_runs WHERE project_key=? AND code=? ORDER BY attempt", (keys[0], "P1")),
          "prompt_runs(project)": ("SELECT * FROM prompt_runs WHERE project_key=? ORDER BY created_at", (keys[0],)),
          "next_queued": ("SELECT * FROM prompt_runs WHERE report_state='queued' AND conv_id=? ORDER BY queued_at, created_at LIMIT 1", ("c",)),
          "orphans": ("SELECT id FROM prompt_runs WHERE outcome IS NULL AND state IN ('opened','sent') AND created_at<?", (1,)),
          "get_prompt": ("SELECT * FROM prompts WHERE project_key=? AND code=?", (keys[0], "P1")),
          "P10.1.12.2 page_prompts:codes": ("SELECT id, code FROM prompts WHERE project_key=?", (keys[0],)),
          "P10.1.12.2 page_prompts:status": ("SELECT id, code FROM prompts WHERE project_key=? AND status=?", (keys[0], "done")),
          "P10.1.12.2 page_prompts:rows": ("SELECT id,code FROM prompts WHERE id IN (?,?,?)", ("a", "b", "c")),
          "P10.1.12.2 page_runs": ("SELECT id FROM prompt_runs WHERE project_key=? AND (created_at<? OR (created_at=? AND id<?)) ORDER BY created_at DESC, id DESC LIMIT 51", (keys[0], 9e9, 9e9, "z")),
          "P10.1.12.2 page_runs:count": ("SELECT COUNT(*) FROM prompt_runs WHERE project_key=?", (keys[0],))}
    for n, (q, a) in qs.items():
        print("PLAN", n, "=>", " | ".join(r[3] for r in cx.execute("EXPLAIN QUERY PLAN " + q, a)))
    sys.exit(0)

def _rss_mb():
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        m = PMC()
        m.cb = ctypes.sizeof(PMC)
        k32 = ctypes.WinDLL("kernel32")
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        ps_ = ctypes.WinDLL("psapi")
        ps_.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        ps_.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(m), m.cb)
        return m.WorkingSetSize / 1e6
    except Exception:
        try:
            import resource
            return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        except Exception:
            return 0.0


rng = random.Random(7)
stop = False
lag = []


async def mon():
    while not stop:
        t = time.perf_counter()
        await asyncio.sleep(0.05)
        lag.append((time.perf_counter() - t - 0.05) * 1000)


async def timed(op, fn, *a, heavy=False, **k):
    t = time.perf_counter()
    try:
        r = await (svc.read_heavy(fn, *a, **k) if (heavy and hasattr(svc, "read_heavy")) else asyncio.to_thread(fn, *a, **k))
    except Exception as e:
        with LOCK:
            ERR[f"{op}:{type(e).__name__}:{str(e)[:50]}"] = ERR.get(f"{op}:{type(e).__name__}:{str(e)[:50]}", 0) + 1
        r = None
    rec(op, time.perf_counter() - t)
    return r


async def writer(i):
    k = keys[i % len(keys)]
    n = 0
    while not stop:
        n += 1
        x = rng.random()
        if x < 0.35:
            await timed("prompt_create", svc.create_prompt, k, f"obj w{i} {n}", body + f"w{i}-{n}")
        elif x < 0.75:
            kk, code, rid = rng.choice(runs)
            r = await timed("exec_prepare:create_prompt_run", svc.store.create_prompt_run, kk, code, text=body, cwd=kk, force_new=True, return_mode="review")
            if r:
                await timed("update_prompt_run", svc.store.update_prompt_run, r["id"], tab_key=f"{kk}::t", state="sent")
                await timed("finalize_prompt_run", svc.store.finalize_prompt_run, r["id"], outcome="done", report="rel " * 1500, complete=True, source="result_message")
                runs.append((kk, code, r["id"]))
        else:
            kk, code, rid = rng.choice(runs)
            await timed("report_cas", svc.store.report_cas, rid, ("available", "pending_review", "dismissed", "queued"), "dismissed")
        await asyncio.sleep(rng.uniform(0.5, 1.5) * THINK if THINK else 0)


async def reader(i):
    k = keys[i % len(keys)]
    while not stop:
        x = rng.random()
        if A.paged:                      # P10.1.12.2: o que a interface paginada realmente pede
            if x < 0.30:
                await timed("page_prompts(1a pagina)", svc.store.list_prompts_page, k, limit=50, heavy=True)
            elif x < 0.45:
                pg = await timed("page_prompts(1a pagina)", svc.store.list_prompts_page, k, limit=50, heavy=True)
                if pg and pg["next_cursor"]:
                    await timed("page_prompts(proxima)", svc.store.list_prompts_page, k, limit=50, cursor=pg["next_cursor"], heavy=True)
            elif x < 0.55:
                await timed("page_prompts(busca)", svc.store.list_prompts_page, k, limit=50, q=rng.choice(["prompt 1", "objetivo", "corpo sint", "p9"]), heavy=True)
            elif x < 0.65:
                await timed("prompt_conflicts", svc.prompt_conflicts, k)
            elif x < 0.85:
                await timed("page_runs(1a pagina)", svc.store.list_prompt_runs_page, k, limit=50, heavy=True)
            else:
                kk, code, rid = rng.choice(runs)
                await timed("list_prompt_runs(code)", svc.store.list_prompt_runs_light, kk, code)
            await asyncio.sleep(rng.uniform(0.5, 1.5) * THINK if THINK else 0)
            continue
        if x < 0.35:
            await timed("list_prompts", svc.store.list_prompts, k, *([True] if hasattr(svc.store, "list_prompt_runs_light") else []), heavy=True)
        elif x < 0.55:
            await timed("prompt_conflicts", svc.prompt_conflicts, k)
        elif x < 0.85:
            await timed("list_prompt_runs(project)", getattr(svc.store, "list_prompt_runs_light", svc.store.list_prompt_runs), k, heavy=True, **({"limit": 300} if hasattr(svc.store, "list_prompt_runs_light") else {}))
        else:
            kk, code, rid = rng.choice(runs)
            await timed("list_prompt_runs(code)", getattr(svc.store, "list_prompt_runs_light", svc.store.list_prompt_runs), kk, code)
        await asyncio.sleep(rng.uniform(0.5, 1.5) * THINK if THINK else 0)


async def main():
    global stop
    ps = True
    cpu0 = time.process_time()
    rss0 = _rss_mb()
    ws = [asyncio.create_task(writer(i)) for i in range(A.writers)]
    rs = [asyncio.create_task(reader(i)) for i in range(A.readers)]
    m = asyncio.create_task(mon())
    t0 = time.time()
    await asyncio.sleep(A.seconds)
    stop = True
    await asyncio.gather(*ws, *rs, m)
    el = time.time() - t0
    out = {"think_s": THINK, "sync": A.sync or "padrão", "label": A.label, "profile": A.profile, "seconds": round(el, 1), "seed": P, "db_mb": round(os.path.getsize(svc.store.path) / 1e6, 1),
           "writers": A.writers, "readers": A.readers, "ops": {}}
    for op, v in sorted(LAT.items()):
        out["ops"][op] = dict(n=len(v), per_s=round(len(v) / el, 1), p50=pct(v, .5), p95=pct(v, .95), p99=pct(v, .99), max=round(max(v), 1))
    out["total_ops"] = sum(len(v) for v in LAT.values())
    out["total_per_s"] = round(out["total_ops"] / el, 1)
    out["tx_lock_wait_ms"] = dict(n=len(TXW), p50=pct(TXW, .5), p95=pct(TXW, .95), p99=pct(TXW, .99), max=round(max(TXW or [0]), 1))
    out["tx_hold_ms"] = dict(n=len(TXH), p50=pct(TXH, .5), p95=pct(TXH, .95), p99=pct(TXH, .99), max=round(max(TXH or [0]), 1))
    out["connect_ms"] = dict(n=len(CONN), p50=pct(CONN, .5), p95=pct(CONN, .95), max=round(max(CONN or [0]), 1))
    out["loop_lag_ms"] = dict(p50=pct(lag, .5), p95=pct(lag, .95), p99=pct(lag, .99), max=round(max(lag or [0]), 1), stalls_gt_250=sum(1 for x in lag if x > 250))
    out["errors"] = ERR
    out["cpu_pct_of_one_core"] = round((time.process_time() - cpu0) / el * 100, 1)       # tempo de CPU do processo / tempo real
    out["rss_mb"] = [round(rss0, 1), round(_rss_mb(), 1)]
    out["integrity"] = svc.store.integrity()
    fn = os.path.join(A.out, f"perf_{A.label}_{A.profile}.json")
    json.dump(out, open(fn, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

asyncio.run(main())
shutil.rmtree(tmp, ignore_errors=True)
