"""P10.1.1 - servidor de teste/soak do Órbita Brain com o CLI FALSO (scripts/fake_claude.py) pelo caminho REAL do motor.

Diferente do p101_server.py (motor mock), aqui roda o ClaudeCliSessionEngine de verdade (subprocesso, stream-json, --resume),
só que apontando para o CLI falso via ORBITA_BRAIN_CLAUDE_CMD. Nenhuma chamada a IA real.
  python scripts/p1011_server.py --port 8811 --data C:\\tmp\\p1011data
"""
import argparse
import json
import os
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8811)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = a.data or tempfile.mkdtemp(prefix="p1011data_")
os.makedirs(data, exist_ok=True)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN=os.environ.get("CLAUDE_WEB_TOKEN") or "p1011token",
                  CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="", FAKE_CLAUDE_HOME=os.path.join(data, "fakehome"),
                  ORBITA_BRAIN_CLAUDE_CMD=json.dumps([sys.executable, os.path.join(HERE, "scripts", "fake_claude.py")]),
                  PYTHONIOENCODING="utf-8")
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]
import claude_web as cw  # noqa: E402

cw.ROOTS_PROMPTED = True
for name in ("Charlote", "MAIA", "Lowtax"):
    d = os.path.join(data, "projetos", name)
    os.makedirs(d, exist_ok=True)
    key = f"{d}::s1"
    cw.S.paths[key] = d
    cw.S.labels[cw.norm(d)] = name
    cw.S.busy[key] = False
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
