"""P10.1.10 - medição de desempenho (dados sintéticos, motor MOCK): registro automático de memória/prompts, leitura de mensagens com refs,
montagem do prompt de sistema em 4 níveis e migração v6->v7 de um banco grande.   python scripts/p10110_bench.py"""
import asyncio, json, os, shutil, sqlite3, statistics, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cw.obrain import context as ctx, engine as eng, service as svcmod, store as S


class Mock(eng.Engine):
    id, label = "claude", "Mock"
    n = 0

    async def complete(self, system, prompt, *, timeout=120):
        Mock.n += 1
        k = Mock.n
        t = ("ok\n```orbita-memory\n" + json.dumps([{"kind": "decision", "text": f"Decisão {k}"}, {"kind": "context", "text": f"Contexto {k}"}]) + "\n```\n"
             f"```orbita-prompt\nObjetivo: Prompt {k}\ncorpo {k}\n```")
        return eng.EngineResult(True, text=t, model="m")


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(len(v) * p))]


def main():
    tmp = tempfile.mkdtemp()
    try:
        reg = eng.Registry(); reg.register(Mock())
        svc = svcmod.BrainService(os.path.join(tmp, "d"), reg, norm=lambda p: p)
        cid = svc.open_conversation("p", "P")["conversation"]["id"]
        loop = asyncio.new_event_loop()
        lat = []
        for i in range(300):
            t0 = time.perf_counter()
            loop.run_until_complete(svc.send(cid, f"m{i}"))
            lat.append(time.perf_counter() - t0)
        print(f"send+registro automático (300 turnos): p50={statistics.median(lat)*1000:.1f} ms  p95={pct(lat,.95)*1000:.1f} ms  max={max(lat)*1000:.1f} ms")
        print(f"  prompts={len(svc.store.list_prompts('p'))} memória={len(svc.store.list_memory('p'))}")
        m = svc.store.messages(cid, limit=500)[-1]
        a = []
        for _ in range(50):
            t0 = time.perf_counter(); svc.store.messages(cid, limit=200); a.append(time.perf_counter() - t0)
        print(f"messages(200) com prompt_refs/memory_refs: p50={statistics.median(a)*1000:.1f} ms p95={pct(a,.95)*1000:.1f} ms")
        svc.store.set_user_instruction("personal", "", "x" * 50000)
        b = []
        for _ in range(50):
            t0 = time.perf_counter(); svc._guidelines(svc.load_cfg(), "p"); b.append(time.perf_counter() - t0)
        print(f"montagem do prompt de sistema (4 níveis, 50 KB pessoal): p50={statistics.median(b)*1000:.2f} ms p95={pct(b,.95)*1000:.2f} ms")
        # migração de banco grande v6 -> v7
        d2 = os.path.join(tmp, "m"); os.makedirs(d2)
        db = os.path.join(d2, "brain.sqlite3")
        c = sqlite3.connect(db)
        for v in range(1, 7):
            for stmt in [s for s in S.MIGRATIONS[v].split(";") if s.strip()]:
                c.execute(stmt)
        c.execute("INSERT INTO conversations VALUES('cv','k','project','T','claude',1,2)")
        c.executemany("INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?)", [(f"m{i}", "cv", i + 1, "user", "texto " * 40, "c", "m", "ok", None, 1.0) for i in range(50000)])
        c.executemany("INSERT INTO memory VALUES(?,?,?,?,?,?,?,?)", [(f"mem{i}", "k", "decision", f"d{i}", "active", None, 1, 1) for i in range(20000)])
        c.executemany("INSERT INTO prompts VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", [(f"p{i}", "k", f"P{i}", "o", "b", "ready", None, None, None, None, None, None, "s", 1, 1, 1) for i in range(5000)])
        c.execute("PRAGMA user_version=6"); c.commit(); c.close()
        t0 = time.perf_counter(); st = S.Store(db); dt = time.perf_counter() - t0
        print(f"migração v6->v7 (50 mil mensagens, 20 mil memórias, 5 mil prompts) com backup: {dt:.2f} s; integridade={st.integrity()}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


main()
