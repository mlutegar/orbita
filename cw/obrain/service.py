"""Serviço do Órbita Brain: configuração de bases/associações, conversa, contexto, prompts, memória, backup.

Métodos síncronos de disco/SQLite rodam via asyncio.to_thread; só `send` e o Git são corrotinas.
"""
from __future__ import annotations

import asyncio
import copy
import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import uuid

from .claude_cli import new_session_id

from . import context as ctx
from . import engine as eng
from . import git as ogit
from . import att_backup
from . import attachments as att_limits
from . import kb, prompt_ids, prompt_register
from .att_service import ONLY_ATTACH_TEXT, AttachmentsMixin
from .ui_service import UnifiedMixin
from .evidence_service import EvidenceMixin
from .exec_loop import ExecLoopMixin
from .followup import FollowupMixin
from .tab_send import TabSendMixin
from .orchestration import OrchestrationMixin
from .session_wrap import SessionWrapMixin
from .session_service import SessionStateMixin
from . import access as acc_mod
from .access_service import AccessMixin
from .session_restart import SessionRestartMixin
from .messages_service import MessagesMixin
from .onboarding import OnboardingMixin
from .diagnostics import diagnose_exception, diagnostic_text, friendly_internal_error
from .store import GLOBAL_KEY, Store, StoreError

log = logging.getLogger("orbita.brain")

CONFIG_VERSION = 1
BACKUP_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}\.sqlite3$")
PROMPT_BLOCK = re.compile(r"```orbita-prompt[ \t]*\n(.*?)```", re.S)
MEMORY_BLOCK = re.compile(r"```orbita-memory[ \t]*\n(.*?)```", re.S)
DELTA_THROTTLE_S = 0.3
CTX_TOKENS_WARN = 150_000
MSGS_CHECKPOINT_WARN = 60
ASSIGNABLE_KINDS = ("decision", "plan", "hypothesis", "pending", "result", "context", "preference", "goal", "activity")
# P10.1.10: informação sensível/comercial/pessoal de terceiros NÃO é gravada sozinha: fica "proposta" até o usuário confirmar
SENSITIVE_RE = re.compile(r"(\bcpf\b|\bcnpj\b|\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b|\bsalári|\bsalari|\bcontrato\b|"
                          r"\bdesconto\b|\bor[cç]amento\b|\bpre[cç]o\b|R\$\s*\d|\bproposta comercial\b|\bcart[aã]o de cr[eé]dito\b|\bdiagn[oó]stico\b)", re.I)


ENC_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}\.sqlite3\.enc$")
ENC_MAGIC = b"OBRAINENC1"


def _enc_key(password: str, salt: bytes) -> bytes:
    import base64
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
    return base64.urlsafe_b64encode(Scrypt(salt=salt, length=32, n=2 ** 15, r=8, p=1).derive(password.encode("utf-8")))


def _enc_pack(svc, password) -> bytes:
    from cryptography.fernet import Fernet
    if not isinstance(password, str) or len(password) < 8:
        raise ServiceError("weak_password", "Use uma senha de pelo menos 8 caracteres. Ela não é guardada: sem ela o backup não abre.")
    tmp = os.path.join(svc.backup_dir, "enc-tmp.sqlite3")
    try:
        svc.store.backup_to(tmp)
        with open(tmp, "rb") as f:
            plain = f.read()
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    salt = os.urandom(16)
    return ENC_MAGIC + salt + Fernet(_enc_key(password, salt)).encrypt(plain)


def _enc_unpack(raw: bytes, password) -> bytes:
    from cryptography.fernet import Fernet, InvalidToken
    if not raw.startswith(ENC_MAGIC) or len(raw) < len(ENC_MAGIC) + 17:
        raise ServiceError("bad_backup", "Arquivo não é um backup criptografado do Órbita Brain.")
    salt = raw[len(ENC_MAGIC):len(ENC_MAGIC) + 16]
    try:
        return Fernet(_enc_key(password or "", salt)).decrypt(raw[len(ENC_MAGIC) + 16:])
    except InvalidToken:
        raise ServiceError("bad_password", "Senha incorreta ou arquivo corrompido.")


class ServiceError(Exception):
    def __init__(self, code, message, status=400, extra=None):
        super().__init__(message)
        self.code, self.message, self.status, self.extra = code, message, status, extra or {}


def _annotate_att(msgs):
    """Histórico para o prompt: mensagens com anexos ganham uma linha com nome/id (o conteúdo vem da recuperação seletiva)."""
    out = []
    for m in msgs:
        a = m.get("attachments") or []
        out.append({**m, "content": m["content"] + "\n[anexos desta mensagem: " + "; ".join(f"{x['name']} (anexo:{x['id']})" for x in a) + "]"} if a else m)
    return out


def _wrap(fn, *a, **k):
    try:
        return fn(*a, **k)
    except kb.KBError as e:
        raise ServiceError(e.code, e.message)
    except StoreError as e:
        raise ServiceError(e.code, e.message, 409 if e.code in ("conflict", "code_taken", "busy") else 400)


def _partial(acc) -> str:
    """P10.1.19: texto público acumulado do turno (segmentos anteriores + atual), sem o bloco de protocolo interno."""
    cur = acc["text"]
    cut = cur.find("```orbita-consulta")
    return acc.get("prefix", "") + (cur[:cut].rstrip() if cut >= 0 else cur)


