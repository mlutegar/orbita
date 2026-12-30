# -*- coding: utf-8 -*-
"""P45 - arquivos do projeto: arvore, busca, metadados, leitura em partes e tipos.

Tudo aqui e puro (sem estado global, sem Starlette) para ser testavel sem subir o
servidor. A regra de ouro: NENHUM caminho sai da pasta do projeto. `safe_join`
normaliza, recusa `..`, e confere o realpath (links simbolicos que apontam para
fora da pasta sao negados).
"""
import mimetypes
import os
import time
import unicodedata

from cw.folders import SYSTEM_NAMES, key as _key, within

TEXT_FULL_MAX = 5 * 1024 * 1024        # ate aqui o texto e carregado de uma vez
TEXT_HARD_MAX = 64 * 1024 * 1024       # acima disso, so Baixar
CHUNK = 1024 * 1024                    # tamanho de cada parte em arquivos grandes
LIST_LIMIT = 3000
SEARCH_LIMIT = 200
SEARCH_VISIT_LIMIT = 40000

# Alem das pastas de sistema do P20 (node_modules, venv, __pycache__...), a arvore
# esconde pastas de controle/cache por padrao. "Mostrar ocultos" revela.
HIDDEN_DIRS = frozenset(SYSTEM_NAMES) | {
    ".git", ".hg", ".svn", ".idea", ".vscode", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", ".next", ".nuxt", ".cache", "dist-info", "egg-info", ".gradle", "__pypackages__",
}
HIDDEN_FILES = frozenset({".ds_store", "thumbs.db", "desktop.ini"})
HIDDEN_FILE_EXTS = (".pyc", ".pyo")


class PathDenied(Exception):
    """Caminho fora da pasta do projeto, invalido ou nao permitido."""

    def __init__(self, message="acesso negado", status=403):
        super().__init__(message)
        self.status = status


# ───────────────────────────── tipos ─────────────────────────────
IMAGE_EXTS = frozenset({"png", "jpg", "jpeg", "gif", "webp", "svg", "bmp", "ico", "avif"})
VIDEO_EXTS = frozenset({"mp4", "webm", "mov", "m4v", "ogv"})
AUDIO_EXTS = frozenset({"mp3", "wav", "ogg", "oga", "m4a", "aac", "flac"})
MARKDOWN_EXTS = frozenset({"md", "markdown", "mdx"})
CSV_EXTS = frozenset({"csv", "tsv"})
HTML_EXTS = frozenset({"html", "htm"})
CODE_EXTS = frozenset({
    "py", "js", "jsx", "ts", "tsx", "mjs", "cjs", "json", "css", "scss", "less", "yml", "yaml", "toml", "ini", "cfg",
    "sh", "bash", "zsh", "bat", "cmd", "ps1", "sql", "xml", "java", "c", "h", "cpp", "hpp", "cs", "go", "rs", "rb",
    "php", "swift", "kt", "lua", "r", "vue", "svelte", "dockerfile", "gitignore", "env", "lock", "jsonl", "ipynb",
})
TEXT_EXTS = frozenset({"txt", "log", "rst", "text", "out", "conf", "properties"})
OFFICE_EXTS = frozenset({"docx", "doc", "xlsx", "xls", "pptx", "ppt", "odt", "ods"})
ARCHIVE_EXTS = frozenset({"zip", "gz", "tar", "tgz", "7z", "rar", "bz2", "xz"})

# nomes sem extensao que sao texto
_CODE_NAMES = frozenset({"dockerfile", "makefile", "procfile", "gemfile", ".gitignore", ".env", ".gitattributes",
                         ".editorconfig", ".dockerignore"})
_TEXT_NAMES = frozenset({"license", "readme", "notice", "authors", "changelog"})

# kinds: image markdown pdf csv html video audio code text office archive other
_MIME = {
    "svg": "image/svg+xml", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif",
    "webp": "image/webp", "bmp": "image/bmp", "ico": "image/x-icon", "avif": "image/avif",
    "pdf": "application/pdf", "html": "text/html", "htm": "text/html", "md": "text/markdown",
    "mp4": "video/mp4", "webm": "video/webm", "mov": "video/quicktime", "m4v": "video/mp4", "ogv": "video/ogg",
    "mp3": "audio/mpeg", "wav": "audio/wav", "ogg": "audio/ogg", "oga": "audio/ogg", "m4a": "audio/mp4",
    "aac": "audio/aac", "flac": "audio/flac", "json": "application/json", "csv": "text/csv",
}


