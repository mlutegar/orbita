# -*- coding: utf-8 -*-
"""Icone de bandeja do Orbita (Windows/Mac/Linux).

O servidor (uvicorn) roda numa thread; a bandeja ocupa a thread PRINCIPAL
(exigencia do pystray no macOS e do rumps). Menu: Abrir, Copiar endereco, Sair.

  - Windows/Linux: pystray + Pillow.
  - macOS: tenta pystray; se nao subir na thread principal, cai no rumps.
Se nenhuma lib de bandeja estiver disponivel, devolve False e o chamador segue
sem bandeja (servidor na thread principal).
"""
import logging
import os
import subprocess
import sys
import webbrowser

from cw.version import __version__

log = logging.getLogger(__name__)


def _icon_path(here: str) -> str:
    for name in ("icon-192.png", "icon-512.png"):
        p = os.path.join(here, "static", name)
        if os.path.exists(p):
            return p
    return ""


def _copy_to_clipboard(text: str) -> bool:
    try:
        if sys.platform == "win32":
            subprocess.run(["clip"], input=text.encode("utf-16-le"), check=True,
                           creationflags=0x08000000)  # CREATE_NO_WINDOW
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        else:
            subprocess.run(["xclip", "-selection", "clipboard"],
                           input=text.encode("utf-8"), check=True)
        return True
    except Exception:
        return False


def _run_pystray(url: str, here: str, on_quit) -> None:
    import pystray
    from PIL import Image

    path = _icon_path(here)
    image = Image.open(path).convert("RGBA") if path else Image.new(
        "RGBA", (64, 64), (59, 130, 246, 255))

    def _quit(icon, _item):
        try:
            on_quit()
        finally:
            icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Abrir Órbita", lambda i, it: webbrowser.open(url),
                         default=True),
        pystray.MenuItem("Copiar endereço", lambda i, it: _copy_to_clipboard(url)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(f"Versão {__version__}", None, enabled=False),
        pystray.MenuItem("Sair", _quit),
    )
    pystray.Icon("orbita", image, f"Órbita {__version__}", menu).run()


def _run_rumps(url: str, here: str, on_quit) -> None:
    import rumps

    class App(rumps.App):
        def __init__(self):
            super().__init__("Órbita", icon=_icon_path(here) or None,
                             quit_button=None)
            self.menu = ["Abrir Órbita", "Copiar endereço", None, "Sair"]

        @rumps.clicked("Abrir Órbita")
        def _open(self, _):
            webbrowser.open(url)

        @rumps.clicked("Copiar endereço")
        def _copy(self, _):
            _copy_to_clipboard(url)

        @rumps.clicked("Sair")
        def _quit(self, _):
            try:
                on_quit()
            finally:
                rumps.quit_application()

    App().run()


def run_tray(url: str, here: str, on_quit) -> bool:
    """Bloqueia na thread principal ate o usuario sair. False = sem bandeja."""
    attempts = [_run_pystray]
    if sys.platform == "darwin":
        attempts.append(_run_rumps)
    for fn in attempts:
        try:
            fn(url, here, on_quit)
            return True
        except ImportError as e:
            log.warning("bandeja: %s indisponivel (%s)", fn.__name__, e)
        except Exception:
            log.exception("bandeja: %s falhou", fn.__name__)
    return False
