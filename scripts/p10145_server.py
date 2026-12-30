"""P10.1.45 - servidor de teste: o do P10.1.12 (run_send REAL, motor SIMULADO) + tarefas em segundo plano, turno automático e falhas de envio.
Nenhuma IA real. Extras: POST /__sim/bgstart {key} | bgend {key} | mode {open: ok|nocli|noclient}.
  python scripts/p10145_server.py --port 8871 --data C:\\tmp\\p10145data
"""
import argparse
import os as _o
_o.environ.setdefault("ORBITA_SEND_DEADLINE_S", "8")
_o.environ.setdefault("ORBITA_WORK_GRACE_S", "2")
import asyncio
import json
import os
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8821)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
data = a.data or tempfile.mkdtemp(prefix="p10112data_")
os.makedirs(data, exist_ok=True)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN=os.environ.get("CLAUDE_WEB_TOKEN") or "p1011token",
                  CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="", FAKE_CLAUDE_HOME=os.path.join(data, "fakehome"),
                  ORBITA_BRAIN_CLAUDE_CMD=json.dumps([sys.executable, os.path.join(HERE, "scripts", "fake_claude.py")]),
                  PYTHONIOENCODING="utf-8")
sys.path.insert(0, HERE)
# P10.1.12.2: o servidor de teste NUNCA usa credenciais reais herdadas do ambiente do usuário (chaves de API, tokens, segredos): um /api/models
# chegou a consultar a OpenAI de verdade com OPENAI_API_KEY. Só sobra o token do próprio teste (CLAUDE_WEB_TOKEN).
for _k in [k for k in os.environ if any(w in k.upper() for w in ("API_KEY", "AUTH_TOKEN", "SECRET", "PASSWORD", "BOT_TOKEN", "ACCESS_TOKEN"))
           and k not in ("CLAUDE_WEB_TOKEN",)]:
    os.environ.pop(_k, None)
# P10.1.12.2: o tópico ntfy padrão do app é o do proprietário (push real no celular). Em teste NUNCA se fala com ele: por padrão fica DESLIGADO;
# ORBITA_BENCH_NTFY=blackhole  -> servidor local que aceita a conexão e nunca responde (rede sem rota: cada envio prende o chamador até o timeout);
# ORBITA_BENCH_NTFY=fast       -> servidor local que responde 200 na hora (rede saudável).
_ntfy = os.environ.get("ORBITA_BENCH_NTFY", "off")
_cfg = {"ntfy_topic": "", "ntfy_server": "http://127.0.0.1:9"}
if _ntfy in ("blackhole", "fast"):
    import socket
    import threading
    _ls = socket.socket()
    _ls.bind(("127.0.0.1", 0))
    _ls.listen(512)
    _held = []

    def _tarpit():
        while True:
            c, _ = _ls.accept()
            if _ntfy == "fast":
                try:
                    c.recv(65536)
                    c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}")
                except OSError:
                    pass
                c.close()
            else:
                _held.append(c)          # nunca responde; o cliente desiste pelo próprio timeout
    threading.Thread(target=_tarpit, daemon=True).start()
    _cfg = {"ntfy_topic": "bench-sintetico", "ntfy_server": ("https" if _ntfy == "blackhole" else "http") + f"://127.0.0.1:{_ls.getsockname()[1]}"}
json.dump(_cfg, open(os.path.join(data, "claude_web_config.json"), "w", encoding="utf-8"))
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]
import claude_web as cw  # noqa: E402
from claude_agent_sdk import AssistantMessage, ResultMessage, SystemMessage, TextBlock, ToolUseBlock, UserMessage, ToolResultBlock  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402
from starlette.routing import Route  # noqa: E402

cw.ROOTS_PROMPTED = True
SENT = os.path.join(data, "sent.jsonl")
roots = data.rstrip("\\/") + "_proj"
for name in ("Charlote", "MAIA", "Lowtax", "Ginasio"):
    d = os.path.join(roots, name)
    os.makedirs(d, exist_ok=True)
    cw.S.labels[cw.norm(d)] = name
    if name in ("Charlote", "MAIA"):
        key = f"{d}::s1"
        cw.S.paths[key] = d
        cw.S.busy[key] = False
    else:
        cw.S.session_meta[f"{d}::old"] = {"path": d, "created_at": 1, "last_active": 1, "name": name}
cw._allowed_open_roots = lambda: [roots]
cw._claude_cli_available = lambda: MODE["open"] != "nocli"
cw._session_cli = lambda: ("/fake/claude", "externo")
cw._cli_version = lambda p, fresh=False: "2.1.337"
cw._build_fixed_context_prefix = lambda *a, **k: ""
cw.claude_model_for_key = lambda k: "claude-sonnet-5-5"

