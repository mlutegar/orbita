# -*- coding: utf-8 -*-
"""
Claude Chat - app de chat proprio, controlado pelo Python (Claude Agent SDK).
Feito pra mexer no Claude pelo celular via acesso remoto: tudo com botoes GRANDES.

O Python roda o Claude em segundo plano, LE as mensagens e, quando o Claude
quer rodar um comando/editar arquivo, mostra um botao gigante de APROVAR/NEGAR.

Requisitos (ja instalados):
  - pip install claude-agent-sdk
  - Claude Code logado (voce ja usa)

================ CONFIG: edite so esta parte ================
"""

# Pastas fixas que aparecem no seletor de projeto:
PROJECT_FOLDERS = [
    r"C:\Users\mlute\gerenciar_claude_no_iphone",
]

# Cada SUBPASTA imediata destas raizes vira um item no seletor:
SCAN_ROOTS = [
    r"C:\Users\mlute\PycharmProjects",
]

# Prompts prontos (clicar = manda pro Claude):
QUICK_PROMPTS = [
    "continue",
    "explique o que voce acabou de fazer",
    "rode os testes",
    "faca commit das mudancas com uma boa mensagem",
    "resuma o estado atual do projeto",
]

# Ferramentas liberadas automaticamente (so leem, nao mexem em nada) -
# pra nao te perguntar permissao toda hora. O resto pede APROVAR/NEGAR.
AUTO_ALLOW_TOOLS = {"Read", "Glob", "Grep", "TodoWrite", "NotebookRead",
                    "BashOutput", "WebFetch", "WebSearch"}

# Tamanho geral. Aumente se estiver pequeno no celular.
SCALE = 1.0

# ================ FIM DA CONFIG ================

import os
import sys
import re
import queue
import asyncio
import logging
import threading
import ctypes
import subprocess
import webbrowser
import tkinter as tk
from tkinter import font as tkfont
from tkinter import filedialog


def _hide_console():
    """Esconde a janela de console deste processo. Importante no Windows:
    o processo do Claude (iniciado pelo SDK) HERDA este console escondido,
    entao ele nao abre nenhuma janela preta separada."""
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
    except Exception:
        pass

from claude_agent_sdk import (
    ClaudeSDKClient, ClaudeAgentOptions,
    AssistantMessage, TextBlock, ToolUseBlock, ToolResultBlock, ResultMessage,
    PermissionResultAllow, PermissionResultDeny,
)
try:
    from claude_agent_sdk import UserMessage
except Exception:
    UserMessage = None

# detecta enderecos locais (servidor que o Claude subiu)
URL_RE = re.compile(
    r'https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?::\d+)?(?:/[^\s"\')\]]*)?',
    re.I)


try:
    _HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _HERE = os.getcwd()
RECENTS_FILE = os.path.join(_HERE, "claude_chat_recents.json")
MAX_RECENTS = 30

