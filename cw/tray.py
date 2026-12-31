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
from cw.nowindow import NOWIN
import sys
import webbrowser

from cw.version import __version__

log = logging.getLogger(__name__)


def _icon_path(here: str, names=("icon-tray.png", "icon-192.png", "icon-512.png")) -> str:
    """Icone da bandeja (glifo do Orbita sem azulejo, legivel em 16px); cai no icone do app."""
    for name in names:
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
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True, **NOWIN)
        else:
            subprocess.run(["xclip", "-selection", "clipboard"],
                           input=text.encode("utf-8"), check=True, **NOWIN)
        return True
    except Exception:
        return False


def fetch_pair_link(url: str, timeout: float = 8.0):
    """Pede ao proprio servidor (loopback) um link de pareamento novo (uso unico, 10 min).
    Devolve o melhor link (publico > Tailscale > rede de casa) ou None (sem login/banco)."""
    import json
    import urllib.request
    from urllib.parse import urlparse
    port = urlparse(url).port
    if not port:
        return None
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api/pair/code", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            links = (json.loads(r.read().decode("utf-8")) or {}).get("links") or {}
    except Exception:
        return None
    return links.get("public") or links.get("https") or links.get("tailscale") or links.get("lan")


def _copy_mobile_link(url: str, notify=None) -> None:
    """"Copiar link do celular": copia o link de PAREAMENTO (entra direto, uso unico);
    sem login/banco (modo token) cai para o endereco antigo."""
    import threading

    def _run():
        link = fetch_pair_link(url)
        ok = _copy_to_clipboard(link or url)
        if notify:
            try:
                notify("Órbita", ("Link de pareamento copiado. Vale por 10 minutos e só uma vez."
                                  if link else "Endereço copiado.") if ok else "Não foi possível copiar.")
            except Exception:
                pass
    threading.Thread(target=_run, name="orbita-tray-copy", daemon=True).start()


_TRAY_NOTIFIER = None   # callable(titulo, texto) definido pela bandeja ativa (P33)


def notify(title: str, text: str) -> bool:
    """Aviso na bandeja/barra de menu (ex.: tarefa em segundo plano terminou). False se não há bandeja."""
    fn = _TRAY_NOTIFIER
    if fn is None:
        return False
    try:
        fn(title, text)
        return True
    except Exception:
        log.exception("bandeja: notify falhou")
        return False


def _updater():
    try:
        from cw import updater
        return updater.get_updater()
    except Exception:
        return None


_updates_opener = None      # callable(): traz a janela ja na secao Atualizacoes (definido pelo appwindow)


def set_updates_opener(fn) -> None:
    global _updates_opener
    _updates_opener = fn


