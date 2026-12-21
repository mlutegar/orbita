"""P10.1.13 - benchmark sintético do ditado: lag do event loop e memória com áudio de 5 min (motor FALSO, sem IA real)."""
import asyncio, io, math, os, struct, sys, tempfile, time, tracemalloc, wave
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cw.obrain import voice as V


def wav(sec, rate=16000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(struct.pack("<%dh" % (sec * rate), *[int(6000 * math.sin(i / 15.0)) for i in range(sec * rate)]))
    return b.getvalue()


async def agen(d, step=65536):
    for i in range(0, len(d), step):
        yield d[i:i + step]
        await asyncio.sleep(0)


async def main():
    for sec in (5, 60, 300):
        data = wav(sec)
        s = V.VoiceService(tempfile.mkdtemp(), engines={"local_whisper": V.FakeEngine("ok", delay=0.2)})
        lag = []
        stop = False

        async def probe():
            while not stop:
                t = time.perf_counter(); await asyncio.sleep(0.01); lag.append(time.perf_counter() - t - 0.01)
        pr = asyncio.ensure_future(probe())
        tracemalloc.start(); t0 = time.perf_counter()
        async def never(): return False
        r = await s.transcribe("c", None, agen(data), len(data), never)
        el = time.perf_counter() - t0; cur, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
        stop = True; await pr
        print(f"{sec:>3}s de áudio ({len(data)/1e6:.1f} MB): pipeline {el*1000:.0f} ms (motor falso 200 ms) | lag máx loop {max(lag)*1000:.1f} ms | pico mem {peak/1e6:.1f} MB | temp restante {len(os.listdir(s.tmp))}")

asyncio.run(main())
