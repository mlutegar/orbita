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
CLAUDE_MODEL = "claude-sonnet-5-5"   # fallback p/ abas antigas sem modelo gravado (o 4.5 foi aposentado em 30/11/2026)
CODEX_MODEL = ""                     # vazio = modelo padrão da conta/Codex local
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

PROJECT_FOLDERS = []   # populado por load_config() ao iniciar
SCAN_ROOTS = []        # populado por load_config(); fallback = home do usuário (pastas PERMITIDAS)
USER_SCAN_ROOTS = []   # só as raízes de busca que o usuário configurou (sem fallback)
USER_PROJECT_FOLDERS = []  # só as pastas de projeto configuradas (sem fallback)
ROOTS_PROMPTED = False # já perguntou "Onde ficam seus projetos?"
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
QUICK_CARDS = []       # P44: Quick Prompts em cards (ver cw/quickprompts.py)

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

import os  # noqa: E402  (necessário aqui: o bloco abaixo lê variáveis de ambiente)


def _env_flag(name: str, default: bool) -> bool:
    """Lê um booleano de variável de ambiente (1/true/yes/on). Vazio/ausente = default."""
    v = os.environ.get(name)
    if v is None or not v.strip():
        return default
    return v.strip().lower() in ("1", "true", "yes", "on", "sim")


# Endurecimento por ambiente (defaults = comportamento local de sempre).
ALLOW_REGISTER = _env_flag("ALLOW_REGISTER", True)              # false: só cria conta se não houver nenhum usuário
ALLOW_SIGNUP = False   # P49: "Permitir cadastro" (Administração > Usuários); desligado por padrão. Vem do config.
ALLOW_RESET_PASSWORD = _env_flag("ALLOW_RESET_PASSWORD", True)  # false: /api/auth/reset-password desativado
COOKIE_SECURE = _env_flag("COOKIE_SECURE", False)               # true: auth_sid sempre com Secure
PUBLIC_URL = os.environ.get("PUBLIC_URL", "").strip()          # instancia de servidor: URL publica (sem Tailscale)
HIDE_TOKEN = _env_flag("CLAUDE_WEB_HIDE_TOKEN", False)          # true: não imprime/grava o token no log/banner

# Token de acesso (senha na URL). Vem SOMENTE de CLAUDE_WEB_TOKEN (ambiente/.env).
# Sem a variavel, o app gera um token aleatorio no 1o startup e o guarda em
# <data dir>/claude_web_token.txt (modo 600), reusando-o nos reinicios.
# Nao existe mais token padrao no codigo.
_ENV_TOKEN = os.environ.get("CLAUDE_WEB_TOKEN", "").strip()
TOKEN = _ENV_TOKEN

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
AVOID_BG_DEFAULT = False      # P33: padrão de "Evitar tarefas em segundo plano" (Configurações)
LAZY_START = True             # P34: ao reabrir, o processo do Claude só sobe quando a aba é usada
IDLE_SUSPEND_MINUTES = 30     # P34: encerra o processo de abas ociosas após N min (0 = nunca)
SEND_DEADLINE_S = int(os.environ.get("ORBITA_SEND_DEADLINE_S") or 45)   # P10.1.45: prazo p/ a execução preparada ser enviada
NOTIFY_ON_DONE = True         # quando o Claude termina de responder e te espera

# ================ FIM DA CONFIG ================

import os
import sys
import time
import codecs
import traceback
import shutil
import re


def get_claude_cmd():
    """Retorna o caminho correto do executável claude em qualquer plataforma.

    No Windows o CLI é instalado como script npm (.cmd) e shutil.which()
    sem extensão falha em create_subprocess_exec (WinError 193).
    Antes disso usa o localizador (cw/claude_locator.py): caminho configurado,
    CLAUDE_CLI_PATH, PATH e locais conhecidos, ja resolvendo o atalho npm para o .exe.
    """
    try:
        # Brain-P1a: MESMO CLI das sessoes (cli_path do SDK, senao o embutido do SDK). Antes o gateway/Telegram
        # usavam o do PATH (no kvm8: 2.1.270) enquanto as sessoes web usavam o embutido (2.1.337).
        path, _origin = _session_cli()
        if path:
            return path
        found = claude_cli_effective()
        if found:
            return found["path"]
    except Exception:
        pass
    if sys.platform == "win32":
        return shutil.which("claude.cmd") or shutil.which("claude") or "claude"
    return shutil.which("claude") or "claude"


def get_codex_cmd():
    """Retorna o executável real do Codex, inclusive fora do PATH.

    O servidor costuma ser iniciado pelo atalho oculto do Windows, cujo PATH
    não inclui necessariamente o diretório usado pelo app do Codex. O pacote
    ``openai-codex`` instala ``codex_cli_bin`` junto do Python, então esse é o
    caminho mais estável para o backend e para a tela de autenticação.
    """
    configured = os.environ.get("CODEX_CLI_PATH", "").strip()
    if configured and os.path.isfile(configured):
        return configured

    try:
        import codex_cli_bin
        package_dir = os.path.dirname(os.path.abspath(codex_cli_bin.__file__))
        binary_name = "codex.exe" if sys.platform == "win32" else "codex"
        bundled = os.path.join(package_dir, "bin", binary_name)
        if os.path.isfile(bundled):
            return bundled
    except (ImportError, AttributeError, TypeError):
        pass

    if sys.platform == "win32":
        return shutil.which("codex.exe") or shutil.which("codex.cmd") or shutil.which("codex") or "codex"
    return shutil.which("codex") or "codex"
import hashlib
import json
import base64
import socket
import asyncio
import logging
import secrets
import tempfile
import mimetypes
import types
import subprocess
import threading
import webbrowser
import urllib.request
import urllib.error
from collections import deque
import functools

from starlette.applications import Starlette
from starlette.routing import Mount, Route
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import FileResponse, HTMLResponse, JSONResponse, Response, RedirectResponse
from starlette.staticfiles import StaticFiles
from cw.staticmime import OrbitaStaticFiles, register_types as _register_mime_types
_register_mime_types()  # P64: .mjs/.js/.wasm fixos, sem depender do registro do Windows
from starlette.datastructures import UploadFile
from sse_starlette.sse import EventSourceResponse

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

try:
    import pypdfium2 as _pdfium   # render de 1ª página de PDF (thumbnail) (#7)
    HAS_PDFIUM = True
except ImportError:
    HAS_PDFIUM = False

try:
    from PIL import Image as _PILImage, ImageOps as _PILImageOps
    HAS_PILLOW = True
    try:
        # Habilita leitura de HEIC/HEIF (fotos padrão do iPhone)
        import pillow_heif as _pillow_heif
        _pillow_heif.register_heif_opener()
        HAS_HEIF = True
    except Exception:
        HAS_HEIF = False
except ImportError:
    HAS_PILLOW = False
    HAS_HEIF = False
import uvicorn

try:
    from google.antigravity import Agent, LocalAgentConfig
    HAS_ANTIGRAVITY = True
except Exception:
    HAS_ANTIGRAVITY = False

import model_status as _mstatus
from cw.nowindow import NOWIN, install as _install_nowindow
_install_nowindow()   # P34: nenhum subprocesso (nem os do SDK) abre janela de console no Windows
import bg_tasks as _bg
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
    from openai_codex import AsyncCodex, ApprovalMode as CodexApprovalMode, Sandbox as CodexSandbox
    HAS_CODEX = True
except Exception:
    AsyncCodex = CodexApprovalMode = CodexSandbox = None
    HAS_CODEX = False

# Detecta se estamos rodando "congelado" (empacotado pelo PyInstaller).
# Quando congelado, os recursos empacotados (static/) ficam em sys._MEIPASS,
# e o .exe fica em sys.executable — enquanto os dados precisam ir para uma
# pasta gravável do usuário (Program Files / Applications são read-only).
_FROZEN = bool(getattr(sys, "frozen", False))
if _FROZEN:
    _HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    _APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    try:
        _HERE = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _HERE = os.getcwd()
    _APP_DIR = _HERE


def _default_data_dir():
    """Diretório de dados persistentes.

    - Sobrescritível por CLAUDE_WEB_DATA_DIR (usado no Docker, onde o volume é
      montado num caminho e o código fica em outro).
    - Quando congelado (instalado em Program Files / Applications, read-only),
      cai numa pasta gravável do usuário.
    - Em modo fonte (dev), continua ao lado do .py, como sempre foi.
    """
    override = os.environ.get("CLAUDE_WEB_DATA_DIR")
    if override:
        return override
    if _FROZEN:
        if os.name == "nt":
            base = os.environ.get("APPDATA") or os.path.expanduser("~")
            return os.path.join(base, "Orbita")
        if sys.platform == "darwin":
            return os.path.expanduser("~/Library/Application Support/Orbita")
        return os.path.join(
            os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"),
            "Orbita",
        )
    return _HERE


DATA_DIR = _default_data_dir()
# Log e chaves de API: no app instalado ficam em DATA_DIR (a pasta do programa
# e do instalador/desinstalador); em modo fonte/Docker continuam em _HERE.
_STATE_DIR = DATA_DIR if _FROZEN else _HERE
os.makedirs(DATA_DIR, exist_ok=True)

# App congelado SEM console (instalador Windows / .app do Mac): sys.stdout/stderr
# sao None e qualquer print() quebraria. Redireciona para um log em DATA_DIR.
if _FROZEN and (sys.stdout is None or sys.stderr is None):
    _lf = open(os.path.join(DATA_DIR, "orbita.log"), "a", encoding="utf-8",
               buffering=1)
    if sys.stdout is None:
        sys.stdout = _lf
    if sys.stderr is None:
        sys.stderr = _lf

# Carrega configurações locais antes de importar módulos que leem o ambiente.
# No modo instalado o usuário edita o .env em DATA_DIR (ex.: %APPDATA%\Orbita);
# em modo fonte o .env fica ao lado do código (_HERE). Carregamos os dois.
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(_HERE, ".env"))
    if DATA_DIR != _HERE:
        load_dotenv(os.path.join(DATA_DIR, ".env"), override=True)
except ImportError:
    pass

# ── Banco de dados (PostgreSQL + pgvector) ────────────────────────────────────
import claude_web_db as _db

# Impede que o DATABASE_URL do claudeweb VAZE para os processos filhos.
#
# O load_dotenv() acima injeta DATABASE_URL no os.environ deste processo, e
# TODO filho herda: o claude.exe do SDK, o agente, e cada terminal/comando que
# o agente abre. Projetos abertos pelo agente (que leem o próprio .env.local)
# passavam a apontar, em silêncio, para o banco claudeweb — rodando migrações e
# seeds contra o banco errado. Ver o guardrail em eng-iazan/app/scripts/ambiente.mjs.
#
# O módulo _db já capturou o valor em _db.DATABASE_URL no import (acima), e
# init_db() usa esse valor de módulo — então remover do ambiente aqui NÃO
# desliga o banco do próprio claudeweb, só corta a herança pelos filhos.
_db.DATABASE_URL = _db.DATABASE_URL or os.environ.get("DATABASE_URL", "")
os.environ.pop("DATABASE_URL", None)

# App instalado (congelado) ou ORBITA_DB=sqlite, sem DATABASE_URL: usa SQLite local
# em DATA_DIR (sem Postgres). Com DATABASE_URL definida, o Postgres tem prioridade.
if not _db.DATABASE_URL and (_FROZEN or os.environ.get("ORBITA_DB", "").lower() == "sqlite"):
    _db.SQLITE_PATH = os.path.join(DATA_DIR, "orbita.db")

# Pasta para arquivos anexados (imagens, etc.) — mantidos em disco para o Claude ler
UPLOAD_TMP_DIR = os.path.join(tempfile.gettempdir(), "claude_web_uploads")
os.makedirs(UPLOAD_TMP_DIR, exist_ok=True)

# Pasta PERSISTENTE para imagens enviadas no chat — não é podada em 24h, para que
# as fotos continuem aparecendo em conversas antigas (servida por /api/upload_view).
ATTACH_DIR = os.path.join(DATA_DIR, "claude_web_attachments")
os.makedirs(ATTACH_DIR, exist_ok=True)

MAX_UPLOAD_SIZE = 30 * 1024 * 1024  # 30 MB por arquivo (temp de upload)
# Limite p/ ANEXO virar arquivo real no projeto (configurável via config["max_attachment_mb"]).
MAX_ATTACHMENT_MB_DEFAULT = 50
ATTACHMENT_MAX_MB = MAX_ATTACHMENT_MB_DEFAULT
# Limpeza automática de anexos antigos (0 = desligado). Só apaga dentro de .orbita/attachments.
ATTACHMENT_CLEANUP_DAYS = 0
# Teto de tamanho por projeto em MB (0 = desligado): remove os mais antigos. (#8)
ATTACHMENT_MAX_PROJECT_MB = 0
# Vacuum opcional do histórico durável (0 = desligado): mantém pedido original +
# marcadores + últimos N itens. Nunca reintroduz o BUG 1. (#5)
HISTORY_MAX_ITEMS_PER_TAB = 0

# Limite do buffer de JSON do subprocess Claude (padrão SDK = 1 MB, insuficiente p/ imagens grandes)
SDK_MAX_BUFFER = 16 * 1024 * 1024  # 16 MB

_ALLOWED_UPLOAD_EXTS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic", ".heif",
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


# ── Anexos como ARQUIVOS reais no projeto da aba ────────────────────────────
# <projeto>/.orbita/attachments/<session_id>/<arquivo>. Helpers puros e testáveis
# (sem HTTP). Segurança: sanitização + containment (realpath dentro da root).

ORBITA_ATTACH_SUBDIR = os.path.join(".orbita", "attachments")
# Ignora a pasta .orbita/ inteira (Órbita pode guardar mais metadados ali). (#10)
_GITIGNORE_LINE = ".orbita/"
# Assinaturas (magic) por categoria p/ validar tipo pelo conteúdo, não só extensão.
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic", ".heif", ".svg"}


def _attachments_root(cwd, session_id):
    """Pasta de anexos desta sessão dentro do projeto (caminho absoluto)."""
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(session_id or "")) or "sessao"
    return os.path.join(cwd, ".orbita", "attachments", sid)


def _sanitize_attachment_name(name):
    """Reduz a um nome de arquivo seguro: só o basename, sem .. nem inválidos."""
    base = os.path.basename(str(name or "").replace("\\", "/"))
    base = base.replace("\x00", "")
    # Remove caracteres inválidos no Windows e controles.
    base = re.sub(r'[<>:"/\\|?*]', "_", base)
    base = re.sub(r"[\x00-\x1f]", "", base).strip().strip(".")
    if base in ("", ".", ".."):
        base = "arquivo"
    return base[:200]


def _dedup_path(directory, name):
    """Se `name` já existe em `directory`, acrescenta -1, -2… preservando extensão."""
    stem, ext = os.path.splitext(name)
    candidate = name
    i = 0
    while os.path.exists(os.path.join(directory, candidate)):
        i += 1
        candidate = f"{stem}-{i}{ext}"
    return candidate


def _is_within(root, target):
    """True se `target` (realpath) está contido em `root` (realpath)."""
    root_r = os.path.realpath(root)
    target_r = os.path.realpath(target)
    return os.path.normcase(target_r) == os.path.normcase(root_r) or \
        os.path.normcase(target_r).startswith(os.path.normcase(root_r) + os.sep)


def _sniff_type(path, ext):
    """Valida a categoria declarada pela extensão contra os bytes iniciais.
    Conservador: só rejeita incompatibilidade GROSSEIRA (ex.: .png sem assinatura
    de imagem). Tipos textuais/desconhecidos são aceitos. Retorna (ok, motivo)."""
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return True, ""
    e = (ext or "").lower()
    sigs = {
        ".png": [b"\x89PNG\r\n\x1a\n"],
        ".gif": [b"GIF87a", b"GIF89a"],
        ".jpg": [b"\xff\xd8\xff"], ".jpeg": [b"\xff\xd8\xff"],
        ".pdf": [b"%PDF"],
        ".zip": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
        ".gz":  [b"\x1f\x8b"],
    }
    # docx/xlsx/pptx são ZIP por baixo
    for office in (".docx", ".xlsx", ".pptx"):
        sigs[office] = [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"]
    expected = sigs.get(e)
    if not expected:
        return True, ""  # sem assinatura conhecida → aceita
    if any(head.startswith(s) for s in expected):
        return True, ""
    return False, f"conteúdo não corresponde à extensão {e}"


def _ensure_gitignore(cwd):
    """Garante a linha `.orbita/attachments/` no .gitignore do projeto (idempotente)."""
    gi = os.path.join(cwd, ".gitignore")
    try:
        existing = ""
        if os.path.exists(gi):
            with open(gi, "r", encoding="utf-8", errors="replace") as f:
                existing = f.read()
            lines = {ln.strip() for ln in existing.splitlines()}
            if _GITIGNORE_LINE in lines or ".orbita/" in lines:
                return
        sep = "" if (not existing or existing.endswith("\n")) else "\n"
        with open(gi, "a", encoding="utf-8") as f:
            f.write(f"{sep}# Órbita — anexos do chat\n{_GITIGNORE_LINE}\n")
    except OSError as e:
        log.warning("nao foi possivel atualizar .gitignore: %s", e)


def _human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return (f"{int(n)} {unit}" if unit == "B" else f"{n:.0f} {unit}" if n >= 100
                    else f"{n:.1f} {unit}")
        n /= 1024


def _file_hash(path, chunk=1 << 20):
    """SHA-1 do conteúdo do arquivo (para dedup por conteúdo). (#2)"""
    import hashlib
    h = hashlib.sha1()
    try:
        with open(path, "rb") as f:
            while True:
                b = f.read(chunk)
                if not b:
                    break
                h.update(b)
    except OSError:
        return None
    return h.hexdigest()


def _meta_for(cwd, dest):
    rel = os.path.relpath(dest, cwd).replace("\\", "/")
    mime = mimetypes.guess_type(dest)[0] or "application/octet-stream"
    size = os.path.getsize(dest) if os.path.exists(dest) else 0
    return {"abs": dest, "rel": rel, "name": os.path.basename(dest), "size": size, "type": mime}


def _store_attachment(cwd, session_id, tmp_path, orig_name):
    """Move/copia o temp p/ <projeto>/.orbita/attachments/<id>/<nome> com sanitização,
    dedup (por nome e por conteúdo) e containment. Retorna dict {abs, rel, name, size, type}."""
    root = _attachments_root(cwd, session_id)
    os.makedirs(root, exist_ok=True)

    # Dedup por CONTEÚDO: se um anexo idêntico já existe nesta sessão, reusa. (#2)
    new_hash = _file_hash(tmp_path)
    new_size = os.path.getsize(tmp_path) if os.path.exists(tmp_path) else -1
    if new_hash is not None:
        try:
            for existing in os.listdir(root):
                ep = os.path.join(root, existing)
                if not os.path.isfile(ep) or os.path.getsize(ep) != new_size:
                    continue
                if _file_hash(ep) == new_hash:
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                    return _meta_for(cwd, ep)
        except OSError:
            pass

    name = _dedup_path(root, _sanitize_attachment_name(orig_name))
    dest = os.path.join(root, name)
    if not _is_within(root, dest):
        raise ValueError("caminho de anexo invalido")
    import shutil as _shutil
    try:
        _shutil.move(tmp_path, dest)
    except OSError:
        _shutil.copy2(tmp_path, dest)
        try:
            os.remove(tmp_path)
        except OSError:
            pass
    return _meta_for(cwd, dest)


def _build_attachments_block(items):
    """Monta o bloco [Anexos] com caminho relativo, tipo e tamanho + instrução fixa."""
    if not items:
        return ""
    linhas = [f"- {it['rel']} ({it['type']}, {_human_size(it['size'])})" for it in items]
    return (
        "[Anexos]\n" + "\n".join(linhas) + "\n"
        "Os arquivos acima foram anexados pelo usuário e estão no disco. Leia-os quando "
        "forem relevantes. Se precisarem ficar no projeto (ex.: public/, assets/, docs/), "
        "copie para o local adequado e informe o caminho final."
    )


def _dir_size(path):
    """Soma recursiva do tamanho dos arquivos em `path` (bytes). 0 se não existir."""
    total = 0
    if not os.path.isdir(path):
        return 0
    for root, _dirs, files in os.walk(path):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return total


_CLAMSCAN = shutil.which("clamscan")


def _clamscan(path):
    """Se houver clamscan no host, escaneia `path`. Retorna o nome da ameaça se
    infectado, '' se limpo/indisponível. Best-effort, nunca levanta. (#12)"""
    if not _CLAMSCAN:
        return ""
    try:
        r = subprocess.run([_CLAMSCAN, "--no-summary", path],
                           capture_output=True, text=True, timeout=60, **NOWIN)
    except (OSError, subprocess.SubprocessError):
        return ""
    # clamscan: exit 0 = limpo, 1 = infectado, 2 = erro.
    if r.returncode == 1:
        out = (r.stdout or "").strip().splitlines()
        for ln in out:
            if ln.endswith("FOUND"):
                return ln.split(":", 1)[-1].replace("FOUND", "").strip() or "ameaça detectada"
        return "ameaça detectada"
    return ""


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


# Retenção das imagens persistentes do chat (dias) e teto de tamanho total (bytes).
ATTACH_MAX_AGE_DAYS = 90
ATTACH_MAX_TOTAL_BYTES = 500 * 1024 * 1024  # 500 MB


def prune_old_attachments():
    """Poda as imagens persistentes do chat (ATTACH_DIR): por idade e por teto de
    tamanho total (remove as mais antigas primeiro). Evita crescer o disco pra sempre."""
    try:
        entries = []
        cutoff = time.time() - ATTACH_MAX_AGE_DAYS * 24 * 3600
        for name in os.listdir(ATTACH_DIR):
            fp = os.path.join(ATTACH_DIR, name)
            try:
                if not os.path.isfile(fp):
                    continue
                st = os.stat(fp)
                if st.st_mtime < cutoff:
                    os.remove(fp)
                else:
                    entries.append((fp, st.st_mtime, st.st_size))
            except OSError:
                pass
        # Teto de tamanho total: remove as mais antigas até ficar sob o limite
        total = sum(e[2] for e in entries)
        if total > ATTACH_MAX_TOTAL_BYTES:
            for fp, _m, size in sorted(entries, key=lambda e: e[1]):
                try:
                    os.remove(fp)
                    total -= size
                except OSError:
                    pass
                if total <= ATTACH_MAX_TOTAL_BYTES:
                    break
    except OSError:
        pass


def prune_old_project_attachments():
    """Apaga anexos antigos DENTRO de <projeto>/.orbita/attachments das abas abertas.
    Desligado por padrão (ATTACHMENT_CLEANUP_DAYS=0). NUNCA toca em arquivos que o
    Claude copiou para fora dessa pasta — só varre a própria pasta de anexos."""
    days = ATTACHMENT_CLEANUP_DAYS
    cap_bytes = ATTACHMENT_MAX_PROJECT_MB * 1024 * 1024
    if (not days or days <= 0) and cap_bytes <= 0:
        return
    cutoff = time.time() - days * 24 * 3600 if days and days > 0 else None
    roots = set()
    for cwd in list(S.paths.values()):
        roots.add(os.path.join(cwd, ".orbita", "attachments"))
    for root in roots:
        if not os.path.isdir(root):
            continue
        # 1) Por idade.
        if cutoff is not None:
            for dirpath, _dirs, files in os.walk(root):
                for fn in files:
                    fp = os.path.join(dirpath, fn)
                    try:
                        if os.stat(fp).st_mtime < cutoff:
                            os.remove(fp)
                    except OSError:
                        pass
        # 2) Por teto de tamanho: remove os mais antigos até ficar sob o limite. (#8)
        if cap_bytes > 0:
            entries = []
            for dirpath, _dirs, files in os.walk(root):
                for fn in files:
                    fp = os.path.join(dirpath, fn)
                    try:
                        st = os.stat(fp)
                        entries.append((fp, st.st_mtime, st.st_size))
                    except OSError:
                        pass
            total = sum(e[2] for e in entries)
            for fp, _m, size in sorted(entries, key=lambda e: e[1]):
                if total <= cap_bytes:
                    break
                try:
                    os.remove(fp)
                    total -= size
                except OSError:
                    pass


RECENTS_FILE = os.path.join(DATA_DIR, "claude_web_recents.json")
TRANSCRIPTS_FILE = os.path.join(DATA_DIR, "claude_web_transcripts.json")
USAGE_FILE = os.path.join(DATA_DIR, "claude_web_usage.json")
PROMPT_HISTORY_FILE = os.path.join(DATA_DIR, "claude_web_prompt_history.json")
WEBURLS_FILE = os.path.join(DATA_DIR, "claude_web_weburls.json")
GROUPS_FILE  = os.path.join(DATA_DIR, "claude_web_groups.json")
TAGS_FILE    = os.path.join(DATA_DIR, "claude_web_tags.json")
PORTS_FILE   = os.path.join(DATA_DIR, "claude_web_ports.json")
PORT_HISTORY_FILE = os.path.join(DATA_DIR, "claude_web_port_history.json")
PROJECT_NOTES_FILE = os.path.join(DATA_DIR, "claude_web_project_notes.json")
BRAIN_FILE         = os.path.join(DATA_DIR, "claude_web_brain.json")  # Brain-P2: URLs privadas (ignorado pelo git)
SESSION_META_FILE = os.path.join(DATA_DIR, "claude_web_session_meta.json")
TERM_OUTPUT_FILE  = os.path.join(DATA_DIR, "claude_web_term_output.json")
TERM_HIST_FILE    = os.path.join(DATA_DIR, "claude_web_term_history.json")
# P55: Linha de Produção (pipeline) desligada. O código fica; a flag reativa (PIPELINE_ENABLED=1).
PIPELINE_ENABLED = os.environ.get("PIPELINE_ENABLED", "0").strip().lower() in ("1", "true", "yes", "on")
PIPELINE_FILE         = os.path.join(DATA_DIR, "claude_web_pipeline.json")
PIPELINE_HISTORY_FILE = os.path.join(DATA_DIR, "claude_web_pipeline_history.json")
DRAFTS_FILE           = os.path.join(DATA_DIR, "claude_web_drafts.json")
TRANSCRIPTS_ARCHIVE_FILE = os.path.join(DATA_DIR, "claude_web_transcripts_archive.json")
CONTEXTS_FILE             = os.path.join(DATA_DIR, "claude_web_contexts.json")
QUEUES_FILE               = os.path.join(DATA_DIR, "claude_web_queues.json")
# Histórico DURÁVEL (append-only, nunca truncado) — 1 arquivo JSONL por aba. (BUG 1)
HISTORY_DIR               = os.path.join(DATA_DIR, "claude_web_history")
os.makedirs(HISTORY_DIR, exist_ok=True)
MAX_RECENTS = 30
MAX_TRANSCRIPT_ITEMS = 200   # maximo de itens salvos por projeto (≈ N trocas completas)
CONTEXT_REPLAY_TURNS = 10   # pares user/assistant repassados ao Claude ao reiniciar sessao
MAX_PROMPT_HISTORY_ITEMS = 300  # maximo de prompts salvos por projeto
HELLO_ITEMS = 30             # mensagens enviadas no hello — reduzido de 100 para aliviar mobile (3G/4G)
                             # o restante é carregado sob demanda ao rolar para cima

def _hello_items(key):
    """Itens a enviar no HELLO: últimos HELLO_ITEMS do histórico DURÁVEL (JSONL).
    O começo da conversa é carregado sob demanda via /api/history (scroll pra cima).
    Fallback: S.transcripts em memória, se o JSONL ainda não existir (abas legadas)."""
    if os.path.exists(_history_path(key)):
        return _history_tail(key, HELLO_ITEMS)
    items = S.transcripts.get(key, [])
    return items[-HELLO_ITEMS:] if len(items) > HELLO_ITEMS else items


def _hello_history_meta(key):
    """Metadados do histórico p/ o hello/load: se há mais a carregar e o pedido original."""
    if os.path.exists(_history_path(key)):
        total = _history_count(key)
        first_user = _history_first_user(key)
    else:
        items = S.transcripts.get(key, [])
        total = len(items)
        first_user = next((x for x in items if x.get("type") == "user"), None)
    return {
        "history_has_more": total > HELLO_ITEMS,
        "history_total": total,
        "edits": _edits_payload(key),
        "first_user": first_user,
    }
TRANSCRIPT_ARCHIVE_DAYS = 30 # sessoes sem atividade ha N dias sao arquivadas (fora da memoria)

def load_config():
    global BACKEND, AUTO_APROVAR, NTFY_TOPIC, NTFY_SERVER
    global NOTIFY_ON_PERMISSION, NOTIFY_ON_DONE, AVOID_BG_DEFAULT, LAZY_START, IDLE_SUSPEND_MINUTES
    global PROJECT_FOLDERS, SCAN_ROOTS, QUICK_PROMPTS, PROJECT_QUICK_PROMPTS, QUICK_CARDS
    global USER_SCAN_ROOTS, USER_PROJECT_FOLDERS, ROOTS_PROMPTED
    global GEMINI_API_KEY, GEMINI_MODEL, GEMINI_PRICES
    global TOKEN, CLAUDE_MODEL, CODEX_MODEL, CONTEXT_REPLAY_TURNS
    global ATTACHMENT_MAX_MB, ATTACHMENT_CLEANUP_DAYS, ATTACHMENT_MAX_PROJECT_MB
    global HISTORY_MAX_ITEMS_PER_TAB, ALLOW_SIGNUP
    cfg_path = os.path.join(DATA_DIR, "claude_web_config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        ALLOW_SIGNUP = bool(cfg.get("allow_signup", False))
        if "backend" in cfg: BACKEND = cfg["backend"]
        if "codex_model" in cfg: CODEX_MODEL = str(cfg["codex_model"] or "")
        if "auto_aprovar" in cfg: AUTO_APROVAR = cfg["auto_aprovar"]
        if "ntfy_topic" in cfg: NTFY_TOPIC = cfg["ntfy_topic"]
        if "ntfy_server" in cfg: NTFY_SERVER = cfg["ntfy_server"]
        if "notify_on_permission" in cfg: NOTIFY_ON_PERMISSION = cfg["notify_on_permission"]
        if "notify_on_done" in cfg: NOTIFY_ON_DONE = cfg["notify_on_done"]
        if "avoid_bg_default" in cfg: AVOID_BG_DEFAULT = bool(cfg["avoid_bg_default"])
        if "lazy_start" in cfg: LAZY_START = bool(cfg["lazy_start"])
        if "idle_suspend_minutes" in cfg:
            try: IDLE_SUSPEND_MINUTES = max(0, min(1440, int(cfg["idle_suspend_minutes"])))
            except (TypeError, ValueError): pass
        if "send_deadline_seconds" in cfg:       # P10.1.45
            try: SEND_DEADLINE_S = max(10, min(600, int(cfg["send_deadline_seconds"])))
            except (TypeError, ValueError): pass
        if "project_folders" in cfg:
            # Filtra paths que existem no sistema atual (evita paths Windows em Linux e vice-versa)
            valid = [p for p in (cfg["project_folders"] or []) if os.path.isdir(p)]
            USER_PROJECT_FOLDERS = list(valid)
            PROJECT_FOLDERS = valid if valid else [_HERE]
        if "scan_roots" in cfg:
            valid = [p for p in (cfg["scan_roots"] or []) if os.path.isdir(p)]
            USER_SCAN_ROOTS = list(valid)
            SCAN_ROOTS = valid if valid else [os.path.expanduser("~")]
        ROOTS_PROMPTED = bool(cfg.get("scan_roots_prompted"))
        if "quick_prompts" in cfg: QUICK_PROMPTS = cfg["quick_prompts"]
        if "project_quick_prompts" in cfg: PROJECT_QUICK_PROMPTS = cfg["project_quick_prompts"]
        from cw import quickprompts as _qp
        if "quick_prompt_cards" in cfg:
            QUICK_CARDS = _qp.normalize_cards(cfg["quick_prompt_cards"])
        else:
            # P44: migracao unica dos prompts antigos (a lista antiga continua no arquivo, como copia)
            QUICK_CARDS = _qp.migrate(QUICK_PROMPTS, PROJECT_QUICK_PROMPTS)
            cfg["quick_prompt_cards"] = QUICK_CARDS
            try:
                _atomic_write_json(cfg_path, cfg)
            except Exception:
                pass
        if "gemini_api_key" in cfg: GEMINI_API_KEY = cfg["gemini_api_key"]
        if "gemini_model" in cfg: GEMINI_MODEL = cfg["gemini_model"]
        if "claude_model" in cfg: CLAUDE_MODEL = cfg["claude_model"]
        if "context_replay_turns" in cfg: CONTEXT_REPLAY_TURNS = int(cfg["context_replay_turns"])
        if "max_attachment_mb" in cfg: ATTACHMENT_MAX_MB = int(cfg["max_attachment_mb"] or MAX_ATTACHMENT_MB_DEFAULT)
        if "attachments_cleanup_days" in cfg: ATTACHMENT_CLEANUP_DAYS = int(cfg["attachments_cleanup_days"] or 0)
        if "attachments_max_project_mb" in cfg: ATTACHMENT_MAX_PROJECT_MB = int(cfg["attachments_max_project_mb"] or 0)
        if "history_max_items_per_tab" in cfg: HISTORY_MAX_ITEMS_PER_TAB = int(cfg["history_max_items_per_tab"] or 0)
        if GEMINI_API_KEY:
            os.environ["GEMINI_API_KEY"] = GEMINI_API_KEY
        # Token: usa o do config se existir
        if "token" in cfg and cfg["token"] and not _ENV_TOKEN:
            TOKEN = cfg["token"]
    except FileNotFoundError:
        pass
    except Exception:
        pass
    _ensure_projects_dir()
    # Garantir defaults mínimos — protege contra config parcial (ex.: só open_tabs)
    # ou ausência total de config. Cobre todos os casos de uma vez.
    if not SCAN_ROOTS:
        SCAN_ROOTS = [os.path.expanduser("~")]
    if not PROJECT_FOLDERS:
        PROJECT_FOLDERS = [_HERE]
    if not QUICK_CARDS and not os.path.exists(cfg_path):
        from cw import quickprompts as _qp      # sem arquivo de config: cards a partir dos padroes
        QUICK_CARDS = _qp.migrate(QUICK_PROMPTS, PROJECT_QUICK_PROMPTS)

def projects_dir():
    """P62: pasta de projetos que sobrevive a rebuild (volume do container). '' fora do container."""
    d = (os.environ.get("ORBITA_PROJECTS_DIR") or "").strip()
    return d if d and os.path.isdir(d) else ""


def persistent_roots():
    """Pastas que o container guarda em volume (projetos + o workspace antigo)."""
    return [r for r in (projects_dir(), os.environ.get("ORBITA_WORKSPACE_DIR", "/root/plataforma")) if r and os.path.isdir(r)]


def _ensure_projects_dir():
    """A pasta persistente é a primeira raiz: aparece na lista, é permitida e é o padrão do "Nova pasta"."""
    global SCAN_ROOTS, USER_SCAN_ROOTS
    pd = projects_dir()
    if not pd:
        return
    if not any(os.path.normcase(os.path.abspath(r)) == os.path.normcase(os.path.abspath(pd)) for r in USER_SCAN_ROOTS):
        USER_SCAN_ROOTS = [pd] + [r for r in USER_SCAN_ROOTS]
    if not any(os.path.normcase(os.path.abspath(r)) == os.path.normcase(os.path.abspath(pd)) for r in SCAN_ROOTS):
        SCAN_ROOTS = [pd] + [r for r in SCAN_ROOTS]


def ephemeral_warning(path):
    """Texto de aviso se, no container, a pasta fica fora de volume (some no rebuild); senão ''."""
    roots = persistent_roots()
    if not roots or not os.environ.get("ORBITA_PROJECTS_DIR"):
        return ""
    ap = os.path.normcase(os.path.abspath(path))
    for r in roots:
        rr = os.path.normcase(os.path.abspath(r))
        if ap == rr or ap.startswith(rr + os.sep):
            return ""
    return ("Atenção: esta pasta fica fora do volume do servidor e será apagada no próximo rebuild. "
            "Use %s para o que você quer guardar." % projects_dir())


def _atomic_write_json(path, data, indent=2):
    """Grava JSON de forma atomica: escreve em .tmp e faz os.replace().
    Evita corromper o arquivo se o processo morrer no meio da escrita."""
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class _CoalescedSaver:
    """P1.3: gravação JSON atômica FORA do event loop, fundindo pedidos seguidos (vence o retrato mais novo).

    Rascunhos, fila, histórico de prompts e uso eram gravados (open + json + fsync) dentro do handler da requisição, no
    event loop: enviar um prompt ou digitar em uma aba esperava o disco (e o antivírus). Agora o handler só tira um retrato
    barato e volta; uma thread grava. `flush()` grava o retrato pendente na hora (encerramento e testes)."""

    def __init__(self, path_fn, indent=2):
        self._path_fn, self._indent = path_fn, indent
        self._pending, self._lock, self._running = None, threading.Lock(), False
        self._mu = threading.Lock()

    def submit(self, snapshot):
        with self._mu:
            self._pending = snapshot
            if self._running:
                return                       # o worker em andamento pega o retrato mais novo ao terminar o atual
            self._running = True             # decidido sob o mesmo lock em que o worker decide sair: nada fica sem gravar
        threading.Thread(target=self._run, name="saver", daemon=True).start()

    def _take(self):
        with self._mu:
            cur, self._pending = self._pending, None
            if cur is None:
                self._running = False
            return cur

    def _run(self):
        while True:
            cur = self._take()
            if cur is None:
                return
            self._write(cur)

    def _write(self, snap):
        with self._lock:
            try:
                _atomic_write_json(self._path_fn(), snap, indent=self._indent)
            except Exception:  # noqa: BLE001
                log.exception("falha ao gravar %s", self._path_fn())

    def flush(self):
        """Grava o que estiver pendente agora e espera uma gravação em andamento terminar."""
        with self._mu:
            cur, self._pending = self._pending, None
        if cur is not None:
            self._write(cur)
        with self._lock:
            pass


_SAVERS = []


def _saver(path_fn, indent=2):
    sv = _CoalescedSaver(path_fn, indent)
    _SAVERS.append(sv)
    return sv


def _final_flush():
    """Tudo que está pendente em disco, antes de qualquer os._exit (nada se perde por gravar em thread)."""
    for fn in (lambda: flush_transcripts(force=True), lambda: save_open_tabs(sync=True), lambda: flush_savers(),
               _flush_native_windows):
        try:
            fn()
        except Exception:  # noqa: BLE001
            log.exception("gravação final falhou")


def _flush_native_windows():
    """P1.4: guarda a foto das janelas nativas (restauracao) antes de qualquer saida, inclusive os._exit."""
    from cw import appwindow
    ctl = appwindow.get_controller()
    if ctl is not None and ctl.windows_available() and not ctl._quitting:
        ctl._flush_windows()


def flush_savers():
    for sv in list(_SAVERS):
        try:
            sv.flush()
        except Exception:  # noqa: BLE001
            log.exception("flush de gravações pendentes")


def save_config(cfg):
    cfg_path = os.path.join(DATA_DIR, "claude_web_config.json")
    try:
        _atomic_write_json(cfg_path, cfg)
        load_config()
    except Exception:
        pass

load_config()

from logging.handlers import RotatingFileHandler
_log_handler = RotatingFileHandler(
    os.path.join(_STATE_DIR, "claude_web.log"),
    maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8")
_log_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logging.basicConfig(level=logging.INFO, handlers=[_log_handler])
log = logging.getLogger("claudeweb")

# Log dedicado para crashes do processo do CLI Claude (ex.: exit 3221226505).
crash_log = logging.getLogger("claudeweb.crash")
crash_log.propagate = False
try:
    _crash_h = RotatingFileHandler(
        os.path.join(DATA_DIR, "claude_web_crashes.log"),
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

TOKEN_FILE = os.path.join(DATA_DIR, "claude_web_token.txt")
if not TOKEN:
    # Sem CLAUDE_WEB_TOKEN e sem token no config: reusa o arquivo do data dir
    # ou gera um novo (aleatorio) e grava com permissao 600. Nunca vai para o log.
    try:
        with open(TOKEN_FILE, "r", encoding="utf-8") as _f:
            TOKEN = _f.read().strip()
    except Exception:
        TOKEN = ""
    if not TOKEN:
        TOKEN = secrets.token_urlsafe(24)
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            _fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(_fd, "w", encoding="utf-8") as _f:
                _f.write(TOKEN)
        except Exception:
            pass

URL_RE = re.compile(
    r'https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?(?:/[^\s"\')\]]*)?',
    re.I)


from cw import folders as _folders
from cw import pairing as _pairing
from cw import gateway_models as _gwm   # P63: apelidos e padrão do gateway
from cw import client_ip as _ci   # P54: IP real atras do tunel + regra do cookie Secure
from cw.netutils import lan_ip, tailscale_ip, build_mobile_links, is_server_instance

LAN_IP = lan_ip()
TS_IP = tailscale_ip()
PHONE_HOST = TS_IP or LAN_IP   # endereco que o celular deve usar
PHONE_URL = f"http://{PHONE_HOST}:{PORT}/?t={TOKEN}"  # link p/ abrir ao tocar no push


_IPS_CHECKED = [0.0]
_IPS_INFLIGHT = [None]
IPS_TTL_S = 20.0            # com Tailscale detectado
IPS_TTL_MISS_S = 5.0        # sem Tailscale ainda: tenta de novo logo (ele pode conectar depois do boot)
IPS_WAIT_S = 1.5            # o hello do SSE nunca espera o `tailscale ip` mais que isso


async def _refresh_ips_async():
    """P1.3: `_refresh_ips()` (subprocess `tailscale ip -4`, até 4 s por tentativa se o daemon estiver travado) rodava NO event
    loop a CADA conexão SSE: com o Tailscale doente, cada reconexão congelava o Órbita inteiro (inclusive /api/ping), e o
    navegador reconectava de novo. Agora: thread + cache curto + uma consulta por vez + prazo; no prazo, segue com os IPs antigos."""
    now = time.monotonic()
    ttl = IPS_TTL_S if TS_IP else IPS_TTL_MISS_S
    if now - _IPS_CHECKED[0] < ttl:
        return
    fut = _IPS_INFLIGHT[0]
    if fut is None or fut.done():
        fut = asyncio.ensure_future(asyncio.to_thread(_refresh_ips))
        _IPS_INFLIGHT[0] = fut
        _IPS_CHECKED[0] = now
    try:
        await asyncio.wait_for(asyncio.shield(fut), IPS_WAIT_S)
    except asyncio.TimeoutError:
        log.warning("consulta de IPs (Tailscale) demorou mais que %.1fs; seguindo com os IPs anteriores", IPS_WAIT_S)
    except Exception:
        log.exception("falha ao atualizar IPs")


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


# P10.1.12.2: o push (ntfy) faz rede síncrona com timeout de 8 s por tentativa. No pool PADRÃO de threads (compartilhado por TODAS as rotas
# do Órbita e do Brain) isso saturava o servidor quando o ntfy não respondia: 14-16 threads presas por 8-18 s e listas/relatórios/reanálise
# esperando na fila (p95 de 12-21 s medido no soak da rc30; ver docs/brain/P10_1_12_2_PERFORMANCE.md). Agora: executor PRÓPRIO e pequeno
# (nunca consome o pool compartilhado), limite de notificações pendentes e disjuntor (rede indisponível → pausa curta, sem prender threads).
_NTFY_POOL = None
_NTFY_LOCK = threading.Lock()
_NTFY_PENDING = 0
_NTFY_DOWN_UNTIL = 0.0
NTFY_WORKERS = 2
NTFY_MAX_PENDING = 20
NTFY_BREAKER_S = 60.0


def _ntfy_pool():
    global _NTFY_POOL
    with _NTFY_LOCK:
        if _NTFY_POOL is None:
            from concurrent.futures import ThreadPoolExecutor
            _NTFY_POOL = ThreadPoolExecutor(max_workers=NTFY_WORKERS, thread_name_prefix="ntfy")
        return _NTFY_POOL


async def notify(title, message, tags="bell", priority="default", click=PHONE_URL):
    """Dispara push no celular sem bloquear o resto. Tenta ate 3x com backoff, em executor dedicado (ver nota acima)."""
    global _NTFY_PENDING, _NTFY_DOWN_UNTIL
    if not NTFY_TOPIC:
        return
    if time.monotonic() < _NTFY_DOWN_UNTIL:
        log.debug("ntfy indisponivel (disjuntor aberto): notificacao descartada")
        return
    with _NTFY_LOCK:
        if _NTFY_PENDING >= NTFY_MAX_PENDING:
            log.warning("ntfy: %d notificacoes pendentes; esta foi descartada", _NTFY_PENDING)
            return
        _NTFY_PENDING += 1
    try:
        loop = asyncio.get_running_loop()
        delays = [0, 5, 15]  # tentativas: imediata, 5s, 15s
        for attempt, delay in enumerate(delays):
            if delay:
                await asyncio.sleep(delay)
            try:
                await loop.run_in_executor(_ntfy_pool(), _ntfy_sync, title, message, tags, priority, click)
                _NTFY_DOWN_UNTIL = 0.0
                return  # sucesso — para
            except Exception:
                if attempt == len(delays) - 1:
                    _NTFY_DOWN_UNTIL = time.monotonic() + NTFY_BREAKER_S
                    log.exception("erro ao enviar ntfy (todas as tentativas falharam); pausa de %.0f s", NTFY_BREAKER_S)
                else:
                    log.warning("erro ntfy tentativa %d — vai tentar novamente", attempt + 1)
    finally:
        with _NTFY_LOCK:
            _NTFY_PENDING -= 1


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
                        log.warning("Transcrições carregadas do backup (.bak) — o arquivo principal pode estar corrompido.")
                    return data
        except FileNotFoundError:
            continue
        except Exception as e:
            log.error(f"Erro ao carregar transcrições de {path}: {e}")
            continue
    log.warning("Nenhum arquivo de transcrições válido encontrado — iniciando com histórico vazio.")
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
                log.warning(f"Não foi possível criar backup de transcrições: {e}")
        _atomic_write_json(TRANSCRIPTS_FILE, out, indent=None)
    except Exception as e:
        log.error(f"Erro ao salvar transcrições: {e}")


# ── Histórico DURÁVEL por aba (append-only JSONL, nunca truncado) ────────────
# Fonte de verdade da exibição: resolve o BUG 1 (mensagens antigas somem). O
# S.transcripts em memória continua como cache quente (pode truncar), mas tudo
# que importa fica no JSONL e é paginável via /api/history.
_HISTORY_PERSIST_TYPES = ("user", "assistant", "sys", "error", "compacted")
_history_seq = {}       # key -> último seq usado
_history_seq_lock = threading.Lock()   # garante seq monotônico (#7)
_history_buffer = {}    # key -> [recs pendentes de flush] (append em lote, #1)
_history_buffer_lock = threading.Lock()
HISTORY_ARCHIVE_DIR = os.path.join(DATA_DIR, "claude_web_history_archive")


def _history_path(key):
    import hashlib
    h = hashlib.sha1(str(key).encode("utf-8")).hexdigest()
    return os.path.join(HISTORY_DIR, h + ".jsonl")


def _edit_hidden_segs(key):
    """P44: faixas de seq que pertencem a versoes NAO ativas de mensagens editadas."""
    groups = (S.session_meta.get(key) or {}).get("edits") or []
    segs = []
    for g in groups:
        for i, v in enumerate(g.get("versions") or []):
            if i != g.get("active"):
                segs.extend(v.get("segs") or [])
    return segs


def _history_iter(key, raw=False):
    """Itera os itens persistidos + os ainda bufferizados (leitura consistente).
    P44: `raw=False` esconde o conteudo de versoes inativas de mensagens editadas."""
    hidden = [] if raw else _edit_hidden_segs(key)
    for rec in _history_iter_raw(key):
        if hidden:
            sq = rec.get("seq")
            if isinstance(sq, int) and any(a <= sq <= b for a, b in hidden):
                continue
        yield rec


def _history_iter_raw(key):
    path = _history_path(key)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line)
                    except (ValueError, TypeError):
                        continue
        except OSError:
            pass
    # Itens ainda não gravados (buffer) — snapshot sob lock
    with _history_buffer_lock:
        pending = list(_history_buffer.get(key, []))
    for rec in pending:
        yield rec


def _history_last_seq_fast(key, tail_bytes=256 * 1024):
    """P1.3: o último `seq` está no FIM do JSONL (monotônico). Ler só a cauda evita reler o histórico inteiro dentro do event
    loop (0,7 s para 23 MB, medido). None = não achou na cauda (o chamador faz a varredura completa)."""
    try:
        path = _history_path(key)
        size = os.path.getsize(path)
        if size == 0:
            return 0
        with open(path, "rb") as f:
            f.seek(max(0, size - tail_bytes))
            data = f.read()
        lines = data.split(b"\n")
        if size > tail_bytes:
            lines = lines[1:]                      # primeira linha pode estar cortada
        best = None
        for ln in lines:
            ln = ln.strip()
            if not ln:
                continue
            try:
                sq = json.loads(ln.decode("utf-8", "replace")).get("seq")
            except Exception:  # noqa: BLE001
                continue
            if isinstance(sq, int) and (best is None or sq > best):
                best = sq
        return best
    except FileNotFoundError:
        return 0
    except Exception:  # noqa: BLE001
        return None


def _history_next_seq(key):
    with _history_seq_lock:
        if key not in _history_seq:
            last = _history_last_seq_fast(key)
            if last is None:                       # sem cauda utilizável: varredura completa (caminho antigo)
                last = 0
                for it in _history_iter(key, raw=True):
                    s = it.get("seq")
                    if isinstance(s, int) and s > last:
                        last = s
            _history_seq[key] = last
        _history_seq[key] += 1
        return _history_seq[key]


def _history_append(key, ev):
    """Enfileira UM item p/ gravação em lote no JSONL durável (não bloqueia o loop)."""
    rec = {k: v for k, v in ev.items() if k != "key"}
    with _history_buffer_lock:
        _history_buffer.setdefault(key, []).append(rec)
    mark_transcripts_dirty()   # o flush loop grava o buffer junto


def flush_history():
    """Grava em disco todos os itens bufferizados (1 open por aba). (#1)"""
    global _history_buffer
    with _history_buffer_lock:
        if not _history_buffer:
            return
        pending = _history_buffer
        _history_buffer = {}
    for key, recs in pending.items():
        if not recs:
            continue
        try:
            with open(_history_path(key), "a", encoding="utf-8") as f:
                for rec in recs:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if HISTORY_MAX_ITEMS_PER_TAB:
                _vacuum_history(key, HISTORY_MAX_ITEMS_PER_TAB)
        except OSError as e:
            log.warning("falha ao gravar historico duravel (%s): %s", key, e)


def _history_tail_fast(key, n):
    """P1.3: últimos `n` itens lendo só o FIM do JSONL (dobra a janela até achar n). Antes o hello/load varria e decodificava
    o arquivo INTEIRO por aba (180 ms/aba com 2,3 MB; 3,4 s com 20 abas, no event loop, a cada reconexão do SSE)."""
    path = _history_path(key)
    got = []
    try:
        size = os.path.getsize(path) if os.path.exists(path) else 0
        window = 128 * 1024
        while size:
            start = max(0, size - window)
            with open(path, "rb") as f:
                f.seek(start)
                data = f.read(size - start)
            lines = data.split(b"\n")
            if start > 0:
                lines = lines[1:]                  # primeira linha da janela pode estar cortada
            got = []
            for ln in lines:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    got.append(json.loads(ln.decode("utf-8", "replace")))
                except (ValueError, TypeError):
                    continue
            if len(got) >= n or start == 0:
                break
            window *= 4
    except OSError:
        got = []
    with _history_buffer_lock:
        pending = list(_history_buffer.get(key, []))
    return (got + pending)[-n:]


def _history_tail(key, n):
    """Últimos n itens (memória O(n) via deque, não guarda o arquivo inteiro). (#6)"""
    from collections import deque
    if n and not _edit_hidden_segs(key):
        return _history_tail_fast(key, n)
    dq = deque(maxlen=n) if n else None
    if dq is None:
        return list(_history_iter(key))
    for it in _history_iter(key):
        dq.append(it)
    return list(dq)


def _vacuum_history(key, keep_last):
    """Reescreve o JSONL mantendo SEMPRE o pedido original + todos os marcadores de
    compactação + os últimos `keep_last` itens. Controla o disco sem reintroduzir o
    BUG 1 (a 1ª mensagem nunca é descartada). (#5)"""
    items = list(_history_iter(key, raw=True))
    if len(items) <= keep_last:
        return
    first_user = next((x for x in items if x.get("type") == "user"), None)
    tail = items[-keep_last:]
    tail_seqs = {id(x) for x in tail}
    head = []
    if first_user is not None and id(first_user) not in tail_seqs:
        head.append(first_user)
    # preserva marcadores de compactação fora do tail
    for x in items[:-keep_last]:
        if x.get("type") == "compacted" and id(x) not in tail_seqs:
            head.append(x)
    kept = head + tail
    # dedupe por seq preservando ordem
    seen, out = set(), []
    for x in kept:
        s = x.get("seq")
        if s in seen:
            continue
        seen.add(s)
        out.append(x)
    tmp = _history_path(key) + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            for x in out:
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
        os.replace(tmp, _history_path(key))
    except OSError as e:
        log.warning("vacuum_history falhou (%s): %s", key, e)


def _history_archive(key):
    """Move o JSONL de uma aba arquivada p/ history_archive/ (evita órfãos). (#11)"""
    src = _history_path(key)
    if not os.path.exists(src):
        return
    try:
        os.makedirs(HISTORY_ARCHIVE_DIR, exist_ok=True)
        dst = os.path.join(HISTORY_ARCHIVE_DIR, os.path.basename(src))
        os.replace(src, dst)
    except OSError as e:
        log.warning("nao consegui arquivar historico (%s): %s", key, e)


def _history_before(key, before_seq, n):
    """Até n itens imediatamente anteriores a `before_seq` (crescente)."""
    older = [it for it in _history_iter(key)
             if isinstance(it.get("seq"), int) and it["seq"] < before_seq]
    return older[-n:] if n and len(older) > n else older


def _history_first_user(key):
    for it in _history_iter(key):
        if it.get("type") == "user":
            return it
    return None


_HISTORY_COUNT_CACHE = {}      # key -> (tamanho, mtime_ns, linhas)


def _history_count(key):
    """Itens do histórico. Sem edições ocultas, conta linhas por blocos (bytes; ~ms) com cache por (tamanho, mtime): antes
    decodificava o JSON do arquivo inteiro a cada hello. Com edições ocultas mantém a contagem exata de antes."""
    if _edit_hidden_segs(key):
        return sum(1 for _ in _history_iter(key))
    path = _history_path(key)
    n = 0
    try:
        st = os.stat(path)
        hit = _HISTORY_COUNT_CACHE.get(key)
        if hit and hit[0] == st.st_size and hit[1] == st.st_mtime_ns:
            n = hit[2]
        else:
            last = b"\n"
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(1 << 20)
                    if not chunk:
                        break
                    n += chunk.count(b"\n")
                    last = chunk[-1:]
            if last != b"\n":
                n += 1
            _HISTORY_COUNT_CACHE[key] = (st.st_size, st.st_mtime_ns, n)
    except OSError:
        n = 0
    with _history_buffer_lock:
        n += len(_history_buffer.get(key, []))
    return n


def migrate_history(transcripts, archive=None):
    """Importa os transcripts legados (ativos + arquivo) para o store durável JSONL.
    Idempotente POR ABA: pula abas que já têm JSONL (não depende de marcador global),
    então backups legados restaurados depois também são migrados. (BUG 1 / #12)
    Retorna um relatório {tabs, items, skipped_existing, failed}."""
    report = {"tabs": 0, "items": 0, "skipped_existing": 0, "failed": []}
    sources = {}
    for src in (archive or {}, transcripts or {}):
        for k, items in (src or {}).items():
            sources.setdefault(k, [])
            # mantém ordem: arquivo (mais antigo) primeiro, depois ativos
            sources[k].extend(items or [])
    for key, items in sources.items():
        if os.path.exists(_history_path(key)):
            report["skipped_existing"] += 1
            continue
        seq = 0
        wrote = 0
        try:
            with open(_history_path(key), "a", encoding="utf-8") as f:
                for it in items:
                    if it.get("type") not in _HISTORY_PERSIST_TYPES:
                        continue
                    seq += 1
                    rec = {k: v for k, v in it.items() if k != "key"}
                    rec.setdefault("ts", time.time())
                    rec.setdefault("id", secrets.token_hex(8))
                    rec["seq"] = seq
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    wrote += 1
            _history_seq[key] = seq
            if wrote:
                report["tabs"] += 1
                report["items"] += wrote
        except OSError as e:
            report["failed"].append({"key": key, "error": str(e)})
    log.info("[migrate_history] abas=%d itens=%d já-tinham=%d falhas=%d",
             report["tabs"], report["items"], report["skipped_existing"], len(report["failed"]))
    return report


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
        _atomic_write_json(SESSION_META_FILE, meta, indent=None)
    except Exception:
        pass


def load_prompt_history():
    """Carrega o historico de prompts enviados, por projeto."""
    try:
        with open(PROMPT_HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


_PROMPT_HISTORY_SAVER = _saver(lambda: PROMPT_HISTORY_FILE)


def save_prompt_history(history):
    """Persiste o historico de prompts em disco (trunca cada projeto). P1.3: gravação em thread (retrato + coalescência)."""
    try:
        out = {}
        for key, items in history.items():
            out[key] = list(items[-MAX_PROMPT_HISTORY_ITEMS:])
        _PROMPT_HISTORY_SAVER.submit(out)
    except Exception:
        pass


def load_drafts():
    """Carrega rascunhos nao enviados (sync entre dispositivos)."""
    try:
        with open(DRAFTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


_DRAFTS_SAVER = _saver(lambda: DRAFTS_FILE)


def save_drafts(drafts):
    """Persiste rascunhos em disco (P1.3: em thread, com retrato)."""
    try:
        _DRAFTS_SAVER.submit(dict(drafts))
    except Exception:
        pass


def load_queues():
    """Carrega a fila de mensagens por aba (sync entre dispositivos). (BUG 2)"""
    try:
        with open(QUEUES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


_QUEUES_SAVER = _saver(lambda: QUEUES_FILE)


def save_queues(queues):
    """P1.3: em thread, com retrato (a fila é cópia por item: editar um item depois não corrompe a gravação em curso)."""
    try:
        _QUEUES_SAVER.submit({k: [dict(i) if isinstance(i, dict) else i for i in (v or [])] for k, v in queues.items()})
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
            # Move também o JSONL durável das abas arquivadas (evita órfãos). (#11)
            for _k in to_archive:
                _history_archive(_k)
            log.info("archive_old_transcripts: %d sessoes arquivadas", len(to_archive))
        except Exception:
            log.exception("archive_old_transcripts: erro ao arquivar")
        # Remove do arquivo principal de transcripts para manter leve
        _atomic_write_json(TRANSCRIPTS_FILE, active)
    return active


def record_prompt(key, path, text, session_key=None):
    """Guarda um prompt enviado no historico do projeto (e persiste)."""
    if not text or not text.strip():
        return
    entry = {
        "text": text,
        "ts": time.time(),
        "path": path,
    }
    if session_key:
        entry["session_key"] = session_key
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


# P57 — registro de grupos apagados (gid -> epoch). Impede que um aparelho com estado antigo
# (ex.: localStorage de versões velhas) ressuscite um grupo que o usuário já apagou.
GROUPS_TOMBSTONE_TTL = 30 * 24 * 3600


def _default_groups():
    return {"groups": {}, "assign": {}, "order": [], "collapsed": [],
            "tab_order": [], "active_key": None, "deleted": {}}


def merge_groups(current, body, now=None):
    """P57 — mescla o estado de grupos enviado por um aparelho (`body`) no do servidor
    (`current`). O SERVIDOR VENCE sobre a existência dos grupos:
      - nunca cria grupo automaticamente (só o que o aparelho criou de fato);
      - grupo apagado (registro `deleted`, 30 dias) não volta, mesmo que um aparelho antigo o reenvie;
      - grupo que o servidor tem e o aparelho não mandou continua (aparelho desatualizado
        não apaga nada); só some se vier em `removed` (apagado de propósito);
      - grupo que ainda tem aba atribuída nunca é apagado.
    Vínculos, ordem das abas, recolhidos e aba ativa seguem o aparelho que enviou."""
    now = time.time() if now is None else now
    cur_groups = dict((current or {}).get("groups") or {})
    tomb = {g: t for g, t in ((current or {}).get("deleted") or {}).items()
            if isinstance(t, (int, float)) and now - t < GROUPS_TOMBSTONE_TTL}
    in_groups = body.get("groups") if isinstance(body.get("groups"), dict) else {}
    in_assign = body.get("assign") if isinstance(body.get("assign"), dict) else {}
    removed = [g for g in (body.get("removed") if isinstance(body.get("removed"), list) else [])
               if isinstance(g, str)][:500]

    groups = dict(cur_groups)
    for gid, g in in_groups.items():
        if gid in tomb or not isinstance(g, dict):
            continue
        groups[gid] = g                     # novo (criado no aparelho) ou renomeado/recolorido
    assigned = {v for v in in_assign.values() if isinstance(v, str)}
    for gid in removed:
        if gid in assigned and gid in groups:
            continue                        # ainda tem aba: nao apaga
        groups.pop(gid, None)
        tomb[gid] = now

    assign = {k: v for k, v in in_assign.items() if isinstance(k, str) and v in groups}
    order = [g for g in (body.get("order") if isinstance(body.get("order"), list) else [])
             if g in groups]
    order += [g for g in groups if g not in order]
    collapsed = [g for g in (body.get("collapsed") if isinstance(body.get("collapsed"), list) else [])
                 if g in groups]
    return {
        "groups": groups, "assign": assign, "order": order, "collapsed": collapsed,
        "tab_order": body.get("tab_order") if isinstance(body.get("tab_order"), list) else [],
        "active_key": body.get("active_key") if isinstance(body.get("active_key"), str) else None,
        "deleted": tomb,
    }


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


def assign_tab_to_group(key, group_id):
    """Vincula a aba `key` ao grupo `group_id`, persiste e transmite. Ignora grupo
    inexistente. Retorna True se gravou."""
    groups = S.groups
    if group_id not in (groups.get("groups") or {}):
        return False
    groups.setdefault("assign", {})[key] = group_id
    save_groups(groups)
    broadcast({"type": "groups", "groups": groups})
    return True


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


# ── Abas fechadas (recuperáveis) — P08 ───────────────────────────────────────
# Fechar uma aba NÃO apaga nada: guardamos aqui um snapshot (session_id do SDK,
# nome, caminho, grupo, tag, ícone, modelo, data) para reabrir com a MESMA sessão.
CLOSED_TABS_FILE = os.path.join(DATA_DIR, "claude_web_closed_tabs.json")
CLOSED_BROADCAST_N = 50


def load_closed_tabs():
    """key -> snapshot da aba fechada (persistido; sobrevive a reinício)."""
    try:
        with open(CLOSED_TABS_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def save_closed_tabs(closed):
    try:
        _atomic_write_json(CLOSED_TABS_FILE, closed)
    except Exception:
        log.exception("erro ao salvar abas fechadas")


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
        if mf == "codex" and backend_type == "codex":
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

    # Contexto global (vale para todos os projetos) + contexto base do projeto atual.
    # Cada um pode ser desligado sem apagar o texto (flag project_context_enabled, default True).
    gdata = S.project_notes.get(GLOBAL_NOTES_KEY, {})
    base_global_ctx = ""
    if gdata.get("project_context_enabled", True):
        base_global_ctx = (gdata.get("project_context") or "").strip()
    base_proj_ctx = ""
    if npath:
        pdata = S.project_notes.get(npath, {})
        if pdata.get("project_context_enabled", True):
            base_proj_ctx = (pdata.get("project_context") or "").strip()

    if not all_ctxs and not base_proj_ctx and not base_global_ctx:
        return ""
    parts = ["[CONTEXTO FIXO — lido automaticamente antes desta mensagem]"]
    if base_global_ctx:
        parts.append(f"\n### Contexto Global (todos os projetos)\n{base_global_ctx}")
    if base_proj_ctx:
        proj_name = _resolve_ctx_vars("{{nome_projeto}}", key)
        parts.append(f"\n### Contexto do Projeto ({proj_name})\n{base_proj_ctx}")
    for c in all_ctxs:
        label = c.get("name") or "Contexto"
        resolved = _resolve_ctx_vars(c["text"], key)
        parts.append(f"\n### {label}\n{resolved}")
    parts.append("\n[FIM DO CONTEXTO FIXO]")
    return "\n".join(parts)


def _fixed_context_summary(key: str) -> str:
    """Mensagem de aviso listando quais contextos fixos foram injetados nesta mensagem."""
    path = S.paths.get(key, "")
    npath = norm(path) if path else ""
    n_global  = sum(1 for c in S.contexts.get("global", [])  if c.get("enabled"))
    n_project = sum(1 for c in S.contexts.get("projects", {}).get(npath, []) if c.get("enabled"))
    n_session = sum(1 for c in S.session_contexts.get(key, []) if c.get("enabled"))
    gdata = S.project_notes.get(GLOBAL_NOTES_KEY, {})
    has_base_global = bool((gdata.get("project_context") or "").strip()) and gdata.get("project_context_enabled", True)
    pdata = S.project_notes.get(npath, {}) if npath else {}
    has_base_project = bool((pdata.get("project_context") or "").strip()) and pdata.get("project_context_enabled", True)
    total = n_global + n_project + n_session + (1 if has_base_global else 0) + (1 if has_base_project else 0)
    labels = []
    if has_base_global:  labels.append("🌐 global")
    if has_base_project: labels.append("🧠 projeto")
    if n_global:  labels.append(f"{n_global} global{'is' if n_global > 1 else ''}")
    if n_project: labels.append(f"{n_project} do projeto")
    if n_session: labels.append(f"{n_session} da sessão")
    s = "s" if total != 1 else ""
    return f"📌 {total} contexto{s} fixo{s} injetado{s} ({', '.join(labels)})."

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


LABELS_FILE = os.path.join(DATA_DIR, "claude_web_labels.json")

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


# P34 - nome de EXIBICAO do projeto, salvo por caminho (norm). A pasta no disco nunca muda.
PROJECT_NAMES_FILE = os.path.join(DATA_DIR, "claude_web_project_names.json")
PROJECT_NAME_MAX = 60


def load_project_names():
    try:
        with open(PROJECT_NAMES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {k: v for k, v in data.items() if isinstance(v, str) and v.strip()}
    except Exception:
        return {}


def save_project_names(names):
    try:
        _atomic_write_json(PROJECT_NAMES_FILE, names)
        return True
    except Exception:
        log.exception("erro ao salvar nomes de projeto")
        return False


def project_folder_name(cwd):
    """Nome REAL da pasta (o que esta no disco)."""
    return os.path.basename((cwd or "").rstrip("\\/")) or cwd


def _proj_fields(cwd):
    """Campos do projeto que viajam no evento `load` (nome de exibicao e nome real da pasta)."""
    pk = norm(cwd)
    return {"project_name": S.project_names.get(pk, ""), "folder_name": project_folder_name(cwd),
            "project_renamed": pk in S.project_names}


def project_display_name(cwd):
    """Nome de exibicao do projeto: o renomeado pelo usuario ou, sem ele, o da pasta."""
    return S.project_names.get(norm(cwd)) or project_folder_name(cwd)

def load_usage():
    """Carrega uso acumulado historico do disco."""
    try:
        with open(USAGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"total_usd": 0.0, "by_project": {}, "by_day": {}}


_USAGE_SAVER = _saver(lambda: USAGE_FILE)


def save_usage(data):
    try:
        import copy as _copy
        _USAGE_SAVER.submit(_copy.deepcopy(data))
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


def _protected_paths():
    """Pastas que o Órbita nunca lista: instalação do app (e _internal do
    PyInstaller) e o data dir. Em modo fonte o repo é um projeto legítimo."""
    out = []
    if DATA_DIR != _HERE:
        out.append(DATA_DIR)
    if _FROZEN:
        out.append(_APP_DIR)
        mei = getattr(sys, "_MEIPASS", "")
        if mei:
            out.append(mei)
    return out


def recent_projects(limit=15):
    """Recentes = SÓ projetos abertos no Órbita, do mais recente ao mais antigo."""
    prot = _protected_paths()
    out, seen = [], set()
    for p in load_recents():
        if _folders.is_never_listed(p, prot):
            continue
        k = os.path.normcase(os.path.abspath(p))
        if k in seen:
            continue
        seen.add(k)
        out.append(p)
        if len(out) >= limit:
            break
    return out


def scan_projects(show_hidden=True):
    """Subpastas das raízes de projetos configuradas (e pastas fixas explícitas),
    com selos git/node/python. As ocultas vêm marcadas (`hidden`)."""
    prot = _protected_paths()
    items, seen = [], set()
    def _add(it):
        k = os.path.normcase(os.path.abspath(it["path"]))
        if k in seen:
            return
        seen.add(k)
        items.append(it)
    for root_dir in USER_SCAN_ROOTS:
        if os.path.isdir(root_dir) and not _folders.is_never_listed(root_dir, prot):
            for it in _folders.list_subfolders(root_dir, prot, with_badges=True):
                it["root"] = root_dir
                _add(it)
    for pf in USER_PROJECT_FOLDERS:
        if os.path.isdir(pf) and not _folders.is_never_listed(pf, prot):
            _add({"name": os.path.basename(pf.rstrip("\\/")) or pf, "path": pf,
                  "hidden": False, "badges": _folders.project_badges(pf), "root": ""})
    return items


def all_folders():
    """Compatibilidade: recentes + pastas das raízes (sem nunca-listar)."""
    out, seen = [], set()
    for f in recent_projects(MAX_RECENTS) + [it["path"] for it in scan_projects()]:
        k = os.path.normcase(os.path.abspath(f))
        if k not in seen:
            seen.add(k)
            out.append(f)
    return out


WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "str_replace_editor"}


def get_tool_file_path(name, data):
    """Retorna o caminho do arquivo para ferramentas de escrita, ou None."""
    if name not in WRITE_TOOLS:
        return None
    return data.get("file_path") or data.get("path") or data.get("notebook_path") or None


# Extensões "de usuário" que valem como arquivo gerado (evita capturar .log/.tmp etc.)
_BASH_FILE_EXTS = {
    "md", "txt", "csv", "json", "pdf", "docx", "doc", "xlsx", "xls",
    "pptx", "ppt", "png", "jpg", "jpeg", "gif", "webp", "svg", "html",
    "zip", "py", "js", "ts", "jsx", "tsx", "yaml", "yml", "toml", "ini",
}


def extract_bash_written_files(cmd: str):
    """Heurística: extrai caminhos de arquivos *escritos* por um comando Bash.
    Cobre: redirecionamento (> / >>), `tee [-a] arquivo`, e flags de saída comuns
    (-o arq, --output arq, -O arq). Retorna lista de paths (relativos ou absolutos),
    sem duplicatas, só com extensões de 'usuário'."""
    import re as _re
    if not cmd:
        return []
    found = []
    seen = set()

    def _add(p):
        if not p:
            return
        p = p.strip().strip('"').strip("'")
        if not p or p.startswith("$") or p in ("/dev/null", "/dev/stdout", "/dev/stderr"):
            return
        tail = p.rsplit("/", 1)[-1]
        ext = tail.rsplit(".", 1)[-1].lower() if "." in tail else ""
        if ext not in _BASH_FILE_EXTS:
            return
        norm = p.replace("\\", "/")
        if norm not in seen:
            seen.add(norm)
            found.append(p)

    # Redirecionamento: > arquivo ou >> arquivo (ignora >&2, 2>&1, &>)
    for m in _re.finditer(r'(?<![0-9&])>>?\s*("[^"]+"|\'[^\']+\'|[^\s|&;<>]+)', cmd):
        _add(m.group(1))
    # tee [-a] arquivo...
    for m in _re.finditer(r'\btee\b\s+((?:-a\s+)?)("[^"]+"|\'[^\']+\'|[^\s|&;<>]+)', cmd):
        _add(m.group(2))
    # flags de saída: -o/-O/--output arquivo
    for m in _re.finditer(r'(?:--output[=\s]+|-[oO]\s+)("[^"]+"|\'[^\']+\'|[^\s|&;<>]+)', cmd):
        _add(m.group(1))
    return found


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
        self.providers = {}        # key -> claude | codex | antigravity
        self.codex = None          # processo compartilhado do Codex SDK
        self.codex_lock = None     # evita iniciar dois app-servers no restore paralelo
        self.codex_loop = None     # loop principal, usado pelo callback sync de aprovação
        self.codex_thread_keys = {}  # thread_id -> key da aba
        self.codex_turns = {}      # key -> AsyncTurnHandle ativo
        self.paths = {}            # key(cwd) -> caminho original da pasta
        self.busy = {}             # key(cwd) -> bool (ocupado por ABA)
        self.send_locks = {}       # key(cwd) -> asyncio.Lock (serializa run_send por aba)
        self.queue_hold = {}       # key -> {reason, since}: fila RETIDA após recuperação (P1.2)
        self.subscribers = set()   # filas asyncio para SSE
        self.pending = {}          # id -> Future (permissoes)
        self.pending_info = {}     # id -> {name, summary, key} p/ reenviar
        self.session_meta = load_session_meta()  # key -> {created_at, last_active, path, name}
        _raw_transcripts = load_transcripts()
        self.transcripts = archive_old_transcripts(_raw_transcripts, self.session_meta)
        # Migra o histórico legado para o store durável JSONL (uma vez, idempotente).
        try:
            _arch = {}
            try:
                with open(TRANSCRIPTS_ARCHIVE_FILE, "r", encoding="utf-8") as _af:
                    _arch = json.load(_af)
            except Exception:
                _arch = {}
            self.history_migration = migrate_history(self.transcripts, _arch)
        except Exception as _e:
            self.history_migration = {"error": str(_e)}
        self.prompt_history = load_prompt_history()  # key(cwd) -> lista de prompts enviados (restaurado do disco)
        self.weburls = load_weburls()         # key(cwd) -> URL do front (persistida em disco)
        self.groups = load_groups()           # grupos de abas (compartilhado entre dispositivos)
        self.tags = load_tags()               # key -> status da aba (compartilhado entre dispositivos)
        self.closed_tabs = load_closed_tabs() # key -> snapshot de aba fechada (recuperável, P08)
        self.project_ports, self.manual_port_keys = load_project_ports()  # key -> [porta, ...] ; set de chaves com porta manual
        self.port_history = load_port_history()  # key -> [portas historicas, ...]
        self.project_notes = load_project_notes()  # norm(path) -> {notes, shortcuts}
        self.contexts = load_contexts()            # {global:[...], projects:{norm(path):[...]}}
        self.session_contexts = {}                 # key -> [{id,name,text,enabled,model_filter}] (in-memory)
        self.labels = load_labels()           # key(cwd) -> nome customizado do projeto
        self.project_names = load_project_names()  # norm(path) -> nome de exibicao do projeto (P34)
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
        self.queues = load_queues()  # key -> [ {id, text, attachments, created_at, device} ] (fila sync, BUG 2)
        self.queue_versions = {}     # key -> int (detecta reorder concorrente, #13)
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

# ── Órbita P3.3: porta atômica da atualização remota ────────────────────────────────
# Toda execução (run_send*, one-shots /api/ask*) passa por `UPDATE_GATE.admit()` e libera no fim. Durante a instalação
# (gate congelado) nenhuma execução nova nasce; ver cw/remote_update.py::UpdateGate.
from cw import remote_update as _ru
UPDATE_GATE = _ru.UpdateGate()


class UpdateFrozen(Exception):
    """A atualização do Órbita está em andamento: nenhuma execução nova pode começar."""


UPDATE_FROZEN_MSG = "O Órbita está se atualizando. Sua mensagem não foi perdida: tente de novo em instantes."


def _gated_http(fn):
    """Handler HTTP que inicia execução: passa pela porta da atualização (503 durante a instalação)."""
    import functools

    @functools.wraps(fn)
    async def wrapper(request, *a, **k):
        if not UPDATE_GATE.admit():
            return JSONResponse({"error": UPDATE_FROZEN_MSG, "code": "update_in_progress", "retryable": True},
                                status_code=503, headers={"Retry-After": "30"})
        try:
            return await fn(request, *a, **k)
        finally:
            UPDATE_GATE.release()
    return wrapper


class _GatedSem:
    """Semáforo dos one-shots (/api/ask*) que também passa pela porta da atualização."""

    def __init__(self, n):
        self._s = asyncio.Semaphore(n)

    async def __aenter__(self):
        await self._s.acquire()
        if not UPDATE_GATE.admit():
            self._s.release()
            raise UpdateFrozen()
        return self

    async def __aexit__(self, *exc):
        UPDATE_GATE.release()
        self._s.release()
        return False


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
            # Subscriber nao esta consumindo — remove para evitar memory leak.
            # P1.3: e AVISA o stream a se encerrar (antes ele ficava aberto, mandando só "ping", sem receber nenhum evento:
            # a tela parecia conectada e congelava). O navegador reconecta, recebe novo hello e o replay (Last-Event-ID).
            dead.append(q)
            try:
                while True:
                    q.get_nowait()
                    break
                q.put_nowait({"type": "_drop"})
            except Exception:  # noqa: BLE001
                pass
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


_FLUSH_LOCK = threading.Lock()    # P1.3: uma gravação por vez (laço assíncrono em thread x flush síncrono do encerramento)


def flush_transcripts(force=False):
    """Grava os transcripts e session_meta em disco se houver mudanca pendente."""
    global _transcripts_dirty, _session_meta_dirty
    with _FLUSH_LOCK:
        if _transcripts_dirty or force:
            _transcripts_dirty = False
            flush_history()                 # grava o buffer do histórico durável (#1)
            save_transcripts(S.transcripts)
        if _session_meta_dirty or force:
            _session_meta_dirty = False
            save_session_meta(S.session_meta)


async def flush_transcripts_async(force=False):
    """P1.3: o flush periódico rodava NO event loop (JSON de todas as abas + fsync + cópia .bak a cada 2 s durante qualquer
    streaming: 120 ms com 5 abas, ~500 ms com 20, medido) e travava rotas, SSE e /api/ping. Agora o loop só tira um retrato
    barato (listas copiadas) e a gravação roda em thread. Falha na gravação marca como sujo de novo (nada se perde)."""
    global _transcripts_dirty, _session_meta_dirty
    do_t, do_m = (_transcripts_dirty or force), (_session_meta_dirty or force)      # force (P10.1.12.2): fim de turno grava tudo, como o flush síncrono
    if not (do_t or do_m):
        return
    _transcripts_dirty = _session_meta_dirty = False
    snap_t = {k: list(v) for k, v in S.transcripts.items()} if do_t else None
    snap_m = {k: dict(v) if isinstance(v, dict) else v for k, v in S.session_meta.items()} if do_m else None

    def _write():
        with _FLUSH_LOCK:
            if snap_t is not None:
                flush_history()
                save_transcripts(snap_t)
            if snap_m is not None:
                save_session_meta(snap_m)
    try:
        await asyncio.to_thread(_write)
    except Exception:
        if do_t:
            _transcripts_dirty = True
        if do_m:
            _session_meta_dirty = True
        raise


async def _flush_turn_end():
    """P10.1.26.1: fim de turno da escuta ociosa e do Codex gravava os históricos de TODAS as abas dentro do event loop (18 MB no
    ambiente afetado: ~0,7 s de servidor parado por turno com disco livre; >5 s nos registros loop-stall reais). Grava em thread,
    depois de avisar a tela; falha não derruba o turno (fica sujo e o laço periódico tenta de novo)."""
    try:
        await flush_transcripts_async(force=True)
    except Exception:
        log.exception("erro ao gravar o historico no fim do turno")


def emit(key, ev):
    """Guarda no historico do projeto E manda pra tela (marcando a aba)."""
    ev.setdefault("key", key)
    ev.setdefault("ts", time.time())
    ev.setdefault("id", secrets.token_hex(8))   # id estável p/ dedupe/paginação
    persist = ev.get("type") in _HISTORY_PERSIST_TYPES
    if persist and "seq" not in ev:
        ev["seq"] = _history_next_seq(key)       # ordem monotônica durável
    # Salva a primeira mensagem do usuário nos metadados da sessão
    if ev.get("type") == "user":
        meta = S.session_meta.get(key)
        if meta is not None and meta.get("first_message") is None:
            meta["first_message"] = ev.get("text", "")
            mark_session_meta_dirty()
    record(key, ev)
    broadcast(ev)
    # Persiste em disco so para tipos que valem a pena guardar (nao tool/result intermediarios)
    if persist:
        _history_append(key, ev)                 # fonte de verdade durável (nunca trunca)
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
    _LAST_USED[key] = time.time()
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
        # ID de retomada é crítico: persiste imediatamente para sobreviver a crash.
        save_session_meta(S.session_meta)
    _obrain_link_session(key, uuid)       # P10.1.33: grava o vínculo execução↔sessão assim que o Claude emite o ID (uma vez por aba/sessão)


def set_codex_thread_id(key, thread_id):
    """Persiste o thread do Codex separadamente da sessão nativa do Claude."""
    if not thread_id:
        return
    meta = S.session_meta.get(key)
    if meta is None:
        return
    if meta.get("codex_thread_id") != thread_id:
        meta["codex_thread_id"] = thread_id
        save_session_meta(S.session_meta)


def provider_for_key(key):
    """Retorna o provedor da aba; sessões antigas continuam sendo Claude."""
    provider = S.providers.get(key) or S.session_meta.get(key, {}).get("provider") or BACKEND
    return provider if provider in {"claude", "codex", "antigravity"} else "claude"


def _set_provider(key, provider):
    S.providers[key] = provider
    meta = S.session_meta.get(key)
    if meta is not None and meta.get("provider") != provider:
        meta["provider"] = provider
        mark_session_meta_dirty()


def claude_model_for_key(key):
    """Modelo do Claude escolhido para esta aba (fallback: CLAUDE_MODEL global)."""
    return (S.session_meta.get(key, {}) or {}).get("claude_model") or CLAUDE_MODEL


def set_claude_model_for_key(key, model):
    """Persiste o modelo do Claude por aba em session_meta (espelha _set_provider)."""
    model = (model or "").strip()
    if not model:
        return
    meta = S.session_meta.get(key)
    if meta is not None and meta.get("claude_model") != model:
        meta["claude_model"] = model
        mark_session_meta_dirty()


def claude_actual_model_for_key(key):
    """Modelo REAL reportado pela sessão (evento init/result do SDK).

    Fonte de verdade do que está de fato rodando — diferente do `claude_model`,
    que é apenas o *selecionado* pelo usuário. Fallback: o selecionado.
    """
    return (S.session_meta.get(key, {}) or {}).get("claude_actual_model") \
        or claude_model_for_key(key)


# ── P33: disponibilidade de modelo, tarefas em segundo plano ─────────────────
MODEL_STATUS = _mstatus.ModelStatus(os.path.join(DATA_DIR, "claude_web_model_status.json"))
BG = _bg.BgTasks()
_LAST_SENT = {}            # key -> última mensagem enviada (para reenviar após trocar de modelo)
_IDLE_LISTENERS = {}       # key -> asyncio.Task que escuta eventos fora de um turno
AVOID_BG_PROMPT = (
    "Instrução do Órbita: rode todos os comandos em PRIMEIRO PLANO e mostre a saída aqui na conversa. "
    "Não use run_in_background, '&', nohup, disown, start/Start-Process desacoplado, nem a ferramenta Monitor, "
    "a menos que o usuário peça isso explicitamente. Se um comando pode não terminar (ex.: servidor), "
    "avise o usuário em vez de deixá-lo em segundo plano.")


def avoid_bg_for_key(key):
    """Preferência efetiva: valor da aba (True/False) ou, se nunca definido, o padrão global."""
    v = (S.session_meta.get(key, {}) or {}).get("avoid_bg")
    return AVOID_BG_DEFAULT if v is None else bool(v)


TOOLS_HINT_PROMPT = (
    "Instrução do Órbita: você roda num container sem root e sem sudo; apt/apt-get não funcionam. "
    "Se faltar uma ferramenta de sistema (git, gh, ssh, curl, jq, compilador etc.), NÃO ofereça instalar com apt "
    "nem tente sudo: responda que ela precisa entrar na imagem do Órbita (P60). "
    "Pacotes do projeto sim: npm install local e pip dentro de um venv (python3 -m venv .venv).")


def _tools_hint_on():
    """P60: só no container do servidor (Dockerfile define ORBITA_TOOLS_HINT=1)."""
    return os.environ.get("ORBITA_TOOLS_HINT", "") == "1"


def _prompt_kwargs(key):
    """system_prompt da sessão. Hoje o Órbita roda com prompt vazio (SDK: --system-prompt ""),
    então só passamos instrução quando há o que dizer (evitar segundo plano; dica de ferramentas
    do container, P60) — sem mudar nada no caso normal."""
    parts = []
    if avoid_bg_for_key(key):
        parts.append(AVOID_BG_PROMPT)
    if _tools_hint_on():
        parts.append(TOOLS_HINT_PROMPT)
    return {"system_prompt": "\n\n".join(parts)} if parts else {}


def _model_display_name(model_id):
    nid = _norm_model_id(model_id)
    for m in list(_CLAUDE_MODELS_FALLBACK) + _CATALOG.discovered:
        if _norm_model_id(m["id"]) == nid:
            return m["name"]
    return model_id


def _model_unavailable_event(key, model, on_open=False):
    """Evento SSE 'model_unavailable' com nomes em português e o modelo padrão sugerido."""
    fallback = DEFAULT_TAB_MODEL_ID
    ev = {"type": "model_unavailable", "key": key, "model": model,
          "model_name": _model_display_name(model),
          "default_model": fallback, "default_name": _model_display_name(fallback),
          "on_open": on_open, "can_resend": (not on_open) and key in _LAST_SENT,
          "text": f"O modelo {_model_display_name(model)} não está disponível para a sua conta."}
    if _model_maybe_unsupported_by_cli(model):       # P10.1.30: erro acionável, reaproveita Motor Claude
        ev.update(action="claude_runtime", cli_version=_installed_cli_version(),
                  text=(f"O modelo {_model_display_name(model)} não é suportado por esta versão do Claude Code "
                        f"— atualize em Diagnóstico → Motor Claude."))
    return ev


def _model_maybe_unsupported_by_cli(model):
    """True quando a recusa do modelo provavelmente é do CLI (versão) e não da conta: id personalizado,
    modelo que o CLI instalado não lista, ou versão instalada abaixo do mínimo conhecido."""
    try:
        nid = _norm_model_id(model)
        if not nid or nid in {"opus", "sonnet", "haiku", "fable", "default"}:
            return False
        if any(_norm_model_id(c) == nid for c in _CATALOG.custom):
            return True
        chk = _rt.check_compat(_installed_cli_version(), model, _LEARNED_MIN)
        if chk["status"] in ("aviso", "incompativel"):
            return True
        disc = _CATALOG.discovered
        return bool(disc) and not any(_norm_model_id(d["id"]) == nid for d in disc)
    except Exception:
        return False


# Modelos cujo init/result já foi confirmado NESTA execução do servidor.
# Antes de confirmar, o actualModel exibido é apenas o "último conhecido"
# (persistido em disco) — relevante para sessões retomadas (--resume). (#9)
_ACTUAL_CONFIRMED = set()


def set_claude_actual_model_for_key(key, model):
    """Persiste o modelo REAL (reportado pela sessão) por aba e avisa o frontend."""
    model = (model or "").strip()
    if not model:
        return
    meta = S.session_meta.get(key)
    if meta is None:
        meta = S.session_meta.setdefault(key, {})
    _ACTUAL_CONFIRMED.add(key)
    selected = claude_model_for_key(key)
    # Telemetria de divergência selecionado≠real (#8)
    if _norm_model_id(model) != _norm_model_id(selected):
        log.info("[model] divergencia key=%s selecionado=%s real=%s", key, selected, model)
    if meta.get("claude_actual_model") != model:
        meta["claude_actual_model"] = model
        mark_session_meta_dirty()
        broadcast({"type": "tab_actual_model", "key": key, "model": model,
                   "confirmed": True})


def claude_actual_confirmed(key):
    """True se o modelo real já foi confirmado por um init/result nesta execução."""
    return key in _ACTUAL_CONFIRMED


_norm_model_id = _mstatus.norm_model_id   # P33: implementacao unica em model_status.py


def _claude_price_for(model_id):
    """Preço por MTok {input, output} do modelo (normalizado). None se desconhecido. (#2/#6)"""
    target = _norm_model_id(model_id)
    for m in _CLAUDE_MODELS_FALLBACK:
        if _norm_model_id(m["id"]) == target:
            if m.get("input_mtok") is not None and m.get("output_mtok") is not None:
                return {"input": m["input_mtok"], "output": m["output_mtok"]}
    return None


def _estimate_cost(model_id, usage):
    """Estima custo em USD a partir dos tokens do `usage` e do preço do modelo. (#2)

    `usage` pode ser dict ou objeto com input_tokens/output_tokens (+ cache).
    Retorna None se não der para estimar.
    """
    price = _claude_price_for(model_id)
    if not price or not usage:
        return None
    def _g(name):
        if isinstance(usage, dict):
            return usage.get(name) or 0
        return getattr(usage, name, 0) or 0
    inp = _g("input_tokens") + _g("cache_read_input_tokens") + _g("cache_creation_input_tokens")
    out = _g("output_tokens")
    if not inp and not out:
        return None
    return (inp * price["input"] + out * price["output"]) / 1_000_000


def _known_claude_model_ids():
    """IDs de modelos Claude conhecidos (cache do /api/models + fallback). (#3)"""
    ids = {m["id"] for m in _CLAUDE_MODELS_FALLBACK}
    cached = (_MODELS_CACHE.get("data") or {}).get("claude", {}).get("models") or []
    ids |= {m.get("id") for m in cached if m.get("id")}
    ids |= {m["id"] for m in _CATALOG.discovered} | set(_CATALOG.custom) | set(_CATALOG.aliases)   # P10.1.30
    ids |= {"opus", "sonnet", "haiku", "fable", "default"}      # aliases do CLI (abas antigas)
    return ids


def _provider_label(provider):
    return {"codex": "Codex", "antigravity": "Gemini"}.get(provider, "Claude")


def project_quick_prompts_for(cwd):
    """P44: os prompts por projeto viraram cards (escopo "projects"); mantido p/ compatibilidade."""
    return []


def proj_name(cwd):
    key = norm(cwd)
    if key in S.labels:
        return S.labels[key]
    return project_display_name(cwd)


def proj_name_for_key(key):
    """Nome de exibição de uma aba — label por aba, senão label por projeto, senão pasta."""
    cwd = S.paths.get(key, key)
    return (S.labels.get(key)
            or S.labels.get(norm(cwd))
            or project_display_name(cwd)
            or cwd)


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
                if len(item) == 4:
                    text, display_text, file_names, attachments_ag = item
                elif len(item) == 3:
                    text, display_text, file_names = item
                    attachments_ag = None
                else:
                    text, display_text, file_names, attachments_ag = (*item, None, None)
                user_emit_ag = {"type": "user", "text": text}
                if file_names:
                    user_emit_ag["file_names"] = file_names
                if attachments_ag:
                    user_emit_ag["attachments"] = attachments_ag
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
        _set_provider(key, "antigravity")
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
        _set_provider(key, "antigravity")
        broadcast({"type": "load", "key": key, "name": name, "path": cwd, **_proj_fields(cwd),
                   "backend": "antigravity", "model": GEMINI_MODEL,
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "ports": S.project_ports.get(cwd, []),
                   "items": _hello_items(key), **_hello_history_meta(key),
                   "plan": key in S.plan_tabs, "missing": key in MISSING_TABS, "missing_path": MISSING_TABS.get(key, ""),
                   "project_quick_prompts": project_quick_prompts_for(cwd),
                   "first_message": S.session_meta.get(key, {}).get("first_message"),
                   "agents": _agents_for_key(key)})
    except Exception as e:
        log.exception("erro open_session_antigravity")
        broadcast(_open_failed_event(key if 'key' in dir() else norm(cwd), cwd, e, provider="antigravity"))

async def _run_send_antigravity_impl(text, key, display_text=None, file_names=None, attachments=None):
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
            text = fixed_ctx + "\n\n" + text
            emit(key, {"type": "sys", "text": _fixed_context_summary(key)})
    queue = client_state.get("queue")
    if queue:
        await queue.put((text, display_text, file_names, attachments))
async def open_session(cwd, session_id=None, reset=False, fork_claude_id=None, lazy=False):
    try:
        if session_id is None:
            session_id = secrets.token_hex(6)
        key = f"{norm(cwd)}::{session_id}"
        await _cancel_idle_listener(key)
        BG.clear(key)       # tarefas morrem junto com o processo da sessão anterior
        # Reset explicito: cancela qualquer reinjeccao de contexto pendente.
        if reset:
            S.pending_context.pop(key, None)
        forking = bool(fork_claude_id)
        # Fork: nova aba que herda o contexto de outra sessao sem alterar a original.
        resume_id = fork_claude_id or S.session_meta.get(key, {}).get("claude_session_id")
        resumed = bool(resume_id)
        opts = ClaudeAgentOptions(cwd=cwd, **_sdk_kwargs(), permission_mode=_sdk_mode_for_state(key),
                                  can_use_tool=make_can_use_tool(key),
                                  disallowed_tools=["AskUserQuestion"],
                                  resume=resume_id, fork_session=forking,
                                  model=claude_model_for_key(key) or None, **_prompt_kwargs(key),
                                  max_buffer_size=SDK_MAX_BUFFER)
        lazy = bool(lazy) and not reset and not forking
        if lazy:
            # P34: aba restaurada fica SEM processo ate ser usada (ou virar a aba ativa).
            client = SuspendedClaude("lazy")
        else:
            client = ClaudeSDKClient(options=opts)
        try:
            if not lazy:
                await client.connect()
        except Exception as e:
            if resume_id:
                # jsonl da sessao pode ter sido apagado — tenta sem resume.
                log.warning("resume falhou (%r); abrindo sessao nova", e)
                resumed = False
                opts = ClaudeAgentOptions(cwd=cwd, **_sdk_kwargs(), permission_mode=_sdk_mode_for_state(key),
                                          can_use_tool=make_can_use_tool(key),
                                          disallowed_tools=["AskUserQuestion"],
                                          model=claude_model_for_key(key) or None, **_prompt_kwargs(key),
                                          max_buffer_size=SDK_MAX_BUFFER)
                client = ClaudeSDKClient(options=opts)
                await client.connect()
            else:
                raise
        S.clients[key] = client
        _LAST_USED[key] = time.time()
        S.paths[key] = cwd
        _set_provider(key, "claude")
        S.busy[key] = False
        if not reset:
            existing = S.transcripts.get(key)
            if not existing:
                S.transcripts[key] = [{"type": "sys", "text": "Pronto. Pode mandar sua mensagem."}]
            elif lazy and resumed:
                pass    # a nota de "sessão retomada" nao se repete a cada reinicio do app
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
        _set_provider(key, "claude")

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
        broadcast({"type": "load", "key": key, "name": name, "path": cwd, **_proj_fields(cwd),
                   "backend": "claude", "model": claude_model_for_key(key),
                   "claude_model": claude_model_for_key(key),
                   "claude_actual_model": claude_actual_model_for_key(key),
                   "claude_actual_confirmed": claude_actual_confirmed(key),
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "ports": S.project_ports.get(path_key, []),
                   "items": _hello_items(key), **_hello_history_meta(key),
                   "plan": key in S.plan_tabs, "missing": key in MISSING_TABS, "missing_path": MISSING_TABS.get(key, ""),
                   "project_quick_prompts": project_quick_prompts_for(cwd),
                   "first_message": S.session_meta.get(key, {}).get("first_message"),
                   "avoid_bg": avoid_bg_for_key(key),
                   "avoid_bg_set": S.session_meta.get(key, {}).get("avoid_bg"),
                   "suspended": isinstance(client, SuspendedClaude),
                   "agents": _agents_for_key(key)})
        # Aba antiga com modelo que não funciona mais: avisa ao abrir e oferece a troca.
        _m = claude_model_for_key(key)
        if MODEL_STATUS.is_unavailable(_m):
            broadcast(_model_unavailable_event(key, _m, on_open=True))
    except Exception as e:
        log.exception("erro open_session")
        broadcast(_open_failed_event(key if 'key' in dir() else norm(cwd), cwd, e))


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
    _EXEC.setdefault(key, {})["reconnects"] = _EXEC.setdefault(key, {}).get("reconnects", 0) + 1
    _jr("reconnect", key, reconnects=_EXEC[key]["reconnects"])
    # Encerra o client morto (best-effort).
    old = S.clients.get(key)
    if old is not None and isinstance(old, ClaudeSDKClient):
        try:
            await old.disconnect()
        except Exception:
            pass
    try:
        resume_id = S.session_meta.get(key, {}).get("claude_session_id")
        opts = ClaudeAgentOptions(cwd=cwd, **_sdk_kwargs(), permission_mode=_sdk_mode_for_state(key),
                                  can_use_tool=make_can_use_tool(key),
                                  disallowed_tools=["AskUserQuestion"],
                                  resume=resume_id,
                                  model=claude_model_for_key(key) or None, **_prompt_kwargs(key),
                                  max_buffer_size=SDK_MAX_BUFFER)
        client = ClaudeSDKClient(options=opts)
        try:
            await client.connect()
        except Exception as e:
            if resume_id:
                log.warning("resume falhou no reconnect (%r); sessao nova", e)
                opts = ClaudeAgentOptions(cwd=cwd, **_sdk_kwargs(), permission_mode=_sdk_mode_for_state(key),
                                          can_use_tool=make_can_use_tool(key),
                                          disallowed_tools=["AskUserQuestion"],
                                          model=claude_model_for_key(key) or None, **_prompt_kwargs(key),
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


def _run_state(key, msg_id, state, error=None, wait=None):
    """Órbita P1.1: muda o estado de uma execucao e avisa todas as telas (evento msg_state).
    P10.1.26: o evento leva o MOTIVO da espera (`wait`) e o erro, para a interface nunca mostrar um 'Na fila' mudo."""
    if not msg_id:
        return
    rec = RUNS.set_state(msg_id, state, error, wait)
    _exec_track_send(msg_id, state, error)
    if rec:
        broadcast({"type": "msg_state", "key": key, "msg_id": msg_id, "run_id": rec["run_id"],
                   "state": rec["state"], "wait": rec.get("wait") or "", "error": rec.get("error") or ""})


# ── P10.1.26: envio ponta a ponta sem espera silenciosa ─────────────────────────────────────────────
SEND_STAGE_TIMEOUT_S = 90          # teto de CADA etapa de preparo (retomar sessão, checar CLI): passou disso é falha acionável, não espera
SEND_ORPHAN_AFTER_S = 30           # 'received'/'queued' sem tarefa viva há mais que isto = órfão (nunca iniciou)
SEND_TASKS = {}                    # msg_id -> asyncio.Task do envio (cancelável enquanto não iniciou)
SEND_META = {}                     # msg_id -> {text, attachments}: o texto NUNCA se perde se o envio é cancelado/falha antes de iniciar
SEND_STAGE = {}                    # key -> {msg_id, stage, label, since}: etapa de preparo em curso (diagnóstico leve, sem sondar processos)


class _SendStageTimeout(Exception):
    def __init__(self, stage, label):
        super().__init__("etapa '%s' passou de %ss" % (stage, SEND_STAGE_TIMEOUT_S))
        self.stage, self.label = stage, label


async def _send_stage(key, mid, stage, label, coro):
    """Executa uma etapa de preparo registrando QUAL é (para o motivo da espera) e com teto: se travar, falha com erro claro
    e solta a trava da aba — as mensagens seguintes não ficam presas atrás de uma etapa que nunca volta."""
    SEND_STAGE[key] = {"msg_id": mid or "", "stage": stage, "label": label, "since": time.time()}
    try:
        return await asyncio.wait_for(coro, SEND_STAGE_TIMEOUT_S)
    except asyncio.TimeoutError:
        raise _SendStageTimeout(stage, label)
    finally:
        if (SEND_STAGE.get(key) or {}).get("msg_id") == (mid or ""):
            SEND_STAGE.pop(key, None)


def _wait_reason(key):
    """Por que uma mensagem desta aba está esperando (texto para a interface)."""
    st = SEND_STAGE.get(key)
    if st:
        return "Preparando a mensagem anterior (%s há %ds)." % (st["label"], int(time.time() - st["since"]))
    if S.busy.get(key):
        return "Esta aba ainda está executando a mensagem anterior; a sua segue em ordem quando ela terminar."
    return "Esperando a vez nesta aba."


def _track_send_task(task, mid, text="", attachments=None):
    if not mid:
        return task
    SEND_TASKS[mid] = task
    SEND_META[mid] = {"text": text or "", "attachments": attachments or []}

    def _done(_t, _m=mid):
        SEND_TASKS.pop(_m, None)
        rec = RUNS.get(_m)
        if rec is None or rec["state"] in ("done", "failed", "cancelled", "unknown"):
            SEND_META.pop(_m, None)
    task.add_done_callback(_done)
    return task


def _fail_prestart(key, mid, code, human, log_exc=None):
    """Falha ANTES de a execução começar: estado 'failed' com o motivo, erro visível e acionável. Nada rodou."""
    rec = RUNS.get(mid) if mid else None
    if rec is not None and rec["state"] in ("done", "failed", "cancelled", "unknown"):
        return
    _LAST_ERROR[key] = {"kind": code, "details": str(log_exc or human)[:400], "ts": time.time()}
    emit(key, {"type": "error", "text": human, "kind": code, "recoverable": True, "msg_id": mid or "",
               "next_step": "Nada foi executado. Use \"Recuperar sessão\" ou envie de novo."})
    _run_state(key, mid, "failed", code)


# ── P10.1.45: conclusão REAL — fim de turno não basta enquanto houver trabalho pendente ────────────────────
_PENDING_END = {}          # key -> candidato a desfecho (turno terminou, trabalho pendente)
_LAST_RUN = {}             # key -> run_id da última execução desta aba (sem mensagem manual depois): a continuação automática é DELA
_CUR_RUN = {}              # key -> run_id do turno em curso
_STARTED_MIDS = set()      # execuções que chegaram a começar (o resto que falha é "Falhou antes de começar")
_CLOSED_MIDS = set()       # aba fechada no meio do turno com tarefa rodando: o desfecho é "interrompido · incompleto"
_RUN_ID_RE = re.compile(r"run_[0-9a-f]{16}")


def work_pending(key) -> bool:
    """A aba ainda tem trabalho: tarefa em segundo plano, notificação sendo escutada ou desfecho adiado."""
    return bool(BG.active(key)) or key in _PENDING_END or key in _IDLE_LISTENERS


def _pending_label(key) -> str:
    act = BG.blocking(key)
    if act:
        return _bg.summarize_command(act[0].get("description") or "tarefa", 120) + (f" (+{len(act) - 1})" if len(act) > 1 else "")
    return "resposta do agente à notificação da tarefa"


def _in_loop(coro_fn):
    try:
        asyncio.get_running_loop().create_task(coro_fn())
    except RuntimeError:
        coro_fn().close()


def _exec_track_send(mid, state, error=None):
    """Mensagem de uma execução que o servidor recusou/abandonou ANTES de iniciar não pode ficar 'Iniciando' para sempre."""
    if not mid or not _RUN_ID_RE.fullmatch(str(mid)):
        return
    if state in ("running", "waiting_tool", "compacting"):
        if mid not in _STARTED_MIDS and _OB_SVC_READY():
            async def revive():                  # o executor começou mesmo: corrige um "não enviada" declarado cedo demais
                try:
                    r = await asyncio.to_thread(_OB_SVC.store.get_prompt_run, mid)
                    if r and r["state"] == "failed" and r.get("stop_reason") == "before_start":
                        await asyncio.to_thread(_OB_SVC.exec_sent, mid, mid, True)
                except Exception:
                    log.exception("P10.1.45: falha ao corrigir o estado de envio")
            _in_loop(revive)
        _STARTED_MIDS.add(mid)
    elif state in ("failed", "cancelled") and mid not in _STARTED_MIDS:
        cause = _prestart_cause(error or "")

        async def go():
            try:
                await asyncio.to_thread(_obrain_service().exec_prestart_fail, mid, cause, state == "cancelled")
            except Exception:
                log.exception("P10.1.45: falha ao registrar envio não iniciado")
        _in_loop(go)


def _prestart_cause(code, key=None) -> str:
    known = {"folder_missing": "a pasta da aba não foi encontrada (pasta não permitida ou removida)", "wake_failed": "o Claude Code não iniciou",
             "no_client": "o Claude Code não iniciou", "auth": "Claude Code sem login", "auth_error": "Claude Code sem login",
             "update_in_progress": "o Órbita estava instalando uma atualização", "stage_timeout": "erro de envio (uma etapa não respondeu)",
             "send_error": "erro de envio", "cli_not_found": "o Claude Code não iniciou", "not_allowed": "pasta não permitida"}
    if code in known:
        return known[code]
    if "auth" in code or "login" in code:
        return "Claude Code sem login"
    return f"erro de envio ({code})" if code else "causa desconhecida"


def _persist_pending(key, emit_update=False):
    """Grava no registro da execução o que ela ainda espera (sobrevive à queda do processo/Órbita)."""
    pend = _PENDING_END.get(key)
    rid = pend["rid"] if pend else _CUR_RUN.get(key)
    if not rid:
        return
    try:
        svc = _obrain_service()
        task = _pending_label(key) if (pend or BG.blocking(key)) else None
        if emit_update:
            svc.exec_mark_pending(rid, task)
        else:
            svc.store.set_pending(rid, task)
    except Exception:
        log.exception("P10.1.45: falha ao gravar o trabalho pendente")


def _obrain_exec_done(key, msg_id, end_state, st, auto=False):
    """P10.1.12: o executor terminou um turno. Se a mensagem era uma execução de prompt do Brain (msg_id = id da execução), grava o desfecho
    REAL e o relatório final (idempotente). P10.1.45: com tarefa em segundo plano/notificação pendente o desfecho é ADIADO (nunca captura
    uma mensagem seguida de atividade da mesma execução). Nunca levanta: falha aqui não pode afetar a aba nem a próxima execução."""
    try:
        is_run = bool(msg_id and _RUN_ID_RE.fullmatch(msg_id))
        pend = _PENDING_END.get(key)
        _CUR_RUN.pop(key, None)
        closed = msg_id in _CLOSED_MIDS
        if closed:
            _CLOSED_MIDS.discard(msg_id)
            end_state = "unknown"
        if not is_run and not pend and not (auto and key in _LAST_RUN) and not _OB_SVC_READY():
            return
        fin = getattr(st, "final_result", None)
        ok_final = bool(fin) and not getattr(st, "result_is_error", False)
        text = fin if fin else (getattr(st, "last_text", "") or "")
        outcome = {"done": "done", "failed": "failed", "cancelled": "cancelled"}.get(end_state, "unknown")
        # Só é relatório COMPLETO quando o executor entregou o resultado final e terminou normalmente.
        complete = bool(outcome == "done" and ok_final)
        source = "result_message" if fin else ("last_assistant_text" if text else None)
        model = None
        try:
            model = claude_actual_model_for_key(key) or claude_model_for_key(key)
        except Exception:
            pass
        svc = _obrain_service()
        cand = dict(outcome=outcome, report=text or None, source=source, complete=complete, model=model,
                    tool_count=getattr(st, "tool_count", 0), started_at=getattr(st, "started_at", None) if is_run else None,
                    stop_reason=("closed_pending" if closed else "process_died") if outcome == "unknown" else None)

        if pend and is_run and pend["rid"] != msg_id:      # outra execução/continuação começou: a anterior fica com o que tinha, incompleta
            _PENDING_END.pop(key, None)
            _in_loop(lambda old=dict(pend, complete=False): _finish_candidate(key, old))
            pend = None
        rid, supersede = (msg_id, False) if is_run else (None, False)
        if pend:
            rid, supersede = pend["rid"], pend["supersede"]
            if not is_run and not auto and outcome != "done":
                return                                      # pergunta manual que falhou/foi parada não muda a execução que espera
            if not is_run:
                cand = dict(pend, **{k: v for k, v in cand.items() if v is not None and k not in ("tool_count", "started_at", "complete")},
                            complete=complete if text else pend["complete"],
                            tool_count=pend["tool_count"] + cand["tool_count"])
        elif auto and key in _LAST_RUN:                     # a sessão continuou depois de uma captura
            rid, supersede = _LAST_RUN[key], True
        elif not rid:                                       # P10.1.33: sessão RETOMADA de uma execução interrompida
            r = svc.run_for_resumed_tab(key)
            rid = r["id"] if r else None
        if not rid:
            return
        cand.update(rid=rid, supersede=supersede)
        _LAST_RUN[key] = rid
        defer = outcome == "done" and (auto or bool(BG.blocking(key)) or bool(getattr(st, "bg_seen", False))
                                       or any(i.get("key") == key for i in S.pending_info.values()))
        if defer:
            _PENDING_END[key] = cand
            label = _pending_label(key)

            async def mark():                               # depois de o turno liberar a aba (senão o cartão ainda leria "Executando")
                await asyncio.to_thread(svc.exec_mark_pending, rid, label)
            _in_loop(mark)
            return
        _PENDING_END.pop(key, None)
        if outcome == "unknown" and BG.active(key) and not closed:
            svc.store.set_pending(rid, _pending_label(key))
        _in_loop(lambda: _finish_candidate(key, cand))
    except Exception:
        log.exception("P10.1.12: falha ao registrar o desfecho da execução (nao afeta a aba)")


async def _finish_candidate(key, cand):
    try:
        svc = _obrain_service()
        if cand.get("supersede"):
            if cand["outcome"] == "done":
                await asyncio.to_thread(lambda: svc.exec_supersede(cand["rid"], report=cand["report"], complete=cand["complete"],
                                                                   source=cand["source"] or "result_message"))
            return
        await svc.exec_finalize_async(cand["rid"], **{k: cand[k] for k in
                                                      ("outcome", "report", "source", "complete", "started_at", "model", "tool_count", "stop_reason")})
    except Exception:
        log.exception("P10.1.45: falha ao concluir a execução")


async def _resolve_pending(key, interrupted=None):
    """Fim da espera. `interrupted` (motivo): o processo morreu/a aba foi fechada com trabalho pendente → nunca 'concluído'."""
    cand = _PENDING_END.pop(key, None)
    if not cand:
        return
    if interrupted:
        _LAST_RUN.pop(key, None)
        try:
            svc = _obrain_service()
            if cand.get("supersede"):
                await asyncio.to_thread(svc.exec_mark_pending, cand["rid"], None)
                return
            await asyncio.to_thread(svc.store.set_pending, cand["rid"], cand.get("task") or _pending_label(key))
        except Exception:
            log.exception("P10.1.45: falha ao marcar a execução interrompida")
        cand = dict(cand, outcome="unknown", report=None, source=None, complete=False, stop_reason=interrupted)
    await _finish_candidate(key, cand)


def _obrain_tab_last_text(key):
    """Última resposta do assistente na aba (só para execuções anteriores ao P10.1.12, sem relatório capturado)."""
    for it in reversed(S.transcripts.get(key) or []):
        if isinstance(it, dict) and it.get("type") == "assistant" and (it.get("text") or "").strip():
            return it["text"]
    return ""


def _emit_classified_error(key, text, exc=None, msg_id=None, st=None):
    """Erro do motor Claude em portugues claro (tipo + proximo passo + detalhes tecnicos sanitizados).
    Aprende o minimo de versao do erro 400 da API. Devolve a classificacao."""
    model = claude_model_for_key(key)
    _rt.learn_from_error(text, model, _LEARNED_MIN)
    cls = _rt.classify_error(text, exc=exc, model=model)
    _LAST_ERROR[key] = {"kind": cls["kind"], "details": cls["details"], "ts": time.time()}
    emit(key, {"type": "error", "text": "%s — %s" % (cls["title"], cls["message"]),
               "kind": cls["kind"], "title": cls["title"], "next_step": cls["next_step"],
               "details": cls["details"], "recoverable": cls["recoverable"],
               "msg_id": msg_id or ""})
    if st is not None:
        st.runtime_error = cls
    return cls


def _api_error_text(msg):
    """Texto de erro de API que o CLI entrega como mensagem comum (AssistantMessage.error / ResultMessage)."""
    if isinstance(msg, AssistantMessage):
        txt = " ".join(getattr(b, "text", "") for b in msg.content)
        if getattr(msg, "error", None) or re.match(r"\s*(API Error|Prompt is too long)", txt or "", re.I)                 or "does not support this model" in (txt or ""):
            return txt or str(getattr(msg, "error", "") or "")
    elif isinstance(msg, ResultMessage) and getattr(msg, "is_error", False):
        return str(getattr(msg, "result", "") or "")
    return ""


async def _runtime_preflight(key):
    """Antes de enviar/retomar: o CLI em uso suporta o modelo da aba? Devolve a classificacao de erro
    (bloqueante) ou None. So bloqueia requisito CONFIRMADO; nao troca modelo nem mexe no historico."""
    try:
        if _RUNTIME_STATE.get("updating"):
            return {"kind": "unknown", "title": "Atualizando o Claude Code",
                    "message": "O Claude Code está sendo atualizado agora. A mensagem não foi enviada e o histórico foi preservado.",
                    "next_step": "Aguarde a atualização terminar e envie de novo.", "details": "", "recoverable": True}
        path, _origin = _session_cli()
        if not path:
            return None
        ver = await asyncio.to_thread(_cli_version, path)
        res = _rt.check_compat(ver, claude_model_for_key(key), _LEARNED_MIN)
        if res["status"] != "incompativel":
            return None
        txt = ("Claude Code %s does not support this model; version %s or newer is required." %
               (res["cli_version"], res["required"]))
        return _rt.classify_error(txt, model=res["model"])
    except Exception:
        log.exception("preflight de compatibilidade falhou (nao bloqueia)")
        return None


def _claude_handle_msg(key, msg, st):
    """Trata UMA mensagem do stream do Claude (turno normal ou ouvinte ocioso).

    `st` acumula last_text/cost/cost_estimated/model_error do turno em andamento.
    """
    _mid = getattr(st, "msg_id", None)
    RUNS.touch(key)
    _exec_note(key, type(msg).__name__)
    _apierr = _api_error_text(msg)
    if _apierr and not _mstatus.is_model_error(getattr(msg, "error", None), _apierr):
        _emit_classified_error(key, _apierr, msg_id=_mid, st=st)
        return
    if isinstance(msg, AssistantMessage):
        _atxt = " ".join(getattr(b, "text", "") for b in msg.content)
        if _mstatus.is_model_error(getattr(msg, "error", None), _atxt):
            # Modelo aposentado/indisponível: não mostra o texto cru do CLI; a aba ganha
            # um aviso em português com os botões de troca (evento model_unavailable).
            st.model_error = _mstatus.model_from_error_text(_atxt) or claude_model_for_key(key)
            return
        for block in msg.content:
            if isinstance(block, TextBlock):
                if block.text.strip():
                    st.last_text = block.text
                    st.activity = True
                    _run_state(key, _mid, "running")
                    # Carimba o modelo real que gerou esta resposta (#1)
                    emit(key, {"type": "assistant", "text": block.text,
                               "model": claude_actual_model_for_key(key)})
                    scan_url(block.text, key)
            elif isinstance(block, ToolUseBlock):
                _inp = dict(block.input or {})
                st.activity = True          # P1.1: ja houve ferramenta -> nunca reenviar sozinho
                st.tool_count = getattr(st, "tool_count", 0) + 1
                _run_state(key, _mid, "waiting_tool")
                S.current_tool[key] = block.name
                _ot = getattr(st, "open_tools", None)
                if _ot is not None and getattr(block, "id", None):
                    _ot[block.id] = block.name          # P1.3: ferramentas abertas (em paralelo) deste turno
                BG.note_tool_use(key, block)
                if block.name == "Agent":
                    # Subagente: cria bloco visual e lança em background
                    asyncio.create_task(_spawn_agent(key, _inp))
                else:
                    emit(key, {"type": "tool", "name": block.name,
                               "summary": tool_summary(block.name, _inp),
                               "file_path": get_tool_file_path(block.name, _inp),
                               "diff": compute_edit_diff(block.name, _inp)})
                    # Detecta Bash em background e notifica frontend
                    if block.name == "Bash":
                        import re as _re
                        _cmd = _inp.get("command", "") or ""
                        _is_bg = bool(_re.search(r'&\s*(?:#.*)?$', _cmd.strip())) or \
                                 any(kw in _cmd for kw in ["nohup ", "disown", " &\n", "screen -dm", "tmux new-session -d"])
                        if _is_bg:
                            emit(key, {"type": "bg_process", "cmd": _cmd[:150]})
                        # Captura arquivos escritos via shell (>, tee, -o...) para
                        # aparecerem no painel de arquivos da sessão.
                        _written = extract_bash_written_files(_cmd)
                        if _written:
                            emit(key, {"type": "files_written", "paths": _written})
                scan_url(str(block.input), key)
    elif UserMessage and isinstance(msg, UserMessage):
        for block in (getattr(msg, "content", None) or []):
            if isinstance(block, ToolResultBlock):
                # P1.3: a ferramenta TERMINOU. Antes o estado ficava em "Aguardando ferramenta" (e current_tool preenchido)
                # até o próximo texto ou o fim do turno, mesmo com o Claude já pensando/respondendo. Só volta a "running"
                # quando NENHUMA ferramenta do turno continua aberta (chamadas em paralelo).
                _ot = getattr(st, "open_tools", None)
                if _ot is not None:
                    _ot.pop(getattr(block, "tool_use_id", None), None)
                    if _ot:
                        S.current_tool[key] = list(_ot.values())[-1]
                    else:
                        S.current_tool.pop(key, None)
                        _run_state(key, getattr(st, "msg_id", None), "running")
                txt = _result_text(block.content)
                for ev in BG.note_tool_result(key, block.tool_use_id, txt):
                    broadcast(dict(ev, key=key))
                if txt.strip():
                    emit(key, {"type": "result_out", "text": txt,
                               "truncated": len(txt) > 600,
                               "is_error": bool(getattr(block, "is_error", False))})
                    scan_url(txt, key)
    elif isinstance(msg, ResultMessage):
        if getattr(msg, "is_error", False) and _mstatus.is_model_error(text=str(getattr(msg, "result", "") or "")):
            st.model_error = st.model_error or _mstatus.model_from_error_text(msg.result) or claude_model_for_key(key)
            return
        st.cost = getattr(msg, "total_cost_usd", None)
        # P10.1.12: a resposta FINAL do agente vem do metadado do executor (ResultMessage.result), não do último trecho de texto
        _fr = getattr(msg, "result", None)
        st.final_result = _fr if isinstance(_fr, str) and _fr.strip() else None
        st.result_is_error = bool(getattr(msg, "is_error", False))
        set_claude_session_id(key, getattr(msg, "session_id", None))
        # Fallback defensivo: alguns SDKs expõem o modelo também no result.
        _rm = getattr(msg, "model", None)
        if _rm:
            set_claude_actual_model_for_key(key, _rm)
        # Custo estimado quando o SDK não retorna total_cost_usd (#2)
        if not st.cost:
            _est = _estimate_cost(claude_actual_model_for_key(key),
                                  getattr(msg, "usage", None))
            if _est:
                st.cost = _est
                st.cost_estimated = True
    elif SystemMessage and isinstance(msg, SystemMessage):
        _sub = getattr(msg, "subtype", None)
        _sdata = getattr(msg, "data", None) or {}
        if _sub == "status" and str(_sdata.get("status") or "").lower() == "compacting":
            _run_state(key, _mid, "compacting")
        elif _sub == "compact_boundary":
            _run_state(key, _mid, "running")
        if _sub in ("task_started", "task_progress", "task_updated", "task_notification"):
            st.bg_seen = True
            _handle_bg_system(key, msg)
            return
        # init do CLI traz o session_id cedo (protege contra crash na 1a resposta)
        if _sub == "init":
            _data = getattr(msg, "data", None) or {}
            set_claude_session_id(key, _data.get("session_id"))
            # Fonte de verdade do modelo REAL em uso nesta aba.
            if _data.get("model"):
                set_claude_actual_model_for_key(key, _data.get("model"))
                MODEL_STATUS.mark_ok(_data.get("model"))


def _bg_state_event(key):
    """Estado atual das tarefas da aba (lista + 'Aguardando: ...') para o SSE e o load."""
    busy = bool(S.busy.get(key))
    return {"type": "bg_tasks", "key": key, "tasks": BG.public_list(key),
            "waiting": BG.waiting_label(key, busy, S.current_tool.get(key)),
            # P10.1.48: tarefas que mantêm a execução desta aba em "Aguardando" (recebem "Não esperar esta tarefa")
            "holding": [t["id"] for t in BG.blocking(key)] if key in _PENDING_END and not busy else []}


def bg_finish_notice(tab_name, t):
    """(título, texto) do aviso de fim de tarefa: nome da aba, comando resumido e resultado."""
    ok = t.get("status") == "completed" and t.get("exit_code") in (None, 0)
    # P41: aviso do sistema/bandeja sem emoji (texto: Concluída / Parada / Falhou)
    mark = "Concluída" if ok else ("Parada" if t.get("status") == "stopped" else "Falhou")
    result = "concluída" if ok else _bg.STATUS_LABEL.get(t.get("status"), str(t.get("status"))).lower()
    code = f" (código {t['exit_code']})" if t.get("exit_code") is not None else ""
    cmd = _bg.summarize_command(t.get("command") or t.get("description") or "", 80)
    return f"{mark} · {tab_name}", f"{cmd} — {result}{code}"


def _handle_bg_system(key, msg):
    for ev in BG.handle_system(key, msg):
        note = ev.pop("notify", None)
        broadcast(dict(ev, key=key))
        if ev["action"] == "start":
            emit(key, {"type": "sys", "text": f"⏳ Tarefa em segundo plano iniciada: {ev['task']['description']}",
                       "bg_event": "start", "task_id": ev["task"].get("id")})
        elif ev["action"] == "end":
            t = ev["task"]
            icon = {"completed": "✅", "failed": "❌", "stopped": "⏹️"}.get(t["status"], "ℹ️")
            code = f" (código {t['exit_code']})" if t.get("exit_code") is not None else ""
            emit(key, {"type": "sys", "text": f"{icon} Tarefa em segundo plano {_bg.STATUS_LABEL.get(t['status'], t['status']).lower()}: {t['description']}{code}",
                       "bg_event": "end", "task_id": t.get("id"), "bg_status": t.get("status"), "exit_code": t.get("exit_code")})
            if note:
                # PC: bandeja/barra de menu (sempre; só avisa se a tarefa foi longa). Celular: ntfy + aviso na aba.
                if (t.get("ended") or 0) - (t.get("started") or 0) >= BG_NOTIFY_MIN_SECONDS:
                    title, text = bg_finish_notice(proj_name_for_key(key), t)
                    try:
                        from cw import tray as _tray
                        _tray.notify(title, text)
                    except Exception:
                        log.exception("aviso da bandeja falhou")
                    if NOTIFY_ON_DONE:
                        asyncio.create_task(notify(title, text, tags="white_check_mark"))
    broadcast(_bg_state_event(key))
    if getattr(msg, "subtype", None) != "task_progress":
        _persist_pending(key, emit_update=key in _PENDING_END and not S.busy.get(key))


BG_NOTIFY_MIN_SECONDS = 10   # só notifica (bandeja/ntfy) tarefas que duraram ao menos isso
IDLE_GRACE_SECONDS = float(os.environ.get("ORBITA_WORK_GRACE_S") or 30)   # carência: espera pela reação do Claude depois que a última tarefa termina


def _new_turn_state():
    return types.SimpleNamespace(last_text="", cost=None, cost_estimated=False, model_error=None, open_tools={}, final_result=None,
                                 result_is_error=False, tool_count=0, bg_seen=False)


async def _idle_listen(key):
    """Escuta o stream do Claude FORA de um turno enquanto houver trabalho pendente.

    Depois do ResultMessage o SDK ainda entrega task_notification e, se o Claude reagir ao término,
    um turno novo inteiro (testado com o SDK 0.2.91). Sem isto essas mensagens ficariam presas
    até a próxima pergunta. Acaba sozinho quando não há mais tarefa rodando, nenhum turno aberto e a carência passou;
    só então o desfecho adiado é gravado (P10.1.45). Processo morto com trabalho pendente → interrompido.
    """
    client = S.clients.get(key)
    if not isinstance(client, ClaudeSDKClient):
        await _resolve_pending(key, interrupted="process_died" if BG.blocking(key) else None)
        return
    st = _new_turn_state()
    in_turn = False
    it = client.receive_messages().__aiter__()
    nxt, last, dead = None, time.time(), False
    try:
        while True:
            if nxt is None:
                nxt = asyncio.ensure_future(it.__anext__())
            # sem tarefa esperada e fora de turno: só a carência pela reação do Claude. P10.1.48: já concluída e restando só
            # tarefa ignorada -> segue ouvindo o fim dela (sem carência).
            quiet = not (in_turn or BG.blocking(key)) and (key in _PENDING_END or not BG.active(key))
            done, _p = await asyncio.wait({nxt}, timeout=max(0.0, min(EXEC_POLL_S, last + IDLE_GRACE_SECONDS - time.time())) if quiet else EXEC_POLL_S)
            if not done:
                if _process_alive(key) is False:
                    dead = True
                    break
                if quiet and time.time() - last >= IDLE_GRACE_SECONDS:
                    if not BG.active(key):
                        break
                    await _resolve_pending(key)          # P10.1.48: o processo da tarefa ignorada continua
                    broadcast(_bg_state_event(key))
                continue
            task, nxt = nxt, None
            try:
                msg = task.result()
            except StopAsyncIteration:
                dead = bool(BG.active(key)) or in_turn
                break
            is_sys = bool(SystemMessage) and isinstance(msg, SystemMessage)
            if not (is_sys and getattr(msg, "subtype", None) == "task_progress"):
                last = time.time()      # progresso contínuo de tarefa ignorada não adia a conclusão
            if not is_sys and not in_turn:
                in_turn = True       # o Claude começou a reagir sozinho (ex.: leu a saída)
                st = _new_turn_state()
                _exec_begin(key)
                S.busy[key] = True
                broadcast({"type": "busy", "busy": True, "key": key})
            _claude_handle_msg(key, msg, st)
            if isinstance(msg, ResultMessage):
                if in_turn:
                    in_turn = False
                    _exec_end(key, "done")
                    _obrain_exec_done(key, None, "failed" if st.result_is_error else "done", st, auto=True)
                    S.busy[key] = False
                    S.current_tool.pop(key, None)
                    broadcast({"type": "busy", "busy": False, "cost": st.cost,
                               "cost_estimated": st.cost_estimated, "key": key})
                    _record_cost(key, st.cost, completed=True, last_text=st.last_text,
                                 notify_label="Claude", estimated=st.cost_estimated)
                    await _flush_turn_end()
                broadcast(_bg_state_event(key))
        if dead:
            for ev in BG.reconcile(key, False):
                broadcast(dict(ev, key=key))
        broadcast(_bg_state_event(key))
        await _resolve_pending(key, interrupted="process_died" if dead else None)
    except asyncio.CancelledError:
        raise                        # nova mensagem/fechamento: o desfecho adiado continua com quem cancelou
    except Exception:
        log.exception("ouvinte ocioso falhou (%s)", key)
        await _resolve_pending(key, interrupted="process_died")
    finally:
        if nxt is not None and not nxt.done():
            nxt.cancel()
            await asyncio.wait({nxt})          # solta o stream antes de o próximo turno começar a lê-lo
        if in_turn:                 # cancelado/erro no meio de um turno automático
            _exec_end(key, "unknown", "ouvinte interrompido")
            S.busy[key] = False
            broadcast({"type": "busy", "busy": False, "key": key})
        if _IDLE_LISTENERS.get(key) is asyncio.current_task():
            _IDLE_LISTENERS.pop(key, None)


def _ensure_idle_listener(key):
    broadcast(_bg_state_event(key))
    if not (BG.active(key) or key in _PENDING_END):
        return
    cur = _IDLE_LISTENERS.get(key)
    if cur is not None and not cur.done():
        return
    _IDLE_LISTENERS[key] = asyncio.create_task(_idle_listen(key))


async def _cancel_idle_listener(key):
    t = _IDLE_LISTENERS.pop(key, None)
    if t is not None and not t.done():
        t.cancel()
        try:
            await t
        except (asyncio.CancelledError, Exception):
            pass


# ---------------------------------------------------------------------------
# P34 - processo do Claude Code sob demanda e suspensao de abas ociosas
# ---------------------------------------------------------------------------
_LAST_USED = {}             # key -> epoch do ultimo uso (mensagem, aba ativa, retomada)
_WAKE_LOCKS = {}            # key -> asyncio.Lock (evita subir dois processos da mesma aba)


class SuspendedClaude:
    """Marcador em S.clients: a aba continua aberta (historico, nome, sessao), mas SEM processo.
    O processo volta sozinho (resume pelo claude_session_id) na proxima mensagem ou ao abrir a aba."""
    def __init__(self, reason="idle"):
        self.reason = reason
        self.since = time.time()

    async def disconnect(self):
        return None


def _running_claude_processes() -> int:
    """Quantas abas Claude tem processo vivo agora (diagnostico/testes)."""
    return sum(1 for c in S.clients.values() if isinstance(c, ClaudeSDKClient))


def _can_suspend(key, now, minutes, holding_lock=False) -> bool:
    if minutes <= 0 or not isinstance(S.clients.get(key), ClaudeSDKClient):
        return False
    if S.busy.get(key) or work_pending(key):
        return False
    if any(i.get("key") == key for i in S.pending_info.values()):
        return False
    lock = S.send_locks.get(key)
    if lock is not None and lock.locked() and not holding_lock:
        return False
    last = _LAST_USED.get(key) or S.session_meta.get(key, {}).get("last_active") or 0
    return bool(last) and (now - last) >= minutes * 60


async def _suspend_session(key) -> bool:
    client = S.clients.get(key)
    if not isinstance(client, ClaudeSDKClient):
        return False
    try:
        await client.disconnect()
    except Exception:
        log.exception("erro ao suspender aba %s", key)
    S.clients[key] = SuspendedClaude("idle")
    broadcast({"type": "tab_suspended", "key": key, "suspended": True})
    log.info("aba ociosa suspensa (processo encerrado): %s", key)
    return True


async def _suspend_idle_once(now=None, minutes=None) -> list:
    now = time.time() if now is None else now
    minutes = IDLE_SUSPEND_MINUTES if minutes is None else minutes
    done = []
    for key in list(S.clients):
        if _can_suspend(key, now, minutes):
            lock = S.send_locks.setdefault(key, asyncio.Lock())
            async with lock:
                if _can_suspend(key, now, minutes, holding_lock=True) and await _suspend_session(key):
                    done.append(key)
    return done


def _expire_unsent_once(now=None) -> list:
    """P10.1.45: execução preparada que não virou mensagem dentro do prazo → "Falhou antes de começar" com a causa conhecida."""
    if not _OB_SVC_READY():
        return []

    def received(rid):
        return (RUNS.get(rid) or {}).get("state")

    def cause(run):
        tk = run.get("tab_key")
        if not tk:
            return "a aba não abriu (o aparelho que disparou não terminou a abertura)"
        if tk not in S.paths:
            return "a aba foi fechada antes do envio"
        if not _claude_cli_available():
            return "o Claude Code não iniciou"
        kind = (_LAST_ERROR.get(tk) or {}).get("kind")
        return _prestart_cause(kind) if kind else ""
    return _OB_SVC.expire_unsent(SEND_DEADLINE_S, received=received, cause=cause, now=now)


async def _send_deadline_loop():
    while True:
        await asyncio.sleep(5)
        try:
            await asyncio.to_thread(_expire_unsent_once)
        except Exception:
            log.exception("erro no prazo de envio")


async def _idle_suspend_loop():
    while True:
        await asyncio.sleep(60)
        try:
            await _suspend_idle_once()
        except Exception:
            log.exception("erro na suspensao de abas ociosas")


async def _wake_session(key):
    """Sobe o processo de uma aba suspensa (resume pela sessao). Devolve o client ou None."""
    if _refresh_missing(key):
        return None          # P62: pasta sumiu; não sobe processo num cwd que não existe
    lock = _WAKE_LOCKS.setdefault(key, asyncio.Lock())
    async with lock:
        cur = S.clients.get(key)
        if not isinstance(cur, SuspendedClaude):
            return cur
        broadcast({"type": "tab_suspended", "key": key, "suspended": False, "starting": True})
        client = await _reconnect_client(key)
        _LAST_USED[key] = time.time()
        broadcast({"type": "tab_suspended", "key": key, "suspended": False})
        return client


async def api_tab_activate(request):
    """Aba virou a ativa no app: acorda o processo se estiver suspenso e marca como em uso."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if key not in S.clients:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    woke = False
    if isinstance(S.clients.get(key), SuspendedClaude):
        woke = (await _wake_session(key)) is not None
    _LAST_USED[key] = time.time()
    return JSONResponse({"ok": True, "woke": woke, "suspended": isinstance(S.clients.get(key), SuspendedClaude)})


async def _run_send_impl(text, key, display_text=None, file_names=None, attachments=None, resend=False, extra_emit=None):
    mid = (extra_emit or {}).get("msg_id") or None
    try:
        if _refresh_missing(key):
            emit(key, {"type": "error", "text": "A pasta desta aba não foi encontrada (%s). Use \"Reapontar\" ou \"Tentar de novo\" no aviso da aba." % MISSING_TABS.get(key, "")})
            _run_state(key, mid, "failed", "folder_missing")
            return
        lock = S.send_locks.setdefault(key, asyncio.Lock())
        if lock.locked() and mid:
            _run_state(key, mid, "queued", wait=_wait_reason(key))     # P10.1.26: a espera sempre diz o motivo
        async with lock:
            await _send_stage(key, mid, "idle_listener", "encerrando a escuta anterior", _cancel_idle_listener(key))
            await _run_send_locked(text, key, display_text=display_text,
                                   file_names=file_names, attachments=attachments, resend=resend,
                                   extra_emit=extra_emit)
    except asyncio.CancelledError:
        # cancelada pelo usuário enquanto ainda esperava/preparava (nunca depois de iniciar: aí vale o "Parar")
        rec = RUNS.get(mid) if mid else None
        if rec is not None and rec["state"] in ("received", "queued"):
            _run_state(key, mid, "cancelled", "cancelled_before_start")
        raise
    except _SendStageTimeout as e:
        log.warning("envio travou na etapa %s (%s)", e.stage, key)
        _fail_prestart(key, mid, "stage_timeout",
                       "O envio não saiu: a etapa \"%s\" não respondeu em %d s. Sua mensagem NÃO foi enviada e nada foi executado." % (e.label, SEND_STAGE_TIMEOUT_S), e)
    except Exception as e:
        # Qualquer falha ANTES de iniciar não pode deixar a mensagem presa em "Na fila"/"Recebido" para sempre.
        log.exception("erro run_send (preparo)")
        _fail_prestart(key, mid, "send_error",
                       "Não consegui iniciar o envio (%s). Sua mensagem NÃO foi executada; nada foi reenviado sozinho." % (str(e)[:160] or type(e).__name__), e)


def _update_frozen_reject(key, extra_emit=None):
    """Execução recusada porque o Órbita está instalando uma atualização: a mensagem NÃO é perdida nem reexecutada sozinha."""
    emit(key, {"type": "error", "text": UPDATE_FROZEN_MSG, "recoverable": True,
               "msg_id": (extra_emit or {}).get("msg_id") or ""})
    _run_state(key, (extra_emit or {}).get("msg_id"), "failed", "update_in_progress")


async def run_send(text, key, display_text=None, file_names=None, attachments=None, resend=False, extra_emit=None):
    if not UPDATE_GATE.admit():
        return _update_frozen_reject(key, extra_emit)
    try:
        return await _run_send_impl(text, key, display_text=display_text, file_names=file_names,
                                    attachments=attachments, resend=resend, extra_emit=extra_emit)
    finally:
        UPDATE_GATE.release()


async def run_send_codex(text, key, display_text=None, file_names=None, attachments=None):
    if not UPDATE_GATE.admit():
        return _update_frozen_reject(key)
    try:
        return await _run_send_codex_impl(text, key, display_text=display_text, file_names=file_names,
                                          attachments=attachments)
    finally:
        UPDATE_GATE.release()


async def run_send_antigravity(text, key, display_text=None, file_names=None, attachments=None):
    if not UPDATE_GATE.admit():
        return _update_frozen_reject(key)
    try:
        return await _run_send_antigravity_impl(text, key, display_text=display_text, file_names=file_names,
                                                attachments=attachments)
    finally:
        UPDATE_GATE.release()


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


async def _run_send_locked(text, key, display_text=None, file_names=None, attachments=None, resend=False,
                           extra_emit=None):
    path = S.paths.get(key, "")
    client = S.clients.get(key)
    if isinstance(client, SuspendedClaude):
        client = await _send_stage(key, (extra_emit or {}).get("msg_id"), "wake", "retomando a sessão", _wake_session(key))      # P34: sobe o processo e retoma pela sessao (resume)
        if client is None:
            broadcast({"type": "error", "key": key,
                       "text": "Não foi possível retomar a sessão. Tente de novo."})
            _run_state(key, (extra_emit or {}).get("msg_id"), "failed", "wake_failed")
            return
    if not client:
        broadcast({"type": "error", "key": key,
                   "text": "Abra um projeto primeiro."})
        _run_state(key, (extra_emit or {}).get("msg_id"), "failed", "no_client")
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
            # Marcador DURÁVEL de compactação — preserva tudo acima e sinaliza o corte. (BUG 1)
            emit(key, {"type": "compacted",
                       "text": "Contexto compactado aqui — a sessão foi reiniciada e o histórico "
                               "anterior foi repassado ao Claude. As mensagens acima continuam acessíveis."})
    # Injeta contextos fixos (globais + do projeto + sessão) antes de cada mensagem
    if not bypass_ctx:
        fixed_ctx = _build_fixed_context_prefix(key, backend_type="claude")
        if fixed_ctx:
            text = fixed_ctx + "\n\n" + text
            emit(key, {"type": "sys", "text": _fixed_context_summary(key)})
    elif original_text:
        emit(key, {"type": "sys", "text": "⏭️ Contextos fixos ignorados para esta mensagem (// bypass)."})
    # Salva sempre o texto original (sem o prefixo) no transcript visual.
    user_emit = {"type": "user", "text": original_text}
    if extra_emit:
        user_emit.update(extra_emit)
    if file_names:
        user_emit["file_names"] = file_names
    if attachments:
        user_emit["attachments"] = attachments
    _mid = (extra_emit or {}).get("msg_id") or None
    if _mid:
        user_emit["msg_id"] = _mid
        user_emit["run_id"] = (RUNS.get(_mid) or {}).get("run_id", "")
    if not resend:      # reenvio após trocar de modelo: a mensagem já está no histórico
        emit(key, user_emit)
    touch_session_meta(key)
    _LAST_SENT[key] = {"text": original_text, "display_text": display_text,
                       "file_names": file_names, "attachments": attachments}
    # Órbita P1.1: CLI incompativel com o modelo -> NAO envia (evita o ciclo de erros 400). O historico
    # e a mensagem ficam preservados; a UI oferece atualizar o runtime e "Recuperar sessao".
    _pf = await _send_stage(key, _mid, "preflight", "verificando o Claude Code", _runtime_preflight(key))
    if _pf:
        _LAST_ERROR[key] = {"kind": _pf["kind"], "details": _pf["details"], "ts": time.time()}
        emit(key, {"type": "error", "text": "%s — %s" % (_pf["title"], _pf["message"]), "kind": _pf["kind"],
                   "title": _pf["title"], "next_step": _pf["next_step"], "details": _pf["details"],
                   "recoverable": True, "msg_id": _mid or ""})
        _run_state(key, _mid, "failed", _pf["kind"])
        return
    S.busy[key] = True
    _exec_begin(key)
    broadcast({"type": "busy", "busy": True, "key": key})
    st = types.SimpleNamespace(last_text="", cost=None, cost_estimated=False, model_error=None,
                               msg_id=_mid, activity=False, runtime_error=None, open_tools={},
                               final_result=None, result_is_error=False, tool_count=0, started_at=time.time())
    if _mid and _RUN_ID_RE.fullmatch(_mid):
        _CUR_RUN[key] = _mid
        if BG.active(key):
            _persist_pending(key)
    elif key not in _PENDING_END:
        _LAST_RUN.pop(key, None)      # conversa manual: a próxima continuação automática não é mais daquela execução
    st.bg_seen = False
    _run_state(key, _mid, "running")
    completed = False

    async def _drive(cli):
        await cli.query(text)
        async for msg in cli.receive_response():
            _claude_handle_msg(key, msg, st)

    async def _guarded(cli):
        # P1.2: o receive_response() roda numa tarefa própria — assim o cancelamento/encerramento forçado consegue
        # interrompê-lo e o processo morrer sem evento final não deixa a aba presa para sempre.
        return await _await_drive(key, asyncio.ensure_future(_drive(cli)))

    try:
        try:
            await _guarded(client)
        except Exception as e:
            if _is_dead_process_error(e) and not st.last_text and not st.activity:
                # Processo do CLI morreu antes de responder — reconecta e tenta 1x.
                # P1.1: so se NADA aconteceu (nem texto, nem ferramenta): uma ferramenta pode ter alterado
                # arquivos/bancos e reenviar repetiria o efeito.
                log.warning("sessao morreu (%r); reconectando...", e)
                log_crash(key, e, "query")
                emit(key, {"type": "sys", "text": "⚠️ Sessão caiu — reconectando..."})
                new_client = await _reconnect_client(key)
                if new_client is None:
                    raise
                try:
                    await _guarded(new_client)
                except Exception as e2:
                    if _is_dead_process_error(e2):
                        log_crash(key, e2, "retry")
                    raise
            else:
                if _is_dead_process_error(e):
                    log_crash(key, e, "mid-response")
                raise
        completed = True
    except _RunAborted:
        log.info("execução interrompida à força (%s)", key)
    except Exception as e:
        log.exception("erro run_send")
        # Alguns CLIs levantam o erro de modelo como exceção em vez de mensagem.
        if _mstatus.is_model_error(text=str(e)):
            st.model_error = _mstatus.model_from_error_text(str(e)) or claude_model_for_key(key)
        else:
            _emit_classified_error(key, str(e), exc=e, msg_id=_mid, st=st)
            if st.activity:
                emit(key, {"type": "sys", "text": "⚠️ A execução foi interrompida depois de iniciar ferramentas. "
                                                    "Nada foi reenviado automaticamente: confira o projeto antes de repetir."})
    finally:
        _cancel_op = CANCELS.active(key)
        # Corrida cancelamento x conclusão: se o pedido de interrupção já tinha sido ENVIADO quando a execução terminou,
        # o fim é atribuído ao cancelamento; se o pedido nem chegou a sair, a execução concluiu por conta própria.
        _cancelled = bool(_cancel_op is not None and _cancel_op.get("interrupt_sent_at")) or \
                     bool(_mid and (RUNS.get(_mid) or {}).get("state") == "cancelled")
        _end_state = "cancelled" if _cancelled else ("done" if (completed and not st.runtime_error) else "failed")
        if _EXEC.get(key, {}).pop("forced", False):          # encerrada à força: o resultado é DESCONHECIDO, nunca "cancelada"
            _end_state = "unknown"
            if _cancel_op is not None:
                CANCELS.finish(key, _er.UNKNOWN, "encerramento forçado")
                _cancel_op = None
        if _cancel_op is not None:
            # A operação pertence a ESTA execução: termina junto. Uma mensagem nova (que esperava o lock) nunca herda o cancelamento.
            CANCELS.finish(key, _er.CANCELLED, "" if _cancelled else "a execução terminou por conta própria antes do interrupt")
        _run_state(key, _mid, _end_state,
                   (st.runtime_error or {}).get("kind") if st.runtime_error else None)
        _jr_cancel(key)
        _exec_end(key, _end_state, (st.runtime_error or {}).get("kind", "") if st.runtime_error else "")
        _obrain_exec_done(key, _mid, _end_state, st)
        if st.model_error:
            MODEL_STATUS.mark_unavailable(st.model_error)
            broadcast(_model_unavailable_event(key, st.model_error))
            completed = False
        S.busy[key] = False
        S.current_tool.pop(key, None)
        _LAST_USED[key] = time.time()
        broadcast({"type": "busy", "busy": False, "cost": st.cost,
                   "cost_estimated": st.cost_estimated, "key": key})
        try:
            # Acumula custo no historico
            _record_cost(key, st.cost, completed=completed, last_text=st.last_text,
                         notify_label="Claude", estimated=st.cost_estimated)
            _ensure_idle_listener(key)
        finally:
            # Fim do turno — garante durabilidade do historico agora (nao espera o debounce). P10.1.12.2: ANTES era um flush síncrono DENTRO do
            # event loop (JSON de todas as abas + fsync + .bak: 0,2–1,2 s de loop parado a cada fim de turno, medido no soak; ~80% dos travamentos).
            # Agora retrato barato no loop + gravação em thread; o turno só termina (e a trava da aba só solta) depois de gravado.
            try:
                await flush_transcripts_async(force=True)
            except Exception:
                log.exception("erro ao gravar o historico no fim do turno")


# ---------------------------------------------------------------------------
# Logica do Codex (SDK oficial / app-server local)
# ---------------------------------------------------------------------------
def _codex_sandbox_for_state(key):
    if key in S.plan_tabs:
        return CodexSandbox.read_only
    if S.auto_on and S.auto_level == "tudo":
        return CodexSandbox.full_access
    return CodexSandbox.workspace_write


async def _ask_codex_permission(key, method, params):
    """Converte uma aprovação JSON-RPC do Codex no painel já usado pelo Claude."""
    is_file = method == "item/fileChange/requestApproval"
    name = "Editar arquivos" if is_file else "Executar comando"
    if is_file:
        summary = params.get("reason") or "O Codex quer aplicar alterações no projeto."
    else:
        summary = params.get("command") or params.get("reason") or "O Codex quer executar um comando."
    rid = secrets.token_hex(6)
    fut = asyncio.get_running_loop().create_future()
    S.pending[rid] = fut
    S.pending_info[rid] = {"name": name, "summary": summary, "key": key, "provider": "codex"}
    broadcast({"type": "permission", "id": rid, "name": name,
               "summary": summary, "key": key, "provider": "codex"})
    if NOTIFY_ON_PERMISSION:
        asyncio.create_task(notify(
            "Codex precisa de permissao",
            f"[{proj_name_for_key(key)}] {name}\n{summary[:180]}",
            tags="warning", priority="high"))
    try:
        return bool(await fut)
    finally:
        S.pending.pop(rid, None)
        S.pending_info.pop(rid, None)


def _codex_approval_handler(method, params):
    """Callback síncrono chamado pela thread leitora do SDK do Codex."""
    params = dict(params or {})
    key = S.codex_thread_keys.get(params.get("threadId"))
    if not key:
        return {"decision": "decline"}
    if key in S.plan_tabs:
        return {"decision": "decline"}
    mode = S.auto_level if S.auto_on else "perguntar"
    if mode == "tudo":
        return {"decision": "accept"}
    if mode == "edicoes" and method == "item/fileChange/requestApproval":
        return {"decision": "accept"}
    loop = S.codex_loop
    if loop is None or loop.is_closed():
        return {"decision": "decline"}
    try:
        allowed = asyncio.run_coroutine_threadsafe(
            _ask_codex_permission(key, method, params), loop
        ).result(timeout=600)
        return {"decision": "accept" if allowed else "decline"}
    except Exception:
        log.exception("erro ao pedir aprovacao do Codex")
        return {"decision": "decline"}


async def _get_codex():
    if not HAS_CODEX:
        raise RuntimeError("Dependencia openai-codex nao instalada. Rode: pip install openai-codex")
    if S.codex_lock is None:
        S.codex_lock = asyncio.Lock()
    async with S.codex_lock:
        if S.codex is not None:
            return S.codex
        S.codex_loop = asyncio.get_running_loop()
        codex = AsyncCodex()
        # O SDK Python ainda não expõe o approval_handler no wrapper assíncrono;
        # instala o callback no cliente de transporte antes da inicialização.
        sync_client = getattr(getattr(codex, "_client", None), "_sync", None)
        if sync_client is not None:
            sync_client._approval_handler = _codex_approval_handler
        await codex.__aenter__()
        S.codex = codex
    return S.codex


async def open_session_codex(cwd, session_id=None, reset=False):
    """Abre ou retoma o thread Codex associado à mesma aba visual."""
    key = f"{norm(cwd)}::{session_id or secrets.token_hex(6)}"
    try:
        codex = await _get_codex()
        S.paths[key] = cwd
        S.busy[key] = False
        register_session_meta(key, cwd, proj_name_for_key(key))
        _set_provider(key, "codex")
        resume_id = None if reset else S.session_meta.get(key, {}).get("codex_thread_id")
        kwargs = {
            "cwd": cwd,
            "approval_mode": CodexApprovalMode.auto_review,
            "sandbox": _codex_sandbox_for_state(key),
        }
        if CODEX_MODEL:
            kwargs["model"] = CODEX_MODEL
        resumed = bool(resume_id)
        if resume_id:
            try:
                thread = await codex.thread_resume(resume_id, **kwargs)
            except Exception as exc:
                log.warning("resume Codex falhou (%r); abrindo thread novo", exc)
                resumed = False
                thread = await codex.thread_start(**kwargs)
        else:
            thread = await codex.thread_start(**kwargs, service_name="claude_web")
        S.clients[key] = thread
        S.codex_thread_keys[thread.id] = key
        set_codex_thread_id(key, thread.id)

        existing = S.transcripts.get(key)
        if reset:
            S.transcripts[key] = [{"type": "sys", "text": "Codex pronto. Pode mandar sua mensagem."}]
        elif not existing:
            S.transcripts[key] = [{"type": "sys", "text": "Codex pronto. Pode mandar sua mensagem."}]
        elif resumed:
            S.transcripts[key].append({"type": "sys", "text": "── Codex retomado (contexto preservado) ──"})
        else:
            S.transcripts[key].append({"type": "sys", "text": "── Codex iniciado; o contexto recente será compartilhado na próxima mensagem ──"})
            S.pending_context[key] = True

        norm_cwd = norm(cwd)
        S.recents = [cwd] + [p for p in S.recents if norm(p) != norm_cwd]
        save_recents(S.recents)
        save_open_tabs()
        broadcast({"type": "load", "key": key, "name": proj_name_for_key(key), "path": cwd, **_proj_fields(cwd),
                   "backend": "codex", "model": CODEX_MODEL or "Codex",
                   "busy": False, "weburl": S.weburls.get(key),
                   "ports": S.project_ports.get(norm(cwd), []),
                   "items": _hello_items(key), **_hello_history_meta(key), "plan": key in S.plan_tabs, "missing": key in MISSING_TABS, "missing_path": MISSING_TABS.get(key, ""),
                   "project_quick_prompts": project_quick_prompts_for(cwd),
                   "first_message": S.session_meta.get(key, {}).get("first_message"),
                   "agents": _agents_for_key(key)})
        return key
    except Exception as exc:
        log.exception("erro open_session_codex")
        broadcast(_open_failed_event(key, cwd, exc, provider="codex"))
        return key


def _codex_item_dict(payload):
    data = payload.model_dump(by_alias=True) if hasattr(payload, "model_dump") else {}
    item = data.get("item") or {}
    if isinstance(item, dict) and "root" in item:
        item = item["root"]
    return data, item if isinstance(item, dict) else {}


async def _run_send_codex_impl(text, key, display_text=None, file_names=None, attachments=None):
    lock = S.send_locks.setdefault(key, asyncio.Lock())
    async with lock:
        thread = S.clients.get(key)
        if not thread:
            emit(key, {"type": "error", "text": "A sessão Codex não está aberta."})
            return
        original_text = text
        bypass_ctx = original_text.strip().startswith("//")
        if bypass_ctx:
            text = original_text.strip()[2:].lstrip()
            original_text = text
        if S.pending_context.pop(key, False):
            prefix = _build_context_prefix(key)
            if prefix:
                text = prefix + "\n\n" + text
                emit(key, {"type": "sys", "text": "↩️ Contexto recente compartilhado com o Codex."})
        if not bypass_ctx:
            fixed_ctx = _build_fixed_context_prefix(key, backend_type="codex")
            if fixed_ctx:
                text = fixed_ctx + "\n\n" + text
        user_emit = {"type": "user", "text": original_text}
        if file_names:
            user_emit["file_names"] = file_names
        if attachments:
            user_emit["attachments"] = attachments
        emit(key, user_emit)
        touch_session_meta(key)
        S.busy[key] = True
        broadcast({"type": "busy", "busy": True, "key": key})
        last_text = ""
        completed = False
        emitted_tools = set()
        try:
            handle = await thread.turn(
                text,
                approval_mode=CodexApprovalMode.auto_review,
                sandbox=_codex_sandbox_for_state(key),
            )
            S.codex_turns[key] = handle
            async for event in handle.stream():
                method = getattr(event, "method", "")
                payload = getattr(event, "payload", None)
                data, item = _codex_item_dict(payload) if payload is not None else ({}, {})
                item_type = item.get("type")
                item_id = item.get("id")
                if method == "item/started":
                    if item_type == "commandExecution":
                        cmd = item.get("command", "")
                        S.current_tool[key] = "Shell"
                        emit(key, {"type": "tool", "name": "Shell", "summary": cmd})
                        emitted_tools.add(item_id)
                        scan_url(cmd, key)
                    elif item_type == "webSearch":
                        emit(key, {"type": "tool", "name": "WebSearch", "summary": item.get("query", "")})
                        emitted_tools.add(item_id)
                elif method == "item/completed":
                    if item_type == "agentMessage":
                        msg_text = item.get("text", "")
                        if msg_text.strip():
                            last_text = msg_text
                            emit(key, {"type": "assistant", "text": msg_text})
                            scan_url(msg_text, key)
                    elif item_type == "commandExecution":
                        output = item.get("aggregatedOutput") or ""
                        if item_id not in emitted_tools:
                            emit(key, {"type": "tool", "name": "Shell", "summary": item.get("command", "")})
                        if output.strip():
                            emit(key, {"type": "result_out", "text": output,
                                       "truncated": len(output) > 600})
                            scan_url(output, key)
                    elif item_type == "fileChange":
                        changes = item.get("changes") or []
                        paths = [c.get("path") for c in changes if isinstance(c, dict) and c.get("path")]
                        emit(key, {"type": "tool", "name": "Edit", "summary": "Alterou " + (", ".join(paths) or "arquivos"),
                                   "file_path": paths[0] if paths else None})
                    elif item_type == "mcpToolCall":
                        emit(key, {"type": "tool", "name": item.get("tool") or "MCP",
                                   "summary": f"{item.get('server', 'MCP')}: {item.get('tool', '')}"})
                elif method == "error" and not data.get("willRetry"):
                    err = data.get("error") or {}
                    emit(key, {"type": "error", "text": err.get("message") or "Erro no Codex"})
                elif method == "turn/completed":
                    turn = data.get("turn") or {}
                    completed = turn.get("status") == "completed"
            completed = completed or bool(last_text)
        except Exception as exc:
            log.exception("erro run_send_codex")
            emit(key, {"type": "error", "text": f"Erro no Codex: {exc!r}"})
        finally:
            S.codex_turns.pop(key, None)
            S.busy[key] = False
            S.current_tool.pop(key, None)
            broadcast({"type": "busy", "busy": False, "key": key})
            _record_cost(key, None, completed=completed, last_text=last_text, notify_label="Codex")
            await _flush_turn_end()


# ---------------------------------------------------------------------------
# Helpers de custo
# ---------------------------------------------------------------------------
def _record_cost(key, cost, completed=False, last_text="", notify_label="Claude",
                 estimated=False):
    """Acumula custo no histórico e emite evento 'usage'. Chamado ao fim de cada turno.

    `estimated=True` quando o custo foi calculado por nós (tokens × preço do modelo real)
    porque o SDK não retornou total_cost_usd. (#2)
    """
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
                   "tab_usd": S.tab_usd,
                   "estimated": estimated})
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
        opts = ClaudeAgentOptions(cwd=cwd, **_sdk_kwargs(), permission_mode=_sdk_mode_for_state(parent_key),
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
    """Verifica autenticação via token legado (síncrono).

    ATENÇÃO: NÃO valida o cookie `auth_sid` de sessão DB — isso é feito de
    forma assíncrona em `get_request_user()` / `auth_middleware`. Aceitar o
    simples fato de o cookie existir aqui seria um bypass de autenticação
    (qualquer cookie forjado passaria). A barreira real de autenticação é o
    `auth_middleware`; as chamadas a `authed()` nos endpoints são uma defesa
    extra apenas para o token legado.
    """
    if request.query_params.get("t") == TOKEN:
        return True
    if request.cookies.get("sid") == TOKEN:
        return True
    # Sessão DB validada no middleware: se chegou até o endpoint, está OK.
    if getattr(request.state, "user", None):
        return True
    return False


async def get_request_user(request) -> dict | None:
    """
    Retorna o usuário autenticado via DB, ou um dict sintético para acesso por token.
    Retorna None se não autenticado.
    """
    # Token legado → usuário sintético "admin"
    if request.query_params.get("t") == TOKEN or request.cookies.get("sid") == TOKEN:
        return {"id": 0, "email": "local", "name": "Admin", "is_admin": True}
    # Sessão DB
    auth_sid = request.cookies.get("auth_sid", "")
    if auth_sid and _db.db_enabled():
        user = await _db.get_session_user(auth_sid)
        if user:
            _touch_seen(auth_sid)
        return user
    return None


_SEEN: dict = {}   # session_id -> ultimo touch (monotonic); limita as escritas no banco


def _touch_seen(sid: str):
    now = time.monotonic()
    if now - _SEEN.get(sid, -1e9) < 60:
        return
    if len(_SEEN) > 2000:
        _SEEN.clear()
    _SEEN[sid] = now
    try:
        asyncio.get_running_loop().create_task(_db.touch_session(sid))
    except Exception:
        pass


# ── Middleware de autenticação ───────────────────────────────────────────────
# Paths públicos (acessíveis sem autenticação). Tudo o mais exige usuário
# autenticado (token legado ?t= / cookie sid, OU sessão DB via cookie auth_sid).
_PUBLIC_PATHS = {
    "/",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/reset-password",
    "/api/auth/me",
    "/api/setup/status",
    "/api/setup/admin",
    "/api/ping",
    "/api/app/show",   # instancia unica do app instalado; so aceita loopback
    "/pair",           # QR do celular: o proprio codigo e' a credencial (uso unico)
    "/api/pair/code",  # gerar codigo: so loopback do PC ou usuario logado (checado no endpoint)
}


def _is_public_path(path: str) -> bool:
    if path in _PUBLIC_PATHS:
        return True
    # Assets estáticos do bundle + arquivos PWA servidos na raiz
    if path.startswith("/assets/"):
        return True
    if path.lstrip("/") in _PWA_FILES:
        return True
    return False


async def auth_middleware(request, call_next):
    """
    Barreira central de autenticação.

    Valida a sessão (token legado OU sessão DB real) ANTES de qualquer endpoint
    protegido, e guarda o usuário em `request.state.user`. Paths públicos
    (login, PWA, assets, home) passam direto — a `home` decide se serve a SPA
    ou a tela de login.
    """
    path = request.url.path
    # Resolve o usuário uma única vez por request (valida auth_sid no DB).
    try:
        user = await get_request_user(request)
    except Exception:
        user = None
    request.state.user = user

    if _is_public_path(path):
        return await call_next(request)

    # Brain-P1b: a API de agentes autentica por integracao (Authorization: Bearer orb_agt_...) no proprio
    # handler. Token legado/cookie NAO valem aqui (e a URL nunca carrega credencial).
    if path.startswith("/api/v1/agents/"):
        return await call_next(request)

    # P10.1.15.2: registro de print por agente autorizado: a autorização (token orb_evd_…, escopo e revogável) é validada no handler; só do próprio PC.
    if path == "/api/obrain/evidence/agent":
        return await call_next(request)

    if user is None:
        # Contrato do gateway (Mnemo, bot do Telegram): /api/ask* responde 403
        # {"error":"forbidden"} para token ausente/invalido (como no Orbita antigo).
        if path == "/api/ask" or path.startswith("/api/ask/") or path.startswith("/api/ask-"):
            return JSONResponse({"error": "forbidden"}, status_code=403)
        return JSONResponse({"error": "não autenticado"}, status_code=401)

    return await call_next(request)


def _index_response():
    """index.html nunca fica em cache: ele aponta para os arquivos com hash do build atual."""
    return FileResponse(os.path.join(_HERE, "static", "index.html"),
                        headers={"Cache-Control": "no-cache"})


async def home(request):
    # Se DB estiver ativo e sem token legado → mostra SPA que renderiza /login
    if _db.db_enabled():
        auth_sid = request.cookies.get("auth_sid", "")
        token_ok = (request.query_params.get("t") == TOKEN or
                    request.cookies.get("sid") == TOKEN)
        if not token_ok and not auth_sid:
            # Serve o SPA mesmo assim — o React mostrará a tela de login
            return _index_response()
        resp = _index_response()
        if request.query_params.get("t") == TOKEN:
            resp.set_cookie("sid", TOKEN, httponly=True, samesite="strict", secure=_cookie_secure(request))
        return resp
    # Modo legado (sem DB)
    if not authed(request):
        return HTMLResponse("<h2>Acesso negado.</h2><p>Use o endereço com o token "
                            "(?t=...) mostrado no PC.</p>", status_code=403)
    resp = _index_response()
    if request.query_params.get("t") == TOKEN:
        resp.set_cookie("sid", TOKEN, httponly=True, samesite="strict", secure=_cookie_secure(request))
    return resp


# ── Rate limiting de login (anti brute-force, em memória) ────────────────────
# Janela deslizante simples por chave (ip + e-mail). Após MAX_FAILS falhas dentro
# de WINDOW segundos, bloqueia por LOCKOUT segundos. Em memória do processo —
# suficiente para um servidor single-process como este.
_LOGIN_FAILS: dict = {}        # chave -> lista de timestamps de falha
_LOGIN_LOCK:  dict = {}        # chave -> timestamp até quando está bloqueado
_LOGIN_MAX_FAILS = 5
_LOGIN_WINDOW    = 300.0       # 5 min
_LOGIN_LOCKOUT   = 300.0       # 5 min de bloqueio


def _login_key(request, email: str) -> str:
    ip = _ci.client_ip(request) or "?"
    return f"{ip}|{(email or '').lower().strip()}"


def _login_locked_for(key: str) -> float:
    """Retorna segundos restantes de bloqueio (0 se não bloqueado)."""
    until = _LOGIN_LOCK.get(key, 0.0)
    rem = until - time.time()
    return rem if rem > 0 else 0.0


def _login_register_fail(key: str):
    now = time.time()
    fails = [t for t in _LOGIN_FAILS.get(key, []) if now - t < _LOGIN_WINDOW]
    fails.append(now)
    _LOGIN_FAILS[key] = fails
    if len(fails) >= _LOGIN_MAX_FAILS:
        _LOGIN_LOCK[key] = now + _LOGIN_LOCKOUT
        _LOGIN_FAILS[key] = []


def _login_reset(key: str):
    _LOGIN_FAILS.pop(key, None)
    _LOGIN_LOCK.pop(key, None)


def _cookie_secure(request) -> bool:
    """Secure so quando a requisicao chegou por https (esquema, X-Forwarded-Proto ou CF-Visitor).
    Em http (Tailscale, IP, localhost) o cookie sai normal; senao o navegador o descarta e o
    login 'funciona' no servidor mas volta para a tela de entrada. COOKIE_SECURE=true forca."""
    return bool(COOKIE_SECURE or _ci.request_is_https(request))


def _set_auth_cookie(resp, request, session_id: str, persistent: bool = True):
    """
    Seta o cookie de sessão, com proteção CSRF mas compatível com acesso remoto.

    Usa samesite="lax" (em vez de "strict") para permitir login via Tailscale/IP externo.
    O navegador envia o cookie em navegações top-level (links, favoritos, acesso direto),
    mas bloqueia em requests cross-origin de terceiros (CSRF ainda protegido).
    """
    secure = _cookie_secure(request)
    resp.set_cookie(
        "auth_sid", session_id,
        httponly=True, samesite="lax", secure=secure,
        # P49: "Manter conectado" desligado = cookie de sessao (some ao fechar o navegador)
        max_age=(_db.SESSION_TTL_DAYS * 86400) if persistent else None,
    )


# ── Endpoints de autenticação (login / logout / me / register) ───────────────

# ── Primeiro acesso: criar administrador (somente neste computador) ─────────
# "Local" = SOMENTE o IP de origem real (cw/client_ip.py: par TCP, ou CF-Connecting-IP vindo de proxy confiavel) ser
# loopback. X-Forwarded-For, Host e qualquer outro header sao IGNORADOS de
# proposito: sao controlados por quem faz a requisicao. Acesso pelo IP da rede
# de casa ou do Tailscale chega com client.host diferente de 127.0.0.1/::1.
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1"})


def _is_local_request(request) -> bool:
    # P10.1.13.5: Tailscale Serve/proxy chega pelo loopback; com cabeçalho de proxy NÃO é o navegador deste PC.
    # (cf-connecting-ip legítimo já vira IP público em client_ip; aqui só fecha o caso restante.)
    return _ci.client_ip(request) in _LOOPBACK_HOSTS and not _ci.has_proxy_headers(request)


async def _pair_cookie_valid(request):
    """Cookie `pair_code` (posto por /pair quando ainda nao ha admin) com codigo ainda valido?"""
    code = request.cookies.get(_pairing.PAIR_COOKIE, "")
    if not (_db.db_enabled() and _pairing.plausible_code(code)):
        return None
    return await _db.peek_pair_code(_pairing.hash_code(code))


def _server_host_name() -> str:
    try:
        return (socket.gethostname() or "").strip()[:64]
    except Exception:
        return ""


def _signup_open() -> bool:
    """Cadastro publico liberado pelo admin (e nao proibido por ALLOW_REGISTER=false)."""
    return bool(ALLOW_REGISTER and ALLOW_SIGNUP)


async def api_setup_status(request):
    """GET /api/setup/status - a tela de 'criar administrador' deve aparecer?

    `local`: a conexao e' do proprio PC. `paired`: o celular abriu um QR valido
    (codigo ainda nao usado), o que tambem libera a criacao do administrador."""
    needs = _db.db_enabled() and await _db.count_users() == 0
    paired = bool(needs and await _pair_cookie_valid(request))
    from cw.version import __version__ as _ver
    return JSONResponse({
        "version": _ver,
        "host": _server_host_name(),
        "allow_signup": _signup_open(),
        "needs_admin": bool(needs),
        "local": _is_local_request(request),
        "paired": paired,
        "can_create": bool(needs and (_is_local_request(request) or paired)),
    })


async def api_setup_admin(request):
    """POST /api/setup/admin - cria o primeiro administrador: so em loopback OU com um
    codigo de pareamento valido (cookie `pair_code`, posto pelo /pair). O codigo so e'
    consumido quando a conta foi criada com sucesso."""
    local = _is_local_request(request)
    paired = None if local else await _pair_cookie_valid(request)
    if not (local or paired):
        return JSONResponse(
            {"error": "o administrador so pode ser criado neste computador, ou pelo QR Code do Órbita"},
            status_code=403)
    if not _db.db_enabled():
        return JSONResponse({"error": "banco de dados não disponível"}, status_code=503)
    if await _db.count_users() > 0:
        return JSONResponse({"error": "já existe um administrador"}, status_code=409)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    email = (body.get("email") or "").strip()
    name = (body.get("name") or "").strip() or email.split("@")[0]
    password = body.get("password") or ""
    if not email or "@" not in email:
        return JSONResponse({"error": "e-mail inválido"}, status_code=400)
    pw_err = _db.validate_password(password)
    if pw_err:
        return JSONResponse({"error": pw_err}, status_code=400)
    user = await _db.create_user(email, name, password, is_admin=True)
    if not user:
        return JSONResponse({"error": "erro ao criar usuário"}, status_code=500)
    if paired:
        # uso unico: se alguem consumiu o codigo no meio tempo, desfaz e recusa
        if not await _db.consume_pair_code(_pairing.hash_code(request.cookies.get(_pairing.PAIR_COOKIE, ""))):
            await _db.delete_user(user["id"])
            return JSONResponse({"error": "este QR expirou — gere um novo no computador"}, status_code=403)
    session_id = await _db.create_user_session(
        user["id"], request.headers.get("user-agent", ""), _ci.client_ip(request),
        kind="device" if paired else "web")
    await _db.touch_last_login(user["id"])
    resp = JSONResponse({"ok": True, "user": {
        "id": user["id"], "email": user["email"], "name": user["name"],
        "is_admin": True}})
    if session_id:
        _set_auth_cookie(resp, request, session_id)
    if paired:
        resp.delete_cookie(_pairing.PAIR_COOKIE)
    return resp


# ── Pareamento do celular por QR Code ────────────────────────────────────────
_PAIR_LIMITER = _pairing.AttemptLimiter()                 # /pair: 10 tentativas / 10 min / IP
_PAIR_GEN_LIMITER = _pairing.AttemptLimiter(30, 600)      # geracao de codigo: 30 / 10 min / IP

_PAIR_PAGE = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Órbita</title>
<style>body{font-family:system-ui,sans-serif;background:#0f172a;color:#e2e8f0;display:flex;
min-height:100vh;align-items:center;justify-content:center;margin:0;padding:24px;text-align:center}
.b{max-width:340px}h1{font-size:20px;margin:0 0 10px}p{color:#94a3b8;line-height:1.5;margin:0}</style></head>
<body><div class="b"><h1>%s</h1><p>%s</p></div></body></html>"""


def _pair_html(title: str, text: str, status: int):
    return HTMLResponse(_PAIR_PAGE % (title, text), status_code=status, headers={
        "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


def _pair_expired():
    # Mesma tela para codigo invalido, usado, expirado ou forjado: nao revela o motivo.
    return _pair_html("Este QR expirou", "Gere um novo no computador (Órbita &gt; Abrir no celular).", 400)


async def api_pair_code(request):
    """POST /api/pair/code - gera um codigo de pareamento (uso unico, 10 min).

    So aceita: (a) conexao do proprio PC (loopback, e Host de loopback — fecha DNS rebinding),
    fora de servidor/docker; ou (b) usuario ja logado. Pela rede sem login: 403."""
    if not _db.db_enabled():
        return JSONResponse({"error": "o pareamento por QR Code precisa do login do Órbita (banco de dados)"},
                            status_code=503)
    user = getattr(request.state, "user", None)
    local_ok = (_is_local_request(request) and not is_server_instance()
                and _pairing.host_is_local(request.headers.get("host", "")))
    if not (user or local_ok):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    ip = _ci.client_ip(request) or "?"
    if not _PAIR_GEN_LIMITER.hit(ip):
        return JSONResponse({"error": "muitos códigos gerados — aguarde alguns minutos"}, status_code=429)
    uid = (user or {}).get("id") or None        # token legado (id 0) / sem login -> o admin, no resgate
    code = _pairing.new_code()
    expires_at = await _db.create_pair_code(_pairing.hash_code(code), _pairing.CODE_TTL_SECONDS, uid, ip)
    loop = asyncio.get_running_loop()
    ts, lan = await loop.run_in_executor(None, lambda: (tailscale_ip(), lan_ip()))
    https_url = await asyncio.to_thread(_https_link)
    links = _pairing.build_pair_links(port=_RUN_PORT, code=code, ts_ip=ts, lan=lan,
                                      public_url=PUBLIC_URL, server_mode=is_server_instance(),
                                      https_url=https_url)
    if local_ok:
        links["local"] = _pairing.pair_url(f"http://127.0.0.1:{_LOCAL_PORT}", code)
    return JSONResponse({
        "expires_in": _pairing.CODE_TTL_SECONDS,
        "expires_at": expires_at.isoformat(),
        "needs_admin": await _db.count_users() == 0,
        "links": links,
    }, headers={"Cache-Control": "no-store"})


async def pair_page(request):
    """GET /pair?code=... - o celular abre o link do QR.

    Com admin: consome o codigo, cria a sessao de dispositivo (cookie 30 dias) e redireciona
    para / (o code sai da URL). Sem admin: NAO consome; guarda o codigo num cookie HttpOnly
    e redireciona para /, onde a tela 'Criar administrador' fica liberada."""
    ip = _ci.client_ip(request) or "?"
    if not _PAIR_LIMITER.hit(ip):
        return _pair_html("Muitas tentativas", "Aguarde alguns minutos e tente de novo.", 429)
    code = request.query_params.get("code", "")
    if not (_db.db_enabled() and _pairing.plausible_code(code)):
        return _pair_expired()
    h = _pairing.hash_code(code)
    peek = await _db.peek_pair_code(h)
    if not peek:
        return _pair_expired()
    nohist = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
    if await _db.count_users() == 0:
        resp = RedirectResponse("/", status_code=303, headers=nohist)
        resp.set_cookie(_pairing.PAIR_COOKIE, code, httponly=True, samesite="lax",
                        secure=_cookie_secure(request), max_age=_pairing.CODE_TTL_SECONDS, path="/")
        return resp
    got = await _db.consume_pair_code(h)            # atomico: so um celular ganha
    if not got:
        return _pair_expired()
    user = await _db.get_user_by_id(got["user_id"]) if got.get("user_id") else None
    user = user or await _db.get_pair_default_user()
    if not user:
        return _pair_expired()
    sid = await _db.create_user_session(user["id"], request.headers.get("user-agent", ""), ip, kind="device")
    if not sid:
        return _pair_expired()
    await _db.touch_last_login(user["id"])
    resp = RedirectResponse("/", status_code=303, headers=nohist)
    _set_auth_cookie(resp, request, sid)
    return resp


# ── Dispositivos pareados (Configuracoes > Dispositivos) ─────────────────────
def _iso_or_none(v):
    try:
        return v.isoformat() if v else None
    except Exception:
        return None


async def api_devices(request):
    user = getattr(request.state, "user", None)
    if not user or not user.get("id"):
        return JSONResponse({"devices": []})
    cur = request.cookies.get("auth_sid", "")
    rows = await _db.list_device_sessions(user["id"])
    return JSONResponse({"devices": [{
        "id": r["id"], "name": _pairing.device_name(r.get("user_agent") or ""),
        "paired_at": _iso_or_none(r.get("created_at")),
        "last_seen_at": _iso_or_none(r.get("last_seen_at")),
        "current": r["id"] == cur,
    } for r in rows]})


async def api_devices_revoke(request):
    user = getattr(request.state, "user", None)
    if not user or not user.get("id"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    sid = str(body.get("id") or "")
    ok = bool(sid) and await _db.delete_device_session(user["id"], sid)
    _SEEN.pop(sid, None)
    if ok:
        _ru_coordinator().store.device_revoke(sid)        # P3.4: apagar o dispositivo também remove a autorização de atualizar
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


async def api_devices_revoke_all(request):
    user = getattr(request.state, "user", None)
    if not user or not user.get("id"):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    for _r in await _db.list_device_sessions(user["id"]):
        _ru_coordinator().store.device_revoke(_r["id"])
    n = await _db.delete_device_sessions(user["id"])
    _SEEN.clear()
    return JSONResponse({"ok": True, "removed": n})


async def api_auth_me(request):
    """GET /api/auth/me — retorna o usuário autenticado ou 401."""
    user = await get_request_user(request)
    if not user:
        return JSONResponse({
            "error": "não autenticado",
            "db_enabled": _db.db_enabled(),
        }, status_code=401)
    return JSONResponse({
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "is_admin": user.get("is_admin", False),
        "db_enabled": _db.db_enabled(),
    })


async def api_auth_login(request):
    """POST /api/auth/login — autentica com e-mail + senha."""
    if not _db.db_enabled():
        return JSONResponse({"error": "banco de dados não disponível"}, status_code=503)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)

    email = (body.get("email") or "").strip()
    password = body.get("password") or ""
    if not email or not password:
        return JSONResponse({"error": "e-mail e senha são obrigatórios"}, status_code=400)

    # Rate limiting: bloqueia tentativas repetidas (anti brute-force).
    key = _login_key(request, email)
    locked = _login_locked_for(key)
    if locked > 0:
        return JSONResponse(
            {"error": f"muitas tentativas — tente novamente em {int(locked)}s",
             "retry_after": int(locked) + 1},
            status_code=429, headers={"Retry-After": str(int(locked) + 1)},
        )

    user = await _db.verify_password(email, password)
    if not user:
        _login_register_fail(key)
        return JSONResponse({"error": "e-mail ou senha incorretos"}, status_code=401)

    _login_reset(key)
    user_agent = request.headers.get("user-agent", "")
    ip = _ci.client_ip(request)
    session_id = await _db.create_user_session(user["id"], user_agent, ip)
    if not session_id:
        return JSONResponse({"error": "erro ao criar sessão"}, status_code=500)
    await _db.touch_last_login(user["id"])

    resp = JSONResponse({
        "ok": True,
        "user": {"id": user["id"], "email": user["email"],
                 "name": user["name"], "is_admin": user.get("is_admin", False)},
    })
    _set_auth_cookie(resp, request, session_id, persistent=body.get("remember", True) is not False)
    return resp


async def api_auth_logout(request):
    """POST /api/auth/logout — invalida a sessão."""
    auth_sid = request.cookies.get("auth_sid", "")
    if auth_sid:
        await _db.delete_user_session(auth_sid)
    resp = JSONResponse({"ok": True})
    resp.delete_cookie("auth_sid")
    return resp


async def api_auth_register(request):
    """
    POST /api/auth/register — cria um novo usuário.
    O primeiro usuário criado é admin. Usuários subsequentes são contas normais.
    """
    if not _db.db_enabled():
        return JSONResponse({"error": "banco de dados não disponível"}, status_code=503)

    # P49: com usuarios, so cadastra se o admin ligou "Permitir cadastro" (padrao: desligado)
    # e o ambiente nao proibiu (ALLOW_REGISTER=false). Sem usuarios = bootstrap do admin.
    if not _signup_open() and await _db.count_users() > 0:
        return JSONResponse({"error": "cadastro desativado"}, status_code=403)

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)

    email = (body.get("email") or "").strip()
    name = (body.get("name") or "").strip() or email.split("@")[0]
    password = body.get("password") or ""

    # Validações básicas
    if not email or "@" not in email:
        return JSONResponse({"error": "e-mail inválido"}, status_code=400)
    pw_err = _db.validate_password(password)
    if pw_err:
        return JSONResponse({"error": pw_err}, status_code=400)

    # App desktop (SQLite): o 1o usuario (admin) so pode ser criado neste PC.
    # Sem isso, quem alcancasse a porta pela rede antes do dono viraria admin.
    if (_db.BACKEND == "sqlite" and not _is_local_request(request)
            and await _db.count_users() == 0):
        return JSONResponse(
            {"error": "o administrador so pode ser criado neste computador"},
            status_code=403)

    # Verifica se já existe usuário com este email
    existing = await _db.get_user_by_email(email)
    if existing:
        return JSONResponse(
            {"error": "Já existe uma conta com este e-mail. Deseja entrar?"},
            status_code=409  # Conflict
        )

    # Determina se é admin (primeiro usuário)
    count = await _db.count_users()
    is_admin = (count == 0)

    # Cria o usuário
    user = await _db.create_user(email, name, password, is_admin=is_admin)
    if not user:
        return JSONResponse({"error": "erro ao criar usuário"}, status_code=500)

    user_agent = request.headers.get("user-agent", "")
    ip = _ci.client_ip(request)
    session_id = await _db.create_user_session(user["id"], user_agent, ip)
    await _db.touch_last_login(user["id"])

    # Monta o dict do usuário manualmente: o retorno de create_user inclui
    # `created_at` (datetime), que o JSONResponse não serializa → 500.
    resp = JSONResponse({"ok": True, "user": {
        "id": user["id"], "email": user["email"],
        "name": user["name"], "is_admin": user.get("is_admin", False),
    }})
    if session_id:
        _set_auth_cookie(resp, request, session_id)
    return resp


async def api_auth_change_password(request):
    """POST /api/auth/change-password — troca a senha do usuário logado."""
    user = getattr(request.state, "user", None)
    if not user or not user.get("id"):
        return JSONResponse({"error": "não autenticado"}, status_code=401)
    if not _db.db_enabled():
        return JSONResponse({"error": "banco de dados não disponível"}, status_code=503)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)

    current = body.get("current_password") or ""
    new = body.get("new_password") or ""
    # Confere a senha atual.
    ok = await _db.verify_password(user["email"], current)
    if not ok:
        return JSONResponse({"error": "senha atual incorreta"}, status_code=401)
    pw_err = _db.validate_password(new)
    if pw_err:
        return JSONResponse({"error": pw_err}, status_code=400)

    if not await _db.update_user_password(user["id"], new):
        return JSONResponse({"error": "erro ao atualizar senha"}, status_code=500)
    # Invalida as outras sessões por segurança, mantendo a atual.
    cur_sid = request.cookies.get("auth_sid", "")
    await _db.delete_all_user_sessions(user["id"], keep_session_id=cur_sid)
    return JSONResponse({"ok": True})


async def api_auth_logout_all(request):
    """POST /api/auth/logout-all — encerra todas as sessões do usuário logado."""
    user = getattr(request.state, "user", None)
    if not user or not user.get("id"):
        return JSONResponse({"error": "não autenticado"}, status_code=401)
    n = await _db.delete_all_user_sessions(user["id"])
    resp = JSONResponse({"ok": True, "removed": n})
    resp.delete_cookie("auth_sid")
    return resp


async def api_auth_reset_password(request):
    """
    POST /api/auth/reset-password — redefine senha (apenas de localhost).

    Permite redefinir senha APENAS se acessando de localhost.
    Em produção/remoto, deve usar o comando CLI reset_password.py.
    """
    if not ALLOW_RESET_PASSWORD:
        return JSONResponse(
            {"error": "redefinição de senha desativada neste servidor (use o comando CLI)"},
            status_code=403
        )
    # Restrição: apenas localhost
    client_host = _ci.client_ip(request)
    if client_host not in ["127.0.0.1", "::1", "localhost"]:
        return JSONResponse(
            {"error": "redefinição de senha só permitida via localhost ou comando CLI"},
            status_code=403
        )

    if not _db.db_enabled():
        return JSONResponse({"error": "banco de dados não disponível"}, status_code=503)

    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)

    email = (body.get("email") or "").strip()
    new_password = body.get("new_password") or ""

    if not email:
        return JSONResponse({"error": "e-mail é obrigatório"}, status_code=400)

    pw_err = _db.validate_password(new_password)
    if pw_err:
        return JSONResponse({"error": pw_err}, status_code=400)

    success = await _db.reset_user_password(email, new_password)
    if not success:
        return JSONResponse({"error": "e-mail não encontrado"}, status_code=404)

    # Invalida todas as sessões do usuário (força novo login)
    await _db.logout_all_user_sessions_by_email(email)

    return JSONResponse({"ok": True, "message": "senha redefinida com sucesso"})


def _require_admin(request):
    """Retorna o usuário admin logado, ou None (o chamador devolve 403)."""
    user = getattr(request.state, "user", None)
    if user and user.get("is_admin"):
        return user
    return None


def _serialize_user(u: dict) -> dict:
    """Converte um registro de usuário em JSON serializável."""
    def _iso(v):
        return v.isoformat() if hasattr(v, "isoformat") else v
    return {
        "id": u.get("id"),
        "email": u.get("email"),
        "name": u.get("name"),
        "is_admin": u.get("is_admin", False),
        "created_at": _iso(u.get("created_at")),
        "last_login_at": _iso(u.get("last_login_at")),
        "active_sessions": u.get("active_sessions"),
    }


async def api_users_list(request):
    """GET /api/users — lista usuários (apenas admin)."""
    if not _require_admin(request):
        return JSONResponse({"error": "acesso restrito a administradores"}, status_code=403)
    users = await _db.list_users()
    return JSONResponse({"users": [_serialize_user(u) for u in users],
                         "allow_signup": bool(ALLOW_SIGNUP), "signup_env_locked": not ALLOW_REGISTER})


async def api_users_create(request):
    """POST /api/users — cria um usuário (apenas admin)."""
    if not _require_admin(request):
        return JSONResponse({"error": "acesso restrito a administradores"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)

    email = (body.get("email") or "").strip()
    name = (body.get("name") or "").strip() or email.split("@")[0]
    password = body.get("password") or ""
    is_admin = bool(body.get("is_admin", False))

    if not email:
        return JSONResponse({"error": "e-mail é obrigatório"}, status_code=400)
    pw_err = _db.validate_password(password)
    if pw_err:
        return JSONResponse({"error": pw_err}, status_code=400)

    user = await _db.create_user(email, name, password, is_admin=is_admin)
    if not user:
        return JSONResponse({"error": "e-mail já cadastrado"}, status_code=409)
    return JSONResponse({"ok": True, "user": _serialize_user(user)})


async def api_users_delete(request):
    """POST /api/users/delete — remove um usuário (apenas admin)."""
    admin = _require_admin(request)
    if not admin:
        return JSONResponse({"error": "acesso restrito a administradores"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    try:
        uid = int(body.get("id"))
    except Exception:
        return JSONResponse({"error": "id inválido"}, status_code=400)

    if uid == admin.get("id"):
        return JSONResponse({"error": "você não pode remover a si mesmo"}, status_code=400)
    # Não deixa remover o último usuário (travaria o acesso por login).
    if await _db.count_users() <= 1:
        return JSONResponse({"error": "não é possível remover o último usuário"}, status_code=400)
    # Nem o último administrador (ninguém mais conseguiria gerir os usuários).
    users = await _db.list_users()
    target = next((u for u in users if u.get("id") == uid), None)
    if target and target.get("is_admin") and sum(1 for u in users if u.get("is_admin")) <= 1:
        return JSONResponse({"error": "precisa existir pelo menos um administrador"}, status_code=400)

    if not await _db.delete_user(uid):
        return JSONResponse({"error": "usuário não encontrado"}, status_code=404)
    return JSONResponse({"ok": True})


async def api_users_allow_signup(request):
    """POST /api/users/allow-signup {enabled} — liga/desliga "Permitir cadastro" (apenas admin)."""
    if not _require_admin(request):
        return JSONResponse({"error": "acesso restrito a administradores"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse({"error": "JSON inválido"}, status_code=400)
    cfg_path = os.path.join(DATA_DIR, "claude_web_config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        cfg = {}
    cfg["allow_signup"] = bool(body.get("enabled"))
    save_config(cfg)
    return JSONResponse({"ok": True, "allow_signup": bool(ALLOW_SIGNUP)})


async def api_users_set_admin(request):
    """POST /api/users/set-admin {id, is_admin} — torna admin / remove o papel (apenas admin)."""
    admin = _require_admin(request)
    if not admin:
        return JSONResponse({"error": "acesso restrito a administradores"}, status_code=403)
    try:
        body = await request.json()
        uid = int(body.get("id"))
    except Exception:
        return JSONResponse({"error": "id inválido"}, status_code=400)
    make = bool(body.get("is_admin", True))
    if not make:
        if uid == admin.get("id"):
            return JSONResponse({"error": "você não pode remover o próprio papel de administrador"}, status_code=400)
        admins = [u for u in await _db.list_users() if u.get("is_admin")]
        if len(admins) <= 1:
            return JSONResponse({"error": "precisa existir pelo menos um administrador"}, status_code=400)
    if not await _db.set_user_admin(uid, make):
        return JSONResponse({"error": "usuário não encontrado"}, status_code=404)
    return JSONResponse({"ok": True})


async def _admin_target(request):
    """Lê {id} do corpo. Retorna (admin, uid, erro_response)."""
    admin = _require_admin(request)
    if not admin:
        return None, None, JSONResponse({"error": "acesso restrito a administradores"}, status_code=403)
    try:
        body = await request.json()
        uid = int(body.get("id"))
    except Exception:
        return None, None, JSONResponse({"error": "id inválido"}, status_code=400)
    return admin, uid, body


async def api_users_reset_password(request):
    """POST /api/users/reset-password {id, password} — redefine a senha de OUTRO usuário (apenas admin).

    Encerra as sessões dele (precisa entrar de novo com a senha nova)."""
    admin, uid, body = await _admin_target(request)
    if not admin:
        return body
    if uid == admin.get("id"):
        return JSONResponse({"error": "para trocar a sua senha use Configurações > Conta"}, status_code=400)
    pw_err = _db.validate_password(body.get("password") or "")
    if pw_err:
        return JSONResponse({"error": pw_err}, status_code=400)
    if not any(u.get("id") == uid for u in await _db.list_users()):
        return JSONResponse({"error": "usuário não encontrado"}, status_code=404)
    if not await _db.update_user_password(uid, body["password"]):
        return JSONResponse({"error": "não foi possível redefinir a senha"}, status_code=500)
    n = await _db.delete_all_user_sessions(uid)
    return JSONResponse({"ok": True, "sessions_ended": n})


async def api_users_end_sessions(request):
    """POST /api/users/end-sessions {id} — encerra todas as sessões de outro usuário (apenas admin)."""
    admin, uid, body = await _admin_target(request)
    if not admin:
        return body
    if uid == admin.get("id"):
        return JSONResponse({"error": "para sair daqui use Configurações > Conta"}, status_code=400)
    if not any(u.get("id") == uid for u in await _db.list_users()):
        return JSONResponse({"error": "usuário não encontrado"}, status_code=404)
    n = await _db.delete_all_user_sessions(uid)
    return JSONResponse({"ok": True, "sessions_ended": n})


async def api_admin_gateway(request):
    """GET /api/admin/gateway — estado do acesso do gateway (só leitura; apenas admin).

    Só os 4 últimos caracteres do token legado; tokens por consumidor virão no P52."""
    if not _require_admin(request):
        return JSONResponse({"error": "acesso restrito a administradores"}, status_code=403)
    tok = TOKEN or ""
    return JSONResponse({"legacy_active": bool(tok), "legacy_last4": tok[-4:] if tok else "",
                         "per_consumer": False, **_gwm.describe(_gw_model_valid)})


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


_RUN_PORT = PORT   # porta efetiva (--port); atualizada no main
_LOCAL_PORT = PORT   # porta no 127.0.0.1; so difere se outro programa a ocupava (cw/porta.py)


async def api_mobile_link(request):
    """Links para abrir o Orbita no celular (Tailscale / casa / local).

    Reusa a deteccao de IP do banner/bandeja. Re-detecta a cada chamada (botao
    "Atualizar" do modal). Exige autenticacao (middleware + authed()).
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    loop = asyncio.get_running_loop()
    # tailscale_ip() chama o CLI (ate 4s) — fora do event loop.
    ts, lan = await loop.run_in_executor(None, lambda: (tailscale_ip(), lan_ip()))
    https_url = await asyncio.to_thread(_https_link)
    return JSONResponse(build_mobile_links(
        port=_RUN_PORT,
        token=TOKEN, db_mode=_db.db_enabled(), hide_token=HIDE_TOKEN,
        ts_ip=ts, lan=lan, public_url=PUBLIC_URL,
        server_mode=is_server_instance(), https_url=https_url))


# ── Brain-P3: Tailscale Connect (CLI oficial do computador LOCAL) ─────────────────────────────────
from cw import tailscale_connect as _ts
from cw import local_proof as _local_proof
_TS_JOB = _ts.ConnectJob()
_TS_PROBE_LOCK = asyncio.Lock()      # P3.1: no máximo UM ping/diagnóstico por vez (cada um roda subprocesso de até ~15 s)


def _ts_busy():
    return JSONResponse({"error": "Já há um teste em andamento. Aguarde terminar.", "code": "busy"}, status_code=429)


# Cabeçalhos que só aparecem quando há proxy/túnel/serve na frente: loopback + algum deles ≠ navegador no próprio PC.
_TS_PROXY_HEADERS = _ci.PROXY_HEADERS


def _peer_proven_local(request) -> bool:
    """Prova final: o dono da ponta cliente da conexão loopback é navegador/janela do Órbita (cw/local_proof.py).
    Só consultada quando o par é literalmente loopback; qualquer dúvida => False."""
    c = getattr(request, "client", None)
    host = getattr(c, "host", "") or ""
    if host not in _LOOPBACK_HOSTS:
        return True            # (par não-loopback já reprova em _is_local_request; mantém testes com cliente simulado)
    sport = (request.scope.get("server") or (None, _RUN_PORT))[1] if hasattr(request, "scope") else _RUN_PORT
    # P1.3: a prova NÃO é guardada em cache (decisão de segurança do P3.2; porta de origem pode ser reaproveitada por outro
    # processo). O custo (netstat/tasklist) saiu do event loop: os chamadores async usam asyncio.to_thread(_strict_local, ...).
    return _local_proof.peer_is_local_app(getattr(c, "port", 0), sport or _RUN_PORT)


def _strict_local(request) -> bool:
    """Local de verdade (controle de Tailscale e atualização do Claude Code): loopback + Host local + sem cabeçalhos de
    proxy/túnel + Origin==Host + dono do socket é navegador/app local. Nunca em servidor/Docker."""
    h = request.headers
    if is_server_instance() or not _is_local_request(request):
        return False
    if not _pairing.host_is_local(h.get("host", "")):
        return False
    if any(h.get(k) is not None for k in _TS_PROXY_HEADERS):
        return False
    origin = h.get("origin")
    if origin is not None:
        from urllib.parse import urlparse as _up
        if _up(origin).netloc.lower() != (h.get("host", "") or "").lower():
            return False
    return _peer_proven_local(request)


def _ts_is_local(request) -> bool:
    """True só quando o navegador está no MESMO computador que roda este Órbita instalado (nunca na VPS/Docker).
    Loopback sozinho NÃO basta, e a ausência de cabeçalhos de proxy também não: ver `_strict_local`."""
    return _strict_local(request)


async def _ts_gate(request, mutate=False):
    """(None, local) se pode seguir; senão (resposta, False). Leitura: qualquer sessão admin; ações: só local + mesma origem."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403), False
    if not _is_admin_req(request):
        return JSONResponse({"error": "Apenas o administrador do Órbita usa o Tailscale Connect.", "code": "admin_only"}, status_code=403), False
    local = await asyncio.to_thread(_ts_is_local, request)
    if mutate:
        if not _same_origin(request):
            return JSONResponse({"error": "origem inválida", "code": "bad_origin"}, status_code=403), False
        if not local:
            return JSONResponse({"error": "O Tailscale só pode ser controlado a partir do próprio computador onde o Órbita está instalado.",
                                 "code": "not_local"}, status_code=403), False
    return None, local


def _ts_remote_view(request):
    return {"state": _ts.UNSUPPORTED, "label": _ts.STATE_LABEL[_ts.UNSUPPORTED], "local": False, "installed": False,
            "platform": "", "peers": [], "self": None, "links": _ts.OFFICIAL_LINKS, "port": _RUN_PORT,
            "checked_at": time.time(),
            "message": "Você está acessando o Órbita por um navegador/PWA ou por um servidor. O navegador não controla o Tailscale do computador: "
                       "siga o guia e use o aplicativo oficial do Tailscale."}


async def _ts_snapshot():
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _ts.collect)


def _ts_view(snap, local):
    v = dict(snap)
    v.update(label=_ts.STATE_LABEL.get(snap["state"], ""), local=local, links=_ts.OFFICIAL_LINKS, port=_RUN_PORT,
             job=_TS_JOB.snapshot(), exe=os.path.basename(snap.get("exe") or ""),
             address=_ts.access_address(snap, _RUN_PORT), address_dns=_ts.access_address(snap, _RUN_PORT, with_dns=True),
             can_open_app=bool(_ts.open_app_argv()))
    return v


async def api_ts_status(request):
    deny, local = await _ts_gate(request)
    if deny:
        return deny
    if not local:
        return JSONResponse(_ts_remote_view(request))
    return JSONResponse(_ts_view(await _ts_snapshot(), True))


async def api_ts_connect(request):
    deny, _ = await _ts_gate(request, mutate=True)
    if deny:
        return deny
    snap = await _ts_snapshot()
    if not snap["installed"]:
        return JSONResponse({"error": "Tailscale não instalado.", "code": "not_installed"}, status_code=409)
    if snap["state"] in (_ts.CONNECTED,):
        return JSONResponse({"ok": True, "already": True, "job": _TS_JOB.snapshot()})
    if not _TS_JOB.start(snap["exe"]):
        return JSONResponse({"ok": True, "already_running": True, "job": _TS_JOB.snapshot()})
    log.info("tailscale-connect: conexão iniciada pelo usuário (up sem flags)")
    return JSONResponse({"ok": True, "job": _TS_JOB.snapshot()})


async def api_ts_connect_cancel(request):
    deny, _ = await _ts_gate(request, mutate=True)
    if deny:
        return deny
    return JSONResponse({"ok": True, "cancelled": _TS_JOB.cancel()})


async def api_ts_open_app(request):
    deny, _ = await _ts_gate(request, mutate=True)
    if deny:
        return deny
    ok, err = _ts.open_app()
    return JSONResponse({"ok": ok, "error": err}, status_code=200 if ok else 409)


async def _ts_target(request, body):
    """IP escolhido pelo usuário, validado contra os dispositivos que o PRÓPRIO Tailscale lista. Nunca varre a rede."""
    ip = str(body.get("ip") or "").strip()
    snap = await _ts_snapshot()
    if snap["state"] != _ts.CONNECTED or not _ts.known_peer(snap, ip):
        return snap, None
    return snap, ip


async def api_ts_ping(request):
    deny, _ = await _ts_gate(request, mutate=True)
    if deny:
        return deny
    if _TS_PROBE_LOCK.locked():
        return _ts_busy()
    async with _TS_PROBE_LOCK:
        snap, ip = await _ts_target(request, await _json_body(request))
        if not ip:
            return JSONResponse({"error": "Escolha um dispositivo da sua rede Tailscale (conectado).", "code": "peer_unknown"}, status_code=400)
        r = await asyncio.get_running_loop().run_in_executor(None, _ts.ping_device, snap["exe"], ip)
    return JSONResponse(r)


async def api_ts_diagnose(request):
    deny, _ = await _ts_gate(request, mutate=True)
    if deny:
        return deny
    body = await _json_body(request)
    port = _RUN_PORT        # P3.1: a porta nunca vem do cliente (evita usar o diagnóstico como varredura de portas do par)
    if _TS_PROBE_LOCK.locked():
        return _ts_busy()
    async with _TS_PROBE_LOCK:
        snap = await _ts_snapshot()
        ip = str(body.get("ip") or "").strip() or None
        steps = await asyncio.get_running_loop().run_in_executor(
            None, lambda: _ts.diagnose(snap, ip, port, exe=snap.get("exe")))
    return JSONResponse({"steps": steps, "state": snap["state"], "checked_at": time.time()})


def _allowed_open_roots():
    """Pastas em que o usuário pode abrir/navegar: pastas de projeto + raízes de
    busca + (no app local) o home. Em servidor, o home NÃO entra."""
    roots = list(PROJECT_FOLDERS) + list(SCAN_ROOTS)
    if not is_server_instance():
        roots.append(os.path.expanduser("~"))
    return [r for r in roots if r and os.path.isdir(r)]


def _roots_setup_info():
    """Primeira execução: perguntar 'Onde ficam seus projetos?' (só app local,
    sem raízes configuradas e ainda não respondido)."""
    needed = (not USER_SCAN_ROOTS and not ROOTS_PROMPTED
              and not is_server_instance())
    return {"needed": bool(needed),
            "suggestions": _folders.suggest_roots() if needed else []}


async def api_projects(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    saved = lambda f: S.project_names.get(norm(f)) or S.labels.get(norm(f)) or ""
    # P34: "name" = nome de exibicao (renomeado ou da pasta); "folder_name" = nome real no disco
    recents = [{
        "path": f,
        "name": project_display_name(f) or f,
        "folder_name": project_folder_name(f) or f,
        "renamed": norm(f) in S.project_names,
        "recent": True,
        "saved_name": saved(f),
    } for f in recent_projects()]
    recent_keys = {os.path.normcase(os.path.abspath(r["path"])) for r in recents}
    loop = asyncio.get_running_loop()
    scanned = await loop.run_in_executor(None, scan_projects)
    scan = [{
        "path": it["path"], "name": S.project_names.get(norm(it["path"])) or it["name"], "recent": False,
        "folder_name": it["name"], "renamed": norm(it["path"]) in S.project_names,
        "hidden": it["hidden"], "badges": it.get("badges", []),
        "root": it.get("root", ""),
        "saved_name": saved(it["path"]),
    } for it in scanned
        if os.path.normcase(os.path.abspath(it["path"])) not in recent_keys]
    default_parent = projects_dir() or (USER_SCAN_ROOTS[0] if USER_SCAN_ROOTS else (
        USER_PROJECT_FOLDERS[0] if USER_PROJECT_FOLDERS else os.path.expanduser("~")))
    return JSONResponse({"folders": recents + scan,
                         "recents": recents, "scan": scan,
                         "scan_roots": list(USER_SCAN_ROOTS),
                         "roots_setup": _roots_setup_info(),
                         "quick": QUICK_CARDS,
                         "project_quick_prompts": {},
                         "default_parent": default_parent})


async def open_provider_session(cwd, session_id=None, provider=None, reset=False, lazy=False):
    provider = provider or BACKEND
    if provider == "codex":
        return await open_session_codex(cwd, session_id=session_id, reset=reset)
    if provider == "antigravity":
        return await open_session_antigravity(cwd, session_id=session_id, reset=reset)
    return await open_session(cwd, session_id=session_id, reset=reset, lazy=lazy)


async def _detach_provider_client(key):
    """Encerra só o cliente ativo, preservando aba, transcript e IDs nativos."""
    client = S.clients.pop(key, None)
    provider = provider_for_key(key)
    if provider == "codex":
        turn = S.codex_turns.pop(key, None)
        if turn is not None:
            try:
                await turn.interrupt()
            except Exception:
                pass
        for thread_id, mapped_key in list(S.codex_thread_keys.items()):
            if mapped_key == key:
                S.codex_thread_keys.pop(thread_id, None)
        return
    if isinstance(client, dict) and client.get("type") == "antigravity":
        queue = client.get("queue")
        if queue:
            await queue.put(None)
        return
    if client is not None:
        # P1.3: disconnect() de uma sessão no meio de um turno (ferramenta presa, CLI sem resposta) não tem prazo próprio e
        # segurava o fechamento da aba para sempre. A aba fecha dentro do prazo; o encerramento segue em segundo plano
        # (nunca é abandonado nem repetido) e o atraso fica no diário de execuções.
        task = asyncio.ensure_future(_disconnect_quietly(client, key))
        done, _pending = await asyncio.wait({task}, timeout=CLOSE_DISCONNECT_WAIT_S)
        if not done:
            _BG_DISCONNECTS.add(task)
            task.add_done_callback(_BG_DISCONNECTS.discard)
            log.warning("encerramento do provedor demorou mais que %.0fs (key=%s); a aba foi fechada e ele termina em segundo plano",
                        CLOSE_DISCONNECT_WAIT_S, key)
            try:
                _jr("close_slow", key, reason="o encerramento do processo passou do prazo; segue em segundo plano")
            except Exception:  # noqa: BLE001
                pass


CLOSE_DISCONNECT_WAIT_S = 4.0
_BG_DISCONNECTS = set()


async def _disconnect_quietly(client, key):
    try:
        await client.disconnect()
    except Exception:
        log.exception("erro ao desconectar provedor key=%s", key)


MISSING_TABS = {}        # P62: key -> caminho que sumiu (aba mantida, sem processo)
_OPEN_REQS = {}          # request_id -> (ts, key, path normalizado)
_OPEN_REQ_TTL = 300


async def api_open(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    from cw import claude_locator as _loc

    def _fail(status, folder_error="", exc=None):
        ev = _open_failed_event(None, path, exc, folder_error)
        ev.pop("type", None); ev.pop("key", None)
        return JSONResponse({"error": ev["message"], **ev}, status_code=status)
    if not path or not os.path.isdir(path):
        return _fail(400, "invalid")
    # Seguranca: valida que o path esta dentro dos roots permitidos
    if _folders.is_never_listed(path, _protected_paths()):
        return JSONResponse({"error": "esta pasta pertence ao proprio Orbita"}, status_code=403)
    if not any(_folders.within(path, r) for r in _allowed_open_roots()):
        return _fail(403, "not_allowed")
    # P61: criar aba é idempotente. A mesma requisição (mesmo request_id: duplo clique, reenvio,
    # reconexão do cliente) devolve a aba já criada em vez de abrir outra.
    rid = str(body.get("request_id") or "").strip()[:80]
    if rid:
        _now = time.time()
        for _r in [r for r, v in _OPEN_REQS.items() if _now - v[0] > _OPEN_REQ_TTL]:
            _OPEN_REQS.pop(_r, None)
        _prev = _OPEN_REQS.get(rid)
        if _prev and _prev[2] == norm(path):
            return JSONResponse({"ok": True, "key": _prev[1], "duplicate": True})
    session_id = secrets.token_hex(6)
    key = f"{norm(path)}::{session_id}"
    if rid:
        _OPEN_REQS[rid] = (time.time(), key, norm(path))
    provider = (body.get("provider") or BACKEND or "claude").strip().lower()
    if provider not in {"claude", "codex", "antigravity"}:
        provider = "claude"
    # Nome opcional da aba definido na criação (senão usa o nome da pasta)
    label = (body.get("label") or "").strip()
    remember = bool(body.get("remember"))
    dirty = False
    if label:
        S.labels[key] = label
        dirty = True
    if remember:
        # lembra (ou limpa) o nome padrão para este projeto
        if label:
            S.labels[norm(path)] = label
        else:
            S.labels.pop(norm(path), None)
        dirty = True
    if dirty:
        save_labels(S.labels)
    # Vínculo aba→grupo gravado no backend já na criação (sobrevive a reload).
    group_id = body.get("group_id")
    if isinstance(group_id, str) and group_id:
        assign_tab_to_group(key, group_id)
    if provider == "claude" and not _claude_cli_available():
        # Sem Claude Code nao ha aba: avisa AGORA, com o motivo e o proximo passo.
        from claude_agent_sdk import CLINotFoundError
        _OPEN_REQS.pop(rid, None)       # P10.1.26.1: não houve aba; repetir o mesmo pedido não pode devolver uma chave inexistente
        return _fail(409, exc=CLINotFoundError("Claude Code not found"))
    # Modelo da aba nova: o escolhido no modal (se válido) ou o padrão do usuário.
    # Gravado JÁ na criação, para a aba nunca depender de um padrão que mude depois.
    model_warning = None
    chosen_model = None
    if provider == "claude":
        req_model = (body.get("model") or "").strip()
        if req_model and _model_is_known(req_model):
            chosen_model = req_model
        else:
            chosen_model, model_warning = await resolve_default_model(
                _request_user_sync(request))
        now = time.time()
        S.session_meta.setdefault(key, {"created_at": now, "last_active": now, "path": path,
                                        "name": "", "first_message": None})["claude_model"] = chosen_model
        mark_session_meta_dirty()
    tag = (body.get("tag") or "").strip()
    if tag in TAG_VALUES:
        S.tags[key] = tag
        save_tags(S.tags)
    asyncio.create_task(open_provider_session(path, session_id, provider))
    return JSONResponse({"ok": True, "key": key, "model": chosen_model, "model_warning": model_warning})


async def api_provider(request):
    """Alterna o agente de uma aba mantendo os IDs e históricos dos dois lados."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    provider = (body.get("provider") or "").strip().lower()
    if key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if provider not in {"claude", "codex"}:
        return JSONResponse({"error": "provedor invalido"}, status_code=400)
    if S.busy.get(key):
        return JSONResponse({"error": "interrompa a resposta atual antes de trocar"}, status_code=409)
    current = provider_for_key(key)
    if current == provider:
        return JSONResponse({"ok": True, "provider": provider})
    cwd = S.paths[key]
    session_id = key.rsplit("::", 1)[-1] if "::" in key else None
    await _detach_provider_client(key)
    _set_provider(key, provider)
    # Na primeira mensagem após a troca, o novo agente recebe o contexto visual
    # recente. A sessão nativa do agente anterior continua persistida.
    S.pending_context[key] = True
    await open_provider_session(cwd, session_id, provider)
    if key not in S.clients or provider_for_key(key) != provider:
        # Se o novo SDK não abrir (login ausente, instalação incompleta etc.),
        # restaura o agente anterior para a aba não ficar inutilizável.
        _set_provider(key, current)
        await open_provider_session(cwd, session_id, current)
        S.pending_context[key] = True
        return JSONResponse(
            {"error": f"nao foi possivel abrir {_provider_label(provider)}; {_provider_label(current)} foi restaurado"},
            status_code=503,
        )
    S.pending_context[key] = True
    emit(key, {"type": "sys", "text": f"⇄ Agora usando {_provider_label(provider)}. O outro agente permanece salvo."})
    save_open_tabs()
    model = (CODEX_MODEL or "Codex") if provider == "codex" else CLAUDE_MODEL
    broadcast({"type": "provider_changed", "key": key, "provider": provider,
               "model": model})
    return JSONResponse({"ok": True, "provider": provider})


_WIN_RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL", *("COM%d" % i for i in range(1, 10)), *("LPT%d" % i for i in range(1, 10))}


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


def _valid_folder_name(name):
    return not (any(sep in name for sep in ("/", "\\")) or name in (".", "..") or ".." in name
                or any(c in name for c in ':*?"<>|') or any(ord(c) < 32 for c in name)
                or name[-1] in ". " or name.split(".")[0].upper() in _WIN_RESERVED_NAMES)


def _folder_err(code, msg, status):
    return JSONResponse({"ok": False, "code": code, "error": msg}, status_code=status)


async def api_create_folder(request):
    """Cria uma pasta nova dentro de um diretorio pai.
    Erros voltam sempre em JSON com `code` (estavel) e `error` (texto em portugues para mostrar)."""
    if not authed(request):
        return _folder_err("forbidden", "Sessão expirada. Entre de novo no Órbita.", 403)
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError("corpo invalido")
    except Exception:
        return _folder_err("bad_request", "O pedido para criar a pasta veio incompleto. Tente de novo.", 400)
    parent = str(body.get("parent_path") or "").strip()
    if not parent:
        parent = SCAN_ROOTS[0] if SCAN_ROOTS else (PROJECT_FOLDERS[0] if PROJECT_FOLDERS else "")
    name = str(body.get("name") or "").strip()
    if not name:
        return _folder_err("empty_name", "Informe o nome da pasta.", 400)
    # Nome invalido: separadores, '..', caracteres proibidos no Windows, ponto/espaco no fim, nomes reservados.
    if not _valid_folder_name(name) or _fbr.blocked_name(name):
        return _folder_err("invalid_name",
                           "Nome inválido: não use / \\ : * ? \" < > |, termine com ponto nem use nomes reservados do Windows.", 400)
    if not parent:
        return _folder_err("no_parent", "Não foi possível determinar a pasta onde criar. Escolha uma pasta de projetos.", 400)
    if not os.path.isabs(parent):
        return _folder_err("relative_path", "O caminho precisa ser completo (por exemplo C:\\Projetos), não relativo.", 400)
    if _fbr.unsafe_path(parent) or _fbr.hidden(parent, _allowed_open_roots(), _fbr.Guard()) or not os.path.isdir(parent):
        return _folder_err("parent_missing", "A pasta onde criar não existe mais: " + parent, 400)
    # Seguranca: so permite criar dentro dos diretorios de projetos conhecidos.
    if not _folder_creation_allowed(parent):
        return _folder_err("not_allowed", "Esse local não está nas suas pastas permitidas. "
                           "Adicione-o em Configurações > Pastas de projetos e tente de novo.", 403)
    new_path = os.path.join(parent, name)
    if os.path.exists(new_path):
        return _folder_err("exists", "Já existe uma pasta com esse nome.", 409)
    try:
        os.makedirs(new_path)
    except PermissionError:
        return _folder_err("permission", "Sem permissão para criar pasta nesse local.", 403)
    except FileExistsError:
        return _folder_err("exists", "Já existe uma pasta com esse nome.", 409)
    except OSError as e:
        log.warning("create_folder falhou em %s: %s", new_path, e)
        return _folder_err("os_error", "O sistema não conseguiu criar a pasta (%s)." % (e.strerror or e), 500)
    return JSONResponse({"ok": True, "path": new_path, "warning": ephemeral_warning(new_path)})


# ── P61: clonar repositório ao criar pasta ─────────────────────────────────
_CLONE_JOBS = {}


async def api_clone(request):
    """Inicia o clone em segundo plano; o progresso sai em GET /api/clone/status?id=."""
    from cw import gitclone as _gc
    if not authed(request):
        return _folder_err("forbidden", "Sessão expirada. Entre de novo no Órbita.", 403)
    try:
        body = await request.json()
        if not isinstance(body, dict):
            raise ValueError
    except Exception:
        return _folder_err("bad_request", "O pedido para clonar veio incompleto. Tente de novo.", 400)
    try:
        url = _gc.validate_url(body.get("url"))
        branch = _gc.validate_branch(body.get("branch"))
    except _gc.CloneError as e:
        return _folder_err(e.code, e.message, 400)
    parent = str(body.get("parent_path") or "").strip()
    if not parent:
        parent = SCAN_ROOTS[0] if SCAN_ROOTS else (PROJECT_FOLDERS[0] if PROJECT_FOLDERS else "")
    name = str(body.get("name") or "").strip() or _gc.suggest_name(url)
    if not name:
        return _folder_err("empty_name", "Informe o nome da pasta.", 400)
    if not _valid_folder_name(name) or _fbr.blocked_name(name):
        return _folder_err("invalid_name",
                           "Nome inválido: não use / \\ : * ? \" < > |, termine com ponto nem use nomes reservados do Windows.", 400)
    if not parent or not os.path.isabs(parent):
        return _folder_err("relative_path", "O caminho precisa ser completo (por exemplo /home/orbita), não relativo.", 400)
    if not os.path.isdir(parent):
        return _folder_err("parent_missing", "A pasta onde criar não existe mais: " + parent, 400)
    if not _folder_creation_allowed(parent):
        return _folder_err("not_allowed", "Esse local não está nas suas pastas permitidas. "
                           "Adicione-o em Configurações > Pastas de projetos e tente de novo.", 403)
    dest = os.path.join(parent, name)
    if os.path.exists(dest):
        return _folder_err("exists", "Já existe uma pasta com esse nome.", 409)
    if not _gc.git_path():
        job = _gc.CloneJob("x", url, dest, branch)
        await _gc.run_clone(job)
        return _folder_err(job.code, job.error, 409)
    for jid in [j for j, v in _CLONE_JOBS.items() if time.time() - v.created > 3600]:
        _CLONE_JOBS.pop(jid, None)
    if any(j.dest == dest and j.status == "running" for j in _CLONE_JOBS.values()):
        return _folder_err("exists", "Já existe um clone em andamento para essa pasta.", 409)
    job = _gc.CloneJob(secrets.token_hex(6), url, dest, branch)
    _CLONE_JOBS[job.id] = job
    job.task = asyncio.create_task(_gc.run_clone(job))
    return JSONResponse({"ok": True, "id": job.id, "path": dest, "warning": ephemeral_warning(dest)})


async def api_clone_status(request):
    if not authed(request):
        return _folder_err("forbidden", "Sessão expirada. Entre de novo no Órbita.", 403)
    job = _CLONE_JOBS.get(request.query_params.get("id") or "")
    if not job:
        return _folder_err("not_found", "Esse clone não existe mais.", 404)
    return JSONResponse({"ok": True, **job.public()})


async def api_open_folder(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    if not path or not os.path.isdir(path):
        return JSONResponse({"error": "pasta invalida"}, status_code=400)
    subprocess.Popen(["explorer", path], **NOWIN)
    return JSONResponse({"ok": True})


async def api_project_rename(request):
    """P34: define (ou, com name vazio, restaura) o nome de EXIBICAO de um projeto, por caminho.
    So grava no banco do app; a pasta no disco NUNCA e renomeada."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    path = (body.get("path") or "").strip()
    name = " ".join((body.get("name") or "").split())[:PROJECT_NAME_MAX]
    if not path:
        return JSONResponse({"error": "caminho obrigatorio"}, status_code=400)
    pkey = norm(path)
    real = project_folder_name(path)
    if name and name != real:
        S.project_names[pkey] = name
    else:
        S.project_names.pop(pkey, None)    # vazio ou igual a pasta = restaurar nome original
    if not save_project_names(S.project_names):
        return JSONResponse({"error": "nao foi possivel salvar"}, status_code=500)
    display = project_display_name(path)
    broadcast({"type": "project_renamed", "path": pkey, "name": display, "folder_name": real,
               "renamed": pkey in S.project_names})
    # abas deste projeto sem nome proprio passam a mostrar o nome de exibicao
    for k, kp in list(S.paths.items()):
        if norm(kp) == pkey and k not in S.labels:
            broadcast({"type": "rename", "key": k, "name": proj_name_for_key(k)})
    return JSONResponse({"ok": True, "name": display, "folder_name": real,
                         "renamed": pkey in S.project_names})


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
    remember = bool(body.get("remember"))
    if not key or key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if label:
        S.labels[key] = label
    else:
        S.labels.pop(key, None)  # remove label -> volta ao nome da pasta
    if remember:
        # lembra (ou limpa) o nome padrão do projeto desta aba
        proj = norm(S.paths.get(key, ""))
        if proj:
            if label:
                S.labels[proj] = label
            else:
                S.labels.pop(proj, None)
    save_labels(S.labels)
    name = proj_name_for_key(key)
    broadcast({"type": "rename", "key": key, "name": name})
    return JSONResponse({"ok": True, "name": name})


# Remove sequências ANSI (cores/controle) — usado no caminho do chat.
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")


async def run_shell_cmd(cmd: str, path: str, key: str = None):
    if not UPDATE_GATE.admit():
        return emit(key if key is not None else norm(path), {"type": "error", "text": UPDATE_FROZEN_MSG, "recoverable": True})
    try:
        return await _run_shell_cmd_impl(cmd, path, key)
    finally:
        UPDATE_GATE.release()


async def _run_shell_cmd_impl(cmd: str, path: str, key: str = None):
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
            **NOWIN)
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
    if not UPDATE_GATE.admit():
        return term_push(key, slot, "exit", "⚠️ " + UPDATE_FROZEN_MSG)
    try:
        return await _run_terminal_cmd_impl(cmd, path, key, slot)
    finally:
        UPDATE_GATE.release()


async def _run_terminal_cmd_impl(cmd: str, path: str, key: str, slot: str = "main"):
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
            **NOWIN)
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
                           capture_output=True, check=False, **NOWIN)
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
        "pipeline_prompts": data.get("pipeline_prompts", {}),
        "project_context": data.get("project_context", ""),
        "project_context_enabled": data.get("project_context_enabled", True),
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
    raw_pp = body.get("pipeline_prompts")
    pipeline_prompts = {}
    if isinstance(raw_pp, dict):
        allowed_keys = {"implement", "suggest", "retry", "howToTest", "finalize", "nextRound"}
        for k, v in raw_pp.items():
            if k in allowed_keys and isinstance(v, str):
                pipeline_prompts[k] = v[:4000]
    project_context = str(body.get("project_context") or "")[:20000]
    existing = S.project_notes.get(npath, {})
    # Flag liga/desliga do contexto-base (mantém o texto). Default True; preserva se ausente.
    if "project_context_enabled" in body:
        ctx_enabled = bool(body.get("project_context_enabled"))
    else:
        ctx_enabled = bool(existing.get("project_context_enabled", True))
    S.project_notes[npath] = {
        "notes": notes,
        "shortcuts": shortcuts,
        "pipeline_prompts": pipeline_prompts or existing.get("pipeline_prompts", {}),
        "project_context": project_context,
        "project_context_enabled": ctx_enabled,
    }
    save_project_notes(S.project_notes)
    saved = S.project_notes[npath]
    broadcast({"type": "project_notes", "path": npath, "notes": notes, "shortcuts": shortcuts,
               "pipeline_prompts": saved["pipeline_prompts"], "project_context": project_context,
               "project_context_enabled": ctx_enabled})
    return JSONResponse({"ok": True, "npath": npath, "notes": notes, "shortcuts": shortcuts,
                         "pipeline_prompts": saved["pipeline_prompts"], "project_context": project_context,
                         "project_context_enabled": ctx_enabled})


# ── Órbita Brain: helpers de projeto (o antigo Brain Connect foi removido no P10.1.1) ───────────
def _brain_project_ok(path):
    """Projeto conhecido (aba aberta) ou dentro das pastas permitidas; nunca pastas do próprio Órbita."""
    if not path or not isinstance(path, str):
        return False
    np_ = norm(path)
    if any(norm(p) == np_ for p in S.paths.values()):
        return True
    try:
        if _folders.is_never_listed(path, _protected_paths()):
            return False
        return any(_folders.within(path, r) for r in _allowed_open_roots())
    except Exception:
        return False


def _brain_name_default(path):
    return project_display_name(path) or os.path.basename(str(path).rstrip("/\\")) or "Projeto"



async def api_fixed_context_preview(request):
    """GET /api/fixed-context-preview?key=<key>  →  {preview, summary, chars}
    Mostra exatamente o bloco de contexto fixo que será injetado (vars resolvidas)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    preview = _build_fixed_context_prefix(key, backend_type="claude") if key else ""
    return JSONResponse({
        "preview": preview,
        "summary": _fixed_context_summary(key) if (key and preview) else "",
        "chars": len(preview),
    })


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
    if model_filter not in ("all", "claude", "codex", "gemini"):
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
    """P10.1.26: a mensagem aceita (`received`) NUNCA fica presa se algo falhar no preparo: vira `failed` com o motivo,
    o navegador recebe o erro (e restaura o texto) e a aba segue livre."""
    try:
        return await _api_send_impl(request)
    except Exception as e:
        log.exception("erro api_send")
        mid = getattr(getattr(request, "state", None), "run_msg_id", None)
        key = ""
        try:
            key = ((await request.json()).get("key") or "").strip()
        except Exception:
            pass
        if mid:
            _fail_prestart(key, mid, "send_error",
                           "O Órbita não conseguiu preparar o envio (%s). Sua mensagem NÃO foi enviada." % (str(e)[:160] or type(e).__name__), e)
        return JSONResponse({"ok": False, "code": "send_error", "state": "failed", "msg_id": mid or "", "recoverable": True,
                             "error": "O Órbita não conseguiu preparar o envio. Sua mensagem NÃO foi enviada (o texto volta ao campo)."},
                            status_code=500)


async def _api_send_impl(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    text = (body.get("text") or "").strip()
    key = (body.get("key") or "").strip()
    # Formato novo: attachments=[{path, name, mode}]. Retrocompat: file_paths / file_path (modo 'file').
    raw_attachments = body.get("attachments")
    norm_attachments = []
    if isinstance(raw_attachments, list):
        for a in raw_attachments:
            if not isinstance(a, dict):
                continue
            p = str(a.get("path") or "").strip()
            if not p:
                continue
            _m = a.get("mode")
            _m = _m if _m in ("text", "file", "file_summary") else "file"
            norm_attachments.append({
                "path": p,
                "name": str(a.get("name") or os.path.basename(p)),
                "mode": _m,
            })
    else:
        file_paths = body.get("file_paths") or []
        if not isinstance(file_paths, list):
            file_paths = []
        single = (body.get("file_path") or "").strip()
        if single:
            file_paths = [single] + file_paths
        for fp in (str(x).strip() for x in file_paths):
            if fp:
                norm_attachments.append({"path": fp, "name": os.path.basename(fp), "mode": "file"})

    # P10.1.43: anexo so vem do upload/colar/URL (pasta temporaria). Um caminho qualquer do PC seria lido
    # para o chat e movido ou apagado da origem.
    for a in norm_attachments:
        if _fbr.unsafe_path(a["path"]) or not _is_within(UPLOAD_TMP_DIR, a["path"]):
            return JSONResponse({"ok": False, "code": "attachment_not_found", "state": "rejected",
                                 "error": "Anexo não encontrado; a mensagem NÃO foi enviada. Anexe o arquivo de novo."},
                                status_code=404)
    # Órbita P1.1: NUNCA confirmar o que o backend nao recebeu. Antes, chave desconhecida (aba fechada,
    # Orbita reiniciado) devolvia {"ok": true} e a mensagem sumia sem erro.
    if not key or key not in S.paths:
        return JSONResponse({"ok": False, "code": "session_not_found", "state": "rejected",
                             "error": "Esta sessão não existe mais neste Órbita (ele pode ter sido reiniciado). "
                                      "Reabra o projeto; a mensagem NÃO foi enviada."}, status_code=404)
    if not text and not norm_attachments:
        return JSONResponse({"ok": False, "code": "empty", "state": "rejected",
                             "error": "mensagem vazia"}, status_code=400)
    # Idempotencia: o navegador repete a requisicao em caso de timeout; o mesmo msg_id nao duplica.
    _rec, _dup = RUNS.accept(key, str(body.get("msg_id") or ""))
    if _dup:
        return JSONResponse({"ok": True, "duplicate": True, "msg_id": _rec["msg_id"],
                             "run_id": _rec["run_id"], "state": _rec["state"]})
    try:
        request.state.run_msg_id = _rec["msg_id"]
    except Exception:
        pass
    _lk = S.send_locks.get(key)
    if (_lk is not None and _lk.locked()) or S.busy.get(key):
        _run_state(key, _rec["msg_id"], "queued", wait=_wait_reason(key))
    _ack = {"ok": True, "msg_id": _rec["msg_id"], "run_id": _rec["run_id"], "state": _rec["state"],
            "wait": _rec.get("wait") or ""}

    path = S.paths[key]
    session_id = key.rsplit("::", 1)[-1] if "::" in key else "sessao"
    max_attach_bytes = ATTACHMENT_MAX_MB * 1024 * 1024

    # Monta texto para o agente (user + bloco de anexos + textos do modo "Só o texto").
    file_parts = []        # texto do usuário
    text_mode_parts = []   # conteúdo extraído (modo "Só o texto")
    summary_parts = []     # resumos (modo "Arquivo + resumo") (#5)
    block_items = []       # itens p/ o bloco [Anexos] (modo arquivo)
    file_names = []        # retrocompat (imagens inline antigas)
    tab_attachments = []   # metadados p/ o transcript (chips com ações)
    if text:
        file_parts.append(text)

    for att in norm_attachments:
        fp = att["path"]
        fname = os.path.basename(fp)
        ext = os.path.splitext(fname)[1].lower()
        mime = mimetypes.guess_type(fp)[0] or "application/octet-stream"
        if att["mode"] == "text":
            # Comportamento antigo: extrai texto inline.
            file_names.append(fname)
            text_mode_parts.append(_extract_file_content(fp, fname, mime))
            is_image = mime.startswith("image/") or ext in _IMG_EXTS
            if is_image:
                try:
                    import shutil as _shutil
                    dest = os.path.join(ATTACH_DIR, fname)
                    if not os.path.exists(dest):
                        _shutil.copy2(fp, dest)
                except OSError:
                    pass
            else:
                try:
                    os.remove(fp)
                except OSError:
                    pass
            continue

        # Modo ARQUIVO (padrão) e ARQUIVO + RESUMO: grava no projeto. (#5)
        try:
            if os.path.exists(fp) and os.path.getsize(fp) > max_attach_bytes:
                emit(key, {"type": "error",
                           "text": f"❌ Anexo '{att['name']}' excede o limite de "
                                   f"{max_attach_bytes // (1024*1024)} MB — não enviado."})
                try:
                    os.remove(fp)
                except OSError:
                    pass
                continue
            ok, motivo = _sniff_type(fp, ext)
            if not ok:
                emit(key, {"type": "error",
                           "text": f"❌ Anexo '{att['name']}' rejeitado: {motivo}."})
                try:
                    os.remove(fp)
                except OSError:
                    pass
                continue
            # Extrai o resumo ANTES de mover (modo com resumo).
            summary_text = None
            if att["mode"] == "file_summary":
                try:
                    extracted = _extract_file_content(fp, fname, mime)
                    summary_text = extracted[:4000]
                    if len(extracted) > 4000:
                        summary_text += "\n[... resumo truncado; leia o arquivo para o conteúdo completo ...]"
                except Exception:
                    summary_text = None
            meta = _store_attachment(path, session_id, fp, att["name"])
        except (ValueError, OSError) as e:
            emit(key, {"type": "error", "text": f"❌ Falha ao salvar anexo '{att['name']}': {e}"})
            continue
        _ensure_gitignore(path)
        block_items.append(meta)
        if summary_text:
            summary_parts.append(f"[Prévia de {meta['rel']}]\n{summary_text}")
        tab_attachments.append({"name": meta["name"], "rel": meta["rel"],
                                "size": meta["size"], "type": meta["type"],
                                "mode": att["mode"]})

    parts = list(file_parts)
    block = _build_attachments_block(block_items)
    if block:
        parts.append(block)
    parts.extend(summary_parts)
    parts.extend(text_mode_parts)
    agent_text = "\n\n".join(parts)

    # Comando shell: mensagens começando com "!" rodam direto no terminal
    if text.startswith("!"):
        if len(text) > 500:
            return JSONResponse({"error": "comando muito longo (max 500 chars)"}, status_code=400)
        cmd = text[1:].strip()
        log.warning("shell-cmd key=%s cmd=%r", key, text)
        if cmd:
            asyncio.create_task(run_shell_cmd(cmd, path, key=key))
        RUNS.set_state(_rec["msg_id"], "done")
        return JSONResponse(dict(_ack, state="done"))

    if text:
        record_prompt(norm(path), path, text, session_key=key)

    if agent_text:
        provider = provider_for_key(key)
        _att = tab_attachments or None
        def _fin(t, _mid=_rec["msg_id"], _k=key):
            if (RUNS.get(_mid) or {}).get("state") in ("done", "failed", "cancelled", "unknown"):
                return                      # P10.1.26: já encerrada (ex.: cancelada pelo usuário antes de iniciar)
            _run_state(_k, _mid, "failed" if (t.cancelled() or t.exception()) else "done")
        if provider == "antigravity":
            _t = asyncio.create_task(run_send_antigravity(agent_text, key, file_names=file_names or None, attachments=_att))
            _t.add_done_callback(_fin)
        elif provider == "codex":
            _t = asyncio.create_task(run_send_codex(agent_text, key, file_names=file_names or None, attachments=_att))
            _t.add_done_callback(_fin)
        else:
            _t = asyncio.create_task(run_send(agent_text, key, file_names=file_names or None, attachments=_att,
                                              extra_emit={"msg_id": _rec["msg_id"], "run_id": _rec["run_id"]}))
        _track_send_task(_t, _rec["msg_id"], text, norm_attachments)
    else:
        RUNS.set_state(_rec["msg_id"], "failed", "empty")
        return JSONResponse({"ok": False, "code": "empty", "state": "rejected", "error": "nada para enviar"},
                            status_code=400)
    return JSONResponse(_ack)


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


def _is_root() -> bool:
    """True se rodando como root/sudo. No Windows não existe esse conceito."""
    getuid = getattr(os, "getuid", None)
    return getuid is not None and getuid() == 0


def _sdk_mode_for_state(key: str = None) -> str:
    """Retorna o permission_mode do SDK baseado no estado atual (plan/auto).
    Se key for fornecida, leva em conta o plan mode por aba."""
    if key is not None and key in S.plan_tabs:
        return "plan"
    if not S.auto_on:
        return "default"
    mode = {"perguntar": "default", "edicoes": "acceptEdits", "tudo": "bypassPermissions"}.get(S.auto_level, "default")
    # bypassPermissions é bloqueado pelo Claude CLI quando rodando como root/sudo
    if mode == "bypassPermissions" and _is_root():
        mode = "acceptEdits"
    return mode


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


async def api_history_migration(request):
    """Relatório da migração de histórico legado → store durável (mostra na UI). (#2)"""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    rep = getattr(S, "history_migration", None) or {}
    return JSONResponse({"ok": True, "report": rep})


# ── Histórico paginado (carregar mensagens anteriores) ──────────────────────
async def api_history(request):
    """Itens anteriores a `before_seq` (scroll infinito pra cima). (BUG 1)
    GET /api/history?key=&before_seq=&limit="""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    if not key:
        return JSONResponse({"error": "key ausente"}, status_code=400)
    try:
        before_seq = int(request.query_params.get("before_seq") or 0)
    except ValueError:
        before_seq = 0
    try:
        limit = int(request.query_params.get("limit") or 40)
    except ValueError:
        limit = 40
    limit = max(1, min(limit, 200))
    if before_seq <= 0:
        # sem cursor: devolve o tail (comportamento do hello)
        items = _history_tail(key, limit)
    else:
        items = _history_before(key, before_seq, limit)
    first_seq = items[0].get("seq") if items else None
    has_more = bool(first_seq and isinstance(first_seq, int) and first_seq > 1)
    return JSONResponse({"ok": True, "items": items, "has_more": has_more,
                         "first_user": _history_first_user(key)})


# ── Fila de mensagens sincronizada (por aba, no servidor) (BUG 2) ───────────
def _queue_broadcast(key):
    broadcast({"type": "queue", "key": key, "queue": S.queues.get(key, []),
               "version": S.queue_versions.get(key, 0), "held": S.queue_hold.get(key)})


def _queue_persist_and_sync(key):
    S.queue_versions[key] = S.queue_versions.get(key, 0) + 1   # versiona p/ #13
    save_queues(S.queues)
    _queue_broadcast(key)


async def api_queue_add(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    text = (body.get("text") or "").strip()
    if not key or not text:
        return JSONResponse({"error": "key e text obrigatorios"}, status_code=400)
    q = S.queues.setdefault(key, [])
    # Dedupe acidental: mesmo texto adicionado nos últimos 3s (dois dispositivos). (#3)
    now = time.time()
    dup = next((x for x in q if x.get("text") == text and now - (x.get("created_at") or 0) < 3), None)
    if dup:
        return JSONResponse({"ok": True, "item": dup, "queue": q, "deduped": True})
    item = {
        "id": secrets.token_hex(8),
        "text": text,
        "attachments": body.get("attachments") or [],
        "created_at": now,
        "device": (body.get("device") or "").strip()[:40],
    }
    q.append(item)
    _queue_persist_and_sync(key)
    return JSONResponse({"ok": True, "item": item, "queue": q})


async def api_queue_remove(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    item_id = (body.get("id") or "").strip()
    q = S.queues.get(key, [])
    S.queues[key] = [x for x in q if x.get("id") != item_id]
    _queue_persist_and_sync(key)
    return JSONResponse({"ok": True, "queue": S.queues.get(key, [])})


async def api_queue_reorder(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    order = body.get("order") or []  # lista de ids na nova ordem
    # Conflito de reorder concorrente: se o cliente mandou base_version e ela já
    # está obsoleta, rejeita e re-sincroniza (sem perder a mudança do outro). (#13)
    base_version = body.get("base_version")
    cur_version = S.queue_versions.get(key, 0)
    if base_version is not None and base_version != cur_version:
        _queue_broadcast(key)
        return JSONResponse({"ok": False, "stale": True, "queue": S.queues.get(key, []),
                             "version": cur_version}, status_code=409)
    q = S.queues.get(key, [])
    by_id = {x.get("id"): x for x in q}
    new_q = [by_id[i] for i in order if i in by_id]
    # preserva itens não listados (ao final, por segurança)
    new_q += [x for x in q if x.get("id") not in set(order)]
    S.queues[key] = new_q
    _queue_persist_and_sync(key)
    return JSONResponse({"ok": True, "queue": new_q})


async def api_queue_clear(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    S.queues.pop(key, None)
    _queue_persist_and_sync(key)
    return JSONResponse({"ok": True, "queue": []})


async def api_queue_migrate(request):
    """Importa itens do localStorage de um dispositivo sem duplicar (por texto+ordem)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    items = body.get("items") or []
    if not key or not isinstance(items, list):
        return JSONResponse({"error": "key/items invalidos"}, status_code=400)
    existing = S.queues.setdefault(key, [])
    # Snapshot dos textos JÁ no servidor — só evitamos re-subir o que o servidor já tem;
    # duplicatas intencionais DENTRO da lista local são preservadas. (#10)
    server_texts = {x.get("text") for x in existing}
    added = 0
    for it in items:
        txt = (it if isinstance(it, str) else it.get("text") or "").strip()
        if not txt or txt in server_texts:
            continue
        existing.append({"id": secrets.token_hex(8), "text": txt,
                         "attachments": (it.get("attachments") if isinstance(it, dict) else []) or [],
                         "created_at": time.time(),
                         "device": (body.get("device") or "").strip()[:40]})
        added += 1
    if added:
        _queue_persist_and_sync(key)
    return JSONResponse({"ok": True, "added": added, "queue": S.queues.get(key, [])})


async def api_queue_send(request):
    """Remove UM item da fila de forma ATÔMICA e o envia ao Claude. Evita que dois
    dispositivos enviem o mesmo item (lock por aba + remoção antes do envio). (BUG 2)"""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    item_id = (body.get("id") or "").strip()  # opcional; senão usa o primeiro
    if not key or key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if key in S.queue_hold:
        return JSONResponse({"ok": False, "held": True, "sent": None, "queue": S.queues.get(key, []),
                             "reason": S.queue_hold[key].get("reason", ""),
                             "error": "A fila está retida depois de uma recuperação: decida se quer continuar."}, status_code=409)
    lock = S.send_locks.setdefault(key, asyncio.Lock())
    async with lock:
        q = S.queues.get(key, [])
        if not q:
            return JSONResponse({"ok": True, "sent": None, "queue": []})
        if item_id:
            idx = next((i for i, x in enumerate(q) if x.get("id") == item_id), None)
            if idx is None:
                # já foi enviado por outro dispositivo
                return JSONResponse({"ok": True, "sent": None, "queue": q})
        else:
            idx = 0
        item = q.pop(idx)
        S.queues[key] = q
        _queue_persist_and_sync(key)
    # Fora do lock: dispara o envio. Se o envio FALHAR, devolve o item à fila
    # (não "engole" a mensagem). (#4)
    text = item.get("text") or ""
    atts = item.get("attachments") or None
    provider = provider_for_key(key)
    # P10.1.26: identidade persistente por tentativa (`q_<item>_<n>`): clique/aparelho repetido não duplica, e o desfecho REAL
    # (iniciou ou não) decide se o item volta à fila — antes, um envio que falhava SEM exceção (sem cliente, CLI incompatível) sumia dela.
    item["attempts"] = int(item.get("attempts") or 0) + 1
    qmid = "q_%s_%d" % (item.get("id"), item["attempts"]) if provider not in ("antigravity", "codex") else None
    qrec = None
    if qmid:
        qrec, qdup = RUNS.accept(key, qmid)
        if qdup:
            return JSONResponse({"ok": True, "sent": None, "duplicate": True, "queue": S.queues.get(key, [])})
        if S.busy.get(key) or (S.send_locks.get(key) is not None and S.send_locks[key].locked()):
            _run_state(key, qmid, "queued", wait=_wait_reason(key))

    def _restore(why):
        S.queues.setdefault(key, []).insert(0, item)
        _hold_queue(key, why)
        _queue_persist_and_sync(key)

    async def _send_or_restore():
        try:
            if provider == "antigravity":
                await run_send_antigravity(text, key, attachments=atts)
            elif provider == "codex":
                await run_send_codex(text, key, attachments=atts)
            else:
                await run_send(text, key, attachments=atts, extra_emit={"msg_id": qmid, "run_id": qrec["run_id"]})
                rec = RUNS.get(qmid) or {}
                if rec.get("state") == "failed" and not rec.get("started_at"):
                    # não iniciou: nada foi executado -> o item volta ao topo e a fila fica RETIDA até o usuário decidir
                    log.warning("envio da fila não iniciou (%s: %s); devolvendo item", key, rec.get("error"))
                    _restore("o envio não iniciou (%s); o item voltou ao topo da fila" % (rec.get("error") or "falha"))
        except Exception as e:
            log.warning("envio da fila falhou (%s); devolvendo item: %r", key, e)
            _restore("o envio falhou (%s)" % (str(e)[:100] or type(e).__name__))

    _tq = asyncio.create_task(_send_or_restore())
    if qmid:
        _track_send_task(_tq, qmid, text, atts)
    return JSONResponse({"ok": True, "sent": item, "queue": S.queues.get(key, []), "msg_id": qmid or ""})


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


# ── P44: editar mensagem enviada (fork real da sessao do Claude + versoes 1/2) ──
# O Claude Agent SDK tem `fork_session(session_id, up_to_message_id=...)`, que copia o
# transcript ate uma mensagem para uma sessao nova. A edicao forka a sessao logo ANTES da
# mensagem editada, retoma a copia e envia o texto novo. A sessao original fica intacta
# (versao anterior). Cada versao guarda a sessao do Claude e as faixas de `seq` do historico
# duravel que lhe pertencem; o que e de versao inativa fica oculto em _history_iter.
def _edits_payload(key):
    out = []
    for g in (S.session_meta.get(key) or {}).get("edits") or []:
        if g.get("stale"):
            continue
        vs = g.get("versions") or []
        a = g.get("active", 0)
        if not vs or a >= len(vs):
            continue
        out.append({"gid": g.get("gid"), "active": a, "total": len(vs), "anchor": vs[a].get("uid")})
    return out


def _edit_rebuild_transcript(key):
    """Recarrega o cache em memoria so com o conteudo visivel (versao ativa)."""
    vis = [x for x in _history_iter(key) if x.get("type") in _HISTORY_PERSIST_TYPES]
    S.transcripts[key] = _smart_truncate(vis, MAX_TRANSCRIPT_ITEMS)
    mark_transcripts_dirty()


def _edit_broadcast_load(key):
    cwd = S.paths.get(key, "")
    broadcast({"type": "load", "key": key, "path": cwd, "name": S.session_meta.get(key, {}).get("name"),
               "busy": S.busy.get(key, False), "items": _hello_items(key), **_hello_history_meta(key),
               "project_quick_prompts": project_quick_prompts_for(cwd)})


def _edit_user_text(msg):
    """Texto de um SessionMessage 'user' que e prompt de verdade (nao tool_result)."""
    m = getattr(msg, "message", None) or {}
    c = m.get("content") if isinstance(m, dict) else None
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        parts = [b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text"]
        if parts and not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return "\n".join(parts)
    return None


def _edit_locate_prev_uuid(sid, cwd, text, n_after):
    """(ok, prev_uuid|None, motivo). prev_uuid None = era a primeira mensagem da sessao."""
    from claude_agent_sdk import get_session_messages
    msgs = get_session_messages(sid, directory=cwd)
    if not msgs:
        return False, None, "transcript do Claude nao encontrado"
    t = (text or "").strip()
    prompts = []
    for i, m in enumerate(msgs):
        if m.type != "user":
            continue
        tx = _edit_user_text(m)
        if tx is not None:
            prompts.append((i, tx.strip()))
    cands = [i for i, tx in prompts if tx.endswith(t)] or [i for i, tx in prompts if t[:200] in tx]
    if len(cands) <= n_after:
        return False, None, "nao achei essa mensagem na sessao do Claude"
    idx = cands[-1 - n_after]
    return True, (msgs[idx - 1].uuid if idx > 0 else None), ""


def _edit_find_item(key, item_id):
    for it in _history_iter(key):
        if it.get("id") == item_id:
            return it
    return None


async def _edit_apply_session(key, new_sid):
    """Aponta a aba para a sessao `new_sid` do Claude (None = sessao nova) e reconecta."""
    meta = S.session_meta.setdefault(key, {})
    if new_sid:
        meta["claude_session_id"] = new_sid
    else:
        meta.pop("claude_session_id", None)
    save_session_meta(S.session_meta)
    client = await _reconnect_client(key)
    if client is None:
        raise RuntimeError("nao foi possivel reabrir a sessao do Claude")


def _edit_close_active(g, key, boundary):
    v = g["versions"][g["active"]]
    cur = (S.session_meta.get(key) or {}).get("claude_session_id")
    v["sid"] = cur
    if v.get("open_from") is not None:
        v.setdefault("segs", []).append([v["open_from"], boundary - 1])
        v["open_from"] = None


async def api_edit_message(request):
    """POST {key, id, text}: edita a mensagem `id` criando uma nova versao (fork da sessao)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    item_id = (body.get("id") or "").strip()
    text = (body.get("text") or "").strip()
    if not key or key not in S.paths or not item_id or not text:
        return JSONResponse({"error": "pedido invalido"}, status_code=400)
    if provider_for_key(key) != "claude":
        return JSONResponse({"error": "Editar mensagem so funciona em abas do Claude."}, status_code=400)
    if S.busy.get(key) or BG.active(key):
        return JSONResponse({"error": "O Claude esta trabalhando nesta aba. Aguarde ou interrompa antes de editar."},
                            status_code=409)
    cwd = S.paths[key]
    lock = S.send_locks.setdefault(key, asyncio.Lock())
    async with lock:
        item = _edit_find_item(key, item_id)
        if not item or item.get("type") != "user" or not isinstance(item.get("seq"), int):
            return JSONResponse({"error": "mensagem nao encontrada"}, status_code=404)
        meta = S.session_meta.setdefault(key, {})
        sid = meta.get("claude_session_id")
        if not sid:
            return JSONResponse({"error": "Esta aba ainda nao tem sessao do Claude para ramificar."}, status_code=409)
        groups = meta.setdefault("edits", [])
        g = next((x for x in groups if not x.get("stale") and x["versions"][x["active"]].get("uid") == item_id), None)
        orig_text = (item.get("text") or "").strip()
        n_after = sum(1 for x in _history_iter(key) if x.get("type") == "user"
                      and isinstance(x.get("seq"), int) and x["seq"] > item["seq"]
                      and (x.get("text") or "").strip() == orig_text)
        try:
            ok, prev, why = await asyncio.to_thread(_edit_locate_prev_uuid, sid, cwd, orig_text, n_after)
            if not ok:
                return JSONResponse({"error": f"Nao deu para ramificar: {why}."}, status_code=409)
            new_sid = None
            if prev:
                from claude_agent_sdk import fork_session
                res = await asyncio.to_thread(fork_session, sid, cwd, prev)
                new_sid = res.session_id
        except Exception as e:
            log.exception("edit_message: fork falhou")
            return JSONResponse({"error": f"Fork da sessao falhou: {e}"}, status_code=500)
        boundary = _history_next_seq(key)
        if g is None:
            g = {"gid": item_id, "active": 0,
                 "versions": [{"uid": item_id, "sid": sid, "segs": [], "open_from": item["seq"]}]}
            groups.append(g)
        _edit_close_active(g, key, boundary)
        new_id = secrets.token_hex(8)
        g["versions"].append({"uid": new_id, "sid": new_sid, "segs": [], "open_from": boundary})
        g["active"] = len(g["versions"]) - 1
        mark_session_meta_dirty()
        try:
            await _edit_apply_session(key, new_sid)
        except Exception as e:
            log.exception("edit_message: reconexao falhou")
            return JSONResponse({"error": str(e)}, status_code=500)
        _edit_rebuild_transcript(key)
        _edit_broadcast_load(key)
    record_prompt(norm(cwd), cwd, text, session_key=key)
    asyncio.create_task(run_send(text, key, extra_emit={"id": new_id}))
    return JSONResponse({"ok": True, "id": new_id})


async def api_edit_switch(request):
    """POST {key, gid, version}: alterna a versao ativa de uma mensagem editada."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    gid = (body.get("gid") or "").strip()
    try:
        target = int(body.get("version"))
    except (TypeError, ValueError):
        return JSONResponse({"error": "versao invalida"}, status_code=400)
    if not key or key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=400)
    if S.busy.get(key) or BG.active(key):
        return JSONResponse({"error": "O Claude esta trabalhando nesta aba."}, status_code=409)
    lock = S.send_locks.setdefault(key, asyncio.Lock())
    async with lock:
        meta = S.session_meta.get(key) or {}
        g = next((x for x in meta.get("edits") or [] if x.get("gid") == gid and not x.get("stale")), None)
        if g is None or not (0 <= target < len(g["versions"])):
            return JSONResponse({"error": "versao nao encontrada"}, status_code=404)
        if target != g["active"]:
            boundary = _history_next_seq(key)
            _edit_close_active(g, key, boundary)
            g["active"] = target
            v = g["versions"][target]
            v["open_from"] = boundary
            mark_session_meta_dirty()
            try:
                await _edit_apply_session(key, v.get("sid"))
            except Exception as e:
                log.exception("edit_switch: reconexao falhou")
                return JSONResponse({"error": str(e)}, status_code=500)
            _edit_rebuild_transcript(key)
            _edit_broadcast_load(key)
    return JSONResponse({"ok": True})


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
    provider = provider_for_key(key)
    await _detach_provider_client(key)
    S.busy[key] = False
    meta = S.session_meta.get(key, {})
    if provider == "codex":
        meta.pop("codex_thread_id", None)
    elif provider == "claude":
        meta.pop("claude_session_id", None)
        for _g in meta.get("edits") or []:
            _g["stale"] = True      # P44: sessoes das versoes nao existem mais; sem navegacao
    mark_session_meta_dirty()
    # 3) Zera o historico salvo deste projeto.
    S.transcripts[key] = [{"type": "sys",
                           "text": "🧹 Conversa limpa. Pode mandar sua mensagem."}]
    # 4) Abre uma sessao nova reusando o mesmo key (session_id extraído do key composto).
    session_id = key.split("::")[-1] if "::" in key else None
    await open_provider_session(cwd, session_id=session_id, provider=provider, reset=True)
    broadcast({"type": "busy", "busy": False, "key": key})
    return JSONResponse({"ok": True})


async def api_interrupt(request):
    """Compatível (navegador, Telegram, gateway): agora é o cancelamento CONFIÁVEL do P1.2 — com prazos, estados e
    operação única. Não marca a aba como livre só porque o pedido foi enviado; quem confirma é o fim real da execução."""
    return await api_exec_cancel(request)


def _closed_summary(rec):
    """Versão enxuta de um snapshot de aba fechada (para a UI)."""
    gid = rec.get("group_id")
    live_group = (S.groups.get("groups") or {}).get(gid) if gid else None
    path = rec.get("path") or ""
    return {
        "key": rec.get("key"),
        "name": rec.get("name") or os.path.basename(path.rstrip("\\/")) or path,
        "project_name": os.path.basename(path.rstrip("\\/")) or path,
        "path": path,
        "path_exists": os.path.isdir(path) if path else False,
        "group_id": gid,
        "group_name": (live_group or {}).get("name") or rec.get("group_name"),
        "group_color": (live_group or {}).get("color") or rec.get("group_color"),
        "group_exists": bool(live_group),
        "tag": rec.get("tag"),
        "icon": rec.get("icon"),
        "model": rec.get("model"),
        "provider": rec.get("provider") or "claude",
        "session_id": rec.get("session_id"),
        "closed_at": rec.get("closed_at"),
        "msg_count": rec.get("msg_count", 0),
        "last_msg": rec.get("last_msg", ""),
        "has_context": bool(rec.get("session_id") or rec.get("codex_thread_id")),
    }


def _closed_list_sorted():
    return sorted(S.closed_tabs.values(), key=lambda r: r.get("closed_at") or 0, reverse=True)


def _broadcast_closed_tabs():
    """Avisa todos os dispositivos da lista (últimas N) de abas fechadas."""
    broadcast({"type": "closed_tabs",
               "items": [_closed_summary(r) for r in _closed_list_sorted()[:CLOSED_BROADCAST_N]]})


def _snapshot_closed_tab(key, force=False):
    """Guarda tudo o que é preciso p/ reabrir a aba depois. Chamado ANTES de limpar o
    estado em memória. Abas vazias (sem conversa e sem sessão do SDK) não geram registro,
    a não ser com force=True (P61: limpeza de duplicadas precisa ser desfazível)."""
    path = S.paths.get(key)
    if not path:
        return None
    meta = S.session_meta.get(key, {})
    items = S.transcripts.get(key) or []
    msgs = [i for i in items if i.get("type") in ("user", "assistant")]
    sid = meta.get("claude_session_id")
    codex_tid = meta.get("codex_thread_id")
    if not force and not sid and not codex_tid and not any(i.get("type") == "user" for i in msgs):
        return None
    gid = (S.groups.get("assign") or {}).get(key)
    grp = (S.groups.get("groups") or {}).get(gid) or {}
    last_user = next((i for i in reversed(msgs) if i.get("type") == "user"), None)
    rec = {
        "key": key,
        "session_id": sid,                       # id real da sessão do SDK (resume)
        "codex_thread_id": codex_tid,
        "name": proj_name_for_key(key),
        "path": path,                            # caminho absoluto original
        "group_id": gid,
        "group_name": grp.get("name"),
        "group_color": grp.get("color"),
        "tag": S.tags.get(key),
        "icon": meta.get("icon"),
        "model": meta.get("claude_model") or claude_model_for_key(key),
        "provider": provider_for_key(key),
        "closed_at": time.time(),
        "msg_count": len(msgs),
        "last_msg": ((last_user or {}).get("text") or "")[:160],
    }
    S.closed_tabs[key] = rec
    save_closed_tabs(S.closed_tabs)
    return rec


async def _close_tab_state(key, force_snapshot=False):
    """Fecha a aba (estado em memória) gravando o snapshot reabrível. Devolve o snapshot ou None."""
    if key not in S.paths and key in S.closed_tabs:
        return S.closed_tabs.get(key)       # P10.1.32: já fechada (outra janela chegou primeiro) — idempotente; não apaga o transcript
    # Snapshot ANTES de limpar o estado (precisa de S.paths/groups/tags/meta).
    snapshot = _snapshot_closed_tab(key, force=force_snapshot)
    log.info("fechando aba %s (trabalho pendente: %s)", key, "sim" if work_pending(key) else "não")
    if key in _PENDING_END or (BG.active(key) and not S.busy.get(key)):          # P10.1.45: fechada com trabalho pendente -> interrompido, nunca concluído
        await _cancel_idle_listener(key)
        _persist_pending(key)
        await _resolve_pending(key, interrupted="closed_pending")
    elif BG.active(key) and _CUR_RUN.get(key):
        _persist_pending(key)
        _CLOSED_MIDS.add(_CUR_RUN[key])
    _LAST_RUN.pop(key, None)
    # Nega permissoes pendentes e encerra a sessao desta aba.
    _deny_pending(key)
    await _detach_provider_client(key)
    S.busy.pop(key, None)
    S.paths.pop(key, None)
    S.providers.pop(key, None)
    S.weburls.pop(key, None)
    if snapshot is None:
        S.transcripts.pop(key, None)   # aba vazia: nada a recuperar
    # (com snapshot, o transcript fica em memória/disco p/ busca e reabertura)
    S.tab_usd.pop(key, None)
    S.send_locks.pop(key, None)  # libera o lock serializado desta aba
    S.plan_tabs.discard(key)   # garante que plan mode não vaza ao fechar a aba
    S.drafts.pop(key, None)    # limpa rascunho ao fechar a aba
    MISSING_TABS.pop(key, None)
    # Só mata o terminal se não restar outra aba aberta no mesmo projeto
    proj = _proj(key)
    if not any(_proj(k) == proj for k in S.paths if k != key):
        await asyncio.to_thread(term_kill, key)        # P1.3: taskkill /T bloqueava o event loop
        for tk in [k for k in list(S.term_output) if k == proj or k.startswith(proj + "##")]:
            S.term_output.pop(tk, None)
    broadcast({"type": "closed", "key": key})
    if snapshot is not None:
        _broadcast_closed_tabs()
    save_open_tabs()
    return snapshot


async def api_close(request):
    """Fecha a aba SEM apagar nada: grava o snapshot em S.closed_tabs (reabrível) e
    mantém transcript, histórico durável e metadados. Exclusão definitiva é
    /api/closed/delete."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
        cwd = (body.get("path") or "").strip()
        key = norm(cwd) if cwd else None
    if not key:
        return JSONResponse({"error": "aba invalida"}, status_code=400)
    if (BG.active(key) or key in _PENDING_END) and body.get("force") is not True:      # P10.1.45: confirmação explícita
        task = _pending_label(key)
        return JSONResponse({"error": "Há trabalho em andamento nesta aba: " + task + ".", "code": "work_pending", "task": task}, status_code=409)
    # P10.1.40: `keep` (lista de abas do Brain) grava o registro reabrível mesmo de aba sem conversa.
    snapshot = await _close_tab_state(key, force_snapshot=body.get("keep") is True)
    return JSONResponse({"ok": True, "recoverable": snapshot is not None})


async def api_close_check(request):
    """P10.1.40: antes de fechar, sinais reais da aba + `git status` SOMENTE LEITURA, com timeout (checagem do P10.1.32). Não fecha nada."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    sig = _obrain_tab_signals((request.query_params.get("key") or "").strip())
    if not sig.get("open"):
        return JSONResponse({"ok": True, "open": False})
    from cw.obrain.session_wrap import git_dirty
    git = await asyncio.to_thread(git_dirty, sig["path"])
    return JSONResponse({"ok": True, "open": True, "busy": sig["busy"], "bg": sig["bg"], "pending": sig["pending"],
                         "git": {"state": git["state"], "count": git["count"], "timed_out": git["why"].startswith("tempo esgotado")}})


# ── P61: abas duplicadas vazias ─────────────────────────────────────────────
def _tab_message_count(key):
    return sum(1 for i in (S.transcripts.get(key) or []) if i.get("type") in ("user", "assistant"))


def _tab_audit():
    """Lista as abas abertas (para diagnóstico) e as duplicadas vazias que podem ser fechadas.
    Duplicada = mesmo caminho e mesmo nome de outra aba, sem nenhuma mensagem e sem trabalhar.
    Em cada grupo de iguais fica a aba com conversa (ou, se todas forem vazias, a mais antiga)."""
    rows = []
    for key, path in list(S.paths.items()):
        meta = S.session_meta.get(key, {})
        rows.append({"key": key, "name": proj_name_for_key(key), "path": path,
                     "created_at": meta.get("created_at") or 0, "messages": _tab_message_count(key),
                     "resume": meta.get("claude_session_id"), "busy": bool(S.busy.get(key))})
    groups = {}
    for r in rows:
        groups.setdefault((norm(r["path"]), r["name"]), []).append(r)
    candidates = []
    for grp in groups.values():
        if len(grp) < 2:
            continue
        keep = sorted(grp, key=lambda r: (r["messages"] == 0, r["created_at"]))[0]
        for r in grp:
            if r is not keep and r["messages"] == 0 and not r["resume"] and not r["busy"]:
                candidates.append({**r, "keeps": keep["key"]})
    return rows, candidates


async def api_tabs_duplicates(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    rows, candidates = _tab_audit()
    return JSONResponse({"tabs": rows, "total": len(rows), "candidates": candidates})


async def api_tabs_close_duplicates(request):
    """Fecha só as duplicadas vazias que o usuário confirmou (lista de chaves); cada uma é
    revalidada agora e vai para "Fechadas recentemente" (desfazível)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    wanted = body.get("keys") if isinstance(body, dict) else None
    if not isinstance(wanted, list) or not wanted:
        return JSONResponse({"error": "informe as abas a fechar (keys)"}, status_code=400)
    _, candidates = _tab_audit()
    allowed = {c["key"] for c in candidates}
    closed, skipped = [], []
    for key in [k for k in wanted if isinstance(k, str)]:
        if key not in allowed:
            skipped.append(key)       # não é mais duplicada vazia (ganhou mensagem, ou foi fechada)
            continue
        await _close_tab_state(key, force_snapshot=True)
        closed.append(key)
    return JSONResponse({"ok": True, "closed": closed, "skipped": skipped})


def _keep_missing_tab(path, saved_key, provider):
    key = saved_key or f"{norm(path)}::{secrets.token_hex(6)}"
    S.paths[key] = path
    _set_provider(key, provider or "claude")
    S.clients[key] = SuspendedClaude("missing")
    S.busy[key] = False
    if not S.transcripts.get(key):
        S.transcripts[key] = [{"type": "sys", "text": "Pronto."}]
    MISSING_TABS[key] = path
    meta = S.session_meta.setdefault(key, {"created_at": time.time(), "last_active": time.time(),
                                           "path": path, "name": "", "first_message": None})
    meta.setdefault("path", path)


def _refresh_missing(key):
    """True se a aba continua sem pasta. Se a pasta voltou, a aba volta ao normal (acorda na próxima mensagem)."""
    path = MISSING_TABS.get(key)
    if not path:
        return False
    if os.path.isdir(path):
        MISSING_TABS.pop(key, None)
        S.clients[key] = SuspendedClaude("idle")
        broadcast({"type": "tab_missing", "key": key, "missing": False})
        return False
    return True


async def api_tab_retry(request):
    """"Tentar de novo": a pasta voltou (restaurada ou recriada)? A aba volta ao normal."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if _refresh_missing(key):
        return JSONResponse({"error": "A pasta continua sem existir: " + MISSING_TABS[key]}, status_code=409)
    return JSONResponse({"ok": True})


async def api_tab_repoint(request):
    """"Reapontar": abre uma aba nova na pasta escolhida com o mesmo nome, modelo, tag, grupo e o histórico
    desta; a aba antiga vai para "Fechadas recentemente"."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    new_path = (body.get("path") or "").strip()
    if key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if not new_path or not os.path.isdir(new_path):
        return JSONResponse({"error": "Essa pasta não existe: " + new_path}, status_code=400)
    if _folders.is_never_listed(new_path, _protected_paths()):
        return JSONResponse({"error": "esta pasta pertence ao proprio Orbita"}, status_code=403)
    if not any(_folders.within(new_path, r) for r in _allowed_open_roots()):
        return JSONResponse({"error": "Essa pasta não está nas suas pastas permitidas."}, status_code=403)
    provider = provider_for_key(key)
    meta = dict(S.session_meta.get(key, {}))
    name = proj_name_for_key(key)
    items = [i for i in (S.transcripts.get(key) or []) if i.get("type") != "sys" or "Pronto" not in (i.get("text") or "")]
    gid = (S.groups.get("assign") or {}).get(key)
    tag = S.tags.get(key)
    sid = secrets.token_hex(6)
    new_key = f"{norm(new_path)}::{sid}"
    S.transcripts[new_key] = [dict(i) for i in items] or [{"type": "sys", "text": "Pronto."}]
    try:
        migrate_history({new_key: S.transcripts[new_key]})
    except Exception:
        log.exception("repoint: falha ao copiar o histórico durável")
    S.session_meta[new_key] = {"created_at": time.time(), "last_active": time.time(), "path": new_path,
                               "name": meta.get("name") or "", "first_message": meta.get("first_message"),
                               "claude_model": meta.get("claude_model"), "provider": provider,
                               "claude_session_id": meta.get("claude_session_id")}
    save_session_meta(S.session_meta)
    if name:
        S.labels[new_key] = name
        save_labels(S.labels)
    if tag in TAG_VALUES:
        S.tags[new_key] = tag
        save_tags(S.tags)
    await open_provider_session(new_path, session_id=sid, provider=provider)
    if new_key not in S.clients:
        return JSONResponse({"error": "nao foi possivel abrir a aba na nova pasta"}, status_code=500)
    if gid:
        assign_tab_to_group(new_key, gid)
    await _close_tab_state(key, force_snapshot=True)
    return JSONResponse({"ok": True, "key": new_key})


async def api_shutdown(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    log.info("Encerrando aplicacao a pedido do usuario (botao Encerrar).")

    async def _bye():
        # Da um tempinho pra resposta HTTP chegar no celular/navegador antes de matar.
        await asyncio.sleep(0.4)
        await asyncio.to_thread(_final_flush)
        os._exit(0)

    asyncio.create_task(_bye())
    return JSONResponse({"ok": True})


@_gated_http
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
            env=_claude_env(),
            **NOWIN)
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
_ask_semaphore = _GatedSem(3)

# ── Histórico de conversas one-shot (conversation_id → lista de turnos) ───────
_ask_conversations: dict = {}   # conv_id → [{"role": "user"|"assistant", "text": str}, ...]
_ASK_MAX_HISTORY = 20           # máx de turnos por conversa


def _gw_model_valid(model_id: str) -> bool:
    """P63: o modelo existe (lista conhecida + ids vindos da API) e não foi aposentado."""
    nid = _mstatus.norm_model_id(model_id)
    if not nid or MODEL_STATUS.is_unavailable(nid):
        return False
    known = {_mstatus.norm_model_id(m["id"]) for m in _CLAUDE_MODELS_FALLBACK}
    known |= {_mstatus.norm_model_id(m["id"]) for m in _CATALOG.discovered}
    known |= {_mstatus.norm_model_id(c) for c in _CATALOG.custom}
    cached = (_MODELS_CACHE.get("data") or {}).get("claude", {}).get("models") or []
    known |= {_mstatus.norm_model_id(m.get("id")) for m in cached}
    return nid in known


def _gw_resolve_model(raw: str, provider: str = "claude"):
    """P63: (modelo, None) ou (None, nome_pedido). Codex fica de fora (ids da OpenAI)."""
    if provider == "codex":
        return (raw or "").strip(), None
    return _gwm.resolve(raw, _gw_model_valid)


def _gw_model_error(name: str):
    return JSONResponse({"ok": False, "error": f"modelo indisponível: {name}"}, status_code=400)


def _gw_log(endpoint: str, provider: str, model: str, status, t0: float, rid: str = "-", code: str = "-",
            origin: str = "-"):
    """P63 + Brain-P1a: uma linha por chamada, SO metadados (endpoint, req, provedor, modelo, metodo de
    autenticacao, status, categoria do erro, tentativas, duracao, origem). Nunca prompt/resposta/segredo."""
    auth = ANTH.effective[0] if provider == "claude" else "-"
    log.info("gateway %s req=%s provider=%s modelo=%s auth=%s status=%s code=%s tentativas=1 dur_ms=%d origem=%s",
             endpoint, rid, provider, model or "-", auth, status, code,
             round((time.monotonic() - t0) * 1000), origin)


def _gw_origin(request) -> str:
    """Quem chamou: IP real (P54) + rotulo opcional X-Orbita-Client (sanitizado, <=24 chars)."""
    try:
        ip = _client_ip.client_ip(request) or "-"
    except Exception:
        ip = "-"
    hdrs = getattr(request, "headers", None) or {}
    lab = re.sub(r"[^A-Za-z0-9_.\-]", "", hdrs.get("x-orbita-client", "") or "")[:24]
    return ip + (("/" + lab) if lab else "")


def _gw_fail(request, endpoint, provider, model, t0, rid, cls, proc_rc=None, stderr_txt=""):
    """Resposta de erro ESTRUTURADA (code/retryable/retry_after_s) + log com a causa redigida."""
    from cw import gateway_errors as _gwe
    elapsed_ms = round((time.monotonic() - t0) * 1000)
    _gw_log(endpoint, provider, model, cls["status"], t0, rid, cls["code"], _gw_origin(request))
    log.warning("gateway %s req=%s falha code=%s %s", endpoint, rid, cls["code"], _gwe.log_detail(cls, stderr_txt))
    headers = {"Retry-After": str(cls["retry_after_s"])} if cls.get("retry_after_s") else None
    return JSONResponse(_gwe.error_body(cls, elapsed_ms, rid), status_code=cls["status"], headers=headers)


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

    # provider: "claude" (padrão) ou "codex"
    provider = (source.get("provider") or "claude").strip().lower()
    if provider not in ("claude", "codex"):
        provider = "claude"

    try:
        timeout = min(int(source.get("timeout") or 60), 300)
    except (ValueError, TypeError):
        timeout = 60

    model, bad_model = _gw_resolve_model(model, provider)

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
        "provider": provider,
        "bad_model": bad_model,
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
        if not _fbr.unsafe_path(fp) and not _file_hidden(fp) and os.path.isfile(fp):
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
    """Monta a lista de argumentos para o subprocess (Claude ou Codex).

    Para o Codex, o prompt é passado como argumento posicional (não via stdin),
    portanto o chamador deve usar _ask_build_prompt_arg() em vez de stdin.
    """
    if params["provider"] == "codex":
        cmd_args = [_CODEX_BIN, "exec",
                    "--dangerously-bypass-approvals-and-sandbox"]
        if params["model"]:
            cmd_args += ["-m", params["model"]]
        return cmd_args

    # Claude (padrão)
    claude_cmd = get_claude_cmd()
    cmd_args = [claude_cmd, "--print"]
    if params["model"]:
        cmd_args += ["--model", params["model"]]
    if params["skip_perms"] and not _is_root():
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
    """One-shot: recebe mensagem, chama claude ou codex --print, retorna resposta e fecha.

    Aceita POST (body JSON) ou GET (query-string).

    Parâmetros:
      message                      (str, obrigatório) — mensagem para o modelo
      provider                     (str, opcional)    — "claude" (padrão) ou "codex"
      system                       (str, opcional)    — system prompt (máx 8000 chars)
      path                         (str, opcional)    — diretório de trabalho (cwd)
      timeout                      (int, opcional)    — segundos (padrão 60, máx 300)
      model                        (str, opcional)    — id, ou apelido sonnet/opus/haiku (claude); ex. "o3" (codex)
                                                        sem model: GATEWAY_DEFAULT_MODEL (claude-sonnet-5-5).
                                                        Desconhecido/aposentado: 400 "modelo indisponível: X"
      conversation_id              (str, opcional)    — ID para encadear mensagens
      dangerously_skip_permissions (bool, opcional)   — passa --dangerously-skip-permissions (claude)
      allowed_tools                (str, opcional)    — passa --allowedTools (claude)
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
    if params["bad_model"]:
        return _gw_model_error(params["bad_model"])
    if params["errors"]:
        return JSONResponse({"error": "; ".join(params["errors"])}, status_code=400)

    cwd    = params["path"] if params["path"] and os.path.isdir(params["path"]) else None
    prompt = _ask_build_prompt(params)
    cmd    = _ask_build_cmd(params)

    # Codex recebe o prompt como argumento posicional; Claude usa stdin
    if params["provider"] == "codex":
        cmd = cmd + [prompt]
        stdin_data = None
    else:
        stdin_data = prompt.encode("utf-8")

    from cw import gateway_errors as _gwe
    t0 = time.monotonic()
    rid = _gwe.new_request_id()
    proc = None
    try:
        async with _ask_semaphore:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=_claude_env(),
                **NOWIN)
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(stdin_data), timeout=params["timeout"]
            )

        elapsed_ms = round((time.monotonic() - t0) * 1000)
        response   = stdout.decode("utf-8", errors="replace").strip()
        stderr_txt = stderr.decode("utf-8", errors="replace").strip()

        # Brain-P1a: codigo de saida != 0 e' FALHA (o texto do stdout nao vira "resposta").
        cls = _gwe.classify(proc.returncode, response, stderr_txt)
        if cls:
            return _gw_fail(request, "/api/ask", params["provider"], params["model"], t0, rid, cls,
                            proc.returncode, stderr_txt)

        _ask_save_history(params["conv_id"], params["message"], response)
        _gw_log("/api/ask", params["provider"], params["model"], 200, t0, rid, "-", _gw_origin(request))

        result = {"ok": True, "response": response, "elapsed_ms": elapsed_ms, "model": params["model"],
                  "request_id": rid}
        if params["conv_id"]:
            result["conversation_id"] = params["conv_id"]
            result["turn"] = len(_ask_conversations.get(params["conv_id"], [])) // 2
        return JSONResponse(result)

    except UpdateFrozen:
        return JSONResponse({"error": UPDATE_FROZEN_MSG, "code": "update_in_progress", "retryable": True}, status_code=503, headers={"Retry-After": "30"})
    except asyncio.TimeoutError:
        if proc is not None and proc.returncode is None:      # nao deixa o processo orfao consumindo limite
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        return _gw_fail(request, "/api/ask", params["provider"], params["model"], t0, rid,
                        _gwe.classify(None, timed_out=True))
    except Exception as e:
        log.exception("erro api_ask")
        return _gw_fail(request, "/api/ask", params["provider"], params["model"], t0, rid,
                        _gwe.classify(None, spawn_error=e))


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
    if params["bad_model"]:
        return _gw_model_error(params["bad_model"])
    if params["errors"]:
        return JSONResponse({"error": "; ".join(params["errors"])}, status_code=400)

    cwd    = params["path"] if params["path"] and os.path.isdir(params["path"]) else None
    prompt = _ask_build_prompt(params)
    cmd    = _ask_build_cmd(params)

    # Codex: prompt como argumento posicional
    if params["provider"] == "codex":
        cmd = cmd + [prompt]

    from cw import gateway_errors as _gwe
    origin = _gw_origin(request)
    rid = _gwe.new_request_id()

    async def generator():
        t0 = time.monotonic()
        collected = []
        stderr_txt = ""
        try:
            async with _ask_semaphore:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=cwd,
                    env=_claude_env(),
                    **NOWIN)
                # Claude: envia prompt via stdin; Codex: fecha stdin imediatamente
                if params["provider"] != "codex":
                    proc.stdin.write(prompt.encode("utf-8"))
                    await proc.stdin.drain()
                proc.stdin.close()

                deadline = asyncio.get_event_loop().time() + params["timeout"]
                while True:
                    remaining = deadline - asyncio.get_event_loop().time()
                    if remaining <= 0:
                        proc.kill()
                        _gw_log("/api/ask/stream", params["provider"], params["model"], 504, t0, rid, "timeout", origin)
                        yield {"data": _json.dumps({"type": "error", "error": _gwe.CATEGORIES["timeout"][2],
                                                    "code": "timeout", "retryable": True, "request_id": rid})}
                        return
                    try:
                        chunk = await asyncio.wait_for(proc.stdout.read(256), timeout=min(remaining, 5.0))
                    except asyncio.TimeoutError:
                        proc.kill()
                        _gw_log("/api/ask/stream", params["provider"], params["model"], 504, t0, rid, "timeout", origin)
                        yield {"data": _json.dumps({"type": "error", "error": _gwe.CATEGORIES["timeout"][2],
                                                    "code": "timeout", "retryable": True, "request_id": rid})}
                        return
                    if not chunk:
                        break
                    text = chunk.decode("utf-8", errors="replace")
                    collected.append(text)
                    yield {"data": _json.dumps({"type": "token", "text": text})}

                await proc.wait()
                stderr_txt = (await proc.stderr.read()).decode("utf-8", errors="replace").strip()

        except UpdateFrozen:
            yield {"data": _json.dumps({"type": "error", "error": UPDATE_FROZEN_MSG, "code": "update_in_progress",
                                        "retryable": True, "request_id": rid})}
            return
        except Exception as e:
            log.exception("erro api_ask_stream")
            cls = _gwe.classify(None, spawn_error=e)
            _gw_log("/api/ask/stream", params["provider"], params["model"], cls["status"], t0, rid, cls["code"], origin)
            yield {"data": _json.dumps({"type": "error", "error": cls["message"], "code": cls["code"],
                                        "retryable": cls["retryable"], "request_id": rid})}
            return

        full_response = "".join(collected).strip()
        cls = _gwe.classify(proc.returncode, full_response, stderr_txt)
        if cls:                                    # codigo != 0: erro estruturado, nunca "done"
            _gw_log("/api/ask/stream", params["provider"], params["model"], cls["status"], t0, rid, cls["code"], origin)
            log.warning("gateway /api/ask/stream req=%s falha code=%s %s", rid, cls["code"],
                        _gwe.log_detail(cls, stderr_txt))
            yield {"data": _json.dumps(dict(_gwe.error_body(cls, None, rid), type="error"))}
            return
        _ask_save_history(params["conv_id"], params["message"], full_response)
        elapsed_ms = round((time.monotonic() - t0) * 1000)
        _gw_log("/api/ask/stream", params["provider"], params["model"], 200, t0, rid, "-", origin)
        done_payload = {"type": "done", "elapsed_ms": elapsed_ms, "model": params["model"], "request_id": rid}
        if params["conv_id"]:
            done_payload["conversation_id"] = params["conv_id"]
            done_payload["turn"] = len(_ask_conversations.get(params["conv_id"], [])) // 2
        yield {"data": _json.dumps(done_payload)}

    return EventSourceResponse(generator())


_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")

_ASK_IMAGE_PROMPT = (
    "Você recebeu uma ou mais imagens (quadro, caderno, slides ou documento), "
    "numeradas na ordem enviada. Para CADA imagem, use a ferramenta Read no caminho "
    "indicado e extraia TODO o conteúdo visível com fidelidade ao original:\n"
    "- Transcreva o texto exatamente como está escrito\n"
    "- Para fórmulas/equações, use LaTeX inline ($...$) ou descreva em palavras\n"
    "- Para diagramas/esquemas, descreva brevemente o que representam\n"
    "- Para tabelas, preserve a estrutura usando | como separador\n"
    "- Preserve a hierarquia de seções/títulos\n\n"
    "Responda APENAS com um array JSON válido, sem comentários nem texto fora do array, "
    'no formato: [{"i": 1, "text": "conteúdo da imagem 1"}, {"i": 2, "text": "..."}]'
)


# Semáforo próprio (independente do /api/ask) — visão é pesada e não deve
# competir com as chamadas de texto pela mesma cota de concorrência.
_ask_image_semaphore = _GatedSem(3)


def _strip_code_fences(text: str) -> str:
    """Remove cercas ```json … ``` (ou ``` … ```) que o modelo às vezes adiciona,
    devolvendo só o conteúdo interno."""
    t = text.strip()
    if t.startswith("```"):
        nl = t.find("\n")
        if nl != -1:
            t = t[nl + 1:]          # descarta a linha ```json / ```
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]     # descarta a cerca final
    return t.strip()


# ── Brain-P1b: gateway de agentes com ferramentas (cw/agent_gateway.py; docs/ORBITA_AGENT_API.md) ──
from cw import agent_gateway as _ag


def _agents_model(raw):
    m, bad = _gw_resolve_model(raw or "")
    return m, bad


AGENTS = _ag.AgentGateway(DATA_DIR, env_fn=lambda: ANTH.sdk_env(), cli_kwargs_fn=lambda: _cli_kwargs(),
                          model_resolver=_agents_model)


def _agents_auth(request):
    """(integracao, None) ou (None, resposta 401). So Authorization: Bearer; sem token legado."""
    integ = AGENTS.registry.authenticate(_ag.bearer(request.headers))
    if not integ:
        http, body = AGENTS._fail("unauthorized", _gwe_rid())
        return None, JSONResponse(body, status_code=http, headers={"WWW-Authenticate": "Bearer"})
    return integ, None


def _gwe_rid():
    from cw import gateway_errors as _gwe
    return _gwe.new_request_id()


def _agents_reply(res, integ=None, endpoint="/api/v1/agents/run"):
    http, body = res
    err_ = body.get("error") if isinstance(body, dict) else None
    headers = {}
    if isinstance(err_, dict) and err_.get("retry_after_s"):
        headers["Retry-After"] = str(err_["retry_after_s"])
    log.info("agents %s req=%s integ=%s status=%s code=%s run=%s dur_ms=%s", endpoint, body.get("request_id"),
             (integ or {}).get("id", "-"), http, (err_ or {}).get("code", "-"), body.get("run_id", "-"),
             body.get("duration_ms", "-"))
    return JSONResponse(body, status_code=http, headers=headers)


@_gated_http
async def api_agents_run(request):
    integ, bad = _agents_auth(request)
    if bad:
        return bad
    try:
        body = await request.json()
    except Exception:
        return _agents_reply(AGENTS._fail("bad_request", _gwe_rid()), integ)
    return _agents_reply(await AGENTS.start(integ, body), integ)


@_gated_http
async def api_agents_tool_results(request):
    integ, bad = _agents_auth(request)
    if bad:
        return bad
    try:
        body = await request.json()
    except Exception:
        return _agents_reply(AGENTS._fail("bad_request", _gwe_rid()), integ, "tool-results")
    return _agents_reply(await AGENTS.tool_results(integ, request.path_params["run_id"], body), integ, "tool-results")


async def api_agents_get(request):
    integ, bad = _agents_auth(request)
    if bad:
        return bad
    return _agents_reply(AGENTS.get(integ, request.path_params["run_id"]), integ, "runs.get")


async def api_agents_cancel(request):
    integ, bad = _agents_auth(request)
    if bad:
        return bad
    return _agents_reply(await AGENTS.cancel(integ, request.path_params["run_id"]), integ, "runs.cancel")


async def api_ask_image(request):
    """One-shot imagem→texto: recebe imagem(ns), o Claude lê com a ferramenta Read
    e devolve o texto extraído. Mesmo esquema de auth (?t=) e resposta ({ok, response})
    do /api/ask. Roda pela assinatura do Claude CLI (sem gastar créditos de API).

    Multipart form:
      files    (1+ arquivos de imagem)  — ou 'file' (único)
      message  (str, opcional)          — instrução extra para o modelo
      model    (str, opcional)          — id ou apelido (sonnet/opus/haiku); padrão GATEWAY_DEFAULT_MODEL
      system   (str, opcional)          — prefixo [SYSTEM]
      timeout  (int, opcional)          — segundos (padrão 120, máx 300)
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    try:
        form = await request.form()
    except Exception:
        return JSONResponse({"error": "form multipart inválido"}, status_code=400)

    uploads = form.getlist("files")
    single = form.get("file")
    if single and single not in uploads:
        uploads = [single] + list(uploads)
    uploads = [u for u in uploads if isinstance(u, UploadFile)]
    if not uploads:
        return JSONResponse({"error": "envie a(s) imagem(ns) no campo 'files' (ou 'file')."}, status_code=400)

    message = (form.get("message") or "").strip()
    system  = (form.get("system") or "").strip()
    model, bad_model = _gw_resolve_model(form.get("model") or "")
    if bad_model:
        return _gw_model_error(bad_model)
    try:
        timeout = min(int(form.get("timeout") or 120), 300)
    except (ValueError, TypeError):
        timeout = 120

    prune_old_uploads()
    prune_old_attachments()
    prune_old_project_attachments()
    from cw import gateway_errors as _gwe
    saved_paths = []
    t0, rid, proc = time.monotonic(), _gwe.new_request_id(), None
    try:
        # Salva cada imagem em disco (o Claude lê depois com Read)
        for up in uploads:
            filename = up.filename or "imagem"
            suffix = os.path.splitext(filename)[1].lower()
            if suffix not in _IMAGE_EXTS:
                return JSONResponse(
                    {"error": f"Tipo não suportado: {suffix or filename}. Envie imagens {', '.join(_IMAGE_EXTS)}."},
                    status_code=415,
                )
            safe_name = f"{secrets.token_hex(4)}_{os.path.basename(filename)}"
            tmp_path = os.path.join(UPLOAD_TMP_DIR, safe_name)
            size = 0
            with open(tmp_path, "wb") as fh:
                while True:
                    chunk = await up.read(65536)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > MAX_UPLOAD_SIZE:
                        fh.close()
                        os.remove(tmp_path)
                        return JSONResponse({"error": "Imagem muito grande. Máximo 30 MB."}, status_code=413)
                    fh.write(chunk)
            saved_paths.append(tmp_path)

        # Monta o prompt: instrução + referência de cada imagem (Claude usa Read)
        parts = []
        if system:
            parts.append(f"[SYSTEM]\n{system}\n[/SYSTEM]")
        parts.append(message or _ASK_IMAGE_PROMPT)
        for idx, p in enumerate(saved_paths, start=1):
            mime = mimetypes.guess_type(p)[0] or "image/jpeg"
            parts.append(f"Imagem {idx}:\n" + _extract_file_content(p, os.path.basename(p), mime))
        prompt = "\n\n".join(parts)

        # Comando: Claude CLI em modo print, autorizado a usar Read
        claude_cmd = get_claude_cmd()
        cmd = [claude_cmd, "--print", "--allowedTools", "Read", "--model", model]
        if not _is_root():
            cmd.append("--dangerously-skip-permissions")

        t0 = time.monotonic()
        async with _ask_image_semaphore:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=UPLOAD_TMP_DIR,
                env=_claude_env(),
                **NOWIN)
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(prompt.encode("utf-8")), timeout=timeout
            )

        elapsed_ms = round((time.monotonic() - t0) * 1000)
        raw        = stdout.decode("utf-8", errors="replace").strip()
        response   = _strip_code_fences(raw)
        stderr_txt = stderr.decode("utf-8", errors="replace").strip()

        cls = _gwe.classify(proc.returncode, raw, stderr_txt)
        if cls:
            return _gw_fail(request, "/api/ask-image", "claude", model, t0, rid, cls, proc.returncode, stderr_txt)
        _gw_log("/api/ask-image", "claude", model, 200, t0, rid, "-", _gw_origin(request))
        return JSONResponse({"ok": True, "response": response, "elapsed_ms": elapsed_ms, "images": len(saved_paths),
                             "model": model, "request_id": rid})

    except UpdateFrozen:
        return JSONResponse({"error": UPDATE_FROZEN_MSG, "code": "update_in_progress", "retryable": True},
                            status_code=503, headers={"Retry-After": "30"})
    except asyncio.TimeoutError:
        if proc is not None and proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        return _gw_fail(request, "/api/ask-image", "claude", model, t0, rid, _gwe.classify(None, timed_out=True))
    except Exception as e:
        log.exception("erro api_ask_image")
        return _gw_fail(request, "/api/ask-image", "claude", model, t0, rid, _gwe.classify(None, spawn_error=e))
    finally:
        for p in saved_paths:
            try:
                os.remove(p)
            except OSError:
                pass


async def api_usage(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({
        "session_usd": S.session_usd,
        "total_usd": S.usage.get("total_usd", 0.0),
        "by_project": S.usage.get("by_project", {}),
        "by_day": S.usage.get("by_day", {}),
    })


@_gated_http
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
            env=_claude_env(),
            **NOWIN)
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
        await asyncio.to_thread(_final_flush)
        subprocess.Popen([sys.executable] + sys.argv, **NOWIN)
        os._exit(0)

    asyncio.create_task(_restart())
    return JSONResponse({"ok": True})


_SSE_CONNECTS = 0     # P1.4: conexoes SSE aceitas desde o boot (detecta reconexao excessiva entre janelas)


async def api_events(request):
    global _SSE_CONNECTS
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    _SSE_CONNECTS += 1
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
            await _refresh_ips_async()

            # Restaura TODAS as abas abertas (cada projeto com seu historico),
            # pra reconexao/relogar no celular reconstruir o navegador de abas.
            try:
                tabs = []
                for key, cwd in list(S.paths.items()):
                    tabs.append({
                        "key": key,
                        "name": proj_name_for_key(key),
                        "path": cwd,
                        "backend": provider_for_key(key),
                        "model": (CODEX_MODEL or "Codex") if provider_for_key(key) == "codex" else (GEMINI_MODEL if provider_for_key(key) == "antigravity" else claude_model_for_key(key)),
                        "claude_model": claude_model_for_key(key),
                        "claude_actual_model": claude_actual_model_for_key(key),
                        "claude_actual_confirmed": claude_actual_confirmed(key),
                        "busy": S.busy.get(key, False),
                        "weburl": S.weburls.get(key),
                        "ports": S.project_ports.get(norm(cwd), []),
                        "items": _hello_items(key),
                        **_hello_history_meta(key),
                        "plan": key in S.plan_tabs, "missing": key in MISSING_TABS, "missing_path": MISSING_TABS.get(key, ""),
                        "term": S.term_output.get(_tkey(key, "main"), []),
                        "term_running": _tkey(key, "main") in S.term_procs,
                        "pipeline": S.pipelines.get(key) if PIPELINE_ENABLED else None,
                        "draft": S.drafts.get(key, ""),
                        "queue": S.queues.get(key, []),
                        "queue_version": S.queue_versions.get(key, 0),
                        "queue_held": S.queue_hold.get(key),
                    })
                hello_payload = json.dumps({"type": "hello", "tabs": tabs,
                                           "auto": S.auto_on,
                                           "auto_level": S.auto_level,
                                           "backend": BACKEND,
                                           "claude_model": CLAUDE_MODEL,
                                           "codex_model": CODEX_MODEL,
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
                                           "session_contexts": S.session_contexts,
                                           "closed_tabs": [_closed_summary(r) for r in _closed_list_sorted()[:CLOSED_BROADCAST_N]]})
            except Exception as _hello_err:
                log.exception("api_events: erro ao montar hello — enviando hello vazio")
                hello_payload = json.dumps({"type": "hello", "tabs": [],
                                           "auto": S.auto_on,
                                           "auto_level": S.auto_level,
                                           "backend": BACKEND,
                                           "claude_model": CLAUDE_MODEL,
                                           "codex_model": CODEX_MODEL,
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
                    if q not in S.subscribers:          # removido por outro caminho: não finge estar conectado
                        return
                    yield {"data": json.dumps({"type": "ping"})}
                    continue
                if item.get("type") == "_drop":
                    log.warning("assinante SSE lento removido; encerrando o stream para o navegador reconectar")
                    return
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
    if not isinstance(body, dict):
        return JSONResponse({"error": "payload invalido"}, status_code=400)
    # Limite de tamanho defensivo (evita payload absurdo).
    if (len(body.get("groups") or {}) > 500 or len(body.get("assign") or {}) > 2000
            or len(body.get("tab_order") or []) > 2000):
        return JSONResponse({"error": "payload de grupos grande demais"}, status_code=413)
    groups = merge_groups(S.groups, body)    # P57: servidor vence; apagados nao voltam
    S.groups = groups
    save_groups(groups)
    broadcast({"type": "groups", "groups": groups})   # corrige tambem o aparelho desatualizado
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
    if not PIPELINE_ENABLED:
        return JSONResponse({"error": "pipeline desativado"}, status_code=404)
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
    if not PIPELINE_ENABLED:
        return JSONResponse({"error": "pipeline desativado"}, status_code=404)
    history = await asyncio.to_thread(load_pipeline_history)
    return JSONResponse({"history": history})


async def api_quick_prompts_get(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({"cards": QUICK_CARDS})


async def api_quick_prompts_save(request):
    """POST {cards: [...]}: grava a lista inteira de cards (ordem = ordem dos chips)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    global QUICK_CARDS
    from cw import quickprompts as _qp
    body = await request.json()
    cards = _qp.normalize_cards(body.get("cards"))
    cfg = _read_cfg()
    cfg["quick_prompt_cards"] = cards
    try:
        _atomic_write_json(os.path.join(DATA_DIR, "claude_web_config.json"), cfg)
    except Exception as e:
        return JSONResponse({"error": f"falha ao gravar: {e}"}, status_code=500)
    QUICK_CARDS = cards
    broadcast({"type": "quick_prompts", "cards": cards})
    return JSONResponse({"ok": True, "cards": cards})


async def api_config_get(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({
        "backend": BACKEND,
        "claude_model": CLAUDE_MODEL,
        "codex_model": CODEX_MODEL,
        "codex_available": HAS_CODEX,
        "auto_aprovar": AUTO_APROVAR,
        "ntfy_topic": NTFY_TOPIC,
        "ntfy_server": NTFY_SERVER,
        "notify_on_permission": NOTIFY_ON_PERMISSION,
        "notify_on_done": NOTIFY_ON_DONE,
        "avoid_bg_default": AVOID_BG_DEFAULT,
        "lazy_start": LAZY_START,
        "idle_suspend_minutes": IDLE_SUSPEND_MINUTES,
        "project_folders": "\n".join(USER_PROJECT_FOLDERS),
        "quick_prompt_cards": QUICK_CARDS,
        "gemini_api_key_set": bool(GEMINI_API_KEY),
        "gemini_model": GEMINI_MODEL,
        "max_attachment_mb": ATTACHMENT_MAX_MB,
        "attachments_cleanup_days": ATTACHMENT_CLEANUP_DAYS,
        "attachments_max_project_mb": ATTACHMENT_MAX_PROJECT_MB,
        "history_max_items_per_tab": HISTORY_MAX_ITEMS_PER_TAB,
        "pdf_preview": HAS_PDFIUM,
    })

def _extract_file_content(file_path: str, filename: str, mime: str) -> str:
    """Processa um arquivo e retorna texto para enviar ao Claude.
    Imagens: retorna o caminho em disco (Claude usa Read).
    PDFs: extrai texto inline.
    Outros: lê o conteúdo como texto.
    """
    ext = os.path.splitext(filename)[1].lower()

    # --- Imagem: apenas referencia o caminho; Claude lê com Read ---
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic", ".heif") or mime.startswith("image/"):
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


# ── Extração dedicada ao PREVIEW (cache + limite + xlsx→tabela + .doc) ────────
_PREVIEW_CACHE = {}          # (path, mtime, size) -> {"text": str, "fmt": str}
_PREVIEW_CACHE_MAX = 64
_PREVIEW_MAX_CHARS = 200_000


def _xlsx_to_markdown(file_path: str, filename: str) -> str:
    """Renderiza planilhas como tabelas Markdown (bem mais legível no celular)."""
    import openpyxl as _openpyxl
    wb = _openpyxl.load_workbook(file_path, read_only=True, data_only=True)
    MAX_ROWS, MAX_COLS = 200, 30
    out = [f"# 📊 {filename}"]
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        out.append(f"\n## {sheet_name}\n")
        rows = []
        for row in ws.iter_rows(values_only=True):
            vals = ["" if c is None else str(c).replace("|", "\\|").replace("\n", " ")
                    for c in row[:MAX_COLS]]
            if any(v.strip() for v in vals):
                rows.append(vals)
            if len(rows) >= MAX_ROWS:
                break
        if not rows:
            out.append("*(vazia)*")
            continue
        ncols = max(len(r) for r in rows)
        rows = [r + [""] * (ncols - len(r)) for r in rows]
        header = rows[0]
        out.append("| " + " | ".join(header) + " |")
        out.append("| " + " | ".join(["---"] * ncols) + " |")
        for r in rows[1:]:
            out.append("| " + " | ".join(r) + " |")
        total = ws.max_row or len(rows)
        if total > MAX_ROWS:
            out.append(f"\n*… {total - MAX_ROWS} linha(s) a mais — baixe para ver tudo.*")
    wb.close()
    return "\n".join(out)


def _doc_to_text(file_path: str, filename: str):
    """Converte .doc legado para texto via LibreOffice headless, se disponível.
    Retorna (texto, True) em sucesso; (mensagem, False) caso contrário."""
    import shutil as _shutil
    import subprocess as _sp
    import tempfile as _tf
    soffice = _shutil.which("soffice") or _shutil.which("libreoffice")
    if not soffice:
        return ("[Documento Word legado (.doc): " + filename + "]\n"
                "Para pré-visualizar .doc, instale o LibreOffice (fornece 'soffice').\n"
                "Alternativa: converta para .docx.", False)
    try:
        tmp = _tf.mkdtemp(prefix="docprev_")
        _sp.run([soffice, "--headless", "--convert-to", "txt:Text",
                 "--outdir", tmp, file_path],
                check=True, capture_output=True, timeout=60)
        base = os.path.splitext(os.path.basename(file_path))[0] + ".txt"
        out_path = os.path.join(tmp, base)
        if os.path.isfile(out_path):
            with open(out_path, "r", encoding="utf-8", errors="replace") as f:
                return (f"[Documento Word: {filename}]\n\n{f.read()}", True)
        return (f"[Falha ao converter {filename}: saída não encontrada]", False)
    except Exception as e:
        return (f"[Erro ao converter .doc {filename}: {e}]", False)


def extract_for_preview(target) -> dict:
    """Extrai texto para o preview, com cache por (path, mtime, size), limite de
    tamanho e renderização especial de planilhas (Markdown). Retorna
    {'text': str, 'fmt': 'markdown'|'text', 'truncated': bool}."""
    try:
        st = target.stat()
        cache_key = (str(target), int(st.st_mtime), st.st_size)
    except Exception:
        cache_key = None
    if cache_key and cache_key in _PREVIEW_CACHE:
        return _PREVIEW_CACHE[cache_key]

    ext = target.suffix.lower()
    fmt = "text"
    try:
        if ext in (".xlsx", ".xls"):
            text, fmt = _xlsx_to_markdown(str(target), target.name), "markdown"
        elif ext == ".doc":
            text, _ok = _doc_to_text(str(target), target.name)
        else:
            text = _extract_file_content(str(target), target.name, "")
    except Exception as e:
        text = f"[Erro ao extrair texto de {target.name}: {e}]"

    truncated = len(text) > _PREVIEW_MAX_CHARS
    if truncated:
        text = (text[:_PREVIEW_MAX_CHARS] +
                f"\n\n[... truncado: {_PREVIEW_MAX_CHARS:,} de {len(text):,} caracteres. "
                "Baixe o arquivo para ver tudo. ...]")
    result = {"text": text, "fmt": fmt, "truncated": truncated}
    if cache_key:
        if len(_PREVIEW_CACHE) >= _PREVIEW_CACHE_MAX:
            _PREVIEW_CACHE.clear()
        _PREVIEW_CACHE[cache_key] = result
    return result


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
        prune_old_attachments()
        filename = file.filename or "arquivo"
        suffix = os.path.splitext(filename)[1].lower()
        if suffix and suffix not in _ALLOWED_UPLOAD_EXTS:
            _exts = ", ".join(sorted(e.lstrip(".") for e in _ALLOWED_UPLOAD_EXTS))
            return JSONResponse(
                {"error": f"Tipo de arquivo não suportado: {suffix or filename}. "
                          f"Extensões permitidas: {_exts}."},
                status_code=415,
            )
        # Verifica tamanho via Content-Length antes de gravar em disco.
        # Usa o maior entre o limite de upload e o de anexo (configurável).
        max_bytes = max(MAX_UPLOAD_SIZE, ATTACHMENT_MAX_MB * 1024 * 1024)
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > max_bytes + 8192:  # 8 KB de overhead do multipart
            return JSONResponse(
                {"error": f"Arquivo muito grande. Máximo permitido: {max_bytes // (1024*1024)} MB."},
                status_code=413,
            )
        # os.path.basename garante que nomes como "../../evil.sh" não escapem do diretório
        safe_name = f"{secrets.token_hex(4)}_{os.path.basename(filename)}"
        tmp_path = os.path.join(UPLOAD_TMP_DIR, safe_name)
        # Verificação de tamanho DURANTE a escrita (Content-Length pode faltar/mentir). (#11)
        written = 0
        too_big = False
        with open(tmp_path, "wb") as f:
            while True:
                chunk = await file.read(65536)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    too_big = True
                    break
                f.write(chunk)
        if too_big:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            return JSONResponse(
                {"error": f"Arquivo muito grande. Máximo permitido: {max_bytes // (1024*1024)} MB."},
                status_code=413,
            )
        # Antivírus opcional: se houver clamscan no host, rejeita infectados. (#12)
        virus = _clamscan(tmp_path)
        if virus:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            return JSONResponse({"error": f"Arquivo rejeitado pelo antivírus: {virus}"},
                                status_code=422)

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


# ── P10.1.13.1: ditado nas abas normais, reutilizando o serviço de transcrição do Brain (cw/obrain/voice.py) ──
def _tab_voice_service():
    from cw.obrain import voice as _ov
    return _ov, _ov.get_service(os.path.join(DATA_DIR, "orbita_brain"))


def _tab_voice_guard(request, mutate=True):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if mutate and not _same_origin(request):
        return JSONResponse({"error": "origem inválida"}, status_code=403)
    return None


async def api_voice_status(request):
    bad = _tab_voice_guard(request, mutate=False)
    if bad:
        return bad
    _ov, v = _tab_voice_service()
    return JSONResponse({"ok": True, **v.status()})


_HTTPS_CACHE = {"t": 0.0, "v": None}
_HTTPS_TTL = 20.0


def _https_info():
    """P10.1.13.5: leitura (cacheada) do HTTPS privado deste PC. Nunca executa serve/cert/funnel."""
    from cw import https_access as _ha
    now = time.time()
    if _HTTPS_CACHE["v"] is not None and now - _HTTPS_CACHE["t"] < _HTTPS_TTL:
        return _HTTPS_CACHE["v"]
    if is_server_instance():
        info = {"state": _ha.UNAVAILABLE, "reason": "server_instance", "https_url": "", "dns": "", "https_port": 0, "commands": None}
    else:
        exe, _src = _ts.locate()
        if not exe:
            info = {"state": _ha.UNAVAILABLE, "reason": "tailscale_missing", "https_url": "", "dns": "", "https_port": 0, "commands": None}
        else:
            # o Serve aponta para o 127.0.0.1: vale a porta de loopback (difere da pública se outro programa a ocupa)
            info = _ha.collect(_LOCAL_PORT, exe, _ts._real_run, timeout=3.0)
    _HTTPS_CACHE.update(t=now, v=info)
    return info


def _https_link() -> str:
    """P10.1.49: endereço https validado deste Órbita para QR/links, ou "" (sem rota, erro ou timeout)."""
    from cw import https_access as _ha
    try:
        info = _https_info()
        url = info.get("https_url") or ""
        return url if url and _ha.validate_target(url, info) else ""
    except Exception:
        log.warning("leitura do HTTPS do Tailscale falhou; seguindo sem o link https")
        return ""


async def api_https_access(request):
    """Endereço HTTPS privado validado (para o botão do ditado). Comandos de configuração só para o administrador."""
    bad = _tab_voice_guard(request, mutate=False)
    if bad:
        return bad
    info = await asyncio.to_thread(_https_info)
    pub = {k: info.get(k, "") for k in ("state", "reason", "https_url", "dns", "https_port")}
    pub["local_port"] = _LOCAL_PORT
    if _is_admin_req(request):
        pub["commands"] = info.get("commands")
        pub["planned_url"] = info.get("planned_url", "")
    return JSONResponse({"ok": True, **pub}, headers={"Cache-Control": "no-store"})


async def api_voice_transcribe(request):
    """Corpo = bytes do áudio (WAV 16 kHz do navegador). ?tab=<chave>&uid=&lang=&normalize=. Só devolve texto; nunca envia à aba."""
    bad = _tab_voice_guard(request)
    if bad:
        return bad
    key = request.query_params.get("tab") or ""
    if key not in S.paths:
        return JSONResponse({"ok": False, "error": "aba não encontrada", "code": "no_tab"}, status_code=404)
    _ov, v = _tab_voice_service()
    lang = request.query_params.get("lang") or ""        # vazio = idioma salvo nos ajustes
    if lang and not (2 <= len(lang) <= 8 and lang.replace("-", "").isalpha()):
        lang = ""
    cl = request.headers.get("content-length")
    try:
        r = await v.transcribe("tab:" + key, request.query_params.get("uid") or None, request.stream(),
                               int(cl) if cl and cl.isdigit() else None, request.is_disconnected, lang,
                               request.query_params.get("normalize") != "0")
    except _ov.VoiceError as e:
        return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=e.status)
    except asyncio.CancelledError:
        return JSONResponse({"ok": False, "error": "cancelado", "code": "cancelled"}, status_code=499)
    return JSONResponse(r, headers={"Cache-Control": "no-store"})


async def api_voice_config(request):
    """Só o consentimento da Groq (aceite na 1ª vez). Motor e demais ajustes seguem pelo Brain."""
    bad = _tab_voice_guard(request)
    if bad:
        return bad
    try:
        body = await request.json()
    except Exception:
        body = {}
    _ov, v = _tab_voice_service()
    b = body if isinstance(body, dict) else {}
    try:
        c = v.set_config(engine=b.get("engine") if b.get("engine") in ("auto", "groq", "local_whisper", "off") else None,
                         groq_consent=bool(b["groq_consent"]) if "groq_consent" in b else None,
                         **{k: b[k] for k in ("language", "temperature", "context", "groq_model") if k in b})
    except _ov.VoiceError as e:
        return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=e.status)
    return JSONResponse({"ok": True, "config": c})


async def api_voice_groq_key(request):
    """Cadastra/substitui ({"key": "..."}) ou remove ({"key": ""}) a GROQ_API_KEY no .env de DATA_DIR. Nunca devolve a chave."""
    bad = _tab_voice_guard(request)
    if bad:
        return bad
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not _is_admin_req(request):     # credencial do PC: só o administrador cadastra/substitui/remove
        return JSONResponse({"ok": False, "error": "Apenas o administrador do Órbita pode alterar a chave da Groq.", "code": "admin_only"}, status_code=403)
    _ov, v = _tab_voice_service()
    k = (body or {}).get("key") if isinstance(body, dict) else None
    if not isinstance(k, str):
        return JSONResponse({"ok": False, "error": "informe 'key' (vazio remove)", "code": "bad_key"}, status_code=400)
    try:
        has = _ov.set_groq_key(os.path.join(DATA_DIR, ".env"), k)
    except _ov.VoiceError as e:
        return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=e.status)
    except OSError:
        return JSONResponse({"ok": False, "error": "Não consegui gravar o .env.", "code": "env_write"}, status_code=500)
    v.last_test = None
    return JSONResponse({"ok": True, "key_configured": has}, headers={"Cache-Control": "no-store"})


async def api_voice_groq_test(request):
    """{"mode": "connection"} (sem custo) ou {"mode": "transcription", "confirm_cost": true} (1 s de silêncio; pode ter custo mínimo)."""
    bad = _tab_voice_guard(request)
    if bad:
        return bad
    try:
        body = await request.json()
    except Exception:
        body = {}
    b = body if isinstance(body, dict) else {}
    mode = b.get("mode")
    _ov, v = _tab_voice_service()
    if mode not in ("connection", "transcription"):
        return JSONResponse({"ok": False, "error": "mode inválido", "code": "bad_mode"}, status_code=400)
    if mode == "transcription" and b.get("confirm_cost") is not True:
        return JSONResponse({"ok": False, "error": "Confirme o envio de um áudio de teste à Groq (pode gerar custo mínimo).", "code": "consent_required"}, status_code=403)
    try:
        fn = _ov.groq_check_connection if mode == "connection" else _ov.groq_test_transcription
        r = await asyncio.to_thread(fn)
    except _ov.VoiceError as e:
        v.record_test(mode, e)
        return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=e.status)
    v.record_test(mode)
    return JSONResponse({"ok": True, "mode": mode, **r}, headers={"Cache-Control": "no-store"})


async def api_voice_cancel(request):
    bad = _tab_voice_guard(request)
    if bad:
        return bad
    try:
        body = await request.json()
    except Exception:
        body = {}
    _ov, v = _tab_voice_service()
    return JSONResponse({"ok": True, **v.cancel("tab:" + str((body or {}).get("tab") or ""), (body or {}).get("uid"))})


# ── P10.1.23.3: resposta falada (edge-tts). Áudio só em memória; texto só sai com consentimento ──
async def api_tts_status(request):
    bad = _tab_voice_guard(request, mutate=False)
    if bad:
        return bad
    from cw import tts as _tts
    return JSONResponse({"ok": True, **_tts.status()})


async def api_tts_speak(request):
    bad = _tab_voice_guard(request)
    if bad:
        return bad
    from cw import tts as _tts
    try:
        b = await request.json()
    except Exception:
        b = {}
    b = b if isinstance(b, dict) else {}
    try:
        part = b.get("part", 0)
        audio = await _tts.speak(b.get("text"), b.get("voice"), b.get("consent"), b.get("id"), part=part)
        total = _tts.parts_count(b.get("text"))
    except _tts.TtsError as e:
        return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=e.status)
    except asyncio.CancelledError:
        return JSONResponse({"ok": False, "error": "cancelado", "code": "cancelled"}, status_code=499)
    from starlette.responses import Response
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store", "X-Tts-Parts": str(total)})


async def api_tts_cancel(request):
    bad = _tab_voice_guard(request)
    if bad:
        return bad
    from cw import tts as _tts
    try:
        b = await request.json()
    except Exception:
        b = {}
    return JSONResponse({"ok": True, "cancelled": _tts.cancel((b or {}).get("id") if isinstance(b, dict) else None)})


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
    cfg_path = os.path.join(DATA_DIR, "claude_web_config.json")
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


# ── Modelo padrão para abas novas (P32) ───────────────────────────────────────
# Regra ÚNICA: cada aba nova nasce com um modelo EXPLÍCITO gravado na própria aba
# (session_meta.claude_model). O padrão é salvo por usuário no banco (users.default_model).
# O CLAUDE_MODEL global fica só como fallback de abas ANTIGAS sem modelo gravado,
# para que mudar o padrão nunca altere abas existentes.
DEFAULT_TAB_MODEL_ID = "claude-sonnet-5-5"
_LEGACY_PREFS_FILE = os.path.join(DATA_DIR, "claude_web_prefs.json")   # usuário sem linha no banco (token local)


def _legacy_pref_get(name):
    try:
        with open(_LEGACY_PREFS_FILE, "r", encoding="utf-8") as f:
            return (json.load(f) or {}).get(name)
    except Exception:
        return None


def _legacy_pref_set(name, value):
    try:
        with open(_LEGACY_PREFS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f) or {}
    except Exception:
        data = {}
    data[name] = value
    _atomic_write_json(_LEGACY_PREFS_FILE, data)


async def _saved_default_model(user):
    """Modelo padrão salvo do usuário (None se nunca definido)."""
    uid = (user or {}).get("id")
    if uid and _db.db_enabled():
        try:
            return await _db.get_user_default_model(uid)
        except Exception:
            log.exception("falha ao ler default_model do usuario %s", uid)
    return _legacy_pref_get("default_model")


def _model_is_known(model):
    known = _known_claude_model_ids()
    return model in known or any(_norm_model_id(k) == _norm_model_id(model) for k in known)


async def resolve_default_model(user):
    """(model_id_efetivo, aviso|None). Se o salvo deixou de existir, cai para
    DEFAULT_TAB_MODEL_ID e devolve um aviso em português."""
    saved = await _saved_default_model(user)
    if not saved:
        return DEFAULT_TAB_MODEL_ID, None
    if MODEL_STATUS.is_unavailable(saved):
        return DEFAULT_TAB_MODEL_ID, (
            f"O modelo padrão salvo ({_model_display_name(saved)}) não está disponível para a sua conta. "
            f"Usando {_model_display_name(DEFAULT_TAB_MODEL_ID)}; escolha outro em Configurações > Modelos.")
    if _model_is_known(saved):
        return saved, None
    return DEFAULT_TAB_MODEL_ID, (
        f"O modelo padrão salvo ({saved}) não está mais disponível. "
        f"Usando {DEFAULT_TAB_MODEL_ID}; escolha outro em Configurações > Modelos.")


def _request_user_sync(request):
    return getattr(getattr(request, "state", None), "user", None)


async def api_default_model_get(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    user = _request_user_sync(request)
    model, warning = await resolve_default_model(user)
    return JSONResponse({"model": model, "saved": await _saved_default_model(user),
                         "fallback_id": DEFAULT_TAB_MODEL_ID, "warning": warning})


async def api_default_model_set(request):
    """Define o modelo padrão das abas novas (por usuário, vale em todos os dispositivos)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    model = (body.get("model") or "").strip()
    if not model:
        return JSONResponse({"error": "model obrigatorio"}, status_code=400)
    ok_fmt, model, err_fmt = _mcat.validate_model_id(model)     # P10.1.30
    if not ok_fmt:
        return JSONResponse({"error": err_fmt}, status_code=400)
    if not _model_is_known(model):
        if not body.get("custom"):
            return JSONResponse({"error": "modelo desconhecido"}, status_code=400)
        _CATALOG.add_custom(model, _known_claude_model_ids())    # ID personalizado vira opção lembrada
        _MODELS_CACHE["data"] = None
    if MODEL_STATUS.is_unavailable(model):
        return JSONResponse({"error": f"O modelo {_model_display_name(model)} não está disponível para a sua conta"},
                            status_code=409)
    user = _request_user_sync(request)
    uid = (user or {}).get("id")
    saved = False
    if uid and _db.db_enabled():
        saved = await _db.set_user_default_model(uid, model)
    if not saved:
        _legacy_pref_set("default_model", model)
    return JSONResponse({"ok": True, "model": model})


async def api_tab_model(request):
    """Troca o modelo do Claude de UMA aba (por aba, persistido em session_meta).

    - Se a aba estiver ociosa: reabre a sessão Claude já com o novo modelo
      (contexto preservado via claude_session_id). Aplica imediatamente.
    - Se a aba estiver ocupada: só persiste; o novo modelo vale a partir da
      próxima abertura/mensagem, sem interromper a execução atual (deferred).
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    model = (body.get("model") or "").strip()
    if not model:
        return JSONResponse({"error": "model obrigatorio"}, status_code=400)
    ok_fmt, model, err_fmt = _mcat.validate_model_id(model)     # P10.1.30: formato (o id vai ao CLI como argumento)
    if not ok_fmt:
        return JSONResponse({"error": err_fmt}, status_code=400)
    if key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if provider_for_key(key) != "claude":
        return JSONResponse({"error": "troca de modelo disponivel apenas para Claude"}, status_code=400)

    # Valida contra os modelos conhecidos (cache /api/models + fallback). (#3)
    # Não bloqueia — apenas avisa, pois a conta pode ter modelos fora da lista.
    known = _known_claude_model_ids()
    unknown = bool(known) and model not in known \
        and not any(_norm_model_id(k) == _norm_model_id(model) for k in known)

    if MODEL_STATUS.is_unavailable(model):
        return JSONResponse({"error": f"O modelo {_model_display_name(model)} não está disponível para a sua conta"},
                            status_code=409)
    if unknown and body.get("custom"):
        _CATALOG.add_custom(model, _known_claude_model_ids())
        _MODELS_CACHE["data"] = None
    set_claude_model_for_key(key, model)
    save_open_tabs()

    deferred = bool(S.busy.get(key))
    if not deferred:
        cwd = S.paths[key]
        session_id = key.rsplit("::", 1)[-1] if "::" in key else None
        await _detach_provider_client(key)
        await open_provider_session(cwd, session_id, "claude")

    broadcast({"type": "tab_model_changed", "key": key, "model": model, "deferred": deferred})
    resent = False
    last = _LAST_SENT.get(key)
    if body.get("resend") and last and not deferred:
        resent = True
        asyncio.create_task(run_send(last["text"], key, display_text=last.get("display_text"),
                                     file_names=last.get("file_names"),
                                     attachments=last.get("attachments"), resend=True))
    return JSONResponse({"ok": True, "model": model, "deferred": deferred,
                         "unknown": unknown, "resent": resent})


# ── P33: tarefas em segundo plano (API) ─────────────────────────────────────
async def api_bg_tasks(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "")
    return JSONResponse(_bg_state_event(key))


async def api_bg_tasks_all(request):
    """Estado das tarefas de TODAS as abas abertas que têm alguma (para a sidebar e a Visão Geral)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({"tabs": [_bg_state_event(k) for k in list(BG.tasks) if k in S.paths and BG.tasks.get(k)]})


async def api_bg_task_output(request):
    """Saída (ao vivo) de uma tarefa. ?key&id[&offset=N] -> {text,size,reset,status}.
    Só lê o arquivo que o próprio SDK informou para aquela tarefa."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "")
    t = BG.get(key, request.query_params.get("id", ""))
    if not t:
        return JSONResponse({"error": "tarefa nao encontrada"}, status_code=404)
    path = t.get("output_file")
    if not path:
        return JSONResponse({"text": "", "size": 0, "reset": True, "status": t["status"], "has_output": False})
    off = request.query_params.get("offset")
    res = await asyncio.to_thread(_bg.tail_file, path, int(off) if (off or "").lstrip("-").isdigit() else None)
    res.update(status=t["status"], has_output=True)
    return JSONResponse(res)


async def api_bg_task_stop(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    tid = (body.get("id") or "").strip()
    t = BG.get(key, tid)
    client = S.clients.get(key)
    if not t or t["status"] != "running":
        return JSONResponse({"error": "tarefa nao esta rodando"}, status_code=404)
    if not isinstance(client, ClaudeSDKClient):
        return JSONResponse({"error": "sessao indisponivel"}, status_code=409)
    try:
        await client.stop_task(tid)
    except Exception as e:
        log.exception("erro ao parar tarefa %s", tid)
        return JSONResponse({"error": f"Não foi possível parar a tarefa: {e}"}, status_code=500)
    # Se a aba está ociosa e sem ouvinte, garante que o 'stopped' seja recebido.
    if not S.busy.get(key):
        _ensure_idle_listener(key)
    return JSONResponse({"ok": True})


async def api_bg_task_ignore(request):
    """P10.1.48: "Não esperar esta tarefa". A tarefa deixa de bloquear a conclusão; o processo NÃO é encerrado. Idempotente."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    tid = (body.get("id") or "").strip()
    t = BG.get(key, tid)
    if not t:
        return JSONResponse({"error": "tarefa nao encontrada"}, status_code=404)
    if t["status"] != "running":
        return JSONResponse({"ok": True})
    pend = _PENDING_END.get(key)
    rid = pend["rid"] if pend else _CUR_RUN.get(key)
    if rid:                                  # grava a escolha ANTES de liberar a conclusão
        try:
            svc = _obrain_service()
            await asyncio.to_thread(svc.store.ignore_bg_task, rid, tid, t.get("description") or tid)
        except Exception:
            log.exception("P10.1.48: falha ao gravar a escolha")
            return JSONResponse({"error": "Não foi possível gravar a escolha. Tente de novo."}, status_code=500)
    BG.ignore(key, tid)
    _persist_pending(key, emit_update=key in _PENDING_END and not S.busy.get(key))
    if not S.busy.get(key):
        _ensure_idle_listener(key)
    broadcast(_bg_state_event(key))
    return JSONResponse({"ok": True})


async def api_tab_avoid_bg(request):
    """'Evitar tarefas em segundo plano' por aba. Vale na próxima abertura da sessão
    (aplica já se a aba estiver ociosa; reabre preservando o contexto)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if key not in S.paths or provider_for_key(key) != "claude":
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    val = body.get("value")           # True / False / None (= seguir o padrão)
    meta = S.session_meta.get(key)
    if meta is not None:
        meta["avoid_bg"] = None if val is None else bool(val)
        mark_session_meta_dirty()
    deferred = bool(S.busy.get(key))
    if not deferred:
        cwd = S.paths[key]
        session_id = key.rsplit("::", 1)[-1] if "::" in key else None
        await _detach_provider_client(key)
        await open_provider_session(cwd, session_id, "claude")
    broadcast({"type": "tab_avoid_bg", "key": key, "value": val, "effective": avoid_bg_for_key(key),
               "deferred": deferred})
    return JSONResponse({"ok": True, "effective": avoid_bg_for_key(key), "deferred": deferred})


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
        "avoid_bg_default": bool(body.get("avoid_bg_default", AVOID_BG_DEFAULT)),
        "lazy_start": bool(body.get("lazy_start", LAZY_START)),
        "idle_suspend_minutes": max(0, min(1440, int(body.get("idle_suspend_minutes", IDLE_SUSPEND_MINUTES) or 0))),
        "project_folders": [p.strip() for p in body.get("project_folders", "").split("\n") if p.strip()],
        # raízes de projeto são geridas por /api/add_scan_root e /api/remove_scan_root
        "scan_roots": list(_read_cfg().get("scan_roots") or USER_SCAN_ROOTS),
        "scan_roots_prompted": bool(_read_cfg().get("scan_roots_prompted")),
        "quick_prompts": list(QUICK_PROMPTS),               # copia da lista antiga (P44 migrou para cards)
        "project_quick_prompts": dict(PROJECT_QUICK_PROMPTS),
        "quick_prompt_cards": list(QUICK_CARDS),
        "gemini_api_key": body.get("gemini_api_key", GEMINI_API_KEY),
        "gemini_model": body.get("gemini_model", GEMINI_MODEL),
        "codex_model": body.get("codex_model", CODEX_MODEL),
        "max_attachment_mb": int(body.get("max_attachment_mb", ATTACHMENT_MAX_MB) or MAX_ATTACHMENT_MB_DEFAULT),
        "attachments_cleanup_days": int(body.get("attachments_cleanup_days", ATTACHMENT_CLEANUP_DAYS) or 0),
        "attachments_max_project_mb": int(body.get("attachments_max_project_mb", ATTACHMENT_MAX_PROJECT_MB) or 0),
        "history_max_items_per_tab": int(body.get("history_max_items_per_tab", HISTORY_MAX_ITEMS_PER_TAB) or 0),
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
        return JSONResponse({"ports": await asyncio.to_thread(list_open_ports, PORT), "self_port": PORT})
    except Exception as e:
        log.exception("erro api_ports")
        return JSONResponse({"error": str(e)}, status_code=500)


async def api_ports_orphans(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        return JSONResponse({"orphans": await asyncio.to_thread(list_orphan_dev_processes)})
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
        name = S.labels.get(path) or project_display_name(path) or path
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
        all_ports = await asyncio.to_thread(list_open_ports, PORT)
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
        all_ports = await asyncio.to_thread(list_open_ports, PORT)
    except Exception as e:
        log.exception("erro conflict_info list_open_ports")
        return JSONResponse({"error": str(e)}, status_code=500)

    proc_info = next((p for p in all_ports if p["port"] == port_num), None)

    # Descobre qual projeto tem essa porta configurada
    owner_project = None
    for path, ports in S.project_ports.items():
        if port_num in ports:
            name = S.labels.get(path) or project_display_name(path) or path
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


def _is_in_allowed_roots(target) -> bool:
    """Valida um caminho absoluto contra os roots globais permitidos
    (PROJECT_FOLDERS + SCAN_ROOTS). Usado quando não há aba/projeto associado,
    permitindo preview/download direto de qualquer arquivo dentro desses roots."""
    try:
        real_str = os.path.normcase(str(target))
        allowed_roots = list(PROJECT_FOLDERS) + list(SCAN_ROOTS)
        for r in allowed_roots:
            base = os.path.normcase(os.path.realpath(r))
            if real_str == base or real_str.startswith(base + os.sep):
                return True
    except Exception:
        pass
    return False


# ── P10.1.43: filtro de segredos e de caminho do modo Arquivos nas rotas antigas ──
def _file_roots():
    return list(PROJECT_FOLDERS) + list(SCAN_ROOTS) + _pf_known_projects()


def _claude_dirs():
    """Unicas pastas sob ~/.claude que o app serve (planos e transcricoes)."""
    home = os.path.join(os.path.expanduser("~"), ".claude")
    return [os.path.join(home, "plans"), os.path.join(home, "projects")]


def _file_hidden(path, guard=None) -> bool:
    return _fbr.hidden(str(path), _file_roots(), guard or _fb_guard(), trusted=_claude_dirs())


def _file_404():
    """Segredo, caminho recusado e arquivo inexistente respondem exatamente igual."""
    return JSONResponse({"error": _fbr.NOT_FOUND}, status_code=404)


def _file_outside(lexical):
    """Destino fora do permitido: se o caminho PEDIDO esta dentro (link/juncao que sai) finge inexistencia;
    senao mantem o 403 (a tela oferece adicionar a pasta)."""
    p = os.path.normcase(os.path.abspath(str(lexical)))
    for r in _file_roots():
        if r and p.startswith(os.path.normcase(os.path.abspath(r)).rstrip("\\/") + os.sep):
            return _file_404()
    return JSONResponse({"error": "acesso negado"}, status_code=403)


# Extensões de documento que têm texto extraível (preview via _extract_file_content)
_DOC_EXTS = {".docx", ".doc", ".pdf", ".xlsx", ".xls", ".pptx", ".ppt"}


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


async def api_file_exists(request):
    """Verifica se um arquivo ainda existe (para marcar links quebrados no painel).
    Aceita path relativo (com key) ou absoluto. Não valida roots (só checa existência
    dentro do projeto/roots já conhecidos)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    rel = request.query_params.get("path", "").strip().replace("\\", "/")
    if not rel or _fbr.unsafe_path(rel):
        return JSONResponse({"exists": False})
    from pathlib import Path as _Path
    candidate = _Path(rel)
    project_dir_raw = S.paths.get(key) if key else None
    try:
        if candidate.is_absolute():
            target = candidate
        elif project_dir_raw:
            target = _Path(project_dir_raw) / rel
        else:
            return JSONResponse({"exists": False})
        real = target.resolve()
        allowed = _is_in_allowed_roots(real) or _is_allowed_target(
            real, _Path(project_dir_raw or _claude_dirs()[0]).resolve())
        return JSONResponse({"exists": allowed and not _file_hidden(target) and real.is_file()})
    except Exception:
        return JSONResponse({"exists": False})


async def api_file_content(request):
    """Retorna o conteúdo de um arquivo para pré-visualização no app."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = request.query_params.get("key", "").strip()
    rel = request.query_params.get("path", "").strip().replace("\\", "/")
    if not rel:
        return JSONResponse({"error": "parametros ausentes"}, status_code=400)
    if _fbr.unsafe_path(rel):
        return _file_404()
    from pathlib import Path as _Path
    candidate = _Path(rel)
    project_dir_raw = S.paths.get(key) if key else None
    if project_dir_raw:
        # Fluxo com aba: resolve relativo contra o projeto e valida por projeto/.claude.
        project_dir = _Path(project_dir_raw).resolve()
        target = candidate.resolve() if candidate.is_absolute() else (project_dir / rel).resolve()
        lexical = candidate if candidate.is_absolute() else project_dir / rel
        if not _is_allowed_target(target, project_dir) and not _is_in_allowed_roots(target):
            return _file_outside(lexical)
    else:
        # Sem aba: exige caminho absoluto e valida pelos roots globais.
        if not candidate.is_absolute():
            return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
        target = candidate.resolve()
        lexical = candidate
        if not _is_in_allowed_roots(target):
            return _file_outside(lexical)
    if _file_hidden(lexical) or not target.is_file():
        return _file_404()
    # Documentos (docx/pdf/xlsx/pptx...): extrai texto em vez de tratar como binário.
    if target.suffix.lower() in _DOC_EXTS:
        res = extract_for_preview(target)
        return JSONResponse({"ok": True, "content": res["text"], "name": target.name,
                             "ext": target.suffix.lstrip("."), "extracted": True,
                             "fmt": res["fmt"], "truncated": res["truncated"]})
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


# ── P45: arquivos do projeto (aba "Arquivos") ────────────────────────────────
from cw import projectfiles as _pf


def _pf_known_projects():
    return list(dict.fromkeys(S.paths.values()))


def _pf_root(request, src=None):
    """Pasta do projeto do pedido (?project= ou ?key=). Levanta PathDenied se nao for permitida."""
    q = src if src is not None else request.query_params
    proj = (q.get("project") or "").strip()
    key = (q.get("key") or "").strip()
    if not proj and key:
        proj = S.paths.get(key, "")
    if _fbr.unsafe_path(proj):
        raise _pf.PathDenied(_fbr.NOT_FOUND, 404)
    root = _pf.validate_project(proj, _pf_known_projects(), list(PROJECT_FOLDERS) + list(SCAN_ROOTS))
    if _file_hidden(root):                        # pasta de credenciais ou de dados do Órbita
        raise _pf.PathDenied(_fbr.NOT_FOUND, 404)
    return root


def _pf_path(root, rel):
    """safe_join + pastas internas do Órbita (os nomes sensiveis o safe_join ja recusa)."""
    real = _pf.safe_join(root, rel)
    if _fb_guard().path_blocked(real):
        raise _pf.PathDenied(_fbr.NOT_FOUND, 404)
    return real


def _pf_err(e):
    return JSONResponse({"error": str(e)}, status_code=getattr(e, "status", 403))


async def api_pf_tree(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        root = _pf_root(request)
        hidden = request.query_params.get("hidden") in ("1", "true")
        _pf_path(root, request.query_params.get("dir", ""))
        d = await asyncio.to_thread(_pf.list_dir, root, request.query_params.get("dir", ""), hidden, _fb_guard())
        d["project"] = root
        return JSONResponse(d, headers={"Cache-Control": "no-store"})
    except _pf.PathDenied as e:
        return _pf_err(e)


async def api_pf_search(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        root = _pf_root(request)
        hidden = request.query_params.get("hidden") in ("1", "true")
        d = await asyncio.to_thread(_pf.search, root, request.query_params.get("q", ""), hidden, guard=_fb_guard())
        return JSONResponse(d, headers={"Cache-Control": "no-store"})
    except _pf.PathDenied as e:
        return _pf_err(e)


async def api_pf_info(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        root = _pf_root(request)
        _pf_path(root, request.query_params.get("path", ""))
        d = await asyncio.to_thread(_pf.file_info, root, request.query_params.get("path", ""))
        d["desktop"] = _is_local_request(request)
        return JSONResponse(d, headers={"Cache-Control": "no-store"})
    except _pf.PathDenied as e:
        return _pf_err(e)


async def api_pf_text(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        root = _pf_root(request)
        qp = request.query_params
        _pf_path(root, qp.get("path", ""))
        d = await asyncio.to_thread(
            _pf.read_text, root, qp.get("path", ""), qp.get("offset", "0") or 0,
            qp.get("length") or None)
        return JSONResponse(d, headers={"Cache-Control": "no-store"})
    except _pf.PathDenied as e:
        return _pf_err(e)
    except ValueError:
        return JSONResponse({"error": "parametros invalidos"}, status_code=400)


async def api_pf_raw(request):
    """Serve o arquivo cru (imagem, pdf, video...) com cabecalhos que impedem script (SVG/HTML)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        root = _pf_root(request)
        real = _pf_path(root, request.query_params.get("path", ""))
    except _pf.PathDenied as e:
        return _pf_err(e)
    if not os.path.isfile(real):
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    dl = request.query_params.get("dl") in ("1", "true")
    headers = _pf.raw_headers(real, download=dl)
    return FileResponse(path=real, media_type=_pf.mime_of(real), headers=headers)


async def api_pf_locate(request):
    """Caminho absoluto -> {project, rel}. Usado por links de caminho e pelo Telegram."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path = (request.query_params.get("path") or "").strip()
    if _fbr.unsafe_path(path) or (path and os.path.isabs(path) and _file_hidden(path)):
        return _file_404()
    hit = _pf.locate(path, _pf_known_projects(), list(PROJECT_FOLDERS) + list(SCAN_ROOTS))
    if not hit:
        return JSONResponse({"error": "fora das pastas permitidas"}, status_code=403)
    return JSONResponse({"project": hit[0], "rel": hit[1], "name": os.path.basename(hit[1])})


async def api_pf_desktop(request):
    """POST {project, path, action: 'open'|'vscode'} - so no proprio computador (app desktop)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_local_request(request):
        return JSONResponse({"error": "so no computador onde o Orbita roda"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    try:
        root = _pf_root(request, {"project": (body.get("project") or ""), "key": (body.get("key") or "")})
        real = _pf_path(root, body.get("path", ""))
    except _pf.PathDenied as e:
        return _pf_err(e)
    if not os.path.exists(real):
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    try:
        if body.get("action") == "vscode":
            subprocess.Popen(["code", real], **NOWIN)
        elif sys.platform.startswith("win"):
            os.startfile(real)  # noqa: S606 - arquivo ja validado dentro do projeto
        elif sys.platform == "darwin":
            subprocess.Popen(["open", real], **NOWIN)
        else:
            subprocess.Popen(["xdg-open", real], **NOWIN)
        return JSONResponse({"ok": True})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── P10.1.42: modo "Arquivos" (SOMENTE LEITURA, só administrador) ─────────────
from cw import filebrowser as _fbr

_FB_POOL = None


def _fb_guard():
    """Dados internos do Órbita que o modo Arquivos nunca mostra (inclui o data dir do app instalado)."""
    prot = list(_protected_paths())
    if os.name == "nt":
        prot.append(os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Orbita"))
    else:
        prot.append(os.path.expanduser("~/Library/Application Support/Orbita"))
        prot.append(os.path.expanduser("~/.local/share/Orbita"))
    prot.append(_fb_thumb_dir())
    return _fbr.Guard(prot, data_top=DATA_DIR if DATA_DIR == _HERE else "")


def _fb_thumb_dir():
    return os.path.join(DATA_DIR, "thumbs_arquivos")


def _fb_store():
    return _fbr.RootStore(os.path.join(DATA_DIR, "arquivos_roots.json"))


def _fb_projects():
    # só o que o usuário configurou/abriu (sem o fallback "home" de SCAN_ROOTS)
    return list(S.paths.values()) + list(USER_PROJECT_FOLDERS) + list(USER_SCAN_ROOTS)


async def _fb_run(fn, *args, **kw):
    """Trabalho de disco fora do event loop, num pool próprio (não esgota o executor padrão)."""
    global _FB_POOL
    if _FB_POOL is None:
        from concurrent.futures import ThreadPoolExecutor
        _FB_POOL = ThreadPoolExecutor(max_workers=3, thread_name_prefix="arquivos")
    return await asyncio.get_running_loop().run_in_executor(_FB_POOL, functools.partial(fn, *args, **kw))


def _fb_gate(request, mutate=False):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_admin_req(request):
        return JSONResponse({"error": "Apenas o administrador do Órbita acessa o modo Arquivos.", "code": "admin_only"}, status_code=403)
    if mutate and not _same_origin(request):
        return JSONResponse({"error": "origem não permitida", "code": "bad_origin"}, status_code=403)
    return None


def _fb_json(data, status=200):
    return JSONResponse(data, status_code=status, headers={"Cache-Control": "no-store"})


def _fb_roots():
    return _fbr.build_roots(_fb_projects(), _fb_store(), _fb_guard())


def _fb_root(rid):
    for r in _fb_roots():
        if r["id"] == rid:
            return r
    raise _fbr.Denied("pasta não permitida", 403)


def _fb_type(qp, default="all"):
    t = qp.get("type") or default
    return t if t in _fbr.TYPES else default


def _fb_handler(fn):
    """GET: aplica o portão, roda `fn(query)` fora do loop e converte Denied em resposta."""
    async def handler(request):
        denied = _fb_gate(request)
        if denied:
            return denied
        try:
            out = await _fb_run(fn, request.query_params)
        except _fbr.Denied as e:
            return _fb_json({"error": str(e)}, e.status)
        except _pf.PathDenied as e:
            return _fb_json({"error": str(e)}, e.status)
        except ValueError:
            return _fb_json({"error": "parâmetros inválidos"}, 400)
        return out if isinstance(out, Response) else _fb_json(out)
    return handler


def _fb_q_roots(qp):
    return {"roots": _fb_roots()}


def _fb_q_list(qp):
    root = _fb_root(qp.get("root", ""))
    return _fbr.list_dir(root["path"], qp.get("dir", ""), _fb_type(qp), _fb_guard())


def _fb_q_search(qp):
    guard, base = _fb_guard(), None
    if qp.get("root"):
        roots = [_fb_root(qp["root"])]
        base = _fbr.resolve(roots[0]["path"], qp.get("dir", ""), guard)
    else:
        roots = _fb_roots()
    return _fbr.search(roots, qp.get("q", "")[:200], _fb_type(qp), guard, base=base)


def _fb_q_recent(qp):
    roots = [_fb_root(qp["root"])] if qp.get("root") else _fb_roots()
    return _fbr.recent(roots, _fb_type(qp, "images"), _fb_guard(), limit=int(qp.get("limit") or 120))


def _fb_file(qp):
    root = _fb_root(qp.get("root", ""))
    real, st = _fbr.resolve_file(root["path"], qp.get("path", ""), _fb_guard())
    return root, real, st


def _fb_q_info(qp):
    root, real, st = _fb_file(qp)
    d = _pf.file_info(root["path"], os.path.relpath(real, root["path"]))
    d.update(root=root["id"], abs=real)
    return d


def _fb_q_text(qp):
    root, real, _st = _fb_file(qp)
    if os.path.splitext(real)[1].lower() in _DOC_EXTS:
        from pathlib import Path as _Path
        res = extract_for_preview(_Path(real))
        return {"text": res["text"], "next": None, "extracted": True, "fmt": res["fmt"], "truncated": res["truncated"]}
    return _pf.read_text(root["path"], os.path.relpath(real, root["path"]), qp.get("offset", "0") or 0, qp.get("length") or None)


def _fb_q_raw(qp):
    _root, real, _st = _fb_file(qp)
    download = qp.get("dl") in ("1", "true") or _pf.kind_of(real) not in ("image", "pdf", "video", "audio")
    return FileResponse(path=real, media_type=_pf.mime_of(real), headers=_pf.raw_headers(real, download=download))


def _fb_q_thumb(qp):
    _root, real, st = _fb_file(qp)
    if _pf.ext_of(real) == "svg":
        if st.st_size > _fbr.THUMB_MAX_SVG:
            raise _fbr.Denied("imagem grande demais para miniatura", 413)
        return FileResponse(path=real, media_type="image/svg+xml", headers=_pf.raw_headers(real))
    out = _fbr.thumbnail(real, st, _fb_thumb_dir())
    # a URL leva ?v=<mtime>: pode ficar no cache do navegador (privado)
    return FileResponse(path=out, media_type="image/webp",
                        headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})


async def api_fb_root_add(request):
    denied = _fb_gate(request, mutate=True)
    if denied:
        return denied
    body = await _json_body(request)
    try:
        rid = await _fb_run(_fb_store().add, str(body.get("path") or ""), _fb_guard())
    except _fbr.Denied as e:
        return _fb_json({"error": str(e)}, e.status)
    log.info("[arquivos] raiz adicionada (id %s)", rid)
    return _fb_json({"ok": True, "id": rid, "roots": await _fb_run(_fb_roots)})


async def api_fb_root_remove(request):
    denied = _fb_gate(request, mutate=True)
    if denied:
        return denied
    body = await _json_body(request)
    try:
        root = await _fb_run(_fb_root, str(body.get("id") or ""))
    except _fbr.Denied as e:
        return _fb_json({"error": str(e)}, e.status)
    await _fb_run(_fb_store().remove, root["path"])
    log.info("[arquivos] raiz removida da lista (id %s)", root["id"])
    return _fb_json({"ok": True, "roots": await _fb_run(_fb_roots)})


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
    if not rel:
        return JSONResponse({"error": "parametros ausentes"}, status_code=400)
    if _fbr.unsafe_path(rel):
        return _file_404()
    from pathlib import Path as _Path
    candidate = _Path(rel)
    project_dir_raw = S.paths.get(key) if key else None
    if project_dir_raw:
        project_dir = _Path(project_dir_raw).resolve()
        # Suporte a caminhos absolutos gerados pelo Claude (ex: C:\...\file.md)
        target = candidate.resolve() if candidate.is_absolute() else (project_dir / rel).resolve()
        # Segurança: dentro do projeto, da .claude do usuário, ou dos roots globais
        lexical = candidate if candidate.is_absolute() else project_dir / rel
        if not _is_allowed_target(target, project_dir) and not _is_in_allowed_roots(target):
            return _file_outside(lexical)
    else:
        # Sem aba: exige caminho absoluto e valida pelos roots globais.
        if not candidate.is_absolute():
            return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
        target = candidate.resolve()
        lexical = candidate
        if not _is_in_allowed_roots(target):
            return _file_outside(lexical)
    if _file_hidden(lexical) or not target.is_file():
        return _file_404()
    inline = request.query_params.get("inline") in ("1", "true", "yes")
    disp = "inline" if inline else "attachment"
    return FileResponse(
        path=str(target),
        filename=target.name,
        headers={"Content-Disposition": f'{disp}; filename="{target.name}"'},
    )


async def api_download_path(request):
    """Serve qualquer arquivo do PC pelo caminho absoluto para download no celular."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path_str = request.query_params.get("path", "").strip().replace("\\", "/")
    if not path_str:
        return JSONResponse({"error": "path ausente"}, status_code=400)
    if _fbr.unsafe_path(path_str):
        return _file_404()
    from pathlib import Path as _Path
    target = _Path(path_str)
    if not target.is_absolute():
        return JSONResponse({"error": "apenas caminhos absolutos sao permitidos"}, status_code=400)
    lexical, target = target, target.resolve()
    # Seguranca: o arquivo deve estar dentro dos roots permitidos
    real_str = os.path.normcase(str(target))
    allowed_roots = list(PROJECT_FOLDERS) + list(SCAN_ROOTS)
    if not any(real_str.startswith(os.path.normcase(os.path.realpath(r)) + os.sep)
               or real_str == os.path.normcase(os.path.realpath(r))
               for r in allowed_roots):
        readable = [str(_Path(r).resolve()) for r in allowed_roots]
        if _file_outside(lexical).status_code == 404:
            return _file_404()
        return JSONResponse({
            "error": "acesso negado — o arquivo deve estar em uma pasta permitida",
            "allowed_roots": readable,
        }, status_code=403)
    if _file_hidden(lexical) or not target.is_file():
        return _file_404()
    inline = request.query_params.get("inline") in ("1", "true", "yes")
    disp = "inline" if inline else "attachment"
    return FileResponse(
        path=str(target),
        filename=target.name,
        headers={"Content-Disposition": f'{disp}; filename="{target.name}"'},
    )


def _read_cfg():
    cfg_path = os.path.join(DATA_DIR, "claude_web_config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


async def api_add_scan_root(request):
    """Adiciona uma raiz de projetos (persistida no config).
    Usado pelo Settings, pelo assistente de 1a execução, pelo navegador de pastas
    e pelo botão 'adicionar pasta' quando um download dá 'acesso negado'."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    folder = (body.get("path") or body.get("folder") or "").strip()
    if not folder:
        return JSONResponse({"error": "path ausente"}, status_code=400)
    # Se vier o caminho de um arquivo, usa a pasta pai.
    if os.path.isfile(folder):
        folder = os.path.dirname(folder)
    if not os.path.isdir(folder):
        return JSONResponse({"error": "pasta nao encontrada"}, status_code=404)
    folder = os.path.abspath(folder)
    if _folders.is_never_listed(folder, _protected_paths()):
        return JSONResponse({"error": "esta pasta pertence ao proprio Orbita"}, status_code=403)
    cfg = _read_cfg()
    roots = list(cfg.get("scan_roots") or USER_SCAN_ROOTS)
    if not any(_folders.key(folder) == _folders.key(r) for r in roots):
        roots.append(folder)
    cfg["scan_roots"] = roots
    cfg["scan_roots_prompted"] = True
    save_config(cfg)
    return JSONResponse({"ok": True, "scan_roots": list(USER_SCAN_ROOTS)})


async def api_remove_scan_root(request):
    """Remove uma raiz de projetos configurada."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    folder = (body.get("path") or "").strip()
    if not folder:
        return JSONResponse({"error": "path ausente"}, status_code=400)
    cfg = _read_cfg()
    roots = [r for r in (cfg.get("scan_roots") or USER_SCAN_ROOTS)
             if _folders.key(r) != _folders.key(folder)]
    cfg["scan_roots"] = roots
    cfg["scan_roots_prompted"] = True
    save_config(cfg)
    return JSONResponse({"ok": True, "scan_roots": list(USER_SCAN_ROOTS)})


async def api_scan_roots(request):
    """GET: raízes configuradas + sugestões detectadas."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    roots = [{"path": r, "exists": os.path.isdir(r)} for r in
             (_read_cfg().get("scan_roots") or [])]
    return JSONResponse({
        "roots": roots,
        "suggestions": _folders.suggest_roots(),
        "home": os.path.expanduser("~"),
    })


async def api_scan_roots_dismiss(request):
    """Marca o assistente 'Onde ficam seus projetos?' como respondido/pulado."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    cfg = _read_cfg()
    cfg["scan_roots_prompted"] = True
    save_config(cfg)
    return JSONResponse({"ok": True})


async def api_recents_remove(request):
    """Tira um projeto da lista de Recentes (não apaga nada em disco)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    path = (body.get("path") or "").strip()
    if not path:
        return JSONResponse({"error": "path ausente"}, status_code=400)
    k = norm(path)
    S.recents = [p for p in S.recents if norm(p) != k]
    save_recents(S.recents)
    return JSONResponse({"ok": True})


_NATIVE_PICK_PS = (
    "Add-Type -AssemblyName System.Windows.Forms;"
    "Add-Type -AssemblyName System.Drawing;"
    "$o=New-Object System.Windows.Forms.Form;$o.TopMost=$true;"
    "$o.ShowInTaskbar=$false;$o.StartPosition='CenterScreen';"
    "$o.Size=New-Object System.Drawing.Size(0,0);$o.Show();"
    "$d=New-Object System.Windows.Forms.FolderBrowserDialog;"
    "$d.Description='Escolha a pasta do projeto';$d.ShowNewFolderButton=$true;"
    "if($d.ShowDialog($o) -eq 'OK'){[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "Write-Output $d.SelectedPath};$o.Close()"
)


def _native_picker_supported(request):
    """Seletor nativo só faz sentido no próprio PC (127.0.0.1) e fora de servidor."""
    return (_is_local_request(request) and not is_server_instance()
            and sys.platform in ("win32", "darwin"))


def _run_native_picker():
    """Abre o seletor de pastas do sistema num PROCESSO À PARTE (não disputa a
    thread principal com a bandeja). Retorna caminho, '' (cancelou) ou None (falhou)."""
    try:
        if sys.platform == "win32":
            r = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-STA",
                 "-WindowStyle", "Hidden", "-Command", _NATIVE_PICK_PS],
                capture_output=True, timeout=600, **NOWIN)
            out = r.stdout.decode("utf-8", "replace").strip()
            return out if r.returncode == 0 else None
        script = 'POSIX path of (choose folder with prompt "Escolha a pasta do projeto")'
        r = subprocess.run(["osascript", "-e", script],
                           capture_output=True, timeout=600, **NOWIN)
        if r.returncode == 0:
            return r.stdout.decode("utf-8", "replace").strip().rstrip("/") or "/"
        # -128 = usuário cancelou
        return "" if b"-128" in r.stderr else None
    except Exception:
        log.exception("seletor nativo de pasta falhou")
        return None


async def api_browse(request):
    """Navegador de pastas do próprio Órbita: só NOMES de pastas, confinado às
    pastas permitidas (home + raízes + pastas de projeto)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    path = (request.query_params.get("path") or "").strip()
    show_hidden = request.query_params.get("show_hidden") in ("1", "true", "yes")
    roots = _allowed_open_roots()
    if path and (_fbr.unsafe_path(path) or _fbr.hidden(path, roots, _fb_guard())):
        return JSONResponse({"error": "pasta nao encontrada"}, status_code=404)
    if not path:
        home = os.path.expanduser("~")
        path = home if any(_folders.within(home, r) for r in roots) else (roots[0] if roots else "")
    loop = asyncio.get_running_loop()
    data, err = await loop.run_in_executor(
        None, lambda: _folders.browse(path, roots, _protected_paths(), show_hidden))
    if err == "nao_pasta":
        return JSONResponse({"error": "pasta nao encontrada"}, status_code=404)
    if err:
        return JSONResponse({"error": "acesso negado"}, status_code=403)
    data["native"] = _native_picker_supported(request)
    data["is_root"] = data["parent"] is None
    return JSONResponse(data)


async def api_pick_folder(request):
    """POST: seletor nativo do sistema (só a partir de 127.0.0.1)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _native_picker_supported(request):
        return JSONResponse({"error": "seletor nativo indisponivel neste acesso"}, status_code=400)
    loop = asyncio.get_running_loop()
    chosen = await loop.run_in_executor(None, _run_native_picker)
    if chosen is None:
        return JSONResponse({"error": "nao foi possivel abrir o seletor do sistema"}, status_code=500)
    if not chosen:
        return JSONResponse({"ok": True, "cancelled": True})
    if not os.path.isdir(chosen) or _folders.is_never_listed(chosen, _protected_paths()):
        return JSONResponse({"error": "pasta invalida"}, status_code=400)
    allowed = any(_folders.within(chosen, r) for r in _allowed_open_roots())
    return JSONResponse({"ok": True, "path": os.path.abspath(chosen), "allowed": allowed})


def _safe_dir_file(root_dir, base):
    """Resolve root_dir/base de forma segura (sem path traversal). Retorna o
    caminho se for um arquivo válido dentro de root_dir, senão None."""
    target = os.path.realpath(os.path.join(root_dir, base))
    root = os.path.realpath(root_dir)
    expected = os.path.join(root, base)
    if os.path.normcase(target) != os.path.normcase(expected):
        return None
    if not os.path.normcase(target).startswith(os.path.normcase(root) + os.sep):
        return None
    return target if os.path.isfile(target) else None


async def api_upload_view(request):
    """Serve inline (para exibição no chat) uma imagem enviada pelo usuário.
    Identificada apenas pelo basename (que é o safe_name salvo no upload).
    Procura primeiro na pasta persistente (ATTACH_DIR) e cai no temporário
    (UPLOAD_TMP_DIR) como fallback. Protegido contra path traversal."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    name = (request.query_params.get("name") or "").strip()
    if not name:
        return JSONResponse({"error": "name ausente"}, status_code=400)
    # Só o basename — bloqueia path traversal (../, caminhos absolutos, etc.)
    base = os.path.basename(name.replace("\\", "/"))
    if not base or base in (".", ".."):
        return JSONResponse({"error": "nome invalido"}, status_code=400)
    # o upload grava `<8 hex>_<nome>`: confere os dois
    if _fbr.unsafe_path(base) or _fbr.blocked_name(base) or _fbr.blocked_name(re.sub(r"^[0-9a-f]{8}_", "", base)):
        return _file_404()
    target = _safe_dir_file(ATTACH_DIR, base) or _safe_dir_file(UPLOAD_TMP_DIR, base)
    if not target:
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)

    ext = os.path.splitext(base)[1].lower()
    is_heic = ext in (".heic", ".heif")

    # Largura máxima para thumbnail (ex.: ?w=400). Reduz banda no celular/Tailscale.
    try:
        want_w = int(request.query_params.get("w") or 0)
    except ValueError:
        want_w = 0
    want_w = max(0, min(want_w, 2000))

    # Converte HEIC→JPEG e/ou redimensiona via Pillow (aplica orientação EXIF).
    if HAS_PILLOW and (is_heic or want_w):
        if is_heic and not HAS_HEIF:
            pass  # sem suporte HEIF: cai no FileResponse (frontend mostra fallback)
        else:
            try:
                import io as _io
                with _PILImage.open(target) as im:
                    im = _PILImageOps.exif_transpose(im)  # corrige fotos giradas
                    if want_w and im.width > want_w:
                        ratio = want_w / float(im.width)
                        im = im.resize((want_w, max(1, int(im.height * ratio))))
                    buf = _io.BytesIO()
                    if im.mode in ("RGBA", "LA", "P") and not is_heic and ext == ".png":
                        im.save(buf, format="PNG")
                        out_mime = "image/png"
                    else:
                        im.convert("RGB").save(buf, format="JPEG", quality=85)
                        out_mime = "image/jpeg"
                    buf.seek(0)
                    return Response(
                        content=buf.read(), media_type=out_mime,
                        headers={"Content-Disposition": f'inline; filename="{base}.jpg"',
                                 "Cache-Control": "private, max-age=86400"},
                    )
            except Exception:
                pass  # qualquer falha → serve o arquivo original

    import mimetypes
    media, _ = mimetypes.guess_type(target)
    return FileResponse(
        path=target,
        media_type=media or "application/octet-stream",
        headers={"Content-Disposition": f'inline; filename="{base}"',
                 "Cache-Control": "private, max-age=86400"},
    )


def _resolve_attachment(key, rel):
    """Resolve `rel` dentro da pasta de anexos do projeto da aba `key`.
    Retorna o caminho absoluto se for arquivo válido e contido, senão None.
    Isola abas/projetos: só serve o que está sob <projeto>/.orbita/attachments."""
    cwd = S.paths.get(key)
    if not cwd:
        return None
    root = os.path.join(cwd, ".orbita", "attachments")
    rel = str(rel or "").replace("\\", "/").lstrip("/")
    if _fbr.unsafe_path(rel):
        return None
    lexical = os.path.join(cwd, rel)
    target = os.path.realpath(lexical)
    if not _is_within(root, target) or _file_hidden(lexical) or not os.path.isfile(target):
        return None
    return target


async def api_attachment_view(request):
    """Serve um anexo gravado no projeto da aba (imagem = thumbnail; resto = inline)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    rel = (request.query_params.get("rel") or "").strip()
    target = _resolve_attachment(key, rel)
    if not target:
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    base = os.path.basename(target)
    ext = os.path.splitext(base)[1].lower()
    try:
        want_w = int(request.query_params.get("w") or 0)
    except ValueError:
        want_w = 0
    want_w = max(0, min(want_w, 2000))
    if HAS_PILLOW and want_w and ext in _IMG_EXTS and ext not in (".svg",):
        try:
            import io as _io
            with _PILImage.open(target) as im:
                im = _PILImageOps.exif_transpose(im)
                if im.width > want_w:
                    ratio = want_w / float(im.width)
                    im = im.resize((want_w, max(1, int(im.height * ratio))))
                buf = _io.BytesIO()
                im.convert("RGB").save(buf, format="JPEG", quality=85)
                buf.seek(0)
                return Response(content=buf.read(), media_type="image/jpeg",
                                headers={"Cache-Control": "private, max-age=86400"})
        except Exception:
            pass
    # Thumbnail da 1ª página de PDF (best-effort, se pypdfium2 estiver instalado). (#7)
    if ext == ".pdf" and want_w and HAS_PDFIUM:
        try:
            import io as _io
            pdf = _pdfium.PdfDocument(target)
            try:
                page = pdf[0]
                scale = max(0.5, min(want_w / 612.0, 3.0))  # 612pt = largura carta
                pil = page.render(scale=scale).to_pil()
                buf = _io.BytesIO()
                pil.convert("RGB").save(buf, format="JPEG", quality=85)
                buf.seek(0)
                return Response(content=buf.read(), media_type="image/jpeg",
                                headers={"Cache-Control": "private, max-age=86400"})
            finally:
                pdf.close()
        except Exception:
            pass
    import mimetypes as _mt
    media, _ = _mt.guess_type(target)
    return FileResponse(path=target, media_type=media or "application/octet-stream",
                        headers={"Content-Disposition": f'inline; filename="{base}"',
                                 "Cache-Control": "private, max-age=86400"})


async def api_attachment_reveal(request):
    """Abre o Explorer destacando o anexo (Mostrar na pasta)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    target = _resolve_attachment((body.get("key") or "").strip(), body.get("rel"))
    if not target:
        return JSONResponse({"error": "arquivo nao encontrado"}, status_code=404)
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", target], **NOWIN)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", target], **NOWIN)
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(target)], **NOWIN)
    except OSError as e:
        return JSONResponse({"error": str(e)}, status_code=500)
    return JSONResponse({"ok": True})


async def api_attachments_usage(request):
    """Espaço ocupado pelos anexos do projeto desta aba (todas as sessões)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    cwd = S.paths.get(key)
    if not cwd:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    root = os.path.join(cwd, ".orbita", "attachments")
    total = _dir_size(root)
    return JSONResponse({"ok": True, "bytes": total, "human": _human_size(total)})


async def api_attachments_clear(request):
    """Apaga TODOS os anexos de .orbita/attachments do projeto desta aba. (#8)
    Só remove dentro dessa pasta — nunca o que o Claude copiou para fora."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    cwd = S.paths.get(key)
    if not cwd:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    root = os.path.join(cwd, ".orbita", "attachments")
    # Blindagem extra: só prossegue se a root for exatamente a pasta de anexos do projeto.
    if not _is_within(os.path.join(cwd, ".orbita"), root):
        return JSONResponse({"error": "caminho invalido"}, status_code=400)
    freed = _dir_size(root)
    import shutil as _shutil
    if os.path.isdir(root):
        _shutil.rmtree(root, ignore_errors=True)
    return JSONResponse({"ok": True, "freed": freed, "human": _human_size(freed)})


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
            if _fbr.unsafe_path(p_str) or not target.is_absolute():
                skipped.append(p_str); continue
            lexical, target = target, target.resolve()
            real_str = os.path.normcase(str(target))
            allowed = any(
                real_str.startswith(os.path.normcase(os.path.realpath(r)) + os.sep)
                or real_str == os.path.normcase(os.path.realpath(r))
                for r in allowed_roots
            )
            if not allowed or _file_hidden(lexical) or not target.is_file():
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
    if _fbr.unsafe_path(rel):
        return _file_404()
    from pathlib import Path as _Path
    project_dir_raw = S.paths.get(key, "")
    candidate = _Path(rel)
    if candidate.is_absolute():
        target = candidate.resolve()
    else:
        target = (_Path(project_dir_raw) / rel).resolve() if project_dir_raw else candidate.resolve()
    if _file_hidden(target) or not target.exists():
        return _file_404()
    if not _is_allowed_target(target, project_dir_raw or str(target)):
        return JSONResponse({"error": "caminho nao permitido"}, status_code=403)
    try:
        subprocess.Popen(["code", str(target)], **NOWIN)
        return JSONResponse({"ok": True})
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=500)


# ── #9 Ping (health check) ───────────────────────────────────────────────────
async def api_ping(request):
    return JSONResponse({"ok": True, "ts": time.time()})


LOOP_MON = None


async def api_health_loop(request):
    """P1.3: atraso do event loop (p50/p95/máx), travamentos registrados e carga das sessões. Só leitura; não toca no loop."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    out = {"ok": True, "ts": time.time(), "loop": LOOP_MON.snapshot() if LOOP_MON else None,
           "tabs": len(S.paths), "busy": sum(1 for v in S.busy.values() if v),
           "sse_subscribers": len(S.subscribers), "sse_connects": _SSE_CONNECTS, "threads": threading.active_count()}
    return JSONResponse(out)


async def api_app_show(request):
    """POST /api/app/show - instancia unica do app instalado: quem abre o Orbita
    uma segunda vez pede aqui para a instancia que ja roda mostrar a janela.
    So loopback; 404 se este processo nao e' o app (modo fonte/servidor)."""
    if not _is_local_request(request):
        return JSONResponse({"error": "so neste computador"}, status_code=403)
    from cw import appwindow
    ctl = appwindow.get_controller()
    if ctl is None:
        return JSONResponse({"app": False}, status_code=404)
    ctl.show()
    return JSONResponse({"ok": True, "app": True, "mode": ctl.mode})


# ── P1.4: multiplas janelas nativas (cw/winmgr.py + AppController) ───────────
# Restrito ao app desktop LOCAL: exige (1) origem TCP loopback, (2) usuario autenticado
# (middleware), (3) Origin == Host quando ha Origin (CSRF de pagina externa), (4) o app
# estar rodando com janela nativa. O cliente so informa ids/chave de aba EXISTENTE; a URL
# da janela e' montada no servidor. Nunca cria processo, sessao ou prompt.
def _win_ctl(request, need_windows=True):
    """(controlador, None) ou (None, resposta_de_erro)."""
    if not _is_local_request(request):
        return None, JSONResponse({"error": "so neste computador", "code": "not_local"}, status_code=403)
    if not _same_origin(request):
        return None, JSONResponse({"error": "origem nao permitida", "code": "bad_origin"}, status_code=403)
    from cw import appwindow
    ctl = appwindow.get_controller()
    if ctl is None or (need_windows and not ctl.windows_available()):
        return None, JSONResponse({"error": "sem janelas nativas neste modo", "code": "unavailable"}, status_code=404)
    return ctl, None


def _win_name_of(key):
    cwd = S.paths.get(key)
    if not cwd:
        return "", ""
    return proj_name_for_key(key), project_display_name(cwd)


async def api_app_windows(request):
    """GET /api/app/windows - lista de janelas + configuracao de restauracao."""
    ctl, err = _win_ctl(request)
    if err:
        return err
    return JSONResponse({"ok": True, "windows": ctl.list_windows(_win_name_of),
                         "max": ctl.reg.max, "restore": ctl.restore_enabled()})


_WIN_ERR_STATUS = {"limit": 409, "bad_key": 400, "unavailable": 404, "failed": 500}


async def api_app_windows_new(request):
    """POST /api/app/windows/new {key?} - outra janela no MESMO backend (nada de sessao nova).
    Pedidos repetidos para a mesma conversa em ~1 s devolvem a janela ja aberta."""
    ctl, err = _win_ctl(request)
    if err:
        return err
    body = await _json_body(request)
    key = body.get("key") or None
    if key is not None:
        if not isinstance(key, str) or not winmgr_valid_key(key) or key not in S.paths:
            return JSONResponse({"error": "conversa inexistente", "code": "bad_key"}, status_code=400)
    rid = body.get("req_id")
    dedupe = ("open:" + key) if key else ("blank:" + (rid if isinstance(rid, str) and len(rid) < 64 else ""))
    if not key and not rid:
        dedupe = None
    wid, e = await asyncio.to_thread(ctl.new_window, key, None, None, dedupe)
    if e and e.startswith("duplicate:"):
        return JSONResponse({"ok": True, "id": e.split(":", 1)[1], "duplicate": True})
    if e:
        return JSONResponse({"error": "nao foi possivel abrir a janela", "code": e},
                            status_code=_WIN_ERR_STATUS.get(e, 400))
    return JSONResponse({"ok": True, "id": wid})


async def _win_by_id(request):
    ctl, err = _win_ctl(request)
    if err:
        return None, None, err
    body = await _json_body(request)
    wid = body.get("id")
    from cw import winmgr
    if not winmgr.valid_window_id(wid) or ctl.reg.get(wid) is None:
        return None, None, JSONResponse({"error": "janela inexistente", "code": "no_window"}, status_code=404)
    return ctl, (wid, body), None


async def api_app_windows_focus(request):
    ctl, ctx, err = await _win_by_id(request)
    if err:
        return err
    return JSONResponse({"ok": ctl.focus_window(ctx[0])})


async def api_app_windows_close(request):
    """Fecha UMA janela (a principal so some da tela). Nao encerra o Orbita."""
    ctl, ctx, err = await _win_by_id(request)
    if err:
        return err
    return JSONResponse({"ok": await asyncio.to_thread(ctl.close_window, ctx[0])})


async def api_app_windows_report(request):
    """A janela informa a conversa selecionada (so a chave; chaves desconhecidas viram 'nenhuma')."""
    ctl, ctx, err = await _win_by_id(request)
    if err:
        return err
    key = ctx[1].get("key") or None
    if key is not None and (not isinstance(key, str) or key not in S.paths):
        key = None
    ok = ctl.report_window(ctx[0], key)
    if ok:
        await asyncio.to_thread(ctl.set_window_title, ctx[0], _win_name_of(key)[0] if key else "")
    return JSONResponse({"ok": ok})


async def api_app_windows_settings(request):
    ctl, err = _win_ctl(request)
    if err:
        return err
    body = await _json_body(request)
    if "restore" in body:
        ctl.set_restore(bool(body.get("restore")))
    return JSONResponse({"ok": True, "restore": ctl.restore_enabled()})


def winmgr_valid_key(key):
    from cw import winmgr
    return winmgr.valid_tab_key(key)


# ── Localizacao do Claude Code (cw/claude_locator.py) + diagnostico ──────────
_CLAUDE_CLI_FILE = "orbita_claude.json"   # {configured, detected}; arquivo proprio (nao mexe no config)


def _claude_cli_cfg() -> dict:
    try:
        with open(os.path.join(DATA_DIR, _CLAUDE_CLI_FILE), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _claude_cli_cfg_save(d: dict) -> None:
    try:
        _atomic_write_json(os.path.join(DATA_DIR, _CLAUDE_CLI_FILE), d)
    except Exception:
        log.exception("nao salvou %s", _CLAUDE_CLI_FILE)


def claude_cli_effective():
    """{'path','source'} do Claude Code em uso (e guarda o que achou), ou None."""
    from cw import claude_locator as loc
    cfg = _claude_cli_cfg()
    found = loc.find_claude(cfg.get("configured") or "")
    if found and cfg.get("detected") != found["path"] and found["source"] != "configurado":
        cfg["detected"] = found["path"]
        _claude_cli_cfg_save(cfg)
    return found


def _sdk_bundled_cli() -> bool:
    """O pip do SDK traz um claude.exe/claude embutido (modo codigo/.bat); o app instalado nao."""
    try:
        import claude_agent_sdk
        name = "claude.exe" if sys.platform == "win32" else "claude"
        return os.path.isfile(os.path.join(os.path.dirname(claude_agent_sdk.__file__), "_bundled", name))
    except Exception:
        return False


def _cli_kwargs() -> dict:
    """Argumentos extras do ClaudeAgentOptions: cli_path quando precisamos indicar o executavel.
    Com o SDK trazendo o dele e nada configurado, deixa o SDK como sempre foi."""
    cfg = _claude_cli_cfg()
    if not cfg.get("configured") and not os.environ.get("CLAUDE_CLI_PATH", "").strip() and _sdk_bundled_cli():
        return {}
    found = claude_cli_effective()
    return {"cli_path": found["path"]} if found else {}


def _sdk_kwargs() -> dict:
    """cli_path (quando preciso) + `env` com os overrides de credencial do metodo escolhido
    (Brain-P1): o SDK mescla `env` sobre os.environ; variavel vazia = ausente."""
    return {**_cli_kwargs(), "env": ANTH.sdk_env()}


def _claude_env() -> dict:
    """Brain-P1: ambiente de TODO subprocesso Claude (gateway, melhorar prompt, /usage, Telegram,
    login). Decidido por cw/anthropic_auth: a assinatura nunca herda ANTHROPIC_API_KEY."""
    return ANTH.env_for()


def _claude_cli_available() -> bool:
    return _sdk_bundled_cli() or claude_cli_effective() is not None


def _open_failed_event(key, cwd, exc=None, folder_error="", provider="claude"):
    """Evento SSE `open_failed`: motivo claro em portugues + proximo passo (aparece no PC e no celular)."""
    from cw import claude_locator as loc
    info = loc.classify_open_error(exc, folder_error=folder_error)
    if provider != "claude" and not folder_error:
        nome = {"codex": "Codex", "antigravity": "Antigravity (Gemini)"}.get(provider, provider)
        short = " ".join(str(exc or "").split())[:160]
        info = {"code": "sdk_error", "title": "Não foi possível abrir a aba",
                "message": f"Erro ao iniciar o {nome}" + (f": {short}" if short else "") + ".",
                "next_step": "Confira o login/configuração desse backend em Configurações e use Diagnóstico para investigar."}
    return {"type": "open_failed", "key": key, "path": cwd, **info}


# ── Atualizacao automatica (cw/updater.py) ───────────────────────────────────
def _upd():
    from cw import updater
    u = updater.get_updater()
    if u is None:
        u = updater.init_updater(DATA_DIR, _FROZEN, is_server_instance())
    return u


def _update_status_payload(u):
    st = u.status()
    st["busy_tabs"] = sum(1 for v in S.busy.values() if v)
    return st


def _quit_for_update():
    """Encerra o Orbita para o script auxiliar instalar. Sair normal da bandeja/janela;
    o timer garante o fim mesmo se o loop da bandeja nao acordar."""
    from cw import appwindow
    ctl = appwindow.get_controller()
    try:
        if ctl is not None:
            ctl.quit()
    finally:
        t = threading.Timer(4.0, lambda: os._exit(0))
        t.daemon = True
        t.start()


async def api_version(request):
    """GET /api/version - versao do app (fonte unica: arquivo VERSION)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    from cw.version import __version__
    return JSONResponse({"version": __version__})


async def api_update_status(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    st = _update_status_payload(_upd())
    st["local"] = _is_local_request(request)   # instalar so neste PC (nao pelo celular)
    return JSONResponse(st)


async def api_update_check(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_local_request(request):
        return JSONResponse({"error": "so neste computador"}, status_code=403)
    u = _upd()
    await asyncio.get_running_loop().run_in_executor(None, lambda: u.check(manual=True))
    st = _update_status_payload(u)
    st["local"] = True
    return JSONResponse(st)


async def api_update_settings(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_local_request(request):
        return JSONResponse({"error": "so neste computador"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    u = _upd()
    u.set_settings(auto=body.get("auto"), channel=body.get("channel"))
    if body.get("dismiss"):
        u.dismiss()
    if body.get("ack"):
        u.ack_result()
    st = _update_status_payload(u)
    st["local"] = True
    return JSONResponse(st)


async def api_update_install(request):
    """POST /api/update/install {force}: baixa, confere e instala. Com abas do Claude
    trabalhando responde 409 {busy: N} ate o usuario confirmar (force=true)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_local_request(request):
        return JSONResponse({"error": "so neste computador"}, status_code=403)
    try:
        body = await request.json()
    except Exception:
        body = {}
    from cw import updater
    u = _upd()
    if not u.supported:
        return JSONResponse({"error": updater.GIT_HINT}, status_code=400)
    # P3.4: o atualizador LOCAL usa a mesma coordenação do remoto (porta atômica, operação persistida, reconciliação).
    # Com `force` (confirmação explícita do usuário NO computador) congela mesmo com abas ocupadas; estado desconhecido nunca instala.
    status, payload = await asyncio.get_running_loop().run_in_executor(
        None, lambda: _ru_coordinator().local_install(bool(body.get("force"))))
    if status != 202:
        return JSONResponse(payload, status_code=status)
    st = _update_status_payload(u)
    st["local"] = True
    return JSONResponse(st)


# ── Órbita P3.3: atualização remota (cw/remote_update.py; reutiliza o Updater acima) ──────────────────
_RU_LOOP = None            # loop principal (a thread da espera consulta o banco por ele)
_RU = None


def _ru_activity() -> dict:
    """O que impede instalar agora: execuções ativas, prompts na fila, ferramentas e operações pendentes.
    Qualquer erro => known=False (e o coordenador NUNCA instala com estado desconhecido)."""
    try:
        busy_keys, dead_keys, unknown_n, stuck_n = [], [], 0, 0
        for k, v in list(S.busy.items()):
            if not v:
                continue
            a = _provider_alive(k)
            if a is False and provider_for_key(k) == "claude":
                dead_keys.append(k)           # P1.2: processo comprovadamente inexistente NÃO segura o atualizador
                continue
            busy_keys.append(k)
            if a is None and provider_for_key(k) == "claude":
                unknown_n += 1                # P1.2: execução de estado desconhecido nunca é ignorada
            elif _exec_health(k).get("status") == _er.ST_STUCK:
                stuck_n += 1
        queued_total = sum(len(q or []) for q in list(S.queues.values()))
        queued_blocking = sum(len(S.queues.get(k) or []) for k in busy_keys)
        tools = sum(1 for v in list(S.current_tool.values()) if v)
        tools += sum(1 for p in list(S.term_procs.values()) if getattr(p, "returncode", None) is None)
        tools += sum(len(BG.active(k)) for k in list(BG.tasks) if _provider_alive(k) is not False)
        tools += sum(1 for k, c in list(S.clients.items()) if isinstance(c, dict) and c.get("type") == "antigravity"
                     and getattr(c.get("queue"), "qsize", lambda: 0)())
        tools += sum(1 for r in list(AGENTS.runs.values()) if getattr(r, "status", "") not in ("completed", "failed", "cancelled"))
        pending = len(S.pending_info) + len(S.pending)
        pending += sum(1 for j in list(_CLONE_JOBS.values()) if getattr(j, "status", "") == "running")
        # P10.1.48: execuções em "Aguardando tarefa em segundo plano" contam como ativas
        waiting = [f"{proj_name_for_key(k)}: {_pending_label(k)}" for k in list(_PENDING_END)
                   if not S.busy.get(k) and _provider_alive(k) is not False]
        extra = []
        if waiting:
            extra.append(f"{len(waiting)} execução(ões) aguardando tarefa em segundo plano")
        if UPDATE_GATE.admitted:
            extra.append(f"{UPDATE_GATE.admitted} execução(ões) em andamento (gateway/Telegram/prompt)")
        if stuck_n:
            extra.append(f"{stuck_n} execução(ões) possivelmente travada(s): use Recuperar sessão / Forçar encerramento da aba antes de atualizar")
        return _ru.summarize(len(busy_keys), queued_blocking, queued_total - queued_blocking, tools, pending,
                             known=(unknown_n == 0), extra_reasons=extra, waiting_bg=waiting)
    except Exception:
        log.exception("atualização remota: não foi possível consultar as execuções")
        return _ru.summarize(0, 0, 0, 0, 0, known=False)


def _ru_identity_valid(req) -> bool:
    """A sessão que pediu a atualização ainda existe e continua sendo de um administrador (revogação de dispositivo)."""
    loop = _RU_LOOP
    sid = (req or {}).get("sid") or ""
    if loop is None or not sid or not _db.db_enabled():
        return False
    fut = asyncio.run_coroutine_threadsafe(_db.get_session_user(sid), loop)
    user = fut.result(timeout=8)
    return bool(user and user.get("is_admin") and user.get("id") == req.get("uid"))


def _ru_coordinator():
    global _RU
    if _RU is None or _RU.u is not _upd():
        from cw import updater as _updater
        from cw.version import __version__ as _ver
        u = _upd()
        kind = _ru.instance_kind(_FROZEN, is_server_instance(), _updater.normalize_platform())
        _RU = _ru.Coordinator(_ru.Store(DATA_DIR), u, UPDATE_GATE, _ru_activity, _quit_for_update,
                              host=_server_host_name(), kind=kind, running_version=_ver,
                              identity_valid_fn=_ru_identity_valid)
    return _RU


async def _ru_health():
    """O backend recém-subido funciona de verdade? (banco responde, pasta de dados gravável). Sucesso da atualização exige isto."""
    try:
        if _db.db_enabled():
            await _db.count_users()
        probe = os.path.join(DATA_DIR, ".orbita_health")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True, ""
    except Exception as e:
        return False, type(e).__name__


async def _ru_boot():
    """Na subida: reconcilia a operação deixada pelo processo anterior e retoma a espera persistida."""
    global _RU_LOOP
    _RU_LOOP = asyncio.get_running_loop()
    try:
        co = _ru_coordinator()
        ok, why = await _ru_health()
        co.reconcile_on_boot(healthy=ok, health_reason=why)
        co.resume_waiting()
    except Exception:
        log.exception("atualização remota: falha ao retomar a operação")


def _ru_ident(request):
    """Identidade de uma conta administradora REAL (sessão do banco). Token legado/sem login não autoriza instalar."""
    user = getattr(request.state, "user", None) or {}
    sid = request.cookies.get("auth_sid", "")
    if not (user.get("id") and sid and user.get("is_admin")):
        return None
    return {"uid": int(user["id"]), "email": user.get("email") or "", "sid": sid,
            "sid_hash": hashlib.sha256(sid.encode()).hexdigest()[:16]}


def _ru_deny(error, code, status=403, **extra):
    return JSONResponse({"error": error, "code": code, **extra}, status_code=status)


_TS_NETS = None


def _ru_tailscale_peer(host: str) -> bool:
    """Par TCP dentro da faixa do Tailscale (100.64.0.0/10, fd7a:115c:a1e0::/48): o tráfego já é cifrado pela VPN (WireGuard).
    Usado SÓ para decidir se o transporte é protegido; nunca como identidade ou autorização."""
    global _TS_NETS
    import ipaddress
    if _TS_NETS is None:
        _TS_NETS = [ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48")]
    try:
        ip = ipaddress.ip_address((host or "").strip())
    except ValueError:
        return False
    return any(ip in n for n in _TS_NETS)


def _ru_secure_transport(request) -> bool:
    """Senha e tickets só trafegam por canal protegido: https direto, https atrás de proxy CONFIÁVEL (Cloudflare Tunnel),
    VPN Tailscale ou loopback. HTTP puro na rede local é recusado. X-Forwarded-Proto de um par não confiável é ignorado."""
    c = getattr(request, "client", None)
    peer = getattr(c, "host", "") or ""
    if getattr(getattr(request, "url", None), "scheme", "") == "https":
        return True
    if peer in _LOOPBACK_HOSTS and not _ci.request_is_https(request) and _is_local_request(request):
        return True
    if _ci.is_trusted_peer(peer) and _ci.request_is_https(request):
        return True
    return _ru_tailscale_peer(peer)


def _ru_gate(request, mutate=False, need_enabled=True, need_device=True, sensitive=False):
    """(resposta_de_erro|None, identidade, coordenador). Leitura: administrador. Ação: + origem + CSRF + permissão local
    + dispositivo pareado AUTORIZADO individualmente. `sensitive` (senha/ticket/instalar): exige transporte protegido."""
    if not authed(request):
        return _ru_deny("forbidden", "forbidden"), None, None
    if not _is_admin_req(request):
        return _ru_deny("Apenas o administrador do Órbita atualiza o Órbita.", "admin_only"), None, None
    co = _ru_coordinator()
    ident = _ru_ident(request)
    if not mutate:
        return None, ident, co
    if not _same_origin(request):
        return _ru_deny("origem inválida", "bad_origin"), None, None
    if ident is None:
        return _ru_deny("Entre com a conta de administrador (o acesso só por token/link não autoriza atualizar).",
                        "needs_account"), None, None
    if not co.store.csrf_ok(ident["sid"], request.headers.get("x-orbita-csrf", "")):
        return _ru_deny("proteção CSRF: recarregue a tela e tente de novo", "bad_csrf"), None, None
    if need_enabled and not co.store.enabled:
        return _ru_deny("A atualização remota está desativada neste computador. Ative em Configurações → Atualizações, no próprio computador.",
                        "remote_disabled"), None, None
    if need_device and not co.store.device_authorized(ident["sid"], ident["uid"]):
        co.store.audit("denied", actor=f"uid:{ident['uid']}", reason="device_not_authorized", session=ident["sid_hash"],
                       path=request.url.path)
        return _ru_deny("Este dispositivo não foi autorizado a atualizar o Órbita. Autorize-o no computador "
                        "(Configurações → Atualizações → Dispositivos autorizados).", "device_not_authorized"), None, None
    if sensitive and not _ru_secure_transport(request):
        return _ru_deny("Conexão sem proteção (HTTP na rede local). Use o endereço Tailscale ou HTTPS para operações sensíveis.",
                        "insecure_transport"), None, None
    if need_device:
        co.store.device_touch(ident["sid"])
    return None, ident, co


async def api_ru_status(request):
    deny, ident, co = _ru_gate(request)
    if deny:
        return deny
    local = await asyncio.to_thread(_strict_local, request)
    v = await asyncio.get_running_loop().run_in_executor(None, lambda: co.view(ident["sid"] if ident else "", local=local))
    v["local"] = local
    v["secure_transport"] = _ru_secure_transport(request)
    v["can_act"] = bool(ident and co.store.enabled and co.supported() and v["device_authorized"])
    v["account_required"] = ident is None
    v["audit"] = co.store.audit_tail(10) if v["local"] else []
    return JSONResponse(v, headers={"Cache-Control": "no-store"})


async def api_ru_check(request):
    deny, ident, co = _ru_gate(request, mutate=True)
    if deny:
        return deny
    if not co.supported():
        return _ru_deny(co.unsupported_reason(), "unsupported", 409, kind=co.kind)
    await asyncio.get_running_loop().run_in_executor(None, lambda: co.check(f"uid:{ident['uid']}"))
    v = await asyncio.get_running_loop().run_in_executor(None, lambda: co.view(ident["sid"]))
    return JSONResponse(v, headers={"Cache-Control": "no-store"})


async def api_ru_authorize(request):
    """Reautentica (senha digitada AGORA) e devolve um ticket de uso único, preso a sessão + versão + SHA256 + computador."""
    deny, ident, co = _ru_gate(request, mutate=True, sensitive=True)
    if deny:
        return deny
    if not co.supported():
        return _ru_deny(co.unsupported_reason(), "unsupported", 409, kind=co.kind)
    body = await _json_body(request)
    password = str(body.get("password") or "")
    key = "ru|%s|%s" % (ident["uid"], _ci.client_ip(request) or "?")
    locked = _login_locked_for(key)
    if locked > 0:
        return JSONResponse({"error": f"muitas tentativas — tente novamente em {int(locked)}s", "code": "rate_limited"},
                            status_code=429, headers={"Retry-After": str(int(locked) + 1)})
    user = await _db.verify_password(ident["email"], password) if password else None
    if not user or user.get("id") != ident["uid"]:
        _login_register_fail(key)
        co.store.audit("authorize_denied", actor=f"uid:{ident['uid']}", reason="bad_password", session=ident["sid_hash"])
        return _ru_deny("Senha incorreta.", "bad_password", 401)
    _login_reset(key)
    t = co.issue_ticket(ident["sid"], ident["uid"], f"uid:{ident['uid']}")
    if not t:
        return _ru_deny("Nenhuma atualização disponível. Busque atualizações primeiro.", "no_update", 409)
    return JSONResponse(t, headers={"Cache-Control": "no-store"})


async def api_ru_install(request):
    deny, ident, co = _ru_gate(request, mutate=True, sensitive=True)
    if deny:
        return deny
    tkey = "ru-t|%s" % ident["sid_hash"]
    if _login_locked_for(tkey) > 0:
        return JSONResponse({"error": "muitas tentativas inválidas — aguarde", "code": "rate_limited"}, status_code=429)
    body = await _json_body(request)
    if request.headers.get("idempotency-key") and not body.get("idempotency_key"):
        body["idempotency_key"] = request.headers.get("idempotency-key")
    # o cliente NUNCA envia URL, arquivo, comando ou caminho: só confirma o alvo que o servidor conhece
    status, payload = await asyncio.get_running_loop().run_in_executor(None, lambda: co.request_install(ident, body))
    if payload.get("code") in ("ticket_invalid", "ticket_expired", "ticket_mismatch", "replay", "confirm_mismatch"):
        _login_register_fail(tkey)          # tentativas inválidas de instalar também têm limite
    return JSONResponse(payload, status_code=status, headers={"Cache-Control": "no-store"})


async def api_ru_cancel(request):
    deny, ident, co = _ru_gate(request, mutate=True, need_enabled=False)
    if deny:
        return deny
    status, payload = co.cancel(f"uid:{ident['uid']}")
    return JSONResponse(payload, status_code=status)


async def api_ru_ack(request):
    deny, ident, co = _ru_gate(request, mutate=True, need_enabled=False)
    if deny:
        return deny
    co.ack()
    return JSONResponse({"ok": True})


async def api_ru_permission(request):
    """Habilitar/revogar a atualização remota: SÓ no próprio computador (mesmas provas do P3.2) e só administrador."""
    if not authed(request):
        return _ru_deny("forbidden", "forbidden")
    if not _is_admin_req(request):
        return _ru_deny("Apenas o administrador do Órbita altera esta permissão.", "admin_only")
    if not _same_origin(request):
        return _ru_deny("origem inválida", "bad_origin")
    if not await asyncio.to_thread(_strict_local, request):
        return _ru_deny("A permissão só pode ser alterada no próprio computador onde o Órbita está instalado.", "not_local")
    co = _ru_coordinator()
    body = await _json_body(request)
    if not isinstance(body.get("enabled"), bool):
        return _ru_deny("informe enabled true/false", "bad_request", 400)
    if body["enabled"]:
        if not co.supported():
            return _ru_deny(co.unsupported_reason(), "unsupported", 409, kind=co.kind)
        co.store.enable()
    else:
        co.revoke()
    return JSONResponse({"ok": True, "enabled": co.store.enabled})


async def _ru_admin_ids() -> list:
    try:
        return [u["id"] for u in await _db.list_users() if u.get("is_admin")]
    except Exception:
        return []


async def _ru_live_devices() -> dict:
    """ref (hash público) -> sessão de dispositivo pareado viva de algum administrador. O id da sessão nunca sai do servidor."""
    out = {}
    for uid in await _ru_admin_ids():
        for r in await _db.list_device_sessions(uid):
            k = hashlib.sha256(str(r["id"]).encode()).hexdigest()[:10]
            out[k] = {"sid": r["id"], "uid": uid, "name": _pairing.device_name(r.get("user_agent") or ""),
                      "paired_at": _iso_or_none(r.get("created_at")), "last_seen_at": _iso_or_none(r.get("last_seen_at"))}
    return out


async def _ru_local_admin_gate(request):
    if not authed(request):
        return _ru_deny("forbidden", "forbidden")
    if not _is_admin_req(request):
        return _ru_deny("Apenas o administrador do Órbita gerencia dispositivos.", "admin_only")
    if not _same_origin(request):
        return _ru_deny("origem inválida", "bad_origin")
    if not await asyncio.to_thread(_strict_local, request):
        return _ru_deny("Dispositivos só podem ser autorizados no próprio computador onde o Órbita está instalado.", "not_local")
    return None


async def api_ru_devices(request):
    """Local: dispositivos pareados (QR) + se cada um está autorizado a atualizar + última utilização."""
    deny = await _ru_local_admin_gate(request)
    if deny:
        return deny
    co = _ru_coordinator()
    live = await _ru_live_devices()
    auth = {d["id"]: d for d in co.store.devices_list()}
    rows = []
    for ref, d in live.items():
        a = auth.get(ref)
        rows.append({"ref": ref, "name": d["name"], "paired_at": d["paired_at"], "last_seen_at": d["last_seen_at"],
                     "authorized": bool(a), "authorized_at": a and a["authorized_at"], "last_used": a and a["last_used"]})
    for ref, a in auth.items():            # autorizado cuja sessão pareada já não existe (sem validade; só limpar)
        if ref not in live:
            rows.append({"ref": ref, "name": a["name"] or "Dispositivo", "paired_at": a["paired_at"], "last_seen_at": None,
                         "authorized": True, "authorized_at": a["authorized_at"], "last_used": a["last_used"], "orphan": True})
    return JSONResponse({"devices": rows}, headers={"Cache-Control": "no-store"})


async def api_ru_device_authorize(request):
    deny = await _ru_local_admin_gate(request)
    if deny:
        return deny
    co = _ru_coordinator()
    if not co.supported():
        return _ru_deny(co.unsupported_reason(), "unsupported", 409, kind=co.kind)
    body = await _json_body(request)
    d = (await _ru_live_devices()).get(str(body.get("ref") or ""))
    if not d:
        return _ru_deny("Dispositivo pareado não encontrado. Pareie o celular por QR primeiro (Configurações → Dispositivos).",
                        "device_not_found", 404)
    co.store.device_authorize(d["sid"], d["uid"], d["name"], d["paired_at"])
    return JSONResponse({"ok": True})


async def api_ru_device_revoke(request):
    deny = await _ru_local_admin_gate(request)
    if deny:
        return deny
    body = await _json_body(request)
    ok = _ru_coordinator().store.device_revoke(str(body.get("ref") or ""))
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


async def api_ru_device_revoke_all(request):
    deny = await _ru_local_admin_gate(request)
    if deny:
        return deny
    return JSONResponse({"ok": True, "removed": _ru_coordinator().store.devices_revoke_all()})


async def api_ru_audit(request):
    deny, ident, co = _ru_gate(request)
    if deny:
        return deny
    if not await asyncio.to_thread(_strict_local, request):
        return _ru_deny("A auditoria só é exibida no próprio computador.", "not_local")
    return JSONResponse({"events": co.store.audit_tail(50)})


async def api_claude_cli(request):
    """GET /api/claude/cli - caminho em uso, o configurado e o detectado."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    cfg = _claude_cli_cfg()
    eff = claude_cli_effective()
    return JSONResponse({"configured": cfg.get("configured") or "", "detected": cfg.get("detected") or "",
                         "effective": eff, "sdk_bundled": _sdk_bundled_cli(),
                         "env_path": os.environ.get("CLAUDE_CLI_PATH", "").strip()})


async def api_claude_cli_detect(request):
    """POST /api/claude/cli/detect - procura de novo (ignora o configurado) e guarda o achado."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_local_request(request):
        return JSONResponse({"error": "so neste computador"}, status_code=403)
    from cw import claude_locator as loc
    found = await asyncio.get_running_loop().run_in_executor(None, loc.find_claude, "")
    if found:
        cfg = _claude_cli_cfg()
        cfg["detected"] = found["path"]
        _claude_cli_cfg_save(cfg)
        return JSONResponse({"ok": True, **found})
    return JSONResponse({"ok": False, "error": "Claude Code não encontrado.",
                         "next_step": "Instale com: " + loc.install_hint() + " — ou digite o caminho do claude.exe."})


async def api_claude_cli_test(request):
    """POST /api/claude/cli/test {path?} - roda `claude --version` (no caminho dado ou no em uso)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_local_request(request):
        return JSONResponse({"error": "so neste computador"}, status_code=403)
    from cw import claude_locator as loc
    try:
        body = await request.json()
    except Exception:
        body = {}
    path = (body.get("path") or "").strip()
    if path:
        resolved = await asyncio.to_thread(loc.find_claude, path)
        path = resolved["path"] if resolved and resolved["source"] == "configurado" else path
    else:
        eff = claude_cli_effective()
        path = eff["path"] if eff else ""
    if not path:
        return JSONResponse({"ok": False, "error": "Claude Code não encontrado.",
                             "next_step": "Toque em “Detectar” ou digite o caminho."})
    res = await asyncio.get_running_loop().run_in_executor(None, loc.run_version, path)
    return JSONResponse({**res, "path": path})


async def api_claude_cli_set(request):
    """POST /api/claude/cli/set {path} - guarda o caminho escolhido ('' = voltar ao automatico)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if not _is_local_request(request):
        return JSONResponse({"error": "so neste computador"}, status_code=403)
    from cw import claude_locator as loc
    try:
        body = await request.json()
    except Exception:
        body = {}
    path = (body.get("path") or "").strip().strip('"')
    cfg = _claude_cli_cfg()
    if path:
        found = await asyncio.to_thread(loc.find_claude, path)
        if not found or found["source"] != "configurado":
            return JSONResponse({"ok": False, "error": "Esse arquivo não existe ou não é um Claude Code utilizável."
                                 + (" No Windows use o claude.exe (não o claude.cmd do npm)." if sys.platform == "win32" else "")},
                                status_code=400)
        cfg["configured"] = path
    else:
        cfg.pop("configured", None)
    _claude_cli_cfg_save(cfg)
    eff = claude_cli_effective()
    return JSONResponse({"ok": True, "configured": cfg.get("configured") or "", "effective": eff})


def _diagnostics_sync() -> dict:
    """Coleta o diagnostico (sem tokens, senhas, e-mails ou chaves)."""
    from cw import claude_locator as loc
    from cw.version import __version__
    cfg = _claude_cli_cfg()
    eff = claude_cli_effective()
    claude = {"path": eff["path"] if eff else "", "source": eff["source"] if eff else "",
              "configured": cfg.get("configured") or "", "sdk_bundled": _sdk_bundled_cli(),
              "version": "", "version_error": "", "logged_in": None, "auth_method": ""}
    if eff:
        v = loc.run_version(eff["path"], timeout=15)
        claude["version"] = v.get("version", "") if v.get("ok") else ""
        claude["version_error"] = "" if v.get("ok") else v.get("error", "")
        au = loc.auth_status(_session_cli()[0] or eff["path"], env=_claude_env())   # mesma checagem/ambiente do painel "Autenticacao Anthropic"
        claude["logged_in"] = au["logged_in"]
        claude["auth_method"] = au["method"]     # so o metodo: nada de e-mail/org
        claude["auth_error"] = au["error"]
    elif sys.platform == "win32" and loc.shim_only():
        claude["version_error"] = "só há o atalho claude.cmd do npm, sem claude.exe"
    ts = ""
    try:
        ts = tailscale_ip() or ""
    except Exception:
        pass
    return {
        "app_version": __version__, "frozen": _FROZEN, "platform": sys.platform,
        "server_mode": is_server_instance(), "port": _RUN_PORT, "tailscale_ip": ts,
        "login_mode": "conta (e-mail e senha)" if _db.db_enabled() else "token",
        "claude": claude,
        "allowed_roots": list(dict.fromkeys(os.path.normpath(r) for r in _allowed_open_roots())),
        "project_folders": list(USER_PROJECT_FOLDERS), "scan_roots": list(USER_SCAN_ROOTS),
    }


def _diagnostics_report(d: dict) -> str:
    c = d["claude"]
    login = {True: "sim", False: "NÃO", None: "não verificado"}[c["logged_in"]]
    lines = [
        f"Órbita {d['app_version']} ({'instalado' if d['frozen'] else 'modo código'}, {d['platform']})",
        f"Porta: {d['port']} · Servidor/docker: {'sim' if d['server_mode'] else 'não'}",
        f"Tailscale: {d['tailscale_ip'] or 'não detectado'}",
        f"Acesso: {d['login_mode']}",
        f"Claude Code: {c['path'] or 'NÃO ENCONTRADO'}" + (f" (origem: {c['source']})" if c["source"] else ""),
        f"  versão: {c['version'] or '—'}" + (f" · erro: {c['version_error']}" if c["version_error"] else ""),
        f"  logado: {login}" + (f" ({c['auth_method']})" if c["auth_method"] else "")
        + (f" · {c['auth_error']}" if c.get("auth_error") and c["logged_in"] is None else ""),
        f"  caminho configurado: {c['configured'] or '(automático)'} · executável embutido no SDK: "
        f"{'sim' if c['sdk_bundled'] else 'não'}",
        "Pastas permitidas:",
    ] + [f"  - {r}" for r in d["allowed_roots"]]
    return "\n".join(lines)


async def api_diagnostics(request):
    """GET /api/diagnostics - versao, Claude Code (caminho/versao/login), pastas, porta, Tailscale."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    d = await asyncio.get_running_loop().run_in_executor(None, _diagnostics_sync)
    return JSONResponse({**d, "report": _diagnostics_report(d)})



# ── Swagger / OpenAPI ─────────────────────────────────────────────────────────
async def api_openapi_spec(request):
    """Serve o spec OpenAPI 3.0 em JSON."""
    spec_path = os.path.join(_HERE, "openapi.json")
    try:
        with open(spec_path, "r", encoding="utf-8") as f:
            spec = json.load(f)
        return JSONResponse(spec)
    except FileNotFoundError:
        return JSONResponse({"error": "openapi.json não encontrado"}, status_code=404)


async def api_swagger_ui(request):
    """Serve o Swagger UI via CDN com tema escuro elegante."""
    token = TOKEN
    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Órbita — API Docs</title>
  <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui.css">
  <style>
    /* ── Reset & base ── */
    *, *::before, *::after {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: #0d1117;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }}

    /* ── Banner de autenticação ── */
    #auth-banner {{
      background: linear-gradient(90deg, #161b22 0%, #1c2333 100%);
      border-bottom: 1px solid #30363d;
      padding: 10px 24px;
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 13px;
      color: #8b949e;
    }}
    #auth-banner .dot {{
      width: 8px; height: 8px;
      background: #3fb950;
      border-radius: 50%;
      flex-shrink: 0;
      box-shadow: 0 0 6px #3fb950;
    }}
    #auth-banner code {{
      background: #21262d;
      color: #79c0ff;
      padding: 2px 7px;
      border-radius: 4px;
      font-size: 12px;
      font-family: "SF Mono", "Fira Code", monospace;
      border: 1px solid #30363d;
    }}

    /* ── Swagger UI overrides ── */
    .swagger-ui {{
      filter: none;
    }}

    /* Topbar */
    .swagger-ui .topbar {{
      background: #161b22;
      border-bottom: 1px solid #30363d;
      padding: 8px 0;
    }}
    .swagger-ui .topbar .download-url-wrapper,
    .swagger-ui .topbar .topbar-wrapper img {{ display: none; }}
    .swagger-ui .topbar .topbar-wrapper::before {{
      content: "Órbita  API";
      color: #e6edf3;
      font-size: 18px;
      font-weight: 600;
      letter-spacing: -0.3px;
      padding-left: 24px;
    }}

    /* Info block */
    .swagger-ui .information-container {{
      background: #161b22;
      border-bottom: 1px solid #30363d;
      padding: 24px 0;
    }}
    .swagger-ui .info {{ margin: 0; }}
    .swagger-ui .info .title {{
      color: #e6edf3;
      font-size: 28px;
      font-weight: 700;
    }}
    .swagger-ui .info .title small {{
      background: #1f6feb;
      color: #fff;
      border-radius: 20px;
      font-size: 11px;
      padding: 2px 10px;
    }}
    .swagger-ui .info p,
    .swagger-ui .info li,
    .swagger-ui .info a {{ color: #8b949e; }}
    .swagger-ui .info a {{ color: #58a6ff; }}

    /* Scheme & servers */
    .swagger-ui .scheme-container {{
      background: #0d1117;
      border-bottom: 1px solid #21262d;
      box-shadow: none;
      padding: 12px 0;
    }}
    .swagger-ui select {{
      background: #21262d;
      color: #c9d1d9;
      border: 1px solid #30363d;
      border-radius: 6px;
    }}

    /* Main content area */
    .swagger-ui .wrapper {{ background: #0d1117; }}

    /* Tag headers */
    .swagger-ui .opblock-tag {{
      background: #161b22 !important;
      border: 1px solid #30363d !important;
      border-radius: 8px !important;
      margin: 8px 0 4px !important;
      padding: 10px 16px !important;
      color: #e6edf3 !important;
      font-size: 15px !important;
      font-weight: 600 !important;
    }}
    .swagger-ui .opblock-tag:hover {{
      background: #1c2333 !important;
    }}
    .swagger-ui .opblock-tag svg {{ fill: #8b949e !important; }}

    /* Operation blocks */
    .swagger-ui .opblock {{
      border-radius: 6px !important;
      border: 1px solid #21262d !important;
      margin: 4px 0 !important;
      box-shadow: none !important;
      background: #161b22 !important;
    }}
    .swagger-ui .opblock:hover {{ border-color: #30363d !important; }}

    /* Method colors */
    .swagger-ui .opblock.opblock-get    {{ border-left: 3px solid #58a6ff !important; }}
    .swagger-ui .opblock.opblock-post   {{ border-left: 3px solid #3fb950 !important; }}
    .swagger-ui .opblock.opblock-put    {{ border-left: 3px solid #d29922 !important; }}
    .swagger-ui .opblock.opblock-delete {{ border-left: 3px solid #f85149 !important; }}
    .swagger-ui .opblock.opblock-patch  {{ border-left: 3px solid #a371f7 !important; }}

    .swagger-ui .opblock .opblock-summary {{ background: transparent !important; border: none !important; }}
    .swagger-ui .opblock .opblock-summary-method {{
      border-radius: 4px !important;
      font-size: 11px !important;
      font-weight: 700 !important;
      min-width: 60px !important;
      text-align: center !important;
    }}
    .swagger-ui .opblock.opblock-get    .opblock-summary-method {{ background: #1f3a5a !important; color: #79c0ff !important; }}
    .swagger-ui .opblock.opblock-post   .opblock-summary-method {{ background: #1a3a2a !important; color: #56d364 !important; }}
    .swagger-ui .opblock.opblock-put    .opblock-summary-method {{ background: #3a2a1a !important; color: #e3b341 !important; }}
    .swagger-ui .opblock.opblock-delete .opblock-summary-method {{ background: #3a1a1a !important; color: #f85149 !important; }}
    .swagger-ui .opblock.opblock-patch  .opblock-summary-method {{ background: #2a1a3a !important; color: #c8a5f5 !important; }}

    .swagger-ui .opblock .opblock-summary-path,
    .swagger-ui .opblock .opblock-summary-path__deprecated {{
      color: #c9d1d9 !important;
      font-family: "SF Mono", "Fira Code", monospace !important;
      font-size: 13px !important;
    }}
    .swagger-ui .opblock .opblock-summary-description {{ color: #8b949e !important; }}

    /* Expanded block */
    .swagger-ui .opblock .opblock-body {{ background: #0d1117 !important; }}
    .swagger-ui .opblock-description-wrapper p,
    .swagger-ui .opblock-external-docs-wrapper p,
    .swagger-ui .opblock-title_normal p {{
      color: #8b949e !important;
    }}

    /* Sections inside expanded block */
    .swagger-ui .opblock-section-header {{
      background: #161b22 !important;
      border-bottom: 1px solid #21262d !important;
    }}
    .swagger-ui .opblock-section-header h4,
    .swagger-ui .opblock-section-header label {{ color: #8b949e !important; font-size: 12px !important; text-transform: uppercase !important; letter-spacing: 0.5px !important; }}

    /* Parameters */
    .swagger-ui table thead tr th,
    .swagger-ui table thead tr td {{ color: #8b949e !important; border-bottom: 1px solid #21262d !important; background: transparent !important; }}
    .swagger-ui .parameter__name {{ color: #c9d1d9 !important; }}
    .swagger-ui .parameter__type {{ color: #79c0ff !important; font-size: 11px !important; }}
    .swagger-ui .parameter__deprecated {{ color: #f85149 !important; }}
    .swagger-ui td.col {{ background: transparent !important; color: #8b949e !important; }}
    .swagger-ui .markdown p, .swagger-ui .markdown li {{ color: #8b949e !important; }}

    /* Input fields */
    .swagger-ui input[type=text],
    .swagger-ui input[type=password],
    .swagger-ui textarea {{
      background: #21262d !important;
      color: #c9d1d9 !important;
      border: 1px solid #30363d !important;
      border-radius: 6px !important;
    }}
    .swagger-ui input[type=text]:focus,
    .swagger-ui textarea:focus {{
      border-color: #58a6ff !important;
      outline: none !important;
      box-shadow: 0 0 0 3px rgba(88,166,255,0.15) !important;
    }}

    /* Try it out / Execute buttons */
    .swagger-ui .btn {{
      border-radius: 6px !important;
      font-weight: 500 !important;
      font-size: 13px !important;
    }}
    .swagger-ui .btn.try-out__btn {{
      background: transparent !important;
      color: #58a6ff !important;
      border: 1px solid #30363d !important;
    }}
    .swagger-ui .btn.try-out__btn:hover {{ border-color: #58a6ff !important; background: rgba(88,166,255,0.1) !important; }}
    .swagger-ui .btn.execute {{
      background: #238636 !important;
      color: #fff !important;
      border: none !important;
    }}
    .swagger-ui .btn.execute:hover {{ background: #2ea043 !important; }}
    .swagger-ui .btn.cancel {{
      background: transparent !important;
      color: #f85149 !important;
      border: 1px solid #f85149 !important;
    }}

    /* Response codes */
    .swagger-ui .responses-inner h4,
    .swagger-ui .responses-inner h5 {{ color: #8b949e !important; }}
    .swagger-ui .response-col_status {{ color: #3fb950 !important; font-weight: 600 !important; }}
    .swagger-ui .response-col_description {{ color: #8b949e !important; }}

    /* Code / body */
    .swagger-ui .microlight,
    .swagger-ui .highlight-code {{
      background: #161b22 !important;
      border: 1px solid #21262d !important;
      border-radius: 6px !important;
    }}
    .swagger-ui .microlight * {{ color: #79c0ff !important; }}

    /* Model section */
    .swagger-ui section.models {{ background: #0d1117 !important; border: 1px solid #21262d !important; border-radius: 8px !important; }}
    .swagger-ui section.models h4 {{ color: #e6edf3 !important; }}
    .swagger-ui .model-box {{ background: #161b22 !important; }}
    .swagger-ui .model {{ color: #c9d1d9 !important; }}
    .swagger-ui .model-title {{ color: #e6edf3 !important; }}
    .swagger-ui .prop-type {{ color: #79c0ff !important; }}
    .swagger-ui .prop-format {{ color: #3fb950 !important; }}

    /* Authorize button/modal */
    .swagger-ui .auth-wrapper .authorize {{
      background: #1f6feb !important;
      color: #fff !important;
      border: none !important;
      border-radius: 6px !important;
    }}
    .swagger-ui .auth-wrapper .authorize:hover {{ background: #388bfd !important; }}
    .swagger-ui .dialog-ux .modal-ux {{
      background: #161b22 !important;
      border: 1px solid #30363d !important;
      border-radius: 12px !important;
      color: #c9d1d9 !important;
    }}
    .swagger-ui .dialog-ux .modal-ux-header {{
      background: #21262d !important;
      border-bottom: 1px solid #30363d !important;
      border-radius: 12px 12px 0 0 !important;
    }}
    .swagger-ui .dialog-ux .modal-ux-header h3 {{ color: #e6edf3 !important; }}

    /* Scrollbar */
    ::-webkit-scrollbar {{ width: 6px; height: 6px; }}
    ::-webkit-scrollbar-track {{ background: #0d1117; }}
    ::-webkit-scrollbar-thumb {{ background: #30363d; border-radius: 3px; }}
    ::-webkit-scrollbar-thumb:hover {{ background: #484f58; }}
  </style>
</head>
<body>
  <div id="auth-banner">
    <span class="dot"></span>
    Token <code>{token}</code> configurado — todas as requisições são autenticadas automaticamente.
  </div>
  <div id="swagger-ui"></div>
  <script src="https://unpkg.com/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"></script>
  <script>
    const ui = SwaggerUIBundle({{
      url: "/openapi.json?t={token}",
      dom_id: "#swagger-ui",
      presets: [SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset],
      layout: "BaseLayout",
      deepLinking: true,
      persistAuthorization: true,
      defaultModelsExpandDepth: -1,
      requestInterceptor: function(req) {{
        var url = new URL(req.url, window.location.origin);
        url.searchParams.set("t", "{token}");
        req.url = url.toString();
        return req;
      }},
      onComplete: function() {{
        ui.preauthorizeApiKey("tokenAuth", "{token}");
      }}
    }});
  </script>
</body>
</html>"""
    from starlette.responses import HTMLResponse
    return HTMLResponse(html)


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
    # Abas abertas + em memória, e abas FECHADAS (P08) cujo transcript não está em memória
    # (arquivado) — nesse caso lê do histórico durável JSONL.
    sources = list(S.transcripts.items())
    sources += [(k, None) for k in list(S.closed_tabs) if k not in S.transcripts]
    for key, items in sources:
        if prefix and not key.startswith(prefix):
            continue
        if items is None:
            items = list(_history_iter(key))
        proj = S.paths.get(key) or S.session_meta.get(key, {}).get("path", "") or S.closed_tabs.get(key, {}).get("path", "")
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
                    "closed": key in S.closed_tabs,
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
ERROR_LOG_FILE = os.path.join(DATA_DIR, "claude_web_errors.json")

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
    await asyncio.to_thread(save_open_tabs, True)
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
                   "backend": provider_for_key(key),
                   "model": (CODEX_MODEL or "Codex") if provider_for_key(key) == "codex" else (GEMINI_MODEL if provider_for_key(key) == "antigravity" else claude_model_for_key(key)),
                   "claude_model": claude_model_for_key(key),
                   "claude_actual_model": claude_actual_model_for_key(key),
                   "claude_actual_confirmed": claude_actual_confirmed(key),
                   "busy": S.busy.get(key, False),
                   "weburl": S.weburls.get(key),
                   "ports": S.project_ports.get(norm(path), []),
                   "items": _hello_items(key), **_hello_history_meta(key),
                   "plan": key in S.plan_tabs, "missing": key in MISSING_TABS, "missing_path": MISSING_TABS.get(key, ""),
                   "project_quick_prompts": project_quick_prompts_for(path),
                   "agents": _agents_for_key(key)})
        return JSONResponse({"ok": True, "already_open": True})
    provider = S.session_meta.get(key, {}).get("provider") or BACKEND
    asyncio.create_task(open_provider_session(path, session_id=session_id, provider=provider))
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
    provider = S.session_meta.get(key, {}).get("provider") or "claude"
    src_claude_id = S.session_meta.get(key, {}).get("claude_session_id")
    if provider == "claude" and not src_claude_id:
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
    if provider == "claude":
        asyncio.create_task(open_session(path, session_id=new_session_id,
                                         reset=True, fork_claude_id=src_claude_id))
    else:
        asyncio.create_task(open_provider_session(path, session_id=new_session_id, provider=provider))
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
    if S.closed_tabs.pop(key, None) is not None:
        save_closed_tabs(S.closed_tabs)
        _broadcast_closed_tabs()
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


# ── P08: abas fechadas — listar / reabrir / excluir / importar ───────────────
CLAUDE_PROJECTS_DIR = os.path.join(os.path.expanduser("~"), ".claude", "projects")
_SID_RE = re.compile(r"^[0-9A-Za-z-]{8,64}$")


def _path_allowed(path):
    """Mesma regra de /api/open: a pasta precisa estar dentro dos roots permitidos."""
    real_path = os.path.normcase(os.path.realpath(path))
    for r in list(PROJECT_FOLDERS) + list(SCAN_ROOTS):
        rr = os.path.normcase(os.path.realpath(r))
        if real_path == rr or real_path.startswith(rr + os.sep):
            return True
    return False


def _history_delete(key):
    """Apaga o histórico durável (JSONL ativo e arquivado) de uma aba."""
    with _history_buffer_lock:
        _history_buffer.pop(key, None)
    with _history_seq_lock:
        _history_seq.pop(key, None)
    src = _history_path(key)
    for p in (src, os.path.join(HISTORY_ARCHIVE_DIR, os.path.basename(src))):
        try:
            if os.path.exists(p):
                os.remove(p)
        except OSError as e:
            log.warning("nao consegui apagar historico %s: %s", p, e)


async def api_closed_list(request):
    """Lista TODAS as abas fechadas (mais recentes primeiro). Filtros por nome/pasta/projeto/
    grupo são feitos no cliente; a busca por conteúdo usa /api/search_transcripts."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    items = [_closed_summary(r) for r in _closed_list_sorted()]
    return JSONResponse({"items": items, "total": len(items)})


_REOPEN_LOCKS: dict = {}


async def _closed_reopen_core(key):
    """P10.1.52: uma reabertura por aba de cada vez (duas janelas/duplo toque: a segunda recebe `already_open`)."""
    async with _REOPEN_LOCKS.setdefault(key, asyncio.Lock()):
        return await _closed_reopen_locked(key)


async def _closed_reopen_locked(key):
    """Reabre a aba fechada `key` retomando a MESMA sessão (resume). Devolve (payload, status). P10.1.33: extraído do endpoint
    para o "Retomar sessão" das execuções reutilizar exatamente o mesmo mecanismo."""
    rec = S.closed_tabs.get(key)
    if key in S.clients:
        S.closed_tabs.pop(key, None)
        save_closed_tabs(S.closed_tabs)
        _broadcast_closed_tabs()
        return {"ok": True, "key": key, "already_open": True}, 200
    if not rec:
        return {"error": "aba fechada nao encontrada"}, 404
    path = rec.get("path") or ""
    if not path or not os.path.isdir(path):
        return {"error": f"A pasta nao existe mais: {path}"}, 400
    provider = rec.get("provider") or "claude"
    session_id = key.rsplit("::", 1)[-1]
    # Restaura metadados (mesmo que tenham sido limpos): sessão do SDK, modelo, provedor, nome, tag.
    meta = S.session_meta.setdefault(key, {"created_at": time.time(), "last_active": time.time(),
                                           "path": path, "name": rec.get("name"), "first_message": None})
    if rec.get("session_id"):
        meta["claude_session_id"] = rec["session_id"]
    if rec.get("codex_thread_id"):
        meta["codex_thread_id"] = rec["codex_thread_id"]
    if rec.get("model"):
        meta["claude_model"] = rec["model"]
    if rec.get("icon"):
        meta["icon"] = rec["icon"]
    meta["provider"] = provider
    save_session_meta(S.session_meta)
    if rec.get("name") and S.labels.get(key) != rec["name"]:
        S.labels[key] = rec["name"]
        save_labels(S.labels)
    if rec.get("tag") in TAG_VALUES and S.tags.get(key) != rec["tag"]:
        S.tags[key] = rec["tag"]
        save_tags(S.tags)
        broadcast({"type": "tag", "key": key, "tag": rec["tag"]})
    await open_provider_session(path, session_id=session_id, provider=provider)
    if key not in S.clients:
        return {"error": "nao foi possivel reabrir a sessao"}, 500
    # Grupo: só depois que a aba existe no front (evita o SYNC_GROUPS descartar o vínculo).
    gid = rec.get("group_id")
    group_restored = bool(gid) and assign_tab_to_group(key, gid)
    if not group_restored:
        if (S.groups.get("assign") or {}).pop(key, None) is not None:
            save_groups(S.groups)
            broadcast({"type": "groups", "groups": S.groups})
    S.closed_tabs.pop(key, None)
    save_closed_tabs(S.closed_tabs)
    _broadcast_closed_tabs()
    return {"ok": True, "key": key, "name": rec.get("name"),
            "group_restored": group_restored,
            "group_fallback": bool(gid) and not group_restored}, 200


async def api_closed_reopen(request):
    """Reabre uma aba fechada (ou a última, se `key` omitido) retomando a MESMA sessão do
    Claude (resume pelo session_id) e restaurando nome, modelo, tag e grupo."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
        latest = _closed_list_sorted()
        if not latest:
            return JSONResponse({"error": "nenhuma aba fechada"}, status_code=404)
        key = latest[0]["key"]
    payload, status = await _closed_reopen_core(key)
    return JSONResponse(payload, status_code=status)


async def api_closed_delete(request):
    """EXCLUSÃO DEFINITIVA de uma aba fechada: apaga transcript, histórico durável,
    metadados, nome, tag e o registro de fechada. (Não toca nos arquivos do próprio CLI
    em ~/.claude/projects.)"""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("key") or "").strip()
    if not key:
        return JSONResponse({"error": "key obrigatorio"}, status_code=400)
    if key in S.clients:
        return JSONResponse({"error": "Feche a aba antes de excluir."}, status_code=400)
    if key not in S.closed_tabs and key not in S.session_meta and key not in S.transcripts:
        return JSONResponse({"error": "sessao nao encontrada"}, status_code=404)
    S.closed_tabs.pop(key, None)
    S.transcripts.pop(key, None)
    S.session_meta.pop(key, None)
    S.labels.pop(key, None)
    S.drafts.pop(key, None)
    S.tab_usd.pop(key, None)
    if S.tags.pop(key, None) is not None:
        save_tags(S.tags)
    if (S.groups.get("assign") or {}).pop(key, None) is not None:
        save_groups(S.groups)
        broadcast({"type": "groups", "groups": S.groups})
    _history_delete(key)
    # Remove também do arquivo de transcripts arquivados (se estiver lá).
    try:
        with open(TRANSCRIPTS_ARCHIVE_FILE, "r", encoding="utf-8") as f:
            arch = json.load(f)
        if key in arch:
            arch.pop(key)
            _atomic_write_json(TRANSCRIPTS_ARCHIVE_FILE, arch)
    except Exception:
        pass
    save_closed_tabs(S.closed_tabs)
    save_session_meta(S.session_meta)
    save_labels(S.labels)
    save_transcripts(S.transcripts)
    _broadcast_closed_tabs()
    return JSONResponse({"ok": True})


def _msg_text(msg):
    c = (msg or {}).get("content")
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return "\n".join(b.get("text", "") for b in c
                         if isinstance(b, dict) and b.get("type") == "text")
    return ""


def _is_meta_text(t):
    t = (t or "").lstrip()
    return (not t) or t.startswith("<") or t.startswith("Caveat:")


def _iso_to_ts(s):
    try:
        return _dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def _scan_external_sessions(known_sids, limit=200, max_files=800):
    """Sessões do CLI em ~/.claude/projects que NÃO estão no Órbita (síncrono — rode em thread)."""
    files = []
    try:
        for d in os.scandir(CLAUDE_PROJECTS_DIR):
            if not d.is_dir():
                continue
            for f in os.scandir(d.path):
                if f.name.endswith(".jsonl") and not f.name.startswith("agent-"):
                    try:
                        files.append((f.stat().st_mtime, f.path, f.name[:-6]))
                    except OSError:
                        pass
    except OSError:
        return []
    files.sort(reverse=True)
    out = []
    for mtime, fpath, sid in files[:max_files]:
        if sid in known_sids:
            continue
        cwd = first_user = title = None
        user_n = 0
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
                for i, line in enumerate(fh):
                    if i > 400 and cwd and first_user:
                        break
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    cwd = cwd or d.get("cwd")
                    t = d.get("type")
                    if t == "summary" and d.get("summary"):
                        title = title or d["summary"]
                    elif t == "user" and not d.get("isMeta"):
                        txt = _msg_text(d.get("message"))
                        if not _is_meta_text(txt):
                            user_n += 1
                            first_user = first_user or txt.strip()
            # título dado pelo CLI costuma ficar no fim do arquivo
            with open(fpath, "rb") as fh:
                fh.seek(0, os.SEEK_END)
                fh.seek(max(0, fh.tell() - 32768))
                for line in fh.read().decode("utf-8", "replace").splitlines():
                    if '"custom-title"' in line or '"ai-title"' in line:
                        try:
                            d = json.loads(line)
                            title = d.get("customTitle") or d.get("aiTitle") or title
                        except ValueError:
                            pass
        except OSError:
            continue
        if not cwd or not first_user:
            continue
        out.append({
            "session_id": sid,
            "path": cwd,
            "path_exists": os.path.isdir(cwd),
            "project_name": os.path.basename(cwd.rstrip("\\/")) or cwd,
            "name": (title or first_user)[:80].replace("\n", " "),
            "first_msg": first_user[:200],
            "last_active": mtime,
            "file": fpath,
        })
        if len(out) >= limit:
            break
    return out


def _known_claude_sids():
    sids = {m.get("claude_session_id") for m in S.session_meta.values() if m.get("claude_session_id")}
    sids |= {r.get("session_id") for r in S.closed_tabs.values() if r.get("session_id")}
    return sids


async def api_closed_external(request):
    """Sessões que existem em ~/.claude/projects mas não estão no Órbita (recuperar abas
    fechadas antes do P08)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    items = await asyncio.to_thread(_scan_external_sessions, _known_claude_sids())
    for it in items:
        it.pop("file", None)
    return JSONResponse({"items": items, "total": len(items)})


def _find_external_file(sid):
    if not _SID_RE.match(sid or ""):
        return None
    try:
        for d in os.scandir(CLAUDE_PROJECTS_DIR):
            p = os.path.join(d.path, sid + ".jsonl")
            if d.is_dir() and os.path.isfile(p):
                return p
    except OSError:
        pass
    return None


def _read_external_transcript(fpath, max_items=400):
    """user/assistant em texto puro de um .jsonl do CLI, p/ mostrar o histórico no chat."""
    items, cwd = [], None
    with open(fpath, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            cwd = cwd or d.get("cwd")
            t = d.get("type")
            if t not in ("user", "assistant") or d.get("isMeta") or d.get("isSidechain"):
                continue
            txt = _msg_text(d.get("message")).strip()
            if t == "user" and _is_meta_text(txt):
                continue
            if not txt:
                continue
            items.append({"type": t, "text": txt[:20000], "ts": _iso_to_ts(d.get("timestamp"))})
    return cwd, items[-max_items:]


async def api_closed_import(request):
    """Traz p/ o Órbita uma sessão antiga do CLI (~/.claude/projects) e a abre, retomando
    pelo session_id e populando o histórico visível."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    sid = (body.get("session_id") or "").strip()
    fpath = _find_external_file(sid)
    if not fpath:
        return JSONResponse({"error": "sessao nao encontrada em ~/.claude/projects"}, status_code=404)
    if sid in _known_claude_sids():
        return JSONResponse({"error": "esta sessao ja esta no Orbita"}, status_code=409)
    cwd, items = await asyncio.to_thread(_read_external_transcript, fpath)
    if not cwd or not os.path.isdir(cwd):
        return JSONResponse({"error": f"A pasta da sessao nao existe mais: {cwd}"}, status_code=400)
    if not _path_allowed(cwd):
        return JSONResponse({"error": "acesso negado: pasta fora dos projetos permitidos"}, status_code=403)
    short = secrets.token_hex(6)
    key = f"{norm(cwd)}::{short}"
    name = (body.get("name") or "").strip() or (items[0]["text"][:60].replace("\n", " ") if items else os.path.basename(cwd))
    now = time.time()
    S.session_meta[key] = {"created_at": items[0]["ts"] if items and items[0].get("ts") else now,
                           "last_active": now, "path": cwd, "name": name,
                           "first_message": next((i["text"] for i in items if i["type"] == "user"), None),
                           "claude_session_id": sid, "provider": "claude", "imported": True}
    save_session_meta(S.session_meta)
    S.labels[key] = name
    save_labels(S.labels)
    S.transcripts[key] = []
    for it in items:
        ev = {"type": it["type"], "text": it["text"], "ts": it["ts"] or now,
              "id": secrets.token_hex(8), "seq": _history_next_seq(key)}
        S.transcripts[key].append(dict(ev))
        _history_append(key, ev)
    mark_transcripts_dirty()
    gid = body.get("group_id")
    await open_provider_session(cwd, session_id=short, provider="claude")
    if key not in S.clients:
        return JSONResponse({"error": "nao foi possivel abrir a sessao"}, status_code=500)
    if isinstance(gid, str) and gid:
        assign_tab_to_group(key, gid)
    return JSONResponse({"ok": True, "key": key, "imported_messages": len(items)})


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


# ── Autenticação Anthropic (Brain-P1) ─────────────────────────────────────────
# Toda a regra vive em cw/anthropic_auth.py. Aqui só: autorização, CSRF, e ligação ao CLI.
#   claude_ai → `claude auth login --claudeai` (assinatura; URL oficial + código colado)
#   api_key   → chave validada em /v1/models, guardada em DPAPI/0600 (faturada por uso)
from cw import anthropic_auth as _aa
from cw import client_ip as _client_ip

# Config e chave novas vao para DATA_DIR (no Docker e' o volume /app/data; _STATE_DIR=/app e' efemero).
# O arquivo legado de _STATE_DIR continua sendo LIDO (nunca apagado sozinho).
ANTH = _aa.AnthropicAuth(DATA_DIR, legacy_dir=_STATE_DIR)
_CLI_VERSIONS: dict = {}
# Órbita P1.1: execucoes/mensagens rastreadas (msg_id/run_id) e minimos de versao aprendidos da API.
from cw import claude_runtime as _rt
from cw.run_tracker import RunTracker as _RunTracker, stuck_reason as _stuck_reason
RUNS = _RunTracker()
_LEARNED_MIN: dict = {}
_LAST_ERROR: dict = {}            # key -> {kind, details(sanitizado), ts}


def _loc():
    from cw import claude_locator as loc
    return loc


def _sdk_bundled_path() -> str:
    try:
        import claude_agent_sdk
        name = "claude.exe" if sys.platform == "win32" else "claude"
        p = os.path.join(os.path.dirname(claude_agent_sdk.__file__), "_bundled", name)
        return p if os.path.isfile(p) else ""
    except Exception:
        return ""


def _session_cli():
    """(caminho, origem) do CLI que as SESSÕES realmente usam (o mesmo do SDK): é ele que o painel,
    o login e o diagnóstico consultam. origem: externo | sdk-embutido | ''."""
    kw = _cli_kwargs()
    if kw.get("cli_path"):
        return kw["cli_path"], "externo"
    b = _sdk_bundled_path()
    return (b, "sdk-embutido") if b else ("", "")


def _cli_version(path, fresh=False):
    """Versao do CLI. Cache por (caminho, mtime, tamanho): `claude update` troca o arquivo e a versao
    nova aparece sozinha (antes ficava a antiga para sempre e bloqueava quem ja tinha atualizado)."""
    if not path:
        return ""
    try:
        st_ = os.stat(path)
        ck = (path, st_.st_mtime_ns, st_.st_size)
    except OSError:
        ck = (path, 0, 0)
    if fresh or ck not in _CLI_VERSIONS:
        v = _loc().run_version(path, timeout=10)
        _CLI_VERSIONS[ck] = v.get("version", "") if v.get("ok") else ""
    return _CLI_VERSIONS.get(ck, "")


def _req_user(request):
    return getattr(request.state, "user", None) or {}


def _is_admin_req(request) -> bool:
    return bool(_req_user(request).get("is_admin"))


def _owner_id(request):
    return _req_user(request).get("id", 0)


def _same_origin(request) -> bool:
    """CSRF extra: requisição mutável de navegador só passa se Origin == Host (ou ausente: cliente não-navegador)."""
    origin = request.headers.get("origin")
    if origin is None:
        return True
    from urllib.parse import urlparse as _up
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").lower()
    return _up(origin).netloc.lower() == host and bool(host)


def _admin_gate(request):
    """None se pode mutar a autenticação GLOBAL; senão a resposta de erro. Sem admin confiável → nega."""
    if not _is_admin_req(request):
        return JSONResponse({"error": "Apenas o administrador do Órbita pode alterar a autenticação Anthropic.",
                             "code": "admin_only"}, status_code=403)
    if not _same_origin(request):
        return JSONResponse({"error": "origem não permitida", "code": "bad_origin"}, status_code=403)
    return None


async def _json_body(request) -> dict:
    try:
        d = await request.json()
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _status_fn(path):
    return lambda env: _loc().auth_status(path, env=env, detail=True)


def _login_verify():
    p, _ = _session_cli()
    return _loc().auth_status(p, env=ANTH.env_for(_aa.METHOD_CLAUDE_AI), retries=1)


def _login_success():
    ANTH.set_method(_aa.METHOD_CLAUDE_AI)       # escolheu a assinatura e concluiu: método explícito
    ANTH.mark_authenticated()
    log.info("[anthropic-auth] login da conta Claude concluído e verificado")


LOGIN = _aa.LoginManager(verify=_login_verify, on_success=_login_success, popen_kwargs=dict(NOWIN))


def _resolve_sync(admin: bool) -> dict:
    loc = _loc()
    path, origin = _session_cli()
    if not path:
        eff = claude_cli_effective()
        path, origin = (eff["path"], "externo") if eff else ("", "")
    res = ANTH.resolve(_status_fn(path), path, include_private=admin)
    if admin:
        ext = claude_cli_effective()
        res["cli"] = {"path": path, "origin": origin, "version": _cli_version(path),
                      "external_path": ext["path"] if ext and ext["path"] != path else "",
                      "external_version": _cli_version(ext["path"]) if ext and ext["path"] != path else ""}
        if not path:
            res["next_step"] = ("Instale com: " + loc.install_hint()
                                + " — ou informe o caminho em Configurações > Diagnóstico.")
    log.info("anthropic-auth/check: estado=%s metodo=%s cli=%s", res["state"], res["effective_method"], origin)
    return res


async def api_claude_login_check(request):
    """Estado resolvido. Todo usuário logado vê o estado; só o admin vê conta, caminhos e origem."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    admin = _is_admin_req(request)
    res = await asyncio.get_running_loop().run_in_executor(None, _resolve_sync, admin)
    found = bool(res.get("cli_path") or (res.get("cli") or {}).get("path")) if admin else res["state"] != "error"
    detail = res["error"] if res["logged_in"] is not True else (
        ("Método: %s" % res["cli_auth_method"]) if res["cli_auth_method"] else "")
    res.update({"found": found, "method": res["cli_auth_method"], "detail": detail,
                "path": (res.get("cli") or {}).get("path", "") if admin else "",
                "login": LOGIN.view(_owner_id(request)), "is_admin": admin})
    return JSONResponse(res)


async def api_claude_login_start(request):
    """Inicia o login/troca de conta pelo fluxo oficial. Só admin; uma autenticação por vez."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    kind = body.get("kind") or "login"
    if kind not in ("login", "switch"):
        return JSONResponse({"error": "tipo inválido"}, status_code=400)
    if kind == "switch" and body.get("confirm") is not True:
        return JSONResponse({"error": "A troca de conta exige confirmação.", "code": "needs_confirmation"},
                            status_code=400)
    path, _o = _session_cli()
    if not path:
        return JSONResponse({"error": "Claude Code não encontrado neste computador.", "code": "claude_not_found"},
                            status_code=409)
    try:
        view = await asyncio.get_running_loop().run_in_executor(
            None, lambda: LOGIN.start(_owner_id(request), [path, "auth", "login", "--claudeai"],
                                      ANTH.env_for(_aa.METHOD_CLAUDE_AI), kind))
    except _aa.Busy:
        return JSONResponse({"error": "Já existe uma autenticação em andamento (outro usuário).", "code": "busy"},
                            status_code=409)
    except OSError:
        return JSONResponse({"error": "Não foi possível executar o Claude Code.", "code": "spawn_failed"},
                            status_code=500)
    log.info("[anthropic-auth] login iniciado (%s)", kind)      # nunca a URL/código
    return JSONResponse({"ok": True, **view})


async def api_claude_login_state(request):
    """Progresso do login (polling). A URL só vai para quem iniciou."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse(LOGIN.view(_owner_id(request)), headers={"Cache-Control": "no-store"})


async def api_claude_login_submit_code(request):
    """Entrega o código que o usuário copiou da página oficial ao processo de login dele."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    r = LOGIN.submit_code(_owner_id(request), body.get("session_id") or "", (body.get("code") or "").strip())
    msgs = {"ok": None, "no_session": ("Não há autenticação em andamento (expirou?). Comece de novo.", 409),
            "forbidden": ("Esta autenticação pertence a outro usuário.", 403),
            "bad_code": ("Código em formato inválido.", 400),
            "already_sent": ("O código já foi enviado nesta autenticação.", 409),
            "not_ready": ("Aguarde o link de autorização aparecer.", 409)}
    if r == "ok":
        return JSONResponse({"ok": True})
    m, code = msgs[r]
    return JSONResponse({"error": m, "code": r}, status_code=code)


async def api_claude_login_cancel(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    r = LOGIN.cancel(_owner_id(request), body.get("session_id") or "")
    if r == "forbidden":
        return JSONResponse({"error": "Esta autenticação pertence a outro usuário.", "code": r}, status_code=403)
    return JSONResponse({"ok": True, "cancelled": r == "ok"})


async def api_claude_login_logout(request):
    """`claude auth logout` (sai da conta GLOBAL do Claude Code). Só admin, com confirmação explícita."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    if body.get("confirm") is not True:
        return JSONResponse({"error": "Sair da conta exige confirmação.", "code": "needs_confirmation"},
                            status_code=400)
    if LOGIN.view(_owner_id(request)).get("active"):
        return JSONResponse({"error": "Há uma autenticação em andamento.", "code": "busy"}, status_code=409)
    path, _o = _session_cli()
    if not path:
        return JSONResponse({"error": "Claude Code não encontrado.", "code": "claude_not_found"}, status_code=409)

    def _run():
        return subprocess.run([path, "auth", "logout"], capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL, env=ANTH.env_for(_aa.METHOD_CLAUDE_AI),
                              encoding="utf-8", errors="replace", **NOWIN)
    try:
        r = await asyncio.get_running_loop().run_in_executor(None, _run)
    except (subprocess.TimeoutExpired, OSError):
        return JSONResponse({"error": "O Claude Code não respondeu ao sair da conta.", "code": "logout_failed"},
                            status_code=502)
    log.info("[anthropic-auth] logout executado rc=%s", r.returncode)
    if r.returncode != 0:
        return JSONResponse({"error": "O Claude Code recusou o logout.", "code": "logout_failed"}, status_code=502)
    return JSONResponse({"ok": True})


async def api_claude_login_set_method(request):
    """Escolhe o método de forma EXPLÍCITA (assinatura ou API key já salva)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    method = body.get("method")
    if method not in _aa.METHODS:
        return JSONResponse({"error": "método inválido"}, status_code=400)
    if method == _aa.METHOD_API_KEY and not ANTH.api_key()[0]:
        return JSONResponse({"error": "Não há API key salva. Informe uma chave primeiro.", "code": "no_key"},
                            status_code=409)
    await asyncio.get_running_loop().run_in_executor(None, ANTH.set_method, method)
    return JSONResponse({"ok": True, "effective_method": ANTH.effective[0]})


_KEY_STATUS_HTTP = {"valid": 200, "bad_format": 400, "invalid": 400, "rate_limited": 429,
                    "provider_error": 502, "network_error": 503, "inconclusive": 502, "store_error": 500}
_KEY_STATUS_MSG = {
    "bad_format": "Formato inválido: a chave da Anthropic começa com sk-ant-.",
    "invalid": "A Anthropic recusou esta chave (inválida ou revogada).",
    "rate_limited": "A Anthropic limitou as consultas agora. Tente de novo em instantes.",
    "provider_error": "A Anthropic está instável agora; a chave não pôde ser validada.",
    "network_error": "Sem conexão com a Anthropic; a chave não pôde ser validada.",
    "inconclusive": "Resposta inesperada ao validar a chave; ela não foi salva.",
    "store_error": "Não foi possível guardar a chave com segurança neste computador.",
}


async def api_claude_login_set_key(request):
    """Valida a API key ANTES de guardar; qualquer resultado diferente de 'válida' mantém a anterior."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    key = (body.get("api_key") or "").strip()
    had = bool(ANTH.api_key()[0])
    res = await asyncio.get_running_loop().run_in_executor(None, lambda: ANTH.set_api_key(key))
    st = res["status"]
    if not res["saved"]:
        log.info("[anthropic-auth] API key NÃO salva (%s)", st)
        return JSONResponse({"ok": False, "status": st, "error": _KEY_STATUS_MSG.get(st, "Chave não salva."),
                             "kept_previous": had}, status_code=_KEY_STATUS_HTTP.get(st, 400))
    log.info("[anthropic-auth] API key validada e salva (%s)", res.get("backend"))
    return JSONResponse({"ok": True, "status": "valid", "storage": res.get("backend"),
                         "billing_warning": "Uso por API key é cobrado por consumo, à parte da assinatura Claude."})


async def api_claude_login_remove_key(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    if body.get("confirm") is not True:
        return JSONResponse({"error": "Remover a chave exige confirmação.", "code": "needs_confirmation"},
                            status_code=400)
    res = await asyncio.get_running_loop().run_in_executor(None, ANTH.remove_api_key)
    return JSONResponse({"ok": True, **res, "effective_method": ANTH.effective[0]})


async def api_claude_login_probe(request):
    """Chamada REAL mínima ao modelo (consome limite/crédito). Só com confirm_cost explícito."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    gate = _admin_gate(request)
    if gate:
        return gate
    body = await _json_body(request)
    if body.get("confirm_cost") is not True:
        return JSONResponse({"error": "Esta verificação faz uma chamada real ao modelo e consome uso.",
                             "code": "needs_confirmation"}, status_code=400)
    path, _o = _session_cli()
    if not path:
        return JSONResponse({"error": "Claude Code não encontrado.", "code": "claude_not_found"}, status_code=409)
    res = await asyncio.get_running_loop().run_in_executor(
        None, lambda: _aa.probe_model(path, ANTH.env_for()))
    ANTH.last_probe = res
    return JSONResponse({"ok": True, "operational": res})


# ── Login OpenAI/Codex via device auth ───────────────────────────────────────
# `codex login --device-auth` imprime URL + código de uso único no stdout.
# O processo aguarda automaticamente (polling interno) até o usuário autorizar.

# Caminho do binário codex (instalado pelo openai-codex-cli-bin).
_CODEX_BIN = get_codex_cmd()

_codex_proc: subprocess.Popen | None = None
_codex_lines: list[str] = []
_codex_url: str | None = None
_codex_code: str | None = None   # código de uso único (ex: "PKBJ-XMKKG")
_codex_done: bool = False
_codex_error: str | None = None
_codex_lock = asyncio.Lock()

_CODEX_CODE_RE = re.compile(r'\b([A-Z0-9]{4}-[A-Z0-9]{4,8})\b')


async def _run_codex_login_subprocess():
    """Roda `codex login --device-auth` e popula variáveis globais."""
    global _codex_proc, _codex_lines, _codex_url, _codex_code, _codex_done, _codex_error
    loop = asyncio.get_event_loop()
    try:
        _codex_proc = await loop.run_in_executor(
            None,
            lambda: subprocess.Popen(
                [_CODEX_BIN, "login", "--device-auth"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                **NOWIN)
        )

        def _read():
            global _codex_url, _codex_code, _codex_done, _codex_error
            for raw_line in _codex_proc.stdout:
                # Remove códigos ANSI de cor
                line = re.sub(r'\x1b\[[0-9;]*m', '', raw_line).rstrip("\n")
                _codex_lines.append(line)
                log.info("[codex-login] %s", line)
                if not _codex_url:
                    m = _URL_RE.search(line)
                    if m:
                        _codex_url = m.group(0)
                if not _codex_code:
                    m = _CODEX_CODE_RE.search(line)
                    if m:
                        _codex_code = m.group(0)
                if any(w in line.lower() for w in _SUCCESS_WORDS):
                    _codex_done = True
            rc = _codex_proc.wait()
            if rc == 0 and not _codex_done:
                _codex_done = True   # saída 0 = sucesso mesmo sem palavra-chave
            elif rc != 0 and not _codex_done:
                _codex_error = f"Processo encerrou com código {rc}"

        await loop.run_in_executor(None, _read)
    except FileNotFoundError:
        _codex_error = f"Binário codex não encontrado em {_CODEX_BIN}"
    except Exception as e:
        _codex_error = str(e)


async def api_codex_login_check(request):
    """Verifica se o codex já está autenticado."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: subprocess.run(
                [_CODEX_BIN, "login", "status"],
                capture_output=True, text=True, timeout=8,
                **NOWIN)
        )
        logged_in = result.returncode == 0
        detail = re.sub(r'\x1b\[[0-9;]*m', '', result.stdout.strip() or result.stderr.strip())
        return JSONResponse({"logged_in": logged_in, "detail": detail})
    except FileNotFoundError:
        return JSONResponse({"logged_in": False, "detail": "codex CLI não encontrado"})
    except Exception as e:
        return JSONResponse({"logged_in": False, "detail": str(e)})


async def api_codex_login_start(request):
    """Inicia `codex login --device-auth`."""
    global _codex_proc, _codex_lines, _codex_url, _codex_code, _codex_done, _codex_error
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    async with _codex_lock:
        if _codex_proc and _codex_proc.poll() is None:
            return JSONResponse({"ok": True, "already_running": True,
                                 "url": _codex_url, "code": _codex_code})
        _codex_lines = []
        _codex_url = None
        _codex_code = None
        _codex_done = False
        _codex_error = None
        _codex_proc = None
        asyncio.create_task(_run_codex_login_subprocess())
    return JSONResponse({"ok": True})


async def api_codex_login_status(request):
    """SSE: transmite URL + código em tempo real, detecta conclusão."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    async def generator():
        sent = 0
        for _ in range(600):   # máx ~10 min (device code expira em 15 min)
            while sent < len(_codex_lines):
                line = _codex_lines[sent]
                sent += 1
                url_m = _URL_RE.search(line)
                code_m = _CODEX_CODE_RE.search(line)
                if url_m:
                    yield {"data": json.dumps({"event": "url", "url": url_m.group(0)})}
                if code_m:
                    yield {"data": json.dumps({"event": "code", "code": code_m.group(0)})}

            if _codex_done:
                yield {"data": json.dumps({"event": "success"})}
                return
            if _codex_error:
                yield {"data": json.dumps({"event": "error", "msg": _codex_error})}
                return
            await asyncio.sleep(1)
        yield {"data": json.dumps({"event": "error", "msg": "Timeout aguardando autorização."})}

    return EventSourceResponse(generator())


async def api_codex_login_cancel(request):
    """Cancela o subprocesso de login do codex."""
    global _codex_proc, _codex_lines, _codex_url, _codex_code, _codex_done, _codex_error
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    async with _codex_lock:
        if _codex_proc and _codex_proc.poll() is None:
            _codex_proc.terminate()
        _codex_proc = None
        _codex_lines = []
        _codex_url = None
        _codex_code = None
        _codex_done = False
        _codex_error = None
    return JSONResponse({"ok": True})


async def api_codex_login_set_key(request):
    """Salva OPENAI_API_KEY via `codex login --with-api-key`."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await request.json()
    key = (body.get("api_key") or "").strip()
    if not key or not key.startswith("sk-"):
        return JSONResponse({"error": "Chave inválida. Deve começar com sk-"}, status_code=400)
    os.environ["OPENAI_API_KEY"] = key
    # Persiste em arquivo
    key_file = os.path.join(_STATE_DIR, ".openai_api_key")
    try:
        with open(key_file, "w") as f:
            f.write(key)
    except Exception as e:
        log.warning("Não foi possível persistir OPENAI_API_KEY: %s", e)
    # Usa `codex login --with-api-key` para registrar no config do codex
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: subprocess.run(
                [_CODEX_BIN, "login", "--with-api-key"],
                input=key + "\n", capture_output=True, text=True, timeout=10,
                **NOWIN)
        )
        logged_in = result.returncode == 0
    except Exception:
        logged_in = bool(key)
    return JSONResponse({"ok": True, "logged_in": logged_in})


# ── Modelos disponíveis ────────────────────────────────────────────────────────

# Fonte ÚNICA de modelos Claude: id técnico, nome de exibição, descrição,
# preço por MTok (input/output) e janela de contexto. Consumida pelo header,
# pelo menu "Modelo" da aba e pelo cálculo/estimativa de custo.
# Cache da resposta de /api/models (TTL curto) p/ revalidar sem reload. (#5)
_MODELS_CACHE = {"data": None, "ts": 0.0}
_MODELS_CACHE_TTL = 300  # segundos

_CLAUDE_MODELS_FALLBACK = [
    # P10.1.30: ids vistos no `initialize` do CLI 2.1.358 e na doc oficial; preço/contexto NAO divulgados
    # no que foi verificado -> ficam ausentes (nada inventado). "Verificado" so quando o CLI os lista.
    {"id": "claude-opus-5-6",    "name": "Claude Opus 5.6",   "description": "Trabalho complexo e tarefas do dia a dia"},
    {"id": "claude-sonnet-5-6",  "name": "Claude Sonnet 5.6", "description": "Mais eficiente para tarefas simples"},
    {"id": "claude-fable-5-2",   "name": "Claude Fable 5.2",  "description": "Para os desafios mais difíceis"},
    {"id": "claude-fable-5-1",   "name": "Claude Fable 5.1",  "description": "Raciocínio avançado, tarefas longas • 1M ctx • $10/50 MTok", "input_mtok": 10.0, "output_mtok": 50.0, "context": "1M"},
    {"id": "claude-opus-5-5",    "name": "Claude Opus 5.5",   "description": "Codificação e enterprise complexo • 1M ctx • $5/25 MTok",  "input_mtok": 5.0,  "output_mtok": 25.0, "context": "1M"},
    {"id": "claude-sonnet-5-5",  "name": "Claude Sonnet 5.5", "description": "Equilíbrio velocidade/inteligência • 1M ctx • $2/10 MTok",  "input_mtok": 2.0,  "output_mtok": 10.0, "context": "1M"},
    {"id": "claude-haiku-5-5",   "name": "Claude Haiku 5.5",  "description": "Mais rápido, próximo à fronteira • 200K ctx • $1/5 MTok",   "input_mtok": 1.0,  "output_mtok": 5.0,  "context": "200K"},
    {"id": "claude-opus-5",      "name": "Claude Opus 5",     "description": "Legado", "input_mtok": 5.0,  "output_mtok": 25.0, "context": "1M"},
    {"id": "claude-sonnet-5",    "name": "Claude Sonnet 5",   "description": "Legado", "input_mtok": 2.0,  "output_mtok": 10.0, "context": "1M"},
    {"id": "claude-haiku-4-5",   "name": "Claude Haiku 4.5",  "description": "Legado", "input_mtok": 1.0,  "output_mtok": 5.0,  "context": "200K"},
    {"id": "claude-fable-5",     "name": "Claude Fable 5",    "description": "Legado", "input_mtok": 10.0, "output_mtok": 50.0, "context": "1M"},
    {"id": "claude-opus-4-8",    "name": "Claude Opus 4.8",   "description": "Legado", "input_mtok": 5.0,  "output_mtok": 25.0, "context": "1M"},
    {"id": "claude-opus-4-7",    "name": "Claude Opus 4.7",   "description": "Legado", "input_mtok": 5.0,  "output_mtok": 25.0, "context": "200K"},
    {"id": "claude-opus-4-6",    "name": "Claude Opus 4.6",   "description": "Legado", "input_mtok": 5.0,  "output_mtok": 25.0, "context": "200K"},
    {"id": "claude-sonnet-4-6",  "name": "Claude Sonnet 4.6", "description": "Legado", "input_mtok": 3.0,  "output_mtok": 15.0, "context": "200K"},
    {"id": "claude-sonnet-4-5",  "name": "Claude Sonnet 4.5", "description": "Legado", "input_mtok": 3.0,  "output_mtok": 15.0, "context": "200K"},
]

_OPENAI_MODELS_FALLBACK = [
    {"id": "o3",            "name": "o3",            "description": "Raciocínio mais poderoso da OpenAI"},
    {"id": "o4-mini",       "name": "o4-mini",       "description": "Raciocínio rápido e eficiente"},
    {"id": "o1",            "name": "o1",             "description": "Raciocínio avançado"},
    {"id": "o1-mini",       "name": "o1-mini",        "description": "Raciocínio compacto"},
    {"id": "gpt-4.1",       "name": "GPT-4.1",        "description": "Conhecimento atualizado, 1M ctx"},
    {"id": "gpt-4.1-mini",  "name": "GPT-4.1 mini",   "description": "GPT-4.1 rápido e econômico"},
    {"id": "gpt-4o",        "name": "GPT-4o",         "description": "Multimodal rápido"},
    {"id": "gpt-4o-mini",   "name": "GPT-4o mini",    "description": "Multimodal econômico"},
    {"id": "gpt-4-turbo",   "name": "GPT-4 Turbo",    "description": "Legado"},
    {"id": "gpt-3.5-turbo", "name": "GPT-3.5 Turbo",  "description": "Legado, muito rápido"},
]


# ── P10.1.30: catálogo dinâmico (fonte: `initialize` do próprio Claude Code, sem inferência) ──────────
from cw import model_catalog as _mcat
_CATALOG = _mcat.ModelCatalog(os.path.join(DATA_DIR, "claude_web_model_catalog.json"))


def _min_requirement(model_id):
    return _rt.requirement_for(model_id, _LEARNED_MIN)


def _installed_cli_version():
    try:
        path, _o = _session_cli()
        return _cli_version(path) if path else ""
    except Exception:
        return ""


def _merged_claude_models(base):
    """Lista ÚNICA do seletor (abas, Configurações, padrão das abas novas): base (API real ou lista
    embutida) + o que o CLI listou + IDs personalizados, com verificado/novo/aviso de versão."""
    try:
        return _mcat.merge_models(base, _CATALOG.discovered, custom=_CATALOG.custom,
                                  first_seen=_CATALOG.data.get("first_seen"), requirement=_min_requirement,
                                  cli_version=_installed_cli_version() or _CATALOG.data.get("cli_version", ""))
    except Exception:
        log.exception("catalogo de modelos: falha ao mesclar (usando a lista base)")
        return base


def _catalog_status():
    st = _CATALOG.status()
    st["installed_cli"] = _installed_cli_version()
    return st


async def _probe_cli_models():
    """Pergunta ao Claude Code instalado quais modelos ele oferece (pedido `initialize`; NENHUM prompt,
    NENHUMA inferência). Mesmo CLI e mesmo ambiente de credencial das sessões. A conta que vem junto na
    resposta é descartada. Retorna (models_brutos, versao_cli)."""
    path, _origin = _session_cli()
    if not path and not _sdk_bundled_cli():
        raise RuntimeError("Claude Code não encontrado")
    probe_dir = os.path.join(DATA_DIR, "model_probe")
    os.makedirs(probe_dir, exist_ok=True)
    client = ClaudeSDKClient(ClaudeAgentOptions(cwd=probe_dir, setting_sources=[], **_sdk_kwargs()))
    try:
        await client.connect()
        info = await client.get_server_info() or {}
        return info.get("models"), str(info.get("claude_code_version") or "")
    finally:
        try:
            await asyncio.wait_for(client.disconnect(), timeout=10)
        except Exception:
            pass


async def refresh_model_catalog(force=False):
    """Atualiza o catálogo (deduplicado, com timeout e backoff). Nunca lança; nunca bloqueia envio."""
    st = await _CATALOG.refresh(_probe_cli_models, force=force,
                                builtin_ids=[m["id"] for m in _CLAUDE_MODELS_FALLBACK])
    _MODELS_CACHE["data"] = None      # a próxima leitura de /api/models já traz a lista nova
    if st.get("source") == "cli" and not st.get("error"):
        for m in _CATALOG.discovered:     # o CLI atual lista o modelo: uma recusa antiga (24h) ficou obsoleta
            MODEL_STATUS.mark_ok(m["id"])
    return st


async def _model_catalog_loop():
    """Ao iniciar (após uma folga, para não disputar com a abertura das abas) e depois periodicamente."""
    try:
        await asyncio.sleep(20)
        while True:
            try:
                if _CATALOG.due():
                    await refresh_model_catalog()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("catalogo de modelos: erro no ciclo")
            await asyncio.sleep(300)
    except asyncio.CancelledError:
        pass


def _with_availability(payload):
    """Cópia da lista de modelos com `available`/`unavailable_reason` (a disponibilidade muda
    sem invalidar o cache da lista; ver model_status.py)."""
    out = dict(payload)
    claude = dict(out.get("claude") or {})
    claude["models"] = _merged_claude_models(claude.get("models") or [])
    claude["catalog"] = _catalog_status()
    models = []
    for m in claude.get("models") or []:
        why = MODEL_STATUS.reason(m.get("id"))
        models.append(dict(m, available=why is None,
                           unavailable_reason=("Indisponível na sua conta" if why else None)))
    claude["models"] = models
    out["claude"] = claude
    return out


# P10.1.12.2: a consulta de modelos (Anthropic/OpenAI) é rede síncrona de até 6 s por provedor. Rodava DENTRO do event loop (api_models é
# async): com a rede lenta/indisponível travava o servidor inteiro (medido: travamento de 262 ms em rede boa; segundos em rede ruim).
# Agora vai para um executor próprio e pequeno, sem tocar o loop nem o pool compartilhado.
_NET_POOL = None


def _net_pool():
    global _NET_POOL
    with _NTFY_LOCK:
        if _NET_POOL is None:
            from concurrent.futures import ThreadPoolExecutor
            _NET_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="extnet")
        return _NET_POOL


def _fetch_models_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=6) as resp:
        return json.loads(resp.read())


async def api_models(request):
    """Retorna modelos disponíveis para Claude e OpenAI/Codex.
    Tenta buscar via API com as chaves salvas; fallback é lista hardcoded.
    Cacheia o resultado por _MODELS_CACHE_TTL segundos (#5)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    force = request.query_params.get("refresh") in ("1", "true", "yes")
    now = time.time()
    if (not force and _MODELS_CACHE["data"] is not None
            and (now - _MODELS_CACHE["ts"]) < _MODELS_CACHE_TTL):
        return JSONResponse(_with_availability(_MODELS_CACHE["data"]))

    claude_models = None
    openai_models = None

    # ── Anthropic API ──────────────────────────────────────────────────────
    anthropic_key = ANTH.api_key()[0] if ANTH.effective[0] == "api_key" else ""   # Brain-P1: so no metodo API key
    if anthropic_key:
        try:
            data = await asyncio.get_running_loop().run_in_executor(
                _net_pool(), _fetch_models_json, "https://api.anthropic.com/v1/models?limit=100",
                {"x-api-key": anthropic_key, "anthropic-version": "2023-06-01"})
            _price_by_id = {m["id"]: m for m in _CLAUDE_MODELS_FALLBACK}
            claude_models = []
            for m in data.get("data", []):
                _p = _price_by_id.get(m["id"], {})
                claude_models.append({
                    "id": m["id"],
                    "name": m.get("display_name", m["id"]),
                    "description": _p.get("description", ""),
                    "input_mtok": _p.get("input_mtok"),
                    "output_mtok": _p.get("output_mtok"),
                    "context": _p.get("context"),
                })
        except Exception as e:
            log.warning("Falha ao buscar modelos Anthropic: %s", e)

    # ── OpenAI API ─────────────────────────────────────────────────────────
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        try:
            data = await asyncio.get_running_loop().run_in_executor(
                _net_pool(), _fetch_models_json, "https://api.openai.com/v1/models", {"Authorization": f"Bearer {openai_key}"})
            _prefixes = ("gpt", "o1", "o2", "o3", "o4", "o5", "codex")
            openai_models = [
                {"id": m["id"], "name": m["id"], "description": ""}
                for m in sorted(data.get("data", []), key=lambda x: x["id"])
                if any(m["id"].startswith(p) for p in _prefixes)
            ]
        except Exception as e:
            log.warning("Falha ao buscar modelos OpenAI: %s", e)

    payload = {
        "claude": {
            "models": claude_models if claude_models is not None else _CLAUDE_MODELS_FALLBACK,
            "source": "api" if claude_models is not None else "fallback",
        },
        "openai": {
            "models": openai_models if openai_models is not None else _OPENAI_MODELS_FALLBACK,
            "source": "api" if openai_models is not None else "fallback",
        },
    }
    _MODELS_CACHE["data"] = payload
    _MODELS_CACHE["ts"] = now
    return JSONResponse(_with_availability(payload))


async def api_models_refresh(request):
    """Botão "Atualizar modelos": consulta o CLI agora (respeitando o intervalo mínimo) e devolve a lista."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    await refresh_model_catalog(force=True)
    return await api_models(request)


# ── Geração de imagens (OpenAI DALL-E / gpt-image-2) ─────────────────────────

async def api_image_generate(request):
    """Gera uma imagem via OpenAI Images API.
    Body: { prompt, model?, size?, quality? }
    Retorna: { url, revised_prompt? } ou { error }
    """
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)

    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not openai_key:
        return JSONResponse(
            {"error": "OPENAI_API_KEY não configurada. Vá em Configurações → Autenticação OpenAI e adicione sua chave."},
            status_code=400,
        )

    body = await request.json()
    prompt_text = (body.get("prompt") or "").strip()
    if not prompt_text:
        return JSONResponse({"error": "Prompt vazio."}, status_code=400)

    model   = body.get("model", "dall-e-3")
    size    = body.get("size", "1024x1024")
    quality = body.get("quality", "standard")

    # Apenas dall-e-3 suporta quality=hd
    payload = {
        "model":   model,
        "prompt":  prompt_text,
        "n":       1,
        "size":    size,
        "response_format": "url",
    }
    if model == "dall-e-3":
        payload["quality"] = quality

    import urllib.request as _urlreq
    import json as _json

    try:
        req_data = _json.dumps(payload).encode("utf-8")
        req = _urlreq.Request(
            "https://api.openai.com/v1/images/generations",
            data=req_data,
            headers={
                "Authorization": f"Bearer {openai_key}",
                "Content-Type":  "application/json",
            },
            method="POST",
        )
        loop = asyncio.get_event_loop()
        def _do_request():
            with _urlreq.urlopen(req, timeout=60) as resp:
                return _json.loads(resp.read())
        data = await loop.run_in_executor(None, _do_request)
        item = data["data"][0]
        return JSONResponse({
            "url":            item.get("url", ""),
            "revised_prompt": item.get("revised_prompt", ""),
        })
    except Exception as e:
        err_str = str(e)
        # tenta extrair mensagem JSON do erro HTTP
        try:
            body_bytes = e.read() if hasattr(e, "read") else None
            if body_bytes:
                err_json = _json.loads(body_bytes)
                err_str = err_json.get("error", {}).get("message", err_str)
        except Exception:
            pass
        log.error("Erro na geração de imagem: %s", err_str)
        return JSONResponse({"error": err_str}, status_code=500)


# ── P42: agente do Telegram ───────────────────────────────────────────────────────────────
from cw import telegram_bot as _tg
from cw import telegram_agent as _tg_agent
from cw import orbita_gateway as _og   # P46: também instala o mascaramento de ?t= nos logs


def _self_http(method, path, body=None, files=None, timeout=30):
    """Chama o PRÓPRIO backend por loopback com o token do servidor (a mesma API que a interface usa)."""
    url = f"http://127.0.0.1:{_LOCAL_PORT}{path}"
    headers = {"Cookie": f"sid={TOKEN}", "X-Orbita-Internal": "agent"}   # P1.2.1: cliente interno não executa ações destrutivas
    data = None
    if files:
        boundary = secrets.token_hex(12)
        buf = bytearray()
        for k, (fname, content, ctype) in files.items():
            buf += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{fname}"\r\n'
                    f'Content-Type: {ctype}\r\n\r\n').encode() + content + b"\r\n"
        buf += f"--{boundary}--\r\n".encode()
        data, headers["Content-Type"] = bytes(buf), f"multipart/form-data; boundary={boundary}"
    elif body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


class OrbitaTgBackend:
    """Ponte entre o agente do Telegram e o Órbita: leituras direto do estado, ações pela API local."""

    def __init__(self):
        self._proj_cache = (0.0, [])

    async def _http(self, *a, **kw):
        return await asyncio.to_thread(_self_http, *a, **kw)

    def _state_of(self, key):
        if any(i.get("key") == key for i in S.pending_info.values()):
            return "waiting"
        if S.busy.get(key):
            return "working"
        for it in reversed(S.transcripts.get(key, [])):
            if it.get("type") in ("sys", "tool"):
                continue
            return "error" if it.get("type") == "error" else "done"
        return "done"

    async def tabs(self):
        out = []
        for key, cwd in list(S.paths.items()):
            items = S.transcripts.get(key, [])
            out.append({
                "key": key, "name": proj_name_for_key(key), "project": project_display_name(cwd) or cwd,
                "project_path": cwd, "state": self._state_of(key),
                "bg_running": len(BG.active(key)),
                "last_ts": next((i.get("ts") for i in reversed(items) if i.get("ts")), 0),
            })
        return out

    async def projects(self):
        ts, cached = self._proj_cache
        if time.time() - ts < 60 and cached:
            return cached
        loop = asyncio.get_running_loop()
        scanned = await loop.run_in_executor(None, scan_projects)
        paths = list(recent_projects()) + [it["path"] for it in scanned]
        seen, out = set(), []
        for p in paths:
            k = norm(p)
            if k in seen:
                continue
            seen.add(k)
            out.append({"name": project_display_name(p) or os.path.basename(p), "path": p})
        self._proj_cache = (time.time(), out)
        return out

    async def last_assistant(self, key):
        for it in reversed(S.transcripts.get(key, [])):
            if it.get("type") == "assistant" and (it.get("text") or "").strip():
                return it["text"]
        return ""

    # -- Brain-P1c: respostas por execução (índice do transcript guardado no início do turno) ------
    async def transcript_len(self, key):
        return len(S.transcripts.get(key, []))

    async def turn_since(self, key, idx):
        """Tudo o que o Claude respondeu a partir de `idx`: {"all": [textos], "last": final, "interrupted", "error"}."""
        items = list(S.transcripts.get(key, []))[max(0, int(idx or 0)):]
        texts = [i["text"] for i in items if i.get("type") == "assistant" and (i.get("text") or "").strip()]
        interrupted = any(i.get("type") == "sys" and str(i.get("text", "")).startswith("⏹ Interrompido") for i in items)
        err = next((i.get("text", "") for i in reversed(items) if i.get("type") == "error"), "")
        return {"all": texts, "last": texts[-1] if texts else "", "interrupted": interrupted, "error": err}

    async def orbita_url(self):
        st, links = await self._http("GET", "/api/mobile-link")
        for k in ("tailscale", "public", "lan"):
            u = (links or {}).get(k) if st == 200 else None
            if u:
                return u
        return ""

    async def create_tab(self, path, name):
        st, r = await self._http("POST", "/api/open", {"path": path, "label": name or ""}, timeout=30)
        if st != 200 or not r.get("key"):
            raise RuntimeError(r.get("error") or f"não foi possível abrir a aba (HTTP {st})")
        key = r["key"]
        for _ in range(100):
            if key in S.paths:
                return key
            await asyncio.sleep(0.3)
        raise RuntimeError("a aba demorou demais para abrir")

    async def send_prompt(self, key, text, msg_id=None):
        if key not in S.paths:
            raise RuntimeError("a aba não está mais aberta")
        if text.lstrip().startswith("!"):
            raise RuntimeError("comandos de terminal não são enviados pelo Telegram")
        body = {"key": key, "text": text}
        if msg_id:                                   # P1c.1: o /api/send deduplica por msg_id (idempotência do rc17)
            body["msg_id"] = str(msg_id)
        st, r = await self._http("POST", "/api/send", body)
        if st != 200:
            raise RuntimeError(r.get("error") or f"HTTP {st}")

    async def stop_tab(self, key):
        st, r = await self._http("POST", "/api/interrupt", {"key": key})
        if st != 200:
            raise RuntimeError(r.get("error") or f"HTTP {st}")

    async def bg_tasks(self, key):
        return [{"id": t["id"], "status": t["status"], "status_label": _bg.STATUS_LABEL.get(t["status"], t["status"]),
                 "label": _bg.command_label(t.get("description") or t.get("command") or "", 60)}
                for t in BG.public_list(key)]

    async def stop_bg(self, key, tid):
        st, r = await self._http("POST", "/api/bg_tasks/stop", {"key": key, "id": tid})
        if st != 200:
            raise RuntimeError(r.get("error") or f"HTTP {st}")

    async def pair_link(self):
        st, r = await self._http("POST", "/api/pair/code", {})
        links = (r or {}).get("links") or {}
        if st not in (200, 503):
            return {"error": (r or {}).get("error", f"HTTP {st}")}
        single_use = st == 200
        if st == 503:      # sem login (banco): usa o link normal do celular
            st2, r2 = await self._http("GET", "/api/mobile-link")
            links = r2 if st2 == 200 else {}
        urls = [links.get(k) for k in ("tailscale", "public", "lan")]
        urls = [u for u in urls if u]
        if not urls:
            return {"error": "nenhum endereço de rede disponível (Tailscale/rede de casa)"}
        return {"url": urls[0], "others": urls[1:], "single_use": single_use}

    async def file_link(self, path):
        """P45: link para abrir um arquivo na aba Arquivos (sem token: o aparelho ja precisa estar pareado).
        `path` absoluto ou relativo a algum projeto com aba aberta. So arquivos dentro de pastas permitidas."""
        path = (path or "").strip().strip('"').strip("'")
        if not path:
            return {"error": "informe o caminho do arquivo"}
        known = _pf_known_projects()
        allowed = list(PROJECT_FOLDERS) + list(SCAN_ROOTS)
        cand = None
        if os.path.isabs(path):
            cand = path
        else:
            for proj in known:
                try:
                    real = _pf.safe_join(proj, path)
                except _pf.PathDenied:
                    continue
                if os.path.isfile(real):
                    cand = real
                    break
        hit = _pf.locate(cand, known, allowed) if cand else None
        if not hit:
            return {"error": "esse arquivo não está em nenhum projeto liberado"}
        try:
            real = _pf.safe_join(hit[0], hit[1])
        except _pf.PathDenied:
            return {"error": "caminho não permitido"}
        if _file_hidden(real) or not os.path.isfile(real):
            return {"error": "arquivo não encontrado"}
        st, links = await self._http("GET", "/api/mobile-link")
        from urllib.parse import urlsplit, quote
        for k in ("tailscale", "public", "lan"):
            u = (links or {}).get(k) if st == 200 else None
            if u:
                sp = urlsplit(u)
                return {"url": f"{sp.scheme}://{sp.netloc}/?orbita_file={quote(real, safe='')}",
                        "name": os.path.basename(real)}
        return {"error": "nenhum endereço de rede disponível (Tailscale/rede de casa)"}

    # -- P46: ações novas do agente (mesmo fluxo da interface) ----------------------------------
    async def close_tab(self, key):
        """Igual ao botão de fechar da interface: vai para "Fechadas recentemente" e pode ser desfeito."""
        st, r = await self._http("POST", "/api/close", {"key": key})
        if st != 200:
            raise RuntimeError((r or {}).get("error") or f"HTTP {st}")
        return bool((r or {}).get("recoverable"))

    async def reopen_last_closed(self):
        """Reabre a aba fechada mais recente. Devolve o nome, ou None se não houver."""
        st, r = await self._http("POST", "/api/closed/reopen", {}, timeout=60)
        if st == 404:
            return None
        if st != 200:
            raise RuntimeError((r or {}).get("error") or f"HTTP {st}")
        return (r or {}).get("name") or "aba"

    async def rename_tab(self, key, name):
        st, r = await self._http("POST", "/api/rename", {"key": key, "label": name})
        if st != 200:
            raise RuntimeError((r or {}).get("error") or f"HTTP {st}")

    async def files_link(self, project_path):
        """Link para a aba Arquivos de um projeto (o aparelho precisa estar pareado/conectado)."""
        project_path = (project_path or "").strip()
        if not project_path or not os.path.isdir(project_path):
            return {"error": "a pasta do projeto não existe"}
        st, links = await self._http("GET", "/api/mobile-link")
        from urllib.parse import urlsplit, quote
        for k in ("tailscale", "public", "lan"):
            u = (links or {}).get(k) if st == 200 else None
            if u:
                sp = urlsplit(u)
                return {"url": f"{sp.scheme}://{sp.netloc}/?orbita_files={quote(project_path, safe='')}",
                        "name": project_display_name(project_path) or os.path.basename(project_path)}
        return {"error": "nenhum endereço de rede disponível (Tailscale/rede de casa)"}

    async def permission_decide(self, rid, allow):
        if rid not in S.pending:
            return False
        st, _ = await self._http("POST", "/api/permission", {"id": rid, "allow": bool(allow)})
        return st == 200

    async def transcribe(self, data, filename):
        ctype = "audio/ogg" if filename.endswith((".ogg", ".oga")) else "application/octet-stream"
        st, r = await self._http("POST", "/api/transcribe", files={"audio": (filename, data, ctype)}, timeout=180)
        if st != 200:
            raise RuntimeError((r or {}).get("error") or f"transcrição indisponível (HTTP {st})")
        return r.get("text", "")

    def subscribe(self):
        q = asyncio.Queue(maxsize=1000)
        S.subscribers.add(q)
        return q

    def unsubscribe(self, q):
        S.subscribers.discard(q)


def _tg_cli_path():
    path, _origin = _session_cli()          # Brain-P1a: mesmo CLI das sessoes
    if path:
        return path
    found = claude_cli_effective()
    return found["path"] if found else None


_TG_INTERPRETER = _tg.ClaudeInterpreter(_tg_cli_path)


def _tg_agent_factory(bot):
    """P46: agente com memória; usa o gateway Orbita e cai no Claude Code local se ele falhar."""
    # P47: resumo da conversa em segundo plano (o usuário nunca espera por ele); a memória é a do TG (a mesma da interface)
    return _tg_agent.TelegramAgent(bot, _tg_agent.AgentLLM(TG.ai_config, _TG_INTERPRETER.raw), memory=TG.memory, background=True)


TG = _tg.TelegramService(DATA_DIR, OrbitaTgBackend(), _TG_INTERPRETER, agent_factory=_tg_agent_factory)
_og.set_config_provider(lambda: TG.store.get("ai"))


def _tg_admin(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    u = getattr(request.state, "user", None)
    if u and not u.get("is_admin", True):
        return JSONResponse({"error": "apenas administradores"}, status_code=403)
    return None


async def api_telegram_status(request):
    denied = _tg_admin(request)
    if denied:
        return denied
    return JSONResponse(TG.status(), headers={"Cache-Control": "no-store"})


async def _tg_action(request, fn):
    denied = _tg_admin(request)
    if denied:
        return denied
    try:
        body = await request.json()
    except Exception:
        body = {}
    try:
        res = fn(body)
        if asyncio.iscoroutine(res):
            res = await res
        return JSONResponse({"ok": True, **(res or {}), "status": TG.status()})
    except _tg.TgError as e:
        return JSONResponse({"error": str(e), "status": TG.status()}, status_code=400)
    except Exception:
        log.exception("erro na API do Telegram")
        return JSONResponse({"error": "erro interno"}, status_code=500)


async def api_telegram_connect(request):
    return await _tg_action(request, lambda b: TG.connect(b.get("token", "")))


async def api_telegram_disconnect(request):
    # P47: a interface pergunta se apaga a memória junto (padrão: apagar)
    return await _tg_action(request, lambda b: TG.disconnect(delete_memory=b.get("delete_memory", True) is not False))


async def api_telegram_enable(request):
    return await _tg_action(request, lambda b: TG.set_enabled(bool(b.get("enabled"))))


async def api_telegram_pair(request):
    return await _tg_action(request, lambda b: TG.pair())


async def api_telegram_unlink(request):
    return await _tg_action(request, lambda b: TG.unlink(delete_memory=b.get("delete_memory", True) is not False))


async def api_telegram_settings(request):
    return await _tg_action(request, lambda b: TG.update_settings(b))


async def api_telegram_ai_test(request):
    return await _tg_action(request, lambda b: TG.ai_test())


async def api_telegram_test(request):
    return await _tg_action(request, lambda b: TG.send_test())


# ── P47: memória do bot (Configurações > Telegram > Memória). Nunca loga o conteúdo. ──────────
async def api_telegram_memory(request):
    denied = _tg_admin(request)
    if denied:
        return denied
    return JSONResponse(TG.memory_view(), headers={"Cache-Control": "no-store"})


async def api_telegram_memory_export(request):
    denied = _tg_admin(request)
    if denied:
        return denied
    try:
        data = TG.memory_export()
    except _tg.TgError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return JSONResponse(data, headers={"Cache-Control": "no-store",
                                       "Content-Disposition": 'attachment; filename="orbita-memoria.json"'})


async def api_telegram_memory_add(request):
    return await _tg_action(request, lambda b: TG.memory_add(str(b.get("text", ""))))


async def api_telegram_memory_update(request):
    return await _tg_action(request, lambda b: TG.memory_update(b.get("id"), str(b.get("text", ""))))


async def api_telegram_memory_delete(request):
    return await _tg_action(request, lambda b: TG.memory_delete(b.get("id")))


async def api_telegram_memory_clear_history(request):
    return await _tg_action(request, lambda b: TG.memory_clear_history())


async def api_telegram_memory_clear_all(request):
    return await _tg_action(request, lambda b: TG.memory_clear_all())


async def api_telegram_memory_settings(request):
    return await _tg_action(request, lambda b: TG.memory_settings(b))


async def api_telegram_memory_import(request):
    return await _tg_action(request, lambda b: TG.memory_import(b.get("data"), b.get("mode") == "replace"))


# ── Órbita P1.1: motor Claude (diagnostico/atualizacao), estado das execucoes e recuperacao ───────────
_RUNTIME_STATE = {"last_check": 0.0, "latest": "", "latest_error": "", "update": None}


def _offered_model_ids():
    ids = [m["id"] for m in _CLAUDE_MODELS_FALLBACK if "id" in m]
    seen = {_norm_model_id(i) for i in ids}
    return ids + [m["id"] for m in _CATALOG.discovered if _norm_model_id(m["id"]) not in seen]


def _process_alive(key):
    """True/False se da para saber se o processo do CLI desta aba esta vivo; None se nao da."""
    client = S.clients.get(key)
    if not isinstance(client, ClaudeSDKClient):
        return None
    proc = getattr(getattr(client, "_transport", None), "_process", None)
    if proc is None:
        return None
    try:
        return proc.returncode is None
    except Exception:
        return None


def _runtime_snapshot(fresh=False):
    from cw.version import __version__ as _ov
    try:
        from claude_agent_sdk._version import __version__ as _sdkv
    except Exception:
        _sdkv = ""
    eff_path, eff_origin = _session_cli()
    bundled = _sdk_bundled_path()
    ext = claude_cli_effective()
    eff_ver = _cli_version(eff_path, fresh=fresh) if eff_path else ""
    ext_ver = _cli_version(ext["path"], fresh=fresh) if ext else ""
    bundled_ver = _cli_version(bundled, fresh=fresh) if bundled else ""
    models = _rt.compat_matrix(eff_ver, _offered_model_ids(), _LEARNED_MIN)
    bad = [m for m in models if m["status"] == "incompativel"]
    latest = _RUNTIME_STATE["latest"]
    cur_t, lat_t = _rt.parse_version(eff_ver), _rt.parse_version(latest)
    if not eff_path:
        upd = "sem_claude"
    elif not latest:
        upd = "nao_verificado"
    elif cur_t and lat_t and cur_t < lat_t:
        upd = "desatualizado"
    else:
        upd = "em_dia"
    can_update_ext = eff_origin == "externo"
    return {
        "orbita_version": _ov, "sdk_version": _sdkv,
        "os": sys.platform, "arch": __import__("platform").machine(),
        "effective": {"version": eff_ver, "origin": eff_origin or "nenhum",
                      "kind": _rt.path_kind(eff_path), "path": eff_path},
        "external": {"version": ext_ver, "path": ext["path"] if ext else "", "source": ext["source"] if ext else ""},
        "bundled": {"version": bundled_ver, "present": bool(bundled)},
        "differs": bool(ext and bundled and ext_ver != bundled_ver),
        "models": models, "incompatible": [m["model"] for m in bad],
        "update": {"status": upd, "latest": latest, "latest_error": _RUNTIME_STATE["latest_error"],
                   "last_check": _RUNTIME_STATE["last_check"], "last_result": _RUNTIME_STATE["update"]},
        "actions": {
            "update_claude_code": can_update_ext,
            "update_orbita": (eff_origin == "sdk-embutido") or not eff_path,
            "why": ("O Órbita usa o Claude Code instalado neste computador (%s): `claude update` o atualiza." % eff_origin
                    if can_update_ext else
                    "O Órbita usa o Claude Code embutido no próprio aplicativo: só uma nova versão do Órbita o atualiza."
                    if eff_origin == "sdk-embutido" else "Claude Code não encontrado: instale-o ou atualize o Órbita."),
        },
        "active_sessions": sum(1 for k, b in S.busy.items() if b),
        "updating": bool(_RUNTIME_STATE.get("updating")),
    }


async def api_claude_runtime(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    snap = await asyncio.to_thread(_runtime_snapshot, request.query_params.get("fresh") == "1")
    snap["local"] = _is_local_request(request) and not is_server_instance()   # so aqui a UI oferece "Atualizar"
    snap["effective"].pop("path", None)            # nao expoe caminho (so o tipo/origem)
    snap["external"]["path"] = bool(snap["external"]["path"])
    return JSONResponse(snap)


def _fetch_latest_claude_code():
    """Ultima versao publicada do pacote oficial @anthropic-ai/claude-code (registro npm, so leitura)."""
    req = urllib.request.Request("https://registry.npmjs.org/@anthropic-ai/claude-code/latest",
                                 headers={"Accept": "application/json", "User-Agent": "Orbita"})
    with urllib.request.urlopen(req, timeout=12) as r:
        return str(json.loads(r.read().decode("utf-8")).get("version") or "")


async def api_claude_runtime_check(request):
    """Verificar compatibilidade/atualizacoes: re-le as versoes e consulta a ultima versao oficial."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    try:
        _RUNTIME_STATE["latest"] = await asyncio.to_thread(_fetch_latest_claude_code)
        _RUNTIME_STATE["latest_error"] = ""
    except Exception as e:
        _RUNTIME_STATE["latest_error"] = _rt.sanitize(str(e))[:160] or "sem resposta"
    _RUNTIME_STATE["last_check"] = time.time()
    snap = await asyncio.to_thread(_runtime_snapshot, True)
    snap["local"] = _is_local_request(request) and not is_server_instance()
    snap["effective"].pop("path", None)
    snap["external"]["path"] = bool(snap["external"]["path"])
    return JSONResponse(snap)


async def api_claude_runtime_update(request):
    """`claude update` no CLI EXTERNO. Nunca durante sessao ativa, nunca no CLI embutido do app,
    nunca sem confirmacao explicita; nao mexe em login/assinatura."""
    # 1) SO no proprio computador (loopback) e nunca em servidor/VPS: um usuario remoto (celular, Tailscale,
    #    navegador na rede) NAO atualiza o Claude Code da maquina de outra pessoa. 2) administrador local.
    if not await asyncio.to_thread(_strict_local, request):
        return JSONResponse({"error": "A atualização do Claude Code só pode ser feita neste computador, no próprio Órbita.",
                             "code": "local_only"}, status_code=403)
    gate = _admin_gate(request)
    if gate is not None:
        return gate
    body = await _json_body(request)
    if body.get("confirm") is not True:
        return JSONResponse({"error": "confirmação necessária", "code": "confirm_required"}, status_code=400)
    busy_tabs = [k for k, b in S.busy.items() if b]
    if busy_tabs:
        return JSONResponse({"error": "Há %d sessão(ões) em execução. Aguarde terminarem para atualizar." % len(busy_tabs),
                             "code": "sessions_active"}, status_code=409)
    if _RUNTIME_STATE.get("updating"):
        return JSONResponse({"error": "Uma atualização já está em andamento.", "code": "already_updating"}, status_code=409)
    path, origin = _session_cli()
    if origin != "externo" or not path:
        return JSONResponse({"error": "Este Claude Code faz parte do aplicativo: atualize o Órbita (Configurações > Atualizações).",
                             "code": "bundled_runtime"}, status_code=409)
    before = await asyncio.to_thread(_cli_version, path, fresh=True)
    kw = dict(NOWIN) if isinstance(NOWIN, dict) else {}
    # Bloqueia NOVOS envios durante a atualizacao (o preflight consulta a flag) e reconfere sessoes ativas.
    _RUNTIME_STATE["updating"] = True
    try:
        if any(S.busy.values()):
            return JSONResponse({"error": "Uma sessão começou a executar. Tente novamente quando terminar.",
                                 "code": "sessions_active"}, status_code=409)
        r = await asyncio.to_thread(lambda: subprocess.run(
            [path, "update"], capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL, env=_claude_env(), **kw))
        out = _rt.sanitize((r.stdout or r.stderr or "").strip())[-400:]
        ok = r.returncode == 0
    except Exception as e:
        out, ok = _rt.sanitize(str(e))[:300], False
    finally:
        _RUNTIME_STATE["updating"] = False
    after = await asyncio.to_thread(_cli_version, path, True)
    changed = bool(after and after != before)
    _RUNTIME_STATE["update"] = {"ok": ok, "before": before, "after": after, "changed": changed,
                                "output": out, "ts": time.time()}
    log.info("[claude-runtime] update ok=%s %s -> %s", ok, before, after)
    return JSONResponse({"ok": ok, **_RUNTIME_STATE["update"],
                         "note": "Sessões abertas passam a usar a versão nova ao serem retomadas."})


# ── Órbita P1.2: supervisão de execuções, cancelamento confiável e encerramento forçado (cw/exec_recovery.py) ──
from cw import exec_recovery as _er
from cw import exec_journal as _ej
JOURNAL = _ej.Journal(DATA_DIR)
CANCELS = _er.CancelOps()
OWN = _er.Ownership()
_EXEC: dict = {}                  # key -> {started, last_event, ts, reconnects}
RUN_DRIVES: dict = {}             # key -> asyncio.Task do receive_response() em andamento
_FORCE_LOCKS: dict = {}           # key -> asyncio.Lock (um encerramento forçado por vez)
EXEC_POLL_S = 2.0                 # intervalo do vigia do processo durante receive_response()
EXEC_DEAD_GRACE_S = 6.0           # processo morto há mais que isso e sem evento final => encerra a espera
EXEC_STALE_RELEASE_S = 45.0       # processo morto + aba "ocupada" por mais que isso => libera (watchdog)


class _RunAborted(Exception):
    """A execução foi interrompida à força (encerramento forçado/cancelamento do receive_response)."""


def _jr(ev, key, **kw):
    """Diário persistente (sem conteúdo de conversas). Nunca levanta exceção."""
    try:
        e = _EXEC.get(key, {})
        cwd = S.paths.get(key) or ""
        prov = provider_for_key(key)
        f = dict(run=e.get("run"), sess=(key.split("::")[-1] if "::" in key else ""), kh=_ej.key_hash(key),
                 proj=os.path.basename(str(cwd).rstrip("\\/")), prov=prov,
                 model=claude_model_for_key(key) if prov == "claude" else "")
        f.update({k: v for k, v in kw.items() if v is not None})
        JOURNAL.record(ev, **f)
    except Exception:
        log.exception("diário de execuções falhou")


def _journal_startup():
    """Depois de um reinício: execuções sem fim viram `unknown_after_restart` (NUNCA sucesso), filas com mensagens ficam
    RETIDAS e nada é reexecutado. As retenções anteriores também sobrevivem ao reinício."""
    try:
        by_kh = {_ej.key_hash(k): k for k in S.paths}
        prior = JOURNAL.held_keys()
        found = JOURNAL.recover_after_restart()
        for f in found:
            key = by_kh.get(f["kh"])
            if key:
                emit(key, {"type": "sys", "text": "⚠️ O Órbita reiniciou durante uma execução desta aba. O resultado dela é DESCONHECIDO "
                                                   "(pode ter alterado arquivos) e nada foi reexecutado. Confira o projeto antes de repetir."})
                _hold_queue(key, "reinício do Órbita durante a execução")
        for kh, why in prior.items():
            key = by_kh.get(kh)
            if key and S.queues.get(key) and key not in S.queue_hold:
                S.queue_hold[key] = {"reason": why or "recuperação anterior", "since": time.time()}
        return len(found)
    except Exception:
        log.exception("recuperação do diário de execuções falhou")
        return 0


def _jr_cancel(key):
    """Registra o estado atual da operação de cancelamento (uma vez por estado)."""
    op = CANCELS.get(key)
    if op and op.get("_jr") != op["state"]:
        op["_jr"] = op["state"]
        _jr("cancel_state", key, state=op["state"], attempts=op["attempts"], reason=op.get("detail"))


def _exec_begin(key):
    now = time.time()
    e = _EXEC.setdefault(key, {})
    e.update(started=now, last_event="início da execução", ts=now, run="r_" + secrets.token_hex(5), stuck_logged=False)
    _own_record(key)
    _jr("run_start", key, queue=len(S.queues.get(key) or []))


def _exec_end(key, outcome, reason=""):
    e = _EXEC.get(key, {})
    if not e.get("run"):
        return
    dur = (time.time() - e["started"]) if e.get("started") else None
    _jr("run_end", key, outcome=outcome, reason=reason, duration=dur, last_event=e.get("last_event"),
        tool=S.current_tool.get(key) or "", reconnects=e.get("reconnects", 0))
    e.pop("run", None)


def _exec_note(key, ev):
    e = _EXEC.setdefault(key, {})
    e["last_event"], e["ts"] = ev, time.time()


def _cli_pid(key):
    c = S.clients.get(key)
    proc = getattr(getattr(c, "_transport", None), "_process", None) if isinstance(c, ClaudeSDKClient) else None
    try:
        return int(proc.pid) if proc is not None and proc.returncode is None else None
    except Exception:
        return None


def _other_roots(key):
    """Tudo que pertence a OUTRAS abas: raízes, descendentes vivos e processos registrados."""
    out = set()
    table = None
    for k in list(S.clients):
        if k == key:
            continue
        r = _cli_pid(k)
        if r:
            out.add(r)
            if table is None:                 # P1.3: UMA leitura da tabela de processos (antes: uma por aba aberta)
                from cw import lifecycle as _lcm
                table = _lcm._process_table()
            out.update(_lc_descendants(r, table))
    out.update(OWN.all_registered_pids(except_key=key))
    return sorted(out)


def _own_record(key):
    pid = _cli_pid(key)
    if pid:
        try:
            OWN.record(key, pid)
        except Exception:
            log.exception("registro de posse de processos falhou (%s)", key)


async def _await_drive(key, task, poll=None, grace=None):
    """Espera o receive_response(); se o PROCESSO do CLI morrer sem evento final, não fica esperando para sempre."""
    poll = EXEC_POLL_S if poll is None else poll
    grace = EXEC_DEAD_GRACE_S if grace is None else grace
    RUN_DRIVES[key] = task
    dead_since = None
    try:
        while True:
            done, _p = await asyncio.wait({task}, timeout=poll)
            if done:
                break
            if _process_alive(key) is False:
                dead_since = dead_since or time.time()
                if time.time() - dead_since >= grace:
                    _jr("unexpected_exit", key, reason="processo encerrou sem enviar o fim da execução",
                        last_event=_EXEC.get(key, {}).get("last_event"))
                    task.cancel()
                    await asyncio.wait({task}, timeout=3)
                    raise CLIConnectionError("terminated process (o Claude Code encerrou sem enviar o fim da execução)")
            else:
                dead_since = None
        if task.cancelled():
            raise _RunAborted("execução interrompida")
        return task.result()
    finally:
        if RUN_DRIVES.get(key) is task:
            RUN_DRIVES.pop(key, None)
        if not task.done():
            task.cancel()


def _provider_alive(key):
    prov = provider_for_key(key)
    if prov == "claude":
        c = S.clients.get(key)
        if isinstance(c, SuspendedClaude):
            return False                      # suspensa/encerrada pelo Órbita: processo comprovadamente inexistente
        return _process_alive(key)            # None = não dá para saber (ex.: cliente ausente) -> nunca presumir morte
    if prov == "codex":
        return True if S.codex_turns.get(key) is not None else None
    return None


def _exec_tree(key):
    root = _cli_pid(key)
    if not root:
        return None, []
    return root, _lc_descendants(root)


def _lc_descendants(pid, table=None):
    from cw import lifecycle as _lcm
    try:
        return _lcm.descendants(pid, table)
    except Exception:
        return []


def _exec_health(key, detail=False):
    now = time.time()
    busy = bool(S.busy.get(key))
    ex = _EXEC.get(key, {})
    runs = RUNS.for_key(key)
    active_runs = [r for r in runs if r["state"] not in ("done", "failed", "cancelled", "unknown")]
    bg = BG.tasks.get(key, {})
    bg_running = [t for t in bg.values() if t["status"] == "running"]
    bg_lost = [t for t in bg.values() if t["status"] == "lost"]
    acts = [r["updated"] for r in active_runs] + [ex.get("ts") or 0] + [t.get("updated") or 0 for t in bg_running]
    last_act = max(acts or [0]) or None
    alive = _provider_alive(key)
    root, kids = _exec_tree(key)
    op = CANCELS.tick(key, run_active=busy)
    cstate = op["state"] if op else None
    started = ex.get("started") or (min([r["created"] for r in active_runs]) if active_runs else None)
    idle_s = (now - last_act) if last_act else None
    cur_tool = S.current_tool.get(key) or ""
    cls = _er.classify(busy, alive, idle_s, cancel_state=cstate, has_tool=bool(cur_tool),
                       bg_running=len(bg_running), children_alive=len(kids))
    prov = provider_for_key(key)
    cap = _er.force_capability() if (detail and prov == "claude") else None
    force_ok = prov == "claude" and (cap is None or cap["ok"])
    plan = OWN.plan(key, root, exclude=_other_roots(key)) if (prov == "claude" and (detail or busy or bg_running)) \
        else {"owned": [], "unproven": [], "preserved": []}
    orphans = [o for o in plan["owned"] if not o.get("root") and o["pid"] not in set(kids)]
    held = S.queue_hold.get(key)
    out = {
        "key": key, "now": now, "provider": provider_for_key(key), "busy": busy, **cls,
        "status_label": _er.STATUS_LABEL.get(cls["status"], cls["status"]),
        "started_at": started, "duration_s": (now - started) if (busy and started) else None,
        "last_activity_at": last_act, "idle_s": idle_s,
        "last_event": ex.get("last_event") or "", "current_tool": cur_tool,
        "bg_running": len(bg_running), "bg_orphans": len(bg_lost) + (len(bg_running) if alive is False else 0),
        "bg_total": len(bg),
        "process": {"alive": alive, "pid": root, "children_alive": len(kids), "orphans": len(orphans)},
        "connection": "backend ativo (a conexão SSE é monitorada pelo navegador)",
        "reconnects": ex.get("reconnects", 0),
        "cancel": _force_gate_cancel(_er.CancelOps.public(op, now), force_ok),
        "cancel_supported": prov in ("claude", "codex"),
        "queue": {"pending": len(S.queues.get(key) or []), "held": bool(held),
                  "held_reason": (held or {}).get("reason", "")},
        "pending_runs": len(active_runs),
        "force": {"supported": force_ok, "provider": prov,
                  "reason": ("" if force_ok else (("indisponível nesta plataforma: " + cap["reason"]) if (cap and prov == "claude")
                                                  else "só existe para sessões Claude")),
                  "allowed": bool(force_ok and (busy or plan["owned"] or bg_running)),
                  "preserved": [{"pid": x["pid"], "name": x["name"], "reason": x["reason"]} for x in plan.get("preserved", [])],
                  "owned": [{"pid": o["pid"], "name": o["name"], "proof": o["proof"]} for o in plan["owned"]],
                  "unproven": [{"pid": u["pid"], "reason": u["reason"]} for u in plan["unproven"]]},
        "note": "Interromper uma execução NÃO desfaz alterações que ela já fez nos arquivos.",
    }
    if not force_ok:
        out["recommend"] = [r for r in out["recommend"] if r != "force"]
    return out


def _force_gate_cancel(c, force_ok):
    if c is not None and not force_ok:
        c = dict(c, force_available=False)
    return c


async def _cancel_worker(key, op):
    """Cancelamento cooperativo com prazos. NÃO marca a execução como cancelada: quem confirma é o fim real da execução."""
    try:
        _deny_pending(key)
        client = S.clients.get(key)
        CANCELS.mark_interrupting(key)
        ok, detail = True, ""
        try:
            if provider_for_key(key) == "codex":
                turn = S.codex_turns.get(key)
                if turn is not None:
                    await asyncio.wait_for(turn.interrupt(), timeout=CANCELS.interrupt_timeout)
            elif isinstance(client, ClaudeSDKClient):
                await asyncio.wait_for(client.interrupt(), timeout=CANCELS.interrupt_timeout)
            else:
                ok, detail = False, "não há processo desta aba para interromper"
        except Exception as e:  # noqa: BLE001
            ok, detail = False, "o pedido de interrupção falhou ou não respondeu (%s)" % type(e).__name__
            log.warning("interrupt sem resposta (%s): %r", key, e)
        CANCELS.mark_interrupt_returned(key, ok, detail)
        # Sem processo para responder: nada vai terminar a execução sozinho -> resultado desconhecido, libera a aba.
        if not ok and provider_for_key(key) == "claude" and _provider_alive(key) is False and S.busy.get(key):
            _release_busy(key, "unknown", "processo ausente ao cancelar")
            CANCELS.finish(key, _er.UNKNOWN, "não havia processo vivo para confirmar o cancelamento")
    except Exception:
        log.exception("worker de cancelamento falhou (%s)", key)
    finally:
        # Acompanha os prazos até a operação terminar (cancelada ou com encerramento forçado disponível).
        for _ in range(int((CANCELS.interrupt_timeout + CANCELS.wait_grace) / 1) + 5):
            cur = CANCELS.tick(key, run_active=bool(S.busy.get(key)))
            if cur is None or cur["state"] in (_er.CANCEL_TERMINAL + (_er.FORCE_AVAILABLE,)):
                break
            await asyncio.sleep(1.0)
        cur = CANCELS.get(key)
        _jr_cancel(key)
        if cur and cur["state"] == _er.CANCELLED:
            for r in RUNS.active_for_key(key):
                _run_state(key, r["msg_id"], "cancelled")
            emit(key, {"type": "sys", "text": "⏹ Execução cancelada."})
        elif cur and cur["state"] == _er.FORCE_AVAILABLE:
            broadcast({"type": "exec_cancel", "key": key, "cancel": _er.CancelOps.public(cur)})
            emit(key, {"type": "sys", "text": "⚠️ O agente não respondeu ao cancelamento. Use “Forçar encerramento desta execução” (só esta aba)."})


def _release_busy(key, run_state="unknown", why=""):
    """Libera a aba (sem apagar histórico). As execuções ativas viram `unknown`: nunca são repetidas sozinhas."""
    RUNS.finish_key(key, run_state)
    _exec_end(key, "unknown" if run_state != "cancelled" else "cancelled", why)
    S.busy[key] = False
    S.current_tool.pop(key, None)
    for ev in BG.reconcile(key, _provider_alive(key)):
        broadcast(dict(ev, key=key))
    broadcast(_bg_state_event(key))
    if key in _PENDING_END and not BG.active(key) and key not in _IDLE_LISTENERS:
        _in_loop(lambda: _resolve_pending(key, interrupted="forced"))
    broadcast({"type": "busy", "busy": False, "key": key})
    log.info("aba liberada (%s): %s", why, key)


def _hold_queue(key, reason):
    if S.queues.get(key):
        S.queue_hold[key] = {"reason": reason, "since": time.time()}
        _jr("queue_hold", key, reason=reason, queue=len(S.queues.get(key) or []))
        _queue_broadcast(key)


async def _destructive_gate(request):
    """Encerramento forçado e encerramento de processo órfão: só administrador, mesma origem, nunca por cliente interno
    (Telegram/gateway) e — com o token legado (id 0) — só no próprio computador. Pelo celular: aparelho pareado (login)."""
    if request.headers.get("x-orbita-internal"):
        return JSONResponse({"error": "Esta ação não está disponível por este canal (Telegram/integrações).", "code": "internal_client"}, status_code=403)
    u = _req_user(request)
    if not u.get("is_admin"):
        return JSONResponse({"error": "Apenas o administrador pode encerrar processos.", "code": "admin_only"}, status_code=403)
    if not _same_origin(request):
        return JSONResponse({"error": "origem não permitida", "code": "bad_origin"}, status_code=403)
    if u.get("id") == 0 and not await asyncio.to_thread(_strict_local, request):
        return JSONResponse({"error": "Pelo celular, entre com um aparelho pareado (login) ou faça isto no computador.",
                             "code": "device_not_authorized"}, status_code=403)
    return None


async def api_exec_health(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    if key not in S.paths:
        return JSONResponse({"error": "sessão não encontrada", "code": "session_not_found"}, status_code=404)
    return JSONResponse(await asyncio.to_thread(_exec_health, key, True))


async def api_exec_cancel(request):
    """Pede o cancelamento (cooperativo, com prazos). Idempotente: cliques repetidos devolvem a MESMA operação."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await _json_body(request)
    key = str(body.get("key") or "").strip()
    if not key and body.get("path"):
        key = norm(str(body.get("path")))
    if not key or key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=400)
    busy = bool(S.busy.get(key))
    if provider_for_key(key) not in ("claude", "codex"):
        return JSONResponse({"error": "Este provedor não oferece cancelamento seguro. Aguarde terminar ou feche a aba.",
                             "code": "unsupported_provider"}, status_code=409)
    # P10.1.17: identidade da execução. Com `msg_id`, um clique atrasado NÃO cancela uma execução mais nova da aba
    # (corrida com término natural + novo envio): responde "já terminou" e não toca em nada.
    want_run = str(body.get("msg_id") or "").strip()
    if want_run and busy and not any(r.get("msg_id") == want_run for r in RUNS.active_for_key(key)):
        return JSONResponse({"ok": True, "note": "Essa execução já terminou; nada foi cancelado.", "cancel": None, "stale_run": True})
    acted = _deny_pending(key)
    if not busy and not acted and not CANCELS.active(key):
        return JSONResponse({"ok": True, "note": "Nada em execução.", "cancel": None})
    op, created = CANCELS.request(key)
    if created:
        _jr("cancel_request", key, attempts=1)
        _lk = S.send_locks.get(key)
        if S.clients.get(key) is None and not (_lk is not None and _lk.locked()):   # sem processo e sem execução em curso
            _release_busy(key, "unknown", "cancelamento sem processo")
            CANCELS.mark_interrupt_returned(key, False)
            CANCELS.finish(key, _er.UNKNOWN, "a aba não tinha processo; execução marcada como desconhecida")
        else:
            asyncio.create_task(_cancel_worker(key, op))
        broadcast({"type": "exec_cancel", "key": key, "cancel": _er.CancelOps.public(op)})
    return JSONResponse({"ok": True, "created": created, "cancel": _er.CancelOps.public(CANCELS.get(key))})


async def _do_force(key):
    """Encerramento forçado SÓ desta execução. Devolve o resultado (inclusive do que NÃO foi encerrado e por quê)."""
    lock = _FORCE_LOCKS.setdefault(key, asyncio.Lock())
    if lock.locked():                                   # clique duplicado: nunca uma segunda operação concorrente
        return {"ok": False, "in_progress": True, "released": False, "killed": [], "survivors": [], "unproven": [],
                "error": "Já existe um encerramento forçado em andamento para esta execução."}
    async with lock:
        # Revalida DENTRO da operação: a execução pode ter terminado sozinha (corrida conclusão x encerramento).
        h = await asyncio.to_thread(_exec_health, key, True)
        was_busy = bool(S.busy.get(key))
        if not (was_busy or h["bg_running"] or h["process"]["orphans"]):
            return {"ok": True, "noop": True, "released": True, "killed": [], "survivors": [], "unproven": [],
                    "note": "A execução já terminou por conta própria; nada foi encerrado."}
        root = _cli_pid(key)
        if was_busy:
            _EXEC.setdefault(key, {})["forced"] = True
        res = await asyncio.to_thread(OWN.force_kill, key, root, _other_roots(key), 3.0, time.sleep, None, not was_busy)
        _jr("force", key, killed=len(res["killed"]), survivors=len(res["survivors"]),
            orphans=h["process"]["orphans"], reason="com a aba ocupada" if was_busy else "só órfãos; a sessão ociosa foi preservada")
        if not was_busy:                                # execução já tinha terminado: NÃO derruba o Claude da aba
            return {"ok": not res["survivors"], "released": True, **res}
        for t in (RUN_DRIVES.get(key), _IDLE_LISTENERS.get(key)):
            if t is not None and not t.done():
                t.cancel()
        client = S.clients.get(key)
        if isinstance(client, ClaudeSDKClient):
            try:
                await asyncio.wait_for(client.disconnect(), timeout=5)
            except BaseException:  # noqa: BLE001
                log.warning("disconnect após encerramento forçado falhou (%s)", key)
        root_dead = (root is None) or (root not in res["survivors"])
        if root_dead:
            S.clients[key] = SuspendedClaude("forced")     # volta sozinho (resume) na próxima mensagem
            for _ in range(50):                            # o `finally` da execução libera o lock/UPDATE_GATE
                if not S.busy.get(key):
                    break
                await asyncio.sleep(0.1)
            if S.busy.get(key) or (S.send_locks.get(key) and S.send_locks[key].locked()):
                log.warning("execução não largou o lock após o encerramento forçado (%s); abandonando o lock", key)
                S.send_locks[key] = asyncio.Lock()
                _release_busy(key, "unknown", "encerramento forçado")
            else:
                RUNS.finish_key(key, "unknown")
                for ev in BG.reconcile(key, False):
                    broadcast(dict(ev, key=key))
                broadcast(_bg_state_event(key))
            CANCELS.finish(key, _er.UNKNOWN, "encerramento forçado")
            _jr_cancel(key)
            _hold_queue(key, "execução encerrada à força")
            emit(key, {"type": "sys", "text": "⛔ Execução encerrada à força (só esta aba). Interromper NÃO desfaz alterações que ela já fez; "
                                               "confira o projeto. Nada foi reenviado e a fila está retida até você decidir."})
            broadcast({"type": "busy", "busy": False, "key": key})
        return {"ok": root_dead and not res["survivors"], "released": root_dead, **res}


async def api_exec_force(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await _json_body(request)
    key = str(body.get("key") or "").strip()
    if key not in S.paths:
        return JSONResponse({"error": "sessão não encontrada", "code": "session_not_found"}, status_code=404)
    _g = await _destructive_gate(request)
    if _g is not None:
        return _g
    if body.get("confirm") is not True:
        return JSONResponse({"error": "confirmação necessária", "code": "confirm_required"}, status_code=400)
    if provider_for_key(key) != "claude":
        return JSONResponse({"error": "O encerramento forçado só está disponível para sessões Claude. Use Parar.",
                             "code": "unsupported_provider"}, status_code=409)
    _cap = await asyncio.to_thread(_er.force_capability)
    if not _cap["ok"]:
        return JSONResponse({"error": "Encerramento forçado indisponível nesta plataforma: " + _cap["reason"],
                             "code": "platform_unsupported"}, status_code=409)
    h = await asyncio.to_thread(_exec_health, key, True)
    if not h["force"]["allowed"]:
        return JSONResponse({"ok": True, "note": "Não há execução nem processos desta aba para encerrar."})
    res = await _do_force(key)
    return JSONResponse({**res, "health": await asyncio.to_thread(_exec_health, key, True)},
                        status_code=200 if res["ok"] else (409 if res.get("in_progress") else 207))


async def api_exec_kill_orphan(request):
    """Encerra UM processo órfão, só se a posse for comprovada (mesma prova do encerramento forçado). Confirmação obrigatória."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    _g = await _destructive_gate(request)
    if _g is not None:
        return _g
    body = await _json_body(request)
    key = str(body.get("key") or "").strip()
    if key not in S.paths or provider_for_key(key) != "claude":
        return JSONResponse({"error": "sessão não encontrada ou sem suporte", "code": "session_not_found"}, status_code=404)
    if body.get("confirm") is not True:
        return JSONResponse({"error": "confirmação necessária", "code": "confirm_required"}, status_code=400)
    try:
        pid = int(body.get("pid"))
    except (TypeError, ValueError):
        return JSONResponse({"error": "pid inválido"}, status_code=400)
    cap = await asyncio.to_thread(_er.force_capability)
    if not cap["ok"]:
        return JSONResponse({"error": "Indisponível nesta plataforma: " + cap["reason"], "code": "platform_unsupported"}, status_code=409)
    root = _cli_pid(key)
    pl = await asyncio.to_thread(OWN.plan, key, root, _other_roots(key))
    tgt = next((o for o in pl["owned"] if o["pid"] == pid), None)
    if tgt is None or tgt.get("root"):
        return JSONResponse({"error": "Não é possível comprovar que este processo pertence só a esta execução. Nada foi encerrado.",
                             "code": "ownership_not_proven"}, status_code=409)
    res = await asyncio.to_thread(OWN.force_kill, key, root, _other_roots(key), 3.0, time.sleep, pid)
    _jr("force_kill_orphan", key, killed=len(res["killed"]), survivors=len(res["survivors"]), reason="processo órfão individual")
    return JSONResponse({"ok": res["verified"] and bool(res["killed"]), **res}, status_code=200 if res["verified"] else 207)


async def api_exec_incidents(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    inc = await asyncio.to_thread(JOURNAL.incidents)
    return JSONResponse({"incidents": inc, "retention_days": _ej.RETENTION_DAYS, "max": _ej.MAX_INCIDENTS,
                         "corrupt_lines": JOURNAL.corrupt_lines, "force": await asyncio.to_thread(_er.force_capability)})


async def api_exec_incidents_diagnostic(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse({"text": await asyncio.to_thread(JOURNAL.diagnostic_text)})


async def api_bg_task_dismiss(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await _json_body(request)
    key, tid = str(body.get("key") or "").strip(), str(body.get("id") or "").strip()
    if not BG.dismiss(key, tid):
        return JSONResponse({"error": "tarefa não encontrada ou ainda rodando"}, status_code=404)
    broadcast(_bg_state_event(key))
    return JSONResponse({"ok": True, "removed_from_list_only": True,
                         "note": "A tarefa foi removida da lista. Isto NÃO encerra nenhum processo."})


async def api_queue_hold_release(request):
    """O usuário decide: `continue` libera a fila retida; `discard` descarta os itens (nada é executado sozinho)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await _json_body(request)
    key, action = str(body.get("key") or "").strip(), str(body.get("action") or "continue")
    if key not in S.paths:
        return JSONResponse({"error": "aba nao encontrada"}, status_code=404)
    if S.queue_hold.pop(key, None) is not None:
        _jr("queue_release", key, reason=action)
    if action == "discard":
        S.queues.pop(key, None)
        _queue_persist_and_sync(key)
    else:
        _queue_broadcast(key)
    return JSONResponse({"ok": True, "queue": S.queues.get(key, [])})


async def api_queue_edit(request):
    """Edita o texto de um item AINDA NÃO EXECUTADO da fila (preserva id/ordem; sem duplicar)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await _json_body(request)
    key, item_id = str(body.get("key") or "").strip(), str(body.get("id") or "").strip()
    text = str(body.get("text") or "").strip()
    if not text:
        return JSONResponse({"error": "texto vazio"}, status_code=400)
    for it in S.queues.get(key, []):
        if it.get("id") == item_id:
            it["text"], it["edited_at"] = text, time.time()
            _queue_persist_and_sync(key)
            return JSONResponse({"ok": True, "queue": S.queues.get(key, [])})
    return JSONResponse({"error": "item não está mais na fila (já executado ou removido)"}, status_code=404)


async def _exec_monitor_once():
    """Mantém o estado coerente com a realidade: registra posse de processos, sincroniza tarefas em 2º plano e libera
    abas 'ocupadas' cujo processo já não existe (nunca mata nada)."""
    now = time.time()
    try:
        _reap_orphan_runs()
    except Exception:
        log.exception("reaper de envios órfãos falhou")
    for key in list(S.paths):
        try:
            alive = _provider_alive(key)
            if provider_for_key(key) == "claude" and alive:
                await asyncio.to_thread(_own_record, key)
            if S.busy.get(key) and _EXEC.get(key, {}).get("run"):
                h = await asyncio.to_thread(_exec_health, key)
                JOURNAL.heartbeat(key, last_event=h["last_event"], tool=h["current_tool"], children=h["process"]["children_alive"],
                                  orphans=h["process"]["orphans"], bg_running=h["bg_running"], bg_lost=h["bg_orphans"],
                                  queue=h["queue"]["pending"], state=(h["cancel"] or {}).get("state") or h["status"],
                                  alive={True: "sim", False: "nao", None: "?"}[alive], idle=h["idle_s"], duration=h["duration_s"],
                                  run=_EXEC[key]["run"], sess=key.split("::")[-1], prov=provider_for_key(key))
                if h["status"] == "possibly_stuck" and not _EXEC[key].get("stuck_logged"):
                    _EXEC[key]["stuck_logged"] = True
                    _jr("stuck", key, reason=h["reason"], idle=h["idle_s"], duration=h["duration_s"])
            tasks = BG.tasks.get(key)
            if tasks and any(t["status"] == "running" for t in tasks.values()):
                client = S.clients.get(key)
                dead = (alive is False) or isinstance(client, SuspendedClaude)
                for ev in BG.reconcile(key, False if dead else alive):
                    _jr("bg_lost", key, reason="processo do Claude terminou")
                    broadcast(dict(ev, key=key))
                    emit(key, {"type": "sys", "text": "⚠️ Tarefa em segundo plano perdida (o processo do Claude terminou): %s" % ev["task"]["description"]})
                broadcast(_bg_state_event(key))
            if S.busy.get(key) and alive is False:
                since = _EXEC.setdefault(key, {}).setdefault("dead_since", now)
                if now - since >= EXEC_STALE_RELEASE_S and not RUN_DRIVES.get(key):
                    _jr("unexpected_exit", key, reason="processo morto com a aba ocupada", last_event=_EXEC.get(key, {}).get("last_event"))
                    _release_busy(key, "unknown", "processo morto sem evento final")
                    _hold_queue(key, "execução com resultado desconhecido")
                    emit(key, {"type": "sys", "text": "⚠️ O processo do Claude terminou sem avisar. A aba foi liberada; o resultado da execução é desconhecido e nada foi repetido."})
            else:
                _EXEC.get(key, {}).pop("dead_since", None)
        except Exception:
            log.exception("monitor de execuções falhou (%s)", key)


async def _exec_monitor_loop():
    while True:
        await asyncio.sleep(15)
        await _exec_monitor_once()


def _runs_payload(key):
    busy = bool(S.busy.get(key))
    runs = RUNS.for_key(key)
    last_act = max([r["updated"] for r in runs] or [0])
    why = _stuck_reason(busy, last_act, time.time(), _process_alive(key))
    return {"key": key, "known": key in S.paths, "busy": busy, "stuck": why,
            "process_alive": _process_alive(key), "runs": runs,
            "pending": [r for r in runs if r["state"] in ("received", "queued", "running", "waiting_tool", "compacting")]}


def _send_state_payload(key):
    """Diagnóstico LEVE do envio (só memória: nada de sondar processos, disco ou rede): sobrevive a uma recuperação travada."""
    lk = S.send_locks.get(key)
    st = SEND_STAGE.get(key)
    now = time.time()
    return {"key": key, "known": key in S.paths, "busy": bool(S.busy.get(key)),
            "lock_held": bool(lk is not None and lk.locked()),
            "stage": ({"stage": st["stage"], "label": st["label"], "since_s": int(now - st["since"]), "msg_id": st["msg_id"]} if st else None),
            "queue_len": len(S.queues.get(key) or []), "queue_held": S.queue_hold.get(key),
            "runs": [dict(r, age_s=int(now - r["created"]), cancellable=r["state"] in ("received", "queued"))
                     for r in RUNS.for_key(key, 12)],
            "stage_timeout_s": SEND_STAGE_TIMEOUT_S, "now": now}


async def api_send_state(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    return JSONResponse(_send_state_payload((request.query_params.get("key") or "").strip()))


async def api_run_cancel(request):
    """Cancela uma mensagem que AINDA NÃO começou (recebida/na fila/preparando). Devolve o texto: nada se perde.
    Se já começou, recusa e aponta o "Parar" (cancelamento confiável de execução)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await _json_body(request)
    key, mid = str(body.get("key") or "").strip(), str(body.get("msg_id") or "").strip()
    rec = RUNS.get(mid)
    if rec is None or rec["key"] != key:
        return JSONResponse({"ok": False, "code": "unknown_run", "error": "Mensagem não encontrada neste Órbita."}, status_code=404)
    if rec["state"] not in ("received", "queued"):
        return JSONResponse({"ok": False, "code": "already_started" if rec["state"] not in ("done", "failed", "cancelled", "unknown") else "already_finished",
                             "state": rec["state"],
                             "error": "Esta mensagem já começou ou terminou; para interromper use \"Parar\"." }, status_code=409)
    meta = SEND_META.get(mid) or {}
    t = SEND_TASKS.get(mid)
    _run_state(key, mid, "cancelled", "cancelled_by_user")        # antes do cancel: a tarefa não "ressuscita" a execução
    if t is not None and not t.done():
        t.cancel()
    _jr("send_cancel", key, reason="cancelada antes de iniciar", run=mid)
    return JSONResponse({"ok": True, "state": "cancelled", "text": meta.get("text", ""), "attachments": meta.get("attachments", [])})


def _reap_orphan_runs():
    """Rede de segurança: execução 'recebida/na fila' SEM tarefa viva e sem estar esperando (há > SEND_ORPHAN_AFTER_S) jamais
    iniciará (estado só vira 'running' dentro da tarefa). Fecha como falha explícita; nada foi executado, nada é repetido."""
    now, n = time.time(), 0
    for r in RUNS.pending_unstarted():
        t = SEND_TASKS.get(r["msg_id"])
        if (t is None or t.done()) and now - r["updated"] > SEND_ORPHAN_AFTER_S:
            _fail_prestart(r["key"], r["msg_id"], "orphan_pending",
                           "Uma mensagem ficou sem executor e não foi iniciada. Nada foi executado; envie de novo se ainda precisar.")
            n += 1
    return n


async def api_runs(request):
    """Estado REAL das mensagens/execucoes de uma aba (o navegador consulta ao reconectar)."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    return JSONResponse(_runs_payload(key))


def _session_diag_text(key):
    snap = _runtime_snapshot()
    pl = _runs_payload(key)
    last = pl["runs"][-1] if pl["runs"] else {}
    le = _LAST_ERROR.get(key) or {}
    q = (S.queues.get(key) if hasattr(S, "queues") else None) or []
    info = {
        "orbita_version": snap["orbita_version"], "os": snap["os"], "arch": snap["arch"],
        "sdk_version": snap["sdk_version"], "cli_version": snap["effective"]["version"],
        "cli_origin": snap["effective"]["origin"], "model": claude_model_for_key(key),
        "connection": "backend ativo (SSE gerenciado pelo navegador)",
        "session_state": ("ocupada" if pl["busy"] else "ociosa") + (" / travada: " + pl["stuck"] if pl["stuck"] else "")
                         + (" / processo vivo" if pl["process_alive"] else " / processo morto" if pl["process_alive"] is False else ""),
        "queue": len(q) if isinstance(q, list) else 0, "queue_pending": len(pl["pending"]),
        "run_id": last.get("run_id", ""), "run_state": last.get("state", ""),
        "last_error_kind": le.get("kind", ""), "last_error": le.get("details", ""),
        "compat": {m["model"]: m["status"] for m in snap["models"] if m["model"] == claude_model_for_key(key)},
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "execucao": _er.build_exec_diag_lines(_exec_health(key)),
        "cancelamentos": [{"estado": h["state"], "em": time.strftime("%H:%M:%S", time.localtime(h["at"]))}
                          for h in ((_er.CancelOps.public(CANCELS.get(key)) or {}).get("history") or [])],
    }
    return _rt.build_session_diagnostic(info)


async def api_session_diagnostic(request):
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    key = (request.query_params.get("key") or "").strip()
    if key not in S.paths:
        return JSONResponse({"error": "sessão não encontrada", "code": "session_not_found"}, status_code=404)
    return JSONResponse({"text": await asyncio.to_thread(_session_diag_text, key)})


async def api_session_recover(request):
    """Recuperar sessao. action=inspect (padrao, so leitura) | reconnect | cancel (exige confirm) | draft.
    Nunca reenvia mensagens, nunca apaga historico, nunca mata processos que nao sejam o desta aba."""
    if not authed(request):
        return JSONResponse({"error": "forbidden"}, status_code=403)
    body = await _json_body(request)
    key = str(body.get("key") or "").strip()
    action = str(body.get("action") or "inspect")
    if key not in S.paths:
        return JSONResponse({"error": "sessão não encontrada", "code": "session_not_found"}, status_code=404)
    pl = _runs_payload(key)
    if action in ("inspect", "recheck"):
        pf = await _runtime_preflight(key)
        opts = []
        if pf:
            opts.append({"id": "update_runtime", "label": "Atualizar o Claude Code", "kind": pf["kind"]})
        hl = await asyncio.to_thread(_exec_health, key, True)
        opts.append({"id": "recheck", "label": "Verificar novamente"})
        if pl["busy"] and hl["cancel_supported"]:
            opts.append({"id": "cancel", "label": "Solicitar cancelamento", "needs_confirm": True})
        if hl["force"]["allowed"] and (pl["busy"] or hl["bg_running"] or hl["process"]["orphans"]):   # só provedores/plataformas com suporte real
            opts.append({"id": "force", "label": "Forçar encerramento desta execução", "needs_confirm": True,
                         "recommended": hl["status"] in (_er.ST_STUCK, _er.ST_UNKNOWN)})
        if pl["busy"] and hl["status"] in (_er.ST_DEAD, _er.ST_UNKNOWN) and hl["provider"] == "claude":
            opts.append({"id": "recover_state", "label": "Recuperar estado da sessão (libera a aba; resultado desconhecido)",
                         "needs_confirm": True})
        if pl["process_alive"] is False or not pl["busy"]:
            opts.append({"id": "reconnect", "label": "Retomar a conversa (mantém o histórico)"})
        opts.append({"id": "draft", "label": "Criar sessão de recuperação com contexto revisado por você"})
        le = _LAST_ERROR.get(key) or {}
        return JSONResponse({"ok": True, **pl, "health": hl, "incompatible": pf, "last_error_kind": le.get("kind", ""),
                             "options": opts,
                             "warning": ("Há execuções com resultado desconhecido: podem ter alterado arquivos. "
                                         "O Órbita NÃO as repete sozinho.") if any(
                                 r["state"] in ("unknown", "failed") for r in pl["runs"]) or pl["pending"] else ""})
    if action == "reconnect":
        if pl["busy"] and pl["process_alive"]:
            return JSONResponse({"error": "A sessão ainda está em execução. Cancele-a primeiro.", "code": "still_running"}, status_code=409)
        pf = await _runtime_preflight(key)
        if pf:
            return JSONResponse({"error": pf["message"], "code": pf["kind"], "next_step": pf["next_step"]}, status_code=409)
        RUNS.finish_key(key, "unknown")
        S.busy[key] = False
        broadcast({"type": "busy", "busy": False, "key": key})
        client = await _reconnect_client(key)
        if client is None:
            return JSONResponse({"error": "Não foi possível retomar. O histórico continua preservado.", "code": "reconnect_failed"}, status_code=502)
        emit(key, {"type": "sys", "text": "♻️ Sessão retomada. Nenhuma mensagem foi reenviada; envie de novo se precisar."})
        return JSONResponse({"ok": True, **_runs_payload(key)})
    if action in ("cancel", "force", "recover_state"):
        if body.get("confirm") is not True:
            return JSONResponse({"error": "confirmação necessária", "code": "confirm_required"}, status_code=400)
        if action == "cancel":
            if not pl["busy"] and not CANCELS.active(key):
                return JSONResponse({"ok": True, "note": "Nada em execução."})
            op, created = CANCELS.request(key)
            if created and _provider_alive(key) is False:
                # processo já inexistente: nada para esperar; a execução nunca vai concluir
                _deny_pending(key)
                _release_busy(key, "cancelled", "cancelamento com processo morto")
                CANCELS.mark_interrupt_returned(key, False)
                CANCELS.finish(key, _er.UNKNOWN, "o processo já não existia; resultado da execução desconhecido")
                _hold_queue(key, "execução com resultado desconhecido")
                emit(key, {"type": "sys", "text": "⏹ Execução cancelada pela recuperação de sessão. Confira o projeto antes de repetir."})
            elif created:
                asyncio.create_task(_cancel_worker(key, op))
            return JSONResponse({"ok": True, "cancel": _er.CancelOps.public(CANCELS.get(key)),
                                 "health": await asyncio.to_thread(_exec_health, key, True)})
        if action == "force":
            _g = await _destructive_gate(request)
            if _g is not None:
                return _g
            if provider_for_key(key) != "claude":
                return JSONResponse({"error": "O encerramento forçado só está disponível para sessões Claude.", "code": "unsupported_provider"}, status_code=409)
            if not _er.force_capability()["ok"]:
                return JSONResponse({"error": "Encerramento forçado indisponível nesta plataforma: " + _er.force_capability()["reason"],
                                     "code": "platform_unsupported"}, status_code=409)
            res = await _do_force(key)
            return JSONResponse({**res, "health": await asyncio.to_thread(_exec_health, key, True)},
                                status_code=200 if res["ok"] else 207)
        # recover_state: só quando o processo não existe (ou não dá para confirmar); NUNCA com processo vivo.
        if provider_for_key(key) != "claude":
            return JSONResponse({"error": "A recuperação de estado só existe para sessões Claude. Feche e reabra a aba (o histórico é preservado).", "code": "unsupported_provider"}, status_code=409)
        if _provider_alive(key) is True:
            return JSONResponse({"error": "O processo ainda está vivo. Use Solicitar cancelamento ou Forçar encerramento.", "code": "process_alive"}, status_code=409)
        _jr("recovered", key, reason="recuperação de estado pelo usuário")
        _release_busy(key, "unknown", "recuperação de estado")
        _hold_queue(key, "execução com resultado desconhecido")
        emit(key, {"type": "sys", "text": "♻️ Estado da sessão recuperado. O resultado da última execução é desconhecido: confira o projeto. Nada foi reenviado."})
        return JSONResponse({"ok": True, **_runs_payload(key), "health": await asyncio.to_thread(_exec_health, key, True)})
    if action == "draft":
        # Rascunho para o USUARIO revisar (nada e' enviado nem truncado em silencio: informa o corte).
        turns = [i for i in S.transcripts.get(key, []) if i.get("type") in ("user", "assistant")]
        recent = turns[-(CONTEXT_REPLAY_TURNS * 2):]
        lines = ["[Contexto da sessão anterior — revisado pelo usuário]"]
        for i in recent:
            t = i.get("text", "")
            lines.append("%s: %s" % ("Usuário" if i.get("type") == "user" else "Assistente",
                                     t if len(t) <= 1500 else t[:1500] + " […cortado: texto completo no histórico]"))
        return JSONResponse({"ok": True, "draft": "\n".join(lines), "total_turns": len(turns), "included_turns": len(recent),
                             "note": "Revise e edite antes de colar numa nova sessão. O histórico original não foi alterado."})
    return JSONResponse({"error": "ação desconhecida"}, status_code=400)



# ── P10.1: Órbita Brain (conversa master por projeto + base de conhecimento externa) ────────────
# Módulos puros em cw/obrain/. Aqui só a cola: motor Claude sem ferramentas, lista de projetos e permissões.
from cw.obrain import engine as _obe, routes as _obroutes, service as _obsvc
import tempfile as _obtmp


_OB_GATE = _GatedSem(2)


def _obrain_projects():
    """Projetos abertos agora (abas). O histórico persistente é somado pelo cadastro do Brain (P10.1.7)."""
    seen, out = set(), []
    for p in list(S.paths.values()):
        n = norm(p)
        if n not in seen:
            seen.add(n)
            out.append({"path": p, "name": _brain_name_default(p)})
    return sorted(out, key=lambda x: x["name"].lower())


_OB_HIST_CACHE = {"t": 0.0, "v": [], "k": None}


def _obrain_history_projects():
    """Projetos vistos no histórico de sessões (sem aba aberta): alimentam o cadastro do Brain; só pastas permitidas aqui.
    Chamado numa THREAD (nunca no event loop); resultado em cache por 5 s para não repetir a varredura a cada consulta da barra lateral."""
    now = time.monotonic()
    k = (id(S.session_meta), len(S.session_meta), tuple(_allowed_open_roots()))
    if _OB_HIST_CACHE["k"] == k and now - _OB_HIST_CACHE["t"] < 5.0:
        return list(_OB_HIST_CACHE["v"])
    out = _obrain_history_projects_scan()
    _OB_HIST_CACHE.update(t=now, v=out, k=k)
    return list(out)


def _obrain_history_projects_scan():
    seen, out = set(), []
    for meta in list(S.session_meta.values()):
        p = (meta or {}).get("path") if isinstance(meta, dict) else None
        if not p or not isinstance(p, str):
            continue
        n = norm(p)
        if n in seen:
            continue
        seen.add(n)
        try:
            if not _brain_project_ok(p):
                continue
        except Exception:
            continue
        out.append({"path": p, "name": _brain_name_default(p)})
    return out


def _obrain_tab_info(key):
    p = S.paths.get(key)
    if not p:
        return None
    try:
        model = claude_model_for_key(key) or None
    except Exception:
        model = None
    return {"path": p, "claude_session_id": (S.session_meta.get(key) or {}).get("claude_session_id"), "model": model}


def _obrain_tab_info_any(key):
    """P10.1.33 (reconciliação): como `_obrain_tab_info`, mas também para aba NÃO aberta (queda/reinício/fechada): o registro de sessões
    (`session_meta`, gravado na hora em que o Claude emite o ID) e o de abas fechadas ainda conhecem pasta e sessão."""
    i = _obrain_tab_info(key)
    if i:
        return i
    meta = S.session_meta.get(key) or {}
    rec = S.closed_tabs.get(key) or {}
    p = meta.get("path") or rec.get("path")
    sid = meta.get("claude_session_id") or rec.get("session_id")
    return {"path": p, "claude_session_id": sid, "model": None, "open": False} if (p and sid) else None


_OB_LINKED = set()


def _OB_SVC_READY():
    return _OB_SVC is not None and _OB_SVC.dir == os.path.join(DATA_DIR, "orbita_brain")


def _obrain_link_session(key, sid):
    """P10.1.33: o Claude Code emitiu o ID da sessão desta aba. Completa o vínculo da execução (gravado em disco na hora) e, se o ID pertence
    a uma execução conhecida ligada a OUTRA aba (retomada manual), refaz o vínculo na MESMA execução. Uma vez por (aba, sessão); fora do loop."""
    try:
        if not sid or (key, sid) in _OB_LINKED or not _OB_SVC_READY():
            return
        if len(_OB_LINKED) > 2000:
            _OB_LINKED.clear()
        _OB_LINKED.add((key, sid))
        svc = _OB_SVC
        try:
            asyncio.get_running_loop().run_in_executor(None, svc.session_link_event, key, sid)
        except RuntimeError:
            svc.session_link_event(key, sid)
    except Exception:
        log.exception("P10.1.33: falha ao vincular a sessão (não afeta a aba)")


def _obrain_open_tab_for_sid(sid):
    for k, m in list(S.session_meta.items()):
        if sid and m.get("claude_session_id") == sid and k in S.paths:
            return k
    return None


async def _obrain_resume_session(run):
    """P10.1.33 "Retomar sessão": reabre a aba na MESMA sessão do Claude (resume), pelo mecanismo existente de reabrir aba fechada.
    Não envia nada ao Claude, não cria execução. {ok, key, already_open} ou {ok:False, error}."""
    sid, tk, path = run.get("claude_session_id"), run.get("tab_key"), run.get("cwd") or ""
    live = _obrain_open_tab_for_sid(sid) or (tk if tk in S.paths else None)
    if live:
        return {"ok": True, "key": live, "already_open": True}
    if not path or not os.path.isdir(path):
        return {"ok": False, "error": f"A pasta do projeto não existe mais: {path}"}
    if not (_brain_project_ok(path) or _path_allowed(path)):
        return {"ok": False, "error": "Pasta fora dos projetos permitidos."}
    synthesized = False
    if not (tk and tk in S.closed_tabs):
        if not (S.session_meta.get(tk or "") or _find_external_file(sid)):
            return {"ok": False, "error": "A sessão do Claude não foi encontrada neste computador."}
        meta = S.session_meta.get(tk or "") or {}
        tk = tk or f"{norm(path)}::{secrets.token_hex(6)}"
        S.closed_tabs[tk] = {"key": tk, "session_id": sid, "name": meta.get("name") or ("Sessão " + str(run.get("code") or "")), "path": meta.get("path") or path,
                             "model": meta.get("claude_model"), "icon": meta.get("icon"), "provider": meta.get("provider") or "claude", "closed_at": time.time(),
                             "msg_count": 0, "last_msg": ""}
        synthesized = True
    payload, status = await _closed_reopen_core(tk)
    if status != 200:
        if synthesized:
            S.closed_tabs.pop(tk, None)
        return {"ok": False, "error": payload.get("error") or "Não foi possível reabrir a sessão."}
    return {"ok": True, "key": tk, "already_open": bool(payload.get("already_open"))}


def _obrain_tab_messages(key):
    """P10.1.35: respostas do Claude desta aba (só texto de resposta; nada de ferramentas/raciocínio), da mais antiga p/ a mais nova, lidas do
    histórico DURÁVEL (JSONL; cai na memória em abas legadas). Roda numa thread. `busy` = a aba está trabalhando agora."""
    try:
        raw = _history_tail(key, 400) if os.path.exists(_history_path(key)) else list(S.transcripts.get(key) or [])
    except Exception:
        raw = list(S.transcripts.get(key) or [])
    items = [{"id": it.get("id"), "text": it.get("text") or "", "ts": it.get("ts"), "seq": it.get("seq")} for it in raw
             if isinstance(it, dict) and it.get("type") == "assistant" and (it.get("text") or "").strip()]
    meta = S.session_meta.get(key) or {}
    path = S.paths.get(key) or meta.get("path") or (S.closed_tabs.get(key) or {}).get("path") or ""
    return {"items": items, "busy": bool(S.busy.get(key)), "open": key in S.paths, "path": path,
            "name": meta.get("name") or (S.closed_tabs.get(key) or {}).get("name") or ""}


def _obrain_session_env():
    return dict(tab_messages=_obrain_tab_messages, tab_state=_obrain_tab_state, tab_signals=_obrain_tab_signals, tab_info=_obrain_tab_info_any, close_tab=_obrain_close_tab,
                projects_dir=lambda: CLAUDE_PROJECTS_DIR, open_tab_for_sid=_obrain_open_tab_for_sid, open_session=_obrain_resume_session)


async def _obrain_startup_reconcile():
    """P10.1.33: ao iniciar, revisa as execuções sem desfecho e refaz o vínculo com abas/sessões/transcrições. Em segundo plano, com limite de
    tempo; nunca bloqueia a inicialização nem o envio de mensagens, e só toca no Brain se ele já existe neste computador."""
    try:
        await asyncio.sleep(3)
        if not os.path.isdir(os.path.join(DATA_DIR, "orbita_brain")):
            return
        svc = _obrain_service()
        await asyncio.to_thread(svc.reconcile_exec_runs)
        await asyncio.to_thread(lambda: svc.reconcile_sessions(None, force=True))
    except Exception:
        log.exception("P10.1.33: reconciliação inicial falhou (não afeta o Órbita)")


def _obrain_tab_state(key):
    """P10.1.20: estado REAL da aba de destino de uma continuação: open (com `busy`) | closed (reabrível na mesma sessão) | missing."""
    if key in S.paths:
        return {"state": "open", "busy": bool(S.busy.get(key))}
    if key in S.closed_tabs:
        return {"state": "closed", "busy": False}
    return {"state": "missing", "busy": False}


def _obrain_tab_signals(key):
    """P10.1.32: sinais LOCAIS da aba para decidir se a sessão cumpriu a função (sem modelo, sem polling): aberta, ocupada,
    tarefa em segundo plano, autorização/pergunta pendente e última atividade (mensagem enviada na aba)."""
    if key not in S.paths:
        return {"open": False}
    last = (S.session_meta.get(key) or {}).get("last_active") or 0
    try:
        last = max([last] + [r.get("created") or 0 for r in RUNS.for_key(key, 200)])
    except Exception:
        pass
    return {"open": True, "path": S.paths.get(key) or "", "busy": bool(S.busy.get(key)),
            "bg": work_pending(key), "bg_label": _pending_label(key) if work_pending(key) else "", "pending": any(i.get("key") == key for i in S.pending_info.values()),
            "last_activity": last}


async def _obrain_close_tab(key):
    """P10.1.32: fecha a aba pelo MESMO mecanismo do botão de fechar (só o processo desta aba; reabrível com resume)."""
    return await _close_tab_state(key, force_snapshot=True)


def _obrain_claude_available():
    try:
        return (True, "") if get_claude_cmd() else (False, "Claude CLI não encontrado.")
    except Exception:
        return (False, "Claude CLI não encontrado.")


_OB_ENGINES = _obe.Registry()
_OB_SVC = None


def _obrain_cmd():
    """Comando do CLI do Brain. ORBITA_BRAIN_CLAUDE_CMD (JSON) só para testes/soak com o CLI falso."""
    o = os.environ.get("ORBITA_BRAIN_CLAUDE_CMD")
    if o:
        try:
            v = json.loads(o)
            if isinstance(v, list) and v and all(isinstance(x, str) for x in v):
                return v
        except ValueError:
            pass
    return [get_claude_cmd()]


def _obrain_emit(ev):
    """Eventos do Brain para todas as janelas. Deltas de streaming NÃO entram no ring de replay (só o estado final, que as
    janelas recarregam do SQLite); assim a reconexão nunca duplica texto nem enche o buffer."""
    try:
        if ev.get("event") == "delta":
            for q in list(S.subscribers):
                try:
                    q.put_nowait(ev)
                except asyncio.QueueFull:
                    pass
        else:
            broadcast(ev)
    except Exception:
        pass


def _obrain_cli_engine():
    from cw import gateway_errors as _gwe
    from cw.obrain import claude_cli as _obcli
    return _obcli.ClaudeCliSessionEngine(_obrain_cmd, _claude_env, os.path.join(DATA_DIR, "orbita_brain", "workdir"),
                                         gate=lambda: _OB_GATE, classify=_gwe.classify, avail=_obrain_claude_available)


_OB_ENGINES.register(_obrain_cli_engine())   # motor "claude" com sessão persistente (Claude Code, assinatura local)


def _obrain_service():
    global _OB_SVC
    if _OB_SVC is None or _OB_SVC.dir != os.path.join(DATA_DIR, "orbita_brain"):
        _OB_SVC = _obsvc.BrainService(DATA_DIR, _OB_ENGINES, norm=norm)
        _OB_SVC.set_emit(_obrain_emit)
        _OB_SVC.set_tab_reader(_obrain_tab_last_text)
        _OB_SVC.set_session_env(**_obrain_session_env())     # P10.1.33: abas, sessões e transcrições (também resolve o "aba missing" do contexto do Brain)
        _OB_SVC.backup_legacy_brain_connect(BRAIN_FILE)      # cópia não destrutiva do config do Brain Connect antigo
    return _OB_SVC


def _obrain_routes():
    """Rotas resolvem o serviço a cada chamada (DATA_DIR pode mudar em testes)."""
    class _Lazy:
        def __getattr__(self, name):
            return getattr(_obrain_service(), name)
    # build_routes só usa atributos do serviço dentro dos handlers: o proxy preserva a resolução tardia.
    return _obroutes.build_routes(_Lazy(), authed=authed, is_admin=_is_admin_req, same_origin=_same_origin,
                                  projects=_obrain_projects, project_ok=_brain_project_ok, norm=norm, log=log,
                                  tab_info=_obrain_tab_info, extra=_obrain_history_projects, tab_state=_obrain_tab_state,
                                  tab_signals=_obrain_tab_signals, close_tab=_obrain_close_tab,
                                  projects_dir=lambda: CLAUDE_PROJECTS_DIR, open_tab_for_sid=_obrain_open_tab_for_sid, open_session=_obrain_resume_session)


routes = [
    Route("/", home),
    # Swagger / OpenAPI (deve ficar ANTES do catch-all /{name:str})
    Route("/openapi.json", api_openapi_spec, methods=["GET"]),
    Route("/docs", api_swagger_ui, methods=["GET"]),
    Route("/pair", pair_page),   # antes do catch-all /{name}
    Route("/{name:str}", pwa_file),
    # Autenticação (login, logout, registro, perfil)
    Route("/api/setup/status",  api_setup_status,  methods=["GET"]),
    Route("/api/setup/admin",   api_setup_admin,   methods=["POST"]),
    Route("/api/pair/code",     api_pair_code,     methods=["POST"]),
    Route("/api/telegram/status", api_telegram_status, methods=["GET"]),
    Route("/api/telegram/connect", api_telegram_connect, methods=["POST"]),
    Route("/api/telegram/disconnect", api_telegram_disconnect, methods=["POST"]),
    Route("/api/telegram/enable", api_telegram_enable, methods=["POST"]),
    Route("/api/telegram/pair", api_telegram_pair, methods=["POST"]),
    Route("/api/telegram/unlink", api_telegram_unlink, methods=["POST"]),
    Route("/api/telegram/settings", api_telegram_settings, methods=["POST"]),
    Route("/api/telegram/test", api_telegram_test, methods=["POST"]),
    Route("/api/telegram/ai-test", api_telegram_ai_test, methods=["POST"]),
    Route("/api/telegram/memory", api_telegram_memory, methods=["GET"]),
    Route("/api/telegram/memory/export", api_telegram_memory_export, methods=["GET"]),
    Route("/api/telegram/memory/add", api_telegram_memory_add, methods=["POST"]),
    Route("/api/telegram/memory/update", api_telegram_memory_update, methods=["POST"]),
    Route("/api/telegram/memory/delete", api_telegram_memory_delete, methods=["POST"]),
    Route("/api/telegram/memory/clear-history", api_telegram_memory_clear_history, methods=["POST"]),
    Route("/api/telegram/memory/clear-all", api_telegram_memory_clear_all, methods=["POST"]),
    Route("/api/telegram/memory/settings", api_telegram_memory_settings, methods=["POST"]),
    Route("/api/telegram/memory/import", api_telegram_memory_import, methods=["POST"]),
    Route("/api/update/remote/status", api_ru_status),
    Route("/api/update/remote/check", api_ru_check, methods=["POST"]),
    Route("/api/update/remote/authorize", api_ru_authorize, methods=["POST"]),
    Route("/api/update/remote/install", api_ru_install, methods=["POST"]),
    Route("/api/update/remote/cancel", api_ru_cancel, methods=["POST"]),
    Route("/api/update/remote/ack", api_ru_ack, methods=["POST"]),
    Route("/api/update/remote/permission", api_ru_permission, methods=["POST"]),
    Route("/api/update/remote/audit", api_ru_audit),
    Route("/api/update/remote/devices", api_ru_devices),
    Route("/api/update/remote/devices/authorize", api_ru_device_authorize, methods=["POST"]),
    Route("/api/update/remote/devices/revoke", api_ru_device_revoke, methods=["POST"]),
    Route("/api/update/remote/devices/revoke-all", api_ru_device_revoke_all, methods=["POST"]),
    Route("/api/devices",       api_devices),
    Route("/api/devices/revoke", api_devices_revoke, methods=["POST"]),
    Route("/api/devices/revoke-all", api_devices_revoke_all, methods=["POST"]),
    Route("/api/auth/me",       api_auth_me,       methods=["GET"]),
    Route("/api/auth/login",    api_auth_login,    methods=["POST"]),
    Route("/api/auth/logout",   api_auth_logout,   methods=["POST"]),
    Route("/api/auth/logout-all", api_auth_logout_all, methods=["POST"]),
    Route("/api/auth/register", api_auth_register, methods=["POST"]),
    Route("/api/auth/change-password", api_auth_change_password, methods=["POST"]),
    Route("/api/auth/reset-password", api_auth_reset_password, methods=["POST"]),
    Route("/api/users",         api_users_list,    methods=["GET"]),
    Route("/api/users",         api_users_create,  methods=["POST"]),
    Route("/api/users/delete",  api_users_delete,  methods=["POST"]),
    Route("/api/users/set-admin", api_users_set_admin, methods=["POST"]),
    Route("/api/users/allow-signup", api_users_allow_signup, methods=["POST"]),
    Route("/api/users/reset-password", api_users_reset_password, methods=["POST"]),
    Route("/api/users/end-sessions", api_users_end_sessions, methods=["POST"]),
    Route("/api/admin/gateway", api_admin_gateway, methods=["GET"]),
    Route("/api/projects", api_projects),
    Route("/api/mobile-link", api_mobile_link),
    Route("/api/tailscale/status", api_ts_status, methods=["GET"]),
    Route("/api/tailscale/connect", api_ts_connect, methods=["POST"]),
    Route("/api/tailscale/connect/cancel", api_ts_connect_cancel, methods=["POST"]),
    Route("/api/tailscale/open-app", api_ts_open_app, methods=["POST"]),
    Route("/api/tailscale/ping", api_ts_ping, methods=["POST"]),
    Route("/api/tailscale/diagnose", api_ts_diagnose, methods=["POST"]),
    Route("/api/open", api_open, methods=["POST"]),
    Route("/api/provider", api_provider, methods=["POST"]),
    Route("/api/open_folder", api_open_folder, methods=["POST"]),
    Route("/api/create_folder", api_create_folder, methods=["POST"]),
    Route("/api/clone", api_clone, methods=["POST"]),
    Route("/api/tab/retry", api_tab_retry, methods=["POST"]),
    Route("/api/tab/repoint", api_tab_repoint, methods=["POST"]),
    Route("/api/clone/status", api_clone_status, methods=["GET"]),
    Route("/api/tabs/duplicates", api_tabs_duplicates, methods=["GET"]),
    Route("/api/tabs/close-duplicates", api_tabs_close_duplicates, methods=["POST"]),
    Route("/api/claude-runtime", api_claude_runtime),
    Route("/api/claude-runtime/check", api_claude_runtime_check, methods=["POST"]),
    Route("/api/claude-runtime/update", api_claude_runtime_update, methods=["POST"]),
    Route("/api/runs", api_runs),
    Route("/api/runs/cancel", api_run_cancel, methods=["POST"]),
    Route("/api/send/state", api_send_state),
    Route("/api/session/diagnostic", api_session_diagnostic),
    Route("/api/session/recover", api_session_recover, methods=["POST"]),
    Route("/api/send", api_send, methods=["POST"]),
    Route("/api/term/run", api_term_run, methods=["POST"]),
    Route("/api/term/stop", api_term_stop, methods=["POST"]),
    Route("/api/term/clear", api_term_clear, methods=["POST"]),
    Route("/api/term/output", api_term_output, methods=["GET"]),
    Route("/api/term/history", api_term_history_get, methods=["GET"]),
    Route("/api/term/history", api_term_history_post, methods=["POST"]),
    Route("/api/project-notes", api_project_notes_get, methods=["GET"]),
    Route("/api/project-notes", api_project_notes_set, methods=["POST"]),
    *_obrain_routes(),
    Route("/api/fixed-context-preview", api_fixed_context_preview, methods=["GET"]),
    Route("/api/contexts", api_contexts_get, methods=["GET"]),
    Route("/api/contexts", api_contexts_set, methods=["POST"]),
    Route("/api/contexts/delete", api_contexts_delete, methods=["POST"]),
    Route("/api/contexts/reorder", api_contexts_reorder, methods=["POST"]),
    Route("/api/upload", api_upload, methods=["POST"]),
    Route("/api/fetch_url", api_fetch_url, methods=["POST"]),
    Route("/api/transcribe", api_transcribe, methods=["POST"]),
    Route("/api/voice/status", api_voice_status, methods=["GET"]),
    Route("/api/https-access", api_https_access, methods=["GET"]),
    Route("/api/voice/transcribe", api_voice_transcribe, methods=["POST"]),
    Route("/api/voice/cancel", api_voice_cancel, methods=["POST"]),
    Route("/api/voice/config", api_voice_config, methods=["POST"]),
    Route("/api/voice/groq/key", api_voice_groq_key, methods=["POST"]),
    Route("/api/voice/groq/test", api_voice_groq_test, methods=["POST"]),
    Route("/api/tts/status", api_tts_status, methods=["GET"]),
    Route("/api/tts/speak", api_tts_speak, methods=["POST"]),
    Route("/api/tts/cancel", api_tts_cancel, methods=["POST"]),
    Route("/api/paste", api_paste, methods=["POST"]),
    Route("/api/permission", api_permission, methods=["POST"]),
    Route("/api/auto", api_auto, methods=["POST"]),
    Route("/api/plan", api_plan, methods=["POST"]),
    Route("/api/tab/activate", api_tab_activate, methods=["POST"]),
    Route("/api/draft", api_draft, methods=["POST"]),
    Route("/api/history", api_history),
    Route("/api/history/migration", api_history_migration),
    Route("/api/queue/add", api_queue_add, methods=["POST"]),
    Route("/api/queue/remove", api_queue_remove, methods=["POST"]),
    Route("/api/queue/reorder", api_queue_reorder, methods=["POST"]),
    Route("/api/queue/clear", api_queue_clear, methods=["POST"]),
    Route("/api/queue/migrate", api_queue_migrate, methods=["POST"]),
    Route("/api/queue/send", api_queue_send, methods=["POST"]),
    Route("/api/theme", api_theme, methods=["POST"]),
    Route("/api/clear", api_clear, methods=["POST"]),
    Route("/api/edit_message", api_edit_message, methods=["POST"]),
    Route("/api/edit_switch", api_edit_switch, methods=["POST"]),
    Route("/api/close", api_close, methods=["POST"]),
    Route("/api/close/check", api_close_check, methods=["GET"]),
    Route("/api/interrupt", api_interrupt, methods=["POST"]),
    Route("/api/exec/health", api_exec_health, methods=["GET"]),
    Route("/api/exec/cancel", api_exec_cancel, methods=["POST"]),
    Route("/api/exec/force", api_exec_force, methods=["POST"]),
    Route("/api/bg_tasks/dismiss", api_bg_task_dismiss, methods=["POST"]),
    Route("/api/bg_tasks/ignore", api_bg_task_ignore, methods=["POST"]),
    Route("/api/exec/kill_orphan", api_exec_kill_orphan, methods=["POST"]),
    Route("/api/exec/incidents", api_exec_incidents, methods=["GET"]),
    Route("/api/exec/incidents/diagnostic", api_exec_incidents_diagnostic, methods=["GET"]),
    Route("/api/queue/hold", api_queue_hold_release, methods=["POST"]),
    Route("/api/queue/edit", api_queue_edit, methods=["POST"]),
    Route("/api/usage", api_usage),
    Route("/api/usage_plan", api_usage_plan),
    Route("/api/shutdown", api_shutdown, methods=["POST"]),
    Route("/api/improve_prompt", api_improve_prompt, methods=["POST"]),
    Route("/api/ask",            api_ask,            methods=["GET", "POST"]),
    Route("/api/ask/stream",     api_ask_stream,     methods=["GET", "POST"]),
    Route("/api/ask-image",      api_ask_image,      methods=["POST"]),
    Route("/api/v1/agents/run",  api_agents_run,     methods=["POST"]),
    Route("/api/v1/agents/runs/{run_id}",              api_agents_get,          methods=["GET"]),
    Route("/api/v1/agents/runs/{run_id}/tool-results", api_agents_tool_results, methods=["POST"]),
    Route("/api/v1/agents/runs/{run_id}/cancel",       api_agents_cancel,       methods=["POST"]),
    Route("/api/restart", api_restart, methods=["POST"]),
    Route("/api/events", api_events),
    Route("/api/quick_prompts", api_quick_prompts_get, methods=["GET"]),
    Route("/api/quick_prompts", api_quick_prompts_save, methods=["POST"]),
    Route("/api/config", api_config_get, methods=["GET"]),
    Route("/api/config", api_config_post, methods=["POST"]),
    Route("/api/switch_model", api_switch_model, methods=["POST"]),
    Route("/api/tab_model", api_tab_model, methods=["POST"]),
    Route("/api/bg_tasks", api_bg_tasks, methods=["GET"]),
    Route("/api/bg_tasks/all", api_bg_tasks_all, methods=["GET"]),
    Route("/api/bg_tasks/output", api_bg_task_output, methods=["GET"]),
    Route("/api/bg_tasks/stop", api_bg_task_stop, methods=["POST"]),
    Route("/api/tab_avoid_bg", api_tab_avoid_bg, methods=["POST"]),
    Route("/api/default_model", api_default_model_get, methods=["GET"]),
    Route("/api/default_model", api_default_model_set, methods=["POST"]),
    Route("/api/rename", api_rename, methods=["POST"]),
    Route("/api/project/rename", api_project_rename, methods=["POST"]),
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
    Route("/api/file_exists", api_file_exists),
    Route("/api/pf/tree", api_pf_tree),
    Route("/api/pf/search", api_pf_search),
    Route("/api/pf/info", api_pf_info),
    Route("/api/pf/text", api_pf_text),
    Route("/api/pf/raw", api_pf_raw),
    Route("/api/pf/locate", api_pf_locate),
    Route("/api/pf/desktop", api_pf_desktop, methods=["POST"]),
    Route("/api/arquivos/roots", _fb_handler(_fb_q_roots), methods=["GET"]),
    Route("/api/arquivos/roots", api_fb_root_add, methods=["POST"]),
    Route("/api/arquivos/roots/remove", api_fb_root_remove, methods=["POST"]),
    Route("/api/arquivos/list", _fb_handler(_fb_q_list)),
    Route("/api/arquivos/search", _fb_handler(_fb_q_search)),
    Route("/api/arquivos/recent", _fb_handler(_fb_q_recent)),
    Route("/api/arquivos/info", _fb_handler(_fb_q_info)),
    Route("/api/arquivos/text", _fb_handler(_fb_q_text)),
    Route("/api/arquivos/raw", _fb_handler(_fb_q_raw)),
    Route("/api/arquivos/thumb", _fb_handler(_fb_q_thumb)),
    Route("/api/export", api_export),
    Route("/api/download", api_download),
    Route("/api/download_path", api_download_path),
    Route("/api/upload_view", api_upload_view),
    Route("/api/attachment_view", api_attachment_view),
    Route("/api/attachment_reveal", api_attachment_reveal, methods=["POST"]),
    Route("/api/attachments_usage", api_attachments_usage),
    Route("/api/attachments_clear", api_attachments_clear, methods=["POST"]),
    Route("/api/download_path_zip", api_download_path_zip),
    Route("/api/add_scan_root", api_add_scan_root, methods=["POST"]),
    Route("/api/remove_scan_root", api_remove_scan_root, methods=["POST"]),
    Route("/api/scan_roots", api_scan_roots, methods=["GET"]),
    Route("/api/scan_roots/dismiss", api_scan_roots_dismiss, methods=["POST"]),
    Route("/api/recents/remove", api_recents_remove, methods=["POST"]),
    Route("/api/browse", api_browse, methods=["GET"]),
    Route("/api/pick_folder", api_pick_folder, methods=["POST"]),
    Route("/api/open_vscode", api_open_vscode),
    Route("/api/save_state", api_save_state, methods=["POST"]),
    Route("/api/last_saved", api_last_saved, methods=["GET"]),
    Route("/api/ping", api_ping, methods=["GET"]),
    Route("/api/health/loop", api_health_loop, methods=["GET"]),
    Route("/api/app/show", api_app_show, methods=["POST"]),
    Route("/api/app/windows", api_app_windows, methods=["GET"]),
    Route("/api/app/windows/new", api_app_windows_new, methods=["POST"]),
    Route("/api/app/windows/focus", api_app_windows_focus, methods=["POST"]),
    Route("/api/app/windows/close", api_app_windows_close, methods=["POST"]),
    Route("/api/app/windows/report", api_app_windows_report, methods=["POST"]),
    Route("/api/app/windows/settings", api_app_windows_settings, methods=["POST"]),
    Route("/api/claude/cli", api_claude_cli),
    Route("/api/claude/cli/detect", api_claude_cli_detect, methods=["POST"]),
    Route("/api/claude/cli/test", api_claude_cli_test, methods=["POST"]),
    Route("/api/claude/cli/set", api_claude_cli_set, methods=["POST"]),
    Route("/api/diagnostics", api_diagnostics),
    Route("/api/version", api_version),
    Route("/api/update/status", api_update_status),
    Route("/api/update/check", api_update_check, methods=["POST"]),
    Route("/api/update/settings", api_update_settings, methods=["POST"]),
    Route("/api/update/install", api_update_install, methods=["POST"]),
    Route("/api/search_transcripts", api_search_transcripts, methods=["GET"]),
    Route("/api/sessions", api_sessions, methods=["GET"]),
    Route("/api/sessions/preview", api_sessions_preview, methods=["GET"]),
    Route("/api/sessions/open", api_sessions_open, methods=["POST"]),
    Route("/api/sessions/fork", api_sessions_fork, methods=["POST"]),
    Route("/api/sessions/delete", api_sessions_delete, methods=["POST"]),
    Route("/api/closed", api_closed_list, methods=["GET"]),
    Route("/api/closed/reopen", api_closed_reopen, methods=["POST"]),
    Route("/api/closed/delete", api_closed_delete, methods=["POST"]),
    Route("/api/closed/external", api_closed_external, methods=["GET"]),
    Route("/api/closed/import", api_closed_import, methods=["POST"]),
    Route("/api/sessions/export", api_sessions_export, methods=["GET"]),
    Route("/api/agent/cancel", api_agent_cancel, methods=["POST"]),
    Route("/api/claude-login/check",       api_claude_login_check,       methods=["GET"]),
    Route("/api/claude-login/start",       api_claude_login_start,       methods=["POST"]),
    Route("/api/claude-login/state",       api_claude_login_state,       methods=["GET"]),
    Route("/api/claude-login/status",      api_claude_login_state,       methods=["GET"]),   # alias (era SSE)
    Route("/api/claude-login/logout",      api_claude_login_logout,      methods=["POST"]),
    Route("/api/claude-login/set-method",  api_claude_login_set_method,  methods=["POST"]),
    Route("/api/claude-login/remove-key",  api_claude_login_remove_key,  methods=["POST"]),
    Route("/api/claude-login/probe",       api_claude_login_probe,       methods=["POST"]),
    Route("/api/claude-login/submit-code", api_claude_login_submit_code, methods=["POST"]),
    Route("/api/claude-login/set-key",     api_claude_login_set_key,     methods=["POST"]),
    Route("/api/claude-login/cancel",      api_claude_login_cancel,      methods=["POST"]),
    Route("/api/codex-login/check",        api_codex_login_check,        methods=["GET"]),
    Route("/api/codex-login/start",        api_codex_login_start,        methods=["POST"]),
    Route("/api/codex-login/status",       api_codex_login_status,       methods=["GET"]),
    Route("/api/codex-login/set-key",      api_codex_login_set_key,      methods=["POST"]),
    Route("/api/codex-login/cancel",       api_codex_login_cancel,       methods=["POST"]),
    Route("/api/models",                   api_models,                   methods=["GET"]),
    Route("/api/models/refresh",           api_models_refresh,           methods=["POST"]),
    Route("/api/image/generate",           api_image_generate,           methods=["POST"]),
    Mount("/assets", OrbitaStaticFiles(directory=os.path.join(_HERE, "static", "assets"))),
]


_zero_tabs_skip_count = 0


_OT_LOCK = threading.Lock()          # uma gravação por vez
_OT_PENDING = [None]                 # último retrato pedido (o mais novo vence; pedidos intermediários se fundem)
_OT_WORKER = [False]
_OT_MU = threading.Lock()


def save_open_tabs(sync=False):
    """P1.3: abrir/fechar aba esperava ler o config, copiar .bak, gravar JSON e fsync NO event loop (70-470 ms por chamada,
    medido). Agora tira o retrato das abas na hora (barato) e a gravação roda em thread, fundindo pedidos seguidos.
    `sync=True` (encerramento, /api/state/save) grava antes de voltar."""
    snap = [{"path": path, "key": key, "provider": provider_for_key(key)} for key, path in list(S.paths.items())]
    if sync:
        with _OT_MU:
            _OT_PENDING[0] = None                    # o retrato síncrono é o mais novo: pedidos antigos pendentes não o sobrescrevem
        _save_open_tabs_write(snap)
        return
    with _OT_MU:
        _OT_PENDING[0] = snap
        if _OT_WORKER[0]:
            return                                   # o worker em andamento pega o retrato mais novo ao terminar o atual
        _OT_WORKER[0] = True

    def _run():
        while True:
            with _OT_MU:
                cur, _OT_PENDING[0] = _OT_PENDING[0], None
                if cur is None:
                    _OT_WORKER[0] = False            # decidido sob o lock: um pedido novo nunca fica sem worker
                    return
            try:
                _save_open_tabs_write(cur)
            except Exception:  # noqa: BLE001
                log.exception("erro save_open_tabs (thread)")
    threading.Thread(target=_run, name="save-open-tabs", daemon=True).start()


def _save_open_tabs_write(new_tabs):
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
    cfg_path = os.path.join(DATA_DIR, "claude_web_config.json")
    bak_path = cfg_path + ".bak"
    with _OT_LOCK:
        _save_open_tabs_locked(cfg_path, bak_path, new_tabs)


def _save_open_tabs_locked(cfg_path, bak_path, new_tabs):
    global _last_saved_at, _zero_tabs_skip_count
    try:
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
        prev_tabs = cfg.get("open_tabs") or []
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
    cfg_path = os.path.join(DATA_DIR, "claude_web_config.json")
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        entries = cfg.get("open_tabs") or []
    except Exception:
        entries = []
    async def _restore_one(entry):
        if isinstance(entry, str):
            path, session_id, provider = entry, None, BACKEND
        else:
            path = entry.get("path", "")
            saved_key = entry.get("key", "")
            session_id = saved_key.split("::")[-1] if "::" in saved_key else None
            provider = entry.get("provider") or S.session_meta.get(saved_key, {}).get("provider") or BACKEND
        if not path:
            return
        if not os.path.isdir(path):
            # P62: não descarta a aba em silêncio; ela fica marcada "pasta não encontrada", com o histórico.
            log.warning("restore_open_tabs: pasta não existe mais, aba mantida como 'pasta não encontrada': %s", path)
            _keep_missing_tab(path, saved_key if not isinstance(entry, str) else "", provider)
            return
        try:
            await open_provider_session(path, session_id=session_id, provider=provider, lazy=LAZY_START)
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


async def _session_cleanup_loop():
    """Remove sessões de login expiradas periodicamente (1x/dia)."""
    import asyncio
    while True:
        try:
            if _db.db_enabled():
                await _db.cleanup_expired_sessions()
        except Exception:
            log.exception("erro na limpeza de sessões expiradas")
        await asyncio.sleep(24 * 3600)


async def _flush_transcripts_loop():
    """Grava transcripts pendentes a cada 2s (debounce) — agrupa varias mensagens
    numa unica escrita em disco em vez de salvar a cada evento."""
    import asyncio
    while True:
        await asyncio.sleep(2)
        try:
            await flush_transcripts_async()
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
                **NOWIN)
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
    # Brain-P1: metodo efetivo da autenticacao Anthropic (NAO despeja a API key em os.environ).
    try:
        _p, _ = _session_cli()
        await asyncio.get_running_loop().run_in_executor(
            None, lambda: ANTH.apply(lambda env: _loc().auth_status(_p, env=env, retries=0) if _p
                                     else {"logged_in": None}))
    except Exception:
        log.exception("autenticacao Anthropic: falha ao decidir o metodo (padrao: assinatura)")
    # OPENAI_API_KEY persistida (painel de login do app)
    for _env_var, _fname in [
        ("OPENAI_API_KEY",    ".openai_api_key"),
    ]:
        _key_file = os.path.join(_STATE_DIR, _fname)
        if os.path.exists(_key_file) and not os.environ.get(_env_var):
            try:
                with open(_key_file) as _f:
                    _k = _f.read().strip()
                if _k:
                    os.environ[_env_var] = _k
                    log.info("%s carregada de %s", _env_var, _fname)
            except Exception as _e:
                log.warning("Erro ao carregar %s: %s", _fname, _e)
    await restore_open_tabs()
    _journal_startup()
    # Banco de dados (opcional — só conecta se DATABASE_URL estiver definida)
    await _db.init_db()
    await _ru_boot()      # P3.3: reconcilia a atualização remota deixada pelo processo anterior
    task = asyncio.create_task(_autosave_loop())
    _idle_task = asyncio.create_task(_idle_suspend_loop())
    deadline_task = asyncio.create_task(_send_deadline_loop())     # P10.1.45
    flush_task = asyncio.create_task(_flush_transcripts_loop())
    watch_task = asyncio.create_task(_frontend_watch_loop())
    cleanup_task = asyncio.create_task(_session_cleanup_loop())
    exec_monitor_task = asyncio.create_task(_exec_monitor_loop())
    catalog_task = asyncio.create_task(_model_catalog_loop())     # P10.1.30: em segundo plano, nunca bloqueia
    obrain_rec_task = asyncio.create_task(_obrain_startup_reconcile())      # P10.1.33
    try:                                   # P1.3: vigia leve do loop (só observa e guarda evidência; nunca reinicia nada)
        global LOOP_MON
        from cw.loop_monitor import LoopMonitor
        LOOP_MON = LoopMonitor(os.path.join(DATA_DIR, "diag"))
        LOOP_MON.start()
    except Exception:
        log.exception("vigia do event loop não iniciou")
    try:
        await TG.start()
    except Exception:
        log.exception("Telegram: falha ao iniciar")
    try:
        yield
    finally:
        try:
            await TG.stop()
        except Exception:
            pass
        task.cancel()
        flush_task.cancel()
        if LOOP_MON:
            LOOP_MON.stop()
        watch_task.cancel()
        cleanup_task.cancel()
        exec_monitor_task.cancel()
        catalog_task.cancel()
        deadline_task.cancel()
        obrain_rec_task.cancel()
        for t in (task, flush_task, watch_task, cleanup_task, exec_monitor_task, catalog_task, obrain_rec_task, deadline_task):
            try:
                await t
            except asyncio.CancelledError:
                pass
        # Garante que nenhum transcript pendente se perca no shutdown
        try:
            flush_transcripts(force=True)
            save_open_tabs(sync=True)
            flush_savers()
        except Exception:
            log.exception("erro no flush final")
        if S.codex is not None:
            try:
                await S.codex.close()
            except Exception:
                log.exception("erro ao encerrar Codex SDK")
            S.codex = None
        LOGIN.shutdown()          # Brain-P1: nao deixa processo de login orfao
        await _db.close_db()

app = Starlette(
    routes=routes,
    lifespan=lifespan,
    middleware=[Middleware(BaseHTTPMiddleware, dispatch=auth_middleware)],
)


def _maybe_build_frontend():
    """Faz build automatico do frontend se o src for mais novo que o bundle."""
    # Congelado: o static/ já vai pré-buildado no pacote e não há frontend/src
    # nem npm disponíveis — não há o que (nem como) buildar.
    if _FROZEN:
        return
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
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        **NOWIN)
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
            **NOWIN).stdout or ""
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
                           capture_output=True, check=False, **NOWIN)
        except Exception:
            pass
    if pids:
        import time
        time.sleep(1.0)


def main():
    # Suporte a --port para rodar segunda instância de teste sem parar a principal.
    # Ex.: python claude_web.py --port 8766
    _port = PORT
    try:                         # CLAUDE_WEB_PORT: instancia de teste que sobrevive a reabertura (P48)
        _port = int(os.environ.get("CLAUDE_WEB_PORT") or PORT)
    except ValueError:
        pass
    if "--port" in sys.argv:
        try:
            _port = int(sys.argv[sys.argv.index("--port") + 1])
        except (ValueError, IndexError):
            pass

    global _RUN_PORT, _LOCAL_PORT
    _RUN_PORT = _LOCAL_PORT = _port
    # App instalado: instancia unica. Se ja ha um Orbita (janela/bandeja) nesta
    # porta, ele traz a janela para frente e este processo sai SEM derrubar o
    # outro (o _free_port abaixo mataria a instancia em uso).
    from cw import appwindow
    want_tray, want_window = appwindow.wants_app(_FROZEN, os.environ, sys.argv)
    from cw import lifecycle
    if want_tray:
        # P38: trava de instancia. Dono vivo e respondendo -> traz a janela dele; trava
        # orfa (processo morto, ou vivo mas sem responder no /api/ping) -> este processo assume.
        # P10.1.18: exclusao atomica por perfil (mutex). Dono vivo -> espera ele subir/sair (inicializacao simultanea,
        # atualizacao) e traz a janela dele; nunca sobe um segundo backend. Dono que morreu libera o mutex sozinho.
        _t_end = time.time() + 12.0
        while not lifecycle.acquire_instance_mutex(DATA_DIR):
            if appwindow.activate_existing(_port):
                print("[claude_web] Orbita ja esta aberto - janela trazida para frente.")
                return
            if time.time() >= _t_end:
                _lk0 = lifecycle.evaluate_lock(DATA_DIR)
                if _lk0 == "orphan_hung":      # dono vivo mas sem responder: o fluxo antigo o encerra (so se for o Orbita)
                    lifecycle.take_over_orphan(DATA_DIR, _lk0)
                    _t_end = time.time() + 6.0
                    continue
                print("[claude_web] Orbita ja esta aberto (iniciando ou ocupado) - nada foi iniciado.")
                return
            time.sleep(0.4)
        _lk = lifecycle.evaluate_lock(DATA_DIR)
        if _lk in ("orphan_dead", "orphan_hung"):
            log.warning("instancia anterior orfa (%s) - assumindo", _lk)
            lifecycle.take_over_orphan(DATA_DIR, _lk)
        elif appwindow.activate_existing(lifecycle.locked_port(DATA_DIR, _port)):
            print("[claude_web] Orbita ja esta aberto - janela trazida para frente.")
            lifecycle.release_instance_mutex()
            return
    _free_port(_port)
    if want_tray:
        lifecycle.free_port_posix(_port)
    _maybe_build_frontend()
    reload = ("--reload" in sys.argv) or bool(os.environ.get("CLAUDE_WEB_RELOAD"))
    if _FROZEN:
        reload = False  # congelado não tem o .py para observar/reimportar
    # Reserva 127.0.0.1 + 0.0.0.0 antes de montar os enderecos (o --reload abre a propria porta).
    from cw import porta
    socks = None
    if not reload:
        socks, _LOCAL_PORT = porta.reservar(_port)
    # CLAUDE_WEB_HIDE_TOKEN=true: o token nunca vai para stdout/log nem para o
    # claude_web_url.txt (servidor/Docker). Local continua igual.
    # O token so aparece no stdout se for um terminal interativo (nunca em log/
    # redirecionamento/docker logs). O arquivo claude_web_url.txt (data dir) guarda
    # o link completo, exceto com HIDE_TOKEN.
    _tok = "<oculto>" if HIDE_TOKEN else TOKEN
    _tok_print = _tok if (not HIDE_TOKEN and sys.stdout.isatty()) else "<oculto>"
    lan = f"http://{LAN_IP}:{_port}/?t={_tok}"
    local = f"http://127.0.0.1:{_LOCAL_PORT}/?t={_tok}"
    ts = f"http://{TS_IP}:{_port}/?t={_tok}" if TS_IP else None

    lines = []
    if ts:
        lines += ["Da RUA (Tailscale ligado no celular):", "  " + ts, ""]
    else:
        lines += ["Tailscale NAO detectado. Instale/ligue o Tailscale pra usar da rua.",
                  ""]
    lines += ["Em casa (mesma rede Wi-Fi):", "  " + lan, "",
              "Neste PC:", "  " + local, ""]
    try:
        with open(os.path.join(DATA_DIR, "claude_web_url.txt"), "w",
                  encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        pass

    print("\n" + "=" * 60)
    print(" CLAUDE WEB no ar!")
    print("=" * 60)
    for ln in lines:
        # stdout nunca recebe o token fora de um terminal interativo
        print(" " + (ln if _tok_print == _tok else ln.replace(f"?t={_tok}", f"?t={_tok_print}")))
    if _tok_print != _tok or HIDE_TOKEN:
        print(" (token oculto; veja claude_web_url.txt no data dir ou CLAUDE_WEB_TOKEN)")
    else:
        print(" (enderecos tambem salvos em claude_web_url.txt)")
    print("=" * 60 + "\n")
    # Com janela propria, quem abre a interface e' o appwindow (nada de aba
    # de navegador no app instalado).
    if not want_window:
        try:
            webbrowser.open(local)
        except Exception:
            pass
    # Modo dev: `python claude_web.py --reload` (ou env CLAUDE_WEB_RELOAD=1)
    # recarrega o servidor sozinho ao salvar o .py — sem fechar/reabrir o .bat.
    if reload:
        print(" [modo dev: --reload ligado — o servidor reinicia ao salvar]\n")
        uvicorn.run("claude_web:app", host="0.0.0.0", port=_port,
                    log_level="warning", reload=True)
        return
    # Bandeja (+ janela propria): so no app instalado (congelado) ou com
    # ORBITA_TRAY=1 / ORBITA_WINDOW=1; desliga com --no-tray / ORBITA_TRAY=0
    # (--no-window / ORBITA_WINDOW=0 desliga so a janela). O servidor roda numa
    # thread e a bandeja/janela ocupam a thread principal (exigencia do
    # pywebview e do pystray/rumps no macOS).
    if want_tray:
        import threading
        server = uvicorn.Server(uvicorn.Config(
            app, host="0.0.0.0", port=_port, log_level="warning"))
        th = threading.Thread(target=server.run, kwargs={"sockets": socks},
                              name="orbita-server", daemon=True)
        th.start()
        try:
            _upd().start_auto_check()
        except Exception:
            log.exception("updater: auto-check nao iniciou")

        lifecycle.write_lock(DATA_DIR, _LOCAL_PORT, public=_port)
        lifecycle.register_pre_exit(_final_flush)
        lifecycle.bind_children_to_job()

        def _stop_server():
            server.should_exit = True
            th.join(timeout=10)

        def _stop():
            # P38: encerra servidor + filhos + trava, com saida forcada em 5 s
            lifecycle.shutdown_all(_stop_server)

        debug = os.environ.get("ORBITA_DEBUG", "").strip() == "1"
        if appwindow.run_app(local, _HERE, DATA_DIR, _LOCAL_PORT, _stop,
                             want_window=want_window, debug=debug, stop_server=_stop_server):
            _stop()
            time.sleep(lifecycle.QUIT_DEADLINE + 2)   # o shutdown_all sai do processo antes disso
            return
        # sem lib de bandeja: segue com o servidor em primeiro plano
        th.join()
        return
    uvicorn.Server(uvicorn.Config(
        app, host="0.0.0.0", port=_port, log_level="warning")).run(sockets=socks)


def _main_guarded():
    """Roda o main() sem deixar nenhuma excecao morrer silenciosa.

    Sem isso o .bat parava no "pressione qualquer tecla" sem mostrar o motivo
    da queda — o traceback se perdia junto com a janela. Cobre todo o startup
    (porta ocupada, build do frontend, uvicorn), nao so o servidor.
    """
    try:
        main()
    except KeyboardInterrupt:
        print("\n[claude_web] encerrado pelo usuario (Ctrl+C).")
        return 0
    except BaseException:
        tb = traceback.format_exc()
        print("\n" + "=" * 60)
        print(" [ERRO] o Claude Web nao subiu / caiu. Motivo:")
        print("=" * 60)
        print(tb)
        print(" (tambem salvo em claude_web_crashes.log)")
        print("=" * 60 + "\n")
        try:
            crash_log.info("CRASH phase=startup\n%s", tb)
        except Exception:
            pass
        return 1
    print("\n[claude_web] servidor finalizado.")
    return 0


if __name__ == "__main__":
    sys.exit(_main_guarded())
