# -*- coding: utf-8 -*-
"""
Claude Touch - painel de botoes GRANDES para mexer no Claude Code pelo celular
(via area de trabalho remota: AnyDesk / TeamViewer / RDP / Chrome Remote Desktop).

Como funciona:
  - Botoes de PROJETO abrem o `claude` ja na pasta certa, numa janela de terminal.
  - Botoes de CONTROLE (Confirmar / Cancelar / setas / 1 2 3 / Ctrl+C) mandam a
    tecla direto pro terminal do Claude -> resolve os prompts minusculos no toque.
  - Botoes de PROMPT PRONTO e o campo de texto evitam ter que digitar no terminal.

So precisa de Python (a lib tkinter ja vem junto no Windows). Sem pip install.

================ CONFIG: edite so esta parte ================
"""

# Pastas que aparecem como botoes de projeto (caminhos completos):
PROJECT_FOLDERS = [
    r"C:\Users\mlute\gerenciar_claude_no_iphone",
]

# (Opcional) Pastas-raiz: cada SUBPASTA imediata vira um botao automaticamente.
# Ex.: r"C:\Users\mlute\projetos" cria um botao pra cada projeto la dentro.
SCAN_ROOTS = [
    r"C:\Users\mlute\PycharmProjects",
]

# Prompts prontos (clicar = manda o texto + Enter pro Claude):
QUICK_PROMPTS = [
    "continue",
    "explique o que voce acabou de fazer",
    "rode os testes",
    "faca commit das mudancas com uma boa mensagem",
    "resuma o estado atual do projeto",
]

# Comando que inicia o Claude (normalmente so "claude"):
CLAUDE_CMD = "claude"

# Tamanho geral dos botoes/textos. Aumente se ainda estiver pequeno no celular.
SCALE = 1.0

# ================ FIM DA CONFIG ================

import os
import sys
import time
import ctypes
from ctypes import wintypes
import subprocess
import tkinter as tk
from tkinter import font as tkfont

# ---------------------------------------------------------------------------
# Envio de teclas para a janela do terminal do Claude (Windows / ctypes puro)
# ---------------------------------------------------------------------------
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

wintypes.ULONG_PTR = wintypes.WPARAM
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_RETURN = 0x0D
VK_ESCAPE = 0x1B
VK_UP = 0x26
VK_DOWN = 0x28
VK_CONTROL = 0x11
VK_C = 0x43


class KEYBDINPUT(ctypes.Structure):
    _fields_ = (("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", wintypes.ULONG_PTR))


class MOUSEINPUT(ctypes.Structure):
    _fields_ = (("dx", wintypes.LONG),
                ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", wintypes.ULONG_PTR))


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = (("uMsg", wintypes.DWORD),
                ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD))


