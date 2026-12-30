"""P10.1.42 - servidor de teste: Órbita REAL, porta própria (>=8770), HOME e dados DESCARTÁVEIS, só arquivos sintéticos.

  python frontend/e2e/p10-1-42/server.py --port 8871 --base <pasta temporária vazia>
"""
import argparse
import json
import os
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8871)
ap.add_argument("--base", required=True)
a, _ = ap.parse_known_args()
if a.port < 8770:
    raise SystemExit("use uma porta >= 8770 (a 8765 pertence ao Órbita instalado)")
base = os.path.realpath(a.base)
home, data = os.path.join(base, "home"), os.path.join(base, "data")
proj, saidas = os.path.join(home, "Projetos", "app-demo"), os.path.join(home, "Saidas")
for d in (data, os.path.join(proj, "prints"), os.path.join(proj, "docs"), saidas):
    os.makedirs(d, exist_ok=True)
HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY"):
    os.environ.pop(v, None)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN="p10142token", CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="",
                  PYTHONIOENCODING="utf-8", USERPROFILE=home, HOME=home)

from PIL import Image, ImageDraw  # noqa: E402

now = time.time()
for i, color in enumerate([(200, 60, 60), (60, 160, 90), (70, 100, 210), (190, 140, 40)]):
    p = os.path.join(proj, "prints", f"tela-{i + 1}.png")
    im = Image.new("RGB", (900, 620), color)
    ImageDraw.Draw(im).text((40, 40), f"PRINT SINTETICO {i + 1}", fill=(255, 255, 255))
    im.save(p)
    os.utime(p, (now - 1000 + i * 100, now - 1000 + i * 100))      # tela-4 é a mais recente
Image.new("RGB", (400, 700), (40, 40, 60)).save(os.path.join(saidas, "saida-mobile.png"))
os.utime(os.path.join(saidas, "saida-mobile.png"), (now - 5000, now - 5000))
with open(os.path.join(proj, "docs", "relatorio.md"), "w", encoding="utf-8") as f:
    f.write("# Relatório sintético\n\n- item um\n")
with open(os.path.join(proj, ".env"), "w") as f:
    f.write("NAO=APARECER\n")
with open(os.path.join(data, "claude_web_config.json"), "w", encoding="utf-8") as f:
    json.dump({"project_folders": [proj], "scan_roots_prompted": True}, f)

sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window", "--no-tray"]
import claude_web as cw  # noqa: E402

cw.ROOTS_PROMPTED = True
cw._main_guarded()
