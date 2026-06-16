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
    # ── 📱 Rode pro celular ────────────────────────────────────────────────
    (
        "📱 Rode pro celular — siga EXATAMENTE estas etapas na ordem:\n"
        "\n"
        "## ETAPA 1 — Analise o projeto\n"
        "Leia a estrutura de arquivos (ls, find ou Glob) e identifique:\n"
        "- FRONT-END: existe package.json com script 'dev'/'start'? Ha pasta "
        "frontend/, client/, web/? Ha vite.config.*, next.config.*, vue.config.*?\n"
        "- BACK-END: existe requirements.txt, pyproject.toml, Pipfile, app.py, "
        "main.py, server.js, index.js, manage.py, Cargo.toml, go.mod? O codigo "
        "tem rotas de API, banco de dados, autenticacao? Se sim, e um back-end.\n"
        "Liste o que encontrou antes de continuar.\n"
        "\n"
        "## ETAPA 2 — Identifique as portas padrao\n"
        "Para cada servidor encontrado, determine a porta padrao:\n"
        "- Vite: 5173 | Next.js: 3000 | CRA: 3000 | Vue CLI: 8080\n"
        "- FastAPI/uvicorn: 8000 | Flask: 5000 | Django: 8000\n"
        "- Express/Node: 3000 | http.server: 8000\n"
        "Se a porta ja estiver configurada no codigo (vite.config.*, .env, "
        "settings.py etc.), use essa.\n"
        "\n"
        "## ETAPA 3 — Verifique se cada porta esta livre\n"
        "Para CADA porta identificada, rode este script Python:\n"
        "  python3 -c \"\n"
        "import socket\n"
        "port = PORTA\n"
        "with socket.socket() as s:\n"
        "    try: s.bind(('', port)); print(f'LIVRE:{port}')\n"
        "    except: print(f'OCUPADA:{port}')\n"
        "\"\n"
        "\n"
        "## ETAPA 4 — Se a porta estiver OCUPADA, troque e adapte o codigo\n"
        "Para cada porta ocupada:\n"
        "a) Encontre a proxima porta livre (tente +1, +2... ate achar).\n"
        "b) Atualize o codigo/config do projeto para usar a nova porta:\n"
        "   - Vite: edite vite.config.* adicionando server: { port: NOVA }\n"
        "   - CRA: edite .env setando PORT=NOVA\n"
        "   - Next.js: use flag -p NOVA no comando\n"
        "   - uvicorn/FastAPI: use --port NOVA no comando\n"
        "   - Flask: mude app.run(port=NOVA) ou use variavel de ambiente\n"
        "   - Express: mude a constante PORT no codigo ou .env\n"
        "   - Django: use a porta como argumento do runserver\n"
        "c) Se o front-end faz chamadas para o back-end em porta hardcoded "
        "(ex.: fetch('http://localhost:8000')), atualize essas referencias tambem.\n"
        "\n"
        "## ETAPA 5 — Suba os servidores\n"
        "Inicie CADA servidor em background, escutando em 0.0.0.0 (para acesso "
        "pelo Tailscale no celular). Use & ou Start-Job para nao travar.\n"
        "Flags de host por framework:\n"
        "- Vite: npm run dev -- --host 0.0.0.0\n"
        "- Next.js: next dev -H 0.0.0.0\n"
        "- CRA: set HOST=0.0.0.0 && npm start  (Windows)\n"
        "- uvicorn: uvicorn main:app --host 0.0.0.0 --port PORTA\n"
        "- Flask: flask run --host 0.0.0.0 --port PORTA\n"
        "- Django: python manage.py runserver 0.0.0.0:PORTA\n"
        "- Express: o HOST=0.0.0.0 normalmente ja e o padrao\n"
        "\n"
        "## ETAPA 6 — Reporte\n"
        "Diga claramente:\n"
        "- O que foi encontrado (front / back / fullstack)\n"
        "- Quais portas estavam ocupadas e quais foram trocadas\n"
        "- A URL completa de cada servidor (use o IP Tailscale se souber, "
        "senao diga qual porta usar: ex. http://IP-TAILSCALE:5173)"
    ),
    # ── 💻 Rode no computador ──────────────────────────────────────────────
    (
        "💻 Rode no computador — siga EXATAMENTE estas etapas na ordem:\n"
        "\n"
        "## ETAPA 1 — Analise o projeto\n"
        "Leia a estrutura de arquivos (ls, find ou Glob) e identifique:\n"
        "- FRONT-END: existe package.json com script 'dev'/'start'? Ha pasta "
        "frontend/, client/, web/? Ha vite.config.*, next.config.*, vue.config.*?\n"
        "- BACK-END: existe requirements.txt, pyproject.toml, Pipfile, app.py, "
        "main.py, server.js, index.js, manage.py, Cargo.toml, go.mod? O codigo "
        "tem rotas de API, banco de dados, autenticacao? Se sim, e um back-end.\n"
        "Liste o que encontrou antes de continuar.\n"
        "\n"
        "## ETAPA 2 — Identifique as portas padrao\n"
        "Para cada servidor encontrado, determine a porta padrao:\n"
        "- Vite: 5173 | Next.js: 3000 | CRA: 3000 | Vue CLI: 8080\n"
        "- FastAPI/uvicorn: 8000 | Flask: 5000 | Django: 8000\n"
        "- Express/Node: 3000 | http.server: 8000\n"
        "Se a porta ja estiver configurada no codigo (vite.config.*, .env, "
        "settings.py etc.), use essa.\n"
        "\n"
        "## ETAPA 3 — Verifique se cada porta esta livre\n"
        "Para CADA porta identificada, rode este script Python:\n"
        "  python3 -c \"\n"
        "import socket\n"
        "port = PORTA\n"
        "with socket.socket() as s:\n"
        "    try: s.bind(('', port)); print(f'LIVRE:{port}')\n"
        "    except: print(f'OCUPADA:{port}')\n"
        "\"\n"
        "\n"
        "## ETAPA 4 — Se a porta estiver OCUPADA, troque e adapte o codigo\n"
        "Para cada porta ocupada:\n"
        "a) Encontre a proxima porta livre (tente +1, +2... ate achar).\n"
        "b) Atualize o codigo/config do projeto para usar a nova porta:\n"
        "   - Vite: edite vite.config.* adicionando server: { port: NOVA }\n"
        "   - CRA: edite .env setando PORT=NOVA\n"
        "   - Next.js: use flag -p NOVA no comando\n"
        "   - uvicorn/FastAPI: use --port NOVA no comando\n"
        "   - Flask: mude app.run(port=NOVA) ou use variavel de ambiente\n"
        "   - Express: mude a constante PORT no codigo ou .env\n"
        "   - Django: use a porta como argumento do runserver\n"
        "c) Se o front-end faz chamadas para o back-end em porta hardcoded "
        "(ex.: fetch('http://localhost:8000')), atualize essas referencias tambem.\n"
        "\n"
        "## ETAPA 5 — Suba os servidores\n"
        "Inicie CADA servidor em background, escutando em 127.0.0.1 (somente "
        "localhost, sem expor na rede). Use & ou Start-Job para nao travar.\n"
        "Comandos padrao por framework:\n"
        "- Vite: npm run dev (ja sobe em localhost por padrao)\n"
        "- Next.js: next dev\n"
        "- CRA: npm start\n"
        "- uvicorn: uvicorn main:app --host 127.0.0.1 --port PORTA\n"
        "- Flask: flask run --host 127.0.0.1 --port PORTA\n"
        "- Django: python manage.py runserver 127.0.0.1:PORTA\n"
        "- Express: node server.js (ou npm start)\n"
        "\n"
        "## ETAPA 6 — Reporte\n"
        "Diga claramente:\n"
        "- O que foi encontrado (front / back / fullstack)\n"
        "- Quais portas estavam ocupadas e quais foram trocadas\n"
        "- A URL completa de cada servidor (http://localhost:PORTA)"
    ),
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
import time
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
from starlette.routing import Mount, Route
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.staticfiles import StaticFiles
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
PROMPT_HISTORY_FILE = os.path.join(_HERE, "claude_web_prompt_history.json")
WEBURLS_FILE = os.path.join(_HERE, "claude_web_weburls.json")
MAX_RECENTS = 30
MAX_TRANSCRIPT_ITEMS = 200   # maximo de itens salvos por projeto
MAX_PROMPT_HISTORY_ITEMS = 300  # maximo de prompts salvos por projeto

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


