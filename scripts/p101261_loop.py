"""P10.1.26.1 - latência do servidor REAL com histórico grande (executor simulado). Uma sonda a cada 20 ms por ~20 s por cenário.

  python scripts/p101261_loop.py --port 8871 --tabs 456
Cenários: parado; streaming contínuo (gravação periódica dos históricos); streaming + fim de turno automático (escuta ociosa).
"""
import argparse
import sys
import threading
import time

from p101261_e2e import Server

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8871)
ap.add_argument("--tabs", type=int, default=456)
ap.add_argument("--secs", type=float, default=12)
a = ap.parse_args()


def probe(s, secs, idle=False):
    lat, end = [], time.monotonic() + secs
    stop = threading.Event()

    def turns():
        while not stop.is_set():
            s.get("/__p101261/idle_turn", timeout=60)
            stop.wait(0.7)
    th = threading.Thread(target=turns, daemon=True)
    if idle:
        th.start()
    while time.monotonic() < end:
        lat.append(s.get("/api/ping", timeout=60)[1])
        time.sleep(0.02)
    stop.set()
    if idle:
        th.join(30)
    lat.sort()
    return "n=%d p50=%.1f p95=%.1f p99=%.1f max=%.1f ms" % (len(lat), lat[len(lat) // 2], lat[int(len(lat) * .95)], lat[int(len(lat) * .99)], lat[-1])


for name, extra, idle in (("parado", [], False), ("streaming", ["--stream"], False), ("streaming + fim de turno automático", ["--stream"], True)):
    s = Server(a.port, "--tabs", str(a.tabs), *extra)
    try:
        time.sleep(1.5)
        import psutil
        pr = psutil.Process(s.p.pid)
        c0, t0 = sum(pr.cpu_times()[:2]), time.monotonic()
        out = probe(s, a.secs, idle)
        print("%-38s %s | CPU %.2f núcleo" % (name, out, (sum(pr.cpu_times()[:2]) - c0) / (time.monotonic() - t0)), flush=True)
    finally:
        s.stop()
sys.exit(0)
