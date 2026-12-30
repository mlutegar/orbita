# -*- coding: utf-8 -*-
"""P10.1.42 - modo "Arquivos": navegar, buscar e ver (SOMENTE LEITURA) arquivos das pastas permitidas.

Puro (sem Starlette e sem estado do servidor) para ser testavel. Reaproveita:
  - cw.obrain.access: recusa de `..`/UNC/dispositivos/links e a regra de nomes sensiveis;
  - cw.projectfiles: tipos, MIME, cabecalhos de seguranca e leitura de texto;
  - cw.folders: comparacao de caminhos.

Regra unica: o que `blocked_name` ou `Guard` recusam nao e listado, buscado nem servido (nem o nome).
"""
import hashlib
import heapq
import json
import os
import re
import stat
import threading
import time
from collections import deque

from cw import projectfiles as pf
from cw.folders import within
from cw.obrain import access as _access

IMAGE_EXTS = frozenset({"png", "jpg", "jpeg", "gif", "webp", "svg"})
_DOC_KINDS = frozenset({"markdown", "text", "pdf", "office", "csv", "html"})
TYPES = ("all", "images", "docs")

# limites (busca e Recentes rodam fora do event loop, num executor proprio)
MAX_DEPTH = 12
MAX_VISIT = 120_000
MAX_SECONDS = 5.0
MAX_RESULTS = 200
MAX_RECENT = 500
LIST_LIMIT = 3000

# miniaturas
THUMB_PX = 360
THUMB_MAX_SOURCE = 25 * 1024 * 1024
THUMB_MAX_PIXELS = 40_000_000
THUMB_MAX_SVG = 1024 * 1024
THUMB_CACHE_MAX = 3000

# pastas que nao entram em Recentes/busca (dependencias, caches, controle de versao)
SKIP_WALK = pf.HIDDEN_DIRS

CREDENTIAL_DIRS = frozenset(_access.SENSITIVE_DIRS) | {
    "credentials", "credential", ".credentials", ".claude", ".codex", ".gemini", ".oci", ".terraform.d", "gcloud"}
_EXTRA_SECRET = re.compile(
    r"(^\.env|\.env$|^\.credentials|^\.?(netrc|npmrc|pypirc|pgpass)$|^\.git-credentials$|^id_(rsa|dsa|ecdsa|ed25519)|"
    r"\.(pem|key|p8|p12|pfx|crt|cer|der|jks|keystore|ppk|kdbx)(\.(bak|old|orig|backup))?$|"
    r"\.(db|db3|sqlite|sqlite3|sqlitedb)([-.~].*)?$|^(service[-_]?account|client[-_]secret).*\.json$)", re.I)
# no modo fonte o DATA_DIR e a propria pasta do repositorio: estes itens (no topo dela) sao dados do Orbita
_DATA_ENTRY = re.compile(
    r"^(claude_web_(?!.*\.py$).*|orbita([._-].*)?\.(db|log|json)([-.].*)?|orbita_brain|orbita_telegram.*|\.orbita_health|\.openai_api_key|"
    r"claude_web\.log.*|agent_(cwd|integrations\.json|sessions\.json)|diag|model_probe|webview|appbrowser|arquivos_roots\.json|thumbs_arquivos)$", re.I)


class Denied(Exception):
    def __init__(self, message="acesso negado", status=403):
        super().__init__(message)
        self.status = status


def blocked_name(name):
    """True se um arquivo OU pasta com este nome nunca pode aparecer."""
    if name.lower() in CREDENTIAL_DIRS or _EXTRA_SECRET.search(name):
        return True
    return bool(_access.is_sensitive_rel(name))


def _norm(p):
    return os.path.normcase(os.path.abspath(p))


class Guard:
    """Pastas internas do Orbita. `protected`: bloqueadas inteiras. `data_top`: pasta de dados que tambem e
    pasta de codigo (modo fonte) — nela so os itens de dados sao bloqueados."""

    def __init__(self, protected=(), data_top=""):
        self.protected = [os.path.realpath(p) for p in protected if p]
        self._prot = [_norm(p) for p in self.protected]
        self.data_top = _norm(os.path.realpath(data_top)) if data_top else ""

    def path_blocked(self, path):
        """`path` ja deve ser um caminho real."""
        p = _norm(path)
        for base in self._prot:
            if p == base or p.startswith(base.rstrip("\\/") + os.sep):
                return True
        if self.data_top and p.startswith(self.data_top.rstrip("\\/") + os.sep):
            first = p[len(self.data_top.rstrip("\\/")) + 1:].split(os.sep, 1)[0]
            if _DATA_ENTRY.match(first):
                return True
        return False