def load_prompt_history():
    """Carrega o historico de prompts enviados, por projeto."""
    try:
        with open(PROMPT_HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_prompt_history(history):
    """Persiste o historico de prompts em disco (trunca cada projeto)."""
    try:
        out = {}
        for key, items in history.items():
            out[key] = items[-MAX_PROMPT_HISTORY_ITEMS:]
        with open(PROMPT_HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def record_prompt(key, path, text):
    """Guarda um prompt enviado no historico do projeto (e persiste)."""
    if not text or not text.strip():
        return
    entry = {
        "text": text,
        "ts": time.time(),
        "path": path,
    }
    items = S.prompt_history.setdefault(key, [])
    items.append(entry)
    if len(items) > MAX_PROMPT_HISTORY_ITEMS:
        del items[: len(items) - MAX_PROMPT_HISTORY_ITEMS]
    save_prompt_history(S.prompt_history)


def load_weburls():
    """Carrega URLs de front salvas por projeto (chave = caminho normalizado)."""
    try:
        with open(WEBURLS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_weburls(weburls):
    try:
        with open(WEBURLS_FILE, "w", encoding="utf-8") as f:
            json.dump(weburls, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

LABELS_FILE = os.path.join(_HERE, "claude_web_labels.json")

def load_labels():
    """Carrega nomes customizados de projetos (key -> label)."""
    try:
        with open(LABELS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_labels(labels):
    try:
        with open(LABELS_FILE, "w", encoding="utf-8") as f:
            json.dump(labels, f, ensure_ascii=False, indent=2)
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
        self.prompt_history = load_prompt_history()  # key(cwd) -> lista de prompts enviados (restaurado do disco)
        self.weburls = load_weburls()  # key(cwd) -> URL do front (persistida em disco)
        self.labels = load_labels()    # key(cwd) -> nome customizado do projeto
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
    key = norm(cwd)
    if key in S.labels:
        return S.labels[key]
    return os.path.basename(cwd.rstrip("\\/")) or cwd


def scan_url(text, key):
    m = URL_RE.search(text or "")
    if m:
        url = to_phone_url(m.group(0))
        S.weburls[key] = url
        save_weburls(S.weburls)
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
    return FileResponse(os.path.join(_HERE, "static", "index.html"))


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


async def api_rename(request):
    """Renomeia um projeto (define label customizado)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    label = (body.get("label") or "").strip()
    if not path:
        return JSONResponse({"error": "path obrigatorio"}, status_code=400)
    key = norm(path)
    if key not in S.paths:
        return JSONResponse({"error": "projeto nao aberto"}, status_code=404)
    if label:
        S.labels[key] = label
    else:
        S.labels.pop(key, None)  # remove label -> volta ao nome da pasta
    save_labels(S.labels)
    # Notifica todos os clientes com o novo nome
    broadcast({"type": "rename", "key": key, "name": proj_name(path)})
    return JSONResponse({"ok": True, "name": proj_name(path)})


async def run_shell_cmd(cmd: str, path: str):
    """Executa um comando shell e faz streaming da saída ao vivo via SSE."""
    key = norm(path)
    emit(key, {"type": "user", "text": f"$ {cmd}"})
    emit(key, {"type": "busy", "busy": True, "key": key})
    try:
        proc = await asyncio.create_subprocess_shell(
            cmd,
            cwd=path if os.path.isdir(path) else None,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
        )
        buffer = ""
        async for raw in proc.stdout:
            line = raw.decode("utf-8", errors="replace").rstrip()
            buffer += line + "\n"
            emit(key, {"type": "assistant", "text": buffer.strip()})
        await proc.wait()
        rc = proc.returncode
        if rc != 0:
            emit(key, {"type": "sys", "text": f"⚠️ Saiu com código {rc}"})
        else:
            emit(key, {"type": "sys", "text": "✅ Comando concluído"})
    except Exception as e:
        emit(key, {"type": "error", "text": f"Erro ao executar: {e}"})
    finally:
        broadcast({"type": "busy", "busy": False, "key": key})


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

    # Comando shell: mensagens começando com "!" rodam direto no terminal
    if text.startswith("!"):
        cmd = text[1:].strip()
        if cmd:
            asyncio.create_task(run_shell_cmd(cmd, path))
        return JSONResponse({"ok": True})

    if text:
        record_prompt(norm(path), path, text)

    if claude_text:
        if BACKEND == "antigravity":
            asyncio.create_task(run_send_antigravity(claude_text, path, display_text=display_text))
        else:
            asyncio.create_task(run_send(claude_text, path, display_text=display_text))
    return JSONResponse({"ok": True})


async def api_prompt_history(request):
    """Retorna o historico de prompts enviados de um projeto (ou de todos)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path = request.query_params.get("path", "").strip()
    if path:
        key = norm(path)
        items = list(reversed(S.prompt_history.get(key, [])))
        return JSONResponse({"items": items})
    # sem path: agrega todos os projetos, ordenado por mais recente
    all_items = []
    for key, items in S.prompt_history.items():
        for it in items:
            all_items.append({**it, "key": key, "project": proj_name(it.get("path", key))})
    all_items.sort(key=lambda x: x.get("ts", 0), reverse=True)
    return JSONResponse({"items": all_items[:MAX_PROMPT_HISTORY_ITEMS]})


async def api_prompt_history_clear(request):
    """Limpa o historico de prompts de um projeto."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    if not path:
        return JSONResponse({"error": "path obrigatorio"}, status_code=400)
    key = norm(path)
    S.prompt_history.pop(key, None)
    save_prompt_history(S.prompt_history)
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



async def api_weburl_set(request):
    """Define (ou limpa) manualmente a URL do front de um projeto."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    url = (body.get("url") or "").strip()
    if not path:
        return JSONResponse({"error": "path obrigatorio"}, status_code=400)
    key = norm(path)
    if url:
        S.weburls[key] = url
    else:
        S.weburls.pop(key, None)
    save_weburls(S.weburls)
    broadcast({"type": "weburl", "url": url or None, "key": key})
    return JSONResponse({"ok": True})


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


# ================ PORTAS ABERTAS (Python/Node) ================

DEV_PROCESS_NAMES = (
    "python", "python3", "python.exe",
    "node", "node.exe",
    "nodejs",
)


def _windows_process_list():
    """Lista todos os processos do Windows com PID, nome e linha de comando via PowerShell."""
    try:
        ps_cmd = (
            "Get-CimInstance Win32_Process | "
            "Select-Object ProcessId,Name,CommandLine | ConvertTo-Json -Compress"
        )
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            text=True, errors="ignore", stderr=subprocess.DEVNULL, timeout=20,
        )
        data = json.loads(out)
        if isinstance(data, dict):
            data = [data]
        result = []
        for item in data:
            pid = item.get("ProcessId")
            if pid is None:
                continue
            result.append({
                "pid": int(pid),
                "name": item.get("Name") or "?",
                "cmdline": item.get("CommandLine") or "",
            })
        return result
    except Exception:
        log.exception("erro ao listar processos (powershell)")
        return []


def _unix_process_list():
    """Lista todos os processos lendo /proc (Linux/Mac)."""
    result = []
    try:
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            pid = int(entry)
            try:
                with open(f"/proc/{pid}/comm") as f:
                    name = f.read().strip()
            except Exception:
                continue
            cmdline = ""
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as f:
                    cmdline = f.read().replace(b"\x00", b" ").strip().decode(errors="ignore")
            except Exception:
                pass
            result.append({"pid": pid, "name": name, "cmdline": cmdline})
    except Exception:
        log.exception("erro ao listar /proc")
    return result


def _all_processes():
    return _windows_process_list() if os.name == "nt" else _unix_process_list()


def _is_dev_name(name):
    name_lower = (name or "").lower()
    base = name_lower[:-4] if name_lower.endswith(".exe") else name_lower
    return base in DEV_PROCESS_NAMES or name_lower in DEV_PROCESS_NAMES


def list_open_ports():
    """Lista portas TCP em LISTENING com PID, nome do processo e linha de comando."""
    entries = []

    if os.name == "nt":
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            text=True, errors="ignore", stderr=subprocess.DEVNULL,
        )
        for line in out.splitlines():
            line = line.strip()
            if not line.startswith("TCP"):
                continue
            parts = line.split()
            if len(parts) < 4:
                continue
            local, state, pid_str = parts[1], parts[3], parts[-1]
            if state != "LISTENING" or not pid_str.isdigit():
                continue
            addr, _, port_str = local.rpartition(":")
            if not port_str.isdigit():
                continue
            pid = int(pid_str)
            entries.append({"proto": "tcp", "addr": addr, "port": int(port_str), "pid": pid})
    else:
        try:
            out = subprocess.check_output(
                ["ss", "-tlnp"], text=True, errors="ignore", stderr=subprocess.DEVNULL,
            )
            lines = out.splitlines()[1:]
        except Exception:
            out = subprocess.check_output(
                ["netstat", "-tlnp"], text=True, errors="ignore", stderr=subprocess.DEVNULL,
            )
            lines = [l for l in out.splitlines() if "LISTEN" in l]
        for line in lines:
            m = re.search(r":(\d+)\s+.*?(?:pid=|,pid=)(\d+)", line)
            if not m:
                continue
            port_str, pid_str = m.group(1), m.group(2)
            addr_m = re.search(r"(\S*):" + port_str, line)
            addr = addr_m.group(1) if addr_m else ""
            pid = int(pid_str)
            entries.append({"proto": "tcp", "addr": addr, "port": int(port_str), "pid": pid})

    procs = {p["pid"]: p for p in _all_processes()}

    seen = set()
    result = []
    for e in entries:
        key = (e["port"], e["pid"])
        if key in seen:
            continue
        seen.add(key)
        info = procs.get(e["pid"], {})
        name = info.get("name") or "?"
        e["process"] = name
        e["cmdline"] = info.get("cmdline", "")
        e["is_dev"] = _is_dev_name(name)
        e["is_self"] = (e["pid"] == os.getpid()) or (e["port"] == PORT)
        e["conflict_group"] = False
        result.append(e)

    result.sort(key=lambda x: x["port"])

    # marca grupos de portas consecutivas usadas por processos dev (ex.: vite
    # tentando 5173, 5174, 5175... porque a porta anterior já estava ocupada)
    dev_entries = sorted((e for e in result if e["is_dev"]), key=lambda x: x["port"])
    group = []

    def flush():
        if len(group) >= 2:
            for g in group:
                g["conflict_group"] = True

    for e in dev_entries:
        if group and e["port"] - group[-1]["port"] <= 1:
            group.append(e)
        else:
            flush()
            group = [e]
    flush()

    return result


def list_orphan_dev_processes():
    """Processos Python/Node que não estão escutando em nenhuma porta TCP."""
    listening_pids = {e["pid"] for e in list_open_ports()}
    orphans = []
    for p in _all_processes():
        if not _is_dev_name(p["name"]):
            continue
        if p["pid"] in listening_pids or p["pid"] == os.getpid():
            continue
        orphans.append(p)
    return orphans


async def api_ports(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        return JSONResponse({"ports": list_open_ports(), "self_port": PORT})
    except Exception as e:
        log.exception("erro api_ports")
        return JSONResponse({"error": str(e)}, status_code=500)


async def api_ports_orphans(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        return JSONResponse({"orphans": list_orphan_dev_processes()})
    except Exception as e:
        log.exception("erro api_ports_orphans")
        return JSONResponse({"error": str(e)}, status_code=500)


def _kill_pid(pid):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=True,
                        capture_output=True, text=True)
    else:
        os.kill(int(pid), 9)


async def api_kill_port(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    pid = body.get("pid")
    if not pid:
        return JSONResponse({"error": "pid obrigatorio"}, status_code=400)
    try:
        _kill_pid(pid)
        return JSONResponse({"ok": True})
    except subprocess.CalledProcessError as e:
        return JSONResponse({"error": e.stderr or str(e)}, status_code=500)
    except Exception as e:
        log.exception("erro api_kill_port")
        return JSONResponse({"error": str(e)}, status_code=500)


async def api_kill_many(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    pids = body.get("pids") or []
    errors = {}
    for pid in pids:
        try:
            _kill_pid(pid)
        except subprocess.CalledProcessError as e:
            errors[str(pid)] = e.stderr or str(e)
        except Exception as e:
            errors[str(pid)] = str(e)
    return JSONResponse({"ok": not errors, "errors": errors})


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
    Route("/api/rename", api_rename, methods=["POST"]),
    Route("/api/weburl", api_weburl_set, methods=["POST"]),
    Route("/api/prompt_history", api_prompt_history, methods=["GET"]),
    Route("/api/prompt_history/clear", api_prompt_history_clear, methods=["POST"]),
    Route("/api/ports", api_ports),
    Route("/api/ports/orphans", api_ports_orphans),
    Route("/api/ports/kill", api_kill_port, methods=["POST"]),
    Route("/api/ports/kill_many", api_kill_many, methods=["POST"]),
    Mount("/assets", StaticFiles(directory=os.path.join(_HERE, "static", "assets"))),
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


from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    await restore_open_tabs()
    yield

app = Starlette(routes=routes, lifespan=lifespan)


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
