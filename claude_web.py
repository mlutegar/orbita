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
CLAUDE_MODEL = "claude-sonnet-4-5"   # modelo padrão para o backend claude
GEMINI_API_KEY = ""
GEMINI_MODEL = "gemini-2.0-flash"

# Preços Gemini por 1M tokens (input, output) — usados para calcular custo estimado
GEMINI_PRICES = {
    "gemini-2.0-flash":          {"input": 0.075,  "output": 0.30},
    "gemini-2.0-flash-thinking": {"input": 0.075,  "output": 0.30},
    "gemini-2.5-flash":          {"input": 0.15,   "output": 0.60},
    "gemini-2.5-pro":            {"input": 1.25,   "output": 10.00},
    "gemini-1.5-pro":            {"input": 1.25,   "output": 5.00},
    "gemini-1.5-flash":          {"input": 0.075,  "output": 0.30},
}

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
# Prompts rapidos por projeto: {"<caminho_do_projeto>": ["prompt1", "prompt2", ...]}
# Ex: {"C:\\proj\\meu_app": ["rode os testes", "faca o build"]}
PROJECT_QUICK_PROMPTS = {}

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
import codecs
import shutil
import re


def get_claude_cmd():
    """Retorna o caminho correto do executável claude em qualquer plataforma.

    No Windows o CLI é instalado como script npm (.cmd) e shutil.which()
    sem extensão falha em create_subprocess_exec (WinError 193).
    """
    if sys.platform == "win32":
        return shutil.which("claude.cmd") or shutil.which("claude") or "claude"
    return shutil.which("claude") or "claude"
import json
import base64
import socket
import asyncio
import logging
import secrets
import tempfile
import mimetypes
import subprocess
import webbrowser
import urllib.request
from collections import deque

from starlette.applications import Starlette
from starlette.routing import Mount, Route
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response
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
except Exception:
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
    from claude_agent_sdk import SystemMessage
except Exception:
    SystemMessage = None
try:
    from claude_agent_sdk import CLIConnectionError
except Exception:
    class CLIConnectionError(Exception):
        pass

try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _HERE = os.getcwd()

# Pasta para arquivos anexados (imagens, etc.) — mantidos em disco para o Claude ler
UPLOAD_TMP_DIR = os.path.join(tempfile.gettempdir(), "claude_web_uploads")
os.makedirs(UPLOAD_TMP_DIR, exist_ok=True)

MAX_UPLOAD_SIZE = 30 * 1024 * 1024  # 30 MB por arquivo

# Limite do buffer de JSON do subprocess Claude (padrão SDK = 1 MB, insuficiente p/ imagens grandes)
SDK_MAX_BUFFER = 16 * 1024 * 1024  # 16 MB

_ALLOWED_UPLOAD_EXTS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp",
    ".md", ".txt", ".csv", ".json", ".py", ".js", ".ts", ".jsx", ".tsx",
    ".html", ".css", ".xml", ".yaml", ".yml", ".toml",
    ".sh", ".bash", ".zsh", ".log", ".ini", ".cfg", ".env",
    ".rs", ".go", ".java", ".c", ".cpp", ".h", ".hpp",
    ".rb", ".php", ".swift", ".kt", ".r", ".sql",
    # Arquivos compactados
    ".zip", ".rar", ".7z", ".tar", ".gz",
    # Documentos Office
    ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt",
}


def prune_old_uploads(max_age_hours=24):
    """Remove anexos temporarios antigos que nunca foram enviados ao Claude."""
    try:
        cutoff = time.time() - max_age_hours * 3600
        for name in os.listdir(UPLOAD_TMP_DIR):
            fp = os.path.join(UPLOAD_TMP_DIR, name)
            try:
                if os.path.isfile(fp) and os.path.getmtime(fp) < cutoff:
                    os.remove(fp)
            except OSError:
                pass
    except OSError:
        pass


RECENTS_FILE = os.path.join(_HERE, "claude_web_recents.json")
TRANSCRIPTS_FILE = os.path.join(_HERE, "claude_web_transcripts.json")
USAGE_FILE = os.path.join(_HERE, "claude_web_usage.json")
PROMPT_HISTORY_FILE = os.path.join(_HERE, "claude_web_prompt_history.json")
WEBURLS_FILE = os.path.join(_HERE, "claude_web_weburls.json")
GROUPS_FILE  = os.path.join(_HERE, "claude_web_groups.json")
TAGS_FILE    = os.path.join(_HERE, "claude_web_tags.json")
PORTS_FILE   = os.path.join(_HERE, "claude_web_ports.json")
PORT_HISTORY_FILE = os.path.join(_HERE, "claude_web_port_history.json")
PROJECT_NOTES_FILE = os.path.join(_HERE, "claude_web_project_notes.json")
SESSION_META_FILE = os.path.join(_HERE, "claude_web_session_meta.json")
TERM_OUTPUT_FILE  = os.path.join(_HERE, "claude_web_term_output.json")
TERM_HIST_FILE    = os.path.join(_HERE, "claude_web_term_history.json")
PIPELINE_FILE         = os.path.join(_HERE, "claude_web_pipeline.json")
PIPELINE_HISTORY_FILE = os.path.join(_HERE, "claude_web_pipeline_history.json")
DRAFTS_FILE           = os.path.join(_HERE, "claude_web_drafts.json")
TRANSCRIPTS_ARCHIVE_FILE = os.path.join(_HERE, "claude_web_transcripts_archive.json")
CONTEXTS_FILE             = os.path.join(_HERE, "claude_web_contexts.json")
MAX_RECENTS = 30
MAX_TRANSCRIPT_ITEMS = 200   # maximo de itens salvos por projeto (≈ N trocas completas)
CONTEXT_REPLAY_TURNS = 10   # pares user/assistant repassados ao Claude ao reiniciar sessao
MAX_PROMPT_HISTORY_ITEMS = 300  # maximo de prompts salvos por projeto
HELLO_ITEMS = 30             # mensagens enviadas no hello — reduzido de 100 para aliviar mobile (3G/4G)
                             # o restante é carregado sob demanda ao rolar para cima
TRANSCRIPT_ARCHIVE_DAYS = 30 # sessoes sem atividade ha N dias sao arquivadas (fora da memoria)

def load_config():
    global BACKEND, AUTO_APROVAR, NTFY_TOPIC, NTFY_SERVER
    global NOTIFY_ON_PERMISSION, NOTIFY_ON_DONE
    global PROJECT_FOLDERS, SCAN_ROOTS, QUICK_PROMPTS, PROJECT_QUICK_PROMPTS
    global GEMINI_API_KEY, GEMINI_MODEL, GEMINI_PRICES
    global TOKEN, CLAUDE_MODEL, CONTEXT_REPLAY_TURNS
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
        if "project_quick_prompts" in cfg: PROJECT_QUICK_PROMPTS = cfg["project_quick_prompts"]
        if "gemini_api_key" in cfg: GEMINI_API_KEY = cfg["gemini_api_key"]
        if "gemini_model" in cfg: GEMINI_MODEL = cfg["gemini_model"]
        if "claude_model" in cfg: CLAUDE_MODEL = cfg["claude_model"]
        if "context_replay_turns" in cfg: CONTEXT_REPLAY_TURNS = int(cfg["context_replay_turns"])
        if GEMINI_API_KEY:
            os.environ["GEMINI_API_KEY"] = GEMINI_API_KEY
        # Token: usa o do config se existir
        if "token" in cfg and cfg["token"]:
            TOKEN = cfg["token"]
    except FileNotFoundError:
        # Config nao existe ainda — gera token e salva
        pass
    except Exception:
        pass

def _atomic_write_json(path, data):
    """Grava JSON de forma atomica: escreve em .tmp e faz os.replace().
    Evita corromper o arquivo se o processo morrer no meio da escrita."""
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def save_config(cfg):
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    try:
        _atomic_write_json(cfg_path, cfg)
        load_config()
    except Exception:
        pass

load_config()