Q = {}          # key -> asyncio.Queue de mensagens do "agente"
END = object()


class SimClient(cw.ClaudeSDKClient):
    def __init__(self, key):
        self.key = key
        self.queries = []
        self.interrupted = False
        self._transport = type("T", (), {"_process": type("P", (), {"returncode": None})()})()

    async def query(self, text):
        self.queries.append(text)
        with open(SENT, "a", encoding="utf-8") as f:
            f.write(json.dumps({"key": self.key, "path": cw.S.paths.get(self.key), "text": text}, ensure_ascii=False) + "\n")
        Q[self.key] = asyncio.Queue()

    async def receive_response(self):
        q = Q[self.key]
        while True:
            m = await q.get()
            if m is END:
                return
            yield m

    async def receive_messages(self):
        while True:
            m = await Q[self.key].get()
            if m is not END:
                yield m

    async def interrupt(self):
        self.interrupted = True
        Q[self.key].put_nowait(END)

    async def disconnect(self):
        pass


MODE = {"open": "ok"}


async def fake_open_session(cwd, session_id=None, reset=False, lazy=False):
    key = f"{cw.norm(cwd)}::{session_id}"
    cw.S.paths[key] = cwd
    cw.S.busy[key] = False
    cw.S.clients[key] = None if MODE["open"] == "noclient" else SimClient(key)
    cw.S.transcripts[key] = [{"type": "sys", "text": "Pronto (aba simulada)."}]
    cw.register_session_meta(key, cwd, cw.proj_name_for_key(key))
    cw.broadcast({"type": "load", "key": key, "name": cw.proj_name_for_key(key), "path": cwd, "backend": "claude", "items": cw._hello_items(key),
                  "busy": False, "claude_model": "claude-sonnet-5-5"})


cw.open_session = fake_open_session


async def sim(request):
    act = request.path_params["act"]
    if act == "state":
        sent = [json.loads(l) for l in open(SENT, encoding="utf-8")] if os.path.exists(SENT) else []
        return JSONResponse({"sent": sent, "tabs": list(cw.S.paths), "busy": {k: v for k, v in cw.S.busy.items() if v}})
    b = await request.json()
    key = b.get("key") or next((k for k in reversed(list(cw.S.paths)) if k in Q), "")
    q = Q.get(key)
    if act == "mode":
        MODE["open"] = b.get("open") or "ok"
        return JSONResponse({"ok": True})
    if act == "perm":
        if b.get("on"):
            cw.broadcast({"type": "permission", "id": "perm_sim", "name": "Bash", "summary": "comando sintético", "key": key})
        else:
            cw.broadcast({"type": "permission_done", "key": key, "id": "perm_sim"})
        return JSONResponse({"ok": True})
    if q is None:
        return JSONResponse({"ok": False, "error": "sem execução ativa", "key": key}, status_code=409)
    if act == "text":
        q.put_nowait(AssistantMessage(content=[TextBlock(text=b["text"])], model="claude-sonnet-5-5"))
    elif act == "tool":
        q.put_nowait(AssistantMessage(content=[ToolUseBlock(id=b.get("id", "tu1"), name=b.get("name", "Bash"), input=b.get("input", {}))], model="claude-sonnet-5-5"))
    elif act == "toolend":
        q.put_nowait(UserMessage(content=[ToolResultBlock(tool_use_id=b.get("id", "tu1"), content="ok")]))
    elif act == "bgstart":
        q.put_nowait(AssistantMessage(content=[ToolUseBlock(id="tubg", name="Bash", input={"command": "pytest -q", "run_in_background": True})], model="claude-sonnet-5-5"))
        q.put_nowait(SystemMessage(subtype="task_started", data={"task_id": "bg1", "tool_use_id": "tubg", "description": "Suíte completa", "task_type": "local_bash"}))
    elif act == "bgend":
        q.put_nowait(SystemMessage(subtype="task_notification", data={"task_id": "bg1", "status": "completed", "summary": "completed (exit code 0)"}))
    elif act == "finish":
        if b.get("error"):
            q.put_nowait(AssistantMessage(content=[TextBlock(text="API Error: 500 simulado")], model="x", error="server_error"))
        elif "result" in b:
            q.put_nowait(ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1, session_id="sess-sim",
                                       total_cost_usd=0.0, usage=None, result=b["result"]))
        q.put_nowait(END)
    return JSONResponse({"ok": True})


cw.app.router.routes.insert(0, Route("/__sim/{act}", sim, methods=["GET", "POST"]))
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
if os.environ.get("ORBITA_PERF_TRACE"):          # P10.1.12.2: instrumentação opcional (só benchmark; não altera o app)
    import p101222_trace
    p101222_trace.install(cw)
cw._main_guarded()
