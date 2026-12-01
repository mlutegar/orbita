"""Janela propria do Orbita (cw/appwindow.py): o que da para testar sem GUI.

Rodar:  python -m pytest test_appwindow.py -q
Cobre: escolha de modo, instancia unica (cliente e endpoint), classificacao de
links externos, geometria lembrada e a injecao de JS (sintaxe).
"""
import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from starlette.testclient import TestClient

from cw import appwindow as aw

APP_URL = "http://127.0.0.1:8765/?t=SEGREDO"


# ── quando ha bandeja/janela ─────────────────────────────────────────────────
@pytest.mark.parametrize("frozen,env,argv,expected", [
    (True, {}, [], (True, True)),                                   # app instalado
    (False, {}, [], (False, False)),                                # modo fonte / .bat
    (False, {"ORBITA_WINDOW": "1"}, [], (True, True)),              # forcado em dev
    (False, {"ORBITA_TRAY": "1"}, [], (True, False)),               # so bandeja
    (True, {"ORBITA_WINDOW": "0"}, [], (True, False)),              # sem janela
    (True, {}, ["--no-window"], (True, False)),
    (True, {}, ["--no-tray"], (False, False)),                      # selftest do CI
    (True, {"ORBITA_TRAY": "0"}, [], (False, False)),
    (False, {"ORBITA_WINDOW": "1"}, ["--no-tray"], (False, False)),
])
def test_wants_app(frozen, env, argv, expected):
    assert aw.wants_app(frozen, env, argv) == expected


# ── escolha de modo ──────────────────────────────────────────────────────────
def test_choose_mode():
    assert aw.choose_mode(False, True, "edge.exe") == aw.MODE_NONE
    assert aw.choose_mode(True, True, "edge.exe") == aw.MODE_WINDOW
    assert aw.choose_mode(True, False, "edge.exe") == aw.MODE_APP_BROWSER
    assert aw.choose_mode(True, False, None) == aw.MODE_BROWSER


def test_find_app_browser_windows_prefere_edge():
    env = {"ProgramFiles": r"C:\PF", "ProgramFiles(x86)": r"C:\PF86", "LOCALAPPDATA": r"C:\L"}
    both = {r"C:\PF86\Microsoft\Edge\Application\msedge.exe",
            r"C:\PF\Google\Chrome\Application\chrome.exe"}
    assert aw.find_app_browser("win32", env, exists=both.__contains__).endswith("msedge.exe")
    only_chrome = {r"C:\L\Google\Chrome\Application\chrome.exe"}
    assert aw.find_app_browser("win32", env, exists=only_chrome.__contains__).endswith("chrome.exe")
    assert aw.find_app_browser("win32", env, exists=lambda p: False) is None


def test_find_app_browser_mac_e_linux():
    edge = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
    assert aw.find_app_browser("darwin", {}, exists=lambda p: p == edge) == edge
    assert aw.find_app_browser("linux", {}, which=lambda n: "/usr/bin/chromium" if n == "chromium" else None) \
        == "/usr/bin/chromium"


def test_webview2_so_vale_no_windows():
    assert aw.webview2_available("darwin") is True
    assert aw.webview2_available("linux") is True


# ── links ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("url,external", [
    ("https://claude.ai/login", True),
    ("http://example.com/x", True),
    ("http://localhost:3000/", True),             # servidor de dev do projeto
    ("http://127.0.0.1:5173/", True),             # outra porta
    ("http://127.0.0.1:8765/api/file?p=1", False),
    ("http://127.0.0.1:8765/", False),
    ("mailto:a@b.c", False),                      # nao e' http: deixa quieto
    ("blob:http://127.0.0.1:8765/abc", False),
])
def test_is_external_url(url, external):
    assert aw.is_external_url(url, APP_URL) is external


def test_with_token_so_na_propria_origem():
    assert aw.with_token("http://127.0.0.1:8765/api/x?k=1", APP_URL).endswith("&t=SEGREDO")
    assert aw.with_token("http://127.0.0.1:8765/api/x", APP_URL).endswith("?t=SEGREDO")
    assert aw.with_token("https://claude.ai/", APP_URL) == "https://claude.ai/"   # nunca vaza o token
    assert aw.with_token("http://127.0.0.1:8765/y?t=outro", APP_URL).count("t=") == 1


def test_open_external_ignora_esquemas_perigosos(monkeypatch):
    opened = []
    monkeypatch.setattr(aw.webbrowser, "open", lambda u: opened.append(u) or True)
    ctl = aw.AppController(APP_URL, ".", ".", 8765)
    assert ctl.open_external("file:///C:/Windows/System32/calc.exe") is False
    assert ctl.open_external("javascript:alert(1)") is False
    assert ctl.open_external("https://claude.ai/") is True
    assert ctl.open_external("http://127.0.0.1:8765/api/file", with_token_=True) is True
    assert opened == ["https://claude.ai/", "http://127.0.0.1:8765/api/file?t=SEGREDO"]


def test_script_injetado_tem_sintaxe_valida():
    node = pytest.importorskip("shutil").which("node")
    if not node:
        pytest.skip("node nao instalado")
    import subprocess
    r = subprocess.run([node, "--check", "-"], input=aw._INJECT_JS.encode(),
                       capture_output=True)
    assert r.returncode == 0, r.stderr.decode()


# ── geometria lembrada ───────────────────────────────────────────────────────
SCREEN = [(0, 0, 1920, 1080)]


