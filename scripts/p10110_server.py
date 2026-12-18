"""P10.1.10 (baseado no do P10.1) - servidor de teste do Órbita Brain: dados descartáveis, porta própria, SEM Claude real.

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
    id, label = "claude", "Claude (MOCK de teste)"

    def available(self):
        return True, ""

    async def complete(self, system, prompt, *, timeout=120):
        if a.fail or os.path.exists(os.path.join(data, "FAIL")):
            return eng.EngineResult(False, code="usage_limit", message="Limite de uso do plano atingido (simulado).", retryable=True)
        return eng.EngineResult(True, model="mock", text=(
            "## Plano proposto\n\nAnalisei o anexo [anexo:att_demo1234567890ab] e o contexto recuperado. Resumo:\n\n"
            "1. **Investigar** os logs do login.\n2. **Validar** o cache de sessão.\n3. Revisar com o time.\n\n"
            "### Cronograma\n\n| Etapa | Responsável | Prazo | Observação |\n|---|---|---|---|\n| Logs | Time A | 2 dias | coletar amostras de produção |\n"
            "| Cache | Time B | 3 dias | comparar TTLs |\n\n- [x] Contexto lido\n- [ ] Prompt revisado\n\n> Decisão pendente de homologação.\n\n"
            "```py\nprint('ok')\n```\n\nVeja [a documentação](https://example.com) e [perigo](javascript:alert(1)). <script>window.__xss=1</script> "
            "<img src=x onerror=\"window.__xss=2\">\n\n"
            "```orbita-memory\n[{\"kind\":\"decision\",\"text\":\"Migrar o banco só depois da homologação\"},"
            "{\"kind\":\"hypothesis\",\"text\":\"A lentidão vem do cache de sessão\"},"
            "{\"kind\":\"context\",\"text\":\"Valor do contrato com o cliente: R$ 9000\"}]\n```\n\n"
            "```orbita-prompt\nObjetivo: Investigar a lentidão do login\nTítulo: Investigação da lentidão\nAnalise os logs do login e proponha um plano.\n"
            "Não faça deploy.\n" + ("Linha longa de detalhe do prompt para testar a quebra de linha sem rolagem horizontal. " * 3 + "\n") * 8 + "```"))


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
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
