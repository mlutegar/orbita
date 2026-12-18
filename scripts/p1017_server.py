"""P10.1.7 - servidor de teste do Brain + ABAS SIMULADAS (nenhuma IA real).

Brain: CLI FALSO (scripts/fake_claude.py). Abas de execução: open_session/run_send SIMULADOS (nada de Claude Code real); o texto que
"chegaria" à aba é gravado em <data>/sent.jsonl para o E2E conferir a integridade do prompt.
  python scripts/p1017_server.py --port 8817 --data C:\\tmp\\p1017data
"""
import argparse
import asyncio
import json
import os
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8817)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = a.data or tempfile.mkdtemp(prefix="p1017data_")
os.makedirs(data, exist_ok=True)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN=os.environ.get("CLAUDE_WEB_TOKEN") or "p1011token",
                  CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="", FAKE_CLAUDE_HOME=os.path.join(data, "fakehome"),
                  ORBITA_BRAIN_CLAUDE_CMD=json.dumps([sys.executable, os.path.join(HERE, "scripts", "fake_claude.py")]),
                  PYTHONIOENCODING="utf-8")
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]
import claude_web as cw  # noqa: E402

cw.ROOTS_PROMPTED = True
SENT = os.path.join(data, "sent.jsonl")
roots = data.rstrip("\\/") + "_proj"      # fora da pasta de dados do Órbita (que é protegida)
for name in ("Charlote", "MAIA", "Lowtax", "Ginasio", "Zeta", "Omega", "Delta"):
    d = os.path.join(roots, name)
    os.makedirs(d, exist_ok=True)
    cw.S.labels[cw.norm(d)] = name
    if name in ("Charlote", "MAIA"):                 # só estes têm aba aberta; os demais só existem no histórico
        key = f"{d}::s1"
        cw.S.paths[key] = d
        cw.S.busy[key] = False
    else:
        cw.S.session_meta[f"{d}::old"] = {"path": d, "created_at": 1, "last_active": 1, "name": name}
cw._allowed_open_roots = lambda: [roots]
cw._claude_cli_available = lambda: True


async def fake_open_session(cwd, session_id=None, reset=False, lazy=False):
    key = f"{cw.norm(cwd)}::{session_id}"
    cw.S.paths[key] = cwd
    cw.S.busy[key] = False
    cw.S.transcripts[key] = [{"type": "sys", "text": "Pronto (aba simulada)."}]
    cw.register_session_meta(key, cwd, cw.proj_name_for_key(key))
    cw.broadcast({"type": "load", "key": key, "name": cw.proj_name_for_key(key), "path": cwd, "backend": "claude", "items": cw._hello_items(key),
                  "busy": False, "claude_model": "sim"})


async def fake_run_send(agent_text, key, **kw):
    with open(SENT, "a", encoding="utf-8") as f:
        f.write(json.dumps({"key": key, "path": cw.S.paths.get(key), "text": agent_text}, ensure_ascii=False) + "\n")
    cw.emit(key, {"type": "user", "text": agent_text[:200]})
    await asyncio.sleep(0.2)
    cw.emit(key, {"type": "assistant", "text": "Relatório simulado: tarefa concluída com 3 arquivos alterados. Testes: 10 passaram."})


cw.open_session = fake_open_session
cw.run_send = fake_run_send
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
