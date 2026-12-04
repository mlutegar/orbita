"""P64 — .mjs servido como JavaScript e pacote com todos os arquivos referenciados.

Rodar:  python -m pytest test_p64.py -q
"""
import mimetypes
import os
import re

import pytest
from starlette.testclient import TestClient
from starlette.applications import Starlette
from starlette.routing import Mount

import claude_web as cw
from cw.staticmime import OrbitaStaticFiles, TYPES

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "static", "assets")


@pytest.fixture
def client(tmp_path):
    for name in ("w.mjs", "a.js", "m.wasm", "d.json", "i.svg", "x.webmanifest", "s.css"):
        (tmp_path / name).write_bytes(b"x")
    return TestClient(Starlette(routes=[Mount("/assets", OrbitaStaticFiles(directory=str(tmp_path)))]))


@pytest.mark.parametrize("name,expected", [
    ("w.mjs", "text/javascript"), ("a.js", "text/javascript"), ("m.wasm", "application/wasm"),
    ("d.json", "application/json"), ("i.svg", "image/svg+xml"),
    ("x.webmanifest", "application/manifest+json"), ("s.css", "text/css"),
])
def test_content_type(client, name, expected):
    r = client.get("/assets/" + name)
    assert r.status_code == 200
    assert r.headers["content-type"].split(";")[0] == expected


def test_registro_do_windows_nao_vence(client, monkeypatch):
    """Simula o registro do Windows (.mjs = text/plain): a tabela fixa continua valendo."""
    mimetypes.add_type("text/plain", ".mjs")
    assert client.get("/assets/w.mjs").headers["content-type"].startswith("text/javascript")
    cw._register_mime_types()
    assert mimetypes.guess_type("w.mjs")[0] == "text/javascript"


def test_rota_assets_do_app_usa_a_tabela():
    mounts = [r for r in cw.routes if getattr(r, "path", "") == "/assets"] if hasattr(cw, "routes") else []
    src = open(os.path.join(HERE, "claude_web.py"), encoding="utf-8").read()
    assert 'Mount("/assets", OrbitaStaticFiles(' in src


def test_index_sem_cache():
    r = cw._index_response()
    assert r.headers["cache-control"] == "no-cache"


@pytest.mark.skipif(not os.path.isdir(ASSETS), reason="front não buildado")
def test_todo_arquivo_referenciado_existe_em_static():
    """Falha se o index.html ou um chunk alcançável a partir dele apontar para arquivo ausente em static/assets."""
    hashed = re.compile(r'(?:/assets/|\./)([\w.\-]+-[\w\-]{8}\.(?:m?js|css|wasm|woff2?|svg|png))')
    html = open(os.path.join(HERE, "static", "index.html"), encoding="utf-8").read()
    faltando, vistos, fila = [], set(), [("index.html", m.group(1)) for m in hashed.finditer(html)]
    while fila:
        origem, nome = fila.pop()
        if nome in vistos:
            continue
        vistos.add(nome)
        path = os.path.join(ASSETS, nome)
        if not os.path.isfile(path):
            faltando.append(origem + " -> " + nome)
            continue
        if nome.endswith((".js", ".mjs", ".css")):
            txt = open(path, encoding="utf-8", errors="ignore").read()
            fila += [(nome, m.group(1)) for m in hashed.finditer(txt)]
    assert vistos and not faltando, faltando


@pytest.mark.skipif(not os.path.isdir(ASSETS), reason="front não buildado")
def test_worker_do_pdf_existe_e_e_servido_como_js():
    mjs = [f for f in os.listdir(ASSETS) if f.startswith("pdf.worker") and f.endswith(".mjs")]
    assert mjs, "pdf.worker .mjs ausente em static/assets"
    c = TestClient(Starlette(routes=[Mount("/assets", OrbitaStaticFiles(directory=ASSETS))]))
    r = c.get("/assets/" + mjs[0])
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/javascript")


def test_spec_leva_static_inteiro():
    spec = open(os.path.join(HERE, "build", "orbita.spec"), encoding="utf-8").read()
    assert '(os.path.join(ROOT, "static"), "static")' in spec   # pasta inteira, qualquer extensão
