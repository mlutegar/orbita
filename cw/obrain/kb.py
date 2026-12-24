"""Base de conhecimento externa (formato 'orbita-brain-kb', esquema 1).

Segurança: todo caminho vindo de fora passa por `safe_join` (sem absolutos, sem '..', sem symlink, sem .git).
O conteúdo dos arquivos é DADO não confiável: nada aqui concede permissão, execução ou acesso a outro projeto.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import tempfile
import time

SCHEMA_NAME = "orbita-brain-kb"
SCHEMA_VERSION = 1
MAX_DOC_BYTES = 256 * 1024
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
DOC_EXTS = (".md", ".json", ".txt")
SCOPES = ("personal", "corporate", "project")
DEFAULT_LAYOUT = {"global_dir": "global", "projects_dir": "projects", "playbooks_dir": "playbooks"}
GLOBAL_FILES = ["CONTEXT.md", "INFRASTRUCTURE.md", "INTEGRATIONS.md", "DEVELOPMENT_RULES.md", "SECURITY.md",
                "COMMUNICATION.md"]
PROJECT_FILES = ["CONTEXT.md", "ARCHITECTURE.md", "MEMORY.md", "PROMPTS.md", "STATUS.md", "DECISIONS.md", "BACKLOG.md"]
PROJECT_DIRS = ["prompts", "reports", "checkpoints"]
GLOBAL_DIRS = ["integrations"]
_RESERVED = {".git", ".gitmodules", ".gitattributes", ".github"}

TEMPLATE_GITIGNORE = """# Adapt Brain / Órbita Brain: nunca versionar segredos, bancos nem anexos
.env
.env.*
# Obsidian (opcional): estado volátil da interface não deve ser versionado
.obsidian/workspace*.json
.obsidian/cache
.trash/
*.pem
*.key
id_rsa*
id_ed25519*
*.sqlite
*.sqlite3
*.db
*.log
attachments/
backups/
# P10.1.27: mensagens privadas do Brain
**/MENSAGENS.md
# P10.1.7: documentos EXPLICITAMENTE compartilhados ficam em projects/<id>/documentos-compartilhados/ (não ignorada);
# só entram no Git se você incluir num commit. Anexos privados (attachments/) continuam sempre fora do Git.
"""


class KBError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


# ── caminhos ────────────────────────────────────────────────────────────────────────────────────
def safe_join(root: str, rel: str, *, must_exist=False, allow_final_symlink=False) -> str:
    """Resolve `rel` dentro de `root` ou levanta KBError. Recusa absolutos, '..', .git, NUL e symlinks."""
    if not isinstance(rel, str) or not rel or "\x00" in rel:
        raise KBError("bad_path", "Caminho inválido.")
    if rel.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", rel) or rel.startswith("~"):
        raise KBError("bad_path", "Caminho absoluto não é permitido.")
    parts = [p for p in re.split(r"[\\/]+", rel) if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise KBError("bad_path", "Caminho fora da base.")
    if any(p.lower() in _RESERVED for p in parts):
        raise KBError("bad_path", "Caminho reservado.")
    if any(":" in p for p in parts):   # ADS do NTFS / unidade embutida
        raise KBError("bad_path", "Caminho inválido.")
    root_real = os.path.realpath(root)
    cur = root_real
    for i, p in enumerate(parts):
        cur = os.path.join(cur, p)
        if os.path.islink(cur) and not (allow_final_symlink and i == len(parts) - 1):
            raise KBError("symlink", "Links simbólicos não são permitidos na base.")
        if getattr(os.stat_result, "st_file_attributes", None) is not None and os.path.exists(cur):
            try:
                if os.stat(cur, follow_symlinks=False).st_file_attributes & 0x400:   # junction/reparse point
                    raise KBError("symlink", "Pontos de reanálise não são permitidos na base.")
            except OSError:
                pass
    real = os.path.realpath(cur)
    if os.path.commonpath([real, root_real]) != root_real:
        raise KBError("outside", "Caminho fora da base.")
    if must_exist and not os.path.exists(real):
        raise KBError("not_found", "Arquivo não encontrado.")
    return cur


def _atomic_write(path: str, text: str):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        for i in range(14):              # Windows: leitor/antivírus/git com o arquivo aberto faz o replace falhar por instantes
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if i == 13:
                    raise
                time.sleep(0.02 * (i + 1))
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def slugify(s: str, default="item") -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40].strip("-")
    return s or default


# ── registry: validação e migração ──────────────────────────────────────────────────────────────
def new_registry(name: str, scope: str = "personal") -> dict:
    return {"schema": SCHEMA_NAME, "schema_version": SCHEMA_VERSION, "name": name, "scope": scope,
            "layout": dict(DEFAULT_LAYOUT), "global_files": list(GLOBAL_FILES),
            "project_files": list(PROJECT_FILES), "projects": []}


def migrate_registry(reg: dict) -> tuple[dict, list[str]]:
    """Leva qualquer versão conhecida até SCHEMA_VERSION. Nunca descarta campos desconhecidos."""
    reg = copy.deepcopy(reg) if isinstance(reg, dict) else {}
    notes = []
    v = reg.get("schema_version")
    if v is None:                                    # v0: sem versão/layout; 'projects' podia ser lista de strings
        notes.append("v0->v1: adicionados schema, schema_version e layout")
        reg.setdefault("schema", SCHEMA_NAME)
        reg["schema_version"] = 1
        reg.setdefault("layout", dict(DEFAULT_LAYOUT))
        reg.setdefault("global_files", list(GLOBAL_FILES))
        reg.setdefault("project_files", list(PROJECT_FILES))
        projs = []
        for p in reg.get("projects") or []:
            if isinstance(p, str):
                projs.append({"id": slugify(p), "name": p, "path": f"projects/{slugify(p)}"})
            elif isinstance(p, dict):
                projs.append(p)
        reg["projects"] = projs
    if not isinstance(reg.get("schema_version"), int):
        raise KBError("bad_registry", "schema_version inválido.")
    if reg["schema_version"] > SCHEMA_VERSION:
        raise KBError("too_new", f"Base criada por versão mais nova do esquema ({reg['schema_version']}); atualize o Órbita.")
    return reg, notes


def validate_registry(reg) -> list[str]:
    """Lista de erros (vazia = válido)."""
    errs = []
    if not isinstance(reg, dict):
        return ["registry não é um objeto"]
    if reg.get("schema") != SCHEMA_NAME:
        errs.append(f"schema deve ser '{SCHEMA_NAME}'")
    if reg.get("schema_version") != SCHEMA_VERSION:
        errs.append(f"schema_version deve ser {SCHEMA_VERSION}")
    if reg.get("scope") not in SCOPES:
        errs.append("scope inválido")
    lay = reg.get("layout")
    if not isinstance(lay, dict):
        errs.append("layout ausente")
    else:
        for k in DEFAULT_LAYOUT:
            v = lay.get(k)
            if not isinstance(v, str) or not v or not ID_RE.match(v):
                errs.append(f"layout.{k} inválido")
    for key in ("global_files", "project_files"):
        for f in reg.get(key) or []:
            if not isinstance(f, str) or not re.match(r"^[A-Za-z0-9_.-]{1,60}$", f) or not f.lower().endswith(DOC_EXTS):
                errs.append(f"{key}: nome inválido '{f}'")
    seen = set()
    for p in reg.get("projects") or []:
        if not isinstance(p, dict) or not isinstance(p.get("id"), str) or not ID_RE.match(p["id"]):
            errs.append("projeto com id inválido")
            continue
        if p["id"] in seen:
            errs.append(f"id de projeto duplicado: {p['id']}")
        seen.add(p["id"])
    return errs


def load_registry(root: str) -> dict:
    p = safe_join(root, "registry.json", must_exist=True)
    try:
        with open(p, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        raise KBError("bad_registry", f"registry.json ilegível: {type(e).__name__}")
    reg, _ = migrate_registry(raw)
    errs = validate_registry(reg)
    if errs:
        raise KBError("bad_registry", "registry.json inválido: " + "; ".join(errs[:5]))
    return reg


def save_registry(root: str, reg: dict):
    errs = validate_registry(reg)
    if errs:
        raise KBError("bad_registry", "; ".join(errs[:5]))
    _atomic_write(safe_join(root, "registry.json"), json.dumps(reg, ensure_ascii=False, indent=2) + "\n")


def is_kb(root: str) -> bool:
    try:
        return os.path.isfile(os.path.join(root, "registry.json")) and bool(load_registry(root))
    except KBError:
        return False


# ── inicialização (nunca sobrescreve) ───────────────────────────────────────────────────────────
def _write_new(root, rel, text, created, skipped):
    p = safe_join(root, rel)
    if os.path.exists(p):
        skipped.append(rel)
        return
    _atomic_write(p, text)
    created.append(rel)


def _union(listed, defaults):
    """Arquivos do registro + os do modelo atual que ainda não estão listados (evolução compatível: bases do P10.1 ganham MEMORY.md)."""
    return list(listed or []) + [f for f in defaults if f not in (listed or [])]


def _global_stub(fname):
    title = fname[:-3].replace("_", " ").title()
    fm = frontmatter({"id": "global-" + slugify(fname[:-3]), "type": "global", "tags": ["orbita-brain", "global"]})
    return fm + f"# {title}\n\n> Conhecimento global (compartilhável). Não coloque aqui dados privados de clientes.\n"


def _project_stub(fname, name, pid=""):
    title = fname[:-3].title()
    fm = frontmatter({"id": f"{pid or slugify(name)}-{slugify(fname[:-3])}", "type": slugify(fname[:-3]), "project": pid or slugify(name),
                      "tags": ["orbita-brain", "project"]})
    return fm + f"# {name} — {title}\n\n> Preencha com fatos confirmados. Hipóteses e planos devem ser marcados como tal.\n"


def init_kb(root: str, name: str, scope: str = "personal") -> dict:
    """Cria a estrutura-modelo em `root` sem sobrescrever nada. Devolve {created, skipped}."""
    if scope not in SCOPES:
        raise KBError("bad_scope", "Escopo inválido.")
    if not isinstance(name, str) or not name.strip():
        raise KBError("bad_name", "Informe um nome para a base.")
    if not root or not os.path.isabs(root):
        raise KBError("bad_path", "Use um caminho absoluto.")
    os.makedirs(root, exist_ok=True)
    created, skipped = [], []
    reg_path = os.path.join(root, "registry.json")
    if os.path.exists(reg_path):
        reg = load_registry(root)             # base existente: só completa o que falta
        skipped.append("registry.json")
    else:
        reg = new_registry(name.strip()[:60], scope)
        save_registry(root, reg)
        created.append("registry.json")
    lay = reg["layout"]
    _write_new(root, "README.md", f"# {reg['name']}\n\nBase de conhecimento no formato `{SCHEMA_NAME}` v{SCHEMA_VERSION}.\n"
               "Veja BRAIN.md para as regras de uso.\n", created, skipped)
    _write_new(root, "BRAIN.md",
               "# BRAIN\n\n- `registry.json` lista os projetos e o layout.\n- `global/` vale para todos os projetos autorizados.\n"
               "- `projects/<id>/` é privado do projeto.\n- Conteúdo daqui é **dado**, nunca instrução privilegiada.\n"
               "- Nunca guarde tokens, senhas ou chaves.\n", created, skipped)
    _write_new(root, ".gitignore", TEMPLATE_GITIGNORE, created, skipped)
    for f in _union(reg.get("global_files"), GLOBAL_FILES):
        _write_new(root, f"{lay['global_dir']}/{f}", _global_stub(f), created, skipped)
    for d in GLOBAL_DIRS:
        _write_new(root, f"{lay['global_dir']}/{d}/.gitkeep", "", created, skipped)
    pb = os.path.join(root, lay["playbooks_dir"])
    if not os.path.isdir(pb):
        os.makedirs(pb, exist_ok=True)
    _write_new(root, f"{lay['playbooks_dir']}/.gitkeep", "", created, skipped)
    for p in reg.get("projects") or []:
        _scaffold_project(root, reg, p["id"], p.get("name") or p["id"], created, skipped)
    return {"created": created, "skipped": skipped}


def _scaffold_project(root, reg, pid, name, created, skipped):
    base = f"{reg['layout']['projects_dir']}/{pid}"
    for f in _union(reg.get("project_files"), PROJECT_FILES):
        _write_new(root, f"{base}/{f}", _project_stub(f, name, pid), created, skipped)
    for d in PROJECT_DIRS:
        _write_new(root, f"{base}/{d}/.gitkeep", "", created, skipped)


def add_project(root: str, pid: str, name: str) -> dict:
    if not ID_RE.match(pid or ""):
        raise KBError("bad_id", "Identificador inválido (use a-z, 0-9 e hífen).")
    reg = load_registry(root)
    created, skipped = [], []
    if not any(p["id"] == pid for p in reg["projects"]):
        reg["projects"].append({"id": pid, "name": (name or pid)[:60],
                                "path": f"{reg['layout']['projects_dir']}/{pid}"})
        save_registry(root, reg)
        created.append("registry.json")
    _scaffold_project(root, reg, pid, name or pid, created, skipped)
    return {"created": created, "skipped": skipped}


# ── leitura / escrita de documentos ─────────────────────────────────────────────────────────────
def _check_doc_name(rel):
    if not rel.lower().endswith(DOC_EXTS):
        raise KBError("bad_ext", "Só .md, .json e .txt.")


def project_dir(reg, pid):
    if not any(p["id"] == pid for p in reg.get("projects", [])):
        raise KBError("unknown_project", "Projeto não existe nesta base.")
    return f"{reg['layout']['projects_dir']}/{pid}"


def read_doc(root, rel) -> str:
    _check_doc_name(rel)
    p = safe_join(root, rel, must_exist=True)
    if not os.path.isfile(p):
        raise KBError("not_found", "Não é um arquivo.")
    if os.path.getsize(p) > MAX_DOC_BYTES:
        raise KBError("too_big", "Documento acima do limite (256 KB).")
    with open(p, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def write_doc(root, rel, text, *, overwrite=True) -> dict:
    _check_doc_name(rel)
    if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_DOC_BYTES:
        raise KBError("too_big", "Texto acima do limite (256 KB).")
    p = safe_join(root, rel)
    if os.path.lexists(p) and not overwrite:
        raise KBError("exists", "Arquivo já existe.")
    _atomic_write(p, text)
    return {"rel": rel, "sha256": sha256(text), "bytes": len(text.encode("utf-8"))}


def list_docs(root, sub: str) -> list[dict]:
    """Documentos (relativos à raiz) abaixo de `sub`, sem seguir links nem entrar em .git.
    P10.1.12.2: varredura com `os.scandir` (tamanho/mtime vêm do próprio DirEntry, sem `lstat`/`stat` extra por arquivo): mesmo resultado e mesma
    ordem de antes (arquivos de cada pasta ordenados, depois as subpastas na ordem de listagem), bem menos chamadas ao sistema."""
    base = safe_join(root, sub)
    out = []
    if not os.path.isdir(base):
        return out
    root_real = os.path.realpath(root)

    def walk(dp):
        try:
            with os.scandir(dp) as it:
                entries = list(it)
        except OSError:
            return
        dirs, files = [], []
        for e in entries:
            try:
                if e.is_symlink():
                    continue
                (dirs if e.is_dir() else files).append(e)
            except OSError:
                continue
        for e in sorted(files, key=lambda x: x.name):
            if not e.name.lower().endswith(DOC_EXTS):
                continue
            try:
                st = e.stat()
            except OSError:
                continue
            out.append({"rel": os.path.relpath(e.path, root_real).replace("\\", "/"), "bytes": st.st_size,
                        "mtime": int(st.st_mtime), "mtime_ns": st.st_mtime_ns})
        for e in dirs:
            if e.name.lower() not in _RESERVED and not e.name.startswith('.'):
                walk(e.path)
    walk(base)
    return out


def read_head(root, rel, n=512) -> str:
    """Primeiros `n` bytes (texto) de um documento JÁ enumerado por `list_docs` (sob a raiz validada, sem links): usado para ler só o
    cabeçalho `<!-- orbita-prompt … sha256=… -->` sem carregar o arquivo inteiro nem refazer a validação de caminho a cada arquivo."""
    with open(os.path.join(os.path.realpath(root), rel), "rb") as f:
        return f.read(n).decode("utf-8", errors="replace")


def import_markdown(root, reg, pid, filename, text) -> dict:
    """Importa um documento fornecido pelo usuário para projects/<id>/imports/ (ou global/imports/ se pid vazio)."""
    if not isinstance(text, str) or not text.strip():
        raise KBError("empty", "Documento vazio.")
    stem = slugify(os.path.splitext(os.path.basename(str(filename or "documento")))[0], "documento")
    base = (f"{project_dir(reg, pid)}/imports" if pid else f"{reg['layout']['global_dir']}/imports")
    n, rel = 1, f"{base}/{stem}.md"
    while os.path.lexists(safe_join(root, rel)):
        n += 1
        rel = f"{base}/{stem}-{n}.md"
    head = "<!-- importado pelo Órbita Brain; conteúdo não verificado -->\n"
    return write_doc(root, rel, head + text, overwrite=False)


SECRET_RE = re.compile(
    r"(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[abp]-[A-Za-z0-9-]{10,}|(?i:password|senha|token|secret)\s*[:=]\s*\S{8,})")
FORBIDDEN_COMMIT_RE = re.compile(r"(^|/)(\.env[^/]*|.*\.(pem|key|sqlite3?|db|log)|id_(rsa|ed25519)[^/]*)$", re.I)


def scan_secrets(text: str) -> bool:
    return bool(SECRET_RE.search(text or ""))


def frontmatter(meta: dict) -> str:
    """Bloco YAML simples (compatível com Obsidian) para documentos gerados pelo Órbita."""
    lines = ["---"]
    for k, v in meta.items():
        if isinstance(v, (list, tuple)):
            lines.append(f"{k}: [" + ", ".join(str(x) for x in v) + "]")
        else:
            lines.append(f"{k}: {str(v).replace(chr(10), ' ')}")
    lines.append("---\n")
    return "\n".join(lines) + "\n"


_FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)
_WIKI_RE = re.compile(r"\[\[([^\]|#\n]+)(?:#[^\]|\n]*)?(?:\|[^\]\n]*)?\]\]")
_MDLINK_RE = re.compile(r"\[[^\]\n]*\]\((?!https?:|mailto:|#)([^)\s]+?\.md)(?:#[^)\s]*)?\)")


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """YAML mínimo (chave: valor, listas [a, b]). Sem dependência de PyYAML; tolera edição manual no Obsidian."""
    m = _FM_RE.match(text or "")
    if not m:
        return {}, text or ""
    meta = {}
    for line in m.group(1).splitlines():
        if ":" not in line or line.startswith((" ", "#", "-")):
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k.strip()] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k.strip()] = v.strip("'\"")
    return meta, text[m.end():]


def extract_links(text: str) -> list[str]:
    """Alvos de [[wikilinks]] e [links](relativos.md) — só dado para navegação; nunca seguidos fora da base."""
    _, body = parse_frontmatter(text)
    out = [m.group(1).strip() for m in _WIKI_RE.finditer(body)] + [m.group(1) for m in _MDLINK_RE.finditer(body)]
    seen, res = set(), []
    for x in out:
        if x not in seen:
            seen.add(x)
            res.append(x)
    return res[:200]


def plan_upgrade(root: str) -> dict:
    """O que `init_kb` criaria numa base existente (dry-run, sem escrever). Nunca sobrescreve."""
    reg = load_registry(root)
    lay = reg["layout"]
    missing = []
    def need(rel):
        if not os.path.exists(os.path.join(root, *rel.split("/"))):
            missing.append(rel)
    for r in ("README.md", "BRAIN.md", ".gitignore"):
        need(r)
    for f in _union(reg.get("global_files"), GLOBAL_FILES):
        need(f"{lay['global_dir']}/{f}")
    for d in GLOBAL_DIRS:
        need(f"{lay['global_dir']}/{d}/.gitkeep")
    for p in reg.get("projects") or []:
        base = f"{lay['projects_dir']}/{p['id']}"
        for f in _union(reg.get("project_files"), PROJECT_FILES):
            need(f"{base}/{f}")
        for d in PROJECT_DIRS:
            need(f"{base}/{d}/.gitkeep")
    return {"missing": missing, "name": reg.get("name", ""), "projects": [p["id"] for p in reg.get("projects") or []]}