logging.basicConfig(
    filename=os.path.join(_HERE, "claude_chat.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    encoding="utf-8",
)
log = logging.getLogger("claudechat")


def load_recents():
    import json
    try:
        with open(RECENTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [p for p in data if isinstance(p, str) and os.path.isdir(p)]
    except Exception:
        return []


def save_recents(paths):
    import json
    try:
        with open(RECENTS_FILE, "w", encoding="utf-8") as f:
            json.dump(paths[:MAX_RECENTS], f, ensure_ascii=False, indent=2)
    except Exception:
        pass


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

# ---------------------------------------------------------------------------
# Motor: roda o Claude num loop asyncio em outra thread e fala com a GUI
# por uma fila thread-safe.
# ---------------------------------------------------------------------------
class Engine:
    def __init__(self, ui_queue):
        self.ui = ui_queue          # fila de eventos pra GUI (thread-safe)
        self.loop = None
        self.client = None
        self.cwd = None
        self._pending = {}          # req_id -> asyncio.Future (permissoes)
        self._ready = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(timeout=5)

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        self._ready.set()
        self.loop.run_forever()

    def _submit(self, coro):
        return asyncio.run_coroutine_threadsafe(coro, self.loop)

    # ---- chamado pela GUI -------------------------------------------------
    def open_session(self, cwd):
        self._submit(self._open_session(cwd))

    def send(self, text):
        self._submit(self._send(text))

    def interrupt(self):
        if self.client:
            self._submit(self._interrupt())

    def resolve_permission(self, req_id, allow, message=""):
        def _set():
            fut = self._pending.pop(req_id, None)
            if fut and not fut.done():
                fut.set_result((allow, message))
        if self.loop:
            self.loop.call_soon_threadsafe(_set)

    def shutdown(self):
        if self.loop:
            self._submit(self._disconnect())
            self.loop.call_soon_threadsafe(self.loop.stop)

    # ---- corrotinas -------------------------------------------------------
    async def _disconnect(self):
        if self.client:
            try:
                await self.client.disconnect()
            except Exception:
                pass
            self.client = None

    async def _open_session(self, cwd):
        try:
            await self._disconnect()
            options = ClaudeAgentOptions(
                cwd=cwd,
                permission_mode="default",
                can_use_tool=self._can_use_tool,
            )
            self.client = ClaudeSDKClient(options=options)
            await self.client.connect()
            self.cwd = cwd
            self.ui.put(("session_ready", cwd))
        except Exception as e:
            self.ui.put(("error", f"Nao consegui abrir a sessao: {e!r}"))

    async def _interrupt(self):
        try:
            await self.client.interrupt()
        except Exception as e:
            self.ui.put(("error", f"Erro ao interromper: {e!r}"))

    async def _send(self, text):
        if not self.client:
            self.ui.put(("error", "Nenhum projeto aberto."))
            self.ui.put(("turn_done", None))
            return
        self.ui.put(("turn_start", None))
        cost = None
        try:
            await self.client.query(text)
            async for msg in self.client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            if block.text.strip():
                                self.ui.put(("assistant", block.text))
                        elif isinstance(block, ToolUseBlock):
                            self.ui.put(("tool", block.name, block.input))
                elif UserMessage and isinstance(msg, UserMessage):
                    for block in (getattr(msg, "content", None) or []):
                        if isinstance(block, ToolResultBlock):
                            txt = _result_text(block.content)
                            if txt.strip():
                                self.ui.put(("tool_result", txt))
                elif isinstance(msg, ResultMessage):
                    cost = getattr(msg, "total_cost_usd", None)
        except Exception as e:
            log.exception("erro no _send")
            self.ui.put(("error", f"Erro durante a resposta: {e!r}"))
        finally:
            # SEMPRE sinaliza fim do turno -> a tela nunca fica "pensando" pra sempre
            self.ui.put(("turn_done", cost))

    async def _can_use_tool(self, tool_name, input_data, context):
        if tool_name in AUTO_ALLOW_TOOLS:
            return PermissionResultAllow()
        try:
            fut = self.loop.create_future()
            req_id = id(fut)
            self._pending[req_id] = fut
            self.ui.put(("ask_permission", req_id, tool_name,
                         dict(input_data or {})))
            allow, message = await fut
            if allow:
                return PermissionResultAllow()
            return PermissionResultDeny(message=message or "Negado pelo usuario")
        except Exception:
            log.exception("erro no _can_use_tool")
            return PermissionResultDeny(message="Erro ao pedir permissao")


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------
BG = "#101218"
CARD = "#1b1f2a"
FG = "#e8eaf0"
MUTED = "#8b90a0"
BLUE = "#2d6cdf"
GREEN = "#1f9d55"
RED = "#c0392b"
GRAY = "#3a3f4b"
AMBER = "#b9770e"
PURPLE = "#5b3d8c"


def tool_summary(name, data):
    if name == "Bash":
        return data.get("command", "")
    if name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return data.get("file_path", "") or data.get("notebook_path", "")
    parts = []
    for k, v in data.items():
        v = str(v)
        if len(v) > 120:
            v = v[:120] + "..."
        parts.append(f"{k}: {v}")
    return "\n".join(parts)


class App:
    def __init__(self, root):
        self.root = root
        self.ui_queue = queue.Queue()
        self.engine = Engine(self.ui_queue)
        self.engine.start()
        self.busy = False
        self.perm_queue = []        # permissoes pendentes (req_id, name, data)
        self.current_perm = None
        self.last_url = None        # ultimo endereco local detectado
        self._current_folder = None
        self.recents = load_recents()

        root.title("Claude Chat")
        root.configure(bg=BG)
        try:
            _icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claude_chat.ico")
            root.iconbitmap(_icon_path)
        except Exception:
            pass
        try:
            root.state("zoomed")
        except tk.TclError:
            pass
        root.protocol("WM_DELETE_WINDOW", self._on_close)

        s = SCALE
        self.f_big = tkfont.Font(family="Segoe UI", size=int(18 * s), weight="bold")
        self.f_med = tkfont.Font(family="Segoe UI", size=int(14 * s), weight="bold")
        self.f_small = tkfont.Font(family="Segoe UI", size=int(12 * s))
        self.f_chat = tkfont.Font(family="Segoe UI", size=int(15 * s))
        self.f_mono = tkfont.Font(family="Consolas", size=int(13 * s))

        self._build_topbar()
        self._build_picker()
        self._build_chat()
        self._show_picker()

        self.root.after(80, self._drain)

    # ---- topo -------------------------------------------------------------
    def _build_topbar(self):
        bar = tk.Frame(self.root, bg=CARD)
        bar.pack(fill="x", side="top")
        self.btn_projects = tk.Button(
            bar, text="‹ Projetos", command=self._show_picker, font=self.f_med,
            bg=GRAY, fg="white", activebackground=GRAY, relief="flat", bd=0,
            cursor="hand2", padx=int(14 * SCALE), pady=int(10 * SCALE))
        self.btn_projects.pack(side="left", padx=6, pady=6)
        self.lbl_title = tk.Label(bar, text="Claude Chat", font=self.f_med,
                                  bg=CARD, fg=FG)
        self.lbl_title.pack(side="left", padx=10)
        self.btn_stop = tk.Button(
            bar, text="■ Parar", command=self.engine.interrupt, font=self.f_med,
            bg=AMBER, fg="white", activebackground=AMBER, relief="flat", bd=0,
            cursor="hand2", padx=int(14 * SCALE), pady=int(10 * SCALE))
        self.btn_stop.pack(side="right", padx=6, pady=6)
        self.btn_restart = tk.Button(
            bar, text="🔄 Reiniciar", command=self._restart, font=self.f_med,
            bg="#2e7d32", fg="white", activebackground="#388e3c", relief="flat", bd=0,
            cursor="hand2", padx=int(14 * SCALE), pady=int(10 * SCALE))
        self.btn_restart.pack(side="right", padx=6, pady=6)
        self.btn_web = tk.Button(
            bar, text="🌐 Navegador", command=self._open_browser, font=self.f_med,
            bg=GRAY, fg="white", activebackground=GRAY, relief="flat", bd=0,
            cursor="hand2", padx=int(14 * SCALE), pady=int(10 * SCALE))
        self.btn_web.pack(side="right", padx=6, pady=6)
        self.btn_scroll_end = tk.Button(
            bar, text="⬇ Fim", command=self._scroll_to_end, font=self.f_med,
            bg=GRAY, fg="white", activebackground=GRAY, relief="flat", bd=0,
            cursor="hand2", padx=int(14 * SCALE), pady=int(10 * SCALE))
        self.btn_scroll_end.pack(side="right", padx=6, pady=6)
        self.btn_open_folder = tk.Button(
            bar, text="📂 Pasta", command=self._open_folder, font=self.f_med,
            bg=GRAY, fg="white", activebackground=GRAY, relief="flat", bd=0,
            cursor="hand2", padx=int(14 * SCALE), pady=int(10 * SCALE))
        self.btn_open_folder.pack(side="right", padx=6, pady=6)

    def _scroll_to_end(self):
        self.text.see("end")

    def _open_folder(self):
        folder = getattr(self, "_current_folder", None)
        if not folder:
            self._sys("Nenhum projeto aberto ainda.")
            return
        if not os.path.isdir(folder):
            self._sys(f"Pasta não encontrada: {folder}")
            return
        import subprocess, sys
        if sys.platform == "win32":
            subprocess.Popen(["explorer", folder])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", folder])
        else:
            subprocess.Popen(["xdg-open", folder])

    def _attach_file(self):
        import tempfile, shutil
        from tkinter import filedialog
        path = filedialog.askopenfilename(
            title="Selecionar arquivo",
            filetypes=[
                ("Imagens", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                ("PDF", "*.pdf"),
                ("Markdown", "*.md *.markdown"),
                ("Todos", "*.*"),
            ]
        )
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        tmp_dir = tempfile.mkdtemp(prefix="chat_attach_")
        tmp_path = os.path.join(tmp_dir, os.path.basename(path))
        shutil.copy2(path, tmp_path)
        if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"):
            tag = "Image"
        elif ext == ".pdf":
            tag = "PDF"
        else:
            tag = "File"
        ref = f"[{tag}]({tmp_path})"
        cur = self.entry.get()
        sep = " " if cur and not cur.endswith(" ") else ""
        self.entry.insert("end", sep + ref)

    # ---- seletor de projeto ----------------------------------------------
    def _all_folders(self):
        folders = list(self.recents) + list(PROJECT_FOLDERS)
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

    PER_PAGE = 8   # botoes por pagina (2 colunas x 4 linhas)
    COLS = 2

    def _build_picker(self):
        self.page = 0
        self.picker = tk.Frame(self.root, bg=BG)
        tk.Label(self.picker, text="Escolha um projeto", font=self.f_big,
                 bg=BG, fg=FG).pack(anchor="w", padx=16, pady=(14, 4))

        # busca + escolher outra pasta
        row = tk.Frame(self.picker, bg=BG)
        row.pack(fill="x", padx=16)
        self.search = tk.Entry(row, font=self.f_mono, bg="#0c0e13", fg=FG,
                               insertbackground=FG, relief="flat")
        self.search.pack(side="left", fill="x", expand=True, ipady=int(12 * SCALE))
        self.search.bind("<KeyRelease>", lambda e: self._search_changed())
        tk.Button(row, text="X", command=self._clear_search, font=self.f_med,
                  bg=GRAY, fg="white", relief="flat", bd=0, width=3,
                  cursor="hand2").pack(side="right", padx=(8, 0))
        tk.Button(row, text="📁 Outra pasta", command=self._choose_folder,
                  font=self.f_med, bg=PURPLE, fg="white", relief="flat", bd=0,
                  cursor="hand2", padx=int(12 * SCALE)).pack(side="right", padx=(8, 0))

        # grade de projetos (preenche a tela, sem scroll)
        self.proj_container = tk.Frame(self.picker, bg=BG)
        self.proj_container.pack(fill="both", expand=True, padx=10, pady=8)

        # navegacao por setas
        nav = tk.Frame(self.picker, bg=BG)
        nav.pack(fill="x", padx=10, pady=(0, 16))
        self.btn_prev = tk.Button(nav, text="◀", command=lambda: self._page(-1),
                                  font=self.f_big, bg=GRAY, fg="white", relief="flat",
                                  bd=0, height=2, cursor="hand2")
        self.btn_prev.grid(row=0, column=0, sticky="ew", padx=6)
        self.lbl_page = tk.Label(nav, text="", font=self.f_med, bg=BG, fg=MUTED)
        self.lbl_page.grid(row=0, column=1, sticky="ew")
        self.btn_next = tk.Button(nav, text="▶", command=lambda: self._page(1),
                                  font=self.f_big, bg=GRAY, fg="white", relief="flat",
                                  bd=0, height=2, cursor="hand2")
        self.btn_next.grid(row=0, column=2, sticky="ew", padx=6)
        nav.grid_columnconfigure(0, weight=2, uniform="nav")
        nav.grid_columnconfigure(1, weight=3, uniform="nav")
        nav.grid_columnconfigure(2, weight=2, uniform="nav")

        self._folders = self._all_folders()
        self._render_projects()

    def _clear_search(self):
        self.search.delete(0, "end")
        self._search_changed()

    def _search_changed(self):
        self.page = 0
        self._render_projects()

    def _page(self, delta):
        self.page += delta
        self._render_projects()

    def _choose_folder(self):
        folder = filedialog.askdirectory(title="Escolha a pasta do projeto")
        if folder:
            self._pick(folder)

    def _render_projects(self):
        for w in self.proj_container.winfo_children():
            w.destroy()
        flt = self.search.get().strip().lower()
        matches = [f for f in self._folders
                   if flt in (os.path.basename(f.rstrip("\\/")) or f).lower()]

        per, cols = self.PER_PAGE, self.COLS
        pages = max(1, (len(matches) + per - 1) // per)
        self.page = max(0, min(self.page, pages - 1))
        page_items = matches[self.page * per:(self.page + 1) * per]

        if not matches:
            tk.Label(self.proj_container, text="(nenhum projeto com esse nome)",
                     font=self.f_med, bg=BG, fg=MUTED).pack(pady=20)
        recent_keys = {os.path.normcase(os.path.abspath(p)) for p in self.recents}
        for i, folder in enumerate(page_items):
            name = os.path.basename(folder.rstrip("\\/")) or folder
            is_recent = os.path.normcase(os.path.abspath(folder)) in recent_keys
            label = ("⭐ " + name) if is_recent else name
            tk.Button(self.proj_container, text=label,
                      command=lambda f=folder: self._pick(f),
                      font=self.f_big, bg=BLUE, fg="white", relief="flat", bd=0,
                      cursor="hand2", wraplength=int(460 * SCALE)).grid(
                row=i // cols, column=i % cols, sticky="nsew", padx=6, pady=6)
        rows_used = (len(page_items) + cols - 1) // cols
        for c in range(cols):
            self.proj_container.grid_columnconfigure(c, weight=1, uniform="p")
        for r in range(rows_used):
            self.proj_container.grid_rowconfigure(r, weight=1, uniform="pr")
        # zera pesos das linhas que sobraram de paginas maiores
        for r in range(rows_used, per):
            self.proj_container.grid_rowconfigure(r, weight=0, uniform="pr")

        self.lbl_page.config(text=f"Página {self.page + 1} / {pages}")
        self.btn_prev.config(state="normal" if self.page > 0 else "disabled")
        self.btn_next.config(state="normal" if self.page < pages - 1 else "disabled")

    def _pick(self, folder):
        folder = os.path.abspath(folder)
        name = os.path.basename(folder.rstrip("\\/")) or folder
        # move pro topo dos recentes e salva
        key = os.path.normcase(folder)
        self.recents = [folder] + [p for p in self.recents
                                   if os.path.normcase(os.path.abspath(p)) != key]
        save_recents(self.recents)
        self._current_folder = folder
        self.last_url = None
        self.btn_web.config(bg=GRAY, text="🌐 Navegador")
        self.lbl_title.config(text=name)
        self._clear_chat()
        self._sys(f"Abrindo projeto: {folder}")
        self.engine.open_session(folder)
        self._show_chat()

    # ---- navegador --------------------------------------------------------
    def _scan_url(self, text):
        m = URL_RE.search(text or "")
        if m:
            url = (m.group(0).replace("0.0.0.0", "localhost")
                   .replace("[::1]", "localhost"))
            self.last_url = url
            self.btn_web.config(bg=GREEN, text="🌐 Abrir site")

    def _open_browser(self):
        if self.last_url:
            webbrowser.open(self.last_url)
            self._sys("Abrindo no navegador: " + self.last_url)
            return
        if self._current_folder:
            idx = os.path.join(self._current_folder, "index.html")
            if os.path.isfile(idx):
                webbrowser.open("file:///" + idx.replace("\\", "/"))
                self._sys("Abrindo index.html no navegador.")
                return
        self._sys("Nenhum endereço (localhost) detectado ainda.")

    # ---- tela de chat -----------------------------------------------------
    def _build_chat(self):
        self.chat = tk.Frame(self.root, bg=BG)

        # Container fixo embaixo (segura permissao + prompts + digitar).
        # Empacotado ANTES da area de mensagens pra SEMPRE reservar a altura;
        # assim o painel de permissao nunca fica com altura zero (invisivel).
        bottombar = tk.Frame(self.chat, bg=BG)
        bottombar.pack(side="bottom", fill="x")

        # 1) barra de digitar (base do container)
        bottom = tk.Frame(bottombar, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=8, pady=8)
        self.entry = tk.Entry(bottom, font=self.f_mono, bg="#0c0e13", fg=FG,
                              insertbackground=FG, relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=int(14 * SCALE))
        self.entry.bind("<Return>", lambda e: self._send_entry())
        self.btn_send = tk.Button(bottom, text="Enviar", command=self._send_entry,
                                  font=self.f_big, bg=GREEN, fg="white", relief="flat",
                                  bd=0, cursor="hand2", padx=int(20 * SCALE),
                                  pady=int(10 * SCALE))
        self.btn_send.pack(side="right", padx=(8, 0))
        self.btn_attach = tk.Button(bottom, text="📎", command=self._attach_file,
                                    font=self.f_big, bg=GRAY, fg="white", relief="flat",
                                    bd=0, cursor="hand2", padx=int(12 * SCALE),
                                    pady=int(10 * SCALE))
        self.btn_attach.pack(side="right", padx=(8, 0))

        # 2) prompts prontos (acima da barra de digitar)
        qp = tk.Frame(bottombar, bg=BG)
        self.qp = qp
        qp.pack(side="bottom", fill="x", padx=8, pady=(6, 0))
        for i, p in enumerate(QUICK_PROMPTS):
            short = p if len(p) <= 22 else p[:21] + "…"
            tk.Button(qp, text=short, command=lambda t=p: self._send(t),
                      font=self.f_small, bg=PURPLE, fg="white", relief="flat", bd=0,
                      cursor="hand2", padx=int(10 * SCALE), pady=int(8 * SCALE)).pack(
                side="left", padx=3, pady=3)

        # 3) painel de permissao (filho do container; aparece acima dos prompts)
        self.perm = tk.Frame(bottombar, bg="#241c12")
        self.perm_label = tk.Label(self.perm, text="", font=self.f_med, bg="#241c12",
                                   fg="#ffd58a", justify="left", anchor="w",
                                   wraplength=int(900 * SCALE))
        self.perm_label.pack(fill="x", padx=12, pady=(10, 6))
        prow = tk.Frame(self.perm, bg="#241c12")
        prow.pack(fill="x", padx=8, pady=(0, 10))
        tk.Button(prow, text="✓ APROVAR", command=lambda: self._answer_perm(True),
                  font=self.f_big, bg=GREEN, fg="white", relief="flat", bd=0,
                  height=2, cursor="hand2").pack(side="left", fill="x", expand=True,
                                                 padx=4)
        tk.Button(prow, text="✗ NEGAR", command=lambda: self._answer_perm(False),
                  font=self.f_big, bg=RED, fg="white", relief="flat", bd=0,
                  height=2, cursor="hand2").pack(side="left", fill="x", expand=True,
                                                 padx=4)

        # 4) area de mensagens (preenche todo o resto, em cima)
        cwrap = tk.Frame(self.chat, bg=BG)
        cwrap.pack(side="top", fill="both", expand=True)
        self.text = tk.Text(cwrap, bg=BG, fg=FG, font=self.f_chat, wrap="word",
                            relief="flat", padx=int(14 * SCALE), pady=int(10 * SCALE),
                            state="disabled", spacing1=4, spacing3=8,
                            highlightthickness=0)
        self.text.pack(side="left", fill="both", expand=True)
        tsb = tk.Scrollbar(cwrap, orient="vertical", command=self.text.yview,
                           width=int(28 * SCALE))
        tsb.pack(side="right", fill="y")
        self.text.configure(yscrollcommand=tsb.set)
        self.text.tag_config("user", foreground="#9ec1ff", font=self.f_med,
                             spacing1=10)
        self.text.tag_config("claude", foreground=FG)
        self.text.tag_config("tool", foreground="#d6a24a", font=self.f_mono)
        self.text.tag_config("sys", foreground=MUTED, font=self.f_small)
        self.text.tag_config("err", foreground="#ff8a80", font=self.f_med)

    def _show_picker(self):
        # reseta estado pra nunca voltar "travado"
        self._set_busy(False)
        self.perm_queue.clear()
        self.current_perm = None
        try:
            self.perm.pack_forget()
        except Exception:
            pass
        self.chat.pack_forget()
        self.picker.pack(fill="both", expand=True)
        self._folders = self._all_folders()
        self._render_projects()

    def _show_chat(self):
        self.picker.pack_forget()
        self.chat.pack(fill="both", expand=True)
        self.entry.focus_set()

    # ---- helpers de chat --------------------------------------------------
    def _append(self, text, tag, prefix=""):
        self.text.config(state="normal")
        if prefix:
            self.text.insert("end", prefix, (tag,))
        self.text.insert("end", text + "\n", (tag,))
        self.text.config(state="disabled")
        self.text.see("end")

    def _user(self, t):
        self._append(t, "user", prefix="Você:  ")

    def _assistant(self, t):
        self._append(t, "claude")

    def _tool(self, name, data):
        self._append(f"🔧 {name}\n{tool_summary(name, data)}", "tool")

    def _sys(self, t):
        self._append(t, "sys")

    def _err(self, t):
        self._append("⚠ " + t, "err")

    def _clear_chat(self):
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.config(state="disabled")

    # ---- enviar -----------------------------------------------------------
    def _send_entry(self):
        t = self.entry.get().strip()
        if t:
            self.entry.delete(0, "end")
            self._send(t)

    def _send(self, t):
        if self.busy:
            self._sys("(aguarde a resposta atual terminar)")
            return
        if not self.engine.client:
            self._err("Abra um projeto primeiro.")
            return
        self._user(t)
        self._set_busy(True)
        self.engine.send(t)

    def _set_busy(self, busy):
        self.busy = busy
        self.btn_send.config(state="disabled" if busy else "normal",
                             text="..." if busy else "Enviar")

    # ---- permissoes -------------------------------------------------------
    def _enqueue_perm(self, req_id, name, data):
        self.perm_queue.append((req_id, name, data))
        if not self.current_perm:
            self._next_perm()

    def _next_perm(self):
        if not self.perm_queue:
            self.current_perm = None
            self.perm.pack_forget()
            return
        self.current_perm = self.perm_queue.pop(0)
        _, name, data = self.current_perm
        log.info("permissao pedida: %s", name)
        self.perm_label.config(
            text=f"O Claude quer usar:  {name}\n\n{tool_summary(name, data)}")
        # aviso tambem no chat, pra ser impossivel de nao ver
        self._append(f"⚠ O Claude pediu permissão para usar {name}. "
                     f"Toque em APROVAR ou NEGAR abaixo.", "err")
        # mostra o painel logo acima dos prompts/barra de digitar
        self.perm.pack(side="bottom", fill="x")
        self.perm.lift()

    def _answer_perm(self, allow):
        if not self.current_perm:
            return
        req_id, name, _ = self.current_perm
        self.engine.resolve_permission(req_id, allow)
        self._sys(("✓ Aprovado: " if allow else "✗ Negado: ") + name)
        self.current_perm = None
        self._next_perm()

    # ---- loop de eventos vindos do motor ---------------------------------
    def _drain(self):
        # IMPORTANTE: cada evento e tratado em try/except proprio, e o after()
        # fica no finally. Assim um erro num evento NUNCA mata o loop (nao trava).
        try:
            while True:
                try:
                    ev = self.ui_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    self._handle_event(ev)
                except Exception:
                    log.exception("erro tratando evento %s", ev[0] if ev else "?")
                    try:
                        self._set_busy(False)
                    except Exception:
                        pass
        finally:
            self.root.after(80, self._drain)

    def _handle_event(self, ev):
        kind = ev[0]
        if kind == "session_ready":
            self._sys("Pronto. Pode mandar sua mensagem.")
        elif kind == "assistant":
            self._assistant(ev[1])
            self._scan_url(ev[1])
        elif kind == "tool":
            self._tool(ev[1], ev[2])
            self._scan_url(str(ev[2]))
        elif kind == "tool_result":
            txt = ev[1]
            short = txt if len(txt) <= 500 else txt[:500] + " …"
            self._append(short, "sys")
            self._scan_url(txt)
        elif kind == "ask_permission":
            self._enqueue_perm(ev[1], ev[2], ev[3])
        elif kind == "turn_start":
            self._set_busy(True)
        elif kind == "turn_done":
            self._set_busy(False)
            if ev[1]:
                self._sys(f"(custo desta volta: ${ev[1]:.4f})")
        elif kind == "error":
            self._err(ev[1])
            self._set_busy(False)

    def _restart(self):
        try:
            self.engine.shutdown()
        except Exception:
            pass
        self.root.destroy()
        subprocess.Popen([sys.executable] + sys.argv)

    def _on_close(self):
        try:
            self.engine.shutdown()
        except Exception:
            pass
        self.root.destroy()


def main():
    _hide_console()
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