def _msgbox(title: str, text: str) -> None:
    """Ultimo recurso quando a notificacao da bandeja falha: caixa de dialogo (Windows)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, title, 0x40 | 0x40000)   # INFO | TOPMOST
    except Exception:
        log.exception("bandeja: MessageBox falhou")


def _check_updates_async() -> None:
    """Item "Buscar atualizacoes": consulta em thread e SEMPRE responde (notificacao com o
    resultado; se achou versao nova, abre a janela na secao Atualizacoes)."""
    import threading
    u = _updater()
    if u is None:
        _msgbox("Órbita", "O atualizador não está disponível nesta execução.")
        return

    def _run():
        try:
            st = u.check(manual=True)
        except Exception:
            log.exception("bandeja: busca de atualizacoes falhou")
            _msgbox("Órbita", "Não foi possível buscar atualizações. Veja o updater.log.")
            return
        if st.get("check_result", {}) and st["check_result"].get("kind") == "available" and _updates_opener:
            try:
                _updates_opener()
            except Exception:
                log.exception("bandeja: nao abriu a secao Atualizacoes")
    threading.Thread(target=_run, name="orbita-tray-check", daemon=True).start()


def _build_pystray_icon(url: str, here: str, on_quit, on_open=None,
                        on_open_browser=None, on_pair=None):
    import pystray
    from PIL import Image

    path = _icon_path(here)
    image = Image.open(path).convert("RGBA") if path else Image.new(
        "RGBA", (64, 64), (59, 130, 246, 255))
    on_open = on_open or (lambda: webbrowser.open(url))
    on_open_browser = on_open_browser or (lambda: webbrowser.open(url))

    def _quit(icon, _item):
        try:
            on_quit()
        finally:
            icon.stop()

    def _supported():
        u = _updater()
        return bool(u and u.supported)

    def _new_label(_item):
        u = _updater()
        av = u.available if u else None
        return f"Nova versão {av['version']} — abrir para atualizar" if av else ""

    menu = pystray.Menu(
        pystray.MenuItem("Abrir Órbita", lambda i, it: on_open(), default=True),
        pystray.MenuItem("Abrir no navegador", lambda i, it: on_open_browser()),
        pystray.MenuItem("Parear celular", lambda i, it: (on_pair or on_open)()),
        pystray.MenuItem("Copiar link do celular",
                         lambda i, it: _copy_mobile_link(url, lambda t, m: icon.notify(m, t))),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(_new_label, lambda i, it: (_updates_opener or on_open)(),
                         visible=lambda it: bool(_updater() and _updater().available)),
        pystray.MenuItem("Buscar atualizações", lambda i, it: _check_updates_async(),
                         visible=lambda it: _supported()),
        pystray.MenuItem(f"Versão {__version__}", None, enabled=False),
        pystray.MenuItem("Atualize pelo git", None, enabled=False,
                         visible=lambda it: not _supported()),
        pystray.MenuItem("Sair", _quit),
    )
    icon = pystray.Icon("orbita", image, f"Órbita {__version__}", menu)
    global _TRAY_NOTIFIER
    _TRAY_NOTIFIER = lambda title, text: icon.notify(text, title)
    u = _updater()
    if u is not None:
        def _notify(title, text):
            try:
                icon.notify(text, title)
            except Exception:
                log.exception("bandeja: notificacao falhou; usando caixa de dialogo")
                _msgbox(title, text)
        u.notifier = _notify
    return icon


def _run_pystray(url: str, here: str, on_quit, on_open=None,
                 on_open_browser=None, on_pair=None) -> None:
    _build_pystray_icon(url, here, on_quit, on_open, on_open_browser, on_pair).run()


def start_tray_detached(url: str, here: str, on_quit, on_open=None,
                        on_open_browser=None, on_pair=None):
    """Sobe a bandeja SEM ocupar a thread principal (que fica com a janela
    pywebview). Devolve o Icon do pystray, ou None se nao der."""
    try:
        icon = _build_pystray_icon(url, here, on_quit, on_open, on_open_browser, on_pair)
        icon.run_detached()
        return icon
    except Exception:
        log.exception("bandeja: nao subiu em modo destacado")
        return None


def _run_rumps(url: str, here: str, on_quit, on_open=None,
               on_open_browser=None, on_pair=None) -> None:
    import rumps

    on_open = on_open or (lambda: webbrowser.open(url))
    on_open_browser = on_open_browser or (lambda: webbrowser.open(url))

    class App(rumps.App):
        def __init__(self):
            # Barra de menu do Mac: imagem TEMPLATE monocromatica (o macOS pinta conforme o tema)
            _tpl = _icon_path(here, ("icon-tray-template@2x.png", "icon-tray-template.png"))
            super().__init__("Órbita", icon=(_tpl or _icon_path(here) or None),
                             template=bool(_tpl), quit_button=None)
            global _TRAY_NOTIFIER
            _TRAY_NOTIFIER = lambda title, text: rumps.notification(title, None, text)
            u = _updater()
            items = ["Abrir Órbita", "Abrir no navegador", "Parear celular", "Copiar link do celular", None]
            if u is not None and u.supported:
                items.append("Buscar atualizações")
            items += [rumps.MenuItem(f"Versão {__version__}")]
            if u is None or not u.supported:
                items.append(rumps.MenuItem("Atualize pelo git"))
            items.append("Sair")
            self.menu = items
            if u is not None:
                u.notifier = lambda title, text: rumps.notification(title, None, text)

        @rumps.clicked("Abrir Órbita")
        def _open(self, _):
            on_open()

        @rumps.clicked("Abrir no navegador")
        def _open_browser(self, _):
            on_open_browser()

        @rumps.clicked("Buscar atualizações")
        def _check_updates(self, _):
            _check_updates_async()

        @rumps.clicked("Parear celular")
        def _pair(self, _):
            (on_pair or on_open)()

        @rumps.clicked("Copiar link do celular")
        def _copy(self, _):
            _copy_mobile_link(url, lambda t, m: rumps.notification(t, None, m))

        @rumps.clicked("Sair")
        def _quit(self, _):
            try:
                on_quit()
            finally:
                rumps.quit_application()

    App().run()


def run_tray(url: str, here: str, on_quit, on_open=None,
             on_open_browser=None, on_pair=None) -> bool:
    """Bloqueia na thread principal ate o usuario sair. False = sem bandeja."""
    attempts = [_run_pystray]
    if sys.platform == "darwin":
        attempts.append(_run_rumps)
    for fn in attempts:
        try:
            fn(url, here, on_quit, on_open, on_open_browser, on_pair)
            return True
        except ImportError as e:
            log.warning("bandeja: %s indisponivel (%s)", fn.__name__, e)
        except Exception:
            log.exception("bandeja: %s falhou", fn.__name__)
    return False
