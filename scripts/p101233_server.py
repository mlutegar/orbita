"""P10.1.33 - servidor de teste (derivado do p10112_server): + transcrições sintéticas do Claude Code e sessões retomáveis.

Idêntico ao do P10.1.12 (executor SIMULADO pelo run_send real; Brain com CLI FALSO; nenhuma IA real), mais:
  * HOME/USERPROFILE e CLAUDE_PROJECTS_DIR dentro de --data (nunca toca em ~/.claude real);
  * cada query() recebe um ID de sessão (set_claude_session_id, como o init do CLI) e grava a transcrição .jsonl como o Claude Code faz;
  * POST /__sim/open {path}  -> abre uma aba nova (key devolvida);  POST /__sim/transcript_final {key, text} -> grava só a resposta final na transcrição
    (o agente "terminou", mas o Órbita não chegou a registrar o ResultMessage: usado para a recuperação de relatório).

P10.1.12 - servidor de teste: Brain com CLI FALSO + EXECUTOR SIMULADO que passa pelo run_send REAL do Órbita (eventos, RunTracker, cancelamento,
gancho de desfecho). Nenhuma IA real. A "aba de execução" usa um cliente falso do Claude Code controlado por /__sim/*:

  POST /__sim/text   {key, text}                    -> trecho de resposta do agente
  POST /__sim/tool   {key, name, input}             -> uso de ferramenta (o comando NÃO deve aparecer na interface)
  POST /__sim/toolend{key}                          -> ferramenta terminou
  POST /__sim/perm   {key, on}                      -> pedido de autorização pendente / resolvido (evento 'permission')
  POST /__sim/finish {key, result, error?}          -> ResultMessage final (result) e fim do turno ; sem result = sem resposta final
  GET  /__sim/state                                 -> prompts recebidos (sent), execuções
  python scripts/p10112_server.py --port 8821 --data C:\\tmp\\p10112data
"""
import argparse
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
os.environ.update(HOME=os.path.join(data, "home"), USERPROFILE=os.path.join(data, "home"), CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN=os.environ.get("CLAUDE_WEB_TOKEN") or "p1011token",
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
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock, ToolUseBlock, UserMessage, ToolResultBlock  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402
from starlette.routing import Route  # noqa: E402

cw.ROOTS_PROMPTED = True
cw.CLAUDE_PROJECTS_DIR = os.path.join(data, "claude_home", "projects")          # transcrições SINTÉTICAS (nunca ~/.claude real)
os.makedirs(cw.CLAUDE_PROJECTS_DIR, exist_ok=True)
from cw.obrain import session_state as _ss  # noqa: E402
SIDS = {}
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
cw._claude_cli_available = lambda: True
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

    def _tx(self, entry):
        sid = (cw.S.session_meta.get(self.key) or {}).get("claude_session_id")
        if not sid:
            return
        d = os.path.join(cw.CLAUDE_PROJECTS_DIR, _ss.encode_cwd(cw.S.paths.get(self.key) or ""))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, sid + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    async def query(self, text):
        if not (cw.S.session_meta.get(self.key) or {}).get("claude_session_id"):
            SIDS[self.key] = SIDS.get(self.key) or ("sess-sim-%s" % os.urandom(5).hex())
            cw.set_claude_session_id(self.key, SIDS[self.key])                  # o "init" do CLI traz o ID da sessão cedo
        self._tx({"type": "user", "message": {"role": "user", "content": text}, "cwd": cw.S.paths.get(self.key)})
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

    async def interrupt(self):
        self.interrupted = True
        Q[self.key].put_nowait(END)

    async def disconnect(self):
        pass


async def fake_open_session(cwd, session_id=None, reset=False, lazy=False):
    key = f"{cw.norm(cwd)}::{session_id}"
    cw.S.paths[key] = cwd
    cw.S.busy[key] = False
    cw.S.clients[key] = SimClient(key)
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
    if act == "perm":
        if b.get("on"):
            cw.broadcast({"type": "permission", "id": "perm_sim", "name": "Bash", "summary": "comando sintético", "key": key})
        else:
            cw.broadcast({"type": "permission_done", "key": key, "id": "perm_sim"})
        return JSONResponse({"ok": True})
    if act == "open":
        short = os.urandom(4).hex()
        await fake_open_session(b["path"], session_id=short)
        return JSONResponse({"ok": True, "key": "%s::%s" % (cw.norm(b["path"]), short)})
    if act == "transcript_final":
        cw.S.clients[key]._tx({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": b["text"]}], "stop_reason": "end_turn"}})
        return JSONResponse({"ok": True})
    if q is None:
        return JSONResponse({"ok": False, "error": "sem execução ativa", "key": key}, status_code=409)
    if act == "text":
        cw.S.clients[key]._tx({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": b["text"]}], "stop_reason": None}})
        q.put_nowait(AssistantMessage(content=[TextBlock(text=b["text"])], model="claude-sonnet-5-5"))
    elif act == "tool":
        q.put_nowait(AssistantMessage(content=[ToolUseBlock(id=b.get("id", "tu1"), name=b.get("name", "Bash"), input=b.get("input", {}))], model="claude-sonnet-5-5"))
    elif act == "toolend":
        q.put_nowait(UserMessage(content=[ToolResultBlock(tool_use_id=b.get("id", "tu1"), content="ok")]))
    elif act == "finish":
        if b.get("error"):
            q.put_nowait(AssistantMessage(content=[TextBlock(text="API Error: 500 simulado")], model="x", error="server_error"))
        elif "result" in b:
            cw.S.clients[key]._tx({"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": b["result"]}], "stop_reason": "end_turn"}})
            q.put_nowait(ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1, session_id=(cw.S.session_meta.get(key) or {}).get("claude_session_id") or "sess-sim",
                                       total_cost_usd=0.0, usage=None, result=b["result"]))
        q.put_nowait(END)
    return JSONResponse({"ok": True})


cw.app.router.routes.insert(0, Route("/__sim/{act}", sim, methods=["GET", "POST"]))
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
if os.environ.get("ORBITA_PERF_TRACE"):          # P10.1.12.2: instrumentação opcional (só benchmark; não altera o app)
    import p101222_trace
    p101222_trace.install(cw)
cw._main_guarded()
