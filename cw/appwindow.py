# -*- coding: utf-8 -*-
"""Janela propria do Orbita (app instalado) - "o Orbita como app de verdade".

O servidor continua o mesmo (uvicorn numa thread); a interface web nao muda.
Por cima dele o app instalado abre uma janela nativa (pywebview: WebView2 no
Windows, WKWebView no Mac) em vez de uma aba do navegador.

Modos, nesta ordem de preferencia (`choose_mode`):
  window       janela nativa pywebview (precisa de WebView2 no Windows)
  app-browser  Edge/Chrome em --app=<url> (janela sem barra de endereco)
  browser      navegador padrao
  none         sem janela (modo fonte, servidor/docker, --no-tray, CI)

A bandeja/barra de menu fica no ar nos tres primeiros: fechar a janela so
esconde; "Sair" na bandeja encerra tudo. Instancia unica: abrir o app de novo
chama POST /api/app/show da instancia que ja roda (`activate_existing`).

Tudo que nao depende de GUI (escolha de modo, geometria, classificacao de URL,
instancia unica) e funcao pura e tem teste; a parte que toca no pywebview fica
em `AppController`.
"""
import json
import logging
import os
import shutil
import subprocess
from cw.nowindow import NOWIN
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from cw import winmgr
from urllib.parse import parse_qs, urlparse

log = logging.getLogger("orbita.window")

TITLE = "Órbita"
DEFAULT_SIZE = (1280, 820)
MIN_SIZE = (900, 600)
STATE_FILE = "orbita_window.json"

MODE_WINDOW = "window"
MODE_APP_BROWSER = "app-browser"
MODE_BROWSER = "browser"
MODE_NONE = "none"

CLOSE_NOTICE = ("O Órbita continua rodando na bandeja (barra de menu no Mac) "
                "e o celular continua acessando.\n\n"
                "Para abrir a janela de novo, clique no ícone da bandeja. "
                "Para encerrar de vez, use Sair no menu da bandeja.")

MIC_HINT = ("Microfone indisponível nesta janela. "
            "Abra o Órbita no navegador para gravar áudio.")


# ── decisao de modo (funcoes puras) ──────────────────────────────────────────

def wants_app(frozen: bool, env: dict, argv: list) -> tuple:
    """(quer_bandeja, quer_janela) a partir do ambiente.

    Janela = app instalado (congelado) ou ORBITA_WINDOW=1. Sempre implica
    bandeja (e' ela que mantem o Orbita vivo com a janela fechada). Desligam
    tudo: --no-tray, ORBITA_TRAY=0. Desliga so a janela: --no-window,
    ORBITA_WINDOW=0.
    """
    tray_env = (env.get("ORBITA_TRAY") or "").strip()
    win_env = (env.get("ORBITA_WINDOW") or "").strip()
    no_tray = "--no-tray" in argv
    tray_wanted = ((frozen and tray_env != "0") or tray_env == "1") and not no_tray
    win_wanted = ((frozen and win_env != "0") or win_env == "1") \
        and "--no-window" not in argv and not no_tray and tray_env != "0"
    return (tray_wanted or win_wanted), win_wanted


def find_app_browser(platform: str = None, env: dict = None,
                     exists=os.path.exists, which=shutil.which):
    """Caminho do Edge/Chrome para o modo --app, ou None."""
    platform = platform or sys.platform
    env = os.environ if env is None else env
    cands = []
    if platform == "win32":
        pf = env.get("ProgramFiles", r"C:\Program Files")
        pf86 = env.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local = env.get("LOCALAPPDATA", "")
        for base in (pf86, pf):
            cands.append(base + r"\Microsoft\Edge\Application\msedge.exe")
        for base in (pf, pf86, local):
            if base:
                cands.append(base + r"\Google\Chrome\Application\chrome.exe")
    elif platform == "darwin":
        cands = ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                 "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    else:
        for name in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
            p = which(name)
            if p:
                return p
    for c in cands:
        if exists(c):
            return c
    return None


def webview2_available(platform: str = None) -> bool:
    """Windows: o runtime WebView2 (Edge Chromium) esta instalado?"""
    if (platform or sys.platform) != "win32":
        return True
    try:
        import winreg
    except ImportError:
        return False
    base = r"\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft" + base),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft" + base),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft" + base),
    ]
    for root, sub in keys:
        try:
            with winreg.OpenKey(root, sub) as k:
                pv, _ = winreg.QueryValueEx(k, "pv")
                if pv and pv != "0.0.0.0":
                    return True
        except OSError:
            continue
    return False