def ext_of(name):
    base = os.path.basename(str(name).replace("\\", "/"))
    if "." not in base.strip("."):
        return ""
    return base.rsplit(".", 1)[-1].lower()


def kind_of(name):
    """Categoria de visualizacao a partir do nome."""
    e = ext_of(name)
    base = os.path.basename(str(name).replace("\\", "/")).lower()
    if e in IMAGE_EXTS:
        return "image"
    if e in MARKDOWN_EXTS:
        return "markdown"
    if e == "pdf":
        return "pdf"
    if e in CSV_EXTS:
        return "csv"
    if e in HTML_EXTS:
        return "html"
    if e in VIDEO_EXTS:
        return "video"
    if e in AUDIO_EXTS:
        return "audio"
    if e in OFFICE_EXTS:
        return "office"
    if e in ARCHIVE_EXTS:
        return "archive"
    if e in CODE_EXTS or base in _CODE_NAMES:
        return "code"
    if e in TEXT_EXTS or base in _TEXT_NAMES:
        return "text"
    return "other"


def mime_of(name):
    e = ext_of(name)
    if e in _MIME:
        return _MIME[e]
    guess = mimetypes.guess_type("x." + e)[0] if e else None
    return guess or "application/octet-stream"


def is_text_kind(kind):
    return kind in ("markdown", "csv", "html", "code", "text")


# ───────────────────────────── caminhos ─────────────────────────────
def _norm_rel(rel):
    if rel is None:
        raise PathDenied("caminho ausente", 400)
    rel = str(rel)
    if "\x00" in rel:
        raise PathDenied("caminho invalido", 400)
    return rel.replace("\\", "/")


def validate_project(project, known=(), allowed_roots=()):
    """Devolve o realpath da pasta do projeto ou levanta PathDenied.

    `project` precisa ser uma pasta de projeto conhecida (aba aberta) ou estar dentro de uma
    das pastas permitidas (projetos/busca do usuario).
    """
    if not project or "\x00" in str(project):
        raise PathDenied("projeto ausente", 400)
    try:
        real = os.path.realpath(str(project))
    except (OSError, ValueError):
        raise PathDenied("projeto invalido", 400)
    if not os.path.isdir(real):
        raise PathDenied("pasta do projeto nao encontrada", 404)
    k = _key(real)
    for p in known:
        try:
            if p and _key(p) == k:
                return real
        except Exception:
            continue
    for r in allowed_roots:
        if r and within(real, r):
            return real
    raise PathDenied("projeto nao permitido")


def safe_join(root, rel):
    """Resolve `rel` dentro de `root` (realpath). Levanta PathDenied se sair da pasta.

    - recusa `..` em qualquer segmento (mesmo que ficasse dentro);
    - caminho absoluto so vale se estiver dentro de `root`;
    - o resultado e o realpath, entao link simbolico que aponta para fora e negado.
    """
    from cw import filebrowser as fb          # P10.1.43: filtro unico (import tardio: filebrowser importa este modulo)
    rel = _norm_rel(rel)
    if fb.unsafe_path(rel):
        raise PathDenied(fb.NOT_FOUND, 404)
    root_real = os.path.realpath(root)
    absolute = rel.startswith("/") or bool(os.path.splitdrive(rel)[0]) or os.path.isabs(rel)
    if absolute:
        cand = rel
    else:
        parts = [p for p in rel.split("/") if p not in ("", ".")]
        cand = os.path.join(root_real, *parts) if parts else root_real
    try:
        real = os.path.realpath(cand)
    except (OSError, ValueError):
        raise PathDenied("caminho invalido", 400)
    if not within(real, root_real) or (parts_of := rel_of(root_real, real)) and any(
            fb.blocked_name(p) for p in parts_of.split("/")):
        raise PathDenied(fb.NOT_FOUND, 404)
    if not absolute and any(fb.blocked_name(p) for p in parts):
        raise PathDenied(fb.NOT_FOUND, 404)
    return real


