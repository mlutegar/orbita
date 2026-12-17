"""P1.4 - servidor de teste com JANELAS REAIS (pywebview) e abas SIMULADAS.

Sobe o claude_web.py do repositorio (nao o Orbita instalado) com dados descartaveis,
porta propria e nenhum processo do Claude: as abas sao so entradas no servidor com
historico e uma simulacao de execucao (eventos busy/assistant) - nada de tarefa real.

  python scripts/p14_server.py --port 8791 --data C:\\tmp\\p14data [--tabs 4] [--sim 2.0]

Variaveis: ORBITA_WINDOW=1 (janela nativa em modo fonte), CLAUDE_WEB_TOKEN fixo.
"""
import argparse
import os
import sys
import tempfile
import threading
import time

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8791)
ap.add_argument("--data", default="")
ap.add_argument("--tabs", type=int, default=4)
ap.add_argument("--sim", type=float, default=2.0, help="segundos entre eventos simulados (0 = sem simulacao)")
ap.add_argument("--no-window", action="store_true")
ap.add_argument("--parallel", action="store_true", help="todas as abas simulam execucao ao mesmo tempo")
a, rest = ap.parse_known_args()

data = a.data or tempfile.mkdtemp(prefix="p14data_")
os.makedirs(data, exist_ok=True)
os.environ["CLAUDE_WEB_DATA_DIR"] = data
os.environ["CLAUDE_WEB_TOKEN"] = os.environ.get("CLAUDE_WEB_TOKEN") or "p14token"
os.environ["CLAUDE_WEB_PORT"] = str(a.port)
if not a.no_window:
    os.environ["ORBITA_WINDOW"] = "1"
os.environ.setdefault("CLAUDE_WEB_HIDE_TOKEN", "")
# Sem throttling de janelas encobertas (so em teste: mede a logica do app, nao o escalonador do SO)
# DevTools (CDP) das janelas reais para os testes automatizados; so em teste, so em loopback
os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--remote-debugging-port=" + os.environ.get("P14_CDP", "9333") + " --remote-debugging-address=127.0.0.1 --disable-background-timer-throttling --disable-renderer-backgrounding --disable-backgrounding-occluded-windows")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port)] + (["--no-window"] if a.no_window else [])

import claude_web as cw  # noqa: E402

cw.ROOTS_PROMPTED = True   # nao mostrar o assistente de primeiro uso
NAMES = ["Loja Virtual", "App Financeiro", "Site Institucional", "API de Pedidos", "Painel Admin", "Blog"]
keys = []
for i in range(a.tabs):
    d = os.path.join(data, "projetos", NAMES[i % len(NAMES)].replace(" ", "_") + (str(i // len(NAMES) or "")))
    os.makedirs(d, exist_ok=True)
    key = f"{d}::sim{i}"
    cw.S.paths[key] = d
    cw.S.labels[cw.norm(d)] = NAMES[i % len(NAMES)] + (f" {i // len(NAMES) + 1}" if i >= len(NAMES) else "")
    cw.S.busy[key] = False
    cw.emit(key, {"type": "user", "text": f"Resuma o estado do projeto {NAMES[i % len(NAMES)]}."})
    cw.emit(key, {"type": "assistant", "text": f"Resumo simulado do projeto {NAMES[i % len(NAMES)]}: tudo certo."})
    keys.append(key)
open(os.path.join(data, "keys.txt"), "w", encoding="utf-8").write("\n".join(keys))


def simulate_tab(k, offset):
    """Execucao simulada de UMA aba: busy -> trechos de texto -> fim, em laco (abas rodam em paralelo)."""
    time.sleep(8 + offset)
    n = 0
    while a.sim > 0:
        n += 1
        cw.S.busy[k] = True
        cw.broadcast({"type": "busy", "key": k, "busy": True})
        for j in range(5):
            time.sleep(a.sim / 5)
            cw.emit(k, {"type": "assistant", "text": f"[sim {n}.{j}] trecho simulado de execucao"})
        cw.S.busy[k] = False
        cw.broadcast({"type": "busy", "key": k, "busy": False})
        time.sleep(a.sim)


if a.sim > 0:
    for i, k in enumerate(keys):
        if a.parallel or i == 0:
            threading.Thread(target=simulate_tab, args=(k, i * a.sim / max(1, len(keys))), name=f"p14-sim{i}", daemon=True).start()

# Somente no harness de teste: derruba todas as conexoes SSE (simula perda de rede) para medir a reconexao.
from starlette.responses import JSONResponse  # noqa: E402
from starlette.routing import Route  # noqa: E402


async def _drop(request):
    if request.query_params.get("t") != cw.TOKEN:
        return JSONResponse({"error": "forbidden"}, status_code=403)
    n = 0
    for q in list(cw.S.subscribers):
        try:
            q.put_nowait({"type": "_drop"})
            n += 1
        except Exception:
            pass
    return JSONResponse({"dropped": n})


cw.app.router.routes.insert(0, Route("/__p14/drop", _drop, methods=["POST"]))

cw._main_guarded()
