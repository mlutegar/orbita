"""P10.1.9 - medição de desempenho da extração de ZIP (sintético): tempo, pico de memória e latência do event loop."""
import asyncio, io, os, random, shutil, sys, tempfile, time, tracemalloc, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cw.obrain import engine as eng, service as svcmod

def mk(n, size, text=True):
    rnd = random.Random(7); b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for i in range(n):
            body = ("# Doc %d\n" % i) + " ".join(rnd.choice(["alfa","beta","gama","delta","épsilon","zeta"]) + str(rnd.randrange(10**6)) for _ in range(size // 9))
            z.writestr(f"pasta{i % 20}/doc{i}.md", body)
    return b.getvalue()

async def chunks(d, n=65536):
    for i in range(0, len(d), n):
        yield d[i:i + n]; await asyncio.sleep(0)

async def main():
    tmp = tempfile.mkdtemp()
    try:
        svc = svcmod.BrainService(os.path.join(tmp, "d"), eng.Registry())
        svc.set_emit(lambda e: None)
        p = os.path.join(tmp, "P"); os.makedirs(p)
        cid = svc.open_conversation(svc.norm(p), "P")["conversation"]["id"]
        for label, n, size in (("500 arquivos x 2 KB", 500, 2000), ("1000 arquivos x 20 KB", 1000, 20000), ("20 arquivos x 1 MB", 20, 1_000_000)):
            data = mk(n, size)
            lag, stop = [], False
            async def beat():
                while not stop:
                    t = time.perf_counter(); await asyncio.sleep(0.02); lag.append(time.perf_counter() - t - 0.02)
            pass
            bt = asyncio.ensure_future(beat()); t0 = time.perf_counter()
            try:
                r = await svc.upload_attachment(cid, "b.zip", "", chunks(data), len(data))
                st = "ok %d filhos" % r["meta"]["zip"]["analyzed"]
            except svcmod.ServiceError as e:
                st = "recusado: " + e.code
            dt = time.perf_counter() - t0; stop = True; await bt
            peak = 0
            print(f"{label}: zip {len(data)/1048576:.1f} MB -> {st} em {dt:.2f}s; atraso máx. do event loop {max(lag)*1000:.0f} ms (p99 {sorted(lag)[int(len(lag)*.99)]*1000:.0f} ms)")
            for c in svc.store.pending_attachments(cid): svc.delete_pending_attachment(cid, c["id"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
asyncio.run(main())
