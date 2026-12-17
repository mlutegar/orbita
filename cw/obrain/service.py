"""Serviço do Órbita Brain: configuração de bases/associações, conversa, contexto, prompts, memória, backup.

Métodos síncronos de disco/SQLite rodam via asyncio.to_thread; só `send` e o Git são corrotinas.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import tempfile
import threading
import time
import uuid

from . import context as ctx
from . import engine as eng
from . import git as ogit
from . import kb, prompt_ids
from .store import GLOBAL_KEY, Store, StoreError

CONFIG_VERSION = 1
BACKUP_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}\.sqlite3$")
PROMPT_BLOCK = re.compile(r"```orbita-prompt[ \t]*\n(.*?)```", re.S)
MEMORY_BLOCK = re.compile(r"```orbita-memory[ \t]*\n(.*?)```", re.S)
ASSIGNABLE_KINDS = ("decision", "plan", "hypothesis", "pending", "result")


class ServiceError(Exception):
    def __init__(self, code, message, status=400, extra=None):
        super().__init__(message)
        self.code, self.message, self.status, self.extra = code, message, status, extra or {}


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except kb.KBError as e:
        raise ServiceError(e.code, e.message)
    except StoreError as e:
        raise ServiceError(e.code, e.message, 409 if e.code in ("conflict", "code_taken") else 400)


class BrainService:
    def __init__(self, data_dir: str, engines: eng.Registry, *, norm=lambda p: p, allow_local_clone=False):
        self.dir = os.path.join(data_dir, "orbita_brain")
        os.makedirs(self.dir, exist_ok=True)
        self.cfg_path = os.path.join(self.dir, "config.json")
        self.backup_dir = os.path.join(self.dir, "backups")
        self.attach_dir = os.path.join(self.dir, "attachments")
        self.store = Store(os.path.join(self.dir, "brain.sqlite3"))
        self.engines = eng.Registry() if engines is None else engines
        self.norm = norm
        self.allow_local_clone = allow_local_clone
        self._cfg_lock = threading.Lock()
        self._sem = asyncio.Semaphore(2)

    # ── configuração ────────────────────────────────────────────────────────
    def load_cfg(self) -> dict:
        try:
            with open(self.cfg_path, "r", encoding="utf-8") as f:
                c = json.load(f)
        except (OSError, ValueError):
            c = {}
        c.setdefault("version", CONFIG_VERSION)
        c.setdefault("bases", [])
        c.setdefault("global_base_id", "")
        c.setdefault("associations", {})
        c.setdefault("engines_allowed", ["claude"])
        c.setdefault("default_engine", "claude")
        return c

    def _save_cfg(self, c):
        fd, tmp = tempfile.mkstemp(prefix=".cfg-", dir=self.dir)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.cfg_path)
        try:
            os.chmod(self.cfg_path, 0o600)
        except OSError:
            pass

    def _mutate(self, fn):
        with self._cfg_lock:
            c = self.load_cfg()
            r = fn(c)
            self._save_cfg(c)
            return r

    def base(self, cfg, base_id) -> dict:
        for b in cfg["bases"]:
            if b["id"] == base_id:
                return b
        raise ServiceError("no_base", "Base de conhecimento não encontrada.", 404)

    def _check_base_path(self, path):
        if not isinstance(path, str) or not os.path.isabs(path):
            raise ServiceError("bad_path", "Use um caminho absoluto de pasta.")
        real = os.path.realpath(path)
        own = os.path.realpath(self.dir)
        if real == own or real.startswith(own + os.sep):
            raise ServiceError("bad_path", "A base não pode ficar dentro da pasta de dados do Órbita Brain.")
        if os.path.dirname(real) == real:
            raise ServiceError("bad_path", "Escolha uma pasta, não a raiz do disco.")
        return real

    def add_base(self, path, name="", scope="personal", init=False) -> dict:
        real = self._check_base_path(path)
        if scope not in kb.SCOPES:
            raise ServiceError("bad_scope", "Escopo inválido.")
        result = {}
        if init:
            if os.path.exists(real) and not os.path.isdir(real):
                raise ServiceError("bad_path", "O caminho existe e não é uma pasta.")
            result = _wrap(kb.init_kb, real, name or os.path.basename(real) or "Base", scope)
        elif not os.path.isdir(real):
            raise ServiceError("no_dir", "A pasta não existe.")
        elif not kb.is_kb(real):
            raise ServiceError("not_kb", "A pasta não tem um registry.json válido. Use 'Inicializar' para criar a estrutura "
                               "(arquivos existentes não são sobrescritos).", 400, {"can_init": True})
        reg = _wrap(kb.load_registry, real)

        def go(c):
            for b in c["bases"]:
                if os.path.normcase(b["path"]) == os.path.normcase(real):
                    raise ServiceError("dup", "Esta pasta já está cadastrada.", 409)
            bid = kb.slugify(name or reg["name"], "base")
            ids = {b["id"] for b in c["bases"]}
            base_id, n = bid, 1
            while base_id in ids:
                n += 1
                base_id = f"{bid}-{n}"
            b = {"id": base_id, "name": (name or reg["name"])[:60], "path": real, "scope": reg.get("scope", scope)}
            c["bases"].append(b)
            if not c["global_base_id"]:
                c["global_base_id"] = base_id
            return b
        b = self._mutate(go)
        return {"base": b, **result}

    def remove_base(self, base_id):
        def go(c):
            self.base(c, base_id)
            c["bases"] = [b for b in c["bases"] if b["id"] != base_id]
            c["associations"] = {k: v for k, v in c["associations"].items() if v.get("base_id") != base_id}
            if c["global_base_id"] == base_id:
                c["global_base_id"] = c["bases"][0]["id"] if c["bases"] else ""
        self._mutate(go)          # só remove o cadastro: nunca apaga arquivos da base

    def set_global_base(self, base_id):
        def go(c):
            if base_id:
                self.base(c, base_id)
            c["global_base_id"] = base_id
        self._mutate(go)

    def set_engines(self, allowed, default):
        known = {e["id"] for e in self.engines.describe([])}
        allowed = [a for a in allowed if a in known]
        if not allowed or default not in allowed:
            raise ServiceError("bad_engine", "Selecione ao menos um motor e um padrão entre os permitidos.")

        def go(c):
            c["engines_allowed"], c["default_engine"] = allowed, default
        self._mutate(go)

    def associate(self, project_path, base_id, project_id, *, use_global=True, create=True, title=""):
        npath = self.norm(project_path)

        def go(c):
            b = self.base(c, base_id)
            reg = _wrap(kb.load_registry, b["path"])
            made = {}
            if not any(p["id"] == project_id for p in reg["projects"]):
                if not create:
                    raise ServiceError("unknown_project", "O projeto não existe nesta base.")
                made = _wrap(kb.add_project, b["path"], project_id, title or project_id)
            for k, a in c["associations"].items():
                if k != npath and a["base_id"] == base_id and a["project_id"] == project_id:
                    raise ServiceError("dup_project", "Outro projeto do Órbita já usa este identificador nesta base.", 409)
            c["associations"][npath] = {"base_id": base_id, "project_id": project_id, "use_global": bool(use_global),
                                        "title": (title or "")[:60]}
            return made
        return self._mutate(go)

    def dissociate(self, project_path):
        self._mutate(lambda c: c["associations"].pop(self.norm(project_path), None))

    def _resolve_kb(self, cfg, project_key):
        """(roots_info) para uma conversa: projeto -> sua base/projeto + globais autorizados."""
        if project_key == GLOBAL_KEY:
            if not cfg["global_base_id"]:
                return None
            b = self.base(cfg, cfg["global_base_id"])
            return {"project": None, "globals": [b]}
        a = cfg["associations"].get(project_key)
        if not a:
            return None
        b = self.base(cfg, a["base_id"])
        gl = []
        if a.get("use_global", True):
            gl.append(b)
            if cfg["global_base_id"] and cfg["global_base_id"] != b["id"]:
                gl.append(self.base(cfg, cfg["global_base_id"]))
        return {"project": (b, a["project_id"]), "globals": gl}

    # ── conversa ────────────────────────────────────────────────────────────
    def open_conversation(self, project_key, project_name="") -> dict:
        cfg = self.load_cfg()
        eid = cfg["default_engine"]
        title = "Órbita Brain (global)" if project_key == GLOBAL_KEY else f"{project_name or 'Projeto'} Brain"
        cv = self.store.get_or_create_conversation(project_key, title, eid)
        return {"conversation": cv, "messages": self.store.messages(cv["id"], limit=200),
                "linked": bool(self._resolve_kb(cfg, project_key))}

    def _retrieve(self, project_key, query):
        cfg = self.load_cfg()
        res = self._resolve_kb(cfg, project_key)
        chunks = []
        if res:
            seen = set()
            if res["project"]:
                b, pid = res["project"]
                reg = kb.load_registry(b["path"])
                chunks += ctx.retrieve_kb(b["path"], reg, pid, False, query, base_id=b["id"], max_chars=4500, max_chunks=6)
            for b in res["globals"]:
                if b["id"] in seen:
                    continue
                seen.add(b["id"])
                reg = kb.load_registry(b["path"])
                chunks += ctx.retrieve_kb(b["path"], reg, None, True, query, base_id=b["id"], max_chars=2500, max_chunks=4)
        mem = ctx.select_memory(self.store.list_memory(project_key), query)
        return mem, chunks

    def preview_context(self, project_key, query):
        mem, chunks = self._retrieve(project_key, query)
        return {"memory": mem, "kb": [{k: v for k, v in c.items() if k != "text"} | {"chars": len(c["text"])} for c in chunks]}

    async def send(self, conv_id, text, *, engine_id=None, retry_message_id=None) -> dict:
        cv = await asyncio.to_thread(self.store.get_conversation, conv_id)
        if not cv:
            raise ServiceError("no_conv", "Conversa inexistente.", 404)
        cfg = self.load_cfg()
        eid = engine_id or cv.get("engine") or cfg["default_engine"]
        if eid not in cfg["engines_allowed"]:
            raise ServiceError("engine_not_allowed", "Motor não autorizado nas configurações do Órbita Brain.", 403)
        e = self.engines.get(eid)
        if e is None:
            raise ServiceError("no_engine", "Motor desconhecido.", 400)
        if retry_message_id:
            um = await asyncio.to_thread(self.store.get_message, retry_message_id)
            if not um or um["conv_id"] != conv_id or um["role"] != "user":
                raise ServiceError("bad_retry", "Mensagem inválida para reenvio.")
            text = um["content"]
        else:
            um = await asyncio.to_thread(_wrap, self.store.add_message, conv_id, "user", text)   # persiste ANTES do motor
        if eid != cv.get("engine"):
            await asyncio.to_thread(self.store.set_conversation_engine, conv_id, eid)
        history = await asyncio.to_thread(self.store.messages, conv_id, limit=40)
        history = [m for m in history if m["seq"] < um["seq"]]
        mem, chunks = await asyncio.to_thread(self._retrieve, cv["project_key"], text)
        prompt, sources = ctx.assemble(text, ctx.recent_messages(history), mem, chunks)
        async with self._sem:
            r = await e.complete(ctx.SYSTEM, prompt, timeout=150)
        if not r.ok:
            note = await asyncio.to_thread(self.store.add_message, conv_id, "system",
                                           f"Motor '{e.label}' indisponível ({r.code or 'erro'}): {(r.message or 'sem detalhes').rstrip('. ')}. "
                                           "A conversa e o conhecimento foram preservados; tente de novo ou escolha outro motor autorizado.",
                                           engine=eid, status="error")
            return {"ok": False, "code": r.code or "engine_error", "error": r.message, "retryable": r.retryable,
                    "user_message": um, "notice": note, "engine": eid}
        am = await asyncio.to_thread(self.store.add_message, conv_id, "assistant", r.text, engine=eid, model=r.model, sources=sources)
        proposals = await asyncio.to_thread(self._ingest_proposals, cv["project_key"], am)
        return {"ok": True, "user_message": um, "assistant_message": am, "engine": eid,
                "prompt_drafts": extract_prompt_drafts(r.text), "memory_proposals": proposals}

    def _ingest_proposals(self, project_key, msg) -> list[dict]:
        """Propostas de memória do modelo entram como 'proposed' e NUNCA como fato."""
        out = []
        for m in MEMORY_BLOCK.finditer(msg["content"]):
            try:
                items = json.loads(m.group(1))
            except ValueError:
                continue
            if not isinstance(items, list):
                continue
            for it in items[:10]:
                if not isinstance(it, dict) or not isinstance(it.get("text"), str):
                    continue
                kind = it.get("kind") if it.get("kind") in ASSIGNABLE_KINDS else "hypothesis"
                try:
                    out.append(self.store.add_memory(project_key, kind, it["text"], status="proposed", source_msg=msg["id"]))
                except StoreError:
                    pass
        return out

    # ── prompts ─────────────────────────────────────────────────────────────
    def _kb_prompt_codes(self, project_key) -> list[str]:
        cfg = self.load_cfg()
        res = self._resolve_kb(cfg, project_key)
        if not res or not res["project"]:
            return []
        b, pid = res["project"]
        try:
            reg = kb.load_registry(b["path"])
            docs = kb.list_docs(b["path"], kb.project_dir(reg, pid) + "/prompts")
        except kb.KBError:
            return []
        return [os.path.splitext(os.path.basename(d["rel"]))[0] for d in docs if prompt_ids.parse(os.path.splitext(os.path.basename(d["rel"]))[0])]

    def create_prompt(self, project_key, objective, body, *, code=None, parent=None, **kw):
        """Numeração por projeto considera também os arquivos da base (colaboradores em outras máquinas)."""
        taken = set(self._kb_prompt_codes(project_key))
        for _ in range(50):
            use = code
            if not use:
                use = prompt_ids.next_code(taken | {p["code"] for p in self.store.list_prompts(project_key)}, parent)
            if use in taken and code:
                raise ServiceError("code_taken", f"{use} já existe na base de conhecimento (outro colaborador?).", 409)
            try:
                return _wrap(self.store.create_prompt, project_key, objective, body, code=use, **kw)
            except ServiceError as e:
                if e.code == "code_taken" and not code:
                    taken.add(use)
                    continue
                raise
        raise ServiceError("code_taken", "Não foi possível reservar um código.", 409)

    @staticmethod
    def _prompt_file(p) -> str:
        return (f"<!-- orbita-prompt code={p['code']} sha256={p['sha']} -->\n# {p['code']} — {p['objective']}\n\n"
                f"Status: {p['status']}\n\n{p['body']}\n")

    def publish_prompt(self, project_key, code, *, overwrite=False) -> dict:
        """Grava o prompt em projects/<id>/prompts/<code>.md. Nunca sobrescreve arquivo de outra origem."""
        p = self.store.get_prompt(project_key, code)
        if not p:
            raise ServiceError("not_found", "Prompt inexistente.", 404)
        res = self._resolve_kb(self.load_cfg(), project_key)
        if not res or not res["project"]:
            raise ServiceError("not_linked", "Associe o projeto a uma base de conhecimento primeiro.")
        b, pid = res["project"]
        reg = kb.load_registry(b["path"])
        rel = f"{kb.project_dir(reg, pid)}/prompts/{code}.md"
        fp = kb.safe_join(b["path"], rel)
        if os.path.exists(fp):
            existing = kb.read_doc(b["path"], rel)
            m = re.search(r"sha256=([0-9a-f]{64})", existing.split("\n", 1)[0])
            if (not m or m.group(1) != p["sha"]) and not overwrite:
                raise ServiceError("conflict", f"{code} já existe na base com conteúdo diferente (outro colaborador?). "
                                   "Renumere o prompt ou resolva o conflito na base.", 409,
                                   {"rel": rel, "remote_sha": m.group(1) if m else None, "local_sha": p["sha"]})
        _wrap(kb.write_doc, b["path"], rel, self._prompt_file(p))
        return {"rel": rel, "base": b["id"]}

    def prompt_conflicts(self, project_key) -> list[dict]:
        res = self._resolve_kb(self.load_cfg(), project_key)
        if not res or not res["project"]:
            return []
        b, pid = res["project"]
        reg = kb.load_registry(b["path"])
        local = {p["code"]: p for p in self.store.list_prompts(project_key)}
        out = []
        for d in kb.list_docs(b["path"], kb.project_dir(reg, pid) + "/prompts"):
            code = os.path.splitext(os.path.basename(d["rel"]))[0]
            if not prompt_ids.parse(code):
                continue
            first = kb.read_doc(b["path"], d["rel"]).split("\n", 1)[0]
            m = re.search(r"sha256=([0-9a-f]{64})", first)
            if code not in local:
                out.append({"code": code, "kind": "remote_only", "rel": d["rel"]})
            elif not m or m.group(1) != local[code]["sha"]:
                out.append({"code": code, "kind": "diverged", "rel": d["rel"]})
        return out

    # ── conhecimento ────────────────────────────────────────────────────────
    def kb_tree(self, base_id) -> dict:
        b = self.base(self.load_cfg(), base_id)
        reg = _wrap(kb.load_registry, b["path"])
        lay = reg["layout"]
        return {"base": b, "registry": {"name": reg["name"], "scope": reg["scope"], "schema_version": reg["schema_version"],
                                        "projects": reg["projects"]},
                "global": kb.list_docs(b["path"], lay["global_dir"]),
                "projects": {p["id"]: kb.list_docs(b["path"], kb.project_dir(reg, p["id"])) for p in reg["projects"]},
                "playbooks": kb.list_docs(b["path"], lay["playbooks_dir"])}

    def kb_read(self, base_id, rel):
        b = self.base(self.load_cfg(), base_id)
        return {"rel": rel, "text": _wrap(kb.read_doc, b["path"], rel)}

    def kb_write(self, base_id, rel, text):
        b = self.base(self.load_cfg(), base_id)
        if kb.scan_secrets(text):
            raise ServiceError("secret_detected", "O texto parece conter um segredo (token/senha/chave). Remova antes de salvar.")
        if rel.replace("\\", "/") == "registry.json":
            try:
                reg, _ = kb.migrate_registry(json.loads(text))
            except ValueError:
                raise ServiceError("bad_registry", "JSON inválido.")
            errs = kb.validate_registry(reg)
            if errs:
                raise ServiceError("bad_registry", "; ".join(errs[:5]))
        return _wrap(kb.write_doc, b["path"], rel, text)

    def kb_import(self, base_id, project_id, filename, text):
        b = self.base(self.load_cfg(), base_id)
        if kb.scan_secrets(text):
            raise ServiceError("secret_detected", "O documento parece conter um segredo. Remova antes de importar.")
        reg = _wrap(kb.load_registry, b["path"])
        return _wrap(kb.import_markdown, b["path"], reg, project_id or "", filename, text)

    def promotion_request(self, project_key, base_id, rel):
        b = self.base(self.load_cfg(), base_id)
        res = self._resolve_kb(self.load_cfg(), project_key)
        if not res or not res["project"] or res["project"][0]["id"] != base_id:
            raise ServiceError("forbidden", "Só documentos do próprio projeto podem ser promovidos.", 403)
        reg = _wrap(kb.load_registry, b["path"])
        if not rel.replace("\\", "/").startswith(kb.project_dir(reg, res["project"][1]) + "/"):
            raise ServiceError("forbidden", "O documento não pertence a este projeto.", 403)
        text = _wrap(kb.read_doc, b["path"], rel)
        return self.store.add_promotion(project_key, base_id, rel, os.path.basename(rel), text)

    def promotion_approve(self, pid, reviewed_text, confirm):
        if confirm is not True:
            raise ServiceError("needs_confirmation", "A promoção exige revisão e confirmação explícitas.")
        pm = self.store.get_promotion(pid)
        if not pm or pm["status"] != "pending":
            raise ServiceError("not_pending", "Promoção inexistente ou já resolvida.", 404)
        if not isinstance(reviewed_text, str) or not reviewed_text.strip():
            raise ServiceError("empty", "Texto revisado vazio.")
        if kb.scan_secrets(reviewed_text):
            raise ServiceError("secret_detected", "O texto revisado parece conter um segredo.")
        cfg = self.load_cfg()
        gb = self.base(cfg, cfg["global_base_id"]) if cfg["global_base_id"] else None
        if not gb:
            raise ServiceError("no_global", "Defina a base global antes.")
        reg = _wrap(kb.load_registry, gb["path"])
        stem = kb.slugify(os.path.splitext(pm["title"])[0], "promovido")
        rel, n = f"{reg['layout']['global_dir']}/promoted/{stem}.md", 1
        while os.path.lexists(kb.safe_join(gb["path"], rel)):
            n += 1
            rel = f"{reg['layout']['global_dir']}/promoted/{stem}-{n}.md"
        _wrap(kb.write_doc, gb["path"], rel, reviewed_text, overwrite=False)
        self.store.resolve_promotion(pid, "approved", rel)
        return {"rel": rel, "base": gb["id"]}

    # ── backup / restauração / exportação ───────────────────────────────────
    def backup(self) -> dict:
        name = time.strftime("brain-%Y%m%d-%H%M%S.sqlite3")
        dest = os.path.join(self.backup_dir, name)
        self.store.backup_to(dest)
        return {"name": name, "bytes": os.path.getsize(dest)}

    def list_backups(self):
        if not os.path.isdir(self.backup_dir):
            return []
        out = [{"name": f, "bytes": os.path.getsize(os.path.join(self.backup_dir, f)),
                "mtime": int(os.path.getmtime(os.path.join(self.backup_dir, f)))}
               for f in os.listdir(self.backup_dir) if BACKUP_RE.match(f)]
        return sorted(out, key=lambda x: -x["mtime"])

    def restore(self, name, confirm):
        if confirm is not True:
            raise ServiceError("needs_confirmation", "Restaurar substitui as conversas atuais; confirme.")
        if not BACKUP_RE.match(name or ""):
            raise ServiceError("bad_name", "Nome de backup inválido.")
        src = os.path.join(self.backup_dir, name)
        if not os.path.isfile(src):
            raise ServiceError("not_found", "Backup não encontrado.", 404)
        safety = _wrap(self.store.restore_from, src, os.path.join(self.backup_dir, "safety"))
        return {"restored": name, "safety_copy": os.path.basename(safety)}

    def export_markdown(self, project_key) -> str:
        data = self.store.export(project_key)
        lines = ["# Órbita Brain — exportação\n"]
        for cv in data["conversations"]:
            lines.append(f"## {cv['title']}\n")
            for m in cv["messages"]:
                who = {"user": "Você", "assistant": "Brain", "system": "Sistema"}[m["role"]]
                lines.append(f"**{who}** ({time.strftime('%Y-%m-%d %H:%M', time.localtime(m['created_at']))}"
                             f"{', ' + m['engine'] if m['engine'] else ''}):\n\n{m['content']}\n")
        if data["memory"]:
            lines.append("## Memória\n")
            lines += [f"- [{x['kind']}/{x['status']}] {x['text']}" for x in data["memory"]]
        if data["prompts"]:
            lines.append("\n## Prompts\n")
            for p in sorted(data["prompts"], key=lambda r: prompt_ids.sort_key(r["code"])):
                lines.append(f"### {p['code']} — {p['objective']} ({p['status']})\n\n{p['body']}\n")
        return "\n".join(lines)

    # ── Git (corrotinas) ────────────────────────────────────────────────────
    def base_path(self, base_id) -> str:
        return self.base(self.load_cfg(), base_id)["path"]

    async def clone_base(self, url, dest, confirm, name="", scope="corporate"):
        real = self._check_base_path(dest)
        try:
            await ogit.clone(url, real, confirm, allow_local=self.allow_local_clone)
        except ogit.GitError as e:
            raise ServiceError(e.code, e.message)
        try:
            return await asyncio.to_thread(self.add_base, real, name, scope, False)
        except ServiceError as e:
            if e.code == "not_kb":      # repositório sem registry: mantém o clone, pede inicialização explícita
                e.extra["cloned"] = True
            raise


def extract_prompt_drafts(text: str) -> list[dict]:
    out = []
    for m in PROMPT_BLOCK.finditer(text or ""):
        body = m.group(1).strip()
        first, _, rest = body.partition("\n")
        obj = re.sub(r"^\s*objetivo\s*:\s*", "", first, flags=re.I).strip() or "Prompt proposto pelo Brain"
        out.append({"objective": obj[:300], "body": body})
    return out


async def run_blocking(fn, *a, **k):
    return await asyncio.to_thread(fn, *a, **k)
