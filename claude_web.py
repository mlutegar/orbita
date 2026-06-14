# -*- coding: utf-8 -*-
"""
Claude Web - controle o Claude do seu PC pelo NAVEGADOR do celular.

O PC roda este servidor; o celular abre o endereco (ex.: http://192.168.0.10:8765/?t=...)
e tem a mesma experiencia do app: escolher projeto, conversar, e botoes grandes
de APROVAR/NEGAR quando o Claude quer rodar algo.

Como usar:
  - Rode "Claude Web.bat" (ou: python claude_web.py)
  - O console mostra o ENDERECO com token. Abra esse endereco no celular
    (precisa estar na MESMA rede Wi-Fi; para acesso de fora, veja o LEIA-ME).

================ CONFIG ================
"""

BACKEND = "claude"
GEMINI_API_KEY = ""

PROJECT_FOLDERS = [
    r"C:\Users\mlute\gerenciar_claude_no_iphone",
]
SCAN_ROOTS = [
    r"C:\Users\mlute\PycharmProjects",
]
QUICK_PROMPTS = [
    "📱 Rode pro celular: inicie o servidor de desenvolvimento deste projeto "
    "escutando em 0.0.0.0 (todas as interfaces de rede), nao apenas localhost, "
    "para eu acessar do celular pelo Tailscale. Detecte o framework e use a flag "
    "certa (Vite/npm: npm run dev -- --host 0.0.0.0; Next.js: next dev -H 0.0.0.0; "
    "Vue CLI: --host 0.0.0.0; Create React App: defina HOST=0.0.0.0; Python "
    "http.server: --bind 0.0.0.0; uvicorn/flask: host 0.0.0.0). Quando subir, "
    "me diga a URL.",
    "💻 Rode no computador: inicie o servidor de desenvolvimento deste projeto "
    "no localhost normal (sem expor na rede), para eu acessar aqui no PC. "
    "Detecte o framework e use o comando padrao (Vite/npm: npm run dev; "
    "Next.js: next dev; Vue CLI: npm run serve; Create React App: npm start; "
    "Python http.server: python -m http.server; uvicorn/flask: host 127.0.0.1). "
    "Quando subir, me diga a URL (http://localhost:porta).",
    "continue",
    "explique o que voce acabou de fazer",
    "rode os testes",
    "faca commit das mudancas com uma boa mensagem",
    "resuma o estado atual do projeto",
]
AUTO_ALLOW_TOOLS = {"Read", "Glob", "Grep", "TodoWrite", "NotebookRead",
                    "BashOutput", "WebFetch", "WebSearch"}

# ---- Modo de aprovacao automatica -----------------------------------------
# Define o quanto o Claude pode fazer SOZINHO, sem te mandar APROVAR/NEGAR.
#   "perguntar" -> pergunta para tudo (exceto leitura). Mais seguro.
#   "edicoes"   -> aceita SOZINHO edicoes de arquivo (Edit/Write/MultiEdit);
#                  comandos de terminal e o resto ainda perguntam.
#   "tudo"      -> aceita TUDO automaticamente, sem perguntar nada.
#                  Pratico no celular, mas SEM rede de seguranca (ex: rm).
AUTO_APROVAR = "tudo"
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}

PORT = 8765
# Token de acesso (senha na URL). Fixo = a URL nao muda e voce salva nos favoritos.
# Troque por algo so seu se quiser. Deixe "" para gerar um aleatorio a cada vez.
TOKEN = "mlute-7q2x9k"

# Notificacoes PUSH no celular (ntfy) - chegam mesmo com a tela bloqueada.
# Como ligar:
#   1) Instale o app "ntfy" no iPhone (App Store, gratis).
#   2) No app, toque em + e ASSINE este mesmo topico abaixo (NTFY_TOPIC).
#   3) Pronto. Toda vez que o Claude pedir permissao ou terminar, chega push.
# Deixe NTFY_TOPIC = "" para DESLIGAR as notificacoes.
NTFY_TOPIC = "mlute-claude-7q2x9k"
NTFY_SERVER = "https://ntfy.sh"
# O que notificar:
NOTIFY_ON_PERMISSION = True   # quando o Claude pede pra rodar algo (APROVAR/NEGAR)
NOTIFY_ON_DONE = True         # quando o Claude termina de responder e te espera

# ================ FIM DA CONFIG ================

import os
import sys
import shutil
import re
import json
import base64
import socket
import asyncio
import logging
import secrets
import tempfile
import subprocess
import webbrowser
import urllib.request

from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import HTMLResponse, JSONResponse
from starlette.datastructures import UploadFile
from sse_starlette.sse import EventSourceResponse

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False
import uvicorn

try:
    from google.antigravity import Agent, LocalAgentConfig
    HAS_ANTIGRAVITY = True
except ImportError:
    HAS_ANTIGRAVITY = False

from claude_agent_sdk import (
    ClaudeSDKClient, ClaudeAgentOptions,
    AssistantMessage, TextBlock, ToolUseBlock, ToolResultBlock, ResultMessage,
    PermissionResultAllow, PermissionResultDeny,
)
try:
    from claude_agent_sdk import UserMessage
except Exception:
    UserMessage = None

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _HERE = os.getcwd()

# Pasta para arquivos anexados (imagens, etc.) — mantidos em disco para o Claude ler
UPLOAD_TMP_DIR = os.path.join(tempfile.gettempdir(), "claude_web_uploads")
os.makedirs(UPLOAD_TMP_DIR, exist_ok=True)
RECENTS_FILE = os.path.join(_HERE, "claude_web_recents.json")
TRANSCRIPTS_FILE = os.path.join(_HERE, "claude_web_transcripts.json")
USAGE_FILE = os.path.join(_HERE, "claude_web_usage.json")
MAX_RECENTS = 30
MAX_TRANSCRIPT_ITEMS = 200   # maximo de itens salvos por projeto

def load_config():
    global BACKEND, AUTO_APROVAR, NTFY_TOPIC, NTFY_SERVER
    global NOTIFY_ON_PERMISSION, NOTIFY_ON_DONE
    global PROJECT_FOLDERS, SCAN_ROOTS, QUICK_PROMPTS, GEMINI_API_KEY
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if "backend" in cfg: BACKEND = cfg["backend"]
        if "auto_aprovar" in cfg: AUTO_APROVAR = cfg["auto_aprovar"]
        if "ntfy_topic" in cfg: NTFY_TOPIC = cfg["ntfy_topic"]
        if "ntfy_server" in cfg: NTFY_SERVER = cfg["ntfy_server"]
        if "notify_on_permission" in cfg: NOTIFY_ON_PERMISSION = cfg["notify_on_permission"]
        if "notify_on_done" in cfg: NOTIFY_ON_DONE = cfg["notify_on_done"]
        if "project_folders" in cfg: PROJECT_FOLDERS = cfg["project_folders"]
        if "scan_roots" in cfg: SCAN_ROOTS = cfg["scan_roots"]
        if "quick_prompts" in cfg: QUICK_PROMPTS = cfg["quick_prompts"]
        if "gemini_api_key" in cfg: GEMINI_API_KEY = cfg["gemini_api_key"]
        if GEMINI_API_KEY:
            os.environ["GEMINI_API_KEY"] = GEMINI_API_KEY
    except Exception:
        pass

def save_config(cfg):
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    try:
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        load_config()
    except Exception:
        pass

load_config()