class BrainService(TabSendMixin, SessionStateMixin, SessionRestartMixin, SessionWrapMixin, OrchestrationMixin, MessagesMixin, EvidenceMixin, AttachmentsMixin, OnboardingMixin, ExecLoopMixin, FollowupMixin, UnifiedMixin, AccessMixin):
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
        self._cfg_cache = None
        self._cfg_lock = threading.RLock()      # serializa as GRAVAÇÕES do config.json (leitura não usa lock)
        self._blob_lock = threading.RLock()
        self._sem = asyncio.Semaphore(2)
        self.emit = lambda ev: None
        self._tasks: dict = {}
        self._cancel_flags: set = set()
        self.store.recover_interrupted()
        try:
            self._migrate_instructions()
        except Exception:       # a migração é idempotente e refeita no próximo início; nunca impede o Brain de abrir
            pass
        try:
            self.att_startup_cleanup()
        except Exception:       # limpeza é oportunista: nunca impede o Brain de abrir
            pass

    # ── configuração ────────────────────────────────────────────────────────
    def load_cfg(self) -> dict:
        """Leitura SEM lock e quase sem abrir o arquivo: um cache em memória validado por (mtime, tamanho) via os.stat evita manter o
        config.json aberto (no Windows isso impede o os.replace da gravação) e nunca bloqueia o event loop atrás de uma gravação.
        Se precisar ler e o arquivo estiver momentaneamente indisponível, repete em vez de devolver configuração vazia (perda de dados)."""
        try:
            st = os.stat(self.cfg_path)
            sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            sig = None
        cached = self._cfg_cache
        if sig is not None and cached is not None and cached[0] == sig:
            c = copy.deepcopy(cached[1])
        else:
            c = {}
            for i in range(8):
                try:
                    with open(self.cfg_path, "r", encoding="utf-8") as f:
                        c = json.load(f)
                    break
                except FileNotFoundError:
                    break
                except (PermissionError, ValueError):
                    if i == 7:
                        raise
                    time.sleep(0.01 * (i + 1))
                except OSError:
                    break
            if sig is not None and c:
                self._cfg_cache = (sig, copy.deepcopy(c))
        c.setdefault("version", CONFIG_VERSION)
        c.setdefault("bases", [])
        c.setdefault("global_base_id", "")
        c.setdefault("associations", {})
        c.setdefault("engines_allowed", ["claude"])
        c.setdefault("default_engine", "claude")
        c.setdefault("default_base_id", "")
        return c

    def _save_cfg(self, c):
        fd, tmp = tempfile.mkstemp(prefix=".cfg-", dir=self.dir)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=2)
        for i in range(12):                    # antivírus/indexador podem segurar o arquivo por instantes no Windows
            try:
                os.replace(tmp, self.cfg_path)
                self._cfg_cache = None          # nunca confiar em (mtime, tamanho) iguais após a NOSSA gravação
                break
            except PermissionError:
                if i == 11:
                    raise
                time.sleep(0.03 * (i + 1))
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
        self._cfg_event()
        return {"base": b, **result}

    def remove_base(self, base_id):
        def go(c):
            self.base(c, base_id)
            c["bases"] = [b for b in c["bases"] if b["id"] != base_id]
            c["associations"] = {k: v for k, v in c["associations"].items() if v.get("base_id") != base_id}
            if c["global_base_id"] == base_id:
                c["global_base_id"] = c["bases"][0]["id"] if c["bases"] else ""
            if c.get("default_base_id") == base_id:
                c["default_base_id"] = ""
        self._mutate(go)
        self._cfg_event()          # só remove o cadastro: nunca apaga arquivos da base

    def set_global_base(self, base_id):
        def go(c):
            if base_id:
                self.base(c, base_id)
            c["global_base_id"] = base_id
        self._mutate(go)
        self._cfg_event()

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
        made = self._mutate(go)
        self._cfg_event(project=npath, linked=True)
        return made

    def rekey_project(self, old_path, new_path) -> dict:
        """Mesmo projeto, novo caminho (outro computador): leva o histórico junto e move a associação."""
        o, n = self.norm(old_path), self.norm(new_path)
        r = _wrap(self.store.rekey_project, o, n)

        def go(c):
            a = c["associations"].pop(o, None)
            if a and n not in c["associations"]:
                c["associations"][n] = a
        self._mutate(go)
        return r

    def dissociate(self, project_path):
        self._mutate(lambda c: c["associations"].pop(self.norm(project_path), None))
        self._cfg_event(project=self.norm(project_path), linked=False)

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
                "linked": bool(self._resolve_kb(cfg, project_key)), "link": self.link_info(project_key, cfg),
                "suggestion": self.suggestion_for(project_key, cfg) if project_key != GLOBAL_KEY else None,
                "has_bases": bool(cfg["bases"]), "project_key": project_key, "session": self.session_info(cv["id"]),
                "run": self.store.running_run(cv["id"])}

    def _retrieve(self, project_key, query, messages=True):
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
            if messages:
                bid = res["project"][0]["id"] if res["project"] else ""
                chunks += self.msg_waiting_chunk(project_key, base_id=bid)      # P10.1.27.3: resumo compacto (sem texto) do que aguarda resposta
                chunks += self.msg_chunks(project_key, query, base_id=bid)      # P10.1.27
        mem = ctx.select_memory(self.store.list_memory(project_key), query)
        return self._ev_augment(project_key, query, mem, chunks)      # P10.1.15.2: evidências liberadas (só metadados)

    def preview_context(self, project_key, query):
        mem, chunks = self._retrieve(project_key, query)
        return {"memory": mem, "kb": [{k: v for k, v in c.items() if k != "text"} | {"chars": len(c["text"])} for c in chunks]}

    # ── execução do Brain: sessão persistente, streaming, recuperação ────────
    def set_emit(self, emit):
        self.emit = emit or (lambda ev: None)

    def instructions(self) -> dict:
        c = self.load_cfg()
        pers = self.store.get_user_instruction("personal", "")
        return {"global": c.get("instructions", {}).get("global", ""), "projects": c.get("instructions", {}).get("projects", {}),
                "personal": pers["text"] if pers else ""}

    def set_instructions(self, scope, text, project_key=None):
        if not isinstance(text, str) or len(text) > ctx.INSTR_MAX:
            raise ServiceError("bad_text", f"Instruções até {ctx.INSTR_MAX} caracteres.")
        if scope in ("global", "personal"):       # 'global' (legado, só local) = pessoal: vale para todos os Brains deste usuário
            _wrap(self.store.set_user_instruction, "personal", "", text)
            return

        def go(c):
            ins = c.setdefault("instructions", {"global": "", "projects": {}})
            if not project_key:
                raise ServiceError("bad_project", "Projeto obrigatório.")
            ins.setdefault("projects", {})[project_key] = text
        self._mutate(go)

    def _migrate_instructions(self):
        """P10.1.10: o antigo texto 'global' local (3 níveis) passa a ser o nível PESSOAL (4 níveis). Cópia, nunca remoção: o texto legado
        permanece em config.json (rollback). Antes de gravar, o config.json é copiado para config.json.pre-p10110.bak."""
        cfg = self.load_cfg()
        ins = cfg.get("instructions") or {}
        if ins.get("personal_migrated"):
            return
        legacy = (ins.get("global") or "").strip()
        if legacy and not self.store.get_user_instruction("personal", ""):
            try:
                shutil.copy2(self.cfg_path, self.cfg_path + ".pre-p10110.bak")
            except OSError:
                pass
            self.store.set_user_instruction("personal", "", ins["global"])

        def go(c):
            c.setdefault("instructions", {"global": "", "projects": {}})["personal_migrated"] = True
        if legacy or ins:
            self._mutate(go)

    def _guidelines(self, cfg, project_key):
        """Relida a CADA mensagem: edição externa (Obsidian/Git) e alteração no editor valem na próxima mensagem, mesmo em sessão retomada."""
        ins = cfg.get("instructions") or {}
        try:
            kbtxt, projtxt = self.instr_read_all(cfg, project_key)
        except Exception:
            kbtxt, projtxt = "", ""
        pers = self.store.get_user_instruction("personal", "")
        return self._ev_guidelines(project_key, ctx.system_prompt(pers["text"] if pers else "", (ins.get("projects") or {}).get(project_key, ""), kbtxt, projtxt))      # P10.1.15.2

    def run_status(self, conv_id):
        r = self.store.running_run(conv_id)
        return r

    def session_info(self, conv_id) -> dict:
        sess = self.store.list_sessions(conv_id)
        act = next((s for s in reversed(sess) if s["status"] == "active"), None)
        n_ck, since = self.store.checkpoint_stats(conv_id)
        last_seq = self.store.last_seq(conv_id)
        needs = bool(act and (act["ctx_tokens"] > CTX_TOKENS_WARN or (last_seq - since) > MSGS_CHECKPOINT_WARN))
        return {"active": act, "sessions": len(sess), "lost": sum(1 for s in sess if s["status"] == "lost"),
                "restarted": sum(1 for s in sess if s["status"] == "restarted"), "previous": self.previous_sessions(conv_id),
                "suggest_restart": self.suggest_restart(conv_id, act),
                "checkpoints": n_ck, "needs_checkpoint": needs, "running": bool(self.store.running_run(conv_id))}

    async def send(self, conv_id, text, *, engine_id=None, retry_message_id=None, client_msg_id=None, attachment_ids=None, reuse_ids=None) -> dict:
        """Envio SÍNCRONO (espera terminar). Usado por testes/clientes simples; a UI usa start_run + eventos."""
        r = await self.start_run(conv_id, text, engine_id=engine_id, retry_message_id=retry_message_id,
                                 client_msg_id=client_msg_id, wait=True, attachment_ids=attachment_ids, reuse_ids=reuse_ids)
        return r

    HEAVY_READS = 2        # listas grandes (prompts/execuções) em paralelo; as demais esperam SEM ocupar thread nem o GIL

    async def read_heavy(self, fn, *a, **k):
        """Anteparo (bulkhead) para leituras pesadas: uma tempestade de listas não pode privar de CPU/threads as escritas interativas
        (enviar, confirmar relatório, criar prompt). Espera em asyncio (não ocupa thread do pool)."""
        sem = self.__dict__.get("_heavy_sem")
        if sem is None:
            sem = self._heavy_sem = asyncio.Semaphore(self.HEAVY_READS)
        async with sem:
            return await asyncio.to_thread(fn, *a, **k)

    async def start_run(self, conv_id, text, *, engine_id=None, retry_message_id=None, client_msg_id=None, wait=False,
                        attachment_ids=None, reuse_ids=None) -> dict:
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
        if client_msg_id is not None and not re.match(r"^[A-Za-z0-9_-]{6,80}$", str(client_msg_id)):
            raise ServiceError("bad_client_id", "Identificador de envio inválido.")
        attachment_ids, reuse_ids = list(attachment_ids or []), list(reuse_ids or [])
        if len(attachment_ids) + len(reuse_ids) > att_limits.MAX_MSG_FILES or len(set(attachment_ids + reuse_ids)) != len(attachment_ids + reuse_ids):
            raise ServiceError("bad_attachments", f"Lista de anexos inválida (máx. {att_limits.MAX_MSG_FILES}, sem repetição).")
        if not retry_message_id and not (text or "").strip() and not (attachment_ids or reuse_ids):
            raise ServiceError("empty", "Mensagem vazia.")
        run, new = await asyncio.to_thread(_wrap, self.store.begin_run, conv_id, None, client_msg_id, eid)
        if new and (attachment_ids or reuse_ids):
            try:
                await asyncio.to_thread(_wrap, self.store.validate_attachments, conv_id, attachment_ids, reuse_ids)
            except BaseException:
                await asyncio.to_thread(self.store.update_run, run["id"], status="error", ended_at=time.time(), error_code="bad_attachment")
                raise
        if not new:        # mesmo envio repetido (clique duplo/reconexão): devolve o que já existe, sem reenviar
            um = await asyncio.to_thread(self.store.get_message, run["user_msg_id"]) if run.get("user_msg_id") else None
            am = await asyncio.to_thread(self.store.get_message, run["assistant_msg_id"]) if run.get("assistant_msg_id") else None
            return {"ok": True, "duplicate": True, "run": run, "user_message": um, "assistant_message": am, "engine": eid}
        try:
            if retry_message_id:
                um = await asyncio.to_thread(self.store.get_message, retry_message_id)
                if not um or um["conv_id"] != conv_id or um["role"] != "user":
                    raise ServiceError("bad_retry", "Mensagem inválida para reenvio.")
                text = um["content"]
            else:
                um = await asyncio.to_thread(_wrap, self.store.add_message, conv_id, "user", text if (text or "").strip() else ONLY_ATTACH_TEXT)   # persiste ANTES do motor
                if attachment_ids or reuse_ids:
                    um["attachments"] = await asyncio.to_thread(_wrap, self.store.link_attachments, conv_id, um["id"], attachment_ids, reuse_ids)
            am = await asyncio.to_thread(self.store.add_message, conv_id, "assistant", "", engine=eid, status="streaming")
            await asyncio.to_thread(self.store.update_run, run["id"], user_msg_id=um["id"], assistant_msg_id=am["id"])
        except BaseException:
            await asyncio.to_thread(self.store.update_run, run["id"], status="error", ended_at=time.time(), error_code="setup")
            raise
        if eid != cv.get("engine"):
            await asyncio.to_thread(self.store.set_conversation_engine, conv_id, eid)
        self.emit({"type": "obrain", "event": "run_start", "conv_id": conv_id, "run_id": run["id"], "user_message": um, "assistant_message": am})
        task = asyncio.create_task(self._execute(run, cv, um, am, e, text))
        self._tasks[conv_id] = task
        if not wait:
            return {"ok": True, "run": run, "user_message": um, "assistant_message": am, "engine": eid}
        return await task

    async def cancel_run(self, conv_id) -> bool:
        t = self._tasks.get(conv_id)
        if not t or t.done():
            return False
        self._cancel_flags.add(conv_id)
        t.cancel()
        try:
            await t
        except BaseException:
            pass
        return True

    async def _execute(self, run, cv, um, am, e, text) -> dict:
        conv_id, key = cv["id"], cv["project_key"]
        st = self.store
        acc = {"text": "", "last": 0.0, "prefix": ""}
        final = {"ok": False}
        status, code = "error", ""
        try:
            async def on_delta(chunk):
                acc["text"] += chunk
                now = time.monotonic()
                if now - acc["last"] >= DELTA_THROTTLE_S:
                    acc["last"] = now
                    shown = acc["text"]
                    cut = shown.find("```orbita-consulta")      # P10.1.11: o pedido de consulta é protocolo interno, não vai para a tela
                    if cut >= 0:
                        shown = shown[:cut].rstrip()
                    shown = acc["prefix"] + shown               # P10.1.19: segmentos anteriores do mesmo turno
                    await asyncio.to_thread(st.update_message, am["id"], content=shown)
                    self.emit({"type": "obrain", "event": "delta", "conv_id": conv_id, "msg_id": am["id"], "content": shown})
            final = await self._do_turn(run, cv, um, am, e, text, on_delta, acc)
            status = "done" if final["ok"] else "error"
            code = final.get("code", "")
        except asyncio.CancelledError:
            cancelled = conv_id in self._cancel_flags
            self._cancel_flags.discard(conv_id)
            await asyncio.shield(self._finish_failed(run, am, conv_id, e, _partial(acc), "cancelled" if cancelled else "interrupted",
                                                     "Resposta cancelada." if cancelled else "Execução interrompida."))
            final = {"ok": False, "code": "cancelled", "error": "cancelado", "cancelled": True, "user_message": um,
                     "assistant_message": st.get_message(am["id"]), "engine": e.id}
            return final
        except Exception as ex:      # nunca deixa a mensagem em "streaming" para sempre
            diag = diagnose_exception(ex, stage=acc.get("stage") or "turno", run_id=run["id"])      # P10.1.34: traceback no log + diagnóstico copiável
            log.error("Brain: erro interno no turno (%s) conv=%s run=%s\n%s", diag["code"], conv_id, run["id"], diag["traceback"])
            await asyncio.shield(self._finish_failed(run, am, conv_id, e, _partial(acc), "error", friendly_internal_error(diag), diagnostic=diag))
            final = {"ok": False, "code": "internal_error", "error": type(ex).__name__, "user_message": um, "engine": e.id, "diagnostic": diag}
            return final
        finally:
            self._tasks.pop(conv_id, None)
        await asyncio.to_thread(st.update_run, run["id"], status=status, ended_at=time.time(), error_code=code or None)
        self.emit({"type": "obrain", "event": "run_end", "conv_id": conv_id, "run_id": run["id"], "ok": final["ok"], "code": code, "error": final.get("error", ""),
                   "assistant_message": final.get("assistant_message"), "prompt_drafts": final.get("prompt_drafts", []),
                   "memory_proposals": final.get("memory_proposals", [])})
        asyncio.create_task(self.after_brain_run(conv_id, run["id"], bool(final.get("ok")), code or ""))     # P10.1.12: 'analisado' + fila de relatórios
        return final

    async def _finish_failed(self, run, am, conv_id, e, partial, status, why, diagnostic=None):
        st = self.store
        msg_status = "cancelled" if status == "cancelled" else "partial" if partial.strip() else "error"
        if partial.strip():
            await asyncio.to_thread(st.update_message, am["id"], content=partial, status=msg_status)
            cv = await asyncio.to_thread(st.get_conversation, conv_id)
            await self._capture_msgs(run, conv_id, cv["project_key"], am["id"], e)
        else:
            await asyncio.to_thread(st.delete_empty_message, am["id"])
        if diagnostic:      # P10.1.34: o aviso (com o código) SEMPRE é registrado, mesmo com resposta parcial preservada
            note = await asyncio.to_thread(st.add_message, conv_id, "system", why, engine=e.id, status="notice")
            await asyncio.to_thread(st.add_diagnostic, conv_id, run["id"], note["id"], diagnostic["code"], diagnostic_text(diagnostic))
        elif not partial.strip():
            await asyncio.to_thread(st.add_message, conv_id, "system", why, engine=e.id, status="notice")
        await asyncio.to_thread(st.update_run, run["id"], status="cancelled" if status == "cancelled" else "error", ended_at=time.time(),
                                error_code="internal_error" if diagnostic else status)
        self.emit({"type": "obrain", "event": "run_end", "conv_id": conv_id, "run_id": run["id"], "ok": False, "code": status,
                   "assistant_message": st.get_message(am["id"]), "reload": True})
        asyncio.create_task(self.after_brain_run(conv_id, run["id"], False, "internal_error" if diagnostic else status))

    async def _capture_msgs(self, run, conv_id, key, msg_id, e) -> list:
        """P10.1.55: toda mensagem gerada vai para o MENSAGENS.md (também em resposta parcial/cancelada); o que não for gravado é AVISADO."""
        st = self.store
        try:
            msg = await asyncio.to_thread(st.get_message, msg_id)
            out = await asyncio.to_thread(self._auto_mensagens, key, msg)
        except Exception as ex:
            d = diagnose_exception(ex, stage="registro automático de mensagens", run_id=run["id"])
            log.error("Brain: registro de mensagens falhou (%s) conv=%s\n%s", d["code"], conv_id, d["traceback"])
            why = f" {ex.message}" if isinstance(ex, ServiceError) else ""
            n = await asyncio.to_thread(st.add_message, conv_id, "system", "As mensagens sugeridas nesta resposta NÃO foram gravadas no MENSAGENS.md "
                                        f"(código {d['code']}).{why} A resposta foi mantida; use o cartão para tentar de novo.", engine=e.id, status="notice")
            await asyncio.to_thread(st.add_diagnostic, conv_id, run["id"], n["id"], d["code"], diagnostic_text(d))
            return []
        blocked = [x for x in out if x["action"] == "blocked"]
        if blocked:
            why = {"secret_detected": "parece conter um segredo", "too_big": "acima do tamanho permitido"}
            await asyncio.to_thread(st.add_message, conv_id, "system", "Mensagem sugerida NÃO gravada no MENSAGENS.md: "
                                    + "; ".join(f"“{x['subject'] or x['to'] or 'sem assunto'}” ({why.get(x.get('code'), x.get('code'))})" for x in blocked) + ".",
                                    engine=e.id, status="notice")
        return out

    async def _do_turn(self, run, cv, um, am, e, text, on_delta, acc) -> dict:
        conv_id, key, st = cv["id"], cv["project_key"], self.store
        degraded: list[dict] = []      # P10.1.34: contexto OPCIONAL que falhou; o turno segue sem ele (nunca derruba a análise)

        def _soft(stage, ex):
            d = diagnose_exception(ex, stage=stage, run_id=run["id"])
            log.error("Brain: contexto opcional indisponível (%s) etapa=%s conv=%s\n%s", d["code"], stage, conv_id, d["traceback"])
            degraded.append(d)
        acc["stage"] = "recuperação de memória e base de conhecimento"
        try:
            mem, chunks = await asyncio.to_thread(self._retrieve, key, text)
        except Exception as ex:
            _soft(acc["stage"], ex)
            try:
                mem, chunks = await asyncio.to_thread(lambda: (ctx.select_memory(self.store.list_memory(key), text), []))
            except Exception:
                mem, chunks = [], []
        acc["stage"] = "instruções do Brain"
        cfg = self.load_cfg()
        system = await asyncio.to_thread(self._guidelines, cfg, key)
        notice = None
        streaming = getattr(e, "streaming", False)
        # P10.1.6 — anexos desta mensagem + recuperação seletiva de anexos antigos (blocos nativos só para motor com suporte)
        acc["stage"] = "anexos"
        a_rows = await asyncio.to_thread(self.store.attachment_rows_for_msg, um["id"])
        prep = await asyncio.to_thread(self.prepare_turn_attachments, a_rows, native=streaming)
        try:
            actx = await asyncio.to_thread(self.assemble_attachment_context, key, text, prep["inlined_ids"] + [r["id"] for r in a_rows])
        except Exception as ex:      # recuperação de anexos ANTIGOS é opcional
            _soft("anexos anteriores", ex)
            actx = {"parts": [], "sources": [], "blocks": []}
        # P10.1.11 — arquivos/projetos citados explicitamente na mensagem (sem chamar o modelo)
        acc["stage"] = "leitura de arquivos citados"
        try:
            astate = await self.access_begin(key, text, conv_id, native=streaming)
        except Exception as ex:      # citar um caminho estranho no relatório não pode impedir a análise
            _soft(acc["stage"], ex)
            astate = {"budget": acc_mod.Budget(), "cancel": threading.Event(), "parts": [], "sources": [], "blocks": [], "native": streaming, "rounds": 0, "ms": 0, "ops": 0}
        acc["stage"] = "montagem do contexto"
        extra = ([prep["head"]] if prep["head"] else []) + prep["texts"] + actx["parts"] + astate["parts"]
        extra_sources = prep["sources"] + actx["sources"] + astate["sources"]
        _ob, _os = await asyncio.to_thread(self.orch_brain_block, key, self.tab_state_fn)      # P10.1.20.1: inventário real, só deste projeto
        if _ob:
            extra, extra_sources = extra + [_ob], extra_sources + _os
        msg_seen = None
        try:      # P10.1.55: estado real das mensagens (e o que mudou desde o último turno)
            _mb, _ms, msg_seen = await asyncio.to_thread(self.msg_inventory_block, key)
            if _mb:
                extra, extra_sources = extra + [_mb], extra_sources + _ms
        except Exception as ex:
            _soft("inventário de mensagens", ex)
        blocks = (prep["blocks"] + actx["blocks"] + astate["blocks"]) if streaming else []
        astate["sources"] = []          # as fontes do início já estão em extra_sources; daqui em diante só as rodadas pedidas pelo modelo
        if a_rows and not (text or "").strip() or text == ONLY_ATTACH_TEXT:
            text = "(O usuário enviou somente anexos, sem texto. Analise-os, diga o que contêm e pergunte o que deseja fazer.)"
        acc["stage"] = "sessão do Claude"
        if streaming:
            sess = await asyncio.to_thread(st.active_session, conv_id)
            prior = _annotate_att([m for m in await asyncio.to_thread(st.messages, conv_id, limit=60) if m["seq"] < um["seq"]])
            recovery_reason = None
            for attempt in (1, 2):
                if sess is None or recovery_reason:
                    sess = await asyncio.to_thread(st.new_session, conv_id, new_session_id(), e.workdir(conv_id),
                                                   recovery_reason or ("first" if not prior else "no_session"))
                resume = sess["turns"] > 0
                if resume:
                    prompt, sources = ctx.assemble_turn(text, mem[:6], chunks[:5], extra, extra_sources)
                else:
                    cks = await asyncio.to_thread(st.list_checkpoints, conv_id)
                    cks = [c for c in cks if c["status"] != "rejected"]
                    recovering = bool(prior) or bool(recovery_reason)
                    pend = await asyncio.to_thread(self._pending_block, key) if prior else ""      # P10.1.34: relatórios pendentes entram no contexto reconstruído
                    prompt, sources = ctx.assemble_bootstrap(text, ctx.recent_messages(prior), mem, chunks, cks, recovery=recovering,
                                                             extra=extra + ([pend] if pend else []), extra_sources=extra_sources)
                    if recovering and attempt == 1 and not recovery_reason:
                        recovery_reason = None
                acc["text"] = ""
                acc["prefix"] = ""
                acc["stage"] = "resposta do Claude"
                r = await e.stream_turn(brain_id=conv_id, claude_sid=sess["claude_session_id"], resume=resume, system=system,
                                        prompt=prompt, on_delta=on_delta, blocks=blocks or None, timeout=300 if blocks else 240)
                if r.session_missing and attempt == 1:
                    # a mensagem NÃO foi processada (o CLI falhou antes de responder): recriar a sessão e tentar uma única vez
                    await asyncio.to_thread(st.retire_session, sess["id"], "lost", "session_missing")
                    recovery_reason = "recovered_after_loss"
                    notice = ("A sessão interna do Claude não estava mais disponível. O Órbita criou outra e restaurou o contexto a partir "
                              "do histórico local, da memória estruturada, dos checkpoints e do conhecimento do projeto. "
                              "Detalhes que não estavam guardados no Órbita podem ter sido perdidos.")
                    self.emit({"type": "obrain", "event": "session", "conv_id": conv_id, "reason": "recovered_after_loss"})
                    continue
                break
            if r.ok:      # P10.1.11 — rodadas de consulta pedidas pelo modelo (só se ele pediu; senão nenhuma chamada extra)
                async def _redo(p2, b2):
                    return await e.stream_turn(brain_id=conv_id, claude_sid=sess["claude_session_id"], resume=True, system=system, prompt=p2,
                                               on_delta=on_delta, blocks=b2 or None, timeout=300 if b2 else 240)
                r = await self.access_rounds(astate, key, conv_id, r, _redo, acc)
                sources = sources + astate["sources"]
                r.text = (acc.get("prefix", "") + acc_mod.strip_requests(r.text)) if r.ok else r.text
            if r.ok:
                await asyncio.to_thread(st.update_session, sess["id"], turns=sess["turns"] + 1, ctx_tokens=r.ctx_tokens, bootstrapped=1)
                if r.compacted:
                    await asyncio.to_thread(st.add_checkpoint, conv_id, key, "claude_compact",
                                            "O Claude Code compactou o contexto interno da sessão neste ponto. O histórico completo continua no Órbita.",
                                            status="validated", upto_seq=um["seq"], source="claude_code")
                    notice = (notice or "") + " O contexto interno foi compactado pelo Claude Code; o histórico completo permanece aqui."
            res = {"ok": r.ok, "text": r.text, "code": r.code, "message": r.message, "retryable": r.retryable, "model": r.model}
        else:
            prior = _annotate_att([m for m in await asyncio.to_thread(st.messages, conv_id, limit=40) if m["seq"] < um["seq"]])
            prompt, sources = ctx.assemble(text, ctx.recent_messages(prior), mem, chunks, extra, extra_sources)
            async with self._sem:
                er = await e.complete(system, prompt, timeout=150)
                if er.ok:
                    async def _redo2(p2, b2):
                        return await e.complete(system, prompt + "\n\n" + p2, timeout=150)
                    er = await self.access_rounds(astate, key, conv_id, er, _redo2, acc)
                    sources = sources + astate["sources"]
                    er.text = (acc.get("prefix", "") + acc_mod.strip_requests(er.text)) if er.ok else er.text
            res = {"ok": er.ok, "text": er.text, "code": er.code, "message": er.message, "retryable": er.retryable, "model": er.model}
            if er.ok:
                await on_delta(er.text)
        if degraded:
            codes = ", ".join(sorted({d["code"] for d in degraded}))
            n_deg = await asyncio.to_thread(st.add_message, conv_id, "system",
                                            f"Parte do contexto adicional ({'; '.join(sorted({d['stage'] for d in degraded}))}) não pôde ser lida e foi dispensada neste turno "
                                            f"(código {codes}). A análise seguiu com o restante; nada foi perdido.", engine=e.id, status="notice")
            for d in degraded:
                await asyncio.to_thread(st.add_diagnostic, conv_id, run["id"], n_deg["id"], d["code"], diagnostic_text(d))
        if notice:
            await asyncio.to_thread(st.add_message, conv_id, "system", notice, engine=e.id, status="notice")
        acc["stage"] = "gravação da resposta"
        if not res["ok"]:
            partial = _partial(acc)
            if partial.strip():
                await asyncio.to_thread(st.update_message, am["id"], content=partial, status="partial")
                await self._capture_msgs(run, conv_id, key, am["id"], e)
            else:
                await asyncio.to_thread(st.delete_empty_message, am["id"])
            n = await asyncio.to_thread(st.add_message, conv_id, "system",
                                        f"Motor '{e.label}' indisponível ({res['code'] or 'erro'}): {(res['message'] or 'sem detalhes').rstrip('. ')}. "
                                        "A conversa e o conhecimento foram preservados"
                                        + ("; a resposta parcial foi mantida" if partial.strip() else "")
                                        + "; tente de novo ou escolha outro motor autorizado.", engine=e.id, status="error")
            return {"ok": False, "code": res["code"] or "engine_error", "error": res["message"], "retryable": res["retryable"],
                    "user_message": um, "assistant_message": await asyncio.to_thread(st.get_message, am["id"]), "notice": n, "engine": e.id}
        await asyncio.to_thread(st.update_message, am["id"], content=res["text"], status="ok", sources=sources, model=res["model"])
        amf = await asyncio.to_thread(st.get_message, am["id"])
        try:      # o Brain recebeu o inventário: estas mudanças não são avisadas de novo
            await asyncio.to_thread(self.msg_inventory_ack, key, msg_seen)
        except Exception as ex:
            log.error("Brain: não gravei o inventário de mensagens visto: %s", type(ex).__name__)
        # P10.1.34: a resposta JÁ está gravada; falha nos registros automáticos (memória/prompts/mensagens) não pode transformá-la em erro
        mem_r, registered = {"created": [], "updated": [], "needs_confirmation": [], "blocked": 0}, []
        for stage, fn, slot in (("registro automático de memória", self._auto_memory, "mem"), ("registro automático de prompts", self._auto_prompts, "reg")):
            try:
                v = await asyncio.to_thread(fn, key, amf, conv_id)
            except Exception as ex:
                d = diagnose_exception(ex, stage=stage, run_id=run["id"])
                log.error("Brain: %s falhou (%s) conv=%s\n%s", stage, d["code"], conv_id, d["traceback"])
                nn = await asyncio.to_thread(st.add_message, conv_id, "system", f"O Órbita não conseguiu concluir o {stage} desta resposta (código {d['code']}). "
                                             "A resposta foi mantida.", engine=e.id, status="notice")
                await asyncio.to_thread(st.add_diagnostic, conv_id, run["id"], nn["id"], d["code"], diagnostic_text(d))
                continue
            if slot == "mem":
                mem_r = v
            else:
                registered = v
        msgs_reg = await self._capture_msgs(run, conv_id, key, am["id"], e)
        if mem_r["created"] or mem_r["updated"] or mem_r["needs_confirmation"] or registered:
            self.emit({"type": "obrain", "event": "memory", "conv_id": conv_id, "project_key": key})
        if registered or mem_r["created"] or mem_r["needs_confirmation"]:
            amf = await asyncio.to_thread(st.get_message, am["id"])
        return {"ok": True, "user_message": um, "assistant_message": amf, "engine": e.id,
                "prompt_drafts": extract_prompt_drafts(res["text"]), "prompts_registered": registered, "mensagens_registered": msgs_reg,
                "memory_updates": {"created": mem_r["created"], "updated": mem_r["updated"], "blocked": mem_r["blocked"]},
                "memory_proposals": mem_r["needs_confirmation"]}

    # ── checkpoints ──────────────────────────────────────────────────────────
    CHECKPOINT_ASK = ("Gere um CHECKPOINT desta conversa para recuperação futura: (1) decisões tomadas, (2) pendências abertas, "
                      "(3) prompts gerados e seus status, (4) fatos CONFIRMADOS separados de hipóteses, (5) próximos passos. "
                      "Seja fiel ao que foi dito; não invente; marque incertezas.")

    async def create_checkpoint(self, conv_id) -> dict:
        """Pede ao motor um resumo da conversa. Fica LOCAL e como 'proposta' (nunca fato) até o usuário validar."""
        cv = await asyncio.to_thread(self.store.get_conversation, conv_id)
        if not cv:
            raise ServiceError("no_conv", "Conversa inexistente.", 404)
        cfg = self.load_cfg()
        e = self.engines.get(cv.get("engine") or cfg["default_engine"])
        if e is None or e.id not in cfg["engines_allowed"]:
            raise ServiceError("no_engine", "Motor indisponível ou não autorizado.", 403)
        run, new = await asyncio.to_thread(_wrap, self.store.begin_run, conv_id, None, None, e.id)
        ok_run = False
        try:
            msgs = await asyncio.to_thread(self.store.messages, conv_id, limit=200)
            upto = msgs[-1]["seq"] if msgs else 0
            system = await asyncio.to_thread(self._guidelines, cfg, cv["project_key"])
            if getattr(e, "streaming", False):
                sess = await asyncio.to_thread(self.store.active_session, conv_id)
                r = None
                if sess and sess["turns"] > 0:
                    r = await e.stream_turn(brain_id=conv_id, claude_sid=sess["claude_session_id"], resume=True, system=system,
                                            prompt=self.CHECKPOINT_ASK)
                    if r.session_missing:      # sessão do provedor sumiu: nada foi processado → marca como perdida e usa o histórico local
                        await asyncio.to_thread(self.store.retire_session, sess["id"], "lost", "session_missing")
                        self.emit({"type": "obrain", "event": "session", "conv_id": conv_id, "reason": "recovered_after_loss"})
                        r = None
                if r is None:
                    hist = ctx.recent_messages(msgs, max_msgs=30, max_chars=16000)
                    r = await e.stream_turn(brain_id=conv_id + "-ck", claude_sid=new_session_id(), resume=False, system=system,
                                            prompt=self.CHECKPOINT_ASK + "\n\nConversa:\n" + "\n".join(m["role"] + ": " + m["content"] for m in hist))
                ok, text, msg, ecode, eretry = r.ok, r.text, r.message, r.code, r.retryable
            else:
                er = await e.complete(system, self.CHECKPOINT_ASK + "\n\n" + "\n".join(m["role"] + ": " + m["content"] for m in msgs[-30:]))
                ok, text, msg, ecode, eretry = er.ok, er.text, er.message, er.code, er.retryable
            if not ok:
                # falha ESPERADA do motor (limite de uso, indisponível, restrição): 503 se vale tentar de novo, 502 senão; código explícito
                raise ServiceError(ecode or "engine_error", msg or "Motor indisponível.", 503 if eretry else 502, {"retryable": bool(eretry)})
            ck = await asyncio.to_thread(self.store.add_checkpoint, conv_id, cv["project_key"], "summary", text, status="proposed",
                                         upto_seq=upto, source="model")
            self.emit({"type": "obrain", "event": "checkpoint", "conv_id": conv_id})
            ok_run = True
            return ck
        finally:
            await asyncio.to_thread(self.store.update_run, run["id"], status="done" if ok_run else "error", ended_at=time.time())

    def publish_checkpoint(self, conv_id, kid) -> dict:
        """Publica um checkpoint VALIDADO na base (Markdown + frontmatter). Ação explícita; não faz commit."""
        cv = self.store.get_conversation(conv_id)
        ck = next((c for c in self.store.list_checkpoints(conv_id) if c["id"] == kid), None)
        if not cv or not ck:
            raise ServiceError("not_found", "Checkpoint inexistente.", 404)
        if ck["status"] != "validated":
            raise ServiceError("not_validated", "Valide o checkpoint antes de publicar.")
        res = self._resolve_kb(self.load_cfg(), cv["project_key"])
        if not res or not (res["project"] or res["globals"]):
            raise ServiceError("not_linked", "Associe uma base de conhecimento primeiro.")
        if kb.scan_secrets(ck["text"]):
            raise ServiceError("secret_detected", "O checkpoint parece conter um segredo.")
        if res["project"]:
            b, pid = res["project"]
            reg = _wrap(kb.load_registry, b["path"])
            folder = f"{kb.project_dir(reg, pid)}/checkpoints"
        else:
            b = res["globals"][0]
            reg = _wrap(kb.load_registry, b["path"])
            folder, pid = f"{reg['layout']['global_dir']}/checkpoints", "global"
        rel, n = f"{folder}/{time.strftime('%Y-%m-%d')}-{kid}.md", 1
        text = kb.frontmatter({"id": f"checkpoint-{kid}", "type": "checkpoint", "project": pid, "status": "validated",
                               "tags": ["orbita-brain", "checkpoint"]}) + ck["text"] + "\n"
        _wrap(kb.write_doc, b["path"], rel, text, overwrite=False)
        self.store.update_checkpoint(kid, published_rel=rel)
        return {"rel": rel, "base": b["id"]}

    def _auto_memory(self, project_key, msg, conv_id=None) -> dict:
        """P10.1.10 — registro automático e silencioso. Itens rotineiros entram como 'active' (origem 'auto'), sem aprovação item a item.
        Exigem confirmação (ficam 'proposed'): sensíveis/comerciais, marcados pelo modelo como sensíveis ou compartilháveis.
        Nunca grava segredos. Hipótese NUNCA vira fato (kind 'fact' vindo do modelo é rebaixado a hipótese). Idempotente (deduplicação)."""
        out = {"created": [], "updated": [], "needs_confirmation": [], "blocked": 0}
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
                text = it["text"].strip()
                if not text:
                    continue
                if kb.scan_secrets(text):
                    out["blocked"] += 1
                    continue
                kind = it.get("kind") if it.get("kind") in ASSIGNABLE_KINDS else "hypothesis"
                sensitive = bool(it.get("sensitive")) or it.get("scope") in ("corporate", "shared", "public") or bool(SENSITIVE_RE.search(text))
                status = "proposed" if sensitive else "active"
                dup = self.store.find_memory_dup(project_key, text)
                if dup:
                    # mesma informação dita de novo: não duplica; só atualiza o tipo se o novo for mais específico que "hipótese"
                    if dup["kind"] == "hypothesis" and kind in ("decision", "result") and dup["status"] == "active" and not sensitive:
                        try:
                            out["updated"].append(self.store.update_memory(dup["id"], kind=kind))
                        except StoreError:
                            pass
                    continue
                try:
                    row = self.store.add_memory(project_key, kind, text, status=status, source_msg=msg["id"], origin="auto", conv_id=conv_id, dedupe=True)
                except StoreError:
                    continue
                if row.get("_reused"):
                    continue
                (out["needs_confirmation"] if sensitive else out["created"]).append(row)
        return out

    def _ingest_proposals(self, project_key, msg) -> list[dict]:     # compat: nome antigo
        r = self._auto_memory(project_key, msg)
        return r["created"] + r["needs_confirmation"]

    def _auto_prompts(self, project_key, msg, conv_id=None) -> list[dict]:
        """P10.1.10 — todo bloco orbita-prompt da resposta FINAL vira prompt numerado (rascunho), sem clique. Idempotente: o mesmo texto no mesmo
        projeto reaproveita o código existente (retry/reprocessamento não duplicam). 'Revisa: Pn' cria nova versão preservando a anterior.
        Registrar NÃO autoriza executar: a execução continua exigindo o clique do usuário."""
        out = []
        for idx, d in enumerate(extract_prompt_drafts(msg["content"])):
            body, sha = d["body"], kb.sha256(d["body"])
            try:
                same = self.store.find_prompt_by_sha(project_key, sha)
                if same:
                    self.store.set_msg_prompt(msg["id"], idx, project_key, same["code"])
                    out.append({"idx": idx, "code": same["code"], "title": same["title"] or same["objective"], "status": same["status"], "action": "existing"})
                    continue
                rev = d.get("revises")
                cur = self.store.get_prompt(project_key, rev) if rev else None
                if cur:
                    p = self.store.update_prompt(project_key, rev, None, objective=d["objective"], body=body, status="draft",
                                                 **({"title": d["title"]} if d["title"] else {}))
                    action = "revised"
                else:
                    p = self.create_prompt(project_key, d["objective"], body, source_msg=msg["id"], conv_id=conv_id, title=d["title"], origin="auto",
                                           reuse_same_body=True)
                    action = "existing" if p.get("_reused") else "created"
                self.store.set_msg_prompt(msg["id"], idx, project_key, p["code"])
                reg_state = self.register_prompt(project_key, p["code"]) if action in ("created", "revised") else None
                out.append({"idx": idx, "code": p["code"], "title": p.get("title") or p["objective"], "status": p["status"], "action": action,
                            **({"registered": bool(reg_state.get("registered"))} if reg_state else {})})
                if action == "created":
                    try:
                        self.store.add_memory(project_key, "activity", f"Prompt {p['code']} gerado pelo Brain: {(p.get('title') or p['objective'])[:200]}",
                                              status="active", source_msg=msg["id"], origin="auto", conv_id=conv_id)
                    except StoreError:
                        pass
            except (ServiceError, StoreError):
                continue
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
        return [c for c in (prompt_register.code_from_name(d["rel"]) for d in docs) if c]

    def create_prompt(self, project_key, objective, body, *, code=None, parent=None, **kw):
        """Numeração por projeto considera também os arquivos da base (colaboradores em outras máquinas). Sem código explícito, o próximo código
        é escolhido DENTRO da transação de criação (`avoid_codes` = códigos da base): sem ler-escolher-repetir, logo sem colisão entre janelas."""
        taken = set(self._kb_prompt_codes(project_key))
        if code:
            if code in taken:
                raise ServiceError("code_taken", f"{code} já existe na base de conhecimento (outro colaborador?).", 409)
            return _wrap(self.store.create_prompt, project_key, objective, body, code=code, **kw)
        try:
            return _wrap(self.store.create_prompt, project_key, objective, body, code=None, parent=parent, avoid_codes=taken, **kw)
        except ValueError:
            raise ServiceError("bad_parent", "Código pai inválido ou profundidade máxima atingida.")

    @staticmethod
    def _prompt_file(p) -> str:
        return (f"<!-- orbita-prompt code={p['code']} sha256={p['sha']} rev={p.get('rev', 1)} -->\n# {p['code']} — {p['objective']}\n\n"
                f"Status: {p['status']} · Revisão: {p.get('rev', 1)}\n\n{p['body']}\n")

    def publish_prompt(self, project_key, code, *, overwrite=False) -> dict:
        """Grava o texto integral em projects/<id>/prompts/<code>.prompt.md (ou no <code>.md legado, se já existir) e atualiza a linha
        do código no PROMPTS.md do projeto. Nunca sobrescreve arquivo de outra origem."""
        p = self.store.get_prompt(project_key, code)
        if not p:
            raise ServiceError("not_found", "Prompt inexistente.", 404)
        res = self._resolve_kb(self.load_cfg(), project_key)
        if not res or not res["project"]:
            raise ServiceError("not_linked", "Associe o projeto a uma base de conhecimento primeiro.")
        b, pid = res["project"]
        reg = kb.load_registry(b["path"])
        rel = f"{kb.project_dir(reg, pid)}/prompts/{code}{prompt_register.SUFFIX}"
        legacy = f"{kb.project_dir(reg, pid)}/prompts/{code}.md"
        if not os.path.exists(kb.safe_join(b["path"], rel)) and os.path.exists(kb.safe_join(b["path"], legacy)):
            rel = legacy
        fp = kb.safe_join(b["path"], rel)
        if os.path.exists(fp):
            existing = kb.read_doc(b["path"], rel)
            m = re.search(r"sha256=([0-9a-f]{64})", existing.split("\n", 1)[0])
            if (not m or m.group(1) != p["sha"]) and not overwrite:
                raise ServiceError("conflict", f"{code} já existe na base com conteúdo diferente (outro colaborador?). "
                                   "Renumere o prompt ou resolva o conflito na base.", 409,
                                   {"rel": rel, "remote_sha": m.group(1) if m else None, "local_sha": p["sha"]})
        _wrap(kb.write_doc, b["path"], rel, self._prompt_file(p))
        idx = f"{kb.project_dir(reg, pid)}/PROMPTS.md"
        try:
            old = kb.read_doc(b["path"], idx)
        except kb.KBError:
            old = ""
        _wrap(kb.write_doc, b["path"], idx, prompt_register.upsert_row(old, p))
        return {"rel": rel, "base": b["id"], "index": idx}

    def register_prompt(self, project_key, code) -> dict:
        """P10.1.29 — registro automático e idempotente na base (texto integral em `<código>.prompt.md` + linha no PROMPTS.md do projeto), chamado
        quando o rascunho é gerado/revisado e quando o estado muda. Nunca levanta: o registro é auxiliar e não pode quebrar a conversa.
        Regras: sem base associada → não registra; segredo no texto → não grava; arquivo legado `<código>.md` é atualizado no lugar; arquivo
        cujo sha é de uma revisão NOSSA anterior é atualizado (revisão), enquanto sha desconhecido (outro colaborador) nunca é sobrescrito."""
        try:
            p = self.store.get_prompt(project_key, code)
            if not p:
                return {"registered": False, "reason": "not_found"}
            if kb.scan_secrets(p["body"]) or kb.scan_secrets(p["objective"] or ""):
                return {"registered": False, "reason": "secret_blocked"}
            res = self._resolve_kb(self.load_cfg(), project_key)
            if not res or not res["project"]:
                return {"registered": False, "reason": "not_linked"}
            b, pid = res["project"]
            reg = kb.load_registry(b["path"])
            base = f"{kb.project_dir(reg, pid)}/prompts/{code}"
            rel, legacy = base + prompt_register.SUFFIX, base + ".md"
            if not os.path.exists(kb.safe_join(b["path"], rel)) and os.path.exists(kb.safe_join(b["path"], legacy)):
                rel = legacy
            overwrite = False
            if os.path.exists(kb.safe_join(b["path"], rel)):
                m = re.search(r"sha256=([0-9a-f]{64})", kb.read_doc(b["path"], rel).split("\n", 1)[0])
                known = {v["sha"] for v in self.store.prompt_versions(project_key, code)}
                if not m or m.group(1) not in known:
                    return {"registered": False, "reason": "conflict", "rel": rel}
                overwrite = True
            r = self.publish_prompt(project_key, code, overwrite=overwrite)
            return {"registered": True, **r}
        except (ServiceError, StoreError, kb.KBError, OSError) as e:
            return {"registered": False, "reason": "error", "error": str(e)[:200]}

    def prompt_conflicts(self, project_key) -> list[dict]:
        """Prompts da base que não batem com os locais. P10.1.12.2: lê só o CABEÇALHO de cada arquivo (antes: o arquivo inteiro, com validação
        de caminho a cada um: 3,3 s com 1.500 prompts publicados) e guarda o sha por arquivo enquanto (mtime_ns, tamanho) não mudar."""
        res = self._resolve_kb(self.load_cfg(), project_key)
        if not res or not res["project"]:
            return []
        b, pid = res["project"]
        reg = kb.load_registry(b["path"])
        local = {c: {"sha": sh} for c, sh in self.store.prompt_shas(project_key).items()}
        cache = self.__dict__.setdefault("_hdr_cache", {})
        root_k = os.path.normcase(b["path"])
        out = []
        for d in kb.list_docs(b["path"], kb.project_dir(reg, pid) + "/prompts"):
            code = prompt_register.code_from_name(d["rel"])
            if not code:
                continue
            ck, sig = (root_k, d["rel"]), (d.get("mtime_ns"), d["bytes"])
            hit = cache.get(ck)
            if hit and hit[0] == sig:
                sha = hit[1]
            else:
                try:
                    first = kb.read_head(b["path"], d["rel"]).split("\n", 1)[0]
                except OSError:
                    continue
                m = re.search(r"sha256=([0-9a-f]{64})", first)
                sha = m.group(1) if m else None
                if len(cache) > 50_000:
                    cache.clear()
                cache[ck] = (sig, sha)
            if code not in local:
                out.append({"code": code, "kind": "remote_only", "rel": d["rel"]})
            elif not sha or sha != local[code]["sha"]:
                out.append({"code": code, "kind": "diverged", "rel": d["rel"]})
        return out

    # ── pasta da base (assistente "Qual é a pasta da sua base de conhecimento?") ──
    async def kb_inspect(self, path) -> dict:
        """Só LEITURA: diz o que há na pasta (base? git? Obsidian? o que faltaria) para o usuário decidir. Nada é criado."""
        real = self._check_base_path(path)
        if not os.path.exists(real):
            return {"path": real, "exists": False, "is_dir": False, "is_kb": False, "can_create": True}
        if not os.path.isdir(real):
            raise ServiceError("bad_path", "O caminho existe e não é uma pasta.")
        out = {"path": real, "exists": True, "is_dir": True, "is_kb": False, "obsidian": os.path.isdir(os.path.join(real, ".obsidian")),
               "empty": not any(True for _ in os.scandir(real))}
        if kb.is_kb(real):
            out["is_kb"] = True
            out["plan"] = await asyncio.to_thread(_wrap, kb.plan_upgrade, real)
            reg = await asyncio.to_thread(_wrap, kb.load_registry, real)
            out["registry"] = {"name": reg["name"], "scope": reg["scope"], "schema_version": reg["schema_version"],
                               "errors": kb.validate_registry(reg)}
        out["git"] = await ogit.inspect(real)
        out["already_added"] = any(os.path.normcase(b["path"]) == os.path.normcase(real) for b in self.load_cfg()["bases"])
        return out

    def kb_upgrade(self, base_id, confirm) -> dict:
        if confirm is not True:
            raise ServiceError("needs_confirmation", "Confirme a criação dos arquivos que faltam (nada existente é sobrescrito).")
        b = self.base(self.load_cfg(), base_id)
        reg = _wrap(kb.load_registry, b["path"])
        return _wrap(kb.init_kb, b["path"], reg["name"], reg.get("scope", "personal"))

    # ── checkpoints ──
    def list_checkpoints(self, conv_id):
        return self.store.list_checkpoints(conv_id)

    def update_checkpoint(self, conv_id, kid, *, text=None, status=None):
        ck = next((c for c in self.store.list_checkpoints(conv_id) if c["id"] == kid), None)
        if not ck:
            raise ServiceError("not_found", "Checkpoint inexistente.", 404)
        if status not in (None, "proposed", "validated", "rejected"):
            raise ServiceError("bad_status", "Status inválido.")
        if text is not None and kb.scan_secrets(text):
            raise ServiceError("secret_detected", "O texto parece conter um segredo.")
        return _wrap(self.store.update_checkpoint, kid, text=text, status=status)

    # ── backup criptografado (histórico local portável entre computadores) ──
    def backup_encrypted(self, password) -> dict:
        if not isinstance(password, str) or len(password) < 8:
            raise ServiceError("weak_password", "Use uma senha de pelo menos 8 caracteres. Ela não é guardada: sem ela o backup não abre.")
        name = time.strftime("brain-%Y%m%d-%H%M%S.sqlite3.enc")
        dest = os.path.join(self.backup_dir, name)
        os.makedirs(self.backup_dir, exist_ok=True)
        st = att_backup.pack(self, password, dest)        # v2: banco + anexos + manifesto SHA-256, em fluxo
        return {"name": name, "bytes": st["bytes"], "encrypted": True, "version": 2, "attachments": st["attachments"], "missing": st["missing"], "messages_files": st.get("messages", 0)}

    def restore_encrypted(self, name, password, confirm):
        if confirm is not True:
            raise ServiceError("needs_confirmation", "Restaurar substitui as conversas atuais; confirme.")
        if not ENC_RE.match(name or ""):
            raise ServiceError("bad_name", "Nome de backup inválido.")
        src = os.path.join(self.backup_dir, name)
        if not os.path.isfile(src):
            raise ServiceError("not_found", "Backup não encontrado.", 404)
        tmp = os.path.join(self.backup_dir, "restore-tmp.sqlite3")
        staging = os.path.join(self.dir, "attachments.restore")
        shutil.rmtree(staging, ignore_errors=True)
        info = {"attachments_restored": False}
        try:
            if att_backup.is_v2(src):
                try:
                    st = att_backup.unpack_to_staging(self, src, password, staging, tmp, msg_dir=os.path.join(self.backup_dir, "restored-mensagens", time.strftime("%Y%m%d-%H%M%S")))
                except att_backup.BackupError as e:
                    raise ServiceError(e.code, e.message, 400)
                info.update(attachments_restored=True, files=st["files"], missing=st["missing"], messages_restored_to=st.get("messages_dir") or "")
            else:       # v1 (rc ≤ 23): só o banco; os anexos atuais permanecem como estão
                with open(src, "rb") as f:
                    raw = f.read()
                plain = _enc_unpack(raw, password)
                with open(tmp, "wb") as f:
                    f.write(plain)
            safety = _wrap(self.store.restore_from, tmp, os.path.join(self.backup_dir, "safety"))
            if info["attachments_restored"]:
                old = os.path.join(self.backup_dir, "safety", time.strftime("attachments-pre-restore-%Y%m%d-%H%M%S"))
                if os.path.isdir(self.attach_dir):
                    os.replace(self.attach_dir, old)
                os.replace(staging, self.attach_dir)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return {"restored": name, "safety_copy": os.path.basename(safety), **info}

    # ── Brain Connect antigo: cópia NÃO destrutiva da configuração ──
    def backup_legacy_brain_connect(self, legacy_file) -> dict | None:
        """Copia (nunca apaga) o arquivo de configuração do Brain Connect removido. Idempotente; o original fica intacto."""
        try:
            if not legacy_file or not os.path.isfile(legacy_file):
                return None
            d = os.path.join(self.dir, "legacy")
            os.makedirs(d, exist_ok=True)
            dest = os.path.join(d, "brain-connect-config.json.bak")
            if not os.path.exists(dest):
                shutil.copyfile(legacy_file, dest)
            return {"copied_to": dest, "original_kept": legacy_file}
        except OSError:
            return None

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
        text = _wrap(kb.read_doc, b["path"], rel)
        meta, _ = kb.parse_frontmatter(text)
        return {"rel": rel, "text": text, "frontmatter": meta, "links": kb.extract_links(text)}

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
        out = [{"name": f, "bytes": os.path.getsize(os.path.join(self.backup_dir, f)), "encrypted": f.endswith(".enc"),
                "mtime": int(os.path.getmtime(os.path.join(self.backup_dir, f)))}
               for f in os.listdir(self.backup_dir) if BACKUP_RE.match(f) or ENC_RE.match(f)]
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
        title, revises = "", None
        for ln in body.splitlines()[:6]:
            mt = re.match(r"^\s*t[ií]tulo\s*:\s*(.+)$", ln, re.I)
            mr = re.match(r"^\s*revis(?:a|ão|ao)\s*:\s*(P\d[\d.]*)\s*$", ln, re.I)
            if mt and not title:
                title = mt.group(1).strip()[:200]
            if mr and not revises:
                revises = mr.group(1).upper()
        out.append({"objective": obj[:300], "body": body, "title": title, "revises": revises})
    return out


async def run_blocking(fn, *a, **k):
    return await asyncio.to_thread(fn, *a, **k)
