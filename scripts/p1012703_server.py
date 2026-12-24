"""P10.1.27.3 - servidor de teste da central de mensagens: dados descartáveis, porta própria (>=8770), SEM IA real.
O motor é FALSO: responde com um bloco orbita-mensagem (cercas de código, multilinha) quando o pedido contém "sugira".
"""
import argparse
import json
import os
import sys
import tempfile
import time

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
from cw.obrain import kb as K  # noqa: E402

cw.ROOTS_PROMPTED = True


MOCK_REPLY = ("Segue uma sugestão para você enviar.\n\n````orbita-mensagem\nPara: Ana Silva\nCanal: e-mail\nAssunto: Prazo da entrega\n---\n"
              "Olá Ana,\n\nSegue o trecho:\n\n```py\ndef f(x):\n    return x\n```\n\nPodemos fechar sexta?\n\nAbraço\n````\n")


class Mock(eng.Engine):
    id, label = "claude", "Claude (MOCK de teste)"
    calls = []

    def available(self):
        return True, ""

    async def complete(self, system, prompt, *, timeout=120):
        Mock.calls.append(prompt)
        p = prompt.lower()
        if "bloco texto" in p:
            return eng.EngineResult(True, model="mock", text="Aqui está:\n\n```text\nOi Alexandra, tudo bem? Pode confirmar o pagamento?\n```\n\nE o comando:\n\n```bash\nnpm run build\n```\n")
        if "revise" in p:
            return eng.EngineResult(True, model="mock", text=MOCK_REPLY.replace("Podemos fechar sexta?", "Podemos fechar sexta às 10h?"))
        if "sugira" in p:
            return eng.EngineResult(True, model="mock", text=MOCK_REPLY)
        return eng.EngineResult(True, model="mock", text="Entendido.")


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
svc = cw._obrain_service()
base = os.path.join(data, "base")
svc.sync_projects([{"path": os.path.join(data, "projetos", n), "name": n} for n in ("Charlote", "MAIA")])
if not svc.load_cfg()["bases"]:           # primeira subida; num reinício a configuração persistida é reaproveitada
    K.init_kb(base, "Base", "personal")
    bid = svc.add_base(base, "Base", "personal")["base"]["id"]
    for n in ("Charlote", "MAIA"):
        svc.associate(os.path.join(data, "projetos", n), bid, n.lower(), title=n)
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