logging.basicConfig(
    filename=os.path.join(_HERE, "claude_web.log"), level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
log = logging.getLogger("claudeweb")

if not TOKEN:
    TOKEN = secrets.token_urlsafe(6)

URL_RE = re.compile(
    r'https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?(?:/[^\s"\')\]]*)?',
    re.I)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def tailscale_ip():
    """IP do Tailscale (100.x) - o que funciona pra acessar de fora de casa."""
    try:
        out = subprocess.run(["tailscale", "ip", "-4"], capture_output=True,
                             text=True, timeout=4)
        for line in out.stdout.splitlines():
            line = line.strip()
            if line.startswith("100."):
                return line
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            o = ip.split(".")
            if o[0] == "100" and 64 <= int(o[1]) <= 127:
                return ip
    except Exception:
        pass
    return None


LAN_IP = lan_ip()
TS_IP = tailscale_ip()
PHONE_HOST = TS_IP or LAN_IP   # endereco que o celular deve usar
PHONE_URL = f"http://{PHONE_HOST}:{PORT}/?t={TOKEN}"  # link p/ abrir ao tocar no push


def _ntfy_sync(title, message, tags, priority, click):
    """Manda 1 notificacao push pro ntfy. Roda em thread (nao trava o servidor)."""
    url = f"{NTFY_SERVER.rstrip('/')}/{NTFY_TOPIC.strip('/')}"
    req = urllib.request.Request(url, data=(message or "").encode("utf-8"),
                                 method="POST")
    # Cabecalhos HTTP so aceitam ASCII; titulo fica sem acento/emoji de proposito.
    req.add_header("Title", title)
    req.add_header("Tags", tags)
    req.add_header("Priority", priority)
    if click:
        req.add_header("Click", click)
    urllib.request.urlopen(req, timeout=8).read()


async def notify(title, message, tags="bell", priority="default", click=PHONE_URL):
    """Dispara push no celular sem bloquear o resto. Falha em silencio (so loga)."""
    if not NTFY_TOPIC:
        return
    try:
        await asyncio.to_thread(_ntfy_sync, title, message, tags, priority, click)
    except Exception:
        log.exception("erro ao enviar ntfy")


def load_recents():
    try:
        with open(RECENTS_FILE, "r", encoding="utf-8") as f:
            return [p for p in json.load(f) if isinstance(p, str) and os.path.isdir(p)]
    except Exception:
        return []


def save_recents(paths):
    try:
        with open(RECENTS_FILE, "w", encoding="utf-8") as f:
            json.dump(paths[:MAX_RECENTS], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_transcripts():
    """Carrega historicos salvos de todos os projetos."""
    try:
        with open(TRANSCRIPTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_transcripts(transcripts):
    """Persiste os historicos em disco (trunca cada projeto em MAX_TRANSCRIPT_ITEMS)."""
    try:
        out = {}
        for key, items in transcripts.items():
            # Nao salva itens de ferramenta/resultado — so o essencial pra leitura
            keep = [i for i in items if i.get("type") in ("user", "assistant", "sys", "error")]
            out[key] = keep[-MAX_TRANSCRIPT_ITEMS:]
        with open(TRANSCRIPTS_FILE, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def load_usage():
    """Carrega uso acumulado historico do disco."""
    try:
        with open(USAGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"total_usd": 0.0, "by_project": {}, "by_day": {}}


def save_usage(data):
    try:
        with open(USAGE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def all_folders():
    folders = load_recents() + list(PROJECT_FOLDERS)
    for root_dir in SCAN_ROOTS:
        if os.path.isdir(root_dir):
            for name in sorted(os.listdir(root_dir)):
                full = os.path.join(root_dir, name)
                if os.path.isdir(full):
                    folders.append(full)
    seen, out = set(), []
    for f in folders:
        key = os.path.normcase(os.path.abspath(f))
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def tool_summary(name, data):
    if name == "Bash":
        return data.get("command", "")
    if name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return data.get("file_path", "") or data.get("notebook_path", "")
    parts = []
    for k, v in data.items():
        v = str(v)
        if len(v) > 200:
            v = v[:200] + "..."
        parts.append(f"{k}: {v}")
    return "\n".join(parts)


def _result_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for it in content:
            if isinstance(it, dict):
                parts.append(str(it.get("text", it.get("content", ""))))
            else:
                parts.append(str(it))
        return "\n".join(parts)
    return str(content)


def to_phone_url(url):
    """Troca localhost/127.0.0.1 pelo IP do PC, pra abrir no celular."""
    return re.sub(r'(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])', PHONE_HOST, url)


# ---------------------------------------------------------------------------
# Estado da sessao
# ---------------------------------------------------------------------------
class State:
    def __init__(self):
        self.clients = {}          # key(cwd) -> ClaudeSDKClient (sessoes vivas)
        self.paths = {}            # key(cwd) -> caminho original da pasta
        self.busy = {}             # key(cwd) -> bool (ocupado por ABA)
        self.subscribers = set()   # filas asyncio para SSE
        self.pending = {}          # id -> Future (permissoes)
        self.pending_info = {}     # id -> {name, summary, key} p/ reenviar
        self.transcripts = load_transcripts()  # key(cwd) -> lista de eventos (restaurado do disco)
        self.weburls = {}          # key(cwd) -> ultima URL detectada (por aba)
        self.recents = load_recents()
        self.usage = load_usage()  # historico total em disco
        self.session_usd = 0.0     # gasto nesta execucao do servidor (zera ao reiniciar)
        self.tab_usd = {}          # key -> custo acumulado nesta sessao por aba
        # Aprovacao automatica LIGADA/DESLIGADA em tempo real (botao no celular).
        # Quando LIGADA, usa o modo configurado em AUTO_APROVAR.
        # Quando DESLIGADA, pergunta APROVAR/NEGAR para tudo (exceto leitura).
        self._auto_on = (AUTO_APROVAR != "perguntar")
    @property
    def auto_on(self): return self._auto_on
    @auto_on.setter
    def auto_on(self, value): self._auto_on = value


S = State()


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def broadcast(ev):
    for q in list(S.subscribers):
        try:
            q.put_nowait(ev)
        except Exception:
            pass


def record(key, ev):
    S.transcripts.setdefault(key, []).append(ev)


def emit(key, ev):
    """Guarda no historico do projeto E manda pra tela (marcando a aba)."""
    ev.setdefault("key", key)
    record(key, ev)
    broadcast(ev)
    # Persiste em disco so para tipos que valem a pena guardar (nao tool/result intermediarios)
    if ev.get("type") in ("user", "assistant", "sys", "error"):
        save_transcripts(S.transcripts)


def proj_name(cwd):
    return os.path.basename(cwd.rstrip("\\/")) or cwd


def scan_url(text, key):
    m = URL_RE.search(text or "")
    if m:
        url = to_phone_url(m.group(0))
        S.weburls[key] = url
        broadcast({"type": "weburl", "url": url, "key": key})


# ---------------------------------------------------------------------------
# Logica do Claude (SDK)
# ---------------------------------------------------------------------------
def make_can_use_tool(key):
    """Cria o callback de permissao ja 'amarrado' a uma aba (projeto)."""
    async def can_use_tool(tool_name, input_data, context):
        if tool_name in AUTO_ALLOW_TOOLS:
            return PermissionResultAllow()
        # Modo atual: se o auto estiver DESLIGADO pelo botao, pergunta tudo.
        modo = AUTO_APROVAR if S.auto_on else "perguntar"
        if modo == "tudo":
            return PermissionResultAllow()
        if modo == "edicoes" and tool_name in EDIT_TOOLS:
            return PermissionResultAllow()
        try:
            loop = asyncio.get_event_loop()
            fut = loop.create_future()
            rid = secrets.token_hex(6)
            S.pending[rid] = fut
            summary = tool_summary(tool_name, dict(input_data or {}))
            S.pending_info[rid] = {"name": tool_name, "summary": summary,
                                   "key": key}
            broadcast({"type": "permission", "id": rid, "name": tool_name,
                       "summary": summary, "key": key})
            if NOTIFY_ON_PERMISSION:
                msg = summary if len(summary) <= 180 else summary[:180] + " ..."
                pname = proj_name(S.paths.get(key, key))
                asyncio.create_task(notify(
                    "Claude precisa de permissao",
                    f"[{pname}] Quer usar: {tool_name}\n{msg}",
                    tags="warning", priority="high"))
            allow = await fut
            return PermissionResultAllow() if allow else \
                PermissionResultDeny(message="Negado pelo usuario")
        except Exception:
            log.exception("erro can_use_tool")
            return PermissionResultDeny(message="Erro ao pedir permissao")
    return can_use_tool



async def open_session_antigravity(cwd):
    try:
        key = norm(cwd)
        if key not in S.clients:
            if not HAS_ANTIGRAVITY:
                broadcast({"type": "error", "key": key, "text": "Erro: google-antigravity nao instalado."})
                return
            config = LocalAgentConfig(
                system_instructions="Voce e um assistente util programando neste projeto."
            )
            # Como a inicializacao de ferramentas e context manager
            # precisaremos manter a sessao aberta. Porem `Agent` precisa do `async with`.
            # Uma solucao mais simples e recriar o agent no run_send para o chat(),
            # mas isso perde o historico de chat dentro da SDK do antigravity.
            # O SDK do Antigravity tem historico automatico? Sim, mas o ciclo de vida precisa
            # ser mantido. 
            # Como isso e complexo, vamos instanciar o Agente por requisicao e
            # passar o historico de mensagens.
            # O SDK pode ter um padrao diferente.
            S.clients[key] = {"type": "antigravity", "history": []}
            S.paths[key] = cwd
            S.busy[key] = False
            S.transcripts.setdefault(
                key, [{"type": "sys", "text": "Pronto (Antigravity). Pode mandar sua mensagem."}])
        
        name = proj_name(cwd)
        S.recents = [cwd] + [p for p in S.recents if norm(p) != key]
        save_recents(S.recents)
        broadcast({"type": "load", "key": key, "name": name, "path": cwd,
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "items": S.transcripts.get(key, [])})
    except Exception as e:
        log.exception("erro open_session_antigravity")
        broadcast({"type": "error", "key": norm(cwd), "text": f"Nao consegui abrir: {e!r}"})

async def run_send_antigravity(text, path, display_text=None):
    key = norm(path)
    client_state = S.clients.get(key)
    if not client_state or client_state.get("type") != "antigravity":
        return

    emit(key, {"type": "user", "text": display_text or text})
    S.busy[key] = True
    broadcast({"type": "busy", "busy": True, "key": key})
    completed = False
    last_text = ""
    try:
        config = LocalAgentConfig(
            system_instructions="Voce e um assistente util programando. Responda em portugues."
        )
        os.chdir(path)
        # Iniciar agent a cada chamada pode nao manter context nativo, entao passaremos
        # O historico de turnos nao eh facilmente injetado se nao suportado, 
        # Entao por ser simplificado vamos rodar um agent efemero se o context manager exigir.
        # Na verdade, a documentacao diz que Agent mantem historico enquanto o `async with` estiver ativo.
        # Portanto, precisariamos rodar um background task para manter o `async with` vivo 
        # e comunicar via filas. 
        # Para simplificar na prova de conceito, faremos uma chamada simples.
        
        async with Agent(config) as agent:
            # Replay history (simplificado)
            for msg in client_state["history"]:
                # nao tem replay simples no SDK, entao usaremos as memorias caso exista
                pass
            
            response = await agent.chat(text)
            resp_text = await response.text()
            client_state["history"].append(text)
            client_state["history"].append(resp_text)
            
            if resp_text.strip():
                last_text = resp_text
                emit(key, {"type": "assistant", "text": resp_text})
                scan_url(resp_text, key)
                
        completed = True
    except Exception as e:
        log.exception("erro run_send_antigravity")
        emit(key, {"type": "error", "text": f"Erro (Antigravity): {e!r}"})
    finally:
        S.busy[key] = False
        broadcast({"type": "busy", "busy": False, "key": key})
        if NOTIFY_ON_DONE and completed:
            preview = last_text.strip().replace("\n", " ")
            if len(preview) > 180:
                preview = preview[:180] + " ..."
            pname = proj_name(S.paths.get(key, key))
            asyncio.create_task(notify(
                "Antigravity terminou de responder",
                f"[{pname}] " + (preview or "Toque para abrir e ver a resposta."),
                tags="white_check_mark", priority="default"))
async def open_session(cwd):
    try:
        key = norm(cwd)
        if key not in S.clients:
            opts = ClaudeAgentOptions(cwd=cwd, permission_mode="default",
                                      can_use_tool=make_can_use_tool(key),
                                      disallowed_tools=["AskUserQuestion"])
            client = ClaudeSDKClient(options=opts)
            await client.connect()
            S.clients[key] = client
            S.paths[key] = cwd
            S.busy[key] = False
            if key not in S.transcripts or not S.transcripts[key]:
                S.transcripts[key] = [{"type": "sys", "text": "Pronto. Pode mandar sua mensagem."}]
            else:
                # Historico restaurado do disco — adiciona separador de sessao
                S.transcripts[key].append({"type": "sys", "text": "── sessão reiniciada ──"})
        name = proj_name(cwd)
        # atualiza recentes
        S.recents = [cwd] + [p for p in S.recents if norm(p) != key]
        save_recents(S.recents)
        save_open_tabs()
        # restaura o historico salvo deste projeto (abre/foca a aba no celular)
        broadcast({"type": "load", "key": key, "name": name, "path": cwd,
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "items": S.transcripts.get(key, [])})
    except Exception as e:
        log.exception("erro open_session")
        broadcast({"type": "error", "key": norm(cwd),
                   "text": f"Nao consegui abrir: {e!r}"})


async def run_send(text, path, display_text=None):
    key = norm(path)
    client = S.clients.get(key)
    if not client:
        broadcast({"type": "error", "key": key,
                   "text": "Abra um projeto primeiro."})
        return
    emit(key, {"type": "user", "text": display_text or text})
    S.busy[key] = True
    broadcast({"type": "busy", "busy": True, "key": key})
    cost = None
    last_text = ""
    completed = False
    try:
        await client.query(text)
        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        if block.text.strip():
                            last_text = block.text
                            emit(key, {"type": "assistant", "text": block.text})
                            scan_url(block.text, key)
                    elif isinstance(block, ToolUseBlock):
                        emit(key, {"type": "tool", "name": block.name,
                                   "summary": tool_summary(block.name,
                                                           dict(block.input or {}))})
                        scan_url(str(block.input), key)
            elif UserMessage and isinstance(msg, UserMessage):
                for block in (getattr(msg, "content", None) or []):
                    if isinstance(block, ToolResultBlock):
                        txt = _result_text(block.content)
                        if txt.strip():
                            short = txt if len(txt) <= 600 else txt[:600] + " …"
                            emit(key, {"type": "result_out", "text": short})
                            scan_url(txt, key)
            elif isinstance(msg, ResultMessage):
                cost = getattr(msg, "total_cost_usd", None)
        completed = True
    except Exception as e:
        log.exception("erro run_send")
        emit(key, {"type": "error", "text": f"Erro: {e!r}"})
    finally:
        S.busy[key] = False
        broadcast({"type": "busy", "busy": False, "cost": cost, "key": key})
        # Acumula custo no historico
        if cost:
            import datetime
            S.session_usd += cost
            S.tab_usd[key] = S.tab_usd.get(key, 0.0) + cost
            S.usage["total_usd"] = S.usage.get("total_usd", 0.0) + cost
            pname = proj_name(S.paths.get(key, key))
            S.usage.setdefault("by_project", {})[pname] = \
                S.usage["by_project"].get(pname, 0.0) + cost
            today = datetime.date.today().isoformat()
            S.usage.setdefault("by_day", {})[today] = \
                S.usage["by_day"].get(today, 0.0) + cost
            save_usage(S.usage)
            broadcast({"type": "usage",
                       "session_usd": S.session_usd,
                       "total_usd": S.usage["total_usd"],
                       "by_project": S.usage["by_project"],
                       "by_day": S.usage["by_day"],
                       "tab_usd": S.tab_usd})
        if NOTIFY_ON_DONE and completed:
            preview = last_text.strip().replace("\n", " ")
            if len(preview) > 180:
                preview = preview[:180] + " ..."
            pname = proj_name(S.paths.get(key, key))
            asyncio.create_task(notify(
                "Claude terminou de responder",
                f"[{pname}] " + (preview or "Toque para abrir e ver a resposta."),
                tags="white_check_mark", priority="default"))


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def authed(request):
    return request.query_params.get("t") == TOKEN


async def home(request):
    if not authed(request):
        return HTMLResponse("<h2>Acesso negado.</h2><p>Use o endereço com o token "
                            "(?t=...) mostrado no PC.</p>", status_code=403)
    return HTMLResponse(PAGE)


async def api_projects(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    recent_keys = {os.path.normcase(os.path.abspath(p)) for p in S.recents}
    out = []
    for f in all_folders():
        out.append({
            "path": f,
            "name": os.path.basename(f.rstrip("\\/")) or f,
            "recent": os.path.normcase(os.path.abspath(f)) in recent_keys,
        })
    return JSONResponse({"folders": out, "quick": QUICK_PROMPTS})


async def api_open(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    if not path or not os.path.isdir(path):
        return JSONResponse({"error": "pasta invalida"}, status_code=400)
    if BACKEND == "antigravity":
        asyncio.create_task(open_session_antigravity(path))
    else:
        asyncio.create_task(open_session(path))
    return JSONResponse({"ok": True})


async def api_open_folder(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    if not path or not os.path.isdir(path):
        return JSONResponse({"error": "pasta invalida"}, status_code=400)
    subprocess.Popen(["explorer", path])
    return JSONResponse({"ok": True})


async def api_send(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    text = (body.get("text") or "").strip()
    path = (body.get("path") or "").strip()
    file_path = (body.get("file_path") or "").strip()

    if not path:
        return JSONResponse({"ok": True})

    # Monta texto para o Claude e texto de exibicao (transcript)
    claude_parts = []
    display_parts = []
    if text:
        claude_parts.append(text)
        display_parts.append(text)
    if file_path:
        fname = os.path.basename(file_path)
        mime = (
            "image/png" if file_path.lower().endswith(".png") else
            "image/jpeg" if file_path.lower().endswith((".jpg", ".jpeg")) else
            "application/pdf" if file_path.lower().endswith(".pdf") else
            "application/octet-stream"
        )
        content = _extract_file_content(file_path, fname, mime)
        claude_parts.append(content)
        display_parts.append(f"📎 {fname}")

    claude_text = "\n\n".join(claude_parts)
    display_text = "\n".join(display_parts)

    if claude_text:
        if BACKEND == "antigravity":
            asyncio.create_task(run_send_antigravity(claude_text, path, display_text=display_text))
        else:
            asyncio.create_task(run_send(claude_text, path, display_text=display_text))
    return JSONResponse({"ok": True})


async def api_permission(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    rid = body.get("id")
    allow = bool(body.get("allow"))
    fut = S.pending.pop(rid, None)
    S.pending_info.pop(rid, None)
    if fut and not fut.done():
        fut.set_result(allow)
    return JSONResponse({"ok": True})


async def api_auto(request):
    """Liga/desliga a aprovacao automatica em tempo real (botao do celular)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    if "on" in body:
        S.auto_on = bool(body.get("on"))
    else:
        S.auto_on = not S.auto_on   # alterna se nao vier valor
    broadcast({"type": "auto", "on": S.auto_on})
    return JSONResponse({"ok": True, "on": S.auto_on})


def _deny_pending(key=None):
    """Nega permissoes pendentes (de uma aba especifica, ou todas)."""
    acted = False
    for rid, info in list(S.pending_info.items()):
        if key is not None and info.get("key") != key:
            continue
        fut = S.pending.pop(rid, None)
        S.pending_info.pop(rid, None)
        if fut and not fut.done():
            fut.set_result(False)
            acted = True
    return acted


async def api_clear(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    cwd = (body.get("path") or "").strip()
    if not cwd or norm(cwd) not in S.clients:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=400)
    key = norm(cwd)
    # 1) Nega permissoes pendentes desta aba (sem mexer nas outras).
    _deny_pending(key)
    # 2) Encerra a sessao atual: assim o Claude ESQUECE o historico (contexto zerado).
    client = S.clients.pop(key, None)
    if client:
        try:
            await client.disconnect()
        except Exception:
            log.exception("erro ao desconectar no clear")
    S.busy[key] = False
    # 3) Zera o historico salvo deste projeto.
    S.transcripts[key] = [{"type": "sys",
                           "text": "🧹 Conversa limpa. Pode mandar sua mensagem."}]
    # 4) Abre uma sessao nova (recria o client e recarrega a aba ja limpa).
    await open_session(cwd)
    broadcast({"type": "busy", "busy": False, "key": key})
    return JSONResponse({"ok": True})


async def api_interrupt(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    cwd = (body.get("path") or "").strip()
    key = norm(cwd) if cwd else None
    if not key or key not in S.clients:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=400)
    # 1) Nega permissoes pendentes desta aba (destrava o interrupt).
    acted = _deny_pending(key)
    # 2) Pede o interrupt de verdade (com timeout pra nao travar a resposta HTTP).
    client = S.clients.get(key)
    if client and S.busy.get(key):
        try:
            await asyncio.wait_for(client.interrupt(), timeout=8)
            acted = True
        except Exception:
            log.exception("erro interrupt")
            acted = True
    # 3) Da feedback e destrava a interface.
    if acted:
        emit(key, {"type": "sys", "text": "⏹ Interrompido."})
        S.busy[key] = False
        broadcast({"type": "busy", "busy": False, "key": key})
    return JSONResponse({"ok": True})


async def api_close(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    cwd = (body.get("path") or "").strip()
    key = norm(cwd) if cwd else None
    if not key:
        return JSONResponse({"error": "aba invalida"}, status_code=400)
    # Nega permissoes pendentes e encerra a sessao desta aba.
    _deny_pending(key)
    client = S.clients.pop(key, None)
    if client:
        try:
            await client.disconnect()
        except Exception:
            log.exception("erro ao desconectar no close")
    S.busy.pop(key, None)
    S.paths.pop(key, None)
    S.weburls.pop(key, None)
    S.transcripts.pop(key, None)
    S.tab_usd.pop(key, None)
    broadcast({"type": "closed", "key": key})
    save_open_tabs()
    return JSONResponse({"ok": True})


async def api_shutdown(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    log.info("Encerrando aplicacao a pedido do usuario (botao Encerrar).")

    async def _bye():
        # Da um tempinho pra resposta HTTP chegar no celular/navegador antes de matar.
        await asyncio.sleep(0.4)
        os._exit(0)

    asyncio.create_task(_bye())
    return JSONResponse({"ok": True})


async def api_usage(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({
        "session_usd": S.session_usd,
        "total_usd": S.usage.get("total_usd", 0.0),
        "by_project": S.usage.get("by_project", {}),
        "by_day": S.usage.get("by_day", {}),
    })


async def api_usage_plan(request):
    """Roda 'echo /usage | claude --print' e devolve os limites do plano."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        # No Windows, subprocess precisa do .cmd explícito
        claude_cmd = shutil.which("claude") or "claude"
        proc = await asyncio.create_subprocess_exec(
            claude_cmd, "--print",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(b"/usage\n"), timeout=15)
        text = stdout.decode("utf-8", errors="replace")
        # Parseia linhas do tipo:
        #   Current session: 37% used · resets Jun 14, 3:19pm (America/Sao_Paulo)
        import re
        pattern = re.compile(
            r'^(.+?):\s+(\d+)%\s+used\s*[·•]\s*resets\s+(.+)', re.MULTILINE)
        items = []
        for m in pattern.finditer(text):
            items.append({
                "label": m.group(1).strip(),
                "pct": int(m.group(2)),
                "resets": m.group(3).strip(),
            })
        return JSONResponse({"ok": True, "items": items, "raw": text.strip()})
    except asyncio.TimeoutError:
        return JSONResponse({"ok": False, "error": "timeout ao consultar claude --print"})
    except Exception as e:
        log.exception("erro api_usage_plan")
        return JSONResponse({"ok": False, "error": str(e)})


async def api_restart(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    log.info("Reiniciando aplicacao a pedido do usuario (botao Reiniciar).")

    async def _restart():
        await asyncio.sleep(0.4)
        subprocess.Popen([sys.executable] + sys.argv)
        os._exit(0)

    asyncio.create_task(_restart())
    return JSONResponse({"ok": True})


async def api_events(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    q = asyncio.Queue()
    S.subscribers.add(q)

    async def gen():
        try:
            # Restaura TODAS as abas abertas (cada projeto com seu historico),
            # pra reconexao/relogar no celular reconstruir o navegador de abas.
            tabs = []
            for key, cwd in list(S.paths.items()):
                tabs.append({
                    "key": key,
                    "name": proj_name(cwd),
                    "path": cwd,
                    "busy": S.busy.get(key, False),
                    "weburl": S.weburls.get(key),
                    "items": S.transcripts.get(key, []),
                })
            yield {"data": json.dumps({"type": "hello", "tabs": tabs,
                                       "auto": S.auto_on,
                                       "session_usd": S.session_usd,
                                       "total_usd": S.usage.get("total_usd", 0.0),
                                       "by_project": S.usage.get("by_project", {}),
                                       "by_day": S.usage.get("by_day", {}),
                                       "tab_usd": S.tab_usd})}
            # Reenvia permissoes que ficaram pendentes (ex.: o celular estava
            # com a tela bloqueada e perdeu o evento). Assim o botao reaparece.
            for rid, info in list(S.pending_info.items()):
                yield {"data": json.dumps({"type": "permission", "id": rid,
                                           "name": info.get("name", ""),
                                           "summary": info.get("summary", ""),
                                           "key": info.get("key")})}
            while True:
                item = await q.get()
                yield {"data": json.dumps(item)}
        finally:
            S.subscribers.discard(q)

    return EventSourceResponse(gen())



async def api_config_get(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({
        "backend": BACKEND,
        "auto_aprovar": AUTO_APROVAR,
        "ntfy_topic": NTFY_TOPIC,
        "ntfy_server": NTFY_SERVER,
        "notify_on_permission": NOTIFY_ON_PERMISSION,
        "notify_on_done": NOTIFY_ON_DONE,
        "project_folders": "\n".join(PROJECT_FOLDERS),
        "scan_roots": "\n".join(SCAN_ROOTS),
        "quick_prompts": "\n".join(QUICK_PROMPTS),
        "gemini_api_key": GEMINI_API_KEY
    })

def _extract_file_content(file_path: str, filename: str, mime: str) -> str:
    """Processa um arquivo e retorna texto para enviar ao Claude.
    Imagens: retorna o caminho em disco (Claude usa Read).
    PDFs: extrai texto inline.
    Outros: lê o conteúdo como texto.
    """
    ext = os.path.splitext(filename)[1].lower()

    # --- Imagem: apenas referencia o caminho; Claude lê com Read ---
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp") or mime.startswith("image/"):
        return (f"[Imagem: {file_path}]\n"
                f"Use a ferramenta Read com o caminho acima para visualizar esta imagem.")

    # --- PDF ---
    if ext == ".pdf" or mime == "application/pdf":
        if not HAS_PDFPLUMBER:
            return (f"[Arquivo PDF: {filename} — {file_path}]\n"
                    "Instale pdfplumber para extrair texto de PDFs:\n"
                    "  pip install pdfplumber")
        try:
            import pdfplumber
            pages_text = []
            with pdfplumber.open(file_path) as pdf:
                for i, page in enumerate(pdf.pages, 1):
                    text = page.extract_text() or ""
                    if text.strip():
                        pages_text.append(f"--- Página {i} ---\n{text}")
            if not pages_text:
                return f"[PDF {filename}: nenhum texto extraível encontrado]"
            return f"[Conteúdo do PDF: {filename}]\n\n" + "\n\n".join(pages_text)
        except Exception as e:
            return f"[Erro ao ler PDF {filename}: {e}]"

    # --- Texto / Markdown / código ---
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        return f"[Arquivo: {filename}]\n\n{content}"
    except Exception as e:
        return f"[Erro ao ler arquivo {filename}: {e}]"


async def api_upload(request):
    """Recebe um arquivo, salva em disco e retorna o caminho. Nao envia ao Claude ainda."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        form = await request.form()
        file: UploadFile = form.get("file")
        if not file:
            return JSONResponse({"error": "arquivo ausente"}, status_code=400)

        filename = file.filename or "arquivo"
        data = await file.read()
        suffix = os.path.splitext(filename)[1] or ".tmp"
        safe_name = f"{secrets.token_hex(4)}_{filename}"
        tmp_path = os.path.join(UPLOAD_TMP_DIR, safe_name)
        with open(tmp_path, "wb") as f:
            f.write(data)

        return JSONResponse({"ok": True, "path": tmp_path, "name": filename})
    except Exception as e:
        log.exception("erro api_upload")
        return JSONResponse({"error": str(e)}, status_code=500)


async def api_paste(request):
    """Recebe imagem colada (Ctrl+V), salva em disco e retorna o caminho."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        form = await request.form()
        file: UploadFile = form.get("file")
        if not file:
            return JSONResponse({"error": "arquivo ausente"}, status_code=400)

        mime = file.content_type or "image/png"
        ext_map = {"image/png": ".png", "image/jpeg": ".jpg",
                   "image/gif": ".gif", "image/webp": ".webp"}
        ext = ext_map.get(mime, ".png")
        data = await file.read()
        filename = f"colado_{secrets.token_hex(4)}{ext}"
        tmp_path = os.path.join(UPLOAD_TMP_DIR, filename)
        with open(tmp_path, "wb") as f:
            f.write(data)

        return JSONResponse({"ok": True, "path": tmp_path, "name": filename})
    except Exception as e:
        log.exception("erro api_paste")
        return JSONResponse({"error": str(e)}, status_code=500)


async def api_config_post(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    cfg = {
        "backend": body.get("backend", BACKEND),
        "auto_aprovar": body.get("auto_aprovar", AUTO_APROVAR),
        "ntfy_topic": body.get("ntfy_topic", NTFY_TOPIC),
        "ntfy_server": body.get("ntfy_server", NTFY_SERVER),
        "notify_on_permission": bool(body.get("notify_on_permission")),
        "notify_on_done": bool(body.get("notify_on_done")),
        "project_folders": [p.strip() for p in body.get("project_folders", "").split("\n") if p.strip()],
        "scan_roots": [p.strip() for p in body.get("scan_roots", "").split("\n") if p.strip()],
        "quick_prompts": [p.strip() for p in body.get("quick_prompts", "").split("\n") if p.strip()],
        "gemini_api_key": body.get("gemini_api_key", GEMINI_API_KEY)
    }
    save_config(cfg)
    return JSONResponse({"ok": True})
routes = [
    Route("/", home),
    Route("/api/projects", api_projects),
    Route("/api/open", api_open, methods=["POST"]),
    Route("/api/open_folder", api_open_folder, methods=["POST"]),
    Route("/api/send", api_send, methods=["POST"]),
    Route("/api/upload", api_upload, methods=["POST"]),
    Route("/api/paste", api_paste, methods=["POST"]),
    Route("/api/permission", api_permission, methods=["POST"]),
    Route("/api/auto", api_auto, methods=["POST"]),
    Route("/api/clear", api_clear, methods=["POST"]),
    Route("/api/close", api_close, methods=["POST"]),
    Route("/api/interrupt", api_interrupt, methods=["POST"]),
    Route("/api/usage", api_usage),
    Route("/api/usage_plan", api_usage_plan),
    Route("/api/shutdown", api_shutdown, methods=["POST"]),
    Route("/api/restart", api_restart, methods=["POST"]),
    Route("/api/events", api_events),
    Route("/api/config", api_config_get, methods=["GET"]),
    Route("/api/config", api_config_post, methods=["POST"]),
]


def save_open_tabs():
    """Persiste a lista de abas abertas no config para restaurar apos reinicio."""
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    try:
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        cfg["open_tabs"] = list(S.paths.values())
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        log.exception("erro save_open_tabs")


async def restore_open_tabs():
    """Reabre automaticamente as abas que estavam abertas antes do ultimo reinicio."""
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        paths = cfg.get("open_tabs") or []
    except Exception:
        paths = []
    for path in paths:
        if path and os.path.isdir(path):
            try:
                await open_session(path)
                log.info(f"aba restaurada: {path}")
            except Exception:
                log.exception(f"erro ao restaurar aba: {path}")


app = Starlette(routes=routes, on_startup=[restore_open_tabs])


# ---------------------------------------------------------------------------
# Pagina (HTML + CSS + JS) - mobile first, botoes grandes
# ---------------------------------------------------------------------------
PAGE = r"""<!doctype html>
<html lang="pt-br">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
<title>Claude</title>
<style>
  :root{ --bg:#101218; --card:#1b1f2a; --fg:#e8eaf0; --muted:#8b90a0;
         --blue:#2d6cdf; --green:#1f9d55; --red:#c0392b; --gray:#3a3f4b;
         --amber:#b9770e; --purple:#5b3d8c; }
  *{ box-sizing:border-box; -webkit-tap-highlight-color:transparent; }
  html,body{ margin:0; height:100%; background:var(--bg); color:var(--fg);
    font-family:"Segoe UI",system-ui,Roboto,sans-serif; font-size:17px; }
  body{ display:flex; flex-direction:column; }
  #screens{ flex:1; min-height:0; display:flex; flex-direction:column; }
  button{ font-family:inherit; border:0; border-radius:14px; color:#fff;
    font-weight:700; cursor:pointer; }
  .scr{ display:none; flex-direction:column; min-height:0; }
  .scr.on{ display:flex; flex:1; }
  /* topo */
  .top{ display:flex; align-items:center; gap:8px; padding:10px;
    background:var(--card); position:sticky; top:0; }
  .top .title{ font-weight:700; flex:1; overflow:hidden; text-overflow:ellipsis;
    white-space:nowrap; }
  .top button{ padding:12px 14px; background:var(--gray); font-size:15px; }
  .top button.amber{ background:var(--amber); }
  .top button.red{ background:var(--red); }
  .top button.autoon{ background:var(--green); }
  .top button.autooff{ background:var(--gray); }
  .top a.web{ display:none; padding:12px 14px; background:var(--green);
    border-radius:14px; color:#fff; text-decoration:none; font-weight:700;
    font-size:15px; }
  .top a.web.on{ display:inline-block; }
  /* barra de abas (estilo navegador) */
  .tabbar{ display:none; gap:6px; padding:6px 8px; background:#0c0e13;
    overflow-x:auto; align-items:center; border-bottom:1px solid #000; }
  .tabbar.on{ display:flex; }
  .tab{ display:flex; align-items:center; gap:6px; padding:9px 10px;
    background:var(--card); border-radius:12px 12px 0 0; white-space:nowrap;
    max-width:55vw; flex:0 0 auto; }
  .tab.active{ background:var(--blue); }
  .tab .tlabel{ overflow:hidden; text-overflow:ellipsis; max-width:38vw;
    font-weight:700; font-size:15px; }
  .tab .dot{ color:#ffd166; }
  .tab .unread{ color:#7fffa8; }
  .tab .tclose{ background:transparent; padding:0 4px; font-size:16px;
    color:#cfd3dd; border-radius:8px; }
  .tab.active .tclose{ color:#fff; }
  .tcost{ font-size:10px; color:#a0c4a0; background:rgba(0,0,0,.25);
    border-radius:6px; padding:1px 5px; margin:0 2px; white-space:nowrap; }
  .tab.active .tcost{ color:#c8f0c8; }
  .tadd{ flex:0 0 auto; background:var(--gray); padding:9px 14px; font-size:18px;
    border-radius:12px; }
  .tab.alert{ animation:tabpulse 1s ease-in-out infinite; }
  @keyframes tabpulse{ 0%,100%{ background:var(--amber); }
    50%{ background:#6b4406; } }
  .tab.active.alert{ animation:none; background:var(--blue); }
  .tab.dragging{ opacity:.45; transform:scale(1.07); box-shadow:0 4px 18px #0009;
    outline:2px dashed var(--blue); }
  /* banner de aviso (permissao numa aba de segundo plano) */
  .toast{ display:none; align-items:center; gap:10px; padding:14px 14px;
    background:var(--amber); color:#fff; font-weight:700; cursor:pointer; }
  .toast.on{ display:flex; }
  .toast .tmsg{ flex:1; line-height:1.3; }
  .toast .tgo{ background:#fff; color:#7a4d06; padding:8px 12px; border-radius:10px;
    font-size:14px; }
  /* picker */
  .pad{ padding:12px; }
  input.txt{ width:100%; padding:16px; border-radius:14px; border:0;
    background:#0c0e13; color:var(--fg); font-size:18px; }
  .projlist{ flex:1; overflow:auto; padding:8px 12px 12px; }
  .projlist button{ display:block; width:100%; text-align:left; padding:20px 18px;
    margin:8px 0; background:var(--blue); font-size:20px; }
  .row{ display:flex; gap:8px; padding:0 12px 12px; }
  .row input{ flex:1; }
  .row button{ padding:0 18px; background:var(--purple); }
  /* chat */
  .log{ flex:1; overflow:auto; padding:14px; }
  .msg{ margin:0 0 12px; line-height:1.4; white-space:pre-wrap; word-break:break-word; }
  .msg.user{ color:#9ec1ff; font-weight:700; }
  .msg.tool{ color:#d6a24a; font-family:Consolas,monospace; font-size:15px; }
  .msg.out{ color:var(--muted); font-family:Consolas,monospace; font-size:14px; }
  .msg.sys{ color:var(--muted); font-size:14px; }
  .msg.err{ color:#ff8a80; font-weight:700; }
  /* botao copiar nas mensagens do claude */
  .msg.claude{ position:relative; padding-right:44px; }
  .copybtn{ position:absolute; top:2px; right:2px; background:transparent;
    border:1px solid #3a3f4b; border-radius:8px; color:var(--muted);
    font-size:14px; padding:3px 8px; cursor:pointer; opacity:0;
    transition:opacity .15s; }
  .msg.claude:hover .copybtn,
  .msg.claude:focus-within .copybtn{ opacity:1; }
  .copybtn.ok{ color:#8bc34a; border-color:#8bc34a; }
  /* permissao */
  .perm{ display:none; background:#241c12; padding:12px; }
  .perm.on{ display:block; }
  .perm .q{ color:#ffd58a; font-weight:700; margin-bottom:6px; }
  .perm .d{ color:#e8c98a; font-family:Consolas,monospace; font-size:14px;
    white-space:pre-wrap; word-break:break-word; max-height:30vh; overflow:auto;
    margin-bottom:10px; }
  .perm .btns{ display:flex; gap:10px; }
  .perm .btns button{ flex:1; padding:22px; font-size:20px; }
  .ok{ background:var(--green); } .no{ background:var(--red); }
  /* prompts + input */
  .quick{ display:flex; gap:8px; overflow-x:auto; padding:8px 10px; }
  .quick button{ background:var(--purple); padding:12px 14px; font-size:14px;
    white-space:nowrap; }
  .send{ display:flex; gap:8px; padding:10px; background:var(--card); }
  .send input{ flex:1; }
  .send button{ padding:0 22px; background:var(--green); font-size:18px; }
  .send button:disabled{ background:var(--gray); }
  /* painel de uso / custo */
  #usagepanel{ display:none; position:fixed; inset:0; background:#0009;
    z-index:200; align-items:flex-end; justify-content:center; }
  #usagepanel.on{ display:flex; }
  #usagebox{ background:var(--card); border-radius:20px 20px 0 0; width:100%;
    max-width:520px; padding:20px 20px 32px; max-height:80vh; overflow:auto; }
  #usagebox h2{ margin:0 0 16px; font-size:18px; display:flex;
    align-items:center; justify-content:space-between; }
  #usagebox h2 button{ background:var(--gray); padding:6px 14px;
    font-size:14px; border-radius:10px; }
  .urow{ display:flex; justify-content:space-between; align-items:center;
    padding:10px 0; border-bottom:1px solid #2a2f3b; font-size:16px; }
  .urow:last-child{ border-bottom:0; }
  .uval{ font-weight:700; color:#8bc34a; font-size:18px; }
  .usec{ color:var(--muted); font-size:13px; margin:6px 0 14px; }
  .ubadge{ font-size:13px; background:var(--gray); border-radius:8px;
    padding:3px 9px; cursor:pointer; }
  /* barras de limite do plano */
  .planbar-wrap{ margin:6px 0 14px; }
  .planbar-label{ display:flex; justify-content:space-between;
    font-size:14px; margin-bottom:5px; }
  .planbar-label .pct{ font-weight:700; }
  .planbar-label .pct.hi{ color:#ff8a80; }
  .planbar-label .pct.mid{ color:#ffd166; }
  .planbar-label .pct.ok{ color:#8bc34a; }
  .planbar-reset{ color:var(--muted); font-size:12px; }
  .planbar-proj{ color:var(--muted); font-size:12px; margin-top:3px; line-height:1.6; }
  .planbar-track{ height:10px; background:#2a2f3b; border-radius:6px; overflow:hidden; }
  .planbar-fill{ height:100%; border-radius:6px; transition:width .4s;
    background:var(--green); }
  .planbar-fill.mid{ background:var(--amber); }
  .planbar-fill.hi{ background:var(--red); }
  #usagebtn{ position:relative; }
  #usagedot{ display:none; position:absolute; top:2px; right:2px; width:8px;
    height:8px; border-radius:50%; background:#8bc34a; }
  /* chip do arquivo staged */
  .filechip{ display:none; align-items:center; gap:8px; padding:6px 10px 0 10px; }
  .filechip.on{ display:flex; }
  .filechip .chipname{ flex:1; font-size:13px; color:var(--fg); background:var(--gray);
    padding:6px 10px; border-radius:10px; overflow:hidden; text-overflow:ellipsis;
    white-space:nowrap; }
  .filechip .chipdel{ padding:6px 12px; background:var(--red); font-size:13px;
    border-radius:10px; flex-shrink:0; }
</style>
</head>
<body>

<div id="tabbar" class="tabbar"></div>
<div id="toast" class="toast" onclick="toastGo()">
  <div class="tmsg" id="toastmsg"></div>
  <div class="tgo">Abrir ›</div>
</div>
<div id="screens">

<div id="picker" class="scr on">
  <div class="top">
    <button id="pickerback" onclick="back()" style="display:none">‹ Voltar</button>
    <div class="title">Escolha um projeto (nova aba)</div>
    <button class="red" onclick="shutdown()">⏻ Encerrar</button>
    <button style="background:#2e7d32" onclick="restartApp()">🔄 Reiniciar</button>
    <button id="usagebtn" onclick="openUsage()" style="background:var(--gray)" title="Ver uso / custo">💰<span id="usagedot"></span></button>
    <button onclick="openSettings()" style="background:var(--gray)">⚙️</button></div>
  <div class="pad"><input id="search" class="txt" placeholder="🔎 buscar projeto..."></div>
  <div id="projlist" class="projlist"></div>
  <div class="row">
    <input id="custompath" class="txt" placeholder="ou cole o caminho de uma pasta...">
    <button onclick="openCustom()">Abrir</button>
  </div>
</div>


<div id="settings" class="scr">
  <div class="top">
    <button onclick="closeSettings()">‹ Voltar</button>
    <div class="title">Configurações</div>
  </div>
  <div class="pad" style="flex:1; overflow:auto; display:flex; flex-direction:column; gap:16px;">
    
    <div style="background:var(--card); padding:16px; border-radius:12px;">
      <h3 style="margin:0 0 10px 0">Inteligência Artificial (Backend)</h3>
      <label><input type="radio" name="cfg_backend" value="claude"> Claude SDK (Local CLI)</label><br>
      <label><input type="radio" name="cfg_backend" value="antigravity"> Antigravity SDK (Gemini)</label><br>
      <div style="margin-top:10px;">
        <label style="font-size:14px;color:var(--muted)">Gemini API Key (Para Antigravity):</label>
        <input id="cfg_gemini_api_key" class="txt" type="password" style="padding:10px; font-size:15px;" placeholder="AIzaSy...">
      </div>
    </div>

    <div style="background:var(--card); padding:16px; border-radius:12px;">
      <h3 style="margin:0 0 10px 0">Segurança</h3>
      <label style="font-size:14px;color:var(--muted)">Auto-Aprovar (Claude SDK):</label>
      <select id="cfg_auto_aprovar" class="txt" style="padding:10px; font-size:15px; margin-top:5px;">
        <option value="perguntar">Perguntar tudo (mais seguro)</option>
        <option value="edicoes">Apenas edições de arquivo</option>
        <option value="tudo">Aprovar tudo (rápido)</option>
      </select>
    </div>

    <div style="background:var(--card); padding:16px; border-radius:12px;">
      <h3 style="margin:0 0 10px 0">Notificações Push (NTFY)</h3>
      <label style="font-size:14px;color:var(--muted)">Tópico NTFY:</label>
      <input id="cfg_ntfy_topic" class="txt" style="padding:10px; font-size:15px; margin-bottom:10px;">
      <label style="font-size:14px;color:var(--muted)">Servidor NTFY:</label>
      <input id="cfg_ntfy_server" class="txt" style="padding:10px; font-size:15px; margin-bottom:10px;">
      <label><input type="checkbox" id="cfg_notify_on_permission"> Notificar Permissões (Aprovar/Negar)</label><br>
      <label><input type="checkbox" id="cfg_notify_on_done"> Notificar Resposta Concluída</label>
    </div>

    <div style="background:var(--card); padding:16px; border-radius:12px;">
      <h3 style="margin:0 0 10px 0">Projetos</h3>
      <label style="font-size:14px;color:var(--muted)">Pastas específicas (uma por linha):</label>
      <textarea id="cfg_project_folders" class="txt" style="height:100px; padding:10px; font-size:14px; font-family:monospace; margin-bottom:10px; resize:vertical;"></textarea>
      
      <label style="font-size:14px;color:var(--muted)">Pastas para buscar (uma por linha):</label>
      <textarea id="cfg_scan_roots" class="txt" style="height:100px; padding:10px; font-size:14px; font-family:monospace; resize:vertical;"></textarea>
    </div>

    <div style="background:var(--card); padding:16px; border-radius:12px;">
      <h3 style="margin:0 0 10px 0">Quick Prompts</h3>
      <label style="font-size:14px;color:var(--muted)">Um prompt por linha:</label>
      <textarea id="cfg_quick_prompts" class="txt" style="height:150px; padding:10px; font-size:14px; resize:vertical;"></textarea>
    </div>

    <button onclick="saveSettings()" style="background:var(--green); padding:16px; font-size:18px; width:100%;">💾 Salvar Configurações</button>
  </div>
</div>

<div id="chat" class="scr">
  <div class="top">
    <button onclick="newTab()">＋ Aba</button>
    <div class="title" id="ctitle">Claude</div>
    <a id="weblink" class="web" target="_blank" rel="noopener">🌐 Abrir site</a>
    <button id="autobtn" class="autooff" onclick="toggleAuto()">🤖 Auto</button>
    <button onclick="openUsage()" style="background:var(--gray)" title="Ver uso / custo">💰</button>
    <button onclick="clearChat()">🧹 Limpar</button>
    <button class="amber" onclick="interrupt()">■ Parar</button>
  </div>
  <div id="log" class="log"></div>
  <div id="perm" class="perm">
    <div class="q" id="permq"></div>
    <div class="d" id="permd"></div>
    <div class="btns">
      <button class="ok" onclick="answer(true)">✓ APROVAR</button>
      <button class="no" onclick="answer(false)">✗ NEGAR</button>
    </div>
  </div>
  <div id="quick" class="quick"></div>
  <div id="filechip" class="filechip">
    <span id="chipname" class="chipname"></span>
    <button class="chipdel" onclick="clearStagedFile()">✕ remover</button>
  </div>
  <div class="send">
    <button id="uploadbtn" onclick="q('#fileinput').click()" title="Anexar arquivo (ou Ctrl+V para colar imagem)" style="padding:12px 14px;background:var(--gray);font-size:18px;flex-shrink:0;">📎</button>
    <input id="fileinput" type="file" accept=".pdf,.png,.jpg,.jpeg,.gif,.webp,.bmp,.md,.txt,.csv,.json,.py,.js,.ts,.html,.css" style="display:none" onchange="uploadFile(this)">
    <input id="entry" class="txt" placeholder="mensagem... (Ctrl+V para colar imagem)" autocomplete="off"
      onkeydown="if(event.key==='Enter'&&!event.shiftKey)sendMsg()">
    <button id="sendbtn" onclick="sendMsg()">Enviar</button>
  </div>
</div>

</div><!-- /#screens -->

<!-- Painel de uso -->
<div id="usagepanel" onclick="e=>{ if(e.target===this) closeUsage(); }">
  <div id="usagebox">
    <h2>📊 Uso do plano <button onclick="closeUsage()">✕ Fechar</button></h2>

    <div id="u_plan_loading" style="color:var(--muted);font-size:14px;padding:10px 0">
      ⏳ Consultando limites...
    </div>
    <div id="u_plan_bars"></div>
    <div id="u_plan_error" style="display:none;color:#ff8a80;font-size:14px;padding:8px 0"></div>
    <button onclick="loadPlanUsage()" id="u_refresh"
      style="background:var(--gray);padding:8px 16px;font-size:14px;margin-bottom:4px;display:none">
      🔄 Atualizar
    </button>

    <div style="margin-top:18px; font-weight:700; color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:.05em;">Custo estimado (SDK)</div>
    <div class="urow">
      <span>Esta sessão</span>
      <span class="uval" id="u_session">$0.0000</span>
    </div>
    <div class="urow">
      <span>Total histórico</span>
      <span class="uval" id="u_total">$0.0000</span>
    </div>
    <div style="margin-top:18px; font-weight:700; color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:.05em;">Por projeto</div>
    <div id="u_byproject"></div>
    <div style="margin-top:18px; font-weight:700; color:var(--muted); font-size:13px; text-transform:uppercase; letter-spacing:.05em;">Últimos dias</div>
    <div id="u_byday"></div>
  </div>
</div>

<script>
const T = new URLSearchParams(location.search).get('t') || '';
const q = (s)=>document.querySelector(s);
let folders=[];

// ---------- Uso / Custo ----------
let usageData = {session_usd:0, total_usd:0, by_project:{}, by_day:{}, tab_usd:{}};

function fmt(v){ return '$'+Number(v||0).toFixed(4); }

function updateUsageUI(){
  q('#u_session').textContent = fmt(usageData.session_usd);
  q('#u_total').textContent   = fmt(usageData.total_usd);
  // por projeto
  const bp = usageData.by_project || {};
  const bpEl = q('#u_byproject');
  const bpKeys = Object.keys(bp).sort((a,b)=>bp[b]-bp[a]);
  bpEl.innerHTML = bpKeys.length ? bpKeys.map(k=>
    `<div class="urow"><span>${k}</span><span class="uval">${fmt(bp[k])}</span></div>`
  ).join('') : '<div class="usec">Nenhum registro ainda.</div>';
  // por dia (últimos 7)
  const bd = usageData.by_day || {};
  const bdKeys = Object.keys(bd).sort().reverse().slice(0,7);
  const bdEl = q('#u_byday');
  bdEl.innerHTML = bdKeys.length ? bdKeys.map(k=>
    `<div class="urow"><span>${k}</span><span class="uval">${fmt(bd[k])}</span></div>`
  ).join('') : '<div class="usec">Nenhum registro ainda.</div>';
  // ponto verde no botão se gastou algo nesta sessão
  q('#usagedot').style.display = usageData.session_usd > 0 ? 'block' : 'none';
}

function setUsage(d){
  usageData = {...usageData, ...d};
  updateUsageUI();
}

// Guarda quando o painel foi aberto pela primeira vez para calcular ritmo
let _planFirstLoad = null;   // { ts: Date, items: [...] }

function _parseResetMs(resetStr){
  // ex: "Jun 14, 3:20pm (America/Sao_Paulo)"  ou  "Jun 17, 1pm (America/Sao_Paulo)"
  try {
    // remove timezone entre parênteses
    const clean = resetStr.replace(/\(.*?\)/,'').trim();
    // força ano atual para o parse
    const now = new Date();
    const d = new Date(clean + ' ' + now.getFullYear());
    if(isNaN(d)) return null;
    // se a data já passou (ex: resetou ontem), soma 1 semana
    if(d < now) d.setDate(d.getDate()+7);
    return d - now; // ms restantes
  } catch(e){ return null; }
}

function _fmtDuration(ms){
  if(ms == null || ms < 0) return null;
  const totalMin = Math.round(ms / 60000);
  if(totalMin < 60) return totalMin + ' min';
  const h = Math.floor(totalMin/60), m = totalMin%60;
  return m>0 ? `${h}h ${m}min` : `${h}h`;
}

function _buildProjectionLine(item, prevSnapshot){
  // prevSnapshot = { pct, ts } da primeira leitura desta sessão de painel
  if(!prevSnapshot) return '';
  const deltaPct = item.pct - prevSnapshot.pct;
  const deltaMs  = Date.now() - prevSnapshot.ts;
  const resetMs  = _parseResetMs(item.resets);

  // --- projeção até 100% baseada no ritmo observado ---
  let projLine = '';
  if(deltaPct > 0 && deltaMs > 5000){
    const msTo100 = (100 - item.pct) / deltaPct * deltaMs;
    const etaStr  = _fmtDuration(msTo100);
    if(etaStr) projLine = `⚡ No ritmo atual: esgota em ~${etaStr}`;
  }

  // --- tempo até o reset ---
  const resetLine = resetMs != null
    ? `🔄 Reseta em ${_fmtDuration(resetMs)}`
    : '';

  // --- alerta se vai esgotar ANTES do reset ---
  let alertLine = '';
  if(projLine && resetMs != null){
    const msTo100 = (100 - item.pct) / (item.pct > 0 ? item.pct : 1) * 99999999; // fallback
    // recalcula corretamente
    const deltaPct2 = item.pct - prevSnapshot.pct;
    const deltaMs2  = Date.now() - prevSnapshot.ts;
    if(deltaPct2 > 0){
      const msTo100real = (100 - item.pct) / deltaPct2 * deltaMs2;
      if(msTo100real < resetMs){
        alertLine = `⚠️ Vai esgotar <b>antes</b> do reset!`;
      }
    }
  }

  const lines = [projLine, resetLine, alertLine].filter(Boolean);
  if(!lines.length) return '';
  return `<div class="planbar-proj">${lines.join(' &nbsp;·&nbsp; ')}</div>`;
}

async function loadPlanUsage(){
  q('#u_plan_loading').style.display='block';
  q('#u_plan_bars').innerHTML='';
  q('#u_plan_error').style.display='none';
  q('#u_refresh').style.display='none';
  try{
    const r = await fetch('/api/usage_plan?t='+encodeURIComponent(T));
    const d = await r.json();
    q('#u_plan_loading').style.display='none';
    if(!d.ok || !d.items || !d.items.length){
      q('#u_plan_error').textContent = d.error || 'Não foi possível obter os limites.';
      q('#u_plan_error').style.display='block';
    } else {
      // guarda snapshot na primeira carga
      if(!_planFirstLoad){
        _planFirstLoad = { ts: Date.now(), byLabel: {} };
        d.items.forEach(it=>{ _planFirstLoad.byLabel[it.label] = it.pct; });
      }
      q('#u_plan_bars').innerHTML = d.items.map(item=>{
        const p = item.pct;
        const tier = p>=80?'hi': p>=50?'mid':'ok';
        const snap = _planFirstLoad
          ? { pct: _planFirstLoad.byLabel[item.label] ?? p, ts: _planFirstLoad.ts }
          : null;
        const proj = _buildProjectionLine(item, snap);
        return `<div class="planbar-wrap">
          <div class="planbar-label">
            <span>${item.label}</span>
            <span class="pct ${tier}">${p}% usado</span>
          </div>
          <div class="planbar-track">
            <div class="planbar-fill ${tier}" style="width:${p}%"></div>
          </div>
          <div class="planbar-reset">↺ reseta ${item.resets}</div>
          ${proj}
        </div>`;
      }).join('');
    }
  } catch(e){
    q('#u_plan_loading').style.display='none';
    q('#u_plan_error').textContent='Erro ao consultar: '+e;
    q('#u_plan_error').style.display='block';
  }
  q('#u_refresh').style.display='block';
}

function openUsage(){
  // reseta snapshot ao abrir painel (nova sessão de visualização)
  _planFirstLoad = null;
  updateUsageUI();
  q('#usagepanel').classList.add('on');
  loadPlanUsage();
}
function closeUsage(){ q('#usagepanel').classList.remove('on'); }
q('#usagepanel').addEventListener('click', e=>{ if(e.target===q('#usagepanel')) closeUsage(); });

// ---- Estado das ABAS (estilo navegador) ----
// tabs[key] = {key, path, name, items:[], busy, weburl, permId, permName,
//              permSummary, unread}
let tabs = {};
let tabOrder = [];        // array ordenado das chaves — controla a ordem visual das abas
let activeKey = null;
let openingNew = false;   // marca que estamos abrindo/focando uma aba nova

function tab(key){
  if(!tabs[key]){
    tabs[key] = {key, path:'', name:'', items:[], busy:false, weburl:null,
                 permId:null, permName:'', permSummary:'', unread:false};
    if(!tabOrder.includes(key)) tabOrder.push(key);
  }
  return tabs[key];
}
function active(){ return activeKey ? tabs[activeKey] : null; }

function api(path, body){
  return fetch(path+'?t='+encodeURIComponent(T), {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify(body||{})
  });
}

// ---------- Projetos (picker) ----------

async function openSettings() {
  const r = await fetch('/api/config?t=' + encodeURIComponent(T));
  const cfg = await r.json();
  
  if (cfg.backend === 'antigravity') {
    q('input[name="cfg_backend"][value="antigravity"]').checked = true;
  } else {
    q('input[name="cfg_backend"][value="claude"]').checked = true;
  }
  
  q('#cfg_auto_aprovar').value = cfg.auto_aprovar;
  q('#cfg_ntfy_topic').value = cfg.ntfy_topic;
  q('#cfg_ntfy_server').value = cfg.ntfy_server;
  q('#cfg_notify_on_permission').checked = cfg.notify_on_permission;
  q('#cfg_notify_on_done').checked = cfg.notify_on_done;
  q('#cfg_project_folders').value = cfg.project_folders;
  q('#cfg_scan_roots').value = cfg.scan_roots;
  q('#cfg_quick_prompts').value = cfg.quick_prompts;
  q('#cfg_gemini_api_key').value = cfg.gemini_api_key;
  
  show('settings');
}

function closeSettings() {
  if (active()) { show('chat'); } else { show('picker'); }
}

async function saveSettings() {
  const backend = q('input[name="cfg_backend"]:checked').value;
  const cfg = {
    backend: backend,
    auto_aprovar: q('#cfg_auto_aprovar').value,
    ntfy_topic: q('#cfg_ntfy_topic').value,
    ntfy_server: q('#cfg_ntfy_server').value,
    notify_on_permission: q('#cfg_notify_on_permission').checked,
    notify_on_done: q('#cfg_notify_on_done').checked,
    project_folders: q('#cfg_project_folders').value,
    scan_roots: q('#cfg_scan_roots').value,
    quick_prompts: q('#cfg_quick_prompts').value,
    gemini_api_key: q('#cfg_gemini_api_key').value,
  };
  
  const btn = event.target;
  const oldText = btn.textContent;
  btn.textContent = 'Salvando...';
  
  await api('/api/config', cfg);
  
  btn.textContent = '✓ Salvo!';
  setTimeout(() => { btn.textContent = oldText; }, 2000);
  
  // Reload projects if needed
  loadProjects();
}

async function loadProjects(){
  const r = await fetch('/api/projects?t='+encodeURIComponent(T));
  const d = await r.json();
  folders = d.folders;
  renderQuick(d.quick||[]);
  renderProjects();
}
function renderProjects(){
  const flt = (q('#search').value||'').toLowerCase();
  const list = q('#projlist'); list.innerHTML='';
  folders.filter(f=>f.name.toLowerCase().includes(flt)).forEach(f=>{
    const b=document.createElement('button');
    b.textContent = (f.recent?'⭐ ':'') + f.name;
    b.onclick = ()=>openPath(f.path);
    list.appendChild(b);
  });
}
function renderQuick(qs){
  const c=q('#quick'); c.innerHTML='';
  qs.forEach(p=>{
    const b=document.createElement('button');
    b.textContent = p.length>22?p.slice(0,21)+'…':p;
    b.onclick = ()=>sendText(p);
    c.appendChild(b);
  });
}
q('#search').addEventListener('input', renderProjects);

function show(id){ document.querySelectorAll('.scr').forEach(s=>s.classList.remove('on'));
  q('#'+id).classList.add('on'); }

// Mostra a tela do picker pra ABRIR uma nova aba (ou focar uma existente).
function newTab(){ openingNew=true; hidePerm();
  q('#pickerback').style.display = Object.keys(tabs).length ? '' : 'none';
  show('picker'); loadProjects(); }
// Voltar do picker pra aba ativa (se houver alguma aberta).
function back(){ if(active()){ show('chat'); } }

function shutdown(){
  if(!confirm('Encerrar a aplicação? O servidor no PC vai desligar e você precisará iniciá-lo de novo.')) return;
  api('/api/shutdown',{}).catch(()=>{});
  document.body.innerHTML='<div style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">⏻ Aplicação encerrada.<br><br>Você já pode fechar esta aba.</div>';
}

function restartApp(){
  if(!confirm('Reiniciar a aplicação? O servidor vai recarregar com as últimas alterações.')) return;
  api('/api/restart',{}).catch(()=>{});
  document.body.innerHTML='<div id="restartmsg" style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">🔄 Reiniciando...<br><br><span style="font-size:16px;color:#8bc34a">Reconectando automaticamente...</span></div>';
  // Fica tentando até o servidor responder, então recarrega a página
  function pollRestart(){
    fetch('/api/projects?t='+encodeURIComponent(T))
      .then(()=>location.reload())
      .catch(()=>setTimeout(pollRestart, 1500));
  }
  setTimeout(pollRestart, 1000);
}

function openPath(p){
  openingNew=true;
  api('/api/open',{path:p}).catch(()=>{});
  // a aba aparece/foca quando chegar o evento 'load' (com a chave do projeto)
}
function openCustom(){ const p=q('#custompath').value.trim(); if(p){ q('#custompath').value=''; openPath(p); } }

// ---------- Barra de abas ----------
function renderTabs(){
  const bar = q('#tabbar');
  bar.innerHTML='';
  tabOrder.forEach(k=>{
    const tb = tabs[k]; if(!tb) return;
    const el = document.createElement('div');
    el.className = 'tab' + (k===activeKey ? ' active' : '')
                 + (tb.permId && k!==activeKey ? ' alert' : '')
                 + (k===dragKey ? ' dragging' : '');
    el.dataset.key = k;
    el.draggable = true;
    el.onclick = ()=>{ if(!dragKey) switchTab(k); };
    // drag desktop
    el.addEventListener('dragstart', e=>{
      dragKey=k; e.dataTransfer.effectAllowed='move';
      setTimeout(()=>renderTabs(), 0); // mostra visual de dragging
    });
    el.addEventListener('dragover', e=>{ e.preventDefault(); onDragOver(k); });
    el.addEventListener('drop', e=>{ e.preventDefault(); });
    el.addEventListener('dragend', ()=>{ dragKey=null; renderTabs(); });
    // drag touch
    el.addEventListener('touchstart', e=>startTouchDrag(e, k), {passive:true});
    const lab = document.createElement('span');
    lab.className = 'tlabel';
    let pre = '';
    if(tb.busy) pre = '⏳ ';
    else if(tb.unread && k!==activeKey) pre = '🟢 ';
    else if(tb.permId && k!==activeKey) pre = '⚠ ';
    lab.textContent = pre + tb.name;
    const tabCost = (usageData.tab_usd||{})[k];
    if(tabCost > 0){
      const badge = document.createElement('span');
      badge.className = 'tcost';
      badge.textContent = '$'+tabCost.toFixed(4);
      badge.title = 'Custo desta sessão';
      el.appendChild(badge);
    }
    const folder = document.createElement('button');
    folder.className='tclose'; folder.textContent='📂';
    folder.title='Abrir pasta no Explorer';
    folder.onclick = (e)=>{ e.stopPropagation(); api('/api/open_folder',{path:tb.path}).catch(()=>{}); };
    const x = document.createElement('button');
    x.className='tclose'; x.textContent='✕';
    x.onclick = (e)=>{ e.stopPropagation(); if(!dragKey) closeTab(k); };
    el.appendChild(lab); el.appendChild(folder); el.appendChild(x);
    bar.appendChild(el);
  });
  const add = document.createElement('button');
  add.className='tadd'; add.textContent='＋';
  add.title='Nova aba'; add.onclick = newTab;
  bar.appendChild(add);
  bar.classList.toggle('on', tabOrder.length>0);
}

// ---- Drag & drop de abas ----
let dragKey=null, dragHoldTimer=null, dragStartX=0, dragStartY=0;

function onDragOver(overKey){
  if(!dragKey || dragKey===overKey) return;
  const newOrder = tabOrder.filter(k=>k!==dragKey);
  const idx = newOrder.indexOf(overKey);
  newOrder.splice(idx, 0, dragKey);
  if(newOrder.join()!==tabOrder.join()){ tabOrder=newOrder; renderTabs(); }
}

function startTouchDrag(e, key){
  const t=e.touches[0];
  dragStartX=t.clientX; dragStartY=t.clientY;
  dragHoldTimer=setTimeout(()=>{
    dragKey=key; renderTabs();
    try{ navigator.vibrate&&navigator.vibrate(30); }catch(_){}
  }, 250);
}

document.addEventListener('touchmove', e=>{
  if(!dragKey){
    if(dragHoldTimer && e.touches.length){
      const t=e.touches[0];
      if(Math.abs(t.clientX-dragStartX)>8||Math.abs(t.clientY-dragStartY)>8){
        clearTimeout(dragHoldTimer); dragHoldTimer=null;
      }
    }
    return;
  }
  e.preventDefault();
  const t=e.touches[0];
  const tabEls=[...q('#tabbar').querySelectorAll('.tab')];
  let insertBefore=null;
  for(const el of tabEls){
    if(el.dataset.key===dragKey) continue;
    const r=el.getBoundingClientRect();
    if(t.clientX < r.left+r.width/2){ insertBefore=el.dataset.key; break; }
  }
  const newOrder=tabOrder.filter(k=>k!==dragKey);
  if(insertBefore){ newOrder.splice(newOrder.indexOf(insertBefore),0,dragKey); }
  else { newOrder.push(dragKey); }
  if(newOrder.join()!==tabOrder.join()){ tabOrder=newOrder; renderTabs(); }
},{passive:false});

document.addEventListener('touchend', ()=>{
  clearTimeout(dragHoldTimer); dragHoldTimer=null;
  if(dragKey){ dragKey=null; renderTabs(); }
});

function switchTab(key){
  const tb = tabs[key]; if(!tb) return;
  activeKey = key; tb.unread = false;
  openingNew = false;
  if(toastKey===key) hideToast();
  q('#ctitle').textContent = tb.name || 'Claude';
  renderLog(tb);
  if(tb.weburl) showWeb(tb.weburl); else hideWeb();
  if(tb.permId) showPermActive(tb); else hidePerm();
  setBusy(tb.busy);
  show('chat');
  renderTabs();
}

function closeTab(key){
  const tb = tabs[key]; if(!tb) return;
  if(tb.busy && !confirm('Esta aba está ocupada (Claude trabalhando). Fechar mesmo assim?')) return;
  api('/api/close',{path:tb.path}).catch(()=>{});
  // a remoção acontece quando chegar o evento 'closed'
}

// ---------- Log / mensagens ----------
function addMsg(cls, text, prefix){
  const d=document.createElement('div'); d.className='msg '+cls;
  d.textContent=(prefix||'')+text;
  // Botao de copiar apenas nas mensagens do Claude
  if(cls==='claude'){
    const btn=document.createElement('button');
    btn.className='copybtn'; btn.textContent='📋';
    btn.title='Copiar mensagem';
    btn.onclick=(e)=>{
      e.stopPropagation();
      navigator.clipboard.writeText(text).then(()=>{
        btn.textContent='✓'; btn.classList.add('ok');
        setTimeout(()=>{ btn.textContent='📋'; btn.classList.remove('ok'); }, 1500);
      }).catch(()=>{ btn.textContent='✗'; setTimeout(()=>btn.textContent='📋',1500); });
    };
    d.appendChild(btn);
  }
  q('#log').appendChild(d);
  q('#log').scrollTop = q('#log').scrollHeight;
}
function renderItem(m){
  switch(m.type){
    case 'sys': addMsg('sys', m.text); break;
    case 'user': addMsg('user', m.text, 'Você: '); break;
    case 'assistant': addMsg('claude', m.text); break;
    case 'tool': addMsg('tool', '🔧 '+m.name+'\n'+(m.summary||'')); break;
    case 'result_out': addMsg('out', m.text); break;
    case 'error': addMsg('err', m.text); break;
  }
}
function renderLog(tb){
  q('#log').innerHTML='';
  (tb.items||[]).forEach(renderItem);
}
function setBusy(b){ const btn=q('#sendbtn');
  btn.disabled=b; btn.textContent = b?'...':'Enviar'; }

// ---------- Arquivo staged (chip no input) ----------
let stagedFile = null; // {name, path}

function setStagedFile(name, path){
  stagedFile = {name, path};
  q('#chipname').textContent = '📎 ' + name;
  q('#filechip').classList.add('on');
}
function clearStagedFile(){
  stagedFile = null;
  q('#filechip').classList.remove('on');
  q('#chipname').textContent = '';
}

// ---------- Enviar / parar / limpar ----------
function sendText(t){ const tb=active(); if(!tb) return;
  if(tb.busy){ addMsg('sys','(aguarde a resposta atual desta aba)'); return; }
  api('/api/send',{text:t, path:tb.path}); }

function sendMsg(){
  const e=q('#entry');
  const t=e.value.trim();
  if(!t && !stagedFile) return;
  const tb=active(); if(!tb) return;
  if(tb.busy){ addMsg('sys','(aguarde a resposta atual desta aba)'); return; }
  e.value='';
  const body={path:tb.path};
  if(t) body.text=t;
  if(stagedFile) body.file_path=stagedFile.path;
  clearStagedFile();
  api('/api/send', body);
}

async function uploadFile(input){
  const tb = active(); if(!tb) return;
  if(tb.busy){ addMsg('sys','(aguarde a resposta atual desta aba)'); input.value=''; return; }
  const file = input.files[0]; if(!file) return;
  input.value = '';

  const btn = q('#uploadbtn');
  btn.textContent = '⏳';
  btn.disabled = true;

  try {
    const fd = new FormData();
    fd.append('file', file);
    const r = await fetch('/api/upload?t='+encodeURIComponent(T), {method:'POST', body:fd});
    const j = await r.json();
    if(j.ok){
      setStagedFile(j.name, j.path);
      q('#entry').focus();
    } else {
      addMsg('err', 'Erro no upload: '+(j.error||'desconhecido'));
    }
  } catch(e){
    addMsg('err', 'Falha no upload: '+e);
  } finally {
    btn.textContent = '📎';
    btn.disabled = false;
  }
}

// ---------- Ctrl+V — colar imagem da area de transferencia ----------
document.addEventListener('paste', async (e) => {
  const tb = active(); if(!tb) return;
  const items = e.clipboardData?.items;
  if(!items) return;
  for(const item of items){
    if(item.type.startsWith('image/')){
      e.preventDefault();
      const blob = item.getAsFile(); if(!blob) continue;
      const btn = q('#uploadbtn');
      btn.textContent = '⏳';
      btn.disabled = true;
      try{
        const fd = new FormData();
        fd.append('file', blob, 'colado.png');
        const r = await fetch('/api/paste?t='+encodeURIComponent(T), {method:'POST', body:fd});
        const j = await r.json();
        if(j.ok){
          setStagedFile(j.name, j.path);
          q('#entry').focus();
        } else {
          addMsg('err', 'Erro ao colar imagem: '+(j.error||''));
        }
      } catch(err){
        addMsg('err', 'Erro ao colar: '+err);
      } finally {
        btn.textContent = '📎';
        btn.disabled = false;
      }
      break;
    }
  }
});

function interrupt(){ const tb=active(); if(!tb) return;
  hidePerm(); addMsg('sys','⏹ parando...');
  api('/api/interrupt',{path:tb.path}).catch(()=>{}); }
function clearChat(){ const tb=active(); if(!tb) return;
  if(!confirm('Limpar a conversa desta aba? O Claude vai esquecer o histórico deste projeto.')) return;
  hidePerm(); setBusy(false);
  q('#log').innerHTML='<div class="msg sys">🧹 limpando...</div>';
  api('/api/clear',{path:tb.path}).catch(()=>{}); }

// ---------- Permissões ----------
function showPermActive(tb){
  q('#permq').textContent='O Claude quer usar: '+tb.permName;
  q('#permd').textContent=tb.permSummary||'';
  q('#perm').classList.add('on');
}
function hidePerm(){ q('#perm').classList.remove('on'); }

// Banner de aviso quando uma aba EM SEGUNDO PLANO pede permissão.
let toastKey=null;
function showToast(key){
  const tb=tabs[key]; if(!tb) return;
  toastKey=key;
  q('#toastmsg').textContent='⚠ '+tb.name+' precisa da sua permissão';
  q('#toast').classList.add('on');
  try{ if(navigator.vibrate) navigator.vibrate([120,60,120]); }catch(e){}
}
function hideToast(){ q('#toast').classList.remove('on'); toastKey=null; }
function toastGo(){ const k=toastKey; hideToast(); if(k) switchTab(k); }
function answer(ok){ const tb=active(); if(!tb||!tb.permId) return;
  api('/api/permission',{id:tb.permId,allow:ok});
  tb.permId=null; addMsg('sys',(ok?'✓ Aprovado':'✗ Negado'));
  hidePerm(); renderTabs(); }

// ---------- Aprovacao automatica (LIGA/DESLIGA) ----------
let autoOn=false;
function setAuto(on){
  autoOn=!!on;
  const b=q('#autobtn');
  b.textContent = autoOn ? '🤖 Auto: ON' : '🤖 Auto: OFF';
  b.classList.toggle('autoon', autoOn);
  b.classList.toggle('autooff', !autoOn);
}
function toggleAuto(){
  const v=!autoOn;
  setAuto(v);                       // resposta visual imediata
  api('/api/auto',{on:v});          // o servidor confirma via evento 'auto'
}

// ---------- Link web (servidor de dev detectado) ----------
function showWeb(u){ const a=q('#weblink'); a.href=u; a.classList.add('on'); }
function hideWeb(){ q('#weblink').classList.remove('on'); }

// ---------- Eventos do servidor (SSE) ----------
function handleEvent(m){
  if(m.type==='auto'){ setAuto(m.on); return; }
  if(m.type==='usage'){ setUsage(m); return; }    // atualiza painel de custo
  const key = m.key;
  if(!key) return;
  const tb = tab(key);
  switch(m.type){
    case 'load':
      tb.path = m.path || tb.path;
      tb.name = m.name || tb.name;
      tb.items = m.items || [];
      tb.busy = !!m.busy;
      tb.weburl = m.weburl || null;
      renderTabs();
      if(openingNew || !activeKey || key===activeKey) switchTab(key);
      break;
    case 'closed':
      delete tabs[key];
      tabOrder = tabOrder.filter(k=>k!==key);
      if(toastKey===key) hideToast();
      if(activeKey===key){
        activeKey=null;
        if(tabOrder.length) switchTab(tabOrder[0]);
        else { hidePerm(); hideWeb(); newTab(); }
      }
      renderTabs();
      break;
    case 'permission':
      tb.permId=m.id; tb.permName=m.name; tb.permSummary=m.summary;
      if(key===activeKey) showPermActive(tb);
      else { tb.unread=true; showToast(key); }
      renderTabs();
      break;
    case 'busy':
      tb.busy=!!m.busy;
      if(!m.busy && m.cost){
        const it={type:'sys', text:'(custo: $'+Number(m.cost).toFixed(4)+')'};
        tb.items.push(it); if(key===activeKey) renderItem(it);
      }
      if(key===activeKey) setBusy(tb.busy);
      renderTabs();
      break;
    case 'weburl':
      tb.weburl=m.url;
      if(key===activeKey) showWeb(m.url);
      break;
    default:
      tb.items.push(m);
      if(key===activeKey) renderItem(m);
      else if(m.type!=='sys'){ tb.unread=true; renderTabs(); }
  }
}

function connect(){
  const es = new EventSource('/api/events?t='+encodeURIComponent(T));
  es.onmessage = (e)=>{
    const m = JSON.parse(e.data);
    if(m.type==='hello'){
      // Reconstrói TODAS as abas abertas (reconexão / relogar no celular).
      setAuto(m.auto);
      setUsage({session_usd: m.session_usd||0, total_usd: m.total_usd||0,
                by_project: m.by_project||{}, by_day: m.by_day||{}});
      const incoming = {};
      (m.tabs||[]).forEach(t=>{
        const tb = tab(t.key);  // tab() já adiciona ao tabOrder se nova
        tb.path=t.path; tb.name=t.name; tb.items=t.items||[];
        tb.busy=!!t.busy; tb.weburl=t.weburl||null;
        incoming[t.key]=true;
      });
      // remove abas que o servidor não conhece mais
      Object.keys(tabs).forEach(k=>{ if(!incoming[k]){ delete tabs[k]; tabOrder=tabOrder.filter(o=>o!==k); } });
      // garante que abas do servidor estejam em tabOrder (preservando ordem já existente)
      (m.tabs||[]).forEach(t=>{ if(!tabOrder.includes(t.key)) tabOrder.push(t.key); });
      renderTabs();
      if(activeKey && tabs[activeKey]) switchTab(activeKey);
      else if((m.tabs||[]).length) switchTab(m.tabs[0].key);
      else { show('picker'); q('#pickerback').style.display='none'; }
      return;
    }
    handleEvent(m);
  };
  es.onerror = ()=>{ /* o EventSource reconecta sozinho */ };
}

loadProjects();
connect();
</script>
</body>
</html>
"""


def main():
    lan = f"http://{LAN_IP}:{PORT}/?t={TOKEN}"
    local = f"http://127.0.0.1:{PORT}/?t={TOKEN}"
    ts = f"http://{TS_IP}:{PORT}/?t={TOKEN}" if TS_IP else None

    lines = []
    if ts:
        lines += ["Da RUA (Tailscale ligado no celular):", "  " + ts, ""]
    else:
        lines += ["Tailscale NAO detectado. Instale/ligue o Tailscale pra usar da rua.",
                  ""]
    lines += ["Em casa (mesma rede Wi-Fi):", "  " + lan, "",
              "Neste PC:", "  " + local, ""]
    try:
        with open(os.path.join(_HERE, "claude_web_url.txt"), "w",
                  encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        pass

    print("\n" + "=" * 60)
    print(" CLAUDE WEB no ar!")
    print("=" * 60)
    for ln in lines:
        print(" " + ln)
    print(" (enderecos tambem salvos em claude_web_url.txt)")
    print("=" * 60 + "\n")
    try:
        webbrowser.open(local)
    except Exception:
        pass
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