def webview_available(platform: str = None) -> bool:
    """pywebview importavel e com backend utilizavel nesta maquina."""
    try:
        import webview  # noqa: F401
    except Exception as e:
        log.warning("janela: pywebview indisponivel (%s)", e)
        return False
    if not webview2_available(platform):
        log.warning("janela: WebView2 nao encontrado")
        return False
    return True


def choose_mode(want_window: bool, webview_ok: bool, app_browser) -> str:
    if not want_window:
        return MODE_NONE
    if webview_ok:
        return MODE_WINDOW
    if app_browser:
        return MODE_APP_BROWSER
    return MODE_BROWSER


# ── URLs ─────────────────────────────────────────────────────────────────────

def is_external_url(url: str, app_url: str) -> bool:
    """True se `url` deve abrir no navegador padrao: http(s) fora da origem
    (scheme+host+porta) do proprio Orbita. localhost:3000 (servidor de
    desenvolvimento do projeto) tambem e' externo: outra porta, outro app."""
    try:
        u, a = urlparse(url), urlparse(app_url)
    except ValueError:
        return False
    if u.scheme not in ("http", "https"):
        return False
    return (u.scheme, u.hostname, u.port or (443 if u.scheme == "https" else 80)) != \
           (a.scheme, a.hostname, a.port or (443 if a.scheme == "https" else 80))


def with_token(url: str, app_url: str) -> str:
    """Acrescenta o ?t= do app a um link da propria origem (o navegador padrao
    nao tem o cookie da janela)."""
    tok = (parse_qs(urlparse(app_url).query).get("t") or [""])[0]
    if not tok or is_external_url(url, app_url):
        return url
    if "t=" in (urlparse(url).query or ""):
        return url
    return url + ("&" if "?" in url else "?") + "t=" + tok


# ── geometria lembrada ───────────────────────────────────────────────────────