from logging.handlers import RotatingFileHandler
_log_handler = RotatingFileHandler(
    os.path.join(_HERE, "claude_web.log"),
    maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
_log_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logging.basicConfig(level=logging.INFO, handlers=[_log_handler])
log = logging.getLogger("claudeweb")

# Log dedicado para crashes do processo do CLI Claude (ex.: exit 3221226505).
crash_log = logging.getLogger("claudeweb.crash")
crash_log.propagate = False
try:
    _crash_h = RotatingFileHandler(
        os.path.join(_HERE, "claude_web_crashes.log"),
        maxBytes=2 * 1024 * 1024, backupCount=2, encoding="utf-8")
    _crash_h.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    crash_log.addHandler(_crash_h)
    crash_log.setLevel(logging.INFO)
except Exception:
    pass


def log_crash(key, err, phase):
    """Registra um crash do CLI num arquivo separado, com contexto util."""
    try:
        cwd = S.paths.get(key, "?")
        n = len(S.transcripts.get(key, []))
        crash_log.info(
            "CRASH phase=%s key=%s cwd=%s msgs=%d err=%r",
            phase, key, cwd, n, err)
    except Exception:
        pass

if not TOKEN:
    TOKEN = secrets.token_urlsafe(24)
    # Persiste o token gerado no config para que a URL nao mude a cada reinicio
    _cfg_path_for_token = os.path.join(_HERE, "claude_web_config.json")
    try:
        try:
            with open(_cfg_path_for_token, "r", encoding="utf-8") as _f:
                _cfg_data = json.load(_f)
        except Exception:
            _cfg_data = {}
        _cfg_data["token"] = TOKEN
        _atomic_write_json(_cfg_path_for_token, _cfg_data)
    except Exception:
        pass

URL_RE = re.compile(
    r'https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?(?:/[^\s"\')\]]*)?',
    re.I)


from cw.netutils import lan_ip, tailscale_ip

LAN_IP = lan_ip()
TS_IP = tailscale_ip()
PHONE_HOST = TS_IP or LAN_IP   # endereco que o celular deve usar
PHONE_URL = f"http://{PHONE_HOST}:{PORT}/?t={TOKEN}"  # link p/ abrir ao tocar no push


def _refresh_ips():
    """Recomputa TS_IP e LAN_IP globais (chamado a cada conexão SSE para
    detectar Tailscale que conectou APÓS a inicialização do servidor)."""
    global TS_IP, LAN_IP, PHONE_HOST, PHONE_URL
    new_ts = tailscale_ip()
    new_lan = lan_ip()
    if new_ts != TS_IP or new_lan != LAN_IP:
        TS_IP = new_ts
        LAN_IP = new_lan
        PHONE_HOST = TS_IP or LAN_IP
        PHONE_URL = f"http://{PHONE_HOST}:{PORT}/?t={TOKEN}"
        log.info("IPs atualizados: TS=%s LAN=%s", TS_IP, LAN_IP)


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
    """Dispara push no celular sem bloquear o resto. Tenta ate 3x com backoff."""
    if not NTFY_TOPIC:
        return
    delays = [0, 5, 15]  # tentativas: imediata, 5s, 15s
    for attempt, delay in enumerate(delays):
        if delay:
            await asyncio.sleep(delay)
        try:
            await asyncio.to_thread(_ntfy_sync, title, message, tags, priority, click)
            return  # sucesso — para
        except Exception:
            if attempt == len(delays) - 1:
                log.exception("erro ao enviar ntfy (todas as tentativas falharam)")
            else:
                log.warning("erro ntfy tentativa %d — vai tentar novamente", attempt + 1)


def load_recents():
    try:
        with open(RECENTS_FILE, "r", encoding="utf-8") as f:
            return [p for p in json.load(f) if isinstance(p, str) and os.path.isdir(p)]
    except Exception:
        return []


def save_recents(paths):
    try:
        _atomic_write_json(RECENTS_FILE, paths[:MAX_RECENTS])
    except Exception:
        pass


def load_transcripts():
    """Carrega historicos salvos de todos os projetos.

    Em caso de falha (arquivo corrompido ou ausente), tenta o backup .bak
    antes de retornar vazio — evita perda silenciosa de histórico em crash.
    """
    for path in (TRANSCRIPTS_FILE, TRANSCRIPTS_FILE + ".bak"):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    if path.endswith(".bak"):
                        logger.warning("Transcrições carregadas do backup (.bak) — o arquivo principal pode estar corrompido.")
                    return data
        except FileNotFoundError:
            continue
        except Exception as e:
            logger.error(f"Erro ao carregar transcrições de {path}: {e}")
            continue
    logger.warning("Nenhum arquivo de transcrições válido encontrado — iniciando com histórico vazio.")
    return {}


def _smart_truncate(items, limit):
    """Trunca a lista de itens preservando os N pares mais recentes user+assistant.

    Agrupa os itens em "trocas" (exchange): cada mensagem do usuário inicia uma
    troca que inclui todos os itens seguintes até a próxima mensagem do usuário.
    Descarta as trocas mais antigas primeiro, mantendo coerência narrativa —
    evita que o Claude veja perguntas sem as respostas correspondentes.
    """
    if len(items) <= limit:
        return items

    # Agrupa em trocas: [user_msg, ...respostas...] por troca
    exchanges = []
    current = []
    for item in items:
        if item.get("type") == "user" and current:
            exchanges.append(current)
            current = [item]
        else:
            current.append(item)
    if current:
        exchanges.append(current)

    # Mantém as trocas mais recentes que cabem no limite
    kept = []
    total = 0
    for exchange in reversed(exchanges):
        if total + len(exchange) > limit:
            break
        kept.insert(0, exchange)
        total += len(exchange)

    result = [item for exchange in kept for item in exchange]
    return result[-limit:]


def save_transcripts(transcripts):
    """Persiste os historicos em disco (trunca cada projeto em MAX_TRANSCRIPT_ITEMS).

    Antes de sobrescrever, copia o arquivo atual para .bak — assim load_transcripts()
    pode recuperar o backup em caso de crash durante a escrita.
    """
    try:
        out = {}
        for key, items in transcripts.items():
            # Nao salva itens de ferramenta/resultado — so o essencial pra leitura
            keep = [i for i in items if i.get("type") in ("user", "assistant", "sys", "error")]
            out[key] = _smart_truncate(keep, MAX_TRANSCRIPT_ITEMS)
        # Rotaciona backup antes de sobrescrever
        if os.path.exists(TRANSCRIPTS_FILE):
            try:
                import shutil
                shutil.copy2(TRANSCRIPTS_FILE, TRANSCRIPTS_FILE + ".bak")
            except Exception as e:
                logger.warning(f"Não foi possível criar backup de transcrições: {e}")
        _atomic_write_json(TRANSCRIPTS_FILE, out)
    except Exception as e:
        logger.error(f"Erro ao salvar transcrições: {e}")


def load_session_meta():
    """Carrega metadados de sessoes (timestamps de criacao e ultima atividade)."""
    try:
        with open(SESSION_META_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_session_meta(meta):
    """Persiste metadados de sessoes em disco."""
    try:
        _atomic_write_json(SESSION_META_FILE, meta)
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
        _atomic_write_json(PROMPT_HISTORY_FILE, out)
    except Exception:
        pass


def load_drafts():
    """Carrega rascunhos nao enviados (sync entre dispositivos)."""
    try:
        with open(DRAFTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_drafts(drafts):
    """Persiste rascunhos em disco."""
    try:
        _atomic_write_json(DRAFTS_FILE, drafts)
    except Exception:
        pass


def archive_old_transcripts(transcripts, session_meta):
    """Move sessoes inativas ha mais de TRANSCRIPT_ARCHIVE_DAYS dias para arquivo.

    Reduz o uso de memoria sem apagar historico — o arquivo permanece em disco.
    Retorna o dicionario de transcripts com apenas as sessoes ativas.
    """
    import time
    cutoff = time.time() - TRANSCRIPT_ARCHIVE_DAYS * 24 * 3600
    to_archive = {}
    active = {}
    for key, items in transcripts.items():
        meta = session_meta.get(key, {})
        last_active = meta.get("last_active", 0)
        if last_active and last_active < cutoff and key not in active:
            to_archive[key] = items
        else:
            active[key] = items
    if to_archive:
        try:
            existing = {}
            try:
                with open(TRANSCRIPTS_ARCHIVE_FILE, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except Exception:
                pass
            existing.update(to_archive)
            _atomic_write_json(TRANSCRIPTS_ARCHIVE_FILE, existing)
            log.info("archive_old_transcripts: %d sessoes arquivadas", len(to_archive))
        except Exception:
            log.exception("archive_old_transcripts: erro ao arquivar")
        # Remove do arquivo principal de transcripts para manter leve
        _atomic_write_json(TRANSCRIPTS_FILE, active)
    return active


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
        _atomic_write_json(WEBURLS_FILE, weburls)
    except Exception:
        pass


def _default_groups():
    return {"groups": {}, "assign": {}, "order": [], "collapsed": [],
            "tab_order": [], "active_key": None}


def load_groups():
    """Carrega os grupos de abas (organizacao compartilhada entre dispositivos)."""
    try:
        with open(GROUPS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        base = _default_groups()
        if isinstance(raw, dict):
            base.update({k: raw[k] for k in base if k in raw})
        return base
    except Exception:
        return _default_groups()


def save_groups(groups):
    try:
        # Backup do ultimo estado valido antes de sobrescrever (contra corrupcao).
        if os.path.exists(GROUPS_FILE):
            try:
                shutil.copyfile(GROUPS_FILE, GROUPS_FILE + ".bak")
            except Exception:
                pass
        _atomic_write_json(GROUPS_FILE, groups)
    except Exception:
        pass


# ── Tags de status por aba (planejando/implementando/testando/pensando melhorias/melhorando/finalizado) ──

# Vocabulario fixo de status. O front usa as mesmas chaves.
TAG_VALUES = ("planejando", "implementando", "testando", "pensando melhorias", "melhorando", "finalizado")


def load_tags():
    """Carrega o mapa key -> status da aba (compartilhado entre dispositivos)."""
    try:
        with open(TAGS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            return {k: v for k, v in raw.items() if v in TAG_VALUES}
        return {}
    except Exception:
        return {}


def save_tags(tags):
    try:
        _atomic_write_json(TAGS_FILE, tags)
    except Exception:
        pass


# ── Pipeline de produção por aba (sincronizado entre dispositivos) ───────────

def load_pipeline():
    """Carrega o estado do pipeline por aba (compartilhado entre dispositivos)."""
    try:
        with open(PIPELINE_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            return raw
        return {}
    except Exception:
        return {}


def save_pipeline(pipelines):
    try:
        _atomic_write_json(PIPELINE_FILE, pipelines)
    except Exception:
        pass


# ── Histórico de pipelines concluídos ───────────────────────────────────────

def load_pipeline_history():
    try:
        with open(PIPELINE_HISTORY_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return raw if isinstance(raw, list) else []
    except Exception:
        return []


def save_pipeline_history(history):
    try:
        _atomic_write_json(PIPELINE_HISTORY_FILE, history)
    except Exception:
        pass


def add_pipeline_history(entry):
    history = load_pipeline_history()
    history.insert(0, entry)
    history = history[:200]  # mantém os 200 mais recentes
    save_pipeline_history(history)


# ── Portas detectadas por projeto ───────────────────────────────────────────

def load_project_ports():
    """Carrega mapa de portas por projeto e conjunto de chaves com porta manual.
    Retorna (dict[key -> [porta, ...]], set[key])."""
    try:
        with open(PORTS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        manual_keys = set(raw.pop("_manual_keys", []))
        return raw, manual_keys
    except Exception:
        return {}, set()

def save_project_ports(ports, manual_keys):
    try:
        data = dict(ports)
        data["_manual_keys"] = sorted(manual_keys)
        _atomic_write_json(PORTS_FILE, data)
    except Exception:
        pass


def load_port_history():
    """Carrega historico de portas usadas por projeto (key -> [porta, ...])."""
    try:
        with open(PORT_HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_port_history(data):
    try:
        _atomic_write_json(PORT_HISTORY_FILE, data)
    except Exception:
        pass


def _consolidate_ports_in_memory():
    """Remove entradas 'path::session_id' do dicionário de portas em memória,
    consolidando por path puro. Salva no disco se houve alteração.
    Chamado no startup (migrate) e periodicamente no autosave."""
    if not any("::" in k for k in S.project_ports):
        return False  # nada a fazer

    consolidated: dict = {}
    new_manual: set = set()
    for key, ports in list(S.project_ports.items()):
        path = key.split("::")[0]
        existing = consolidated.get(path, set())
        existing.update(ports)
        consolidated[path] = existing
        if key in S.manual_port_keys:
            new_manual.add(path)

    S.project_ports = {p: sorted(v) for p, v in consolidated.items()}
    S.manual_port_keys = new_manual
    save_project_ports(S.project_ports, S.manual_port_keys)
    return True


def _consolidate_port_history_in_memory():
    """Remove entradas 'path::session_id' do port_history, consolidando por path puro."""
    if not any("::" in k for k in S.port_history):
        return False

    consolidated: dict = {}
    for key, hist in list(S.port_history.items()):
        path = key.split("::")[0]
        seen = consolidated.get(path, [])
        for p in hist:
            if p not in seen:
                seen.append(p)
        consolidated[path] = seen[-10:]  # mantém últimas 10

    S.port_history = consolidated
    save_port_history(S.port_history)
    return True


def migrate_ports_to_path_keys():
    """Consolida entradas 'path::session_id' para 'path' puro no startup.

    Limpa o histórico acumulado de sessões anteriores em ports e port_history,
    evitando que o mesmo projeto apareça várias vezes na tela de Portas.
    """
    ports_migrated = _consolidate_ports_in_memory()
    hist_migrated  = _consolidate_port_history_in_memory()
    if ports_migrated:
        log.info("migrate_ports: consolidadas para %d projetos únicos", len(S.project_ports))
    if hist_migrated:
        log.info("migrate_port_history: consolidado para %d projetos únicos", len(S.port_history))


# ── Observações + atalhos por projeto (chave = caminho normalizado) ─────────

def load_project_notes():
    """Carrega mapa {norm(path) -> {notes, shortcuts}}."""
    try:
        with open(PROJECT_NOTES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_project_notes(data):
    try:
        _atomic_write_json(PROJECT_NOTES_FILE, data)
    except Exception:
        pass


# ── Contextos fixos (injetados automaticamente antes de cada mensagem) ────────

def load_contexts():
    """Carrega {global: [...], projects: {norm(path): [...]}}."""
    try:
        with open(CONTEXTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"global": [], "projects": {}}
        if not isinstance(data.get("global"), list):
            data["global"] = []
        if not isinstance(data.get("projects"), dict):
            data["projects"] = {}
        return data
    except Exception:
        return {"global": [], "projects": {}}


def save_contexts(data):
    try:
        _atomic_write_json(CONTEXTS_FILE, data)
    except Exception:
        pass


def _sanitize_context_item(raw):
    """Valida e normaliza um item de contexto."""
    if not isinstance(raw, dict):
        return None
    ctx_id = str(raw.get("id") or "").strip()[:64]
    name   = str(raw.get("name") or "").strip()[:120]
    text   = str(raw.get("text") or "").strip()[:20000]
    enabled = bool(raw.get("enabled", True))
    if not ctx_id or not text:
        return None
    return {"id": ctx_id, "name": name, "text": text, "enabled": enabled}


def _resolve_ctx_vars(text: str, key: str) -> str:
    """Substitui variáveis dinâmicas num texto de contexto."""
    import datetime as _dtctx
    path = S.paths.get(key, "")
    name = proj_name_for_key(key)
    today = _dtctx.date.today().strftime("%d/%m/%Y")
    weekday = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
               "sexta-feira", "sábado", "domingo"][_dtctx.date.today().weekday()]
    return (text
        .replace("{{data_hoje}}", today)
        .replace("{{dia_semana}}", weekday)
        .replace("{{nome_projeto}}", name)
        .replace("{{caminho}}", path))


def _build_fixed_context_prefix(key: str, backend_type: str = "claude") -> str:
    """Monta o bloco de contexto fixo para injetar antes de cada mensagem.

    Inclui contextos: globais + do projeto + da sessão (tab).
    Filtra por model_filter e substitui variáveis dinâmicas.
    Retorna string vazia se não houver contextos habilitados.
    """
    path = S.paths.get(key, "")
    npath = norm(path) if path else ""
    data = S.contexts

    def model_ok(c):
        mf = c.get("model_filter", "all") or "all"
        if mf == "all":
            return True
        if mf == "claude" and backend_type == "claude":
            return True
        if mf == "gemini" and backend_type == "gemini":
            return True
        return False

    def active(c):
        return c.get("enabled") and c.get("text") and model_ok(c)

    global_ctxs  = [c for c in data.get("global", [])  if active(c)]
    project_ctxs = [c for c in data.get("projects", {}).get(npath, []) if active(c)]
    session_ctxs = [c for c in S.session_contexts.get(key, []) if active(c)]
    all_ctxs = global_ctxs + project_ctxs + session_ctxs
    if not all_ctxs:
        return ""
    parts = ["[CONTEXTO FIXO — lido automaticamente antes desta mensagem]"]
    for c in all_ctxs:
        label = c.get("name") or "Contexto"
        resolved = _resolve_ctx_vars(c["text"], key)
        parts.append(f"\n### {label}\n{resolved}")
    parts.append("\n[FIM DO CONTEXTO FIXO]")
    return "\n".join(parts)

def _sanitize_shortcuts(raw):
    """Normaliza lista de atalhos: [{name, cmd, confirm}, ...], descartando inválidos."""
    out = []
    if isinstance(raw, list):
        for it in raw[:50]:
            if not isinstance(it, dict):
                continue
            name = str(it.get("name") or "").strip()[:60]
            cmd = str(it.get("cmd") or "").strip()[:2000]
            if name and cmd:
                out.append({"name": name, "cmd": cmd, "confirm": bool(it.get("confirm"))})
    return out


# Chave reservada para atalhos globais (aparecem em todos os projetos).
GLOBAL_NOTES_KEY = "__global__"

def _notes_key(path):
    """Resolve a chave de armazenamento: literal p/ globais, senão norm(path)."""
    return GLOBAL_NOTES_KEY if path == GLOBAL_NOTES_KEY else norm(path)

_PORT_RE_ENV  = re.compile(r'^(PORT|VITE_PORT|BACKEND_PORT|API_PORT|SERVER_PORT|APP_PORT|HTTP_PORT|REACT_APP_PORT)\s*=\s*["\']?(\d+)["\']?', re.IGNORECASE)
_PORT_RE_JS   = re.compile(r'\bport\s*:\s*(\d{2,5})\b')
_PORT_RE_FLAG = re.compile(r'(?:--port|-p)\s+(\d{2,5})')
_PORT_RE_DC   = re.compile(r'"?(\d{2,5}):(\d{2,5})"?')

def scan_project_ports(path):
    """Lê arquivos de config do projeto e retorna lista de portas detectadas."""
    ports = set()

    # .env* — usa glob para pegar .env, .env.local, .env.development, etc.
    import glob as _glob
    for env_path in _glob.glob(os.path.join(path, '.env*')):
        if not os.path.isfile(env_path):
            continue
        try:
            with open(env_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    m = _PORT_RE_ENV.match(line.strip())
                    if m:
                        ports.add(int(m.group(2)))
        except Exception:
            pass

    # vite.config.*
    for cfg in ('vite.config.js', 'vite.config.ts', 'vite.config.mjs', 'vite.config.cjs'):
        try:
            with open(os.path.join(path, cfg), 'r', encoding='utf-8', errors='ignore') as f:
                for m in _PORT_RE_JS.finditer(f.read()):
                    ports.add(int(m.group(1)))
        except Exception:
            pass

    # package.json — scripts com --port ou -p
    try:
        with open(os.path.join(path, 'package.json'), 'r', encoding='utf-8') as f:
            data = json.load(f)
        for val in data.get('scripts', {}).values():
            for m in _PORT_RE_FLAG.finditer(str(val)):
                ports.add(int(m.group(1)))
    except Exception:
        pass

    # docker-compose
    for dc in ('docker-compose.yml', 'docker-compose.yaml'):
        try:
            with open(os.path.join(path, dc), 'r', encoding='utf-8', errors='ignore') as f:
                for m in _PORT_RE_DC.finditer(f.read()):
                    ports.add(int(m.group(1)))  # porta do host
        except Exception:
            pass

    # Defaults por framework (só se nada explícito foi detectado)
    if not ports:
        exists = lambda f: os.path.exists(os.path.join(path, f))
        if any(exists(f) for f in ('vite.config.js', 'vite.config.ts', 'vite.config.mjs')):
            ports.add(5173)
        if any(exists(f) for f in ('next.config.js', 'next.config.ts', 'next.config.mjs')):
            ports.add(3000)
        if exists('manage.py'):
            ports.add(8000)

    return sorted(ports)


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
        _atomic_write_json(LABELS_FILE, labels)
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
        _atomic_write_json(USAGE_FILE, data)
    except Exception:
        pass


def load_term_output():
    """Carrega o buffer de saida dos terminais (tk -> [linhas]) do disco.
    Remove entradas cujo projeto (path) não existe mais no disco."""
    try:
        with open(TERM_OUTPUT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, dict):
                return {}
        # Limpa projetos deletados: a chave é "path" ou "path##slot"
        cleaned = {}
        for tk, lines in data.items():
            proj = tk.split("##")[0]  # extrai o path (sem o slot)
            if os.path.isdir(proj):
                cleaned[tk] = lines
            else:
                log.info("term_output: removendo buffer de projeto inexistente: %s", proj)
        return cleaned
    except Exception:
        return {}


def save_term_output():
    """Persiste o buffer dos terminais (sobrevive a reinicio do servidor).
    Cada buffer ja e limitado a TERM_MAX_LINES em term_push()."""
    try:
        _atomic_write_json(TERM_OUTPUT_FILE, S.term_output)
    except Exception:
        pass


def load_term_history():
    """Carrega historico de comandos do terminal por projeto (proj_path -> [cmds])."""
    try:
        with open(TERM_HIST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_term_history():
    """Persiste o historico de comandos do terminal no disco."""
    try:
        _atomic_write_json(TERM_HIST_FILE, S.term_history)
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


WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "str_replace_editor"}


def get_tool_file_path(name, data):
    """Retorna o caminho do arquivo para ferramentas de escrita, ou None."""
    if name not in WRITE_TOOLS:
        return None
    return data.get("file_path") or data.get("path") or data.get("notebook_path") or None


def compute_edit_diff(name, data):
    """Gera um diff unificado (lista de linhas) para Edit/MultiEdit/Write.
    Retorna None se não houver info suficiente."""
    import difflib
    edits = []
    if name in ("Edit", "str_replace_editor"):
        old = data.get("old_string")
        new = data.get("new_string")
        if old is not None and new is not None:
            edits.append((old, new))
    elif name == "MultiEdit":
        for e in (data.get("edits") or []):
            if isinstance(e, dict) and "old_string" in e and "new_string" in e:
                edits.append((e.get("old_string", ""), e.get("new_string", "")))
    elif name == "Write":
        content = data.get("content")
        if content is not None:
            edits.append(("", content))
    if not edits:
        return None
    lines = []
    for old, new in edits:
        diff = difflib.unified_diff(
            (old or "").splitlines(), (new or "").splitlines(),
            lineterm="", n=2,
        )
        for ln in diff:
            if ln.startswith("---") or ln.startswith("+++"):
                continue
            lines.append(ln)
        if len(lines) > 400:  # limita para não estourar no celular
            lines = lines[:400] + ["… (diff truncado)"]
            break
    return lines or None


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
        self.send_locks = {}       # key(cwd) -> asyncio.Lock (serializa run_send por aba)
        self.subscribers = set()   # filas asyncio para SSE
        self.pending = {}          # id -> Future (permissoes)
        self.pending_info = {}     # id -> {name, summary, key} p/ reenviar
        self.session_meta = load_session_meta()  # key -> {created_at, last_active, path, name}
        _raw_transcripts = load_transcripts()
        self.transcripts = archive_old_transcripts(_raw_transcripts, self.session_meta)
        self.prompt_history = load_prompt_history()  # key(cwd) -> lista de prompts enviados (restaurado do disco)
        self.weburls = load_weburls()         # key(cwd) -> URL do front (persistida em disco)
        self.groups = load_groups()           # grupos de abas (compartilhado entre dispositivos)
        self.tags = load_tags()               # key -> status da aba (compartilhado entre dispositivos)
        self.project_ports, self.manual_port_keys = load_project_ports()  # key -> [porta, ...] ; set de chaves com porta manual
        self.port_history = load_port_history()  # key -> [portas historicas, ...]
        self.project_notes = load_project_notes()  # norm(path) -> {notes, shortcuts}
        self.contexts = load_contexts()            # {global:[...], projects:{norm(path):[...]}}
        self.session_contexts = {}                 # key -> [{id,name,text,enabled,model_filter}] (in-memory)
        self.labels = load_labels()           # key(cwd) -> nome customizado do projeto
        self.recents = load_recents()
        self.pipelines = load_pipeline()      # key -> estado do pipeline (compartilhado entre dispositivos)
        self._prune_tags()                    # remove status de projetos que nao existem mais
        self.usage = load_usage()  # historico total em disco
        self.session_usd = 0.0     # gasto nesta execucao do servidor (zera ao reiniciar)
        self.tab_usd = {}          # key -> custo acumulado nesta sessao por aba
        # Aprovacao automatica LIGADA/DESLIGADA em tempo real (botao no celular).
        # Quando LIGADA, usa o modo configurado em AUTO_APROVAR.
        # Quando DESLIGADA, pergunta APROVAR/NEGAR para tudo (exceto leitura).
        self._auto_on = (AUTO_APROVAR != "perguntar")
        # Modo de planejamento: quando ON, bloqueia automaticamente qualquer
        # ferramenta que nao seja somente-leitura (sem popup de permissao).
        self.plan_tabs = set()       # keys das abas com plan mode ativo (por aba)
        self.drafts = load_drafts()  # key -> texto rascunho ainda não enviado (sync entre dispositivos, persistido)
        # Nivel de auto-aprovacao em tempo real (perguntar / edicoes / tudo).
        # Substitui AUTO_APROVAR em runtime sem precisar reiniciar.
        self._auto_level = AUTO_APROVAR  # herda o valor do arquivo de config
        self.current_tool = {}   # key -> nome da ultima ferramenta em uso (limpo ao idle)
        # Terminal por projeto (independente do chat/Claude).
        self.term_procs = {}     # key -> asyncio subprocess (processo ativo do terminal)
        self.term_output = load_term_output()  # tk -> linhas (buffer restaurado do disco)
        self.term_history = load_term_history()  # proj_path -> [cmds] (historico de comandos)
        self.sse_event_id = 0              # contador global de eventos SSE
        self.sse_ring: deque = deque(maxlen=300)  # ring buffer para replay de eventos
        self.pending_context = {}          # key -> True quando sessao reiniciou e contexto precisa ser reinjetado
        self.agent_children = {}           # parent_key -> [agent_id, ...]
        self.agent_meta = {}               # agent_id   -> {label, status, parent_key}
    def _prune_tags(self):
        """Remove status (tags) de projetos que nao existem mais no registro de
        sessoes, evitando que o claude_web_tags.json cresca indefinidamente."""
        if not self.tags:
            return
        known = set(self.session_meta.keys())
        pruned = {k: v for k, v in self.tags.items() if k in known}
        if len(pruned) != len(self.tags):
            self.tags = pruned
            save_tags(pruned)

    @property
    def auto_on(self): return self._auto_on
    @auto_on.setter
    def auto_on(self, value): self._auto_on = value
    @property
    def auto_level(self): return self._auto_level
    @auto_level.setter
    def auto_level(self, value): self._auto_level = value


S = State()


def norm(p):
    return os.path.normcase(os.path.abspath(p))


def broadcast(ev):
    # Adiciona ID e armazena no ring buffer para replay em reconexão
    S.sse_event_id += 1
    ev = dict(ev, _id=S.sse_event_id)
    S.sse_ring.append(ev)
    dead = []
    for q in list(S.subscribers):
        try:
            q.put_nowait(ev)
        except asyncio.QueueFull:
            # Subscriber nao esta consumindo — remove para evitar memory leak
            dead.append(q)
        except Exception:
            dead.append(q)
    for q in dead:
        S.subscribers.discard(q)


_warned_near_limit: set = set()

def record(key, ev):
    ev.setdefault("ts", time.time())  # timestamp para busca e preview
    S.transcripts.setdefault(key, []).append(ev)
    # Avisa quando o histórico visual está prestes a ser truncado
    n = len(S.transcripts[key])
    warn_at = MAX_TRANSCRIPT_ITEMS - 20
    if n == warn_at and key not in _warned_near_limit:
        _warned_near_limit.add(key)
        S.transcripts[key].append({
            "type": "sys",
            "text": f"⚠️ O histórico visual desta sessão está quase cheio ({n}/{MAX_TRANSCRIPT_ITEMS} mensagens). "
                    "Mensagens antigas (exceto as suas) serão descartadas da tela, mas o Claude mantém o contexto completo.",
            "ts": time.time(),
        })
    if len(S.transcripts[key]) > MAX_TRANSCRIPT_ITEMS:
        S.transcripts[key] = _smart_truncate(S.transcripts[key], MAX_TRANSCRIPT_ITEMS)


_transcripts_dirty = False
_session_meta_dirty = False  # debounce para evitar thrashing de I/O em session_meta


def mark_transcripts_dirty():
    """Sinaliza que os transcripts mudaram; a escrita real e feita em lote
    pelo _flush_transcripts_loop (debounce) — reduz I/O e risco de corrupcao."""
    global _transcripts_dirty
    _transcripts_dirty = True


def mark_session_meta_dirty():
    """Sinaliza que session_meta mudou; será escrito no próximo flush (a cada 5s)."""
    global _session_meta_dirty
    _session_meta_dirty = True


def flush_transcripts(force=False):
    """Grava os transcripts e session_meta em disco se houver mudanca pendente."""
    global _transcripts_dirty, _session_meta_dirty
    if _transcripts_dirty or force:
        _transcripts_dirty = False
        save_transcripts(S.transcripts)
    if _session_meta_dirty or force:
        _session_meta_dirty = False
        save_session_meta(S.session_meta)


def emit(key, ev):
    """Guarda no historico do projeto E manda pra tela (marcando a aba)."""
    ev.setdefault("key", key)
    # Salva a primeira mensagem do usuário nos metadados da sessão
    if ev.get("type") == "user":
        meta = S.session_meta.get(key)
        if meta is not None and meta.get("first_message") is None:
            meta["first_message"] = ev.get("text", "")
            mark_session_meta_dirty()
    record(key, ev)
    broadcast(ev)
    # Persiste em disco so para tipos que valem a pena guardar (nao tool/result intermediarios)
    if ev.get("type") in ("user", "assistant", "sys", "error"):
        mark_transcripts_dirty()
    # Log separado de erros para diagnóstico (#10)
    if ev.get("type") == "error":
        _log_error_event(key, ev.get("text", ""))


def register_session_meta(key, cwd, name):
    """Registra ou atualiza metadados de uma sessao (criacao e atividade).
    Usa dirty flag para evitar I/O a cada interação — escrita real no flush (5s)."""
    now = time.time()
    if key not in S.session_meta:
        S.session_meta[key] = {"created_at": now, "last_active": now, "path": cwd, "name": name, "first_message": None}
    else:
        S.session_meta[key]["last_active"] = now
        S.session_meta[key]["path"] = cwd
        S.session_meta[key]["name"] = name
    mark_session_meta_dirty()


def touch_session_meta(key):
    """Atualiza last_active de uma sessao ao receber mensagem."""
    if key in S.session_meta:
        S.session_meta[key]["last_active"] = time.time()
        mark_session_meta_dirty()


def set_claude_session_id(key, uuid):
    """Guarda o UUID real da sessao do Claude (CLI) para permitir `resume`
    depois de reinicio do servidor/PC ou queda de conexao."""
    if not uuid:
        return
    meta = S.session_meta.get(key)
    if meta is None:
        return
    if meta.get("claude_session_id") != uuid:
        meta["claude_session_id"] = uuid
        mark_session_meta_dirty()


def project_quick_prompts_for(cwd):
    """Retorna prompts rapidos especificos deste projeto (ou lista vazia)."""
    nc = norm(cwd)
    for path, prompts in PROJECT_QUICK_PROMPTS.items():
        if norm(path) == nc:
            return prompts
    return []


def proj_name(cwd):
    key = norm(cwd)
    if key in S.labels:
        return S.labels[key]
    return os.path.basename(cwd.rstrip("\\/")) or cwd


def proj_name_for_key(key):
    """Nome de exibição de uma aba — usa label customizado por aba se houver."""
    cwd = S.paths.get(key, key)
    return S.labels.get(key) or os.path.basename(cwd.rstrip("\\/")) or cwd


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
        # Plan mode: o SDK ja bloqueia via set_permission_mode('plan'),
        # mas mantemos aqui como fallback de segurança extra (por aba).
        if key in S.plan_tabs:
            return PermissionResultDeny(message="Modo de planejamento ativo — ação bloqueada")
        # Modo atual: se o auto estiver DESLIGADO pelo botao, pergunta tudo.
        modo = S.auto_level if S.auto_on else "perguntar"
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
                pname = proj_name_for_key(key)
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



async def _antigravity_session_loop(key, cwd):
    """Background task que mantém o Agent vivo com histórico completo."""
    queue = S.clients[key]["queue"]
    model = GEMINI_MODEL or "gemini-2.0-flash"
    config = LocalAgentConfig(
        model=model,
        system_instructions="Voce e um assistente util programando. Responda em portugues.",
    )
    completed_last = False
    last_text = ""
    try:
        os.chdir(cwd)
        async with Agent(config) as agent:
            emit(key, {"type": "sys", "text": f"✦ Gemini ({model}) pronto. Pode mandar sua mensagem."})
            while True:
                item = await queue.get()
                if item is None:          # sentinela — fechar sessão
                    break
                text, display_text, file_names = item if len(item) == 3 else (*item, None)
                user_emit_ag = {"type": "user", "text": text}
                if file_names:
                    user_emit_ag["file_names"] = file_names
                emit(key, user_emit_ag)
                S.busy[key] = True
                broadcast({"type": "busy", "busy": True, "key": key})
                completed_last = False
                last_text = ""
                cost = None
                try:
                    response = await agent.chat(text)
                    resp_text = await response.text()
                    last_text = resp_text
                    if resp_text.strip():
                        emit(key, {"type": "assistant", "text": resp_text})
                        scan_url(resp_text, key)
                    # ── Calcula custo estimado ─────────────────────────────
                    try:
                        usage = getattr(response, 'usage_metadata', None) or getattr(response, 'usage', None)
                        if usage:
                            input_tokens  = getattr(usage, 'prompt_token_count', 0) or 0
                            output_tokens = getattr(usage, 'candidates_token_count', 0) or 0
                        else:
                            input_tokens  = len(text) // 4
                            output_tokens = len(resp_text) // 4
                        prices = GEMINI_PRICES.get(model, {"input": 0.075, "output": 0.30})
                        cost = (input_tokens * prices["input"] + output_tokens * prices["output"]) / 1_000_000
                    except Exception:
                        cost = None
                    completed_last = True
                except Exception as e:
                    log.exception("erro chat antigravity")
                    emit(key, {"type": "error", "text": f"Erro (Gemini): {e!r}"})
                finally:
                    S.busy[key] = False
                    broadcast({"type": "busy", "busy": False, "cost": cost, "key": key})
                    # Acumula custo no histórico (igual ao Claude)
                    _record_cost(key, cost, completed=completed_last, last_text=last_text, notify_label="Gemini")
    except Exception as e:
        log.exception("erro sessão antigravity")
        emit(key, {"type": "error", "text": f"Sessão Gemini encerrada: {e!r}"})
    finally:
        S.clients.pop(key, None)
        S.busy.pop(key, None)
        S.current_tool.pop(key, None)  # garante que ferramenta nao fica marcada apos sessao encerrada


async def open_session_antigravity(cwd, session_id=None, reset=False):
    try:
        if session_id is None:
            session_id = secrets.token_hex(6)
        key = f"{norm(cwd)}::{session_id}"
        if not HAS_ANTIGRAVITY:
            broadcast({"type": "error", "key": key, "text": "Erro: google-antigravity nao instalado. Rode: pip install google-genai-agent-sdk"})
            return
        queue = asyncio.Queue()
        S.clients[key] = {"type": "antigravity", "queue": queue}
        S.paths[key] = cwd
        S.busy[key] = False
        if not reset:
            S.transcripts.setdefault(key, [])
        # Inicia background task que mantém o Agent vivo (histórico real)
        task = asyncio.create_task(_antigravity_session_loop(key, cwd))
        S.clients[key]["task"] = task

        name = proj_name_for_key(key)
        norm_cwd = norm(cwd)
        S.recents = [cwd] + [p for p in S.recents if norm(p) != norm_cwd]
        save_recents(S.recents)
        save_open_tabs()
        register_session_meta(key, cwd, name)
        broadcast({"type": "load", "key": key, "name": name, "path": cwd,
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "ports": S.project_ports.get(cwd, []),
                   "items": S.transcripts.get(key, []),
                   "plan": key in S.plan_tabs,
                   "project_quick_prompts": project_quick_prompts_for(cwd),
                   "first_message": S.session_meta.get(key, {}).get("first_message"),
                   "agents": _agents_for_key(key)})
    except Exception as e:
        log.exception("erro open_session_antigravity")
        broadcast({"type": "error", "key": key if 'key' in dir() else norm(cwd), "text": f"Nao consegui abrir: {e!r}"})

async def run_send_antigravity(text, key, display_text=None, file_names=None):
    """Enfileira a mensagem para a sessão persistente do Gemini."""
    client_state = S.clients.get(key)
    if not client_state or client_state.get("type") != "antigravity":
        return
    # Bypass de contextos fixos: mensagem começando com '//' pula a injeção
    bypass_ctx = text.startswith("//")
    if bypass_ctx:
        text = text[2:].lstrip()
        emit(key, {"type": "sys", "text": "⏭️ Contextos fixos ignorados para esta mensagem (// bypass)."})
    else:
        fixed_ctx = _build_fixed_context_prefix(key, backend_type="gemini")
        if fixed_ctx:
            path = S.paths.get(key, "")
            npath = norm(path) if path else ""
            n_global  = sum(1 for c in S.contexts.get("global", [])  if c.get("enabled"))
            n_project = sum(1 for c in S.contexts.get("projects", {}).get(npath, []) if c.get("enabled"))
            n_session = sum(1 for c in S.session_contexts.get(key, []) if c.get("enabled"))
            total_ctx = n_global + n_project + n_session
            text = fixed_ctx + "\n\n" + text
            labels = []
            if n_global:  labels.append(f"{n_global} global{'is' if n_global > 1 else ''}")
            if n_project: labels.append(f"{n_project} do projeto")
            if n_session: labels.append(f"{n_session} da sessão")
            emit(key, {"type": "sys", "text": f"📌 {total_ctx} contexto{'s' if total_ctx > 1 else ''} fixo{'s' if total_ctx > 1 else ''} injetado{'s' if total_ctx > 1 else ''} ({', '.join(labels)})."})
    queue = client_state.get("queue")
    if queue:
        await queue.put((text, display_text, file_names))
async def open_session(cwd, session_id=None, reset=False, fork_claude_id=None):
    try:
        if session_id is None:
            session_id = secrets.token_hex(6)
        key = f"{norm(cwd)}::{session_id}"
        # Reset explicito: cancela qualquer reinjeccao de contexto pendente.
        if reset:
            S.pending_context.pop(key, None)
        forking = bool(fork_claude_id)
        # Fork: nova aba que herda o contexto de outra sessao sem alterar a original.
        resume_id = fork_claude_id or S.session_meta.get(key, {}).get("claude_session_id")
        resumed = bool(resume_id)
        opts = ClaudeAgentOptions(cwd=cwd, permission_mode=_sdk_mode_for_state(key),
                                  can_use_tool=make_can_use_tool(key),
                                  disallowed_tools=["AskUserQuestion"],
                                  resume=resume_id, fork_session=forking,
                                  max_buffer_size=SDK_MAX_BUFFER)
        client = ClaudeSDKClient(options=opts)
        try:
            await client.connect()
        except Exception as e:
            if resume_id:
                # jsonl da sessao pode ter sido apagado — tenta sem resume.
                log.warning("resume falhou (%r); abrindo sessao nova", e)
                resumed = False
                opts = ClaudeAgentOptions(cwd=cwd, permission_mode=_sdk_mode_for_state(key),
                                          can_use_tool=make_can_use_tool(key),
                                          disallowed_tools=["AskUserQuestion"],
                                          max_buffer_size=SDK_MAX_BUFFER)
                client = ClaudeSDKClient(options=opts)
                await client.connect()
            else:
                raise
        S.clients[key] = client
        S.paths[key] = cwd
        S.busy[key] = False
        if not reset:
            existing = S.transcripts.get(key)
            if not existing:
                S.transcripts[key] = [{"type": "sys", "text": "Pronto. Pode mandar sua mensagem."}]
            elif resumed:
                # Sessao do Claude retomada de verdade — contexto preservado.
                S.transcripts[key].append({"type": "sys", "text": "── sessão retomada (contexto preservado) ──"})
                if len(existing) >= MAX_TRANSCRIPT_ITEMS:
                    S.transcripts[key].append({"type": "sys",
                        "text": f"(histórico visual limitado às últimas {MAX_TRANSCRIPT_ITEMS} mensagens — o Claude ainda tem o contexto completo)"})
            else:
                # Historico visual restaurado, mas o Claude comeca sem memoria da conversa.
                # Na proxima mensagem do usuario, o contexto sera reinjetado automaticamente.
                S.transcripts[key].append({"type": "sys", "text": "── sessão reiniciada (contexto anterior será repassado ao Claude na próxima mensagem) ──"})
                S.pending_context[key] = True
        name = proj_name_for_key(key)
        # atualiza recentes
        norm_cwd = norm(cwd)
        S.recents = [cwd] + [p for p in S.recents if norm(p) != norm_cwd]
        save_recents(S.recents)
        save_open_tabs()
        register_session_meta(key, cwd, name)

        # ── Detecção de portas e conflitos ──────────────────────────────
        detected_ports = scan_project_ports(cwd)
        path_key = norm(cwd)  # chave por path puro (sem session_id)
        # Só sobrescreve com auto-detecção se o usuário NÃO definiu manualmente
        if detected_ports and path_key not in S.manual_port_keys:
            S.project_ports[path_key] = detected_ports
            save_project_ports(S.project_ports, S.manual_port_keys)
        # Verifica conflitos com as portas atuais (manual ou auto-detectada)
        current_ports = S.project_ports.get(path_key, [])
        if current_ports:
            conflicts = []
            for other_key, other_ports in S.project_ports.items():
                if other_key == key or other_key not in S.clients:
                    continue
                for port in current_ports:
                    if port in other_ports:
                        conflicts.append({
                            "port": port,
                            "other_key": other_key,
                            "other_name": proj_name_for_key(other_key),
                        })
            if conflicts:
                broadcast({"type": "port_conflict", "key": key,
                           "ports": current_ports, "conflicts": conflicts})
        # ────────────────────────────────────────────────────────────────

        # restaura o historico salvo deste projeto (abre/foca a aba no celular)
        broadcast({"type": "load", "key": key, "name": name, "path": cwd,
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "ports": S.project_ports.get(path_key, []),
                   "items": S.transcripts.get(key, []),
                   "plan": key in S.plan_tabs,
                   "project_quick_prompts": project_quick_prompts_for(cwd),
                   "first_message": S.session_meta.get(key, {}).get("first_message"),
                   "agents": _agents_for_key(key)})
    except Exception as e:
        log.exception("erro open_session")
        broadcast({"type": "error", "key": key if 'key' in dir() else norm(cwd),
                   "text": f"Nao consegui abrir: {e!r}"})


def _is_dead_process_error(e):
    """Detecta quando o processo do CLI Claude morreu/crashou."""
    if isinstance(e, CLIConnectionError):
        return True
    s = str(e).lower()
    return ("terminated process" in s or "cannot write to" in s
            or "exit code" in s and "write" in s)


async def _reconnect_client(key):
    """Recria o ClaudeSDKClient de uma sessao cujo processo morreu,
    preservando o historico. Retorna o novo client ou None."""
    cwd = S.paths.get(key)
    if not cwd:
        return None
    # Encerra o client morto (best-effort).
    old = S.clients.get(key)
    if old is not None and isinstance(old, ClaudeSDKClient):
        try:
            await old.disconnect()
        except Exception:
            pass
    try:
        resume_id = S.session_meta.get(key, {}).get("claude_session_id")
        opts = ClaudeAgentOptions(cwd=cwd, permission_mode=_sdk_mode_for_state(key),
                                  can_use_tool=make_can_use_tool(key),
                                  disallowed_tools=["AskUserQuestion"],
                                  resume=resume_id,
                                  max_buffer_size=SDK_MAX_BUFFER)
        client = ClaudeSDKClient(options=opts)
        try:
            await client.connect()
        except Exception as e:
            if resume_id:
                log.warning("resume falhou no reconnect (%r); sessao nova", e)
                opts = ClaudeAgentOptions(cwd=cwd, permission_mode=_sdk_mode_for_state(key),
                                          can_use_tool=make_can_use_tool(key),
                                          disallowed_tools=["AskUserQuestion"],
                                          max_buffer_size=SDK_MAX_BUFFER)
                client = ClaudeSDKClient(options=opts)
                await client.connect()
                # Sessao nova apos crash: agenda reinjeccao de contexto na proxima mensagem.
                if S.transcripts.get(key):
                    S.pending_context[key] = True
            else:
                raise
        S.clients[key] = client
        return client
    except Exception:
        log.exception("erro ao reconectar sessao")
        return None


async def run_send(text, key, display_text=None, file_names=None):
    lock = S.send_locks.setdefault(key, asyncio.Lock())
    async with lock:
        await _run_send_locked(text, key, display_text=display_text, file_names=file_names)


def _build_context_prefix(key: str) -> str:
    """Monta um resumo das ultimas mensagens do historico para repassar ao Claude
    quando a sessao foi reiniciada e ele perdeu o contexto.

    Filtra apenas itens "user" e "assistant" (tipos reais do transcript).
    Trunca mensagens muito longas em 1200 chars para preservar codigo parcial.
    """
    items = S.transcripts.get(key, [])
    # Exclui mensagens de sistema e itens que ja sao prefixos de contexto anterior
    turns = [
        i for i in items
        if i.get("type") in ("user", "assistant")
        and not i.get("text", "").startswith("[Contexto da sessão anterior")
    ]
    recent = turns[-(CONTEXT_REPLAY_TURNS * 2):]
    if not recent:
        return ""
    lines = ["[Contexto da sessão anterior — repassado automaticamente]\n"]
    for item in recent:
        role = "Usuário" if item.get("type") == "user" else "Assistente"
        text = item.get("text", "")
        if len(text) > 1200:
            text = text[:1200] + "…"
        lines.append(f"{role}: {text}")
    lines.append("\n[Fim do contexto. Continue a conversa normalmente a partir da próxima mensagem do usuário.]")
    return "\n".join(lines)


async def _run_send_locked(text, key, display_text=None, file_names=None):
    path = S.paths.get(key, "")
    client = S.clients.get(key)
    if not client:
        broadcast({"type": "error", "key": key,
                   "text": "Abra um projeto primeiro."})
        return
    # Se a sessao foi reiniciada (Claude perdeu o contexto), injeta historico
    # automaticamente na primeira mensagem do usuario apos o reinicio.
    # Nota: a flag e consumida pelo primeiro send — em multi-tab, apenas o
    # primeiro dispositivo a enviar recebe o replay; os demais nao sao afetados.
    # Guarda o texto original para salvar no transcript (evita snowball do prefixo).
    original_text = text
    # Bypass de contextos fixos: mensagem começando com '//' (com ou sem espaços antes) pula a injeção
    bypass_ctx = original_text.strip().startswith("//")
    if bypass_ctx:
        text = original_text.strip()[2:].lstrip()
        original_text = text
    if S.pending_context.pop(key, False):
        prefix = _build_context_prefix(key)
        if prefix:
            text = prefix + "\n\n" + text
            emit(key, {"type": "sys", "text": "↩️ Contexto anterior repassado ao Claude automaticamente."})
    # Injeta contextos fixos (globais + do projeto + sessão) antes de cada mensagem
    if not bypass_ctx:
        fixed_ctx = _build_fixed_context_prefix(key, backend_type="claude")
        if fixed_ctx:
            # Conta contextos ativos para o aviso no chat
            path = S.paths.get(key, "")
            npath = norm(path) if path else ""
            n_global  = sum(1 for c in S.contexts.get("global", [])  if c.get("enabled"))
            n_project = sum(1 for c in S.contexts.get("projects", {}).get(npath, []) if c.get("enabled"))
            n_session = sum(1 for c in S.session_contexts.get(key, []) if c.get("enabled"))
            total_ctx = n_global + n_project + n_session
            text = fixed_ctx + "\n\n" + text
            labels = []
            if n_global:  labels.append(f"{n_global} global{'is' if n_global > 1 else ''}")
            if n_project: labels.append(f"{n_project} do projeto")
            if n_session: labels.append(f"{n_session} da sessão")
            emit(key, {"type": "sys", "text": f"📌 {total_ctx} contexto{'s' if total_ctx > 1 else ''} fixo{'s' if total_ctx > 1 else ''} injetado{'s' if total_ctx > 1 else ''} ({', '.join(labels)})."})
    elif original_text:
        emit(key, {"type": "sys", "text": "⏭️ Contextos fixos ignorados para esta mensagem (// bypass)."})
    # Salva sempre o texto original (sem o prefixo) no transcript visual.
    user_emit = {"type": "user", "text": original_text}
    if file_names:
        user_emit["file_names"] = file_names
    emit(key, user_emit)
    touch_session_meta(key)
    S.busy[key] = True
    broadcast({"type": "busy", "busy": True, "key": key})
    cost = None
    last_text = ""
    completed = False
    async def _drive(cli):
        nonlocal last_text, cost
        await cli.query(text)
        async for msg in cli.receive_response():
            _handle_msg(msg)

    def _handle_msg(msg):
        nonlocal last_text, cost
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    if block.text.strip():
                        last_text = block.text
                        emit(key, {"type": "assistant", "text": block.text})
                        scan_url(block.text, key)
                elif isinstance(block, ToolUseBlock):
                    _inp = dict(block.input or {})
                    S.current_tool[key] = block.name
                    if block.name == "Agent":
                        # Subagente: cria bloco visual e lança em background
                        asyncio.create_task(_spawn_agent(key, _inp))
                    else:
                        emit(key, {"type": "tool", "name": block.name,
                                   "summary": tool_summary(block.name, _inp),
                                   "file_path": get_tool_file_path(block.name, _inp),
                                   "diff": compute_edit_diff(block.name, _inp)})
                    scan_url(str(block.input), key)
        elif UserMessage and isinstance(msg, UserMessage):
            for block in (getattr(msg, "content", None) or []):
                if isinstance(block, ToolResultBlock):
                    txt = _result_text(block.content)
                    if txt.strip():
                        emit(key, {"type": "result_out", "text": txt,
                                   "truncated": len(txt) > 600})
                        scan_url(txt, key)
        elif isinstance(msg, ResultMessage):
            cost = getattr(msg, "total_cost_usd", None)
            set_claude_session_id(key, getattr(msg, "session_id", None))
        elif SystemMessage and isinstance(msg, SystemMessage):
            # init do CLI traz o session_id cedo (protege contra crash na 1a resposta)
            if getattr(msg, "subtype", None) == "init":
                set_claude_session_id(key, (getattr(msg, "data", None) or {}).get("session_id"))

    try:
        try:
            await _drive(client)
        except Exception as e:
            if _is_dead_process_error(e) and not last_text:
                # Processo do CLI morreu antes de responder — reconecta e tenta 1x.
                log.warning("sessao morreu (%r); reconectando...", e)
                log_crash(key, e, "query")
                emit(key, {"type": "sys", "text": "⚠️ Sessão caiu — reconectando..."})
                new_client = await _reconnect_client(key)
                if new_client is None:
                    raise
                try:
                    await _drive(new_client)
                except Exception as e2:
                    if _is_dead_process_error(e2):
                        log_crash(key, e2, "retry")
                    raise
            else:
                if _is_dead_process_error(e):
                    log_crash(key, e, "mid-response")
                raise
        completed = True
    except Exception as e:
        log.exception("erro run_send")
        emit(key, {"type": "error", "text": f"Erro: {e!r}"})
    finally:
        S.busy[key] = False
        S.current_tool.pop(key, None)
        # Fim do turno — garante durabilidade do historico agora (nao espera o debounce)
        flush_transcripts(force=True)
        broadcast({"type": "busy", "busy": False, "cost": cost, "key": key})
        # Acumula custo no historico
        _record_cost(key, cost, completed=completed, last_text=last_text, notify_label="Claude")


# ---------------------------------------------------------------------------
# Helpers de custo
# ---------------------------------------------------------------------------
def _record_cost(key, cost, completed=False, last_text="", notify_label="Claude"):
    """Acumula custo no histórico e emite evento 'usage'. Chamado ao fim de cada turno."""
    if cost:
        import datetime
        S.session_usd += cost
        S.tab_usd[key] = S.tab_usd.get(key, 0.0) + cost
        S.usage["total_usd"] = S.usage.get("total_usd", 0.0) + cost
        pname = proj_name_for_key(key)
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
        pname = proj_name_for_key(key)
        asyncio.create_task(notify(
            f"{notify_label} terminou de responder",
            f"[{pname}] " + (preview or "Toque para abrir e ver a resposta."),
            tags="white_check_mark", priority="default"))


# ---------------------------------------------------------------------------
# Agentes (subagentes spawned pelo Claude via tool "Agent")
# ---------------------------------------------------------------------------
AGENT_TIMEOUT_SECONDS = 300   # 5 min — mata agentes travados

async def _spawn_agent(parent_key, inp):
    """Lança um subagente em background e notifica o frontend via agent_start."""
    agent_id = secrets.token_hex(8)
    label = inp.get("description") or (inp.get("prompt") or "")[:80] or "Agente"
    prompt = inp.get("prompt", "")
    S.agent_children.setdefault(parent_key, []).append(agent_id)
    task = asyncio.create_task(_run_agent(parent_key, agent_id, prompt))
    S.agent_meta[agent_id] = {
        "label": label, "status": "running",
        "parent_key": parent_key, "task": task,
        "tool_count": 0, "file_count": 0,
    }
    broadcast({"type": "agent_start", "agent_id": agent_id, "label": label, "key": parent_key})


async def _run_agent(parent_key, agent_id, prompt):
    """Executa o subagente em background, emitindo eventos para o frontend."""
    cwd = S.paths.get(parent_key, ".")
    client = None
    try:
        opts = ClaudeAgentOptions(cwd=cwd, permission_mode=_sdk_mode_for_state(parent_key),
                                  can_use_tool=make_can_use_tool(parent_key),
                                  disallowed_tools=["AskUserQuestion"],
                                  max_buffer_size=SDK_MAX_BUFFER)
        client = ClaudeSDKClient(options=opts)
        await client.connect()
        await client.query(prompt)

        async def _receive():
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock) and block.text.strip():
                            broadcast({"type": "agent_text", "agent_id": agent_id,
                                       "text": block.text, "key": parent_key})
                        elif isinstance(block, ToolUseBlock):
                            _inp = dict(block.input or {})
                            meta = S.agent_meta.get(agent_id, {})
                            meta["tool_count"] = meta.get("tool_count", 0) + 1
                            if get_tool_file_path(block.name, _inp):
                                meta["file_count"] = meta.get("file_count", 0) + 1
                            broadcast({"type": "agent_tool", "agent_id": agent_id,
                                       "name": block.name,
                                       "summary": tool_summary(block.name, _inp),
                                       "file_path": get_tool_file_path(block.name, _inp),
                                       "key": parent_key})

        await asyncio.wait_for(_receive(), timeout=AGENT_TIMEOUT_SECONDS)

        meta = S.agent_meta.get(agent_id, {})
        meta["status"] = "done"
        broadcast({"type": "agent_done", "agent_id": agent_id, "key": parent_key,
                   "tool_count": meta.get("tool_count", 0),
                   "file_count": meta.get("file_count", 0)})
    except asyncio.TimeoutError:
        log.warning("subagente %s atingiu timeout de %ds", agent_id, AGENT_TIMEOUT_SECONDS)
        meta = S.agent_meta.get(agent_id, {})
        meta["status"] = "error"
        broadcast({"type": "agent_done", "agent_id": agent_id, "key": parent_key,
                   "error": f"Timeout após {AGENT_TIMEOUT_SECONDS}s"})
    except asyncio.CancelledError:
        meta = S.agent_meta.get(agent_id, {})
        meta["status"] = "error"
        broadcast({"type": "agent_done", "agent_id": agent_id, "key": parent_key,
                   "error": "Cancelado pelo usuário"})
    except Exception as e:
        log.exception("erro no subagente %s", agent_id)
        meta = S.agent_meta.get(agent_id, {})
        meta["status"] = "error"
        broadcast({"type": "agent_done", "agent_id": agent_id, "key": parent_key,
                   "error": str(e)})
    finally:
        if client:
            try:
                await client.close()
            except Exception:
                pass


def _agents_for_key(parent_key):
    """Serializa o estado atual dos agentes de uma aba para envio ao frontend."""
    result = {}
    for agent_id in S.agent_children.get(parent_key, []):
        meta = S.agent_meta.get(agent_id)
        if not meta:
            continue
        result[agent_id] = {
            "label":      meta.get("label", ""),
            "status":     meta.get("status", "done"),
            "tool_count": meta.get("tool_count", 0),
            "file_count": meta.get("file_count", 0),
            "error":      meta.get("error"),
        }
    return result


async def api_agent_cancel(request):
    """Cancela um subagente em progresso."""
    if not authed(request):
        return JSONResponse({"error": "unauthorized"}, status_code=403)
    body = await request.json()
    agent_id = body.get("agent_id", "")
    meta = S.agent_meta.get(agent_id)
    if not meta:
        return JSONResponse({"error": "agent not found"}, status_code=404)
    task = meta.get("task")
    if task and not task.done():
        task.cancel()
    return JSONResponse({"ok": True})


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def authed(request):
    if request.query_params.get("t") == TOKEN:
        return True
    if request.cookies.get("sid") == TOKEN:
        return True
    return False


async def home(request):
    if not authed(request):
        return HTMLResponse("<h2>Acesso negado.</h2><p>Use o endereço com o token "
                            "(?t=...) mostrado no PC.</p>", status_code=403)
    resp = FileResponse(os.path.join(_HERE, "static", "index.html"))
    if request.query_params.get("t") == TOKEN:
        resp.set_cookie("sid", TOKEN, httponly=True, samesite="strict")
    return resp


# ── PWA: manifest, service worker e ícones (servidos SEM token) ────────────
_PWA_FILES = {
    "manifest.webmanifest": "application/manifest+json",
    "sw.js": "application/javascript",
    "icon-192.png": "image/png",
    "icon-512.png": "image/png",
    "apple-touch-icon.png": "image/png",
}


async def pwa_file(request):
    name = request.path_params.get("name", "")
    media = _PWA_FILES.get(name)
    if not media:
        return Response("not found", status_code=404)
    path = os.path.join(_HERE, "static", name)
    if not os.path.isfile(path):
        return Response("not found", status_code=404)
    headers = {}
    if name == "sw.js":
        headers["Service-Worker-Allowed"] = "/"
        headers["Cache-Control"] = "no-cache"
    return FileResponse(path, media_type=media, headers=headers)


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
    default_parent = SCAN_ROOTS[0] if SCAN_ROOTS else (PROJECT_FOLDERS[0] if PROJECT_FOLDERS else "")
    return JSONResponse({"folders": out, "quick": QUICK_PROMPTS,
                         "project_quick_prompts": PROJECT_QUICK_PROMPTS,
                         "default_parent": default_parent})


async def api_open(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    if not path or not os.path.isdir(path):
        return JSONResponse({"error": "pasta invalida"}, status_code=400)
    # Seguranca: valida que o path esta dentro dos roots permitidos
    real_path = os.path.normcase(os.path.realpath(path))
    allowed_roots = list(PROJECT_FOLDERS) + list(SCAN_ROOTS)
    if not any(real_path.startswith(os.path.normcase(os.path.realpath(r)) + os.sep)
               or real_path == os.path.normcase(os.path.realpath(r))
               for r in allowed_roots):
        return JSONResponse({"error": "acesso negado"}, status_code=403)
    session_id = secrets.token_hex(6)
    key = f"{norm(path)}::{session_id}"
    if BACKEND == "antigravity":
        asyncio.create_task(open_session_antigravity(path, session_id))
    else:
        asyncio.create_task(open_session(path, session_id))
    return JSONResponse({"ok": True, "key": key})


def _folder_creation_allowed(parent: str) -> bool:
    """Permite criar pasta apenas dentro (ou igual) de roots de projetos conhecidos:
    SCAN_ROOTS, PROJECT_FOLDERS e pastas recentes."""
    try:
        p = os.path.normcase(os.path.abspath(parent))
    except Exception:
        return False
    bases = list(SCAN_ROOTS) + list(PROJECT_FOLDERS) + list(S.recents)
    for base in bases:
        try:
            b = os.path.normcase(os.path.abspath(base))
        except Exception:
            continue
        if p == b or p.startswith(b + os.sep):
            return True
    return False


async def api_create_folder(request):
    """Cria uma pasta nova dentro de um diretorio pai."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    parent = (body.get("parent_path") or "").strip()
    if not parent:
        parent = SCAN_ROOTS[0] if SCAN_ROOTS else (PROJECT_FOLDERS[0] if PROJECT_FOLDERS else "")
    name = (body.get("name") or "").strip()
    if not parent or not os.path.isdir(parent):
        return JSONResponse({"error": "pasta pai invalida"}, status_code=400)
    if not name:
        return JSONResponse({"error": "informe o nome da pasta"}, status_code=400)
    # Nome invalido: separadores, '..' ou caracteres proibidos no Windows.
    if (any(sep in name for sep in ("/", "\\")) or name in (".", "..") or ".." in name
            or any(c in name for c in ':*?"<>|')):
        return JSONResponse({"error": "nome de pasta invalido"}, status_code=400)
    # Seguranca: so permite criar dentro dos diretorios de projetos conhecidos.
    if not _folder_creation_allowed(parent):
        return JSONResponse({"error": "criacao nao permitida neste local"}, status_code=403)
    new_path = os.path.join(parent, name)
    if os.path.exists(new_path):
        return JSONResponse({"error": "ja existe uma pasta com esse nome"}, status_code=400)
    try:
        os.makedirs(new_path)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)
    return JSONResponse({"ok": True, "path": new_path})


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
    """Renomeia uma aba (define label customizado por tab)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key and (body.get("path") or "").strip():
        # compatibilidade legada — key por path
        key = norm((body.get("path") or "").strip())
    label = (body.get("label") or "").strip()
    if not key or key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if label:
        S.labels[key] = label
    else:
        S.labels.pop(key, None)  # remove label -> volta ao nome da pasta
    save_labels(S.labels)
    name = proj_name_for_key(key)
    broadcast({"type": "rename", "key": key, "name": name})
    return JSONResponse({"ok": True, "name": name})


# Remove sequências ANSI (cores/controle) — usado no caminho do chat.
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


async def run_shell_cmd(cmd: str, path: str, key: str = None):
    """Executa um comando shell e faz streaming da saída ao vivo via SSE."""
    if key is None:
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
            # chat renderiza via markdown → remove códigos ANSI (fica texto limpo)
            line = _ANSI_RE.sub("", raw.decode("utf-8", errors="replace")).rstrip()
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


# ── Terminal por projeto ────────────────────────────────────────────────────
TERM_MAX_LINES = 500  # linhas mantidas no buffer de reidratacao por aba


class TermLineBuffer:
    """Converte o texto cru da saida de um processo em linhas para o terminal.

    Trata o CRLF do Windows ("\\r\\n") como uma unica quebra de linha e o "\\r"
    sozinho (barras de progresso) como reescrita da linha corrente. Mantem
    estado entre chunks (um "\\r" pode cair no fim de um chunk e o "\\n" no
    inicio do proximo). feed() retorna uma lista de tuplas (texto, replace)
    prontas para term_push. E uma funcao pura -> testavel sem subprocess."""

    def __init__(self):
        self.cur = ""            # linha corrente ainda sem \n
        self.live = False        # ha uma linha "ao vivo" (sem \n) ja emitida
        self.pending_cr = False  # vimos um \r e ainda nao sabemos se e CRLF

    def feed(self, text):
        out = []
        for ch in text:
            if self.pending_cr:
                self.pending_cr = False
                if ch == "\n":
                    # CRLF: fim de linha normal no Windows
                    out.append((self.cur, self.live))
                    self.cur, self.live = "", False
                    continue
                # \r sozinho: cursor volta ao inicio, sobrescreve a linha
                self.cur = ""
            if ch == "\r":
                self.pending_cr = True   # espera pra ver se vem \n (CRLF)
            elif ch == "\n":
                out.append((self.cur, self.live))
                self.cur, self.live = "", False
            else:
                self.cur += ch
        if self.cur:
            # linha parcial "ao vivo": emite (proxima vez sera replace)
            out.append((self.cur, self.live))
            self.live = True
        return out


def _proj(key):
    """Extrai só o path do projeto da chave completa path::session_id."""
    return key.split("::")[0]


def _tkey(key, slot):
    """Chave interna do terminal: projeto + slot (compartilhado entre abas do mesmo projeto)."""
    proj = _proj(key)
    slot = (slot or "main").strip() or "main"
    return proj if slot == "main" else f"{proj}##{slot}"


def _term_env():
    """Env que forca cor mesmo sem TTY (dev servers desligam cor sem terminal)."""
    env = dict(os.environ)
    env["FORCE_COLOR"] = "1"
    env["CLICOLOR_FORCE"] = "1"
    env["CLICOLOR"] = "1"
    env.pop("NO_COLOR", None)
    return env


def term_push(key, slot, stream, text, replace=False):
    """Registra uma linha do terminal no buffer e transmite via SSE (nao mexe no chat).
    replace=True sobrescreve a ultima linha (barras de progresso com \\r)."""
    tk = _tkey(key, slot)
    ts = int(time.time() * 1000)  # timestamp autoritativo do servidor (ms)
    line = {"stream": stream, "text": text, "ts": ts}
    buf = S.term_output.setdefault(tk, [])
    if replace and buf:
        buf[-1] = line
    else:
        buf.append(line)
        if len(buf) > TERM_MAX_LINES:
            del buf[:-TERM_MAX_LINES]
    broadcast({"type": "term", "key": _proj(key), "slot": slot or "main",
               "stream": stream, "text": text, "replace": bool(replace), "ts": ts})


async def run_terminal_cmd(cmd: str, path: str, key: str, slot: str = "main"):
    """Roda um comando no terminal do projeto, streamando a saida ao vivo.
    Diferente de run_shell_cmd: registra o processo (permite parar) e usa o
    canal 'term' (nao polui o chat nem marca a aba como busy do Claude).
    Trata \\r (barras de progresso) reescrevendo a linha corrente ao vivo."""
    tk = _tkey(key, slot)
    term_push(key, slot, "in", f"$ {cmd}")
    # No Windows o shell e o cmd.exe, que NAO usa ';' como separador de comandos
    # (isso faz o 'cd x; npm run dev' falhar em silencio). Avisa o usuario.
    if os.name == "nt" and ";" in cmd and "&" not in cmd:
        term_push(key, slot, "exit",
                  "💡 Dica: no Windows use '&&' em vez de ';' para encadear "
                  "comandos (ex.: cd frontend && npm run dev).")
    try:
        proc = await asyncio.create_subprocess_shell(
            cmd,
            cwd=path if os.path.isdir(path) else None,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=_term_env(),
        )
    except Exception as e:
        term_push(key, slot, "exit", f"⚠️ Erro ao iniciar: {e}")
        broadcast({"type": "term_running", "key": _proj(key), "slot": slot or "main", "running": False})
        return
    S.term_procs[tk] = proc
    broadcast({"type": "term_running", "key": _proj(key), "slot": slot or "main", "running": True})
    try:
        dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        parser = TermLineBuffer()
        while True:
            chunk = await proc.stdout.read(4096)
            if not chunk:
                break
            for text, replace in parser.feed(dec.decode(chunk)):
                term_push(key, slot, "out", text, replace=replace)
        # flush final do decoder (bytes UTF-8 partidos no ultimo chunk)
        for text, replace in parser.feed(dec.decode(b"", final=True)):
            term_push(key, slot, "out", text, replace=replace)
        await proc.wait()
        rc = proc.returncode
        st = "ok" if rc == 0 else "err"
        msg = "[processo encerrado com sucesso ✓]" if rc == 0 else f"[processo encerrado — código {rc}]"
        term_push(key, slot, st, msg)
        term_push(key, slot, "exit", "↩ Digite um novo comando ou pressione ↑ para histórico")
    except Exception as e:
        term_push(key, slot, "exit", f"⚠️ Erro: {e}")
    finally:
        if S.term_procs.get(tk) is proc:
            S.term_procs.pop(tk, None)
        save_term_output()  # persiste o buffer (sobrevive a reinicio do servidor)
        broadcast({"type": "term_running", "key": _proj(key), "slot": slot or "main", "running": False})


def term_kill(key, slot="main"):
    """Mata o processo do terminal de uma aba/slot (incluindo a arvore de filhos)."""
    proc = S.term_procs.pop(_tkey(key, slot), None)
    if not proc:
        return False
    try:
        if os.name == "nt":
            # dev servers criam filhos; taskkill /T mata a arvore toda
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/F", "/T"],
                           capture_output=True, check=False)
        else:
            proc.kill()
    except Exception:
        log.exception("erro ao matar processo do terminal")
    return True


async def api_term_run(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    cmd = (body.get("cmd") or "").strip()
    slot = (body.get("slot") or "main").strip() or "main"
    if not key or key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=400)
    if not cmd:
        return JSONResponse({"error": "comando vazio"}, status_code=400)
    if _tkey(key, slot) in S.term_procs:
        return JSONResponse({"error": "ja ha um processo rodando", "running": True}, status_code=409)
    path = S.paths[key]
    asyncio.create_task(run_terminal_cmd(cmd, path, key, slot))
    return JSONResponse({"ok": True})


async def api_term_stop(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    slot = (body.get("slot") or "main").strip() or "main"
    if not key:
        return JSONResponse({"error": "aba invalida"}, status_code=400)
    killed = term_kill(key, slot)
    if killed:
        term_push(key, slot, "exit", "⏹ Processo interrompido.")
    broadcast({"type": "term_running", "key": _proj(key), "slot": slot, "running": False})
    return JSONResponse({"ok": True, "killed": killed})


async def api_term_clear(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    slot = (body.get("slot") or "main").strip() or "main"
    remove = bool(body.get("remove"))  # True = fechar o slot, não só limpar
    if key:
        S.term_output.pop(_tkey(key, slot), None)
        save_term_output()
        if remove and slot != "main":
            # Notifica todas as abas do mesmo projeto para remover o slot
            broadcast({"type": "term_slot_close", "key": _proj(key), "slot": slot})
        else:
            broadcast({"type": "term_clear", "key": _proj(key), "slot": slot})
    return JSONResponse({"ok": True})


async def api_term_output(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    slot = (request.query_params.get("slot") or "main").strip() or "main"
    tk = _tkey(key, slot)
    return JSONResponse({
        "output": S.term_output.get(tk, []),
        "running": tk in S.term_procs,
    })


async def api_term_history_get(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    if not key:
        return JSONResponse({"error": "key ausente"}, status_code=400)
    proj = _proj(key)
    return JSONResponse({"history": S.term_history.get(proj, [])})


async def api_term_history_post(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    cmd = (body.get("cmd") or "").strip()
    if not key or not cmd:
        return JSONResponse({"ok": False})
    proj = _proj(key)
    hist = S.term_history.setdefault(proj, [])
    if not hist or hist[-1] != cmd:
        hist.append(cmd)
        if len(hist) > 100:
            del hist[:-100]
    save_term_history()
    return JSONResponse({"ok": True})


def _resolve_project_path(body_or_params):
    """Extrai o caminho do projeto a partir de 'path' direto ou da 'key' (path::session)."""
    path = (body_or_params.get("path") or "").strip()
    if not path:
        key = (body_or_params.get("key") or "").strip()
        if key:
            path = key.split("::", 1)[0]
    return path


async def api_project_notes_get(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path = _resolve_project_path(request.query_params)
    if not path:
        return JSONResponse({"error": "path ausente"}, status_code=400)
    nkey = _notes_key(path)
    data = S.project_notes.get(nkey, {})
    return JSONResponse({
        "npath": nkey,
        "notes": data.get("notes", ""),
        "shortcuts": data.get("shortcuts", []),
    })


async def api_project_notes_set(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = _resolve_project_path(body)
    if not path:
        return JSONResponse({"error": "path ausente"}, status_code=400)
    npath = _notes_key(path)
    notes = str(body.get("notes") or "")[:20000]
    shortcuts = _sanitize_shortcuts(body.get("shortcuts"))
    S.project_notes[npath] = {"notes": notes, "shortcuts": shortcuts}
    save_project_notes(S.project_notes)
    broadcast({"type": "project_notes", "path": npath, "notes": notes, "shortcuts": shortcuts})
    return JSONResponse({"ok": True, "npath": npath, "notes": notes, "shortcuts": shortcuts})


async def api_contexts_get(request):
    """GET /api/contexts?path=<dir>[&key=<key>]  →  {global:[...], project:[...], session:[...]}"""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path = _resolve_project_path(request.query_params)
    npath = norm(path) if path else ""
    key = (request.query_params.get("key") or "").strip()
    return JSONResponse({
        "global":  S.contexts.get("global", []),
        "project": S.contexts.get("projects", {}).get(npath, []),
        "session": S.session_contexts.get(key, []),
        "npath":   npath,
    })


async def api_contexts_set(request):
    """POST /api/contexts — cria ou atualiza um contexto.
    Body: { scope: 'global'|'project'|'session', path?, key?, id, name, text, enabled, model_filter }
    Se id não for passado, gera um novo.
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    import uuid as _uuid
    body = await request.json()
    scope = str(body.get("scope") or "project")
    path  = _resolve_project_path(body)
    npath = norm(path) if path else ""
    key   = str(body.get("key") or "").strip()
    ctx_id = str(body.get("id") or "").strip() or _uuid.uuid4().hex[:16]
    name   = str(body.get("name") or "").strip()[:120]
    text   = str(body.get("text") or "").strip()[:20000]
    enabled = bool(body.get("enabled", True))
    model_filter = str(body.get("model_filter") or "all")
    if model_filter not in ("all", "claude", "gemini"):
        model_filter = "all"
    if not text:
        return JSONResponse({"error": "text obrigatório"}, status_code=400)
    item = {"id": ctx_id, "name": name, "text": text, "enabled": enabled, "model_filter": model_filter}
    if scope == "session":
        if not key:
            return JSONResponse({"error": "key obrigatório para scope=session"}, status_code=400)
        lst = S.session_contexts.setdefault(key, [])
        existing = next((i for i, c in enumerate(lst) if c["id"] == ctx_id), None)
        if existing is not None:
            lst[existing] = item
        else:
            lst.append(item)
        broadcast({"type": "contexts", "global": S.contexts.get("global", []),
                   "projects": S.contexts.get("projects", {}),
                   "sessions": S.session_contexts})
    elif scope == "global":
        lst = S.contexts.setdefault("global", [])
        existing = next((i for i, c in enumerate(lst) if c["id"] == ctx_id), None)
        if existing is not None:
            lst[existing] = item
        else:
            lst.append(item)
        save_contexts(S.contexts)
        broadcast({"type": "contexts", "global": S.contexts.get("global", []),
                   "projects": S.contexts.get("projects", {}),
                   "sessions": S.session_contexts})
    else:
        projects = S.contexts.setdefault("projects", {})
        lst = projects.setdefault(npath, [])
        existing = next((i for i, c in enumerate(lst) if c["id"] == ctx_id), None)
        if existing is not None:
            lst[existing] = item
        else:
            lst.append(item)
        save_contexts(S.contexts)
        broadcast({"type": "contexts", "global": S.contexts.get("global", []),
                   "projects": S.contexts.get("projects", {}),
                   "sessions": S.session_contexts})
    return JSONResponse({"ok": True, "id": ctx_id, "item": item})


async def api_contexts_delete(request):
    """POST /api/contexts/delete — remove um contexto.
    Body: { scope: 'global'|'project'|'session', path?, key?, id }
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    scope  = str(body.get("scope") or "project")
    path   = _resolve_project_path(body)
    npath  = norm(path) if path else ""
    key    = str(body.get("key") or "").strip()
    ctx_id = str(body.get("id") or "").strip()
    if not ctx_id:
        return JSONResponse({"error": "id obrigatório"}, status_code=400)
    if scope == "session":
        if key in S.session_contexts:
            S.session_contexts[key] = [c for c in S.session_contexts[key] if c["id"] != ctx_id]
    elif scope == "global":
        S.contexts["global"] = [c for c in S.contexts.get("global", []) if c["id"] != ctx_id]
        save_contexts(S.contexts)
    else:
        projects = S.contexts.setdefault("projects", {})
        if npath in projects:
            projects[npath] = [c for c in projects[npath] if c["id"] != ctx_id]
        save_contexts(S.contexts)
    broadcast({"type": "contexts", "global": S.contexts.get("global", []),
               "projects": S.contexts.get("projects", {}),
               "sessions": S.session_contexts})
    return JSONResponse({"ok": True})


async def api_contexts_reorder(request):
    """POST /api/contexts/reorder — reordena os contextos de um escopo.
    Body: { scope: 'global'|'project'|'session', path?, key?, ids: [id, ...] }
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    scope = str(body.get("scope") or "project")
    path  = _resolve_project_path(body)
    npath = norm(path) if path else ""
    key   = str(body.get("key") or "").strip()
    ids   = [str(i) for i in (body.get("ids") or []) if i]
    def reorder_list(lst, id_order):
        idx = {c["id"]: c for c in lst}
        return [idx[i] for i in id_order if i in idx] + [c for c in lst if c["id"] not in id_order]
    if scope == "session":
        if key in S.session_contexts:
            S.session_contexts[key] = reorder_list(S.session_contexts[key], ids)
    elif scope == "global":
        S.contexts["global"] = reorder_list(S.contexts.get("global", []), ids)
        save_contexts(S.contexts)
    else:
        projects = S.contexts.setdefault("projects", {})
        if npath in projects:
            projects[npath] = reorder_list(projects[npath], ids)
        save_contexts(S.contexts)
    broadcast({"type": "contexts", "global": S.contexts.get("global", []),
               "projects": S.contexts.get("projects", {}),
               "sessions": S.session_contexts})
    return JSONResponse({"ok": True})


async def api_send(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    text = (body.get("text") or "").strip()
    key = (body.get("key") or "").strip()
    # Aceita um caminho único (retrocompat) e/ou uma lista de caminhos
    file_paths = body.get("file_paths") or []
    if not isinstance(file_paths, list):
        file_paths = []
    single = (body.get("file_path") or "").strip()
    if single:
        file_paths = [single] + file_paths
    file_paths = [p for p in (str(fp).strip() for fp in file_paths) if p]

    if not key or key not in S.paths:
        return JSONResponse({"ok": True})

    path = S.paths[key]

    # Monta texto para o Claude e texto de exibicao (transcript)
    claude_parts = []
    file_names = []
    if text:
        claude_parts.append(text)
    for fp in file_paths:
        fname = os.path.basename(fp)
        file_names.append(fname)
        mime = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        content = _extract_file_content(fp, fname, mime)
        claude_parts.append(content)
        # Imagens sao lidas depois pelo Claude (Read), entao ficam em disco.
        # Para PDFs/texto o conteudo ja foi extraido inline: apaga o temporario.
        is_image = mime.startswith("image/") or fp.lower().endswith(
            (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"))
        if not is_image:
            try:
                os.remove(fp)
            except OSError:
                pass

    claude_text = "\n\n".join(claude_parts)

    # Comando shell: mensagens começando com "!" rodam direto no terminal
    if text.startswith("!"):
        if len(text) > 500:
            return JSONResponse({"error": "comando muito longo (max 500 chars)"}, status_code=400)
        cmd = text[1:].strip()
        log.warning("shell-cmd key=%s cmd=%r", key, text)
        if cmd:
            asyncio.create_task(run_shell_cmd(cmd, path, key=key))
        return JSONResponse({"ok": True})

    if text:
        record_prompt(norm(path), path, text)

    if claude_text:
        if BACKEND == "antigravity":
            asyncio.create_task(run_send_antigravity(claude_text, key, file_names=file_names or None))
        else:
            asyncio.create_task(run_send(claude_text, key, file_names=file_names or None))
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


def _sdk_mode_for_state(key: str = None) -> str:
    """Retorna o permission_mode do SDK baseado no estado atual (plan/auto).
    Se key for fornecida, leva em conta o plan mode por aba."""
    if key is not None and key in S.plan_tabs:
        return "plan"
    if not S.auto_on:
        return "default"
    return {"perguntar": "default", "edicoes": "acceptEdits", "tudo": "bypassPermissions"}.get(S.auto_level, "default")


async def _apply_sdk_mode_to_all_clients(mode: str):
    """Aplica set_permission_mode em todos os ClaudeSDKClient ativos.
    Respeita o plan mode por aba: se a aba tiver plan mode ativo, usa 'plan'
    independente do modo global passado."""
    for key, client in list(S.clients.items()):
        if isinstance(client, ClaudeSDKClient):
            try:
                effective_mode = "plan" if key in S.plan_tabs else mode
                await client.set_permission_mode(effective_mode)
                log.info("set_permission_mode(%s) → aba %s", effective_mode, key)
            except Exception:
                log.exception("erro set_permission_mode key=%s mode=%s", key, mode)


async def api_auto(request):
    """Liga/desliga a aprovacao automatica em tempo real (botao do celular).
    Aceita opcionalmente 'level' (perguntar | edicoes | tudo) para mudar o nivel
    sem precisar reiniciar o servidor."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    if "on" in body:
        S.auto_on = bool(body.get("on"))
    else:
        S.auto_on = not S.auto_on   # alterna se nao vier valor
    if "level" in body and body["level"] in ("perguntar", "edicoes", "tudo"):
        S.auto_level = body["level"]
        S.auto_on = (S.auto_level != "perguntar")
    await _apply_sdk_mode_to_all_clients(_sdk_mode_for_state())
    broadcast({"type": "auto", "on": S.auto_on, "level": S.auto_level})
    return JSONResponse({"ok": True, "on": S.auto_on, "level": S.auto_level})


async def api_plan(request):
    """Liga/desliga o modo de planejamento por aba.
    Requer 'key' no body para identificar a aba. Afeta apenas aquela sessão."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = body.get("key")
    if not key:
        return JSONResponse({"error": "key obrigatória"}, status_code=400)

    if "on" in body:
        on = bool(body["on"])
    else:
        on = key not in S.plan_tabs   # alterna

    if on:
        S.plan_tabs.add(key)
    else:
        S.plan_tabs.discard(key)

    # Aplica o modo apenas na sessão desta aba
    client = S.clients.get(key)
    if client and isinstance(client, ClaudeSDKClient):
        try:
            await client.set_permission_mode(_sdk_mode_for_state(key))
        except Exception:
            log.exception("erro set_permission_mode key=%s", key)

    # Notifica o frontend com key para atualizar só a aba correta
    broadcast({"type": "plan", "key": key, "on": on})
    return JSONResponse({"ok": True, "key": key, "on": on})


async def api_theme(request):
    """Sincroniza o tema (dark/light) entre todos os dispositivos conectados."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    theme = body.get("theme", "dark")
    if theme not in ("dark", "light"):
        return JSONResponse({"error": "tema invalido"}, status_code=400)
    broadcast({"type": "theme", "theme": theme})
    return JSONResponse({"ok": True})


async def api_draft(request):
    """Salva ou limpa o rascunho de uma aba e faz broadcast para outros dispositivos."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    text = body.get("text", "")
    if not key:
        return JSONResponse({"error": "key ausente"}, status_code=400)
    if text:
        S.drafts[key] = text
    else:
        S.drafts.pop(key, None)
    save_drafts(S.drafts)
    broadcast({"type": "draft", "key": key, "text": text})
    return JSONResponse({"ok": True})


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
    key = (body.get("key") or "").strip()
    if not key:
        cwd = (body.get("path") or "").strip()
        key = norm(cwd) if cwd else ""
    if not key or key not in S.clients:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=400)
    cwd = S.paths.get(key, "")
    # 1) Nega permissoes pendentes desta aba (sem mexer nas outras).
    _deny_pending(key)
    # 2) Encerra a sessao atual: assim o modelo ESQUECE o historico (contexto zerado).
    client = S.clients.pop(key, None)
    if client:
        if isinstance(client, dict) and client.get("type") == "antigravity":
            # Para sessão Gemini: envia sentinela para fechar o background task
            q = client.get("queue")
            if q:
                await q.put(None)
        else:
            try:
                await client.disconnect()
            except Exception:
                log.exception("erro ao desconectar no clear")
    S.busy[key] = False
    # 3) Zera o historico salvo deste projeto.
    S.transcripts[key] = [{"type": "sys",
                           "text": "🧹 Conversa limpa. Pode mandar sua mensagem."}]
    # 4) Abre uma sessao nova reusando o mesmo key (session_id extraído do key composto).
    session_id = key.split("::")[-1] if "::" in key else None
    if BACKEND == "antigravity":
        await open_session_antigravity(cwd, session_id=session_id, reset=True)
    else:
        await open_session(cwd, session_id=session_id, reset=True)
    broadcast({"type": "busy", "busy": False, "key": key})
    return JSONResponse({"ok": True})


async def api_interrupt(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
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
    key = (body.get("key") or "").strip()
    if not key:
        cwd = (body.get("path") or "").strip()
        key = norm(cwd) if cwd else None
    if not key:
        return JSONResponse({"error": "aba invalida"}, status_code=400)
    # Nega permissoes pendentes e encerra a sessao desta aba.
    _deny_pending(key)
    client = S.clients.pop(key, None)
    if client:
        if isinstance(client, dict) and client.get("type") == "antigravity":
            q = client.get("queue")
            if q:
                await q.put(None)
        else:
            try:
                await client.disconnect()
            except Exception:
                log.exception("erro ao desconectar no close")
    S.busy.pop(key, None)
    S.paths.pop(key, None)
    S.weburls.pop(key, None)
    S.transcripts.pop(key, None)
    S.tab_usd.pop(key, None)
    S.send_locks.pop(key, None)  # libera o lock serializado desta aba
    S.plan_tabs.discard(key)   # garante que plan mode não vaza ao fechar a aba
    S.drafts.pop(key, None)    # limpa rascunho ao fechar a aba
    # Só mata o terminal se não restar outra aba aberta no mesmo projeto
    proj = _proj(key)
    if not any(_proj(k) == proj for k in S.paths if k != key):
        term_kill(key)
        for tk in [k for k in list(S.term_output) if k == proj or k.startswith(proj + "##")]:
            S.term_output.pop(tk, None)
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


async def api_improve_prompt(request):
    """Melhora um prompt usando 'claude --print' (mesmo CLI configurado localmente).
    Útil para limpar transcrições de voz ou clarear mensagens rascunhadas."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    text = (body.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": "texto vazio"}, status_code=400)
    if len(text) > 4000:
        return JSONResponse({"error": "texto muito longo (máx 4000 chars)"}, status_code=400)
    try:
        claude_cmd = get_claude_cmd()
        prompt = (
            "Melhore o texto a seguir. Regras: corrija erros de transcrição de voz, "
            "gramática e pontuação; mantenha o mesmo idioma; preserve termos técnicos, "
            "nomes de arquivos e variáveis exatamente como estão; seja direto, sem "
            "acrescentar explicações ou contexto que não estava no original; se já estiver "
            "bem escrito, devolva com ajustes mínimos. "
            "Responda APENAS com o texto melhorado, sem aspas, sem prefixos.\n\n"
            f"Texto:\n{text}"
        )
        proc = await asyncio.create_subprocess_exec(
            claude_cmd, "--print",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, _ = await asyncio.wait_for(
            proc.communicate(prompt.encode("utf-8")), timeout=30
        )
        improved = stdout.decode("utf-8", errors="replace").strip()
        if not improved:
            return JSONResponse({"ok": False, "error": "Resposta vazia do Claude"}, status_code=500)
        return JSONResponse({"ok": True, "improved": improved})
    except asyncio.TimeoutError:
        return JSONResponse({"ok": False, "error": "Timeout (30s)"}, status_code=500)
    except Exception as e:
        log.exception("erro api_improve_prompt")
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── /api/ask — semáforo para limitar chamadas paralelas ───────────────────────
_ask_semaphore = asyncio.Semaphore(3)

# ── Histórico de conversas one-shot (conversation_id → lista de turnos) ───────
_ask_conversations: dict = {}   # conv_id → [{"role": "user"|"assistant", "text": str}, ...]
_ASK_MAX_HISTORY = 20           # máx de turnos por conversa


def _ask_parse_params(source: dict) -> dict:
    """Normaliza e valida os parâmetros comuns de /api/ask e /api/ask/stream."""
    message = (source.get("message") or "").strip()
    system  = (source.get("system") or "").strip()
    path    = (source.get("path") or "").strip()
    model   = (source.get("model") or "").strip()
    conv_id = (source.get("conversation_id") or "").strip()[:64]
    skip_perms   = bool(source.get("dangerously_skip_permissions"))
    allowed_tools = (source.get("allowed_tools") or "").strip()
    file_paths_raw = source.get("file_paths") or []
    if isinstance(file_paths_raw, str):
        file_paths_raw = [p.strip() for p in file_paths_raw.split(",") if p.strip()]

    try:
        timeout = min(int(source.get("timeout") or 60), 300)
    except (ValueError, TypeError):
        timeout = 60

    errors = []
    if not message:
        errors.append("message obrigatório")
    elif len(message) > 20000:
        errors.append("message muito longa (máx 20000 chars)")
    if len(system) > 8000:
        errors.append("system muito longo (máx 8000 chars)")

    return {
        "message": message,
        "system": system,
        "path": path,
        "model": model,
        "conv_id": conv_id,
        "skip_perms": skip_perms,
        "allowed_tools": allowed_tools,
        "file_paths_raw": file_paths_raw,
        "timeout": timeout,
        "errors": errors,
    }


def _ask_build_prompt(params: dict) -> str:
    """Monta o prompt final com histórico, system prompt, arquivos e mensagem."""
    system      = params["system"]
    message     = params["message"]
    conv_id     = params["conv_id"]
    file_paths_raw = params["file_paths_raw"]

    parts = []

    # System prompt
    if system:
        parts.append(f"[SYSTEM]\n{system}\n[/SYSTEM]")

    # Histórico da conversa
    history = _ask_conversations.get(conv_id, []) if conv_id else []
    if history:
        parts.append("[HISTÓRICO DA CONVERSA]")
        for turn in history:
            role = "Usuário" if turn["role"] == "user" else "Assistente"
            parts.append(f"{role}: {turn['text']}")
        parts.append("[FIM DO HISTÓRICO]")

    # Arquivos injetados
    injected = []
    for fp in file_paths_raw:
        if os.path.isfile(fp):
            try:
                with open(fp, "r", encoding="utf-8", errors="replace") as fh:
                    content = fh.read(50000)  # máx 50 KB por arquivo
                injected.append(f"--- {os.path.basename(fp)} ---\n{content}\n--- fim ---")
            except Exception:
                pass
    if injected:
        parts.append("[ARQUIVOS]\n" + "\n\n".join(injected) + "\n[FIM DOS ARQUIVOS]")

    parts.append(message)
    return "\n\n".join(parts)


def _ask_build_cmd(params: dict) -> list:
    """Monta a lista de argumentos para o subprocess do Claude."""
    claude_cmd = get_claude_cmd()
    cmd_args = [claude_cmd, "--print"]
    if params["model"]:
        cmd_args += ["--model", params["model"]]
    if params["skip_perms"]:
        cmd_args.append("--dangerously-skip-permissions")
    if params["allowed_tools"]:
        cmd_args += ["--allowedTools", params["allowed_tools"]]
    return cmd_args


def _ask_save_history(conv_id: str, message: str, response: str):
    """Salva o turno no histórico da conversa (se conv_id fornecido)."""
    if not conv_id:
        return
    history = _ask_conversations.setdefault(conv_id, [])
    history.append({"role": "user",      "text": message})
    history.append({"role": "assistant", "text": response})
    # Trunca para não crescer indefinidamente
    if len(history) > _ASK_MAX_HISTORY * 2:
        _ask_conversations[conv_id] = history[-((_ASK_MAX_HISTORY * 2)):]


async def api_ask(request):
    """One-shot: recebe mensagem, chama `claude --print`, retorna resposta e fecha.

    Aceita POST (body JSON) ou GET (query-string).

    Parâmetros:
      message                      (str, obrigatório) — mensagem para o Claude
      system                       (str, opcional)    — system prompt (máx 8000 chars)
      path                         (str, opcional)    — diretório de trabalho (cwd)
      timeout                      (int, opcional)    — segundos (padrão 60, máx 300)
      model                        (str, opcional)    — ex: "claude-opus-4-5"
      conversation_id              (str, opcional)    — ID para encadear mensagens
      dangerously_skip_permissions (bool, opcional)   — passa --dangerously-skip-permissions
      allowed_tools                (str, opcional)    — passa --allowedTools
      file_paths                   (list|str, opcional) — arquivos a injetar no prompt
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    # Aceita GET (query-string) ou POST (body JSON)
    if request.method == "GET":
        source = dict(request.query_params)
    else:
        try:
            source = await request.json()
        except Exception:
            return JSONResponse({"error": "body JSON inválido"}, status_code=400)

    params = _ask_parse_params(source)
    if params["errors"]:
        return JSONResponse({"error": "; ".join(params["errors"])}, status_code=400)

    cwd    = params["path"] if params["path"] and os.path.isdir(params["path"]) else None
    prompt = _ask_build_prompt(params)
    cmd    = _ask_build_cmd(params)

    t0 = time.monotonic()
    try:
        async with _ask_semaphore:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(prompt.encode("utf-8")), timeout=params["timeout"]
            )

        elapsed_ms = round((time.monotonic() - t0) * 1000)
        response   = stdout.decode("utf-8", errors="replace").strip()
        stderr_txt = stderr.decode("utf-8", errors="replace").strip()

        if stderr_txt:
            log.warning("api_ask stderr: %s", stderr_txt[:500])

        if not response:
            return JSONResponse(
                {"ok": False, "error": stderr_txt or "Resposta vazia do Claude", "elapsed_ms": elapsed_ms},
                status_code=500,
            )

        _ask_save_history(params["conv_id"], params["message"], response)

        result = {"ok": True, "response": response, "elapsed_ms": elapsed_ms}
        if params["conv_id"]:
            result["conversation_id"] = params["conv_id"]
            result["turn"] = len(_ask_conversations.get(params["conv_id"], [])) // 2
        return JSONResponse(result)

    except asyncio.TimeoutError:
        elapsed_ms = round((time.monotonic() - t0) * 1000)
        return JSONResponse(
            {"ok": False, "error": f"Timeout ({params['timeout']}s)", "elapsed_ms": elapsed_ms},
            status_code=504,
        )
    except Exception as e:
        log.exception("erro api_ask")
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


async def api_ask_stream(request):
    """Streaming SSE de /api/ask — devolve tokens à medida que o Claude responde.

    Mesmos parâmetros de /api/ask.
    Eventos SSE:
      data: {"type": "token",  "text": "..."}   — fragmento de texto
      data: {"type": "done",   "elapsed_ms": N}  — fim da resposta
      data: {"type": "error",  "error": "..."}   — erro
    """
    import json as _json

    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    if request.method == "GET":
        source = dict(request.query_params)
    else:
        try:
            source = await request.json()
        except Exception:
            return JSONResponse({"error": "body JSON inválido"}, status_code=400)

    params = _ask_parse_params(source)
    if params["errors"]:
        return JSONResponse({"error": "; ".join(params["errors"])}, status_code=400)

    cwd    = params["path"] if params["path"] and os.path.isdir(params["path"]) else None
    prompt = _ask_build_prompt(params)
    cmd    = _ask_build_cmd(params)

    async def generator():
        t0 = time.monotonic()
        collected = []
        try:
            async with _ask_semaphore:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd,
                )
                # Envia o prompt e fecha stdin para o Claude começar a processar
                proc.stdin.write(prompt.encode("utf-8"))
                await proc.stdin.drain()
                proc.stdin.close()

                deadline = asyncio.get_event_loop().time() + params["timeout"]
                while True:
                    remaining = deadline - asyncio.get_event_loop().time()
                    if remaining <= 0:
                        proc.kill()
                        yield {"data": _json.dumps({"type": "error", "error": f"Timeout ({params['timeout']}s)"})}
                        return
                    try:
                        chunk = await asyncio.wait_for(proc.stdout.read(256), timeout=min(remaining, 5.0))
                    except asyncio.TimeoutError:
                        proc.kill()
                        yield {"data": _json.dumps({"type": "error", "error": f"Timeout ({params['timeout']}s)"})}
                        return
                    if not chunk:
                        break
                    text = chunk.decode("utf-8", errors="replace")
                    collected.append(text)
                    yield {"data": _json.dumps({"type": "token", "text": text})}

                await proc.wait()
                stderr_txt = (await proc.stderr.read()).decode("utf-8", errors="replace").strip()
                if stderr_txt:
                    log.warning("api_ask_stream stderr: %s", stderr_txt[:500])

        except Exception as e:
            log.exception("erro api_ask_stream")
            yield {"data": _json.dumps({"type": "error", "error": str(e)})}
            return

        full_response = "".join(collected).strip()
        _ask_save_history(params["conv_id"], params["message"], full_response)
        elapsed_ms = round((time.monotonic() - t0) * 1000)
        done_payload = {"type": "done", "elapsed_ms": elapsed_ms}
        if params["conv_id"]:
            done_payload["conversation_id"] = params["conv_id"]
            done_payload["turn"] = len(_ask_conversations.get(params["conv_id"], [])) // 2
        yield {"data": _json.dumps(done_payload)}

    return EventSourceResponse(generator())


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
        claude_cmd = get_claude_cmd()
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
    q = asyncio.Queue(maxsize=200)  # limita buffer — subscriber lento nao acumula infinito
    S.subscribers.add(q)

    async def gen():
        try:
            # Replay de eventos perdidos durante desconexão (Last-Event-ID do SSE nativo)
            last_id_raw = request.headers.get("last-event-id", "").strip()
            if last_id_raw:
                try:
                    last_id_int = int(last_id_raw)
                    missed = [e for e in S.sse_ring if e.get("_id", 0) > last_id_int]
                    for e in missed:
                        e_data = {k: v for k, v in e.items() if k != "_id"}
                        yield {"data": json.dumps(e_data), "id": str(e["_id"])}
                except (ValueError, TypeError):
                    pass  # ID inválido — ignora e envia hello normalmente

            # Recomputa IPs — detecta Tailscale que conectou após o boot do servidor
            _refresh_ips()

            # Restaura TODAS as abas abertas (cada projeto com seu historico),
            # pra reconexao/relogar no celular reconstruir o navegador de abas.
            try:
                tabs = []
                for key, cwd in list(S.paths.items()):
                    tabs.append({
                        "key": key,
                        "name": proj_name_for_key(key),
                        "path": cwd,
                        "busy": S.busy.get(key, False),
                        "weburl": S.weburls.get(key),
                        "ports": S.project_ports.get(norm(cwd), []),
                        "items": S.transcripts.get(key, [])[-HELLO_ITEMS:],
                        "plan": key in S.plan_tabs,
                        "term": S.term_output.get(_tkey(key, "main"), []),
                        "term_running": _tkey(key, "main") in S.term_procs,
                        "pipeline": S.pipelines.get(key),
                        "draft": S.drafts.get(key, ""),
                    })
                hello_payload = json.dumps({"type": "hello", "tabs": tabs,
                                           "auto": S.auto_on,
                                           "auto_level": S.auto_level,
                                           "backend": BACKEND,
                                           "claude_model": CLAUDE_MODEL,
                                           "gemini_model": GEMINI_MODEL,
                                           "session_usd": S.session_usd,
                                           "total_usd": S.usage.get("total_usd", 0.0),
                                           "by_project": S.usage.get("by_project", {}),
                                           "by_day": S.usage.get("by_day", {}),
                                           "tab_usd": S.tab_usd,
                                           "groups": S.groups,
                                           "tags": S.tags,
                                           "ts_ip": TS_IP,
                                           "lan_ip": LAN_IP,
                                           "contexts": S.contexts,
                                           "session_contexts": S.session_contexts})
            except Exception as _hello_err:
                log.exception("api_events: erro ao montar hello — enviando hello vazio")
                hello_payload = json.dumps({"type": "hello", "tabs": [],
                                           "auto": S.auto_on,
                                           "auto_level": S.auto_level,
                                           "backend": BACKEND,
                                           "claude_model": CLAUDE_MODEL,
                                           "gemini_model": GEMINI_MODEL,
                                           "session_usd": S.session_usd,
                                           "total_usd": 0.0,
                                           "by_project": {},
                                           "by_day": {},
                                           "tab_usd": {},
                                           "groups": S.groups,
                                           "tags": S.tags,
                                           "ts_ip": TS_IP,
                                           "lan_ip": LAN_IP,
                                           "contexts": S.contexts,
                                           "error": str(_hello_err)})
            yield {"data": hello_payload}
            # Reenvia permissoes que ficaram pendentes (ex.: o celular estava
            # com a tela bloqueada e perdeu o evento). Assim o botao reaparece.
            for rid, info in list(S.pending_info.items()):
                yield {"data": json.dumps({"type": "permission", "id": rid,
                                           "name": info.get("name", ""),
                                           "summary": info.get("summary", ""),
                                           "key": info.get("key")})}
            while True:
                # Heartbeat a cada 25s para detectar browsers desconectados
                try:
                    item = await asyncio.wait_for(q.get(), timeout=25)
                except asyncio.TimeoutError:
                    yield {"data": json.dumps({"type": "ping"})}
                    continue
                ev_id = item.get("_id")
                ev_data = {k: v for k, v in item.items() if k != "_id"}
                if ev_id:
                    yield {"data": json.dumps(ev_data), "id": str(ev_id)}
                else:
                    yield {"data": json.dumps(ev_data)}
        finally:
            S.subscribers.discard(q)

    return EventSourceResponse(gen())



async def api_weburl_set(request):
    """Define (ou limpa) manualmente a URL do front de um projeto."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
        path = (body.get("path") or "").strip()
        key = norm(path) if path else ""
    url = (body.get("url") or "").strip()
    if not key:
        return JSONResponse({"error": "key obrigatorio"}, status_code=400)
    if url:
        import urllib.parse as _up
        _parsed = _up.urlparse(url)
        if _parsed.scheme not in ('http', 'https') or not _parsed.netloc:
            return JSONResponse({"error": "URL inválida — use http ou https"}, status_code=400)
        S.weburls[key] = url
    else:
        S.weburls.pop(key, None)
    save_weburls(S.weburls)
    broadcast({"type": "weburl", "url": url or None, "key": key})
    return JSONResponse({"ok": True})


async def api_groups_set(request):
    """Salva a organizacao de grupos de abas (compartilhada entre dispositivos) e
    transmite aos demais dispositivos conectados."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    groups = {
        "groups": body.get("groups") if isinstance(body.get("groups"), dict) else {},
        "assign": body.get("assign") if isinstance(body.get("assign"), dict) else {},
        "order": body.get("order") if isinstance(body.get("order"), list) else [],
        "collapsed": body.get("collapsed") if isinstance(body.get("collapsed"), list) else [],
        "tab_order": body.get("tab_order") if isinstance(body.get("tab_order"), list) else [],
        "active_key": body.get("active_key") if isinstance(body.get("active_key"), str) else None,
    }
    # Limite de tamanho defensivo (evita payload absurdo).
    if (len(groups["groups"]) > 500 or len(groups["assign"]) > 2000
            or len(groups["tab_order"]) > 2000):
        return JSONResponse({"error": "payload de grupos grande demais"}, status_code=413)
    S.groups = groups
    save_groups(groups)
    broadcast({"type": "groups", "groups": groups})
    return JSONResponse({"ok": True})


async def api_tag_set(request):
    """Define (ou limpa) o status de uma aba e transmite aos demais dispositivos."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
        path = (body.get("path") or "").strip()
        key = norm(path) if path else ""
    if not key:
        return JSONResponse({"error": "key obrigatorio"}, status_code=400)
    tag = (body.get("tag") or "").strip()
    if tag and tag not in TAG_VALUES:
        return JSONResponse({"error": "tag inválida"}, status_code=400)
    if tag:
        S.tags[key] = tag
    else:
        S.tags.pop(key, None)
    save_tags(S.tags)
    broadcast({"type": "tag", "key": key, "tag": tag or None})
    return JSONResponse({"ok": True})


async def api_pipeline_set(request):
    """Persiste e sincroniza o estado do pipeline entre dispositivos."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
        return JSONResponse({"error": "key obrigatorio"}, status_code=400)
    pipeline = body.get("pipeline")
    if pipeline is None:
        return JSONResponse({"error": "pipeline obrigatorio"}, status_code=400)
    # Remove campos internos do cliente antes de salvar
    if isinstance(pipeline, dict):
        pipeline = {k: v for k, v in pipeline.items() if not k.startswith("_")}

    prev = S.pipelines.get(key, {})
    prev_stage = prev.get("stage") if prev else None
    new_stage = pipeline.get("stage") if pipeline else None

    if pipeline and pipeline.get("active"):
        S.pipelines[key] = pipeline
    else:
        S.pipelines.pop(key, None)
    save_pipeline(S.pipelines)
    broadcast({"type": "pipeline", "key": key, "pipeline": pipeline if (pipeline and pipeline.get("active")) else None})

    # Feature 8: ntfy quando implementação conclui e entra em modo de teste
    if new_stage == "testando" and prev_stage != "testando" and NTFY_TOPIC:
        tab_name = proj_name_for_key(key) if key in S.paths else key.split("::")[-2].split("/")[-1] if "::" in key else key
        asyncio.create_task(notify(
            "🧪 Implementação concluída!",
            f'[{tab_name}] Teste a implementação e confirme no app.',
            tags="white_check_mark", priority="high"))

    # Feature 5: salvar histórico quando pipeline finaliza
    if new_stage == "finalizado" and prev_stage != "finalizado":
        import time as _time
        tab_name = proj_name_for_key(key) if key in S.paths else key.split("::")[-2].split("/")[-1] if "::" in key else key
        entry = {
            "key": key,
            "project": tab_name,
            "task": pipeline.get("task", ""),
            "started_at": pipeline.get("startedAt"),
            "finished_at": int(_time.time() * 1000),
            "stages": pipeline.get("stagesCompleted", []),
        }
        await asyncio.to_thread(add_pipeline_history, entry)
        broadcast({"type": "pipeline_history_add", "entry": entry})

    return JSONResponse({"ok": True})


async def api_pipeline_history(request):
    """Retorna o histórico de pipelines concluídos."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    history = await asyncio.to_thread(load_pipeline_history)
    return JSONResponse({"history": history})


async def api_config_get(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({
        "backend": BACKEND,
        "claude_model": CLAUDE_MODEL,
        "auto_aprovar": AUTO_APROVAR,
        "ntfy_topic": NTFY_TOPIC,
        "ntfy_server": NTFY_SERVER,
        "notify_on_permission": NOTIFY_ON_PERMISSION,
        "notify_on_done": NOTIFY_ON_DONE,
        "project_folders": "\n".join(PROJECT_FOLDERS),
        "scan_roots": "\n".join(SCAN_ROOTS),
        "quick_prompts": "\n".join(QUICK_PROMPTS),
        "gemini_api_key_set": bool(GEMINI_API_KEY),
        "gemini_model": GEMINI_MODEL,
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

    # --- ZIP: lista conteúdo e extrai arquivos de texto internos ---
    if ext == ".zip":
        try:
            import zipfile as _zipfile
            _TEXT_EXTS = {
                ".txt", ".md", ".json", ".csv", ".py", ".js", ".ts", ".jsx", ".tsx",
                ".html", ".css", ".xml", ".yaml", ".yml", ".toml", ".sh", ".bash",
                ".java", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".sql",
                ".ini", ".cfg", ".env", ".log", ".c", ".cpp", ".h", ".hpp",
            }
            with _zipfile.ZipFile(file_path) as zf:
                names = zf.namelist()
                listing = "\n".join(names[:300])
                extracted = []
                for name in names:
                    item_ext = os.path.splitext(name)[1].lower()
                    if item_ext in _TEXT_EXTS:
                        try:
                            info = zf.getinfo(name)
                            if info.file_size <= 150_000:  # max 150 KB por arquivo interno
                                content = zf.read(name).decode("utf-8", errors="replace")
                                extracted.append(f"=== {name} ===\n{content}")
                        except Exception:
                            pass
            result = f"[ZIP: {filename} — {len(names)} arquivo(s)]\n\nÍndice:\n{listing}"
            if extracted:
                result += "\n\n--- Arquivos de texto extraídos ---\n\n" + "\n\n".join(extracted)
            return result
        except Exception as e:
            return f"[Erro ao abrir ZIP {filename}: {e}]"

    # --- DOCX: extrai texto dos parágrafos ---
    if ext == ".docx":
        try:
            import docx as _docx
            doc = _docx.Document(file_path)
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            text = "\n".join(paragraphs)
            return f"[Documento Word: {filename}]\n\n{text}"
        except ImportError:
            return (f"[Documento Word: {filename} — {file_path}]\n"
                    "Para extrair texto de .docx, instale: pip install python-docx")
        except Exception as e:
            return f"[Erro ao ler .docx {filename}: {e}]"

    # --- DOC (legado): difícil sem LibreOffice ---
    if ext == ".doc":
        return (f"[Documento Word legado (.doc): {filename}]\n"
                "O formato .doc antigo não é suportado para extração automática. "
                "Converta para .docx ou .txt para melhor suporte.\n"
                f"Caminho: {file_path}")

    # --- XLSX / XLS: extrai conteúdo das planilhas ---
    if ext in (".xlsx", ".xls"):
        try:
            import openpyxl as _openpyxl
            wb = _openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            sheets_text = []
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                rows = []
                for row in ws.iter_rows(values_only=True):
                    row_vals = [str(c) if c is not None else "" for c in row]
                    if any(v.strip() for v in row_vals):
                        rows.append("\t".join(row_vals))
                    if len(rows) >= 1000:  # limita a 1000 linhas por aba
                        rows.append("... (truncado)")
                        break
                if rows:
                    sheets_text.append(f"=== Aba: {sheet_name} ===\n" + "\n".join(rows))
            wb.close()
            return f"[Planilha: {filename}]\n\n" + "\n\n".join(sheets_text)
        except ImportError:
            return (f"[Planilha: {filename} — {file_path}]\n"
                    "Para extrair texto de planilhas .xlsx, instale: pip install openpyxl")
        except Exception as e:
            return f"[Erro ao ler planilha {filename}: {e}]"

    # --- PPTX: extrai texto dos slides ---
    if ext in (".pptx", ".ppt"):
        try:
            from pptx import Presentation as _Presentation
            prs = _Presentation(file_path)
            slides_text = []
            for i, slide in enumerate(prs.slides, 1):
                texts = []
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        texts.append(shape.text.strip())
                if texts:
                    slides_text.append(f"=== Slide {i} ===\n" + "\n".join(texts))
            return f"[Apresentação: {filename} — {len(prs.slides)} slide(s)]\n\n" + "\n\n".join(slides_text)
        except ImportError:
            return (f"[Apresentação: {filename} — {file_path}]\n"
                    "Para extrair texto de .pptx, instale: pip install python-pptx")
        except Exception as e:
            return f"[Erro ao ler apresentação {filename}: {e}]"

    # --- Binários não suportados (executáveis, mídia, etc.) ---
    _BINARY_EXTS = {
        ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".zst",
        ".exe", ".dll", ".so", ".bin", ".dat", ".iso", ".img", ".dmg",
        ".mp3", ".mp4", ".avi", ".mov", ".mkv", ".wav", ".ogg", ".flac", ".m4a",
        ".odt", ".ods",
        ".db", ".sqlite", ".sqlite3", ".wasm", ".class", ".pyc",
    }
    _BINARY_MIMES = {
        "application/x-rar-compressed", "application/x-7z-compressed",
        "application/x-tar", "application/gzip", "application/octet-stream",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "audio/mpeg", "audio/wav", "audio/ogg", "video/mp4", "video/x-msvideo",
    }
    if ext in _BINARY_EXTS or mime in _BINARY_MIMES:
        return (f"[Arquivo binário não suportado: {filename}]\n"
                "Este tipo de arquivo não pode ser lido como texto. "
                "Tipos suportados: imagens, PDF, ZIP, DOCX, XLSX, "
                "texto, código, CSV, JSON, Markdown.")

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

        prune_old_uploads()
        filename = file.filename or "arquivo"
        suffix = os.path.splitext(filename)[1].lower()
        if suffix and suffix not in _ALLOWED_UPLOAD_EXTS:
            return JSONResponse(
                {"error": f"Tipo de arquivo não suportado: {suffix or filename}. "
                           "Envie imagens, PDF, ZIP, DOCX, XLSX, texto ou código-fonte."},
                status_code=415,
            )
        # Verifica tamanho via Content-Length antes de gravar em disco
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > MAX_UPLOAD_SIZE + 8192:  # 8 KB de overhead do multipart
            return JSONResponse(
                {"error": f"Arquivo muito grande. Máximo permitido: 30 MB."},
                status_code=413,
            )
        # os.path.basename garante que nomes como "../../evil.sh" não escapem do diretório
        safe_name = f"{secrets.token_hex(4)}_{os.path.basename(filename)}"
        tmp_path = os.path.join(UPLOAD_TMP_DIR, safe_name)
        with open(tmp_path, "wb") as f:
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                f.write(chunk)

        return JSONResponse({"ok": True, "path": tmp_path, "name": filename})
    except Exception as e:
        log.exception("erro api_upload")
        return JSONResponse({"error": str(e)}, status_code=500)


async def api_transcribe(request):
    """Recebe áudio gravado pelo celular, transcreve com Whisper e devolve o texto."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        import whisper as _whisper
    except ImportError:
        return JSONResponse(
            {"error": "Whisper não instalado. Rode: pip install openai-whisper"},
            status_code=500,
        )
    try:
        form = await request.form()
        audio_file: UploadFile = form.get("audio")
        if not audio_file:
            return JSONResponse({"error": "áudio ausente"}, status_code=400)

        data = await audio_file.read()
        suffix = ".webm"
        fname = audio_file.filename or ""
        if fname.endswith(".ogg"):
            suffix = ".ogg"
        elif fname.endswith(".mp4") or fname.endswith(".m4a"):
            suffix = ".m4a"
        elif fname.endswith(".wav"):
            suffix = ".wav"

        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        try:
            model = _whisper.load_model("base")
            result = model.transcribe(tmp_path, language="pt")
            text = result.get("text", "").strip()
        finally:
            try:
                os.remove(tmp_path)
            except Exception:
                pass

        return JSONResponse({"ok": True, "text": text})
    except Exception as e:
        log.exception("erro api_transcribe")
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


async def api_switch_model(request):
    """Troca o modelo Gemini em tempo real e reinicia a sessão da aba."""
    global GEMINI_MODEL
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    model = (body.get("model") or "").strip()
    path  = (body.get("path")  or "").strip()
    if not model:
        return JSONResponse({"error": "model obrigatorio"}, status_code=400)

    GEMINI_MODEL = model

    # Persiste no config
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    try:
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        cfg["gemini_model"] = model
        _atomic_write_json(cfg_path, cfg)
    except Exception:
        log.exception("erro ao salvar modelo gemini")

    # Avisa todos os clientes SSE do novo modelo
    broadcast({"type": "model_changed", "model": model})

    # Reinicia a sessão Gemini da aba especificada
    tab_key = (body.get("key") or "").strip()
    if not tab_key and path and os.path.isdir(path):
        # fallback legado
        tab_key = norm(path)
    if tab_key and tab_key in S.paths:
        tab_path = S.paths[tab_key]
        client_state = S.clients.pop(tab_key, None)
        if isinstance(client_state, dict) and client_state.get("type") == "antigravity":
            q = client_state.get("queue")
            if q:
                await q.put(None)   # sentinela — fecha o background task
            await asyncio.sleep(0.2)
        session_id = tab_key.split("::")[-1] if "::" in tab_key else None
        asyncio.create_task(open_session_antigravity(tab_path, session_id=session_id, reset=True))

    return JSONResponse({"ok": True, "model": model})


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
        "gemini_api_key": body.get("gemini_api_key", GEMINI_API_KEY),
        "gemini_model": body.get("gemini_model", GEMINI_MODEL),
    }
    save_config(cfg)
    return JSONResponse({"ok": True})


# ================ PORTAS ABERTAS (Python/Node) ================

from cw.procutils import (
    DEV_PROCESS_NAMES, list_open_ports, list_orphan_dev_processes,
    kill_pid as _kill_pid,
)


async def api_ports(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        return JSONResponse({"ports": list_open_ports(PORT), "self_port": PORT})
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


async def api_ports_all_projects(request):
    """Retorna todos os projetos conhecidos com suas portas configuradas e conflitos.

    Agrupa por path (ignorando o session_id): cada projeto aparece uma única vez,
    com a união de portas de todas as sessões e is_open=True se qualquer sessão
    daquele projeto estiver ativa.
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    # Coleta todos os projetos conhecidos (sessões abertas + histórico de portas)
    all_keys = set(S.paths.keys()) | set(S.project_ports.keys())

    # Agrupa por path puro (sem session_id)
    by_path: dict = {}
    for key in all_keys:
        path = key.split("::")[0]
        entry = by_path.setdefault(path, {
            "ports": set(), "is_manual": False, "is_open": False, "session_count": 0
        })
        # Portas armazenadas por path puro — usa path diretamente
        entry["ports"].update(S.project_ports.get(path, []))
        if path in S.manual_port_keys:
            entry["is_manual"] = True
        if key in S.clients:
            entry["is_open"] = True
            entry["session_count"] += 1

    projects = []
    port_to_paths = {}  # porta -> [paths] para detectar conflitos
    for path, data in by_path.items():
        ports = sorted(data["ports"])
        # Nome: label customizado do path, ou nome da pasta
        name = S.labels.get(path) or os.path.basename(path.rstrip("\\/")) or path
        projects.append({
            "key": path,
            "name": name,
            "ports": ports,
            "is_manual": data["is_manual"],
            "is_open": data["is_open"],
            "session_count": data["session_count"],
        })
        for p in ports:
            port_to_paths.setdefault(p, []).append(path)

    # Detecta conflitos (mesma porta em projetos diferentes)
    conflicts = [
        {"port": port, "keys": paths}
        for port, paths in port_to_paths.items()
        if len(paths) > 1
    ]
    # Ordena: abertos primeiro, depois por nome; limita a 50 entradas
    projects.sort(key=lambda x: (not x["is_open"], x["name"].lower()))
    projects = projects[:50]
    return JSONResponse({"projects": projects, "conflicts": conflicts})


async def api_ports_project_set(request):
    """Salva portas definidas manualmente pelo usuário para um projeto."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key  = body.get("key")
    ports = body.get("ports")
    if not key or not isinstance(ports, list):
        return JSONResponse({"error": "key e ports obrigatorios"}, status_code=400)
    # Valida e converte para inteiros
    try:
        ports = [int(p) for p in ports if str(p).strip().isdigit()]
    except Exception:
        return JSONResponse({"error": "portas invalidas"}, status_code=400)
    ports = sorted(set(ports))
    path_key = key.split("::")[0]  # garante que salvamos sempre por path puro
    S.project_ports[path_key] = ports
    # Marca como manual se há portas; remove flag se usuário zerou
    if ports:
        S.manual_port_keys.add(path_key)
    else:
        S.manual_port_keys.discard(path_key)
    save_project_ports(S.project_ports, S.manual_port_keys)
    # Registra no historico de portas (também por path puro)
    hist = S.port_history.setdefault(path_key, [])
    for p in ports:
        if p not in hist:
            hist.append(p)
    # Mantém apenas as últimas 10 únicas
    S.port_history[path_key] = hist[-10:]
    save_port_history(S.port_history)
    # Atualiza a aba no frontend via SSE
    broadcast({"type": "ports_updated", "key": key, "ports": ports})
    return JSONResponse({"ok": True, "ports": ports})


async def api_ports_history(request):
    """Retorna o historico de portas usadas para um projeto."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "")
    return JSONResponse({"history": S.port_history.get(key.split("::")[0], [])})


async def api_ports_cleanup(request):
    """Remove do dicionário de portas projetos cujo diretório não existe mais no disco
    e que não têm porta configurada manualmente. Retorna quantos foram removidos."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    removed = []
    for path in list(S.project_ports.keys()):
        # Mantém: diretório existe OU porta foi definida manualmente OU projeto aberto agora
        path_base = path.split("::")[0]
        if os.path.isdir(path_base):
            continue
        if path in S.manual_port_keys:
            continue
        if any(path_base == _proj(k) for k in S.clients):
            continue
        removed.append(path)
        del S.project_ports[path]
        S.manual_port_keys.discard(path)
        S.port_history.pop(path, None)

    if removed:
        save_project_ports(S.project_ports, S.manual_port_keys)
        save_port_history(S.port_history)
        log.info("ports_cleanup: removidas %d entradas de projetos inexistentes", len(removed))

    return JSONResponse({"removed": len(removed), "paths": removed})


async def api_ports_health(request):
    """Verifica se cada porta do projeto esta respondendo via conexao TCP (paralelo)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "")
    ports = S.project_ports.get(key.split("::")[0], [])

    async def _check(port):
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection("127.0.0.1", port), timeout=0.5)
            writer.close()
            await writer.wait_closed()
            return port, True
        except Exception:
            return port, False

    checks = await asyncio.gather(*[_check(p) for p in ports])
    results = {port: ok for port, ok in checks}
    return JSONResponse({"health": results})


async def api_ports_detect(request):
    """Auto-detecta portas abertas que pertencem ao projeto via cmdline."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "")
    cwd = S.paths.get(key)
    if not cwd:
        return JSONResponse({"ports": [], "key": key})
    from cw.procutils import list_open_ports
    try:
        all_ports = list_open_ports(PORT)
    except Exception:
        return JSONResponse({"ports": [], "key": key})
    norm_cwd = cwd.lower().replace("\\", "/")
    found = []
    for p in all_ports:
        if p.get("is_self"):
            continue
        cmdline = (p.get("cmdline") or "").lower().replace("\\", "/")
        if norm_cwd in cmdline and p["port"] not in found:
            found.append(p["port"])
    return JSONResponse({"ports": found, "key": key})


async def api_ports_conflict_info(request):
    """Retorna informações sobre qual processo e projeto está usando uma porta específica.

    Parâmetros:
        port (query param): número da porta a investigar

    Retorna:
        {
          port, pid, process, cmdline,
          owner_project: { key, name } | null
        }
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        port_num = int(request.query_params.get("port", 0))
    except ValueError:
        return JSONResponse({"error": "porta invalida"}, status_code=400)
    if not port_num:
        return JSONResponse({"error": "porta obrigatoria"}, status_code=400)

    # Encontra o processo que está usando a porta
    try:
        all_ports = list_open_ports(PORT)
    except Exception as e:
        log.exception("erro conflict_info list_open_ports")
        return JSONResponse({"error": str(e)}, status_code=500)

    proc_info = next((p for p in all_ports if p["port"] == port_num), None)

    # Descobre qual projeto tem essa porta configurada
    owner_project = None
    for path, ports in S.project_ports.items():
        if port_num in ports:
            name = S.labels.get(path) or os.path.basename(path.rstrip("\\/")) or path
            owner_project = {"key": path, "name": name}
            break

    return JSONResponse({
        "port": port_num,
        "pid": proc_info["pid"] if proc_info else None,
        "process": proc_info["process"] if proc_info else None,
        "cmdline": proc_info["cmdline"] if proc_info else None,
        "owner_project": owner_project,
    })


async def api_proxy(request):
    """Proxy reverso embutido: repassa requisicoes para http://localhost:{port}/{path}."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    port = int(request.path_params["port"])
    # SSRF guard: only allow ports registered by open projects
    allowed_ports = {p for ports in S.project_ports.values() for p in ports}
    if port not in allowed_ports:
        return JSONResponse({"error": "porta nao permitida"}, status_code=403)
    path = request.path_params.get("path", "")
    qs = str(request.url.query)
    url = f"http://127.0.0.1:{port}/{path}"
    if qs:
        url += "?" + qs
    method = request.method
    body = await request.body()
    headers_fwd = {k: v for k, v in request.headers.items()
                   if k.lower() not in ("host", "content-length", "transfer-encoding")}
    try:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.request(method, url, content=body, headers=headers_fwd)
            return Response(content=resp.content, status_code=resp.status_code,
                            headers=dict(resp.headers))
    except ImportError:
        import urllib.request as ur
        req = ur.Request(url, data=body or None, headers=headers_fwd, method=method)
        try:
            with ur.urlopen(req, timeout=30) as r:
                content = r.read()
                return Response(content=content, status_code=r.status)
        except Exception as e:
            return JSONResponse({"error": str(e)}, status_code=502)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=502)


def _is_allowed_target(target, project_dir):
    """Permite arquivos dentro do projeto OU dentro das pastas de planos/projetos
    que o Claude gera em ~/.claude (planos do plan mode, transcrições).
    NÃO libera ~/.claude inteira, para não expor settings.json/tokens."""
    from pathlib import Path as _Path
    allowed_roots = [project_dir]
    try:
        claude_home = _Path.home() / ".claude"
        allowed_roots.append((claude_home / "plans").resolve())
        allowed_roots.append((claude_home / "projects").resolve())
    except Exception:
        pass
    for root in allowed_roots:
        try:
            target.relative_to(root)
            return True
        except ValueError:
            continue
    return False


# Extensões binárias que não fazem sentido pré-visualizar como texto
_BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".pdf",
    ".zip", ".gz", ".tar", ".7z", ".rar", ".exe", ".dll", ".bin", ".so",
    ".mp3", ".mp4", ".mov", ".avi", ".wav", ".ogg", ".woff", ".woff2",
    ".ttf", ".otf", ".eot", ".pyc", ".class", ".jar", ".db", ".sqlite",
}


def _looks_binary(target) -> bool:
    """Heurística: extensão binária conhecida OU byte nulo nos primeiros 4 KB."""
    if target.suffix.lower() in _BINARY_EXTS:
        return True
    try:
        with open(target, "rb") as f:
            chunk = f.read(4096)
        return b"\x00" in chunk
    except Exception:
        return False


async def api_file_content(request):
    """Retorna o conteúdo de um arquivo para pré-visualização no app."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    rel = request.query_params.get("path", "").strip().replace("\\", "/")
    if not key or not rel:
        return JSONResponse({"error": "parametros ausentes"}, status_code=400)
    project_dir_raw = S.paths.get(key)
    if not project_dir_raw:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    from pathlib import Path as _Path
    project_dir = _Path(project_dir_raw).resolve()
    candidate = _Path(rel)
    target = candidate.resolve() if candidate.is_absolute() else (project_dir / rel).resolve()
    if not _is_allowed_target(target, project_dir):
        return JSONResponse({"error": "acesso negado"}, status_code=403)
    if not target.is_file():
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    if _looks_binary(target):
        size = target.stat().st_size
        return JSONResponse({
            "ok": True, "binary": True, "name": target.name,
            "ext": target.suffix.lstrip("."), "size": size,
            "content": (f"[Arquivo binário: {target.name} — {size:,} bytes]\n\n"
                        "Pré-visualização não disponível. Use o botão ⬇ Baixar."),
        })
    MAX = 200_000
    try:
        content = target.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        return JSONResponse({"error": f"erro ao ler: {e}"}, status_code=500)
    full_len = len(content)
    truncated = full_len > MAX
    if truncated:
        content = (content[:MAX] +
                   f"\n\n[... truncado: mostrando {MAX:,} de {full_len:,} caracteres. "
                   "Baixe o arquivo para ver tudo. ...]")
    return JSONResponse({"ok": True, "content": content, "name": target.name,
                         "ext": target.suffix.lstrip("."), "truncated": truncated,
                         "size": full_len})


async def api_export(request):
    """Exporta a conversa ativa como arquivo Markdown para download."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    if not key:
        return JSONResponse({"error": "key ausente"}, status_code=400)
    items = S.transcripts.get(key, [])
    cwd = S.paths.get(key, key)
    proj = os.path.basename(cwd.rstrip("\\/")) or cwd
    import datetime
    date_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [f"# Conversa — {proj}", f"*Exportado em {date_str}*\n"]
    for it in items:
        t = it.get("type", "")
        txt = it.get("text", "") or it.get("summary", "")
        if t == "user":
            lines.append(f"\n**Você:** {txt}\n")
        elif t == "assistant":
            lines.append(f"\n**Claude:**\n\n{txt}\n")
        elif t == "tool":
            name = it.get("name", "")
            fp = it.get("file_path", "")
            lines.append(f"\n> 🔧 `{name}` {fp or txt}\n")
        elif t == "result_out":
            short = txt if len(txt) <= 300 else txt[:300] + " …"
            lines.append(f"\n> ```\n> {short}\n> ```\n")
        elif t in ("sys", "error"):
            lines.append(f"\n*{txt}*\n")
    md = "\n".join(lines)
    filename = f"conversa-{proj}-{datetime.datetime.now().strftime('%Y%m%d%H%M')}.md"
    return Response(
        content=md.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


async def api_download(request):
    """Serve um arquivo gerado pelo Claude para download seguro."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    rel = request.query_params.get("path", "").strip().replace("\\", "/")
    if not key or not rel:
        return JSONResponse({"error": "parametros ausentes"}, status_code=400)
    project_dir_raw = S.paths.get(key)
    if not project_dir_raw:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    from pathlib import Path as _Path
    project_dir = _Path(project_dir_raw).resolve()
    # Suporte a caminhos absolutos gerados pelo Claude (ex: C:\...\file.md)
    candidate = _Path(rel)
    if candidate.is_absolute():
        target = candidate.resolve()
    else:
        target = (project_dir / rel).resolve()
    # Segurança: o arquivo deve estar dentro do projeto ou da pasta .claude do usuário
    if not _is_allowed_target(target, project_dir):
        return JSONResponse({"error": "acesso negado"}, status_code=403)
    if not target.is_file():
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    return FileResponse(
        path=str(target),
        filename=target.name,
        headers={"Content-Disposition": f'attachment; filename="{target.name}"'},
    )


async def api_download_path(request):
    """Serve qualquer arquivo do PC pelo caminho absoluto para download no celular."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path_str = request.query_params.get("path", "").strip().replace("\\", "/")
    if not path_str:
        return JSONResponse({"error": "path ausente"}, status_code=400)
    from pathlib import Path as _Path
    target = _Path(path_str)
    if not target.is_absolute():
        return JSONResponse({"error": "apenas caminhos absolutos sao permitidos"}, status_code=400)
    target = target.resolve()
    # Seguranca: o arquivo deve estar dentro dos roots permitidos
    real_str = os.path.normcase(str(target))
    allowed_roots = list(PROJECT_FOLDERS) + list(SCAN_ROOTS)
    if not any(real_str.startswith(os.path.normcase(os.path.realpath(r)) + os.sep)
               or real_str == os.path.normcase(os.path.realpath(r))
               for r in allowed_roots):
        readable = [str(_Path(r).resolve()) for r in allowed_roots]
        return JSONResponse({
            "error": "acesso negado — o arquivo deve estar em uma pasta permitida",
            "allowed_roots": readable,
        }, status_code=403)
    if not target.is_file():
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    return FileResponse(
        path=str(target),
        filename=target.name,
        headers={"Content-Disposition": f'attachment; filename="{target.name}"'},
    )


async def api_download_path_zip(request):
    """Empacota múltiplos arquivos absolutos em um ZIP e serve para download."""
    import zipfile, io
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    from pathlib import Path as _Path
    # Aceita lista de paths via query-string: ?paths=<p1>&paths=<p2>&...
    paths_raw = request.query_params.getlist("paths")
    if not paths_raw:
        return JSONResponse({"error": "nenhum caminho fornecido"}, status_code=400)
    allowed_roots = list(PROJECT_FOLDERS) + list(SCAN_ROOTS)
    buf = io.BytesIO()
    added = 0
    skipped = []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for p_str in paths_raw:
            p_str = p_str.strip()
            if not p_str:
                continue
            target = _Path(p_str)
            if not target.is_absolute():
                skipped.append(p_str); continue
            target = target.resolve()
            real_str = os.path.normcase(str(target))
            allowed = any(
                real_str.startswith(os.path.normcase(os.path.realpath(r)) + os.sep)
                or real_str == os.path.normcase(os.path.realpath(r))
                for r in allowed_roots
            )
            if not allowed or not target.is_file():
                skipped.append(p_str); continue
            zf.write(str(target), target.name)
            added += 1
    if added == 0:
        return JSONResponse({"error": "nenhum arquivo valido encontrado", "skipped": skipped}, status_code=404)
    buf.seek(0)
    from starlette.responses import StreamingResponse
    headers = {"Content-Disposition": 'attachment; filename="arquivos.zip"'}
    return StreamingResponse(buf, media_type="application/zip", headers=headers)


async def api_open_vscode(request):
    """Abre um arquivo gerado no VS Code (servidor local)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    rel = request.query_params.get("path", "").strip()
    if not rel:
        return JSONResponse({"error": "parametro path ausente"}, status_code=400)
    from pathlib import Path as _Path
    project_dir_raw = S.paths.get(key, "")
    candidate = _Path(rel)
    if candidate.is_absolute():
        target = candidate.resolve()
    else:
        target = (_Path(project_dir_raw) / rel).resolve() if project_dir_raw else candidate.resolve()
    if not target.exists():
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    if not _is_allowed_target(target, project_dir_raw or str(target)):
        return JSONResponse({"error": "caminho nao permitido"}, status_code=403)
    try:
        subprocess.Popen(["code", str(target)])
        return JSONResponse({"ok": True})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── #9 Ping (health check) ───────────────────────────────────────────────────
async def api_ping(request):
    return JSONResponse({"ok": True, "ts": time.time()})


# ── #7 Busca nas transcrições ─────────────────────────────────────────────────
async def api_search_transcripts(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    q = request.query_params.get("q", "").strip().lower()
    path = request.query_params.get("path", "").strip()
    try:
        limit = max(1, min(int(request.query_params.get("limit", 50)), 500))
    except (ValueError, TypeError):
        limit = 50
    try:
        offset = max(0, int(request.query_params.get("offset", 0)))
    except (ValueError, TypeError):
        offset = 0
    if not q:
        return JSONResponse({"results": [], "total": 0, "has_more": False})
    prefix = (norm(path) + "::") if path else None
    results = []
    for key, items in list(S.transcripts.items()):
        if prefix and not key.startswith(prefix):
            continue
        proj = S.paths.get(key, "")
        proj_name = proj.split("\\")[-1].split("/")[-1] if proj else ""
        for it in items:
            if it.get("type") not in ("user", "assistant"):
                continue
            text = it.get("text", "")
            if q in text.lower():
                results.append({
                    "type": it["type"],
                    "text": text[:500],
                    "ts": it.get("ts"),
                    "project": proj_name,
                    "key": key,
                })
    results.sort(key=lambda r: r.get("ts") or 0, reverse=True)
    total = len(results)
    page = results[offset: offset + limit]
    return JSONResponse({"results": page, "total": total, "has_more": offset + limit < total})


# ── #8 Preview rápido de sessão ───────────────────────────────────────────────
async def api_sessions_preview(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    if not key:
        return JSONResponse({"error": "parametro key ausente"}, status_code=400)
    items = S.transcripts.get(key, [])
    # Retorna só user/assistant, primeiros 10
    preview = [it for it in items if it.get("type") in ("user", "assistant")][:10]
    return JSONResponse({"items": preview})


# ── #10 Log de erros do gerenciador ─────────────────────────────────────────
ERROR_LOG_FILE = os.path.join(_HERE, "claude_web_errors.json")

# In-memory error buffer — flushed periodically by _autosave_loop
_error_log: deque = deque(maxlen=300)

def _log_error_event(key: str, text: str):
    """Persiste evento de erro em buffer em memória (flush periódico para disco)."""
    try:
        _error_log.append({
            "ts": time.time(),
            "key": key,
            "path": S.paths.get(key, ""),
            "text": text,
        })
    except Exception:
        pass


import datetime as _dt

# Timestamp do último save_open_tabs bem-sucedido (ISO 8601)
_last_saved_at: str = ""


async def api_save_state(request):
    """Força o save do estado atual e retorna o timestamp."""
    save_open_tabs()
    return JSONResponse({"ok": True, "saved_at": _last_saved_at})


async def api_last_saved(request):
    """Retorna o timestamp do último save bem-sucedido."""
    return JSONResponse({"saved_at": _last_saved_at})


async def api_sessions(request):
    """Lista sessões anteriores de um projeto (ou de todos os projetos se path omitido)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path = request.query_params.get("path", "").strip()
    # Se path fornecido, filtra pelo projeto; senão retorna todas (max 100)
    prefix = (norm(path) + "::") if path else None
    sessions = []
    for key, items in S.transcripts.items():
        if prefix and not key.startswith(prefix):
            continue
        # Extrai session_id e path a partir da chave "norm_path::session_id"
        parts = key.rsplit("::", 1)
        if len(parts) != 2:
            continue
        session_id = parts[1]
        meta = S.session_meta.get(key, {})
        # Pega preview: primeira e última mensagem de usuário ou assistente
        first_msg = ""
        last_msg = ""
        last_type = ""
        msg_count = 0
        for it in items:
            t = it.get("type", "")
            if t in ("user", "assistant"):
                msg_count += 1
                if t == "user" and not first_msg:
                    first_msg = (it.get("text") or "")[:200]
                last_msg = (it.get("text") or "")[:200]
                last_type = t
        sessions.append({
            "key": key,
            "session_id": session_id,
            "project_path": meta.get("path", parts[0]),
            "project_name": meta.get("name") or os.path.basename(meta.get("path", parts[0])) or parts[0],
            "created_at": meta.get("created_at"),
            "last_active": meta.get("last_active"),
            "msg_count": msg_count,
            "first_msg": first_msg,
            "last_msg": last_msg,
            "last_type": last_type,
            "cost_usd": round(S.tab_usd.get(key, 0.0), 6),
            "has_claude_context": bool(meta.get("claude_session_id")),
            "is_open": key in S.clients,
        })
    # Ordena: abertas primeiro, depois por última atividade (mais recente primeiro)
    sessions.sort(key=lambda s: (not s["is_open"], -(s["last_active"] or 0)))
    # Limita a 100 quando listando todos os projetos
    if not prefix:
        sessions = sessions[:100]
    return JSONResponse({"sessions": sessions})


async def api_sessions_open(request):
    """Reabre uma sessão anterior pelo key (path + session_id)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key or "::" not in key:
        return JSONResponse({"error": "key invalido"}, status_code=400)
    path_norm, session_id = key.rsplit("::", 1)
    # Encontra o path real (pode ter case diferente no Windows)
    path = S.session_meta.get(key, {}).get("path") or path_norm
    # Se já está aberta, só manda o broadcast de load
    if key in S.clients:
        broadcast({"type": "load", "key": key,
                   "name": proj_name_for_key(key), "path": path,
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "ports": S.project_ports.get(norm(path), []),
                   "items": S.transcripts.get(key, []),
                   "plan": key in S.plan_tabs,
                   "project_quick_prompts": project_quick_prompts_for(path),
                   "agents": _agents_for_key(key)})
        return JSONResponse({"ok": True, "already_open": True})
    import asyncio
    if BACKEND == "antigravity":
        asyncio.create_task(open_session_antigravity(path, session_id=session_id))
    else:
        asyncio.create_task(open_session(path, session_id=session_id))
    return JSONResponse({"ok": True})


async def api_sessions_fork(request):
    """Cria uma NOVA aba que herda o contexto de uma sessao existente (fork),
    sem alterar a original. Util para testar um caminho diferente da conversa."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key or "::" not in key:
        return JSONResponse({"error": "key invalido"}, status_code=400)
    src_claude_id = S.session_meta.get(key, {}).get("claude_session_id")
    if not src_claude_id:
        return JSONResponse({"error": "Esta sessão ainda não tem contexto do Claude para ramificar."}, status_code=400)
    path_norm, _ = key.rsplit("::", 1)
    path = S.session_meta.get(key, {}).get("path") or path_norm
    # Nova aba com session_id proprio; copia o transcript visual pra continuidade.
    new_session_id = secrets.token_hex(6)
    new_key = f"{norm(path)}::{new_session_id}"
    src_items = S.transcripts.get(key, [])
    S.transcripts[new_key] = list(src_items) + [
        {"type": "sys", "text": "── ramificação (fork) desta conversa ──"}]
    import asyncio
    asyncio.create_task(open_session(path, session_id=new_session_id,
                                     reset=True, fork_claude_id=src_claude_id))
    return JSONResponse({"ok": True, "key": new_key})


async def api_sessions_delete(request):
    """Remove uma sessão do histórico (transcripts + meta)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
        return JSONResponse({"error": "key obrigatorio"}, status_code=400)
    # Não permite deletar sessão aberta
    if key in S.clients:
        return JSONResponse({"error": "Feche a aba antes de apagar a sessão."}, status_code=400)
    S.transcripts.pop(key, None)
    S.session_meta.pop(key, None)
    # Limpa buffers associados à sessão deletada para evitar memory leak
    proj = _proj(key)
    for tk in [k for k in list(S.term_output) if k == proj or k.startswith(proj + "##")]:
        S.term_output.pop(tk, None)
    S.current_tool.pop(key, None)
    S.busy.pop(key, None)
    S.send_locks.pop(key, None)
    save_transcripts(S.transcripts)
    save_session_meta(S.session_meta)
    save_term_output()
    return JSONResponse({"ok": True})


async def api_sessions_export(request):
    """Exporta a transcrição de uma sessão como arquivo Markdown para download."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    if not key or key not in S.transcripts:
        return JSONResponse({"error": "sessao nao encontrada"}, status_code=404)
    meta = S.session_meta.get(key, {})
    project_name = meta.get("name") or os.path.basename(meta.get("path", "")) or key
    import datetime as _dt
    lines = [f"# {project_name}", ""]
    if meta.get("created_at"):
        dt = _dt.datetime.fromtimestamp(meta["created_at"]).strftime("%d/%m/%Y %H:%M")
        lines += [f"_Sessão iniciada em {dt}_", ""]
    for it in S.transcripts[key]:
        t = it.get("type", "")
        text = (it.get("text") or "").strip()
        if t == "user":
            lines += ["**👤 Você:**", text, ""]
        elif t == "assistant":
            lines += ["**🤖 Claude:**", text, ""]
        elif t == "sys" and text:
            lines += ["---", f"_{text}_", ""]
    content = "\n".join(lines)
    safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in project_name)[:40]
    filename = f"sessao_{safe_name}.md"
    return Response(
        content=content.encode("utf-8"),
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


async def api_fetch_url(request):
    """Faz fetch do conteúdo de uma URL e retorna como texto para anexar ao chat."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        body = await request.json()
        url = (body.get("url") or "").strip()
        if not url:
            return JSONResponse({"error": "url ausente"}, status_code=400)
        if not url.startswith(("http://", "https://")):
            return JSONResponse({"error": "URL inválida (use http:// ou https://)"}, status_code=400)

        headers = {"User-Agent": "Mozilla/5.0 (compatible; ClaudeWeb/1.0)"}
        try:
            import httpx as _httpx
            async with _httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
                resp = await client.get(url, headers=headers)
                raw = resp.content
                content_type = resp.headers.get("content-type", "")
        except ImportError:
            import urllib.request as _ur
            req = _ur.Request(url, headers=headers)
            with _ur.urlopen(req, timeout=15) as r:
                raw = r.read()
                content_type = r.headers.get("Content-Type", "")

        # Extrai texto de HTML
        text_content = raw.decode("utf-8", errors="replace")
        if "html" in content_type.lower():
            # Remove scripts, styles e tags HTML de forma simples
            import re as _re
            text_content = _re.sub(r'<(script|style)[^>]*>.*?</(script|style)>', '', text_content, flags=_re.DOTALL | _re.IGNORECASE)
            text_content = _re.sub(r'<[^>]+>', ' ', text_content)
            text_content = _re.sub(r'[ \t]+', ' ', text_content)
            text_content = _re.sub(r'\n{3,}', '\n\n', text_content).strip()

        if len(text_content) > 50_000:
            text_content = text_content[:50_000] + "\n\n... [conteúdo truncado em 50.000 caracteres]"

        from urllib.parse import urlparse as _urlparse
        domain = _urlparse(url).netloc
        result = f"[Conteúdo de URL: {url}]\n\n{text_content}"

        # Salva como arquivo temporário para ser enviado como anexo
        import secrets as _sec
        fname = f"{_sec.token_hex(4)}_url_{domain[:30].replace('.', '_')}.txt"
        tmp_path = os.path.join(UPLOAD_TMP_DIR, fname)
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(result)

        return JSONResponse({"ok": True, "path": tmp_path, "name": f"url_{domain}.txt"})
    except Exception as e:
        log.exception("erro api_fetch_url")
        return JSONResponse({"error": str(e)}, status_code=500)


routes = [
    Route("/", home),
    Route("/{name:str}", pwa_file),
    Route("/api/projects", api_projects),
    Route("/api/open", api_open, methods=["POST"]),
    Route("/api/open_folder", api_open_folder, methods=["POST"]),
    Route("/api/create_folder", api_create_folder, methods=["POST"]),
    Route("/api/send", api_send, methods=["POST"]),
    Route("/api/term/run", api_term_run, methods=["POST"]),
    Route("/api/term/stop", api_term_stop, methods=["POST"]),
    Route("/api/term/clear", api_term_clear, methods=["POST"]),
    Route("/api/term/output", api_term_output, methods=["GET"]),
    Route("/api/term/history", api_term_history_get, methods=["GET"]),
    Route("/api/term/history", api_term_history_post, methods=["POST"]),
    Route("/api/project-notes", api_project_notes_get, methods=["GET"]),
    Route("/api/project-notes", api_project_notes_set, methods=["POST"]),
    Route("/api/contexts", api_contexts_get, methods=["GET"]),
    Route("/api/contexts", api_contexts_set, methods=["POST"]),
    Route("/api/contexts/delete", api_contexts_delete, methods=["POST"]),
    Route("/api/contexts/reorder", api_contexts_reorder, methods=["POST"]),
    Route("/api/upload", api_upload, methods=["POST"]),
    Route("/api/fetch_url", api_fetch_url, methods=["POST"]),
    Route("/api/transcribe", api_transcribe, methods=["POST"]),
    Route("/api/paste", api_paste, methods=["POST"]),
    Route("/api/permission", api_permission, methods=["POST"]),
    Route("/api/auto", api_auto, methods=["POST"]),
    Route("/api/plan", api_plan, methods=["POST"]),
    Route("/api/draft", api_draft, methods=["POST"]),
    Route("/api/theme", api_theme, methods=["POST"]),
    Route("/api/clear", api_clear, methods=["POST"]),
    Route("/api/close", api_close, methods=["POST"]),
    Route("/api/interrupt", api_interrupt, methods=["POST"]),
    Route("/api/usage", api_usage),
    Route("/api/usage_plan", api_usage_plan),
    Route("/api/shutdown", api_shutdown, methods=["POST"]),
    Route("/api/improve_prompt", api_improve_prompt, methods=["POST"]),
    Route("/api/ask",            api_ask,            methods=["GET", "POST"]),
    Route("/api/ask/stream",     api_ask_stream,     methods=["GET", "POST"]),
    Route("/api/restart", api_restart, methods=["POST"]),
    Route("/api/events", api_events),
    Route("/api/config", api_config_get, methods=["GET"]),
    Route("/api/config", api_config_post, methods=["POST"]),
    Route("/api/switch_model", api_switch_model, methods=["POST"]),
    Route("/api/rename", api_rename, methods=["POST"]),
    Route("/api/weburl", api_weburl_set, methods=["POST"]),
    Route("/api/groups", api_groups_set, methods=["POST"]),
    Route("/api/tag", api_tag_set, methods=["POST"]),
    Route("/api/pipeline", api_pipeline_set, methods=["POST"]),
    Route("/api/pipeline/history", api_pipeline_history, methods=["GET"]),
    Route("/api/prompt_history", api_prompt_history, methods=["GET"]),
    Route("/api/prompt_history/clear", api_prompt_history_clear, methods=["POST"]),
    Route("/api/ports", api_ports),
    Route("/api/ports/orphans", api_ports_orphans),
    Route("/api/ports/kill", api_kill_port, methods=["POST"]),
    Route("/api/ports/kill_many", api_kill_many, methods=["POST"]),
    Route("/api/ports/project", api_ports_project_set, methods=["POST"]),
    Route("/api/ports/all_projects", api_ports_all_projects),
    Route("/api/ports/cleanup", api_ports_cleanup, methods=["POST"]),
    Route("/api/ports/history", api_ports_history),
    Route("/api/ports/health", api_ports_health),
    Route("/api/ports/detect", api_ports_detect),
    Route("/api/ports/conflict_info", api_ports_conflict_info),
    Route("/proxy/{port:int}/{path:path}", api_proxy, methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]),
    Route("/proxy/{port:int}", api_proxy, methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]),
    Route("/api/file_content", api_file_content),
    Route("/api/export", api_export),
    Route("/api/download", api_download),
    Route("/api/download_path", api_download_path),
    Route("/api/download_path_zip", api_download_path_zip),
    Route("/api/open_vscode", api_open_vscode),
    Route("/api/save_state", api_save_state, methods=["POST"]),
    Route("/api/last_saved", api_last_saved, methods=["GET"]),
    Route("/api/ping", api_ping, methods=["GET"]),
    Route("/api/search_transcripts", api_search_transcripts, methods=["GET"]),
    Route("/api/sessions", api_sessions, methods=["GET"]),
    Route("/api/sessions/preview", api_sessions_preview, methods=["GET"]),
    Route("/api/sessions/open", api_sessions_open, methods=["POST"]),
    Route("/api/sessions/fork", api_sessions_fork, methods=["POST"]),
    Route("/api/sessions/delete", api_sessions_delete, methods=["POST"]),
    Route("/api/sessions/export", api_sessions_export, methods=["GET"]),
    Route("/api/agent/cancel", api_agent_cancel, methods=["POST"]),
    Mount("/assets", StaticFiles(directory=os.path.join(_HERE, "static", "assets"))),
]


_zero_tabs_skip_count = 0


def save_open_tabs():
    """Persiste a lista de abas abertas no config para restaurar apos reinicio.

    Guarda um backup (.bak) do config anterior antes de sobrescrever, e evita
    gravar uma lista de abas muito menor que a anterior (ex.: 0 abas) quando
    isso pode ser um estado transitorio de reinicio/crash em vez de um
    fechamento intencional — assim uma instabilidade passageira do servidor
    nao apaga o historico de abas sem chance de recuperacao (ver perda de
    abas em 2026-07-14, causada por sobrescrita sem backup durante um loop
    de reinicios).
    """
    global _last_saved_at, _zero_tabs_skip_count
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    bak_path = cfg_path + ".bak"
    try:
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        prev_tabs = cfg.get("open_tabs") or []
        new_tabs = [
            {"path": path, "key": key}
            for key, path in S.paths.items()
        ]
        # Estado suspeito: tinhamos abas salvas e agora ficariam zero —
        # normalmente sinal de instabilidade/reinicio no meio do processo de
        # restauracao, nao um fechamento deliberado de todas as abas. Nao
        # sobrescreve; so loga um aviso (o .bak ja garante recuperacao manual
        # de qualquer forma, mas aqui evitamos zerar de cara).
        if new_tabs:
            _zero_tabs_skip_count = 0
        if prev_tabs and not new_tabs:
            _zero_tabs_skip_count += 1
            log.warning("save_open_tabs: abas vazias suspeito, pulando (tentativa %d)", _zero_tabs_skip_count)
            if _zero_tabs_skip_count < 3:
                return
        # Backup do config anterior antes de sobrescrever, pra sempre dar
        # pra recuperar manualmente caso algo saia errado.
        if os.path.exists(cfg_path):
            try:
                shutil.copyfile(cfg_path, bak_path)
            except Exception:
                log.exception("erro ao criar backup do config")
        cfg["open_tabs"] = new_tabs
        _atomic_write_json(cfg_path, cfg)
        _last_saved_at = _dt.datetime.now().isoformat(timespec="seconds")
        log.debug(f"estado salvo: {len(S.paths)} abas")
    except Exception:
        log.exception("erro save_open_tabs")


async def restore_open_tabs():
    """Reabre automaticamente as abas que estavam abertas antes do ultimo reinicio."""
    cfg_path = os.path.join(_HERE, "claude_web_config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        entries = cfg.get("open_tabs") or []
    except Exception:
        entries = []
    async def _restore_one(entry):
        if isinstance(entry, str):
            path, session_id = entry, None
        else:
            path = entry.get("path", "")
            saved_key = entry.get("key", "")
            session_id = saved_key.split("::")[-1] if "::" in saved_key else None
        if not path:
            return
        if not os.path.isdir(path):
            log.warning("restore_open_tabs: pasta não existe mais, ignorando: %s", path)
            return
        try:
            await open_session(path, session_id=session_id)
            log.info("aba restaurada: %s", path)
        except Exception:
            log.exception("erro ao restaurar aba: %s", path)

    # Restaura todas as abas em paralelo (mais rápido que serial)
    await asyncio.gather(*[_restore_one(e) for e in entries])


from contextlib import asynccontextmanager

async def _autosave_loop():
    """Salva o estado a cada 30 segundos e faz watchdog de busy travado."""
    import asyncio
    _busy_since = {}  # key -> timestamp em que ficou busy
    BUSY_TIMEOUT = 600  # 10 minutos — se busy ficou mais que isso, provavelmente travou
    while True:
        await asyncio.sleep(30)
        try:
            save_open_tabs()
        except Exception:
            log.exception("erro no autosave")
        # Flush do log de erros em memória para disco
        try:
            if _error_log:
                _atomic_write_json(ERROR_LOG_FILE, list(_error_log))
        except Exception:
            log.exception("erro ao flush do error log")
        # Consolida entradas path::session_id que possam ter surgido em runtime
        try:
            _consolidate_ports_in_memory()
            _consolidate_port_history_in_memory()
        except Exception:
            log.exception("erro ao consolidar ports no autosave")
        # Watchdog: reseta busy de sessoes sem processo ativo ha muito tempo
        try:
            now = time.time()
            for key, is_busy in list(S.busy.items()):
                if is_busy:
                    _busy_since.setdefault(key, now)
                    if now - _busy_since[key] > BUSY_TIMEOUT and key not in S.clients:
                        log.warning("watchdog: busy travado em %s sem client — resetando", key)
                        S.busy[key] = False
                        S.current_tool.pop(key, None)
                        broadcast({"type": "busy", "busy": False, "key": key})
                        _busy_since.pop(key, None)
                else:
                    _busy_since.pop(key, None)
        except Exception:
            log.exception("erro no watchdog de busy")


async def _flush_transcripts_loop():
    """Grava transcripts pendentes a cada 2s (debounce) — agrupa varias mensagens
    numa unica escrita em disco em vez de salvar a cada evento."""
    import asyncio
    while True:
        await asyncio.sleep(2)
        try:
            flush_transcripts()
        except Exception:
            log.exception("erro no flush de transcripts")


async def _frontend_watch_loop():
    """Monitora frontend/src/ e dispara build automatico quando arquivos mudam."""
    import asyncio, subprocess
    src_dir = os.path.join(_HERE, "frontend", "src")
    static_dir = os.path.join(_HERE, "static", "assets")
    if not os.path.isdir(src_dir):
        return  # sem frontend, nada a fazer

    def latest_mtime(d):
        m = 0.0
        for root, _dirs, files in os.walk(d):
            for f in files:
                try:
                    m = max(m, os.path.getmtime(os.path.join(root, f)))
                except Exception:
                    pass
        return m

    # mtime inicial do bundle (pode ser 0 se ainda nao existe)
    last_built = latest_mtime(static_dir) if os.path.isdir(static_dir) else 0.0
    _building = False

    while True:
        await asyncio.sleep(2)
        if _building:
            continue
        try:
            src_mtime = latest_mtime(src_dir)
            if src_mtime <= last_built:
                continue
            _building = True
            log.info("frontend: mudanca detectada — iniciando build...")
            npm = "npm.cmd" if os.name == "nt" else "npm"
            proc = await asyncio.create_subprocess_exec(
                npm, "run", "build",
                cwd=os.path.join(_HERE, "frontend"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _stdout, _stderr = await proc.communicate()
            if proc.returncode == 0:
                last_built = latest_mtime(static_dir) if os.path.isdir(static_dir) else src_mtime
                log.info("frontend: build concluido com sucesso ✓")
            else:
                tail = (_stderr or _stdout or b"").decode("utf-8", errors="replace")[-600:]
                log.warning("frontend: erro no build:\n%s", tail)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("frontend: erro no watch loop")
        finally:
            _building = False


@asynccontextmanager
async def lifespan(app):
    import asyncio
    migrate_ports_to_path_keys()   # limpa entradas path::session_id acumuladas
    S.term_output = {}             # descarta buffers de terminal de sessoes anteriores
    await restore_open_tabs()
    task = asyncio.create_task(_autosave_loop())
    flush_task = asyncio.create_task(_flush_transcripts_loop())
    watch_task = asyncio.create_task(_frontend_watch_loop())
    try:
        yield
    finally:
        task.cancel()
        flush_task.cancel()
        watch_task.cancel()
        for t in (task, flush_task, watch_task):
            try:
                await t
            except asyncio.CancelledError:
                pass
        # Garante que nenhum transcript pendente se perca no shutdown
        try:
            flush_transcripts(force=True)
            save_open_tabs()
        except Exception:
            log.exception("erro no flush final")

app = Starlette(routes=routes, lifespan=lifespan)


def _maybe_build_frontend():
    """Faz build automatico do frontend se o src for mais novo que o bundle."""
    src_dir = os.path.join(_HERE, "frontend", "src")
    static_dir = os.path.join(_HERE, "static", "assets")
    if not os.path.isdir(src_dir):
        return
    def latest_mtime(d):
        m = 0.0
        for root, _dirs, files in os.walk(d):
            for f in files:
                try:
                    m = max(m, os.path.getmtime(os.path.join(root, f)))
                except Exception:
                    pass
        return m
    src_mtime = latest_mtime(src_dir)
    static_mtime = latest_mtime(static_dir) if os.path.isdir(static_dir) else 0.0
    if src_mtime <= static_mtime:
        return
    print("\n⚡ Frontend desatualizado — fazendo build automático...")
    import subprocess
    npm = "npm.cmd" if os.name == "nt" else "npm"
    result = subprocess.run(
        [npm, "run", "build"],
        cwd=os.path.join(_HERE, "frontend"),
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if result.returncode == 0:
        print("[OK] Build do frontend concluido.\n")
    else:
        tail = (result.stderr or result.stdout or "")[-600:]
        print(f"[!] Erro no build do frontend:\n{tail}\n")


def _free_port(port):
    """Mata qualquer processo (instancia antiga) que ainda segura a porta,
    evitando o erro WinError 10048 (endereco ja em uso)."""
    import socket
    # Porta livre? nada a fazer.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("0.0.0.0", port))
            return
        except OSError:
            pass
    if os.name != "nt":
        return
    my_pid = os.getpid()
    try:
        out = subprocess.run(
            ["netstat", "-ano", "-p", "TCP"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        ).stdout or ""
    except Exception:
        return
    pids = set()
    needle = f":{port}"
    for line in out.splitlines():
        parts = line.split()
        # Ex.: TCP  0.0.0.0:8765  0.0.0.0:0  LISTENING  12345
        if len(parts) >= 5 and parts[0].upper() == "TCP" \
                and parts[1].endswith(needle) and parts[3].upper() == "LISTENING":
            try:
                pid = int(parts[-1])
                if pid and pid != my_pid:
                    pids.add(pid)
            except ValueError:
                pass
    for pid in pids:
        print(f"[!] Porta {port} ocupada por instancia antiga (PID {pid}) - encerrando...")
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, check=False)
        except Exception:
            pass
    if pids:
        import time
        time.sleep(1.0)


def main():
    # Suporte a --port para rodar segunda instância de teste sem parar a principal.
    # Ex.: python claude_web.py --port 8766
    _port = PORT
    if "--port" in sys.argv:
        try:
            _port = int(sys.argv[sys.argv.index("--port") + 1])
        except (ValueError, IndexError):
            pass

    _free_port(_port)
    _maybe_build_frontend()
    lan = f"http://{LAN_IP}:{_port}/?t={TOKEN}"
    local = f"http://127.0.0.1:{_port}/?t={TOKEN}"
    ts = f"http://{TS_IP}:{_port}/?t={TOKEN}" if TS_IP else None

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
    # Modo dev: `python claude_web.py --reload` (ou env CLAUDE_WEB_RELOAD=1)
    # recarrega o servidor sozinho ao salvar o .py — sem fechar/reabrir o .bat.
    reload = ("--reload" in sys.argv) or bool(os.environ.get("CLAUDE_WEB_RELOAD"))
    if reload:
        print(" [modo dev: --reload ligado — o servidor reinicia ao salvar]\n")
        uvicorn.run("claude_web:app", host="0.0.0.0", port=_port,
                    log_level="warning", reload=True)
    else:
        uvicorn.run(app, host="0.0.0.0", port=_port, log_level="warning")


if __name__ == "__main__":
    main()
