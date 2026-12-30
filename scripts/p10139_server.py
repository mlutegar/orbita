"""P10.1.39 — servidor de teste: 35 projetos sintéticos, motor MOCK (sem IA real), DATA_DIR descartável, porta própria (NUNCA 8765).

  python scripts/p10139_server.py --port 8771 --data C:\\tmp\\p10139data
"""
import argparse
import json
import os
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8771)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
if a.port == 8765:
    raise SystemExit("8765 é do Órbita; use outra porta")
data = a.data or tempfile.mkdtemp(prefix="p10139data_")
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

cw.ROOTS_PROMPTED = True


class Mock(eng.Engine):
    id, label = "claude", "Claude (MOCK de teste)"

    def available(self):
        return True, ""

    async def complete(self, system, prompt, *, timeout=120):
        import re
        if "RESULTADO DAS CONSULTAS" in prompt:
            heads = re.findall(r"\[(?:READ|FIND|GREP|PROJECT|KB|LIST)\] [^\n]*", prompt.split("RESULTADO DAS CONSULTAS", 1)[1])
            body = prompt.split("RESULTADO DAS CONSULTAS", 1)[1]
            seen = "CONTEUDO-DO-PROJ01" if "CONTEUDO-DO-PROJ01" in body else "sem-conteudo"
            return eng.EngineResult(True, model="mock", text=f"Resultado ({seen}):\n\n" + "\n".join("- " + h for h in heads))
        if "[[CONSULTA" in prompt:
            spec = prompt.rsplit("[[CONSULTA", 1)[1].rsplit("]]", 1)[0].strip()
            return eng.EngineResult(True, model="mock", text="Vou conferir.\n\n```orbita-consulta\n" + spec + "\n```")
        return eng.EngineResult(True, model="mock", text="Entendido.")


reg = eng.Registry()
reg.register(Mock())
cw._OB_ENGINES = reg
cw._OB_SVC = None

for i in range(35):
    name = f"Proj{i:02d}" if i != 1 else "Proj01"
    d = os.path.join(data, "projetos", name)
    os.makedirs(d, exist_ok=True)
    key = f"{d}::s1"
    cw.S.paths[key] = d
    cw.S.labels[cw.norm(d)] = name
    cw.S.busy[key] = False
    cw.emit(key, {"type": "user", "text": f"Resuma {name}."})
    cw.emit(key, {"type": "assistant", "text": f"Resumo simulado de {name}."})
    open(os.path.join(d, "notas.md"), "w", encoding="utf-8").write(f"# Notas\nCONTEUDO-DO-{name.upper()}\n")
    open(os.path.join(d, ".env"), "w", encoding="utf-8").write("TOKEN=segredo-sintetico-123456\n")
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
