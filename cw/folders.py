# -*- coding: utf-8 -*-
"""Regras de pastas do Orbita: o que nunca listar, o que esconder, selos de
projeto e navegacao segura por pastas (so nomes de pastas, nunca arquivos).

Tudo aqui e puro (sem estado global) para ser testavel sem subir o servidor.
"""
import os

# Pastas de sistema escondidas por padrao ("Mostrar ocultas" as revela).
SYSTEM_NAMES = frozenset({
    "appdata", "node_modules", "library", "$recycle.bin", "windows",
    "program files", "program files (x86)", "programdata",
    "system volume information", "application data", "local settings",
    "__pycache__", "venv", ".venv", "site-packages",
})

# Marcadores que dizem "isto e um projeto" -> selo mostrado na tela.
_MARKERS = (
    ("git", (".git",)),
    ("node", ("package.json",)),
    ("python", ("pyproject.toml", "requirements.txt", "setup.py", "Pipfile")),
    ("rust", ("Cargo.toml",)),
    ("go", ("go.mod",)),
    ("java", ("pom.xml", "build.gradle", "build.gradle.kts")),
    ("dotnet", ("global.json",)),
)

MAX_ENTRIES = 400

# Sugestoes para "Onde ficam seus projetos?" (relativas ao home).
SUGGESTED_RELATIVE = (
    "Projetos", "projetos", "Projects", "projects", "dev", "Dev", "code",
    "Code", "repos", "Repos", "src",
    os.path.join("Documents", "GitHub"),
    os.path.join("Documents", "Projetos"),
    os.path.join("Documents", "Projects"),
    os.path.join("source", "repos"),
    os.path.join("Desktop", "Projetos"),
)


def key(path):
    """Chave de comparacao de caminhos (resolve links, ignora caixa no Windows)."""
    return os.path.normcase(os.path.realpath(path))


def within(path, base):
    """True se `path` e `base` ou esta dentro dela."""
    try:
        p, b = key(path), key(base)
    except Exception:
        return False
    return p == b or p.startswith(b.rstrip("\\/") + os.sep)


def is_hidden_name(name):
    """Pasta oculta por padrao: comeca com '.' ou e pasta de sistema."""
    name = (name or "").rstrip("\\/")
    name = name.replace("\\", "/").split("/")[-1]
    return name.startswith(".") or name.lower() in SYSTEM_NAMES


def is_pyinstaller_dir(path):
    """Pasta gerada pelo PyInstaller (_internal, _MEIxxxx ou com base_library.zip)."""
    try:
        name = os.path.basename(path.rstrip("\\/"))
        if name.startswith("_MEI"):
            return True
        return os.path.isfile(os.path.join(path, "base_library.zip"))
    except Exception:
        return False


def is_never_listed(path, protected=()):
    """Pastas que NUNCA aparecem: instalacao do app, data dir, PyInstaller."""
    if not path:
        return True
    if any(within(path, p) for p in protected if p):
        return True
    return is_pyinstaller_dir(path)


def project_badges(path):
    """Selos de um projeto: ['git', 'node', 'python', ...] (vazio = pasta comum)."""
    out = []
    try:
        names = set(os.listdir(path))
    except OSError:
        return out
    for badge, files in _MARKERS:
        if any(f in names for f in files):
            out.append(badge)
    return out


def list_subfolders(path, protected=(), with_badges=False, limit=MAX_ENTRIES):
    """Subpastas diretas de `path` (somente diretorios, ordenadas por nome).

    Nunca devolve arquivos. Pastas ilegiveis sao ignoradas. Cada item:
    {name, path, hidden[, badges]}. `hidden` marca ocultas (.x / sistema) —
    quem chama decide se mostra. 'Nunca listar' ja vem filtrado aqui.
    """
    items = []
    try:
        with os.scandir(path) as it:
            entries = list(it)
    except OSError:
        return items
    entries.sort(key=lambda e: e.name.lower())
    from cw.filebrowser import blocked_name       # P10.1.43 (import tardio: filebrowser importa este modulo)
    for e in entries:
        try:
            if not e.is_dir():
                continue
        except OSError:
            continue
        full = os.path.join(path, e.name)
        if blocked_name(e.name) or is_never_listed(full, protected):
            continue
        item = {"name": e.name, "path": full, "hidden": is_hidden_name(e.name)}
        if with_badges:
            item["badges"] = project_badges(full)
        items.append(item)
        if len(items) >= limit:
            break
    return items


def suggest_roots(home=None):
    """Pastas de projetos comuns que existem no computador."""
    home = home or os.path.expanduser("~")
    seen, out = set(), []
    for rel in SUGGESTED_RELATIVE:
        p = os.path.join(home, rel)
        if not os.path.isdir(p):
            continue
        k = key(p)
        if k in seen:
            continue
        seen.add(k)
        out.append(os.path.abspath(p))
    return out


def breadcrumbs(path, base):
    """Trilha clicavel de `base` ate `path`: [{name, path}, ...]."""
    base_abs = os.path.abspath(base)
    path_abs = os.path.abspath(path)
    crumbs = [{"name": os.path.basename(base_abs.rstrip("\\/")) or base_abs,
               "path": base_abs}]
    try:
        rel = os.path.relpath(path_abs, base_abs)
    except ValueError:
        return crumbs
    if rel in (".", ""):
        return crumbs
    cur = base_abs
    for part in rel.replace("\\", "/").split("/"):
        if not part or part == ".":
            continue
        cur = os.path.join(cur, part)
        crumbs.append({"name": part, "path": cur})
    return crumbs


def browse(path, roots, protected=(), show_hidden=False):
    """Navegador de pastas confinado a `roots`.

    Devolve (dict, erro). erro in {None, 'fora', 'protegida', 'nao_pasta'}.
    So lista NOMES DE PASTAS; entradas cujo destino real sai das `roots`
    (links/juncoes) sao omitidas.
    """
    roots = [r for r in roots if r and os.path.isdir(r)]
    if not path:
        path = roots[0] if roots else ""
    if not path or not roots:
        return None, "fora"
    if not os.path.isdir(path):
        return None, "nao_pasta"
    base = next((r for r in roots if within(path, r)), None)
    if base is None:
        return None, "fora"
    if is_never_listed(path, protected):
        return None, "protegida"
    entries = []
    for it in list_subfolders(path, protected, with_badges=True):
        if not any(within(it["path"], r) for r in roots):
            continue
        if it["hidden"] and not show_hidden:
            continue
        entries.append(it)
    at_root = key(path) == key(base)
    parent = None if at_root else os.path.dirname(os.path.abspath(path))
    return {
        "path": os.path.abspath(path),
        "name": os.path.basename(os.path.abspath(path).rstrip("\\/")) or path,
        "parent": parent,
        "crumbs": breadcrumbs(path, base),
        "entries": entries,
        "badges": project_badges(path),
    }, None