def rel_of(root, real):
    root_real = os.path.realpath(root)
    r = os.path.relpath(real, root_real).replace("\\", "/")
    return "" if r == "." else r


def locate(path, projects=(), allowed_roots=()):
    """Dado um caminho absoluto, acha (raiz_do_projeto, relativo). Usa o projeto conhecido
    mais especifico; senao a pasta permitida que o contem. None se nao achar."""
    if not path or "\x00" in str(path) or not os.path.isabs(str(path)):
        return None
    try:
        real = os.path.realpath(str(path))
    except (OSError, ValueError):
        return None
    best = None
    for p in projects:
        try:
            if p and within(real, p) and (best is None or len(os.path.realpath(p)) > len(os.path.realpath(best))):
                best = p
        except Exception:
            continue
    if best is None:
        for r in allowed_roots:
            if r and within(real, r):
                best = r
                break
    if best is None:
        return None
    return os.path.realpath(best), rel_of(best, real)


# ───────────────────────────── arvore e busca ─────────────────────────────
def is_hidden_entry(name, is_dir):
    low = name.lower()
    if is_dir:
        return name.startswith(".") or low in HIDDEN_DIRS or low.endswith(".egg-info") or low.endswith(".dist-info")
    return low in HIDDEN_FILES or low.endswith(HIDDEN_FILE_EXTS)