class _INPUTUNION(ctypes.Union):
    _fields_ = (("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT))


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = (("type", wintypes.DWORD), ("u", _INPUTUNION))


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT


def _vk(vk, up=False):
    return INPUT(type=INPUT_KEYBOARD,
                 u=_INPUTUNION(ki=KEYBDINPUT(vk, 0,
                                             KEYEVENTF_KEYUP if up else 0, 0, 0)))


def _char(ch, up=False):
    flags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if up else 0)
    return INPUT(type=INPUT_KEYBOARD,
                 u=_INPUTUNION(ki=KEYBDINPUT(0, ord(ch), flags, 0, 0)))


def _send(inputs):
    n = len(inputs)
    arr = (INPUT * n)(*inputs)
    user32.SendInput(n, arr, ctypes.sizeof(INPUT))


def _focus(hwnd):
    """Traz a janela do terminal para frente para receber as teclas."""
    SW_RESTORE = 9
    user32.ShowWindow(hwnd, SW_RESTORE)
    fg = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    tid_fg = user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
    tid_self = kernel32.GetCurrentThreadId()
    user32.AttachThreadInput(tid_self, tid_fg, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    user32.AttachThreadInput(tid_self, tid_fg, False)
    time.sleep(0.08)


def find_windows(substr):
    """Lista (hwnd, titulo) das janelas visiveis cujo titulo contem `substr`."""
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        if substr.lower() in buf.value.lower():
            found.append((hwnd, buf.value))
        return True

    user32.EnumWindows(cb, 0)
    return found


# ---------------------------------------------------------------------------
# Aplicativo
# ---------------------------------------------------------------------------
TITLE_TOKEN = "CLAUDE_TOUCH"

BG = "#101218"
CARD = "#1b1f2a"
FG = "#e8eaf0"
MUTED = "#8b90a0"
BLUE = "#2d6cdf"
GREEN = "#1f9d55"
RED = "#c0392b"
GRAY = "#3a3f4b"
AMBER = "#b9770e"


class App:
    def __init__(self, root):
        self.root = root
        self.active_hwnd = None
        self.active_name = None
        self.session_counter = 0

        root.title("Claude Touch")
        root.configure(bg=BG)
        try:
            root.state("zoomed")  # maximiza no Windows
        except tk.TclError:
            pass

        s = SCALE
        self.f_big = tkfont.Font(family="Segoe UI", size=int(20 * s), weight="bold")
        self.f_med = tkfont.Font(family="Segoe UI", size=int(15 * s), weight="bold")
        self.f_small = tkfont.Font(family="Segoe UI", size=int(12 * s))
        self.f_mono = tkfont.Font(family="Consolas", size=int(14 * s))

        self._build_scroll_area()
        self._build_status()
        self._build_projects()
        self._build_controls()
        self._build_prompts()
        self._build_text_input()

        self._refresh_status()

    # ---- estrutura com rolagem (caso tenha muitos botoes) -----------------
    def _build_scroll_area(self):
        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb = tk.Scrollbar(self.root, orient="vertical",
                          command=self.canvas.yview, width=int(30 * SCALE))
        sb.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=sb.set)

        self.body = tk.Frame(self.canvas, bg=BG)
        self.win = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>",
                       lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfig(self.win, width=e.width))
        # rolagem com roda do mouse (alguns apps de acesso remoto enviam isso)
        self.canvas.bind_all("<MouseWheel>",
                             lambda e: self.canvas.yview_scroll(int(-e.delta / 60), "units"))

    def _section(self, title):
        frame = tk.Frame(self.body, bg=BG)
        frame.pack(fill="x", padx=int(14 * SCALE), pady=(int(10 * SCALE), 0))
        tk.Label(frame, text=title, font=self.f_med, bg=BG, fg=MUTED).pack(anchor="w")
        inner = tk.Frame(frame, bg=BG)
        inner.pack(fill="x", pady=(int(4 * SCALE), 0))
        return inner

    def _btn(self, parent, text, cmd, bg, font=None, height=2):
        b = tk.Button(parent, text=text, command=cmd, font=font or self.f_big,
                      bg=bg, fg="white", activebackground=bg, activeforeground="white",
                      relief="flat", bd=0, height=height, cursor="hand2",
                      wraplength=int(420 * SCALE), justify="center")
        return b

    # ---- status -----------------------------------------------------------
    def _build_status(self):
        bar = tk.Frame(self.body, bg=CARD)
        bar.pack(fill="x", padx=int(14 * SCALE), pady=(int(12 * SCALE), 0))
        self.status = tk.Label(bar, text="", font=self.f_med, bg=CARD, fg=FG,
                               anchor="w", padx=int(12 * SCALE), pady=int(10 * SCALE))
        self.status.pack(side="left", fill="x", expand=True)
        self._btn(bar, "Procurar\njanela", self._detect_window, GRAY,
                  font=self.f_small, height=2).pack(side="right", padx=6, pady=6)
        self._btn(bar, "🔄 Reiniciar", self._restart, "#2e7d32",
                  font=self.f_small, height=2).pack(side="right", padx=6, pady=6)

    def _refresh_status(self):
        if self.active_hwnd and user32.IsWindow(self.active_hwnd):
            self.status.config(text=f"Sessao ativa:  {self.active_name}", fg=GREEN)
        else:
            self.active_hwnd = None
            self.status.config(
                text="Nenhuma sessao ativa. Toque num projeto para iniciar o Claude.",
                fg=AMBER)

    # ---- projetos ---------------------------------------------------------
    def _all_folders(self):
        folders = list(PROJECT_FOLDERS)
        for root_dir in SCAN_ROOTS:
            if os.path.isdir(root_dir):
                for name in sorted(os.listdir(root_dir)):
                    full = os.path.join(root_dir, name)
                    if os.path.isdir(full):
                        folders.append(full)
        # remove duplicados preservando ordem
        seen, out = set(), []
        for f in folders:
            key = os.path.normcase(os.path.abspath(f))
            if key not in seen:
                seen.add(key)
                out.append(f)
        return out

    def _build_projects(self):
        inner = self._section("PROJETOS  -  busque e toque para abrir o Claude")
        self._folders = self._all_folders()

        # barra de busca: digita parte do nome -> filtra os botoes na hora
        row = tk.Frame(inner, bg=BG)
        row.pack(fill="x")
        self.search = tk.Entry(row, font=self.f_mono, bg="#0c0e13", fg=FG,
                               insertbackground=FG, relief="flat")
        self.search.pack(side="left", fill="x", expand=True, ipady=int(12 * SCALE),
                         padx=(int(6 * SCALE), 0), pady=int(6 * SCALE))
        self.search.insert(0, "")
        self.search.bind("<KeyRelease>", lambda e: self._render_projects())
        tk.Button(row, text="X", command=self._clear_search, font=self.f_med,
                  bg=GRAY, fg="white", activebackground=GRAY, relief="flat", bd=0,
                  width=3, cursor="hand2").pack(side="right", padx=int(6 * SCALE),
                                                pady=int(6 * SCALE))

        self.proj_container = tk.Frame(inner, bg=BG)
        self.proj_container.pack(fill="x")
        self._render_projects()

    def _clear_search(self):
        self.search.delete(0, "end")
        self._render_projects()

    def _render_projects(self):
        for w in self.proj_container.winfo_children():
            w.destroy()
        flt = self.search.get().strip().lower()
        matches = [f for f in self._folders
                   if flt in (os.path.basename(f.rstrip("\\/")) or f).lower()]
        cols = 2
        for i, folder in enumerate(matches):
            name = os.path.basename(folder.rstrip("\\/")) or folder
            b = self._btn(self.proj_container, name,
                          lambda f=folder: self.launch(f), BLUE)
            b.grid(row=i // cols, column=i % cols, sticky="ew",
                   padx=int(6 * SCALE), pady=int(6 * SCALE))
        for c in range(cols):
            self.proj_container.grid_columnconfigure(c, weight=1, uniform="proj")
        if not matches:
            tk.Label(self.proj_container, text="(nenhum projeto com esse nome)",
                     font=self.f_small, bg=BG, fg=MUTED).grid(row=0, column=0,
                                                              columnspan=2, pady=8)

    # ---- controles (mandam tecla pro terminal) ----------------------------
    def _build_controls(self):
        inner = self._section("CONTROLES  -  enviam a tecla pro Claude")
        grid = [
            [("✓ CONFIRMAR\n(Enter)", lambda: self.key(VK_RETURN), GREEN),
             ("✗ CANCELAR\n(Esc)", lambda: self.key(VK_ESCAPE), RED)],
            [("↑ Subir", lambda: self.key(VK_UP), GRAY),
             ("↓ Descer", lambda: self.key(VK_DOWN), GRAY)],
            [("Opcao 1", lambda: self.digit("1"), GRAY),
             ("Opcao 2", lambda: self.digit("2"), GRAY)],
            [("Opcao 3", lambda: self.digit("3"), GRAY),
             ("Interromper\n(Ctrl+C)", self.ctrl_c, AMBER)],
        ]
        for r, rowdef in enumerate(grid):
            for c, (txt, cmd, color) in enumerate(rowdef):
                self._btn(inner, txt, cmd, color).grid(
                    row=r, column=c, sticky="ew",
                    padx=int(6 * SCALE), pady=int(6 * SCALE))
        for c in range(2):
            inner.grid_columnconfigure(c, weight=1, uniform="ctrl")

    # ---- prompts prontos --------------------------------------------------
    def _build_prompts(self):
        inner = self._section("PROMPTS PRONTOS  -  envia o texto + Enter")
        cols = 2
        for i, p in enumerate(QUICK_PROMPTS):
            b = self._btn(inner, p, lambda t=p: self.text(t, enter=True), "#5b3d8c",
                          font=self.f_med, height=2)
            b.grid(row=i // cols, column=i % cols, sticky="ew",
                   padx=int(6 * SCALE), pady=int(6 * SCALE))
        for c in range(cols):
            inner.grid_columnconfigure(c, weight=1, uniform="prompt")

    # ---- campo de texto livre --------------------------------------------
    def _build_text_input(self):
        inner = self._section("DIGITAR  -  manda o que voce escrever")
        self.entry = tk.Entry(inner, font=self.f_mono, bg="#0c0e13", fg=FG,
                              insertbackground=FG, relief="flat")
        self.entry.grid(row=0, column=0, columnspan=2, sticky="ew",
                        ipady=int(12 * SCALE), padx=int(6 * SCALE), pady=int(6 * SCALE))
        self.entry.bind("<Return>", lambda e: self._send_entry(enter=True))
        self._btn(inner, "Enviar + Enter", lambda: self._send_entry(enter=True), GREEN,
                  font=self.f_med, height=2).grid(
            row=1, column=0, sticky="ew", padx=int(6 * SCALE), pady=int(6 * SCALE))
        self._btn(inner, "Enviar sem Enter", lambda: self._send_entry(enter=False), GRAY,
                  font=self.f_med, height=2).grid(
            row=1, column=1, sticky="ew", padx=int(6 * SCALE), pady=int(6 * SCALE))
        for c in range(2):
            inner.grid_columnconfigure(c, weight=1, uniform="txt")
        # espaco no fim para nao colar na borda inferior
        tk.Frame(self.body, bg=BG, height=int(20 * SCALE)).pack()

    def _send_entry(self, enter):
        txt = self.entry.get()
        if txt:
            self.text(txt, enter=enter)
            self.entry.delete(0, "end")

    # ---- acoes ------------------------------------------------------------
    def launch(self, folder):
        if not os.path.isdir(folder):
            self.status.config(text=f"Pasta nao encontrada: {folder}", fg=RED)
            return
        self.session_counter += 1
        name = os.path.basename(folder.rstrip("\\/")) or folder
        title = f"{TITLE_TOKEN} :: {name} :: {self.session_counter}"
        inner_cmd = f'title {title} & cd /d "{folder}" & {CLAUDE_CMD}'
        try:
            # conhost forca o console classico (HWND detectavel, ao inves do
            # Windows Terminal). Se falhar, abre console normal como fallback.
            subprocess.Popen(["conhost.exe", "cmd", "/k", inner_cmd])
        except FileNotFoundError:
            subprocess.Popen(["cmd", "/k", inner_cmd],
                             creationflags=0x00000010)  # CREATE_NEW_CONSOLE
        self.active_name = name
        self.status.config(text=f"Abrindo {name} ...", fg=FG)
        # espera o console aparecer e captura o HWND pelo titulo unico
        self.root.after(1300, lambda t=title, n=name: self._capture(t, n))

    def _capture(self, title, name):
        wins = find_windows(title)
        if wins:
            self.active_hwnd = wins[0][0]
            self.active_name = name
        self._refresh_status()

    def _detect_window(self):
        wins = find_windows(TITLE_TOKEN)
        if not wins:
            self.status.config(text="Nenhuma janela do Claude encontrada.", fg=RED)
            return
        # pega a ultima (mais recente)
        self.active_hwnd = wins[-1][0]
        self.active_name = wins[-1][1].split("::")[-2].strip() if "::" in wins[-1][1] else "?"
        self._refresh_status()

    def _need_session(self):
        if not (self.active_hwnd and user32.IsWindow(self.active_hwnd)):
            self.active_hwnd = None
            self.status.config(
                text="Sem sessao ativa. Abra um projeto (ou use 'Procurar janela').",
                fg=RED)
            return False
        return True

    def key(self, vk):
        if not self._need_session():
            return
        _focus(self.active_hwnd)
        _send([_vk(vk), _vk(vk, up=True)])

    def text(self, s, enter=False):
        """Manda texto pro terminal via colar (clipboard + Ctrl+V).
        Bem mais confiavel que digitar caractere-a-caractere no TUI do Claude."""
        if not self._need_session():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(s)
        self.root.update_idletasks()
        _focus(self.active_hwnd)
        time.sleep(0.05)
        VK_V = 0x56
        _send([_vk(VK_CONTROL), _vk(VK_V), _vk(VK_V, up=True), _vk(VK_CONTROL, up=True)])
        if enter:
            time.sleep(0.12)
            _send([_vk(VK_RETURN), _vk(VK_RETURN, up=True)])

    def digit(self, d):
        """Manda uma tecla de numero (para menus de opcao 1/2/3 do Claude)."""
        if not self._need_session():
            return
        _focus(self.active_hwnd)
        vk = 0x30 + int(d)  # '0'..'9' = 0x30..0x39
        _send([_vk(vk), _vk(vk, up=True)])

    def ctrl_c(self):
        if not self._need_session():
            return
        _focus(self.active_hwnd)
        _send([_vk(VK_CONTROL), _vk(VK_C), _vk(VK_C, up=True), _vk(VK_CONTROL, up=True)])

    def _restart(self):
        self.root.destroy()
        subprocess.Popen([sys.executable] + sys.argv)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
