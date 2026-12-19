"""P10.1.11 (baseado no do P10.1.10) - servidor de teste do Órbita Brain: dados descartáveis, porta própria, SEM Claude real.

Sobe o claude_web.py do repositório (não o Órbita instalado) com um DATA_DIR temporário, projetos sintéticos e o
motor do Brain substituído por um MOCK determinístico (responde com texto fixo e propostas). Nada sai para a rede.

  python scripts/p101_server.py --port 8801 --data C:\\tmp\\p101data [--fail]   # --fail: motor mock "indisponível"
Escreve <data>/ready.json quando pronto (tokens, caminhos).
"""
import argparse
import json
import os
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8801)
ap.add_argument("--data", default="")
ap.add_argument("--fail", action="store_true")
a, _ = ap.parse_known_args()

data = a.data or tempfile.mkdtemp(prefix="p101data_")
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
    """Motor MOCK do P10.1.11: pede consulta quando a mensagem traz [[CONSULTA ...]] e, na devolução do Órbita, ecoa os cabeçalhos recebidos."""
    id, label = "claude", "Claude (MOCK de teste)"
    calls = []

    def available(self):
        return True, ""

    async def complete(self, system, prompt, *, timeout=120):
        import asyncio
        import re
        Mock.calls.append(prompt)
        if "RESULTADO DAS CONSULTAS" in prompt:
            await asyncio.sleep(float(os.environ.get("MOCK_HOLD", "2.0")))         # janela para a interface mostrar a etapa e permitir cancelar
            heads = re.findall(r"\[(?:READ|FIND|GREP|PROJECT|KB|LIST)\] [^\n]*", prompt.split("RESULTADO DAS CONSULTAS", 1)[1])
            return eng.EngineResult(True, model="mock", text="Conferi diretamente nos arquivos:\n\n" + "\n".join("- " + h for h in heads))
        if "[[CONSULTA" in prompt:
            spec = prompt.rsplit("[[CONSULTA", 1)[1].rsplit("]]", 1)[0].strip()
            return eng.EngineResult(True, model="mock", text="Vou conferir.\n\n```orbita-consulta\n" + spec + "\n```")
        if "relatorio_p0.md" in prompt:
            return eng.EngineResult(True, model="mock", text="Li o relatório: " + ("12 testes passaram" if "12 testes passaram" in prompt else "conteúdo não recebido"))
        return eng.EngineResult(True, model="mock", text="Entendido.")


reg = eng.Registry()
reg.register(Mock())
cw._OB_ENGINES = reg
cw._OB_SVC = None

for name in ("Charlote", "MAIA", "Lowtax"):
    d = os.path.join(data, "projetos", name)
    os.makedirs(d, exist_ok=True)
    key = f"{d}::s1"
    cw.S.paths[key] = d
    cw.S.labels[cw.norm(d)] = name
    cw.S.busy[key] = False
    cw.emit(key, {"type": "user", "text": f"Resuma {name}."})
    cw.emit(key, {"type": "assistant", "text": f"Resumo simulado de {name}."})
    if name == "Charlote":
        open(os.path.join(d, "relatorio_p0.md"), "w", encoding="utf-8").write("# Relatório P0\nResultado: 12 testes passaram.\nHost: kvm8.exemplo.test\n")
        open(os.path.join(d, ".env"), "w", encoding="utf-8").write("TOKEN=segredo-sintetico-123456\n")
        os.makedirs(os.path.join(d, "raw"), exist_ok=True)
        open(os.path.join(d, "raw", "mapa.md"), "w", encoding="utf-8").write("\n".join(f"linha {i}" for i in range(1, 400)))
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
