"""P10.1.12.1 - servidor DESCARTÁVEL com Claude REAL (assinatura existente, sem API paga) para a homologação controlada de
Brain -> execução em aba técnica -> streaming -> relatório -> análise -> falhas simuladas -> reanálise. Dados sintéticos, porta e pasta isoladas.
  python scripts/p101121_real_server.py --port 8841 --data C:\\tmp\\p101121real
"""
import argparse
import json
import os
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8841)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = a.data or tempfile.mkdtemp(prefix="p101121real_")
os.makedirs(data, exist_ok=True)
flags = os.path.join(data, "flags")
os.makedirs(flags, exist_ok=True)
for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):      # nunca API paga / sem fallback
    os.environ.pop(v, None)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN="p101121token", CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="", PYTHONIOENCODING="utf-8",
                  P101121_FLAGS=flags)
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]
import claude_web as cw  # noqa: E402

os.environ["P101121_REAL_CLAUDE"] = cw.get_claude_cmd()
os.environ["ORBITA_BRAIN_CLAUDE_CMD"] = json.dumps([sys.executable, os.path.join(HERE, "scripts", "p101121_claude_wrap.py")])
cw.ROOTS_PROMPTED = True
roots = data.rstrip("\\/") + "_proj"
d = os.path.join(roots, "SinteticoP101121")
os.makedirs(d, exist_ok=True)
with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as f:
    f.write("# Projeto sintético P10.1.12.1\nSem código real. Usado só para a homologação controlada.\n")
cw.S.labels[cw.norm(d)] = "SinteticoP101121"
cw.S.session_meta[f"{d}::old"] = {"path": d, "created_at": 1, "last_active": 1, "name": "SinteticoP101121"}
cw._allowed_open_roots = lambda: [roots]
json.dump({"token": cw.TOKEN, "data": data, "port": a.port, "project": d, "flags": flags}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
