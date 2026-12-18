"""P10.1.8 - servidor DESCARTÁVEL com Claude REAL (assinatura, sem API paga) para UMA validação sintética do fluxo
Brain -> aba Claude Code -> resposta -> relatório ao Brain. Projeto descartável em <data>_proj. Nada do Órbita real é tocado.
  python scripts/p1018_real_server.py --port 8818 --data C:\\tmp\\p1018data
"""
import argparse, json, os, sys, tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8818)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = a.data or tempfile.mkdtemp(prefix="p1018data_")
os.makedirs(data, exist_ok=True)
for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):      # nunca API paga / sem fallback
    os.environ.pop(v, None)
os.environ.pop("ORBITA_BRAIN_CLAUDE_CMD", None)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN="p1018token", CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="", PYTHONIOENCODING="utf-8")
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]
import claude_web as cw  # noqa: E402

cw.ROOTS_PROMPTED = True
roots = data.rstrip("\\/") + "_proj"
d = os.path.join(roots, "SinteticoP1018")
os.makedirs(d, exist_ok=True)
cw.S.labels[cw.norm(d)] = "SinteticoP1018"
cw.S.session_meta[f"{d}::old"] = {"path": d, "created_at": 1, "last_active": 1, "name": "SinteticoP1018"}
cw._allowed_open_roots = lambda: [roots]
json.dump({"token": cw.TOKEN, "data": data, "port": a.port, "project": d}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