def test_geometria_valida_e_mantida():
    g = aw.sanitize_geometry({"width": 1300, "height": 800, "x": 100, "y": 50}, SCREEN)
    assert g == {"width": 1300, "height": 800, "x": 100, "y": 50}


def test_geometria_minima_e_maxima():
    g = aw.sanitize_geometry({"width": 100, "height": 100, "x": 0, "y": 0}, SCREEN)
    assert (g["width"], g["height"]) == aw.MIN_SIZE
    g = aw.sanitize_geometry({"width": 9000, "height": 9000, "x": 0, "y": 0}, SCREEN)
    assert (g["width"], g["height"]) == (1920, 1080)


def test_geometria_fora_da_tela_centraliza():
    for x, y in [(-32000, -32000), (5000, 100), (100, 5000)]:
        g = aw.sanitize_geometry({"width": 1000, "height": 700, "x": x, "y": y}, SCREEN)
        assert g["x"] is None and g["y"] is None, (x, y)


def test_geometria_segundo_monitor():
    two = [(0, 0, 1920, 1080), (1920, 0, 1920, 1080)]
    g = aw.sanitize_geometry({"width": 1000, "height": 700, "x": 2000, "y": 10}, two)
    assert g["x"] == 2000
    g = aw.sanitize_geometry({"width": 1000, "height": 700, "x": 2000, "y": 10}, SCREEN)
    assert g["x"] is None     # monitor desconectado


def test_geometria_lixo_no_arquivo():
    g = aw.sanitize_geometry({"width": "abc", "height": None, "x": "1", "y": True}, SCREEN)
    assert (g["width"], g["height"]) == aw.DEFAULT_SIZE and g["x"] is None


def test_estado_roundtrip(tmp_path):
    assert aw.load_state(str(tmp_path)) == {}
    aw.save_state(str(tmp_path), {"width": 1000, "close_notice_shown": True})
    assert aw.load_state(str(tmp_path)) == {"width": 1000, "close_notice_shown": True}
    (tmp_path / aw.STATE_FILE).write_text("{quebrado", encoding="utf-8")
    assert aw.load_state(str(tmp_path)) == {}


def test_fechar_janela_esconde_e_avisa_so_na_primeira_vez(tmp_path, monkeypatch):
    ctl = aw.AppController(APP_URL, ".", str(tmp_path), 8765)

    class Win:
        hidden = 0
        width, height, x, y = 1200, 800, 10, 10
        def hide(self): Win.hidden += 1

    ctl._window, ctl._tray = Win(), object()
    notices = []
    monkeypatch.setattr(ctl, "_notify_first_close", lambda: notices.append(1))
    assert ctl._on_closing() is False             # cancela o fechamento real
    assert ctl._on_closing() is False
    import time; time.sleep(0.2)
    assert Win.hidden == 2 and notices == [1]     # aviso uma unica vez
    assert aw.load_state(str(tmp_path))["close_notice_shown"] is True
    assert aw.load_state(str(tmp_path))["width"] == 1200   # tamanho lembrado
    ctl._quitting = True                          # "Sair": deixa fechar
    assert ctl._on_closing() is True


def test_sem_bandeja_fechar_encerra(tmp_path):
    ctl = aw.AppController(APP_URL, ".", str(tmp_path), 8765)
    ctl._window, ctl._tray = object(), None       # sem bandeja nao ha como reabrir
    assert ctl._on_closing() is True


# ── instancia unica ──────────────────────────────────────────────────────────
class _Fake(BaseHTTPRequestHandler):
    status, body = 200, b'{"ok": true, "app": true}'

    def do_POST(self):
        self.send_response(type(self).status)
        self.end_headers()
        self.wfile.write(type(self).body)

    def log_message(self, *a):
        pass


def _serve(status, body):
    handler = type("H", (_Fake,), {"status": status, "body": body})
    srv = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_activate_existing_com_app_rodando():
    srv = _serve(200, b'{"ok": true, "app": true}')
    try:
        assert aw.activate_existing(srv.server_port) is True
    finally:
        srv.shutdown()


def test_activate_existing_servidor_que_nao_e_o_app():
    srv = _serve(404, b'{"app": false}')
    try:
        assert aw.activate_existing(srv.server_port) is False
    finally:
        srv.shutdown()


def test_activate_existing_porta_livre():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    assert aw.activate_existing(port, timeout=0.5) is False


# Endpoint /api/app/show do app real (loopback x rede, com e sem controlador).
def _client(host):
    import claude_web as cw

    async def app(scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            scope = {**scope, "client": (host, 50000)}
        await cw.app(scope, receive, send)

    return TestClient(app, base_url="http://testserver")


def test_endpoint_show(monkeypatch):
    shown = []

    class Ctl:
        mode = "window"
        def show(self): shown.append(1)

    # sem controlador (modo fonte): 404
    monkeypatch.setattr(aw, "_controller", None)
    with _client("127.0.0.1") as c:
        assert c.post("/api/app/show").status_code == 404
    monkeypatch.setattr(aw, "_controller", Ctl())
    with _client("127.0.0.1") as c:
        r = c.post("/api/app/show")
        assert r.status_code == 200 and r.json()["app"] is True
    assert shown == [1]
    # pela rede (celular/LAN): recusa e NAO mexe na janela
    for host in ("192.168.0.20", "100.64.1.5"):
        with _client(host) as c:
            assert c.post("/api/app/show").status_code == 403
    assert shown == [1]
