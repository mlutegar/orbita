"""P64 — tipos MIME dos arquivos estáticos, sem depender do registro do Windows.

O `mimetypes` do Python lê o registro do Windows. Lá `.mjs` costuma ser `text/plain`,
e o navegador recusa carregar módulo/worker ES com esse tipo (o pdf.worker do pdf.js
é um `.mjs`). Aqui os tipos do front ficam fixos.
"""
import mimetypes
import os

from starlette.staticfiles import StaticFiles

TYPES = {
    ".mjs": "text/javascript",
    ".js": "text/javascript",
    ".css": "text/css",
    ".wasm": "application/wasm",
    ".json": "application/json",
    ".map": "application/json",
    ".svg": "image/svg+xml",
    ".webmanifest": "application/manifest+json",
    ".html": "text/html",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
}


def register_types():
    """Sobrescreve o registro do sistema (vale também para `mimetypes.guess_type`)."""
    for ext, mime in TYPES.items():
        mimetypes.add_type(mime, ext)


def media_type_for(path):
    return TYPES.get(os.path.splitext(path)[1].lower())


class OrbitaStaticFiles(StaticFiles):
    """StaticFiles que usa a tabela fixa antes de perguntar ao sistema."""

    def file_response(self, full_path, stat_result, scope, status_code=200):
        resp = super().file_response(full_path, stat_result, scope, status_code)
        mt = media_type_for(str(full_path))
        if mt:
            resp.media_type = mt
            resp.headers["content-type"] = mt + ("; charset=utf-8" if mt.startswith("text/") else "")
        return resp
