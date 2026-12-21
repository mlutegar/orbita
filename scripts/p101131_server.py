"""P10.1.13.1 - servidor de evidências do ditado universal (Brain + abas): Whisper LOCAL REAL (modelo base), sem Claude real.

  python scripts/p101113_server.py --port 8841 --data C:\\tmp\\p101113data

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
data = a.data or tempfile.mkdtemp(prefix="p101113data_")
os.makedirs(data, exist_ok=True)
os.environ["CLAUDE_WEB_DATA_DIR"] = data
os.environ["CLAUDE_WEB_TOKEN"] = os.environ.get("CLAUDE_WEB_TOKEN") or "p101token"
os.environ["CLAUDE_WEB_PORT"] = str(a.port)
os.environ.setdefault("CLAUDE_WEB_HIDE_TOKEN", "")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]

import claude_web as cw  # noqa: E402
from cw.obrain import engine as eng  # noqa: E402
from cw.obrain import voice as V  # noqa: E402

cw.ROOTS_PROMPTED = True


class Mock(eng.Engine):
    id, label = "claude", "Claude (MOCK de teste)"
    calls = []

    def available(self):
        return True, ""

    async def complete(self, system, prompt, *, timeout=120):
        Mock.calls.append(prompt)
        return eng.EngineResult(True, model="mock", text="Entendido.")


# motor de voz REAL (Whisper local, modelo base já em disco); nada é substituído
reg = eng.Registry()
reg.register(Mock())
cw._OB_ENGINES = reg
cw._OB_SVC = None

for name in ("Charlote", "MAIA"):
    d = os.path.join(data, "projetos", name)
    os.makedirs(d, exist_ok=True)
    key = f"{d}::s1"
    cw.S.paths[key] = d
    cw.S.labels[cw.norm(d)] = name
    cw.S.busy[key] = False
    cw.emit(key, {"type": "user", "text": f"Resuma {name}."})
    cw.emit(key, {"type": "assistant", "text": f"Resumo simulado de {name}."})
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