def load_state(data_dir: str) -> dict:
    try:
        with open(os.path.join(data_dir, STATE_FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_state(data_dir: str, state: dict) -> None:
    path = os.path.join(data_dir, STATE_FILE)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, path)
    except Exception:
        log.exception("janela: nao salvou %s", STATE_FILE)


def sanitize_geometry(state: dict, screens=None) -> dict:
    """{width,height,x,y} seguro a partir do estado salvo.

    - tamanho: nunca menor que MIN_SIZE nem maior que a maior tela;
    - posicao: so vale se a barra de titulo ainda cai dentro de alguma tela
      (monitor desconectado, -32000 de janela minimizada...); senao x/y = None
      e o sistema centraliza.
    `screens` = lista de (x, y, largura, altura).
    """
    def _int(v, default):
        try:
            return int(v)
        except (TypeError, ValueError):
            return default

    w = _int(state.get("width"), DEFAULT_SIZE[0])
    h = _int(state.get("height"), DEFAULT_SIZE[1])
    w, h = max(w, MIN_SIZE[0]), max(h, MIN_SIZE[1])
    if screens:
        w = min(w, max(s[2] for s in screens))
        h = min(h, max(s[3] for s in screens))
    x, y = state.get("x"), state.get("y")
    if not isinstance(x, int) or not isinstance(y, int) or isinstance(x, bool):
        return {"width": w, "height": h, "x": None, "y": None}
    if screens:
        visible = False
        for sx, sy, sw, sh in screens:
            # faixa de 200x40 px da barra de titulo precisa estar na tela
            if x + 200 <= sx + sw and x + w - 200 >= sx and sy <= y <= sy + sh - 40:
                visible = True
                break
        if not visible:
            return {"width": w, "height": h, "x": None, "y": None}
    elif x < -10000 or y < -10000:
        return {"width": w, "height": h, "x": None, "y": None}
    return {"width": w, "height": h, "x": x, "y": y}


# ── instancia unica ──────────────────────────────────────────────────────────

def activate_existing(port: int, timeout: float = 2.5) -> bool:
    """Ja ha um Orbita (com janela/bandeja) nesta porta? Pede para ele mostrar
    a janela e devolve True; o chamador entao sai sem subir segundo servidor.
    False = nada rodando, ou um servidor que nao e' o app (dev/.bat): segue o
    fluxo normal (que libera a porta)."""
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/app/show", data=b"{}", method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return bool(json.loads(r.read().decode("utf-8")).get("app"))
    except (urllib.error.URLError, OSError, ValueError):
        return False


def wait_for_ping(port: int, timeout: float = 30.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/ping", timeout=1.5) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


# ── controlador (unica instancia por processo) ───────────────────────────────

_controller = None


def get_controller():
    return _controller


# Injetado a cada carga de pagina: links externos -> navegador padrao,
# exportacoes -> download (dialogo "Salvar como" do WebView), _blank da propria
# origem -> navegador com token (nao ha abas na janela do app).
_INJECT_JS = r"""
(function () {
  if (window.__orbitaPatched) return;
  window.__orbitaPatched = true;
  var DL = /^\/api\/(download|export|sessions\/export)/;
  function api() { return window.pywebview && window.pywebview.api; }
  function abs(u) { try { return new URL(u, location.href); } catch (e) { return null; } }
  function forceDownload(href) {
    var a = document.createElement('a');
    a.href = href; a.download = ''; a.style.display = 'none';
    document.body.appendChild(a); a.click(); a.remove();
  }
  // retorna true se tratou (e a navegacao normal deve ser cancelada)
  function route(href, wantsNewTab) {
    var u = abs(href);
    if (!u || (u.protocol !== 'http:' && u.protocol !== 'https:')) return false;
    if (u.origin !== location.origin) {
      if (api()) { api().open_external(u.href); return true; }
      return false;
    }
    if (DL.test(u.pathname)) { forceDownload(u.href); return true; }
    if (wantsNewTab && api()) { api().open_in_browser(u.href); return true; }
    return false;
  }
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || a.hasAttribute('download')) return;
    if (route(a.href, a.target === '_blank')) e.preventDefault();
  }, true);
  var origOpen = window.open;
  window.open = function (url) {
    if (url && route(url, true)) return null;
    return null;   // nada de popups soltos dentro do app
  };
  window.__orbitaApp = true;
  window.__orbitaOpenInBrowser = function () {
    if (api()) api().open_app_in_browser();
  };
})();
"""


class _JsApi:
    """Metodos chamaveis do JS da pagina (window.pywebview.api.*). Sem estado
    publico: pywebview expoe cada atributo que nao comeca com '_'."""

    def __init__(self, ctl):
        self._ctl = ctl

    def open_external(self, url):
        return self._ctl.open_external(str(url))

    def open_in_browser(self, url):
        return self._ctl.open_external(str(url), with_token_=True)

    def open_app_in_browser(self):
        self._ctl.open_browser()
        return True


class AppController:
    def __init__(self, url: str, here: str, data_dir: str, port: int,
                 debug: bool = False):
        self.url = url
        self.here = here
        self.data_dir = data_dir
        self.port = port
        self.debug = debug
        self.mode = MODE_NONE
        self._window = None
        self._tray = None
        self._quitting = False
        self._proc = None            # processo do Edge/Chrome (app-browser)
        self._stop_server = None     # callable que para o uvicorn (definido por run_app)
        self._save_timer = None
        self._state = load_state(data_dir)
        self._lock = threading.Lock()
        self._hidden = False         # janela principal escondida pelo "fechar" (volta pelo Dock/bandeja)
        # P1.4: varias janelas nativas sobre o MESMO servidor
        self.reg = winmgr.Registry()
        self._wins = {}              # id -> objeto de janela do pywebview
        self._geoms = {}             # id -> {width,height,x,y} (ultima geometria vista)
        self._factory = None         # (title, url, **kw) -> janela; injetavel em teste
        self._saved = winmgr.load_saved(data_dir)
        self._save_wtimer = None

    # ---- acoes comuns ------------------------------------------------------
    def open_external(self, url: str, with_token_: bool = False) -> bool:
        if urlparse(url).scheme not in ("http", "https"):
            log.warning("janela: link ignorado (esquema nao permitido): %.80s", url)
            return False
        if with_token_:
            url = with_token(url, self.url)
        try:
            return bool(webbrowser.open(url))
        except Exception:
            log.exception("janela: falha ao abrir no navegador")
            return False

    def open_browser(self) -> None:
        """"Abrir no navegador": a aba normal, em qualquer modo."""
        try:
            webbrowser.open(self.url)
        except Exception:
            log.exception("janela: falha ao abrir o navegador")

    def open_pair(self) -> None:
        """Bandeja > "Parear celular": traz o Orbita e abre o QR (o app reage a #pair)."""
        if self.mode == MODE_WINDOW and self._window is not None:
            win = self._window

            def _do():
                try:
                    win.show()
                    win.restore()
                    win.evaluate_js("location.hash = '#pair'")
                except Exception:
                    log.exception("janela: falha ao abrir o pareamento")
            threading.Thread(target=_do, name="orbita-pair", daemon=True).start()
            return
        try:
            base = self.url.split("#")[0]
            webbrowser.open(base + "#pair")
        except Exception:
            log.exception("janela: falha ao abrir o pareamento no navegador")

    def open_updates(self) -> None:
        """Bandeja > nova versao: traz o Orbita ja na secao Atualizacoes (#updates)."""
        if self.mode == MODE_WINDOW and self._window is not None:
            win = self._window

            def _do():
                try:
                    win.show()
                    win.restore()
                    win.evaluate_js("location.hash = '#updates'")
                except Exception:
                    log.exception("janela: falha ao abrir Atualizacoes")
            threading.Thread(target=_do, name="orbita-updates", daemon=True).start()
            return
        try:
            webbrowser.open(self.url.split("#")[0] + "#updates")
        except Exception:
            log.exception("janela: falha ao abrir Atualizacoes no navegador")

    def show(self) -> None:
        """"Abrir Orbita" (bandeja, ou segunda instancia): traz a janela de
        volta; se nao existe (fechada/fallback), abre uma."""
        if self.mode == MODE_WINDOW:
            self._show_window()
        elif self.mode == MODE_APP_BROWSER:
            self._open_app_browser()
        else:
            self.open_browser()

    # ---- modo janela ------------------------------------------------------
    def _show_window(self, wid: str = winmgr.PRIMARY_ID) -> None:
        win = self._wins.get(wid) or (self._window if wid == winmgr.PRIMARY_ID else None)
        if win is None:
            return
        def _do():
            try:
                win.show()
                win.restore()
                self.reg.set_hidden(wid, False)
                if wid == winmgr.PRIMARY_ID:
                    self._hidden = False
                if sys.platform == "darwin":
                    _cocoa_activate()
            except Exception:
                log.exception("janela: falha ao mostrar")
        threading.Thread(target=_do, name="orbita-show", daemon=True).start()

    # ---- P1.4: varias janelas ----------------------------------------------
    def windows_available(self) -> bool:
        return self.mode == MODE_WINDOW and self._factory is not None

    def list_windows(self, name_of=None) -> list:
        """Janelas abertas/escondidas para a tela "Janelas". `name_of(key)` resolve
        o nome da conversa/projeto no servidor (o cliente nunca informa nome)."""
        out = []
        for r in self.reg.snapshot():
            nm = proj = ""
            if r["key"] and name_of:
                try:
                    nm, proj = name_of(r["key"])
                except Exception:
                    pass
            out.append({"id": r["id"], "primary": r["primary"], "hidden": r["hidden"],
                        "key": r["key"], "name": nm, "project": proj})
        return out

    def new_window(self, key: str = None, geometry: dict = None, wid: str = None,
                   dedupe: str = None):
        """Abre outra janela nativa no MESMO backend. Devolve (id, erro).
        erro: 'unavailable' | 'limit' | 'bad_key' | 'duplicate:<id>' | 'failed'.
        Nao cria sessao nem prompt: so uma nova visualizacao (`?key=` apenas
        seleciona uma aba que ja existe)."""
        if not self.windows_available():
            return None, "unavailable"
        if key is not None and not winmgr.valid_tab_key(key):
            return None, "bad_key"
        if wid is not None and (not winmgr.valid_window_id(wid) or self.reg.get(wid)):
            wid = None
        if wid is not None:
            # id reaproveitado na restauracao (mantem o estado visual daquela janela)
            with self.reg._lock:
                if len(self.reg) >= self.reg.max:
                    return None, "limit"
                self.reg._w[wid] = {"id": wid, "key": key, "primary": False,
                                    "hidden": False, "created": self.reg._clock()}
        else:
            wid, err = self.reg.reserve(key, dedupe)
            if err:
                if err.startswith("duplicate:"):
                    self._show_window(err.split(":", 1)[1])
                return None, err
        try:
            self._make_window(wid, key, geometry)
        except Exception:
            log.exception("janela: falha ao criar a janela %s", wid)
            self.reg.remove(wid)
            return None, "failed"
        self._schedule_windows_save()
        return wid, None

    def focus_window(self, wid: str) -> bool:
        if not self.reg.get(wid):
            return False
        self._show_window(wid)
        return True

    def close_window(self, wid: str) -> bool:
        """Fecha UMA janela. A principal so e' escondida (o app continua na bandeja);
        as secundarias sao destruidas. Nunca encerra o Orbita."""
        rec = self.reg.get(wid)
        win = self._wins.get(wid)
        if rec is None or win is None:
            return False
        if rec["primary"]:
            self.reg.set_hidden(wid, True)
            self._hidden = True
            threading.Thread(target=lambda: win.hide(), name="orbita-hide", daemon=True).start()
            return True
        self._forget_window(wid)
        threading.Thread(target=lambda: self._destroy_quiet(win), name="orbita-wclose",
                         daemon=True).start()
        return True

    @staticmethod
    def _destroy_quiet(win) -> None:
        try:
            win.destroy()
        except Exception:
            log.exception("janela: falha ao destruir")

    def report_window(self, wid: str, key) -> bool:
        """A pagina informa qual conversa esta selecionada (so a chave; o nome vem do servidor)."""
        if key is not None and not winmgr.valid_tab_key(key):
            return False
        ok = self.reg.set_key(wid, key or None)
        if ok:
            self._schedule_windows_save()
        return ok

    def set_window_title(self, wid: str, name: str = "") -> None:
        """Titulo da janela do SO = "<conversa> - Orbita" (barra de tarefas / Alt+Tab distinguem as janelas)."""
        win = self._wins.get(wid)
        if win is None:
            return
        title = f"{' '.join(str(name or '').split())[:80]} — {TITLE}" if name else TITLE
        try:
            win.set_title(title)
        except Exception:
            log.debug("janela: nao mudou o titulo de %s", wid, exc_info=True)

    def restore_enabled(self) -> bool:
        return bool(self._saved.get(winmgr.SETTINGS_KEY))

    def set_restore(self, on: bool) -> None:
        self._saved[winmgr.SETTINGS_KEY] = bool(on)
        self._flush_windows()

    def _forget_window(self, wid: str) -> None:
        self.reg.remove(wid)
        self._wins.pop(wid, None)
        self._geoms.pop(wid, None)
        self._schedule_windows_save()

    def _win_geom(self, wid: str):
        win = self._wins.get(wid) or (self._window if wid == winmgr.PRIMARY_ID else None)
        if win is None:
            return self._geoms.get(wid)
        try:
            w, h, x, y = int(win.width), int(win.height), int(win.x), int(win.y)
        except Exception:
            return self._geoms.get(wid)
        if w < MIN_SIZE[0] or h < MIN_SIZE[1] or x <= -30000:
            return self._geoms.get(wid)       # minimizada/escondida: mantem a ultima boa
        self._geoms[wid] = {"width": w, "height": h, "x": x, "y": y}
        return self._geoms[wid]

    def _flush_windows(self) -> None:
        wins = []
        for r in self.reg.snapshot():
            g = self._win_geom(r["id"]) or {}
            wins.append({"id": r["id"], "primary": r["primary"], "key": r["key"], **g})
        self._saved["windows"] = wins
        winmgr.save_saved(self.data_dir, self._saved)

    def _schedule_windows_save(self, *_a) -> None:
        if self._quitting:
            return
        with self._lock:
            if self._save_wtimer is not None:
                self._save_wtimer.cancel()
            self._save_wtimer = threading.Timer(1.0, self._flush_windows)
            self._save_wtimer.daemon = True
            self._save_wtimer.start()

    def _make_window(self, wid: str, key=None, geom=None):
        """Cria a janela nativa (principal ou secundaria) apontando para o
        servidor ja em execucao. Reaproveita o mesmo js_api e os mesmos eventos."""
        g = sanitize_geometry(geom or {}, self._screens())
        if geom is None and wid != winmgr.PRIMARY_ID:
            g = {**g, "x": None, "y": None}
            # cascata: nao nasce exatamente em cima da janela de tras
            base = self._geoms.get(winmgr.PRIMARY_ID) or {}
            if base.get("x") is not None:
                n = len(self.reg)
                g["x"], g["y"] = base["x"] + 32 * n, base["y"] + 32 * n
                g = sanitize_geometry(g, self._screens())
        kwargs = dict(width=g["width"], height=g["height"], min_size=MIN_SIZE,
                      js_api=_JsApi(self), text_select=True, confirm_close=False)
        if g["x"] is not None:
            kwargs.update(x=g["x"], y=g["y"])
        url = winmgr.build_url(self.url, wid, key)
        win = self._factory(TITLE, url, **kwargs)
        self._wins[wid] = win
        self._geoms[wid] = {k: g[k] for k in ("width", "height", "x", "y")}
        win.events.closing += lambda *a: self._on_closing(wid)
        win.events.resized += lambda *a: (self._schedule_save(), self._schedule_windows_save())
        win.events.moved += lambda *a: (self._schedule_save(), self._schedule_windows_save())
        win.events.loaded += lambda *a: self._inject(win)
        return win

    def _restore_windows(self) -> None:
        """Reabre as janelas secundarias da ultima utilizacao (so a visualizacao)."""
        try:
            plan = winmgr.restore_plan(self._saved, self._screens())
        except Exception:
            log.exception("janela: plano de restauracao invalido")
            return
        by_id = {r.get("id"): r for r in (self._saved.get("windows") or []) if isinstance(r, dict)}
        for item in plan:
            rid = next((i for i, r in by_id.items() if r.get("key") == item["key"]
                        and not r.get("primary") and winmgr.valid_window_id(i)), None)
            by_id.pop(rid, None)
            self.new_window(item["key"], geometry=item, wid=rid)

    def _screens(self):
        try:
            import webview
            return [(s.x, s.y, s.width, s.height) for s in webview.screens]
        except Exception:
            return None

    def _snapshot(self) -> None:
        """Guarda tamanho/posicao atuais (ignora janela minimizada/escondida)."""
        win = self._window
        if win is None or self._quitting:
            return
        try:
            w, h, x, y = int(win.width), int(win.height), int(win.x), int(win.y)
        except Exception:
            return
        if w < MIN_SIZE[0] or h < MIN_SIZE[1] or x <= -30000:
            return
        self._state.update(width=w, height=h, x=x, y=y)

    def _flush_state(self) -> None:
        self._snapshot()
        save_state(self.data_dir, self._state)
        if not self._quitting:
            self._flush_windows()

    def _schedule_save(self, *_a) -> None:
        with self._lock:
            if self._save_timer is not None:
                self._save_timer.cancel()
            self._save_timer = threading.Timer(1.0, self._flush_state)
            self._save_timer.daemon = True
            self._save_timer.start()

    def _on_closing(self, wid: str = winmgr.PRIMARY_ID):
        """Fechar uma janela NAO encerra o Orbita.
        - secundaria: fecha de verdade (so a visualizacao; a sessao segue no backend);
        - principal: esconde (False cancela o fechamento) e o app segue na bandeja.
          Sem bandeja e sem outras janelas nao ha como reabrir: fechamento real.
        Encerrar de vez e' so Sair (bandeja / menu do app / Cmd+Q)."""
        if self._quitting:
            return True
        if _quit_requested_by_system():
            # Cmd+Q / "Sair" do menu do app / Dock > Sair: o handler antigo devolvia False
            # (esconde) e o macOS desistia de encerrar - o app nunca fechava.
            self._flush_state()
            self.quit()
            return True
        rec = self.reg.get(wid)
        if wid != winmgr.PRIMARY_ID:
            # secundaria (ja removida por close_window, ou fechada pelo X): fecha de verdade
            if rec is not None:
                self._forget_window(wid)
            return True
        others_visible = any(not r["hidden"] and r["id"] != wid for r in self.reg.snapshot())
        if self._tray is None and not others_visible:
            self._flush_state()
            return True
        self._flush_state()
        self._hidden = True
        self.reg.set_hidden(wid, True)
        win = self._wins.get(wid) or self._window
        threading.Thread(target=lambda: win.hide(), name="orbita-hide",
                         daemon=True).start()
        if not others_visible and not self._state.get("close_notice_shown"):
            self._state["close_notice_shown"] = True
            save_state(self.data_dir, self._state)
            threading.Thread(target=self._notify_first_close,
                             name="orbita-notice", daemon=True).start()
        return False

    def _notify_first_close(self) -> None:
        time.sleep(0.4)
        try:
            if sys.platform == "win32":
                import ctypes
                # MB_OK | MB_ICONINFORMATION | MB_TOPMOST
                ctypes.windll.user32.MessageBoxW(
                    None, CLOSE_NOTICE, TITLE, 0x00 | 0x40 | 0x40000)
                return
            if self._tray is not None and hasattr(self._tray, "notify"):
                self._tray.notify(CLOSE_NOTICE, TITLE)
                return
            if sys.platform == "darwin":
                subprocess.run(["osascript", "-e",
                                'display notification "Continua na barra de menu. '
                                'Sair encerra de vez." with title "Órbita"'],
                               check=False, **NOWIN)
        except Exception:
            log.exception("janela: aviso de primeiro fechamento falhou")

    def quit(self) -> None:
        """"Sair" (bandeja, menu do app, Cmd+Q): encerra janela, bandeja, servidor e filhos
        em ate 5 s; passado o prazo, o lifecycle sai do processo na forca."""
        if not self._quitting:
            try:
                self._flush_windows()       # fotografia das janelas ANTES de destrui-las (restauracao)
            except Exception:
                log.exception("janela: nao salvou as janelas")
        self._quitting = True
        try:
            save_state(self.data_dir, self._state)
        except Exception:
            pass
        # primeiro o prazo de 5 s (nada abaixo, nem o loop do Cocoa, pode travar o encerramento)
        from cw import lifecycle
        if self._stop_server is not None:
            lifecycle.shutdown_all(self._stop_server)
        else:
            lifecycle.arm_watchdog()
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
        if self._proc is not None:
            try:
                self._proc.terminate()
            except Exception:
                pass
        for w in list(self._wins.values()) or ([self._window] if self._window is not None else []):
            try:
                w.destroy()
            except Exception:
                log.exception("janela: falha ao destruir")

    def run_window(self, tray_factory) -> None:
        """Bloqueia na thread principal (exigencia do pywebview/Cocoa) ate o
        usuario sair. `tray_factory(on_open, on_open_browser, on_quit)` sobe a
        bandeja destacada e devolve o objeto Icon (ou None)."""
        import webview

        self._factory = webview.create_window
        self.reg.add_primary()
        g = sanitize_geometry(self._state, self._screens())
        win = self._make_window(winmgr.PRIMARY_ID, None, self._state)
        self._window = win

        webview.settings["ALLOW_DOWNLOADS"] = True            # "Salvar como"
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True

        self._tray = tray_factory(self.show, self.open_browser, self.quit)
        storage = os.path.join(self.data_dir, "webview")
        os.makedirs(storage, exist_ok=True)
        start_kwargs = dict(debug=self.debug, private_mode=False, storage_path=storage)
        if sys.platform == "win32":
            start_kwargs["gui"] = "edgechromium"
        log.info("janela: iniciando (%sx%s, debug=%s)", g["width"], g["height"],
                 self.debug)
        start_kwargs["func"] = self._after_start
        webview.start(**start_kwargs)
        # voltou: janela destruida (Sair) ou loop encerrado
        self._quitting = True
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass

    def _after_start(self) -> None:
        """Roda numa thread depois que o loop da GUI subiu."""
        if sys.platform == "darwin":
            self._install_cocoa_hooks()
        if self.restore_enabled():
            self._restore_windows()

    def _install_cocoa_hooks(self) -> None:
        """macOS: clicar no Dock com a janela escondida traz ela de volta (antes: nada
        acontecia e parecia que o app nao abria)."""
        try:
            from Foundation import NSNotificationCenter
            from AppKit import NSApplicationDidBecomeActiveNotification

            def _active(_note):
                if self._hidden and not self._quitting:
                    self._show_window()
            self._obs = NSNotificationCenter.defaultCenter().addObserverForName_object_queue_usingBlock_(
                NSApplicationDidBecomeActiveNotification, None, None, _active)
        except Exception:
            log.exception("janela: hook de ativacao do Cocoa nao instalado")
        try:
            import objc
            from AppKit import NSApp
            cls = NSApp.delegate().__class__

            def _reopen(this, app, has_visible):
                if self._hidden and not self._quitting:
                    self._show_window()
                return True
            objc.classAddMethod(cls, b"applicationShouldHandleReopen:hasVisibleWindows:",
                                objc.selector(_reopen, selector=b"applicationShouldHandleReopen:hasVisibleWindows:",
                                              signature=b"c@:@c"))
        except Exception:
            log.exception("janela: hook de reabertura do Dock nao instalado")

    def _inject(self, win) -> None:
        try:
            win.evaluate_js(_INJECT_JS)
        except Exception:
            log.exception("janela: falha ao injetar o script de links")

    # ---- modo app-browser --------------------------------------------------
    def _open_app_browser(self) -> None:
        exe = find_app_browser()
        if not exe:
            self.open_browser()
            return
        if self._proc is not None and self._proc.poll() is None:
            return   # a janela --app ainda esta aberta
        prof = os.path.join(self.data_dir, "appbrowser")
        os.makedirs(prof, exist_ok=True)
        try:
            self._proc = subprocess.Popen(
                [exe, f"--app={self.url}", f"--user-data-dir={prof}",
                 "--no-first-run", "--no-default-browser-check"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NOWIN)
        except Exception:
            log.exception("janela: falha ao abrir %s --app; usando o navegador", exe)
            self.mode = MODE_BROWSER
            self.open_browser()


def _quit_requested_by_system() -> bool:
    """macOS: o evento de fechamento veio de um pedido de ENCERRAR o app (Cmd+Q, menu do app,
    Dock > Sair, logout) e nao do botao vermelho da janela? So macOS; nos demais, False."""
    if sys.platform != "darwin":
        return False
    f = sys._getframe(1)
    while f is not None:
        if f.f_code.co_name in ("applicationShouldTerminate_", "terminate_", "applicationWillTerminate_"):
            return True
        f = f.f_back
    try:
        from AppKit import NSApp, NSKeyDown, NSEventModifierFlagCommand
        ev = NSApp.currentEvent()
        if ev is not None and ev.type() == NSKeyDown and (ev.modifierFlags() & NSEventModifierFlagCommand)                 and (ev.charactersIgnoringModifiers() or "").lower() == "q":
            return True
    except Exception:
        pass
    return False


def _cocoa_activate() -> None:
    try:
        from AppKit import NSApp
        NSApp.activateIgnoringOtherApps_(True)
    except Exception:
        pass


def run_app(url: str, here: str, data_dir: str, port: int, on_quit,
            want_window: bool = True, debug: bool = False, stop_server=None) -> bool:
    """Orquestra bandeja + janela. Bloqueia na thread principal. False = sem
    bandeja disponivel (o chamador segue com o servidor em primeiro plano)."""
    global _controller
    from cw.tray import run_tray, start_tray_detached

    ctl = AppController(url, here, data_dir, port, debug=debug)
    ctl._stop_server = stop_server
    _controller = ctl
    wait_for_ping(port)
    mode = choose_mode(want_window, webview_available() if want_window else False,
                       find_app_browser() if want_window else None)
    ctl.mode = mode
    log.info("janela: modo %s", mode)
    try:
        from cw import tray as _tray
        _tray.set_updates_opener(ctl.open_updates)
    except Exception:
        log.exception("janela: nao ligou o atalho Atualizacoes da bandeja")

    if mode == MODE_WINDOW:
        try:
            def tray_factory(on_open, on_open_browser, on_quit_):
                return start_tray_detached(url, here, on_quit_, on_open, on_open_browser,
                                           ctl.open_pair)
            ctl.run_window(tray_factory)
            on_quit()
            return True
        except Exception:
            log.exception("janela: modo window falhou; tentando alternativa")
            ctl._quitting = False
            ctl._window = None
            ctl.mode = MODE_APP_BROWSER if find_app_browser() else MODE_BROWSER
            log.info("janela: modo %s (fallback)", ctl.mode)

    def _quit():
        ctl._quitting = True
        on_quit()

    if ctl.mode in (MODE_APP_BROWSER, MODE_BROWSER):
        ctl.show()
    return run_tray(url, here, _quit, on_open=ctl.show,
                    on_open_browser=ctl.open_browser, on_pair=ctl.open_pair)
