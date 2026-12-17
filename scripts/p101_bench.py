"""P10.1 - medição de desempenho do Órbita Brain contra um servidor de teste (scripts/p101_server.py).

  python scripts/p101_bench.py [--port 8801] [--data C:\\tmp\\p101bench] [--docs 300] [--msgs 3000]
Cria base com --docs documentos e --msgs mensagens (dados sintéticos), mede latência p50/p95 das rotas,
o atraso do event loop (vigia do P1.3: /api/health/loop) e CPU/memória do processo do servidor.
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8801)
ap.add_argument("--data", default="C:/tmp/p101bench")
ap.add_argument("--docs", type=int, default=300)
ap.add_argument("--msgs", type=int, default=3000)
A = ap.parse_args()
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
T = "p101token"
BASE = f"http://127.0.0.1:{A.port}"


def call(path, body=None):
    url = f"{BASE}{path}{'&' if '?' in path else '?'}t={T}"
    req = urllib.request.Request(url, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    r = json.loads(urllib.request.urlopen(req, timeout=60).read())
    return r, (time.perf_counter() - t) * 1000


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))]


KB = os.path.join(A.data, "kb")
proj = os.path.join(A.data, "projetos", "Charlote")
b, _ = call("/api/obrain/bases", {"path": KB, "name": "Bench", "scope": "personal", "init": True})
bid = b["base"]["id"]
call("/api/obrain/associate", {"project_path": proj, "base_id": bid, "project_id": "charlote"})
for i in range(A.docs):
    d = os.path.join(KB, "projects", "charlote", "imports")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, f"d{i}.md"), "w", encoding="utf-8") as f:
        f.write(f"# Documento {i}\n\n" + "conteúdo sintético sobre assunto variado e deploy. " * 40 + "\n## Seção\n" + "mais texto. " * 60)
cv, _ = call(f"/api/obrain/conversation?project={urllib.request.quote(proj)}")
cid = cv["conversation"]["id"]
for i in range(0, A.msgs, 50):       # carga via API pública (50 por vez, em série)
    pass
import sqlite3  # carga em lote direto no banco de teste (o que se mede é leitura/busca)
db = os.path.join(A.data, "orbita_brain", "brain.sqlite3")
c = sqlite3.connect(db)
c.execute("PRAGMA busy_timeout=15000")
base_seq = c.execute("SELECT COALESCE(MAX(seq),0) FROM messages WHERE conv_id=?", (cid,)).fetchone()[0]
c.executemany("INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?)",
              [(f"b{i}", cid, base_seq + i + 1, "user" if i % 2 == 0 else "assistant", f"mensagem {i} sobre o deploy e a migração", "", "", "ok", None, time.time()) for i in range(A.msgs)])
c.commit()
c.close()

ROUTES = {
    "conversation (últimas 200)": lambda: call(f"/api/obrain/conversation?project={urllib.request.quote(proj)}"),
    "contexto (prévia)": lambda: call(f"/api/obrain/context?project={urllib.request.quote(proj)}&q=deploy+migra%C3%A7%C3%A3o"),
    "busca local": lambda: call(f"/api/obrain/search?q=migra%C3%A7%C3%A3o&project={urllib.request.quote(proj)}"),
    "kb/tree": lambda: call(f"/api/obrain/kb/tree?base={bid}"),
    "prompts": lambda: call(f"/api/obrain/prompts?project={urllib.request.quote(proj)}"),
    "send (motor mock, c/ recuperação)": lambda: call("/api/obrain/send", {"conv_id": cid, "text": "deploy e migração, por favor", "wait": True}),
    "git/status": lambda: call(f"/api/obrain/git/status?base={bid}"),
}
print(f"docs={A.docs} msgs={A.msgs}\n{'rota':40s} {'p50 ms':>8s} {'p95 ms':>8s}")
res = {}
for name, fn in ROUTES.items():
    fn()  # aquece
    xs = [fn()[1] for _ in range(20)]
    res[name] = (statistics.median(xs), pct(xs, 0.95))
    print(f"{name:40s} {res[name][0]:8.1f} {res[name][1]:8.1f}")

# atraso do loop sob carga concorrente de Brain (8 clientes)
import concurrent.futures
lag0 = call("/api/health/loop")[0]
with concurrent.futures.ThreadPoolExecutor(8) as ex:
    list(ex.map(lambda _: [ROUTES["contexto (prévia)"](), ROUTES["busca local"](), ROUTES["kb/tree"]()], range(8)))
lag1 = call("/api/health/loop")[0]
print("event loop antes:", {k: lag0.get(k) for k in ("max_lag_ms", "lag_ms", "p95_ms") if k in lag0} or lag0)
print("event loop depois:", {k: lag1.get(k) for k in ("max_lag_ms", "lag_ms", "p95_ms") if k in lag1} or lag1)

# CPU/memória do servidor
try:
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          f"$c=Get-NetTCPConnection -LocalPort {A.port} -State Listen; $p=Get-Process -Id $c.OwningProcess; "
                          "'{0:N0} MB, CPU {1:N1}s' -f ($p.WorkingSet64/1MB), $p.CPU"], capture_output=True, text=True, **NOWIN).stdout.strip()
    print("servidor:", out)
except Exception:
    pass
