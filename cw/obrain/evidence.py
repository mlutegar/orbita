"""P10.1.15.2 — Central de Evidências (prints) do Brain: armazenamento privado, índice, autorizações e consulta.

Princípios:
* Imagens ficam em DATA_DIR/orbita_brain/evidence/<hash-do-projeto>/ (privado; nunca dentro da base/Git). O índice `index.json` é a fonte de
  verdade (escrita atômica); o `EVIDENCIAS.md` da base é só uma visão legível derivada (metadados, sem imagens, caminhos relativos).
* Autorização de captura por agente: DESLIGADA por padrão, com escopo (projeto | prompt | execução), revogável. Autorizar NÃO é capturar:
  o registro só acontece quando o agente envia a imagem com o token da autorização. O token só é exibido uma vez; guardamos só o hash.
* Imagens são DADO não confiável: validadas por assinatura, reencodadas pelo Pillow (descarta EXIF/polyglot), SVG recusado, nunca executadas.
* Módulo sem dependência de claude_web.py. Operações bloqueantes: o serviço chama via asyncio.to_thread.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import threading
import time
import uuid

from . import attachments as A

MAX_BYTES = 10 * 1024 * 1024              # por imagem (entrada)
MAX_PROJECT_ITEMS = 500
MAX_PROJECT_BYTES = 500 * 1024 * 1024
MAX_DESC = 500
ALLOWED_EXT = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}
SCOPES = ("project", "prompt", "run")
ID_RE = re.compile(r"^ev_[0-9a-f]{16}$")
GRANT_RE = re.compile(r"^gr_[0-9a-f]{12}$")
TOKEN_PREFIX = "orb_evd_"
_LOCKS: dict[str, threading.RLock] = {}
_SECRET = re.compile(
    r"(sk-[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{12,}|orb_(?:agt|evd)_[A-Za-z0-9_\-]{10,}|eyJ[A-Za-z0-9_\-]{15,}\.[A-Za-z0-9_\-]{10,}"
    r"|(?:senha|password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{6,}|-----BEGIN [A-Z ]*PRIVATE KEY|[A-Za-z0-9+/]{40,}={0,2})", re.I)


class EvidenceError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _hash_token(tok: str) -> str:
    return hashlib.sha256(tok.encode("utf-8")).hexdigest()


def clean_text(s, limit=MAX_DESC, field="texto") -> str:
    """Texto livre (descrição/finalidade): sem controle, limitado e SEM segredos aparentes (recusa em vez de gravar)."""
    t = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", str(s or "")).strip()[:limit]
    if _SECRET.search(t):
        raise EvidenceError("secret_in_text", f"O {field} parece conter um segredo (senha, token ou chave). Remova antes de registrar.", 422)
    return t


class EvidenceStore:
    def __init__(self, root: str):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)

    # ── caminhos ─────────────────────────────────────────────────────────────
    def _pdir(self, project_key: str) -> str:
        return os.path.join(self.root, A.project_dirname(project_key))

    def _lock(self, project_key):
        return _LOCKS.setdefault(self._pdir(project_key), threading.RLock())

    def rel(self, item) -> str:
        """Caminho RELATIVO ao armazenamento privado do projeto (é o que o índice legível mostra)."""
        return f"files/{item['id']}.{item['ext']}"

    def file_path(self, project_key: str, item) -> str:
        if not ID_RE.match(item["id"]) or item["ext"] not in ALLOWED_EXT:
            raise EvidenceError("bad_path", "Registro inválido.", 400)
        try:
            return A.abs_path(self._pdir(project_key), self.rel(item))
        except A.AttachError as e:
            raise EvidenceError(e.code, e.message, 400)

    def thumb_path(self, project_key: str, item) -> str:
        try:
            return A.abs_path(self._pdir(project_key), f"thumbs/{item['id']}.jpg")
        except A.AttachError as e:
            raise EvidenceError(e.code, e.message, 400)

    # ── índice (atômico) ─────────────────────────────────────────────────────
    def load(self, project_key: str) -> dict:
        p = os.path.join(self._pdir(project_key), "index.json")
        try:
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                d.setdefault("grants", []); d.setdefault("items", []); d.setdefault("prefs", {"prints": None})
                return d
        except (OSError, ValueError):
            pass
        return {"v": 1, "grants": [], "items": [], "prefs": {"prints": None}}

    def _save(self, project_key: str, d: dict):
        pd = self._pdir(project_key)
        os.makedirs(pd, exist_ok=True)
        d["project_key"] = project_key
        p, tmp = os.path.join(pd, "index.json"), os.path.join(pd, f"index.json.{uuid.uuid4().hex[:6]}.part")
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
            f.flush(); os.fsync(f.fileno())
        os.replace(tmp, p)

    # ── autorizações ─────────────────────────────────────────────────────────
    @staticmethod
    def grant_state(g, now=None) -> str:
        return "revogada" if g.get("revoked_at") else "ativa"

    def grant_pub(self, g) -> dict:
        return {k: g.get(k) for k in ("id", "scope", "prompt_code", "run_id", "label", "created_at", "revoked_at", "uses", "last_used_at")} | {"state": self.grant_state(g)}

    def create_grant(self, project_key, scope, *, prompt_code="", run_id="", label="") -> tuple[dict, str]:
        if scope not in SCOPES:
            raise EvidenceError("bad_scope", "Escopo inválido (project, prompt ou run).")
        if scope == "prompt" and not prompt_code:
            raise EvidenceError("bad_scope", "Informe o prompt.")
        if scope == "run" and not run_id:
            raise EvidenceError("bad_scope", "Informe a execução.")
        tok = TOKEN_PREFIX + secrets.token_urlsafe(24)
        with self._lock(project_key):
            d = self.load(project_key)
            if len([g for g in d["grants"] if not g.get("revoked_at")]) >= 20:
                raise EvidenceError("too_many", "Muitas autorizações ativas; revogue alguma.", 409)
            g = {"id": "gr_" + uuid.uuid4().hex[:12], "scope": scope, "prompt_code": prompt_code if scope != "project" else "",
                 "run_id": run_id if scope == "run" else "", "label": clean_text(label, 80, "rótulo"), "created_at": time.time(),
                 "revoked_at": None, "token_hash": _hash_token(tok), "uses": 0, "last_used_at": None}
            d["grants"].append(g)
            self._save(project_key, d)
        return self.grant_pub(g), tok

    def revoke_grant(self, project_key, gid, *, purge=False) -> dict:
        with self._lock(project_key):
            d = self.load(project_key)
            g = next((x for x in d["grants"] if x["id"] == gid), None)
            if not g:
                raise EvidenceError("not_found", "Autorização inexistente.", 404)
            if not g.get("revoked_at"):
                g["revoked_at"] = time.time()
                g["token_hash"] = ""                      # o token deixa de valer na hora
            removed = 0
            for it in list(d["items"]):
                if it.get("grant_id") == gid:
                    if purge:
                        self._rm_files(project_key, it); d["items"].remove(it); removed += 1
                    else:
                        it["brain_access"] = False        # o Brain deixa de consultar o que veio de uma autorização revogada
            self._save(project_key, d)
        return {"grant": self.grant_pub(g), "removed": removed}

    def find_grant_by_token(self, token: str):
        """(project_key, grant) para o token apresentado (comparação em tempo constante). Procura só entre projetos com índice."""
        if not isinstance(token, str) or not token.startswith(TOKEN_PREFIX) or len(token) > 120:
            return None
        h = _hash_token(token)
        try:
            names = os.listdir(self.root)
        except OSError:
            return None
        for n in names:
            if not n.startswith("p_"):
                continue
            try:
                with open(os.path.join(self.root, n, "index.json"), "r", encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                continue
            for g in d.get("grants", []):
                if g.get("token_hash") and not g.get("revoked_at") and secrets.compare_digest(g["token_hash"], h) and d.get("project_key"):
                    return d["project_key"], g
        return None

    # ── itens ────────────────────────────────────────────────────────────────
    def _rm_files(self, project_key, it):
        for p in (self.file_path(project_key, it), self.thumb_path(project_key, it)):
            try:
                os.remove(p)
            except OSError:
                pass

    def pub(self, it) -> dict:
        o = {k: it.get(k) for k in ("id", "name", "ext", "mime", "bytes", "width", "height", "description", "purpose", "source", "prompt_code",
                                    "run_id", "grant_id", "created_at", "synthetic", "brain_access", "sha256")}
        o["path"] = self.rel(it)
        return o

    def add(self, project_key, src_path, name, *, description="", purpose="", source="manual", prompt_code="", run_id="", grant_id="",
            synthetic=True, brain_access=False) -> dict:
        """Valida (assinatura real), reencoda (sem metadados) e grava com escrita atômica. `src_path` é um arquivo temporário já recebido."""
        desc, purp = clean_text(description, MAX_DESC, "texto da descrição"), clean_text(purpose, 200, "texto da finalidade")
        nm = A.safe_name(name, "print")
        ext = A.ext_of(nm)
        if ext not in ALLOWED_EXT:
            raise EvidenceError("bad_format", "Formato não permitido. Use PNG, JPEG, WebP ou GIF (SVG e outros são recusados).", 415)
        size = os.path.getsize(src_path)
        if size > MAX_BYTES:
            raise EvidenceError("too_large", f"Imagem acima do limite ({MAX_BYTES // 1048576} MB).", 413)
        try:
            A.check_signature(src_path, ext, "image", size)
            info = A.image_probe(src_path)
        except A.AttachError as e:
            raise EvidenceError(e.code, e.message, e.status)
        except Exception:
            raise EvidenceError("bad_image", "Imagem corrompida ou inválida.", 422)
        out_ext = "jpg" if ext in ("jpg", "jpeg") else "png"
        eid = "ev_" + uuid.uuid4().hex[:16]
        with self._lock(project_key):
            d = self.load(project_key)
            if len(d["items"]) >= MAX_PROJECT_ITEMS:
                raise EvidenceError("quota_items", "Limite de evidências do projeto atingido.", 409)
            if sum(i.get("bytes", 0) for i in d["items"]) + size > MAX_PROJECT_BYTES:
                raise EvidenceError("quota_bytes", "Cota de armazenamento de evidências do projeto atingida.", 409)
            it = {"id": eid, "name": nm, "ext": out_ext}
            dst = self.file_path(project_key, it)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = dst + ".part"
            try:
                from PIL import Image
                Image.MAX_IMAGE_PIXELS = 80_000_000
                with Image.open(src_path) as im:
                    im.seek(0)
                    if out_ext == "jpg":
                        im.convert("RGB").save(tmp, "JPEG", quality=92)
                    else:
                        (im.convert("RGBA") if im.mode in ("P", "LA", "PA", "RGBA") else im.convert("RGB")).save(tmp, "PNG")
                if os.path.getsize(tmp) > MAX_BYTES * 2:
                    raise EvidenceError("too_large", "Imagem resultante grande demais.", 413)
                os.replace(tmp, dst)
                A.make_thumb(dst, self.thumb_path(project_key, it))
            except EvidenceError:
                _rm(tmp); raise
            except Exception:
                _rm(tmp); _rm(dst)
                raise EvidenceError("bad_image", "Imagem corrompida ou inválida.", 422)
            it.update({"mime": ALLOWED_EXT[out_ext], "bytes": os.path.getsize(dst), "sha256": A.sha256_file(dst), "width": info["width"],
                       "height": info["height"], "description": desc, "purpose": purp, "source": source, "prompt_code": prompt_code,
                       "run_id": run_id, "grant_id": grant_id, "created_at": time.time(), "synthetic": bool(synthetic), "brain_access": bool(brain_access)})
            d["items"].append(it)
            if grant_id:
                for g in d["grants"]:
                    if g["id"] == grant_id:
                        g["uses"] = g.get("uses", 0) + 1; g["last_used_at"] = time.time()
            self._save(project_key, d)
        return it

    def get(self, project_key, eid):
        if not ID_RE.match(str(eid or "")):
            raise EvidenceError("bad_id", "Identificador inválido.", 400)
        it = next((i for i in self.load(project_key)["items"] if i["id"] == eid), None)
        if not it:
            raise EvidenceError("not_found", "Evidência inexistente neste projeto.", 404)
        return it

    def update(self, project_key, eid, f: dict) -> dict:
        with self._lock(project_key):
            d = self.load(project_key)
            it = next((i for i in d["items"] if i["id"] == eid), None)
            if not it:
                raise EvidenceError("not_found", "Evidência inexistente neste projeto.", 404)
            if "description" in f:
                it["description"] = clean_text(f["description"], MAX_DESC, "texto da descrição")
            if "purpose" in f:
                it["purpose"] = clean_text(f["purpose"], 200, "texto da finalidade")
            for k in ("prompt_code", "run_id"):
                if k in f:
                    it[k] = str(f[k] or "")[:60]
            for k in ("synthetic", "brain_access"):
                if k in f:
                    it[k] = bool(f[k])
            self._save(project_key, d)
        return it

    def delete(self, project_key, eid):
        with self._lock(project_key):
            d = self.load(project_key)
            it = next((i for i in d["items"] if i["id"] == eid), None)
            if not it:
                raise EvidenceError("not_found", "Evidência inexistente neste projeto.", 404)
            self._rm_files(project_key, it)
            d["items"].remove(it)
            self._save(project_key, d)

    def set_pref(self, project_key, value):
        if value not in (None, "yes", "no"):
            raise EvidenceError("bad_pref", "Valor inválido.")
        with self._lock(project_key):
            d = self.load(project_key)
            d["prefs"]["prints"] = value
            self._save(project_key, d)
        return d["prefs"]

    # ── leitura legível ──────────────────────────────────────────────────────
    def render_md(self, project_key, project_name="") -> str:
        d = self.load(project_key)
        gr = {g["id"]: g for g in d["grants"]}
        lines = [f"# Evidências — {project_name or 'projeto'}", "",
                 "> Índice gerado pelo Órbita. As imagens ficam no armazenamento PRIVADO do Órbita (não são versionadas); os caminhos abaixo são relativos a ele.",
                 "", "| ID | Arquivo | Descrição | Origem | Data | Prompt | Execução | Autorização |", "|---|---|---|---|---|---|---|---|"]

        def c(v):
            return " ".join(str(v or "—").replace("|", "/").split())[:160] or "—"
        for it in sorted(d["items"], key=lambda i: -i["created_at"]):
            g = gr.get(it.get("grant_id"))
            auth = "manual" if not g else ("revogada" if g.get("revoked_at") else "ativa")
            desc = c(it.get("description")) if it.get("brain_access") else "(restrita: não liberada ao Brain)"   # este arquivo está na base e o Brain pode lê-la
            lines.append(f"| {it['id']} | `{self.rel(it)}` | {desc} | {'agente' if it['source'] == 'agent' else 'importada'} | "
                         f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(it['created_at']))} | {c(it.get('prompt_code'))} | {c(it.get('run_id'))} | {auth} |")
        return "\n".join(lines) + "\n"

    def brain_chunks(self, project_key, query_tokens: set, *, max_items=6) -> list[dict]:
        """Metadados (NUNCA a imagem) das evidências liberadas ao Brain, mais relevantes à pergunta. Rotulados para o modelo não alegar que viu a imagem."""
        d = self.load(project_key)
        out = []
        for it in d["items"]:
            if not it.get("brain_access"):
                continue
            txt = f"{it.get('description','')} {it.get('purpose','')} {it['name']} {it.get('prompt_code','')}"
            toks = {w for w in re.findall(r"[a-z0-9_]{3,}", txt.lower())}
            s = len(query_tokens & toks) if query_tokens else 0
            out.append((s, it["created_at"], it))
        out.sort(key=lambda x: (-x[0], -x[1]))
        res = []
        for s, _, it in out[:max_items]:
            res.append(f"[ev:{it['id']}] EVIDÊNCIA (somente metadados; a imagem NÃO foi enviada ao modelo — não afirme ter visto o conteúdo): "
                       f"arquivo={it['name']}; descrição={it.get('description') or 'sem descrição'}; origem={'agente' if it['source']=='agent' else 'importada pelo usuário'}; "
                       f"prompt={it.get('prompt_code') or '—'}; execução={it.get('run_id') or '—'}; dados {'sintéticos' if it.get('synthetic') else 'NÃO declarados como sintéticos'}.")
        return res


def _rm(p):
    try:
        os.remove(p)
    except OSError:
        pass