# ───────────────────── P10.1.43 - mesmo filtro nas rotas antigas de arquivos ─────────────────────
NOT_FOUND = "arquivo nao encontrado"


def unsafe_path(path):
    """Recusa pela SINTAXE, antes de tocar no disco (abrir um UNC ja dispara a autenticacao de rede):
    NUL, UNC/dispositivos, `..` e, no Windows, `:` (ADS), ponto/espaco no fim e CON/NUL/COM1..."""
    s = str(path or "").replace("\\", "/")
    if "\x00" in s or s.startswith("//"):
        return True
    parts = [p for p in os.path.splitdrive(s)[1].split("/") if p not in ("", ".")]
    return ".." in parts or (os.name == "nt" and any(_access.bad_component(p) for p in parts))


def _parts(path, base):
    rel = os.path.relpath(path, base).replace("\\", "/")
    return [] if rel == "." else rel.split("/")


def _under(path, base):
    p, b = _norm(path), _norm(base)
    return p == b or p.startswith(b.rstrip("\\/") + os.sep)


def hidden(path, bases, guard, trusted=()):
    """True se `path` (absoluto) nunca pode ser listado, lido nem servido.

    Os nomes sao conferidos do ponto da raiz mais especifica para baixo, no caminho pedido E no real (link ou
    nome curto 8.3). A propria raiz nao pode estar numa pasta de credenciais, salvo as `trusted` (planos e
    projetos do ~/.claude, criados pelo Claude). Fora de qualquer raiz, o caminho inteiro e conferido."""
    requested, real = os.path.abspath(path), os.path.realpath(path)
    if guard.path_blocked(real):
        return True
    trust = [os.path.realpath(t) for t in trusted]
    roots = [os.path.realpath(b) for b in bases if b] + trust
    for p in (requested, real):
        base = max((b for b in roots if _under(p, b)), key=len, default="")
        if not base:
            if any(blocked_name(x) for x in re.split(r"[\\/]+", os.path.splitdrive(p)[1]) if x):
                return True
            continue
        if any(blocked_name(x) for x in _parts(p, base)):
            return True
        if not any(_norm(base) == _norm(t) for t in trust) and any(
                x.lower() in CREDENTIAL_DIRS for x in re.split(r"[\\/]+", base)):
            return True
    return False


def entry_hidden(root_real, full, name, guard=None):
    """Item de uma listagem de projeto (`full` dentro de `root_real`, ja real). So resolve o destino de links."""
    if blocked_name(name):
        return True
    real = full
    if _access._is_link(full):
        real = os.path.realpath(full)
        if not _under(real, root_real) or any(blocked_name(x) for x in _parts(real, root_real)):
            return True
    return bool(guard and guard.path_blocked(real))


# ───────────────────────────── raizes ─────────────────────────────
def root_id(path):
    return hashlib.sha1(os.path.normcase(os.path.realpath(path)).encode("utf-8", "surrogatepass")).hexdigest()[:12]


