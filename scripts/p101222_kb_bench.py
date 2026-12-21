"""P10.1.12.2 - custo do projeto COM base de conhecimento vinculada (prompts publicados como arquivos). Em processo, dados sintéticos, sem rede.

  python scripts/p101222_kb_bench.py --prompts 1500 --published 1500 --out C:\\tmp\\kb --label antes|depois

Mede (ms, n repetições): prompt_conflicts (varre/ler os arquivos da base), create_prompt (lista os arquivos para numerar), lista completa vs 1ª página.
"""
import argparse
import json
import os
import shutil
import statistics
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from cw.obrain import engine as eng            # noqa: E402
from cw.obrain import service as svcmod        # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--prompts", type=int, default=1500)
ap.add_argument("--published", type=int, default=1500)
ap.add_argument("--reps", type=int, default=15)
ap.add_argument("--out", required=True)
ap.add_argument("--label", default="run")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
tmp = tempfile.mkdtemp(prefix="kb-", dir=A.out)
proj = os.path.join(tmp, "proj0")
kbdir = os.path.join(tmp, "kb")
os.makedirs(proj)
svc = svcmod.BrainService(os.path.join(tmp, "data"), eng.Registry())
svc.set_emit(lambda e: None)
svc.sync_projects([{"path": proj, "name": "proj0"}])
key = svc.norm(proj)
b = svc.add_base(kbdir, "kb-sintetica", "personal", True)
bid = (b.get("base") or b).get("id") or svc.load_cfg()["bases"][-1]["id"]
svc.associate(proj, bid, "proj0", create=True)
body = "Corpo sintético do prompt. " * 60
t0 = time.time()
for i in range(A.prompts):
    svc.store.create_prompt(key, f"objetivo {i}", body + str(i), code=f"P{i}")
for i in range(A.published):
    svc.publish_prompt(key, f"P{i}")
print(f"[seed] {A.prompts} prompts, {A.published} publicados em {time.time() - t0:.1f}s", flush=True)


def t(fn, *a, **k):
    xs = []
    for _ in range(A.reps):
        s = time.perf_counter()
        fn(*a, **k)
        xs.append((time.perf_counter() - s) * 1000)
    xs.sort()
    return dict(p50=round(statistics.median(xs), 1), p95=round(xs[min(len(xs) - 1, int(len(xs) * .95))], 1), max=round(xs[-1], 1))


out = {"label": A.label, "prompts": A.prompts, "published": A.published,
       "prompt_conflicts": t(svc.prompt_conflicts, key),
       "create_prompt": t(lambda: svc.create_prompt(key, "novo", body)),
       "list_prompts_full(light)": t(svc.store.list_prompts, key, True),
       "list_prompts_page(50)": t(svc.store.list_prompts_page, key, limit=50)}
print(json.dumps(out, ensure_ascii=False, indent=1))
json.dump(out, open(os.path.join(A.out, f"kb_{A.label}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
shutil.rmtree(tmp, ignore_errors=True)
