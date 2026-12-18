"""P10.1.11 - bench do acesso a arquivos (dados sintéticos): latência das operações e custo de contexto. python scripts/p10111_bench.py"""
import os, sys, tempfile, time, statistics as st
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
from cw.obrain import access as A


class Host:
    def __init__(s, root): s.root = root
    def access_cfg(s): return {"enabled": True}
    def access_roots(s, key): return [{"path": s.root, "label": "Projeto", "kind": "project"}]
    def access_label(s, key): return "Bench"
    def access_known_projects(s, key): return []
    def access_kb_chunks(s, *a, **k): return []
    def access_resolve_project(s, *a): return {"status": "none"}
    def access_cross_denied(s, *a): return "x"


d = tempfile.mkdtemp(prefix="p10111bench_")
N = 3000
for i in range(N):
    sub = os.path.join(d, f"pkg{i % 40}", f"mod{i % 7}")
    os.makedirs(sub, exist_ok=True)
    with open(os.path.join(sub, f"arquivo_{i}.py"), "w", encoding="utf-8") as f:
        f.write("\n".join(f"linha {j} funcao_{i}_{j}() texto de exemplo" for j in range(120)))
big = os.path.join(d, "grande.log")
open(big, "w", encoding="utf-8").write("\n".join(f"evento {i} ok" for i in range(500000)))
eng = A.AccessEngine(Host(d), A.Audit(os.path.join(d, "audit.jsonl")))


def t(op, n=7):
    xs, r = [], None
    for _ in range(n):
        t0 = time.perf_counter()
        r = eng.run("k", [op], A.Budget())[0]
        xs.append((time.perf_counter() - t0) * 1000)
    return st.median(xs), max(xs), r


out = [f"{N} arquivos de código (120 linhas) + log de {os.path.getsize(big)/1e6:.1f} MB; mediana/máx de 7 execuções (ms)"]
for name, op in [("find", {"op": "find", "query": "arquivo_2999"}), ("grep (varredura limitada)", {"op": "grep", "query": "funcao_1234_55"}),
                 ("read 80 linhas", {"op": "read", "path": "pkg0/mod6/arquivo_1000.py", "start": 10, "end": 90}),
                 ("read intervalo no log 9 MB (linhas 400000-400010)", {"op": "read", "path": "grande.log", "start": 400000, "end": 400010}),
                 ("list pasta", {"op": "list", "path": "pkg3"})]:
    med, mx, r = t(op)
    out.append(f"{name:55s} mediana {med:7.1f}  máx {mx:7.1f}  status={r.status} bytes={r.nbytes or len(r.text)}")
t0 = time.perf_counter()
res = eng.run_auto("k", "Relatório cita arquivo_77.py e arquivo_88.py", A.Budget())
out.append(f"referências automáticas (2 arquivos citados): {(time.perf_counter()-t0)*1000:.1f} ms; {[r.status for r in res]}")
b = A.Budget(); r = eng.run("k", [{"op": "read", "path": "pkg0/mod6/arquivo_1000.py", "end": 400}], b)[0]
rendered, _, _ = A.render([r], b)
out.append(f"custo de contexto de uma leitura de 120 linhas: {len(rendered)} caracteres (~{len(rendered)//4} tokens); orçamento por mensagem: {A.MAX_CHARS_TURN} caracteres")
print("\n".join(out))
