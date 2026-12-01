"""Subprocessos sem janela de console no Windows (P34).

O app empacotado nao tem console (console=False). Nesse caso, todo subprocesso
de console (claude.exe do SDK, `claude auth status`, `--print`, .cmd do npm,
taskkill, netstat...) ganha uma janela preta propria. A correcao e criar todos
com CREATE_NO_WINDOW.

- `NOWIN`: kwargs prontos (`**NOWIN`) para subprocess.* e asyncio.create_subprocess_*.
- `install()`: rede de seguranca que aplica o flag em TODO subprocess.Popen do processo,
  inclusive os criados por bibliotecas (o transporte do Claude Agent SDK usa
  anyio.open_process, que nao repassa creationflags).
"""
import subprocess
import sys

CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
CREATE_NEW_CONSOLE = 0x00000010

IS_WINDOWS = sys.platform == "win32"

# `**NOWIN` e vazio fora do Windows.
NOWIN = {"creationflags": CREATE_NO_WINDOW} if IS_WINDOWS else {}


def hidden_startupinfo():
    """STARTUPINFO com a janela escondida (SW_HIDE). So Windows; None nos demais.
    Use apenas para apps de CONSOLE: apps graficos (explorer, code) esconderiam a propria janela."""
    if not IS_WINDOWS:
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return si


def merge_flags(flags):
    """Soma CREATE_NO_WINDOW a flags existentes, sem conflitar com DETACHED/NEW_CONSOLE."""
    flags = int(flags or 0)
    if flags & (DETACHED_PROCESS | CREATE_NEW_CONSOLE):
        return flags
    return flags | CREATE_NO_WINDOW


_installed = False
_orig_init = None


def install():
    """Faz todo subprocess.Popen do processo nascer com CREATE_NO_WINDOW (Windows). Idempotente."""
    global _installed, _orig_init
    if _installed or not IS_WINDOWS:
        return False
    _orig_init = subprocess.Popen.__init__

    def _init(self, *args, **kwargs):
        kwargs["creationflags"] = merge_flags(kwargs.get("creationflags"))
        return _orig_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = _init
    _installed = True
    return True