def _fold(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _entry_info(root_real, full, name, is_dir, st):
    info = {"name": name, "rel": rel_of(root_real, full), "dir": bool(is_dir)}
    if not is_dir:
        info["size"] = st.st_size
        info["mtime"] = st.st_mtime
        info["kind"] = kind_of(name)
    return info


def list_dir(root, rel="", show_hidden=False, guard=None):
    """Um nivel da arvore. Pastas primeiro, ordem alfabetica. Links que saem do projeto somem."""
    from cw import filebrowser as fb
    root_real = os.path.realpath(root)
    base = safe_join(root_real, rel)
    if not os.path.isdir(base):
        raise PathDenied("pasta nao encontrada", 404)
    items, truncated = [], False
    try:
        with os.scandir(base) as it:
            entries = sorted(it, key=lambda e: (not _isdir(e), e.name.lower()))
    except OSError as e:
        raise PathDenied(f"nao foi possivel listar: {e.strerror or e}", 403)
    for e in entries:
        is_dir = _isdir(e)
        if not show_hidden and is_hidden_entry(e.name, is_dir):
            continue
        full = os.path.join(base, e.name)
        if fb.entry_hidden(root_real, full, e.name, guard):
            continue
        try:
            if e.is_symlink():
                real = os.path.realpath(full)
                if not within(real, root_real):
                    continue                      # link para fora: nunca aparece
                full_for = real
            else:
                full_for = full
            st = e.stat()
        except OSError:
            continue
        if len(items) >= LIST_LIMIT:
            truncated = True
            break
        item = _entry_info(root_real, full_for if e.is_symlink() else full, e.name, is_dir, st)
        items.append(item)
    return {"dir": rel_of(root_real, base), "items": items, "truncated": truncated}


def _isdir(e):
    try:
        return e.is_dir()
    except OSError:
        return False


def search(root, query, show_hidden=False, limit=SEARCH_LIMIT, guard=None):
    """Busca por nome (sem acento, sem caixa) em todo o projeto, sem seguir links."""
    root_real = os.path.realpath(root)
    q = _fold(query).strip()
    out, visited, truncated = [], 0, False
    if not q:
        return {"items": [], "truncated": False}
    from cw import filebrowser as fb
    for dirpath, dirnames, filenames in os.walk(root_real, followlinks=False):
        if not show_hidden:
            dirnames[:] = [d for d in dirnames if not is_hidden_entry(d, True)]
        # junctions/links que apontam para fora do projeto nunca entram na busca
        dirnames[:] = [d for d in dirnames if within(os.path.realpath(os.path.join(dirpath, d)), root_real)]
        dirnames[:] = [d for d in dirnames if not fb.entry_hidden(root_real, os.path.join(dirpath, d), d, guard)]
        filenames = [f for f in filenames if not fb.entry_hidden(root_real, os.path.join(dirpath, f), f, guard)]
        dirnames.sort(key=str.lower)
        for name in sorted(dirnames, key=str.lower) + sorted(filenames, key=str.lower):
            visited += 1
            if visited > SEARCH_VISIT_LIMIT:
                return {"items": out, "truncated": True}
            is_dir = name in dirnames
            if not is_dir and not show_hidden and is_hidden_entry(name, False):
                continue
            if q in _fold(name):
                full = os.path.join(dirpath, name)
                try:
                    st = os.stat(full)
                except OSError:
                    continue
                out.append(_entry_info(root_real, full, name, is_dir, st))
                if len(out) >= limit:
                    return {"items": out, "truncated": True}
    return {"items": out, "truncated": truncated}


# ───────────────────────────── arquivo ─────────────────────────────
def looks_binary(path):
    try:
        with open(path, "rb") as f:
            return b"\x00" in f.read(4096)
    except OSError:
        return True


def file_info(root, rel):
    real = safe_join(root, rel)
    if not os.path.isfile(real):
        raise PathDenied("arquivo nao encontrado", 404)
    st = os.stat(real)
    name = os.path.basename(real)
    kind = kind_of(name)
    if kind == "other" and not looks_binary(real):
        kind = "text"
    size = st.st_size
    mode = "full"
    if is_text_kind(kind):
        if size > TEXT_HARD_MAX:
            mode = "download"
        elif size > TEXT_FULL_MAX:
            mode = "chunked"
    return {
        "name": name, "rel": rel_of(root, real), "size": size, "mtime": st.st_mtime,
        "ext": ext_of(name), "kind": kind, "mime": mime_of(name), "text": is_text_kind(kind),
        "mode": mode, "chunk": CHUNK, "full_max": TEXT_FULL_MAX, "hard_max": TEXT_HARD_MAX,
        "age": max(0, int(time.time() - st.st_mtime)),
    }


def read_text(root, rel, offset=0, length=None):
    """Le um pedaco de texto (bytes offset..offset+length). Corta na ultima quebra de linha
    para nao partir caracteres; `next` e o offset da proxima parte (None no fim)."""
    real = safe_join(root, rel)
    if not os.path.isfile(real):
        raise PathDenied("arquivo nao encontrado", 404)
    size = os.path.getsize(real)
    kind = kind_of(os.path.basename(real))
    if kind == "other" and looks_binary(real):
        raise PathDenied("arquivo binario", 415)
    if size > TEXT_HARD_MAX:
        raise PathDenied("arquivo grande demais para visualizar; use Baixar", 413)
    offset = max(0, int(offset or 0))
    length = TEXT_FULL_MAX if length is None else max(1, min(int(length), TEXT_FULL_MAX))
    with open(real, "rb") as f:
        f.seek(offset)
        data = f.read(length)
    end = offset + len(data)
    if end < size:
        cut = data.rfind(b"\n")
        if cut > 0:
            data = data[:cut + 1]
        else:                                   # sem quebra: nao deixa um UTF-8 partido no fim
            for back in range(1, 4):
                if len(data) > back and (data[-back] & 0xC0) != 0x80:
                    if data[-back] >= 0xC0:
                        data = data[:-back]
                    break
        end = offset + len(data)
    text = data.decode("utf-8", errors="replace")
    if offset == 0 and text.startswith("﻿"):
        text = text[1:]
    return {"text": text, "offset": offset, "next": end if end < size else None, "size": size,
            "mtime": os.path.getmtime(real)}


_SANDBOX_KINDS = ("html", "image")


def raw_headers(path, download=False):
    """Cabecalhos de seguranca ao servir o arquivo cru. SVG e HTML nunca rodam script no
    contexto do Orbita: `CSP sandbox` sem allow-scripts/allow-same-origin vale mesmo se alguem
    abrir a URL direto numa aba."""
    name = os.path.basename(path)
    kind = kind_of(name)
    e = ext_of(name)
    h = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
    if e in ("svg", "html", "htm", "xml", "xhtml") or kind in ("html",):
        h["Content-Security-Policy"] = ("sandbox; default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
                                        "font-src data:; media-src data:")
    safe_inline = kind in ("image", "pdf", "video", "audio", "html")
    disp = "attachment" if (download or not safe_inline) else "inline"
    from urllib.parse import quote
    h["Content-Disposition"] = f"{disp}; filename*=UTF-8''{quote(name)}"
    return h
