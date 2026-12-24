"""P10.1.26.1 - servidor REAL do Órbita com executor SIMULADO: dados descartáveis, porta própria (>=8770), SEM Claude real e SEM API paga.

  python scripts/p101261_server.py --port 8870 --data <pasta temporária> [--tabs 456] [--static <dist alternativo>] [--stream]

--tabs    históricos sintéticos (~40 KB cada: 456 abas ~ 18 MB, o tamanho medido no ambiente afetado)
--stream  uma aba "ocupada" emite texto continuamente (suja os históricos, como uma resposta longa de verdade)
Rota extra (só aqui): GET /__p101261/idle_turn dispara o fim de um turno automático pela escuta ociosa (código real de _idle_listen).
"""
import argparse
import asyncio
import json
import os
import sys
import tempfile
import time

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8870)
ap.add_argument("--data", default="")
ap.add_argument("--tabs", type=int, default=0)
ap.add_argument("--static", default="")
ap.add_argument("--stream", action="store_true")
a, _ = ap.parse_known_args()
if a.port == 8765:
    raise SystemExit("a porta 8765 pertence ao Órbita instalado")
data = a.data or tempfile.mkdtemp(prefix="p101261_")
os.makedirs(data, exist_ok=True)
for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY"):
    os.environ.pop(v, None)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN="p101261token", CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="", PYTHONIOENCODING="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]
import claude_web as cw  # noqa: E402
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock  # noqa: E402

cw.ROOTS_PROMPTED = True


def result():
    return ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1, session_id="sim")


class Sim(cw.ClaudeSDKClient):
    """Executor simulado: responde na hora; `[[LONGO n]]` segura o turno por n segundos."""

    def __init__(self):
        self.q, self._stop = "", asyncio.Event()
        self._transport = type("T", (), {"_process": None})()

    async def query(self, text):
        self.q = text if isinstance(text, str) else ""

    async def receive_response(self):
        yield AssistantMessage(content=[TextBlock(text="resposta simulada")], model="claude-sonnet-5-5")
        if "[[LONGO" in self.q:
            try:
                await asyncio.wait_for(self._stop.wait(), float(self.q.split("[[LONGO")[1].split("]]")[0]))
            except asyncio.TimeoutError:
                pass
        yield result()

    async def receive_messages(self):
        yield AssistantMessage(content=[TextBlock(text="reação automática")], model="claude-sonnet-5-5")
        yield result()

    async def interrupt(self):
        self._stop.set()

    async def disconnect(self):
        self._stop.set()


roots = data.rstrip("\\/") + "_proj"
keys = {}
for name in ("Livre", "Ocupada", "Nova"):
    d = os.path.join(roots, name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "package.json"), "w").write("{}")
    if name != "Nova":
        k = keys[name] = f"{cw.norm(d)}::{name.lower()}"
        cw.S.paths[k] = d
        cw.S.labels[cw.norm(d)] = name
        cw.S.busy[k] = False
cw._allowed_open_roots = lambda: [roots]
cw._claude_cli_available = lambda: True
cw._session_cli = lambda: ("fake-claude", "externo")
cw._cli_version = lambda p, fresh=False: "2.1.337"
OPENS = []


async def fake_open(cwd, session_id=None, reset=False, fork_claude_id=None, lazy=False):
    key = f"{cw.norm(cwd)}::{session_id}" if session_id else cw.norm(cwd)
    OPENS.append(key)
    cw.S.paths[key] = cwd
    cw.S.busy.setdefault(key, False)
    cw.S.clients[key] = Sim()
    return cw.S.clients[key]


cw.open_session = fake_open
blob = "texto sintetico com acentuação e \"aspas\" " * 5
for i in range(a.tabs):
    cw.S.transcripts[f"sintetico-{i}"] = [{"type": "assistant" if j % 2 else "user", "text": blob, "ts": 1.0, "id": f"{i}-{j}", "seq": j} for j in range(150)]


async def ctl(request):
    act = request.path_params["act"]
    if act == "idle_turn":
        cw.S.clients[keys["Ocupada"]] = Sim()
        cw.mark_transcripts_dirty()
        t = time.perf_counter()
        await cw._idle_listen(keys["Ocupada"])
        return cw.JSONResponse({"ms": (time.perf_counter() - t) * 1000})
    return cw.JSONResponse({"keys": keys, "opens": OPENS, "paths": len(cw.S.paths), "sse": len(cw.S.subscribers), "sse_connects": cw._SSE_CONNECTS,
                            "loop": cw.LOOP_MON.snapshot() if cw.LOOP_MON else None, "nova": os.path.join(roots, "Nova")})


async def boot():
    cw.SCAN_ROOTS = cw.PROJECT_FOLDERS = [roots]
    cw.S.recents = [os.path.join(roots, "Nova")]      # nunca varre as pastas reais do usuário
    for k in keys.values():
        cw.S.clients[k] = Sim()
    n = 0
    while a.stream:
        n += 1
        cw.emit(keys["Ocupada"], {"type": "assistant", "text": f"trecho {n}"})
        cw.mark_transcripts_dirty()
        await asyncio.sleep(0.25)


cw.app.router.routes.insert(0, cw.Route("/__p101261/{act}", ctl))
import cw.loop_monitor as _lm  # noqa: E402
_start = _lm.LoopMonitor.start


def start(self, loop=None):          # gancho de boot: o loop do servidor já existe quando o vigia sobe
    _start(self, loop)
    asyncio.get_event_loop().create_task(boot())


_lm.LoopMonitor.start = start
if a.static:                        # --static <pasta que contém index.html e assets/>: compara o frontend de antes com o de depois
    alt = os.path.abspath(a.static)
    cw._HERE = os.path.dirname(alt)
    assert os.path.basename(alt) == "static", "a pasta precisa se chamar 'static'"
    for r in cw.app.router.routes:
        if getattr(r, "path", "") == "/assets":
            r.app.directory = os.path.join(alt, "assets")
            r.app.all_directories = [r.app.directory]
json.dump({"token": cw.TOKEN, "data": data, "port": a.port, "pid": os.getpid()}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