def _system_dirs():
    out = [os.environ.get(k) for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    if os.name != "nt":
        out += ["/etc", "/usr", "/bin", "/sbin", "/System", "/Library", "/proc", "/sys", "/dev"]
    return [d for d in out if d]


def root_problem(path, guard):
    """'' se `path` pode ser uma raiz; senao o motivo (mensagem para o usuario)."""
    if not isinstance(path, str) or not path.strip() or "\x00" in path:
        return "Informe o caminho de uma pasta."
    if path.startswith(("\\\\", "//")):
        return "Pastas de rede (UNC) e dispositivos não são permitidos."
    if not os.path.isabs(path):
        return "Use o caminho completo da pasta."
    if not os.path.isdir(path):
        return "A pasta não existe."
    if _access._is_link(path):
        return "A pasta é um link/junção; escolha a pasta real."
    real = os.path.realpath(path)
    if real.startswith(("\\\\", "//")):
        return "Pastas de rede (UNC) não são permitidas."
    if os.path.dirname(real) == real:
        return "Não é permitido autorizar a raiz de um disco."
    home = os.path.realpath(os.path.expanduser("~"))
    if within(home, real):
        return "Não é permitido autorizar a pasta pessoal inteira (nem acima dela); escolha uma subpasta."
    if any(within(real, d) for d in _system_dirs()):
        return "Pastas do sistema não podem ser autorizadas."
    if any(seg.lower() in CREDENTIAL_DIRS for seg in re.split(r"[\\/]+", real)):
        return "Esta pasta guarda credenciais e não pode ser autorizada."
    if guard.path_blocked(real) or any(within(p, real) for p in guard.protected):
        return "Esta pasta contém ou fica dentro dos dados internos do Órbita."
    return ""


class RootStore:
    """Raizes adicionadas/removidas SO para o modo Arquivos (nao mexe nas pastas de projeto do Orbita)."""

    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        return {k: [p for p in (d.get(k) or []) if isinstance(p, str)] for k in ("added", "removed")}

    def _save(self, d):
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    def add(self, path, guard):
        why = root_problem(path, guard)
        if why:
            raise Denied(why, 400)
        real = os.path.realpath(path)
        rid = root_id(real)
        with self._lock:
            d = self.load()
            d["removed"] = [p for p in d["removed"] if root_id(p) != rid]
            if not any(root_id(p) == rid for p in d["added"]):
                d["added"].append(real)
            self._save(d)
        return rid

    def remove(self, path):
        """So tira da lista; nada e apagado no disco."""
        rid = root_id(path)
        with self._lock:
            d = self.load()
            d["added"] = [p for p in d["added"] if root_id(p) != rid]
            if not any(root_id(p) == rid for p in d["removed"]):
                d["removed"].append(os.path.realpath(path))
            self._save(d)


def build_roots(project_paths, store, guard):
    """[{id, path, name, origin}] — projetos conhecidos + adicionadas, sem as removidas e sem as proibidas."""
    data = store.load()
    removed = {root_id(p) for p in data["removed"]}
    out, seen = [], set()
    for origin, paths in (("adicionada", data["added"]), ("projeto", project_paths)):
        for p in paths:
            if not p or root_problem(p, guard):
                continue
            real = os.path.realpath(p)
            rid = root_id(real)
            if rid in seen or rid in removed:
                continue
            seen.add(rid)
            out.append({"id": rid, "path": real, "name": os.path.basename(real.rstrip("\\/")) or real, "origin": origin})
    out.sort(key=lambda r: r["name"].lower())
    return out


# ───────────────────────────── caminhos ─────────────────────────────
def resolve(root, rel, guard):
    """Caminho real de `rel` (relativo) dentro de `root`. Levanta Denied."""
    rel = str(rel or "").replace("\\", "/")
    if "\x00" in rel:
        raise Denied("caminho inválido", 400)
    if rel.startswith("/") or os.path.splitdrive(rel)[0]:
        raise Denied("use um caminho relativo à raiz", 400)
    root_real = os.path.realpath(root)
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if not parts:
        return root_real
    try:
        cur = _access.resolve_in_root(root_real, "/".join(parts), must_exist=False)
        real = os.path.realpath(cur)
    except _access.AccessDenied as e:
        raise Denied(e.message, 403)
    except (OSError, ValueError):
        raise Denied("caminho inválido", 400)
    if not within(real, root_real):
        raise Denied("fora da pasta permitida", 403)
    # confere o caminho pedido E o real (nomes curtos 8.3 tipo ENV~1 viram o nome longo no realpath)
    real_parts = [p for p in os.path.relpath(real, root_real).replace("\\", "/").split("/") if p != "."]
    if any(blocked_name(p) for p in parts + real_parts) or guard.path_blocked(real):
        raise Denied("arquivo não encontrado", 404)      # nao confirma que o segredo existe
    if not os.path.exists(real):
        raise Denied("arquivo não encontrado", 404)
    return real


def resolve_file(root, rel, guard):
    real = resolve(root, rel, guard)
    try:
        st = os.stat(real)
    except OSError:
        raise Denied("arquivo não encontrado", 404)
    if not stat.S_ISREG(st.st_mode):
        raise Denied("arquivo não encontrado", 404)
    return real, st


# ───────────────────────────── listagem, busca, recentes ─────────────────────────────
def type_match(name, kind_filter):
    if kind_filter == "images":
        return pf.ext_of(name) in IMAGE_EXTS
    if kind_filter == "docs":
        return pf.kind_of(name) in _DOC_KINDS
    return True


def _is_link_entry(e):
    """Link simbolico ou juncao. (Arquivos "na nuvem" do OneDrive tambem sao reparse points e NAO contam.)"""
    try:
        if e.is_symlink():
            return True
        if os.name == "nt":
            return getattr(e.stat(follow_symlinks=False), "st_reparse_tag", 0) == 0xA0000003
        return False
    except OSError:
        return True


def _isdir(e):
    try:
        return e.is_dir(follow_symlinks=False)
    except OSError:
        return False


def _item(rid, rel, name, is_dir, st):
    out = {"root": rid, "rel": rel, "name": name, "dir": is_dir, "mtime": st.st_mtime}
    if not is_dir:
        out["size"] = st.st_size
        out["kind"] = pf.kind_of(name)
        out["image"] = pf.ext_of(name) in IMAGE_EXTS
    return out


def list_dir(root, rel, kind_filter, guard):
    base = resolve(root, rel, guard)
    if not os.path.isdir(base):
        raise Denied("pasta não encontrada", 404)
    root_real = os.path.realpath(root)
    rid = root_id(root_real)
    prefix = os.path.relpath(base, root_real).replace("\\", "/")
    prefix = "" if prefix == "." else prefix + "/"
    try:
        with os.scandir(base) as it:
            entries = sorted(it, key=lambda e: (not _isdir(e), e.name.lower()))
    except OSError:
        raise Denied("não foi possível listar a pasta", 403)
    items, truncated = [], False
    for e in entries:
        is_dir = _isdir(e)
        if _is_link_entry(e) or blocked_name(e.name) or guard.path_blocked(e.path):
            continue
        if is_dir:
            if pf.is_hidden_entry(e.name, True) and e.name.lower() in SKIP_WALK:
                continue
        elif not type_match(e.name, kind_filter) or e.name.lower() in pf.HIDDEN_FILES:
            continue
        try:
            st = e.stat(follow_symlinks=False)
        except OSError:
            continue
        if not is_dir and not stat.S_ISREG(st.st_mode):
            continue
        if len(items) >= LIST_LIMIT:
            truncated = True
            break
        items.append(_item(rid, prefix + e.name, e.name, is_dir, st))
    return {"dir": prefix.rstrip("/"), "items": items, "partial": truncated}


def walk(starts, guard, *, max_depth=None, max_visit=None, max_seconds=None, info=None):
    """Percorre em largura (justo entre as raizes). `starts`: [(root_id, root_real, pasta_inicial)].
    Gera (root_id, rel, DirEntry, is_dir). Sem seguir links. `info` recebe visited/limits."""
    max_depth = MAX_DEPTH if max_depth is None else max_depth
    max_visit = MAX_VISIT if max_visit is None else max_visit
    max_seconds = MAX_SECONDS if max_seconds is None else max_seconds
    info = info if info is not None else {}
    info.update(visited=0, limits=[])

    def limit(name):
        if name not in info["limits"]:
            info["limits"].append(name)

    deadline = time.monotonic() + max_seconds
    queue, seen = deque(), set()
    for rid, root_real, base in starts:
        prefix = os.path.relpath(base, root_real).replace("\\", "/")
        queue.append((rid, base, "" if prefix == "." else prefix + "/", 0))
    while queue:
        rid, folder, prefix, depth = queue.popleft()
        key = os.path.normcase(folder)
        if key in seen:
            continue
        seen.add(key)
        if time.monotonic() > deadline:
            limit("tempo")
            return
        try:
            it = os.scandir(folder)
        except OSError:
            continue
        with it:
            for e in it:
                info["visited"] += 1
                if info["visited"] > max_visit:
                    limit("quantidade")
                    return
                if not info["visited"] % 500 and time.monotonic() > deadline:
                    limit("tempo")
                    return
                is_dir = _isdir(e)
                if _is_link_entry(e) or blocked_name(e.name):
                    continue
                if is_dir:
                    if e.name.lower() in SKIP_WALK or guard.path_blocked(e.path):
                        continue
                    if depth + 1 > max_depth:
                        limit("profundidade")
                    else:
                        queue.append((rid, e.path, prefix + e.name + "/", depth + 1))
                elif guard.data_top and guard.path_blocked(e.path):
                    continue
                yield rid, prefix + e.name, e, is_dir


def _starts(roots, base=None):
    if base is not None:
        return [(roots[0]["id"], roots[0]["path"], base)]
    return [(r["id"], r["path"], r["path"]) for r in sorted(roots, key=lambda r: len(r["path"]))]


def search(roots, query, kind_filter, guard, base=None, limit=MAX_RESULTS, **limits):
    """Busca por nome (sem acento/caixa). `base`: pasta atual (ja resolvida) da unica raiz em `roots`."""
    q = pf._fold(query).strip()
    info, out = {}, []
    if q and roots:
        for rid, rel, e, is_dir in walk(_starts(roots, base), guard, info=info, **limits):
            if q not in pf._fold(e.name):
                continue
            if is_dir and kind_filter != "all":
                continue
            if not is_dir and not type_match(e.name, kind_filter):
                continue
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if len(out) >= limit:
                info["limits"].append("resultados")
                break
            out.append(_item(rid, rel, e.name, is_dir, st))
    out.sort(key=lambda i: (not i["dir"], -i["mtime"]))
    return {"items": out, "partial": bool(info.get("limits")), "limits": info.get("limits", []), "visited": info.get("visited", 0)}


def recent(roots, kind_filter, guard, limit=100, **limits):
    """Arquivos modificados mais recentemente nas raizes, do mais novo para o mais antigo."""
    limit = max(1, min(int(limit), MAX_RECENT))
    info, heap, n = {}, [], 0
    if roots:
        for rid, rel, e, is_dir in walk(_starts(roots), guard, info=info, **limits):
            if is_dir or not type_match(e.name, kind_filter) or e.name.lower() in pf.HIDDEN_FILES:
                continue
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if not stat.S_ISREG(st.st_mode) or (len(heap) >= limit and st.st_mtime <= heap[0][0]):
                continue
            n += 1
            entry = (st.st_mtime, n, rid, rel, e.name, st)
            if len(heap) < limit:
                heapq.heappush(heap, entry)
            else:
                heapq.heapreplace(heap, entry)
    items = [_item(rid, rel, name, False, st) for _m, _n, rid, rel, name, st in sorted(heap, reverse=True)]
    return {"items": items, "partial": bool(info.get("limits")), "limits": info.get("limits", []), "visited": info.get("visited", 0)}


# ───────────────────────────── miniaturas ─────────────────────────────
_prune_lock = threading.Lock()
_writes = [0]


def thumbnail(real, st, cache_dir):
    """Caminho do .webp em cache (na pasta de dados do Orbita). SVG nao e rasterizado (servido com sandbox)."""
    ext = pf.ext_of(real)
    if ext not in IMAGE_EXTS or ext == "svg":
        raise Denied("sem miniatura para este tipo", 415)
    if st.st_size > THUMB_MAX_SOURCE:
        raise Denied("imagem grande demais para miniatura", 413)
    key = hashlib.sha1(f"{os.path.normcase(real)}|{st.st_mtime_ns}|{st.st_size}".encode("utf-8", "surrogatepass")).hexdigest()
    out = os.path.join(cache_dir, key + ".webp")
    if os.path.isfile(out):
        return out
    from PIL import Image, ImageOps
    tmp = f"{out}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        os.makedirs(cache_dir, exist_ok=True)
        # formats=: nao deixa a extensao enganar (um .png que e EPS chamaria o Ghostscript)
        with Image.open(real, formats=("PNG", "JPEG", "GIF", "WEBP")) as im:
            if im.width * im.height > THUMB_MAX_PIXELS:
                raise Denied("imagem grande demais para miniatura", 413)
            im.draft("RGB", (THUMB_PX, THUMB_PX))
            im = ImageOps.exif_transpose(im)
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA")
            im.thumbnail((THUMB_PX, THUMB_PX))
            im.save(tmp, "WEBP", quality=78)
        os.replace(tmp, out)
    except Denied:
        raise
    except Exception:
        raise Denied("não foi possível gerar a miniatura", 415)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    _prune(cache_dir)
    return out


def _prune(cache_dir, every=200):
    with _prune_lock:
        _writes[0] += 1
        if _writes[0] % every:
            return
        try:
            with os.scandir(cache_dir) as it:
                files = sorted((e.stat().st_mtime, e.path) for e in it if e.name.endswith(".webp"))
            for _m, p in files[:max(0, len(files) - THUMB_CACHE_MAX)]:
                os.remove(p)
        except OSError:
            pass
