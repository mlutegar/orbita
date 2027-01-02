"""Persistência local (SQLite) do Órbita Brain. Uma conexão curta por operação; WAL; escritas em transação
IMMEDIATE (várias janelas/processos não colidem). Chamadas síncronas: o chamador usa asyncio.to_thread.

Este banco NUNCA vai para o Git. Ele guarda conversas privadas, por isso fica em DATA_DIR/orbita_brain/.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager

from . import prompt_ids

SCHEMA_VERSION = 17
GLOBAL_KEY = "__global__"
MEMORY_KINDS = ("fact", "hypothesis", "decision", "plan", "result", "pending", "context", "preference", "goal", "activity")
MEMORY_STATUS = ("proposed", "active", "done", "rejected", "superseded")
PROMPT_STATUS = ("draft", "ready", "sent", "running", "done", "failed", "cancelled")
MAX_MSG_CHARS = 200_000


class StoreError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _now():
    return time.time()


def dedup_key(text: str) -> str:
    """Chave de deduplicação da memória: texto sem acentos/caixa/pontuação (a mesma informação dita de novo não vira outro registro)."""
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()[:400]


def _id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:16]}"


MIGRATIONS = {
    1: """
    CREATE TABLE conversations(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, kind TEXT NOT NULL,
        title TEXT NOT NULL, engine TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL,
        UNIQUE(project_key, kind));
    CREATE TABLE messages(id TEXT PRIMARY KEY, conv_id TEXT NOT NULL REFERENCES conversations(id),
        seq INTEGER NOT NULL, role TEXT NOT NULL, content TEXT NOT NULL, engine TEXT, model TEXT,
        status TEXT NOT NULL DEFAULT 'ok', sources TEXT, created_at REAL NOT NULL, UNIQUE(conv_id, seq));
    CREATE INDEX idx_msg_conv ON messages(conv_id, seq);
    CREATE TABLE memory(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL,
        status TEXT NOT NULL, source_msg TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL);
    CREATE INDEX idx_mem_proj ON memory(project_key, kind, status);
    CREATE TABLE prompts(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, code TEXT NOT NULL, objective TEXT NOT NULL,
        body TEXT NOT NULL, status TEXT NOT NULL, dependencies TEXT, decisions TEXT, report TEXT, commits TEXT,
        pending TEXT, source_msg TEXT, sha TEXT, rev INTEGER NOT NULL DEFAULT 1, created_at REAL NOT NULL,
        updated_at REAL NOT NULL, UNIQUE(project_key, code));
    CREATE TABLE changelog(id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, entity TEXT NOT NULL,
        entity_id TEXT NOT NULL, action TEXT NOT NULL, before TEXT, after TEXT);
    """,
    3: """
    CREATE TABLE sessions(id TEXT PRIMARY KEY, conv_id TEXT NOT NULL REFERENCES conversations(id), claude_session_id TEXT NOT NULL,
        status TEXT NOT NULL, reason TEXT, cwd TEXT, created_at REAL NOT NULL, ended_at REAL, turns INTEGER NOT NULL DEFAULT 0,
        ctx_tokens INTEGER NOT NULL DEFAULT 0, bootstrapped INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX idx_sess_conv ON sessions(conv_id, status);
    CREATE TABLE checkpoints(id TEXT PRIMARY KEY, conv_id TEXT NOT NULL, project_key TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL,
        status TEXT NOT NULL, upto_seq INTEGER, source TEXT, created_at REAL NOT NULL, published_rel TEXT);
    CREATE INDEX idx_ckpt_conv ON checkpoints(conv_id, created_at);
    CREATE TABLE runs(id TEXT PRIMARY KEY, conv_id TEXT NOT NULL, user_msg_id TEXT, assistant_msg_id TEXT, client_msg_id TEXT,
        status TEXT NOT NULL, engine TEXT, session_id TEXT, started_at REAL NOT NULL, ended_at REAL, error_code TEXT,
        UNIQUE(conv_id, client_msg_id));
    CREATE INDEX idx_runs_conv ON runs(conv_id, status);
    """,
    4: """
    CREATE TABLE attachments(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, conv_id TEXT NOT NULL REFERENCES conversations(id),
        msg_id TEXT, name TEXT NOT NULL, ext TEXT, mime TEXT, size INTEGER NOT NULL, sha256 TEXT NOT NULL, kind TEXT NOT NULL,
        proc TEXT NOT NULL, error TEXT, blob TEXT NOT NULL, text_rel TEXT, text_chars INTEGER NOT NULL DEFAULT 0,
        text_truncated INTEGER NOT NULL DEFAULT 0, search_blob TEXT, meta TEXT, share TEXT NOT NULL DEFAULT 'private', shared_rel TEXT,
        reused_from TEXT, status TEXT NOT NULL DEFAULT 'pending', created_at REAL NOT NULL);
    CREATE INDEX idx_att_conv ON attachments(conv_id, status);
    CREATE INDEX idx_att_proj ON attachments(project_key, created_at);
    CREATE INDEX idx_att_msg ON attachments(msg_id);
    """,
    5: """
    CREATE TABLE prompt_runs(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, code TEXT NOT NULL, prompt_rev INTEGER NOT NULL,
        prompt_sha TEXT NOT NULL, attempt INTEGER NOT NULL, source_msg TEXT, conv_id TEXT, text TEXT NOT NULL, text_sha TEXT NOT NULL,
        cwd TEXT NOT NULL, tab_key TEXT, claude_session_id TEXT, run_msg_id TEXT, state TEXT NOT NULL, error TEXT,
        report_sent_at REAL, created_at REAL NOT NULL, updated_at REAL NOT NULL, UNIQUE(project_key, code, attempt));
    CREATE INDEX idx_pr_proj ON prompt_runs(project_key, code);
    """,
    6: """
    ALTER TABLE attachments ADD COLUMN parent_id TEXT;
    ALTER TABLE attachments ADD COLUMN zip_path TEXT;
    CREATE INDEX idx_att_parent ON attachments(parent_id)
    """,
    7: """
    ALTER TABLE memory ADD COLUMN origin TEXT NOT NULL DEFAULT 'manual';
    ALTER TABLE memory ADD COLUMN conv_id TEXT;
    ALTER TABLE memory ADD COLUMN dedup TEXT;
    CREATE INDEX idx_mem_dedup ON memory(project_key, dedup);
    ALTER TABLE prompts ADD COLUMN conv_id TEXT;
    ALTER TABLE prompts ADD COLUMN title TEXT NOT NULL DEFAULT '';
    ALTER TABLE prompts ADD COLUMN origin TEXT NOT NULL DEFAULT 'manual';
    CREATE TABLE prompt_versions(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, code TEXT NOT NULL, rev INTEGER NOT NULL,
        objective TEXT NOT NULL, body TEXT NOT NULL, sha TEXT, status TEXT, created_at REAL NOT NULL, UNIQUE(project_key, code, rev));
    CREATE TABLE msg_prompts(msg_id TEXT NOT NULL, idx INTEGER NOT NULL, project_key TEXT NOT NULL, code TEXT NOT NULL,
        PRIMARY KEY(msg_id, idx));
    CREATE TABLE user_instructions(scope TEXT NOT NULL, key TEXT NOT NULL, text TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 1,
        updated_at REAL NOT NULL, PRIMARY KEY(scope, key));
    """,
    8: """
    ALTER TABLE prompt_runs ADD COLUMN outcome TEXT;
    ALTER TABLE prompt_runs ADD COLUMN started_at REAL;
    ALTER TABLE prompt_runs ADD COLUMN finished_at REAL;
    ALTER TABLE prompt_runs ADD COLUMN duration_s REAL;
    ALTER TABLE prompt_runs ADD COLUMN model TEXT;
    ALTER TABLE prompt_runs ADD COLUMN tool_count INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE prompt_runs ADD COLUMN report_text TEXT;
    ALTER TABLE prompt_runs ADD COLUMN report_sha TEXT;
    ALTER TABLE prompt_runs ADD COLUMN report_source TEXT;
    ALTER TABLE prompt_runs ADD COLUMN report_complete INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE prompt_runs ADD COLUMN report_state TEXT NOT NULL DEFAULT 'none';
    ALTER TABLE prompt_runs ADD COLUMN report_edited TEXT;
    ALTER TABLE prompt_runs ADD COLUMN return_mode TEXT;
    ALTER TABLE prompt_runs ADD COLUMN auto_analyze INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE prompt_runs ADD COLUMN queued_at REAL;
    ALTER TABLE prompt_runs ADD COLUMN forwarded_at REAL;
    ALTER TABLE prompt_runs ADD COLUMN forward_run_id TEXT;
    ALTER TABLE prompt_runs ADD COLUMN analyzed_at REAL;
    CREATE INDEX idx_pr_report ON prompt_runs(report_state, queued_at)
    """,
    9: """
    ALTER TABLE prompt_runs ADD COLUMN analysis_attempts INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE prompt_runs ADD COLUMN analysis_code TEXT;
    ALTER TABLE prompt_runs ADD COLUMN analysis_error TEXT;
    CREATE TABLE report_attempts(id TEXT PRIMARY KEY, prompt_run_id TEXT NOT NULL, project_key TEXT NOT NULL, conv_id TEXT,
        attempt INTEGER NOT NULL, client_msg_id TEXT, brain_run_id TEXT, state TEXT NOT NULL, code TEXT, error TEXT,
        report_sha TEXT, started_at REAL NOT NULL, ended_at REAL, UNIQUE(prompt_run_id, attempt));
    CREATE INDEX idx_ra_run ON report_attempts(prompt_run_id, attempt);
    CREATE INDEX idx_ra_brain ON report_attempts(brain_run_id)
    """,
    10: """
    CREATE INDEX idx_prompts_sha ON prompts(project_key, sha);
    CREATE INDEX idx_pr_live ON prompt_runs(created_at) WHERE outcome IS NULL;
    CREATE INDEX idx_pr_proj_created ON prompt_runs(project_key, created_at)
    """,
    11: """
    ALTER TABLE prompt_runs ADD COLUMN kind TEXT NOT NULL DEFAULT 'exec';
    ALTER TABLE prompt_runs ADD COLUMN parent_run_id TEXT;
    CREATE INDEX idx_pr_parent ON prompt_runs(parent_run_id)
    """,
    12: """
    ALTER TABLE prompt_runs ADD COLUMN closed_at REAL;
    ALTER TABLE prompt_runs ADD COLUMN closed_reason TEXT
    """,
    13: """
    ALTER TABLE prompt_runs ADD COLUMN stop_reason TEXT;
    ALTER TABLE prompt_runs ADD COLUMN last_activity_at REAL;
    ALTER TABLE prompt_runs ADD COLUMN link_source TEXT;
    ALTER TABLE prompt_runs ADD COLUMN resumed_at REAL;
    ALTER TABLE prompt_runs ADD COLUMN resume_count INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE prompt_runs ADD COLUMN recovered_at REAL;
    ALTER TABLE prompts ADD COLUMN deleted_at REAL;
    ALTER TABLE prompts ADD COLUMN deleted_session TEXT;
    CREATE INDEX idx_pr_sid ON prompt_runs(claude_session_id) WHERE claude_session_id IS NOT NULL;
    CREATE INDEX idx_pr_tab ON prompt_runs(tab_key) WHERE tab_key IS NOT NULL
    """,
    14: """
    CREATE TABLE brain_diagnostics(id TEXT PRIMARY KEY, conv_id TEXT NOT NULL, run_id TEXT, msg_id TEXT, code TEXT NOT NULL,
        text TEXT NOT NULL, created_at REAL NOT NULL);
    CREATE INDEX idx_diag_conv ON brain_diagnostics(conv_id, created_at)
    """,
    15: """
    CREATE TABLE received_results(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, tab_key TEXT, tab_name TEXT, cwd TEXT, scope TEXT NOT NULL,
        source_msg_id TEXT, text TEXT NOT NULL, text_sha TEXT NOT NULL, complete INTEGER NOT NULL DEFAULT 0, redacted INTEGER NOT NULL DEFAULT 0,
        edited INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL, conv_id TEXT, forward_run_id TEXT, analysis_code TEXT, analysis_error TEXT,
        created_at REAL NOT NULL, updated_at REAL NOT NULL, forwarded_at REAL, analyzed_at REAL, UNIQUE(project_key, tab_key, text_sha));
    CREATE INDEX idx_rr_proj ON received_results(project_key, created_at);
    CREATE INDEX idx_rr_fwd ON received_results(forward_run_id) WHERE forward_run_id IS NOT NULL
    """,
    16: """
    ALTER TABLE prompts ADD COLUMN archived INTEGER NOT NULL DEFAULT 0
    """,
    17: """
    ALTER TABLE prompt_runs ADD COLUMN pending_task TEXT;
    ALTER TABLE prompt_runs ADD COLUMN report_updated_at REAL;
    CREATE TABLE report_versions(run_id TEXT NOT NULL, n INTEGER NOT NULL, text TEXT NOT NULL, edited TEXT, source TEXT,
        complete INTEGER NOT NULL DEFAULT 0, status TEXT NOT NULL DEFAULT 'substituída', replaced_at REAL NOT NULL, PRIMARY KEY(run_id, n))
    """,

    2: """
    CREATE TABLE promotions(id TEXT PRIMARY KEY, project_key TEXT NOT NULL, base_id TEXT, source_rel TEXT,
        title TEXT NOT NULL, text TEXT NOT NULL, status TEXT NOT NULL, created_at REAL NOT NULL,
        reviewed_at REAL, target_rel TEXT);
    """,
}


PENDING_LIMIT = 50      # relatórios 'aguardando confirmação' mais recentes que a lista da UI traz (os demais seguem acessíveis por prompt)


class _FifoLock:
    """Exclusão mútua em ORDEM DE CHEGADA (ticket). O `busy_timeout` do SQLite espera por polling com recuo e não é justo: com vários
    escritores no mesmo processo um deles pode ficar segundos sem conseguir a vez (medido no P10.1.12.1). Aqui só um escritor por vez
    ENTRA na transação, na ordem em que pediu; entre processos continua valendo o busy_timeout."""

    def __init__(self):
        self._m = threading.Lock()
        self._q = []
        self._held = False

    def acquire(self):
        with self._m:
            if not self._held and not self._q:
                self._held = True
                return
            ev = threading.Event()
            self._q.append(ev)
        ev.wait()                       # quem libera já deixa `_held=True` para o próximo da fila

    def release(self):
        with self._m:
            if self._q:
                self._q.pop(0).set()
            else:
                self._held = False


class Store:
    _wal_set = False

    def __init__(self, path: str):
        self.path = path
        self._wlock = _FifoLock()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self._migrate()

    # ── conexão ─────────────────────────────────────────────────────────────
    def _connect(self):
        c = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        c.row_factory = sqlite3.Row
        if self._wal_set is False:             # o modo WAL é propriedade do ARQUIVO: basta definir uma vez por processo (cada conexão não repete)
            c.execute("PRAGMA journal_mode=WAL")
            self._wal_set = True
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=15000")
        return c

    @contextmanager
    def tx(self, write=True):
        if write:
            self._wlock.acquire()
        try:
            c = self._connect()
            try:
                c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield c
                c.execute("COMMIT")
            except BaseException:
                try:
                    c.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise
            finally:
                c.close()
        finally:
            if write:
                self._wlock.release()

    def _migrate(self):
        pre = sqlite3.connect(self.path, timeout=15)
        try:
            cur0 = pre.execute("PRAGMA user_version").fetchone()[0]
            if 0 < cur0 < SCHEMA_VERSION:
                self._pre_migration_backup(pre, cur0)      # P10.1.6: cópia consistente ANTES de alterar o esquema
        finally:
            pre.close()
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            cur = c.execute("PRAGMA user_version").fetchone()[0]
            if cur > SCHEMA_VERSION:
                c.execute("ROLLBACK")
                raise StoreError("db_too_new", "Banco criado por versão mais nova do Órbita.")
            for v in range(cur + 1, SCHEMA_VERSION + 1):
                for stmt in [s for s in MIGRATIONS[v].split(";") if s.strip()]:
                    c.execute(stmt)
                c.execute(f"PRAGMA user_version={v}")
            c.execute("COMMIT")
        except StoreError:
            raise
        except BaseException:
            try:
                c.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
        finally:
            c.close()

    def _pre_migration_backup(self, c, cur):
        d = os.path.join(os.path.dirname(self.path), "backups", "pre-migracao")
        os.makedirs(d, exist_ok=True)
        dest = os.path.join(d, time.strftime(f"brain-v{cur}-%Y%m%d-%H%M%S.sqlite3"))
        dst = sqlite3.connect(dest)
        try:
            c.backup(dst)
        finally:
            dst.close()

    def integrity(self) -> bool:
        with self.tx(write=False) as c:
            return c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    @staticmethod
    def _log(c, entity, eid, action, before=None, after=None):
        c.execute("INSERT INTO changelog(at,entity,entity_id,action,before,after) VALUES(?,?,?,?,?,?)",
                  (_now(), entity, eid, action, before, after))

    # ── conversas ───────────────────────────────────────────────────────────
    def get_or_create_conversation(self, project_key: str, title: str, engine: str = "") -> dict:
        kind = "global" if project_key == GLOBAL_KEY else "project"
        with self.tx() as c:
            r = c.execute("SELECT * FROM conversations WHERE project_key=? AND kind=?", (project_key, kind)).fetchone()
            if not r:
                cid = _id("cv")
                t = _now()
                c.execute("INSERT INTO conversations VALUES(?,?,?,?,?,?,?)", (cid, project_key, kind, title[:80], engine, t, t))
                self._log(c, "conversation", cid, "create", None, title)
                r = c.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
            return dict(r)

    def rekey_project(self, old: str, new: str) -> dict:
        """Troca de computador: o projeto mudou de caminho. Move conversas, memória, prompts, checkpoints e
        promoções de `old` para `new` numa transação. Nunca sobrescreve: se `new` já tem conversa, recusa."""
        if old == new or GLOBAL_KEY in (old, new):
            raise StoreError("bad_key", "Chave de projeto inválida.")
        with self.tx() as c:
            if c.execute("SELECT 1 FROM conversations WHERE project_key=?", (new,)).fetchone():
                raise StoreError("exists", "O caminho novo já tem uma conversa; nada foi alterado.")
            n = 0
            for tb in ("conversations", "memory", "prompts", "checkpoints", "promotions", "attachments", "prompt_runs"):
                n += c.execute(f"UPDATE {tb} SET project_key=? WHERE project_key=?", (new, old)).rowcount
            self._log(c, "project", old, "rekey", old, new)
            return {"moved": n}

    # ── execuções de prompt (P10.1.7) ──────────────────────────────────────
    RUN_STATES = ("prepared", "opened", "sent", "completed", "failed", "cancelled")

    def create_prompt_run(self, project_key, code, *, text, cwd, source_msg=None, conv_id=None, force_new=False,
                          return_mode=None, auto_analyze=False, model=None) -> dict:
        """Uma tentativa por (projeto, prompt). Se já existe tentativa viva (preparada/aberta/enviada) devolve-a com `existing`
        — salvo `force_new` (confirmação explícita do usuário). Tudo numa transação IMMEDIATE: clique duplo não cria duas."""
        from .kb import sha256
        with self.tx() as c:
            pr = c.execute("SELECT * FROM prompts WHERE project_key=? AND code=?", (project_key, code)).fetchone()
            if not pr or pr["deleted_at"]:
                raise StoreError("not_found", "Prompt inexistente.")
            rows = [dict(r) for r in c.execute("SELECT id,attempt,state,outcome,kind FROM prompt_runs WHERE project_key=? AND code=? ORDER BY attempt", (project_key, code))]
            live = [r for r in rows if r["kind"] == "exec" and r["state"] in ("prepared", "opened", "sent") and r["outcome"] in (None, "unknown")]
            if live and not force_new:
                return {**dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (live[-1]["id"],)).fetchone()), "existing": True}
            t = _now()
            rid, n = _id("run"), (rows[-1]["attempt"] + 1 if rows else 1)
            c.execute("INSERT INTO prompt_runs(id,project_key,code,prompt_rev,prompt_sha,attempt,source_msg,conv_id,text,text_sha,cwd,"
                      "tab_key,claude_session_id,run_msg_id,state,error,report_sent_at,created_at,updated_at,return_mode,auto_analyze,model)"
                      " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (rid, project_key, code, pr["rev"], pr["sha"], n, source_msg or pr["source_msg"], conv_id, text, sha256(text), cwd,
                       None, None, None, "prepared", None, None, t, t, return_mode, 1 if auto_analyze else 0, model))
            self._log(c, "prompt_run", rid, "create", None, f"{code}#{n}")
            return {**dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()), "existing": False}

    def latest_exec_run(self, project_key, code):
        """Última execução ORIGINAL (não continuação) do prompt que já tem aba/sessão: é o destino de uma instrução de continuidade."""
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE project_key=? AND code=? AND kind='exec' AND tab_key IS NOT NULL "
                          "AND state IN ('sent','completed') ORDER BY attempt DESC LIMIT 1", (project_key, code)).fetchone()
            return dict(r) if r else None

    def find_followup(self, parent_id, source_msg):
        """Continuação mais recente deste cartão (destino + origem = mensagem do Brain + bloco), com o texto que foi de fato enviado (original ou
        editado), em qualquer estado: o cartão a reencontra após recarga/reinício/outro aparelho. Sem origem não há o que reencontrar."""
        if not source_msg:
            return None
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE parent_run_id=? AND kind='followup' AND source_msg=? ORDER BY created_at DESC LIMIT 1",
                          (parent_id, source_msg)).fetchone()
            return dict(r) if r else None

    def create_followup(self, parent_id, *, text, source_msg=None, conv_id=None, return_mode=None, auto_analyze=False) -> dict:
        """Instrução de continuidade para a sessão EXISTENTE do `parent_id`. Não reexecuta o prompt original e não cria aba.
        Idempotente: mesma instrução (texto idêntico, mesma origem, mesmo destino) ainda viva → devolve a mesma, `existing`."""
        from .kb import sha256
        with self.tx() as c:
            par = c.execute("SELECT * FROM prompt_runs WHERE id=?", (parent_id,)).fetchone()
            if not par or par["kind"] != "exec":
                raise StoreError("not_found", "Execução de destino inexistente.")
            if not par["tab_key"]:
                raise StoreError("no_target", "O prompt de destino ainda não tem aba/sessão.")
            th = sha256(text)
            dup = c.execute("SELECT * FROM prompt_runs WHERE parent_run_id=? AND kind='followup' AND text_sha=? AND COALESCE(source_msg,'')=? "
                            "AND state IN ('prepared','opened','sent') AND outcome IS NULL ORDER BY created_at DESC LIMIT 1",
                            (parent_id, th, source_msg or "")).fetchone()
            if dup:
                return {**dict(dup), "existing": True}
            n = (c.execute("SELECT MAX(attempt) FROM prompt_runs WHERE project_key=? AND code=?", (par["project_key"], par["code"])).fetchone()[0] or 0) + 1
            t = _now()
            rid = _id("run")
            c.execute("INSERT INTO prompt_runs(id,project_key,code,prompt_rev,prompt_sha,attempt,source_msg,conv_id,text,text_sha,cwd,"
                      "tab_key,claude_session_id,run_msg_id,state,error,report_sent_at,created_at,updated_at,return_mode,auto_analyze,model,kind,parent_run_id)"
                      " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (rid, par["project_key"], par["code"], par["prompt_rev"], par["prompt_sha"], n, source_msg, conv_id, text, th, par["cwd"],
                       par["tab_key"], par["claude_session_id"], None, "prepared", None, None, t, t, return_mode, 1 if auto_analyze else 0, par["model"],
                       "followup", parent_id))
            self._log(c, "prompt_run", rid, "create_followup", None, f"{par['code']}#{n}")
            return {**dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()), "existing": False}

    def get_prompt_run(self, rid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            return dict(r) if r else None

    def list_prompt_runs(self, project_key, code=None) -> list[dict]:
        with self.tx(write=False) as c:
            if code:
                q = c.execute("SELECT * FROM prompt_runs WHERE project_key=? AND code=? ORDER BY attempt", (project_key, code))
            else:
                q = c.execute("SELECT * FROM prompt_runs WHERE project_key=? ORDER BY created_at", (project_key,))
            return [dict(r) for r in q]

    # colunas LEVES: a lista da UI nunca precisa do texto do prompt nem do relatório (só do tamanho); o texto sai por consulta própria
    _RUN_LIGHT = ("id,project_key,code,prompt_rev,prompt_sha,attempt,source_msg,conv_id,text_sha,cwd,tab_key,claude_session_id,run_msg_id,state,error,"
                  "report_sent_at,created_at,updated_at,pending_task,report_updated_at,outcome,started_at,finished_at,duration_s,model,tool_count,report_sha,report_source,report_complete,"
                  "closed_at,closed_reason,stop_reason,last_activity_at,link_source,resumed_at,resume_count,recovered_at,report_state,return_mode,auto_analyze,queued_at,forwarded_at,forward_run_id,analyzed_at,analysis_attempts,analysis_code,analysis_error,kind,parent_run_id,"
                  "(report_text IS NOT NULL AND TRIM(report_text)<>'') AS _has_report,"
                  "LENGTH(COALESCE(NULLIF(report_edited,''),report_text,'')) AS _report_len,(report_edited IS NOT NULL AND report_edited<>'') AS _is_edited")

    def list_prompt_runs_light(self, project_key, code=None, limit=None) -> list[dict]:
        """Lista para a interface: sem `text`/`report_text`/`report_edited`. `limit` = só as mais recentes, MAS execuções vivas ou com
        relatório pendente/em análise/falha de análise sempre entram (nada que exija ação some da tela)."""
        with self.tx(write=False) as c:
            if code:
                q = c.execute(f"SELECT {self._RUN_LIGHT} FROM prompt_runs WHERE project_key=? AND code=? ORDER BY attempt", (project_key, code))
                return [dict(r) for r in q]
            if not limit:
                return [dict(r) for r in c.execute(f"SELECT {self._RUN_LIGHT} FROM prompt_runs WHERE project_key=? ORDER BY created_at", (project_key,))]
            q = c.execute(
                f"SELECT {self._RUN_LIGHT} FROM prompt_runs WHERE project_key=? AND (id IN (SELECT id FROM prompt_runs WHERE project_key=? ORDER BY created_at DESC LIMIT ?)"
                " OR outcome IS NULL OR report_state IN ('queued','forwarding','forwarded','analysis_failed','analysis_cancelled','analysis_uncertain')"
                " OR id IN (SELECT id FROM prompt_runs WHERE project_key=? AND report_state='pending_review' ORDER BY created_at DESC LIMIT ?))"
                " ORDER BY created_at", (project_key, project_key, int(limit), project_key, PENDING_LIMIT))
            return [dict(r) for r in q]

    def list_prompt_runs_page(self, project_key, *, limit=None, cursor=None, report_state=None) -> dict:
        """P10.1.12.2: histórico de execuções paginado, MAIS RECENTES primeiro (created_at, id). Cursor opaco = chave do último item entregue;
        execuções novas (mais recentes que o início da navegação) não deslocam as páginas seguintes. Colunas leves."""
        try:
            limit = int(limit) if limit not in (None, "") else self.PAGE_DEFAULT
        except (TypeError, ValueError):
            raise StoreError("bad_limit", "Limite inválido.")
        limit = max(1, min(limit, self.PAGE_MAX))
        if report_state and report_state not in self.REPORT_STATES:
            raise StoreError("bad_state", "Estado de relatório inválido.")
        where, args = "project_key=?", [project_key]
        if report_state:
            where += " AND report_state=?"
            args.append(report_state)
        with self.tx(write=False) as c:
            total = c.execute(f"SELECT COUNT(*) FROM prompt_runs WHERE {where}", args).fetchone()[0]
            if cursor:
                try:
                    import base64
                    ca, cid = json.loads(base64.urlsafe_b64decode(str(cursor) + "=" * (-len(str(cursor)) % 4)).decode())
                    ca, cid = float(ca), str(cid)
                except Exception:
                    raise StoreError("bad_cursor", "Cursor inválido; recarregue a lista.")
                where += " AND (created_at<? OR (created_at=? AND id<?))"
                args += [ca, ca, cid]
            rows = [dict(r) for r in c.execute(f"SELECT {self._RUN_LIGHT} FROM prompt_runs WHERE {where} ORDER BY created_at DESC, id DESC LIMIT ?", (*args, limit + 1))]
        more = len(rows) > limit
        rows = rows[:limit]
        return {"items": rows, "next_cursor": self.encode_cursor([rows[-1]["created_at"], rows[-1]["id"]]) if (more and rows) else None,
                "has_more": more, "total": total, "limit": limit}

    def count_prompt_runs(self, project_key) -> int:
        with self.tx(write=False) as c:
            return c.execute("SELECT COUNT(*) FROM prompt_runs WHERE project_key=?", (project_key,)).fetchone()[0]

    def prompt_codes(self, project_key) -> list[str]:
        with self.tx(write=False) as c:
            return [r[0] for r in c.execute("SELECT code FROM prompts WHERE project_key=?", (project_key,))]

    def prompt_shas(self, project_key) -> dict:
        with self.tx(write=False) as c:
            return {r[0]: r[1] for r in c.execute("SELECT code, sha FROM prompts WHERE project_key=?", (project_key,))}

    def update_prompt_run(self, rid, **f) -> dict:
        allowed = {"tab_key", "claude_session_id", "run_msg_id", "state", "error", "report_sent_at", "model", "started_at", "tool_count",
               "stop_reason", "last_activity_at", "link_source", "resumed_at", "resume_count", "recovered_at"}
        if set(f) - allowed:
            raise StoreError("bad_field", "Campo não editável.")
        if "state" in f and f["state"] not in self.RUN_STATES:
            raise StoreError("bad_state", "Estado inválido.")
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Execução inexistente.")
            if f:
                keys = ", ".join(f"{k}=?" for k in f)
                c.execute(f"UPDATE prompt_runs SET {keys}, updated_at=? WHERE id=?", (*f.values(), _now(), rid))
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone())


    # ── P10.1.33: vínculo projeto/prompt/execução/aba/sessão e recuperação (tudo transacional e idempotente) ──
    OPEN_OUTCOMES = (None, "unknown")

    def runs_to_reconcile(self, project_key=None, limit=200) -> list[dict]:
        """Execuções SEM desfecho concreto (ainda abertas ou 'desconhecido'), não encerradas pelo usuário, já enviadas/abertas. Colunas leves."""
        q = (f"SELECT {self._RUN_LIGHT} FROM prompt_runs WHERE kind IN ('exec','followup') AND (outcome IS NULL OR outcome='unknown') AND closed_at IS NULL"
             " AND state IN ('opened','sent')" + (" AND project_key=?" if project_key else "") + " ORDER BY created_at DESC LIMIT ?")
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute(q, ((project_key, int(limit)) if project_key else (int(limit),)))]

    def bind_session_to_tab(self, tab_key, sid) -> list[dict]:
        """O Claude Code emitiu o ID da sessão da aba: grava-o nas execuções abertas desta aba que ainda não o têm (uma transação, idempotente)."""
        if not tab_key or not sid:
            return []
        with self.tx() as c:
            ids = [r[0] for r in c.execute("SELECT id FROM prompt_runs WHERE tab_key=? AND (claude_session_id IS NULL OR claude_session_id='')"
                                           " AND (outcome IS NULL OR outcome='unknown') AND state IN ('opened','sent')", (tab_key,))]
            for rid in ids:
                c.execute("UPDATE prompt_runs SET claude_session_id=?, updated_at=? WHERE id=?", (sid, _now(), rid))
            return [dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()) for rid in ids]

    def active_run_for_tab(self, tab_key):
        """Execução ainda sem desfecho concreto, ligada a esta aba (a mais recente). Usada quando uma sessão retomada conclui."""
        if not tab_key:
            return None
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE tab_key=? AND (outcome IS NULL OR outcome='unknown') AND closed_at IS NULL"
                          " AND state IN ('opened','sent') ORDER BY created_at DESC LIMIT 1", (tab_key,)).fetchone()
            return dict(r) if r else None

    def runs_by_session(self, sid, *, open_only=True) -> list[dict]:
        if not sid:
            return []
        q = "SELECT * FROM prompt_runs WHERE claude_session_id=?" + (" AND (outcome IS NULL OR outcome='unknown') AND closed_at IS NULL" if open_only else "") + " ORDER BY created_at DESC"
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute(q, (sid,))]

    def rebind_run(self, rid, *, tab_key=None, sid=None, source="reconcile", resumed=False) -> dict:
        """Refaz o vínculo da MESMA execução (nunca cria outra). Só preenche o que falta, ou troca a aba quando a sessão é a mesma."""
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Execução inexistente.")
            f = {}
            if tab_key and r["tab_key"] != tab_key:
                f["tab_key"] = tab_key
            if sid and not r["claude_session_id"]:
                f["claude_session_id"] = sid
            if resumed:
                f["resumed_at"] = _now()
                f["resume_count"] = (r["resume_count"] or 0) + 1
            if f:
                f["link_source"] = source
                f["updated_at"] = _now()
                c.execute("UPDATE prompt_runs SET " + ", ".join(f"{k}=?" for k in f) + " WHERE id=?", [*f.values(), rid])
                self._log(c, "prompt_run", rid, "rebind", None, source)
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone())

    def mark_stop(self, rid, reason, last_activity=None):
        """Motivo da parada (só preenche se ainda não houver um) e última atividade conhecida (só avança)."""
        with self.tx() as c:
            c.execute("UPDATE prompt_runs SET stop_reason=COALESCE(NULLIF(stop_reason,''),?), "
                      "last_activity_at=CASE WHEN ? IS NOT NULL AND (last_activity_at IS NULL OR ?>last_activity_at) THEN ? ELSE last_activity_at END WHERE id=?",
                      (reason, last_activity, last_activity, last_activity, rid))

    def recover_report(self, rid, text, *, complete_by_transcript, source="transcript_recovered") -> tuple[dict | None, bool]:
        """Grava o relatório RECUPERADO da transcrição local (comparação-e-troca: só se a execução ainda não tem relatório; repetir não muda nada).
        Se a transcrição prova o término normal do agente (end_turn) o desfecho vira 'done' (relatório INCOMPLETO, rótulo de recuperado);
        caso contrário o desfecho continua 'desconhecido' e o relatório fica disponível como parcial. Devolve (run, mudou)."""
        from .kb import sha256
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                return None, False
            r = dict(r)
            if (r.get("report_text") or "").strip() or r["outcome"] not in (None, "unknown"):
                return r, False
            now = _now()
            f = {"report_text": text, "report_sha": sha256(text), "report_source": source, "report_complete": 0,
                 "report_state": "available", "recovered_at": now, "updated_at": now}
            if complete_by_transcript:
                f.update(outcome="done", state="completed", finished_at=r["finished_at"] or now,
                         started_at=r["started_at"] or r["created_at"], stop_reason="recovered_from_transcript")
                f["duration_s"] = max(0.0, f["finished_at"] - f["started_at"])
            c.execute("UPDATE prompt_runs SET " + ", ".join(f"{k}=?" for k in f) + " WHERE id=?", [*f.values(), rid])
            self._log(c, "prompt_run", rid, "recover_report", None, source)
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()), True

    # ── P10.1.35: "Enviar ao Brain" a partir da aba técnica ─────────────────────────────────────────────────────────────────────
    def runs_for_tab(self, tab_key, sid=None) -> list[dict]:
        """Execuções (exec/continuação) ligadas a esta aba OU à sessão do Claude dela (retomada em outra aba); a mais recente primeiro. Só IDs persistentes."""
        if not tab_key and not sid:
            return []
        with self.tx(write=False) as c:
            rows = c.execute("SELECT * FROM prompt_runs WHERE ((tab_key=? AND ? IS NOT NULL) OR (claude_session_id=? AND ? IS NOT NULL))"
                             " AND kind IN ('exec','followup') ORDER BY created_at DESC LIMIT 8", (tab_key, tab_key, sid, sid)).fetchall()
            return [dict(r) for r in rows]

    def attach_tab_report(self, rid, text, *, edited=None, complete=False, source="tab_send") -> tuple[dict | None, bool]:
        """Vincula à execução o texto enviado da aba (comparação-e-troca: só se a execução ainda NÃO tem relatório; repetir não muda nada).
        `complete` = o texto vem da resposta final do agente (aba ociosa, última resposta). Só então, e só se a execução não tem desfecho
        concreto, o desfecho vira 'done' ("Concluído com relatório"). Trecho parcial NUNCA conclui. Desfecho já concreto (done/failed/cancelled) não muda."""
        from .kb import sha256
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                return None, False
            r = dict(r)
            if (r.get("report_text") or "").strip():
                return r, False
            now = _now()
            done_now = bool(complete) and r["outcome"] in (None, "unknown")
            will_done = done_now or (bool(complete) and r["outcome"] == "done")
            f = {"report_text": text, "report_sha": sha256(text), "report_source": source, "report_complete": 1 if will_done else 0, "updated_at": now,
                 "report_state": "pending_review" if (will_done and r["return_mode"] == "review") else "available"}
            if edited and edited != text:
                f["report_edited"] = edited
            if done_now:
                f.update(outcome="done", state="completed", finished_at=r["finished_at"] or now, started_at=r["started_at"] or r["created_at"], stop_reason="report_from_tab")
                f["duration_s"] = max(0.0, f["finished_at"] - f["started_at"])
            c.execute("UPDATE prompt_runs SET " + ", ".join(f"{k}=?" for k in f) + " WHERE id=?", [*f.values(), rid])
            self._log(c, "prompt_run", rid, "attach_tab_report", None, f"{source}:{'final' if complete else 'partial'}")
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()), True

    RECEIVED_STATES = ("received", "forwarding", "forwarded", "analyzed", "analysis_failed", "analysis_cancelled", "analysis_uncertain", "dismissed")

    def received_create(self, *, project_key, tab_key, tab_name, cwd, scope, source_msg_id, text, text_sha, complete, redacted, edited) -> tuple[dict, bool]:
        """Resultado recebido SEM vínculo com execução. Idempotente por (projeto, aba, conteúdo): repetir devolve o existente (created=False)."""
        with self.tx() as c:
            r = c.execute("SELECT * FROM received_results WHERE project_key=? AND tab_key IS ? AND text_sha=?", (project_key, tab_key, text_sha)).fetchone()
            if r:
                return dict(r), False
            now, rid = _now(), _id("rr")
            c.execute("INSERT INTO received_results(id,project_key,tab_key,tab_name,cwd,scope,source_msg_id,text,text_sha,complete,redacted,edited,state,created_at,updated_at)"
                      " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (rid, project_key, tab_key, (tab_name or "")[:120], cwd or "", scope, source_msg_id, text, text_sha,
                                                                   1 if complete else 0, 1 if redacted else 0, 1 if edited else 0, "received", now, now))
            self._log(c, "received_result", rid, "create", None, scope)
            return dict(c.execute("SELECT * FROM received_results WHERE id=?", (rid,)).fetchone()), True

    def received_get(self, rid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM received_results WHERE id=?", (rid,)).fetchone()
            return dict(r) if r else None

    def received_list(self, project_key, limit=40) -> list[dict]:
        with self.tx(write=False) as c:
            rows = c.execute("SELECT * FROM received_results WHERE project_key=? AND state!='dismissed' ORDER BY created_at DESC LIMIT ?", (project_key, limit)).fetchall()
            return [dict(r) for r in rows][::-1]

    def received_cas(self, rid, from_states, to_state, **fields):
        if to_state not in self.RECEIVED_STATES:
            raise StoreError("bad_state", "Estado inválido.")
        ok = {"conv_id", "forward_run_id", "analysis_code", "analysis_error", "forwarded_at", "analyzed_at"}
        if set(fields) - ok:
            raise StoreError("bad_field", "Campo não editável.")
        with self.tx() as c:
            r = c.execute("SELECT state FROM received_results WHERE id=?", (rid,)).fetchone()
            if not r or r["state"] not in from_states:
                return None
            fields = {**fields, "state": to_state, "updated_at": _now()}
            c.execute("UPDATE received_results SET " + ", ".join(f"{k}=?" for k in fields) + " WHERE id=?", [*fields.values(), rid])
            return dict(c.execute("SELECT * FROM received_results WHERE id=?", (rid,)).fetchone())

    def received_by_forward(self, forward_run_id):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM received_results WHERE forward_run_id=?", (forward_run_id,)).fetchone()
            return dict(r) if r else None

    # ── exclusão segura de prompt (marca; nunca apaga versões, execuções, relatórios nem transcrições) ──
    def delete_prompt(self, project_key, code, *, session="keep") -> dict:
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompts WHERE project_key=? AND code=?", (project_key, code)).fetchone()
            if not r:
                raise StoreError("not_found", "Prompt inexistente.")
            if not r["deleted_at"]:
                now = _now()
                c.execute("UPDATE prompts SET deleted_at=?, deleted_session=?, updated_at=? WHERE id=?", (now, session, now, r["id"]))
                self._log(c, "prompt", r["id"], "delete", None, f"session={session}")
            return dict(c.execute("SELECT * FROM prompts WHERE id=?", (r["id"],)).fetchone())

    def deleted_prompt_codes(self, project_key) -> set:
        with self.tx(write=False) as c:
            return {r[0] for r in c.execute("SELECT code FROM prompts WHERE project_key=? AND deleted_at IS NOT NULL", (project_key,))}

    # ── P10.1.41: arquivar tira o prompt da faixa de pendentes; texto, versões, execuções e `rev` ficam intactos ──
    def set_prompt_archived(self, project_key, code, archived: bool) -> dict:
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompts WHERE project_key=? AND code=? AND deleted_at IS NULL", (project_key, code)).fetchone()
            if not r:
                raise StoreError("not_found", "Prompt inexistente.")
            c.execute("UPDATE prompts SET archived=? WHERE id=?", (1 if archived else 0, r["id"]))
            self._log(c, "prompt", r["id"], "archive" if archived else "restore", None, code)
            return dict(c.execute("SELECT * FROM prompts WHERE id=?", (r["id"],)).fetchone())

    # ── P10.1.24: encerramento pelo usuário (≠ desfecho do processo). Só marca; sessão, histórico, relatório e versões ficam intactos ──
    def close_prompt_run(self, rid, reason="user"):
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Execução inexistente.")
            if r["closed_at"] is None:
                now = _now()
                c.execute("UPDATE prompt_runs SET closed_at=?, closed_reason=?, updated_at=? WHERE id=?", (now, (reason or "user")[:40], now, rid))
                self._log(c, "prompt_run", rid, "close", None, reason)
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone())

    def reopen_prompt_run(self, rid):
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Execução inexistente.")
            if r["closed_at"] is not None:
                c.execute("UPDATE prompt_runs SET closed_at=NULL, closed_reason=NULL, updated_at=? WHERE id=?", (_now(), rid))
                self._log(c, "prompt_run", rid, "reopen", None, None)
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone())

    # ── P10.1.12: conclusão da execução e retorno do relatório (tudo idempotente, por comparação-e-troca) ──
    REPORT_STATES = ("none", "available", "pending_review", "queued", "forwarding", "forwarded", "analyzed", "dismissed",
                     "analysis_failed", "analysis_cancelled", "analysis_uncertain")      # P10.1.12.1: análise ≠ execução técnica
    RETRY_STATES = ("analysis_failed", "analysis_cancelled", "analysis_uncertain")
    OUTCOMES = ("done", "failed", "cancelled", "unknown")

    def finalize_prompt_run(self, rid, *, outcome, report=None, source=None, complete=False, started_at=None, finished_at=None,
                            model=None, tool_count=0):
        """Registra o fim REAL da execução. Eventos duplicados/fora de ordem não mudam nada: o primeiro desfecho concreto vence;
        'unknown' (marcado na recuperação) pode ser corrigido por um desfecho concreto tardio. Devolve (run, mudou)."""
        from .kb import sha256
        if outcome not in self.OUTCOMES:
            raise StoreError("bad_outcome", "Desfecho inválido.")
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                return None, False
            r = dict(r)
            if r["outcome"] not in (None, "unknown") or (r["outcome"] == "unknown" and outcome == "unknown"):
                return r, False
            now = _now()
            fin = finished_at or now
            st = started_at or r["started_at"] or r["created_at"]
            rep = report if isinstance(report, str) and report.strip() else None
            f = {"outcome": outcome, "finished_at": fin, "started_at": st, "duration_s": max(0.0, fin - st), "tool_count": int(tool_count or 0),
                 "state": {"done": "completed", "failed": "failed", "cancelled": "cancelled"}.get(outcome, r["state"]), "updated_at": now}
            if model:
                f["model"] = model
            if outcome == "failed" and not r["error"]:
                f["error"] = "a execução terminou com falha"
            if rep is not None and r["report_state"] in ("none", "available", "pending_review"):
                f.update(report_text=rep, report_sha=sha256(rep), report_source=source or "result", report_complete=1 if (complete and outcome == "done") else 0)
                f["report_state"] = "pending_review" if (outcome == "done" and r["return_mode"] == "review" and complete) else "available"
            if outcome != "unknown" and "pending_task" in r:        # P10.1.45: 'unknown' preserva a marca de trabalho pendente (= "incompleto")
                f["pending_task"] = None
            c.execute("UPDATE prompt_runs SET " + ", ".join(f"{k}=?" for k in f) + " WHERE id=?", [*f.values(), rid])
            self._log(c, "prompt_run", rid, "finalize", None, outcome)
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()), True

    # ── P10.1.45: trabalho pendente, substituição do relatório e envio com prazo ────────────────────────────────────────────────
    def set_pending(self, rid, task) -> dict | None:
        """Marca (texto) ou limpa (None) o trabalho pendente de uma execução ainda sem desfecho concreto. None se nada mudou."""
        task = (task or "")[:200] or None
        with self.tx() as c:
            r = c.execute("SELECT outcome, pending_task FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r or r["outcome"] not in (None, "unknown") or r["pending_task"] == task:
                return None
            c.execute("UPDATE prompt_runs SET pending_task=?, updated_at=? WHERE id=?", (task, _now(), rid))
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone())

    def ignore_bg_task(self, rid, task_id, description) -> None:
        """P10.1.48: o usuário escolheu não esperar esta tarefa (registro no `changelog`; idempotente)."""
        after = json.dumps({"task_id": task_id, "description": (description or "")[:120]}, ensure_ascii=False)
        with self.tx() as c:
            seen = c.execute("SELECT after FROM changelog WHERE entity='prompt_run' AND entity_id=? AND action='ignore_bg'", (rid,)).fetchall()
            if not any(json.loads(r[0]).get("task_id") == task_id for r in seen):
                self._log(c, "prompt_run", rid, "ignore_bg", None, after)
        self._bg_ignored = None

    def ignored_bg_tasks(self, rid) -> list[str]:
        cache = getattr(self, "_bg_ignored", None)
        if cache is None:            # uma leitura só: `changelog` não tem índice e a lista pergunta por execução
            cache = {}
            with self.tx(write=False) as c:
                for r in c.execute("SELECT entity_id, after FROM changelog WHERE entity='prompt_run' AND action='ignore_bg' ORDER BY id"):
                    cache.setdefault(r[0], []).append(json.loads(r[1]).get("description") or "tarefa")
            self._bg_ignored = cache
        return list(cache.get(rid) or [])

    def replace_report(self, rid, text, *, source, complete) -> tuple[dict | None, bool]:
        """A sessão continuou depois de uma captura: a NOVA resposta final substitui o relatório; a anterior fica em `report_versions`.
        Idempotente pelo conteúdo. Nunca envia nada ao Brain (o usuário decide)."""
        from .kb import sha256
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r:
                return None, False
            r = dict(r)
            old = r.get("report_text") or ""
            if not (text or "").strip() or r["outcome"] == "cancelled" or r.get("report_sha") == sha256(text):
                return r, False
            now = _now()
            f = {"report_text": text, "report_sha": sha256(text), "report_source": source, "report_complete": 1 if complete else 0,
                 "report_edited": None, "updated_at": now, "pending_task": None}
            if r["outcome"] != "done" and complete:
                f.update(outcome="done", state="completed", error=None, finished_at=now,
                         started_at=r["started_at"] or r["created_at"])
                f["duration_s"] = max(0.0, now - f["started_at"])
            if old.strip():
                f["report_updated_at"] = now
                n = (c.execute("SELECT MAX(n) FROM report_versions WHERE run_id=?", (rid,)).fetchone()[0] or 0) + 1
                c.execute("INSERT INTO report_versions(run_id,n,text,edited,source,complete,replaced_at) VALUES(?,?,?,?,?,?,?)",
                          (rid, n, old, r.get("report_edited"), r.get("report_source"), r.get("report_complete") or 0, now))
            if r["report_state"] not in ("queued", "forwarding"):      # fila/envio em curso leem o texto novo; não mexe no estado
                f["report_state"] = "pending_review" if (r["return_mode"] == "review" and complete) else "available"
            c.execute("UPDATE prompt_runs SET " + ", ".join(f"{k}=?" for k in f) + " WHERE id=?", [*f.values(), rid])
            self._log(c, "prompt_run", rid, "replace_report", None, source)
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone()), True

    def report_versions(self, rid) -> list[dict]:
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM report_versions WHERE run_id=? ORDER BY n", (rid,))]

    def unsent_runs(self, since_ts, before_ts) -> list[dict]:
        """Preparadas/abertas e paradas há mais que o prazo. `since_ts`: só as deste processo (antigas não são reclassificadas)."""
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute(
                "SELECT * FROM prompt_runs WHERE outcome IS NULL AND closed_at IS NULL AND state IN ('prepared','opened') "
                "AND created_at>=? AND updated_at<?", (since_ts, before_ts))]

    def fail_before_start(self, rid, cause, from_states=("prepared", "opened")) -> dict | None:
        """Transição atômica para 'Falhou antes de começar'. None se a execução já andou."""
        with self.tx() as c:
            r = c.execute("SELECT state, outcome FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r or r["outcome"] is not None or r["state"] not in from_states:
                return None
            c.execute("UPDATE prompt_runs SET state='failed', error=?, stop_reason='before_start', started_at=NULL, updated_at=? WHERE id=?",
                      ((cause or "causa desconhecida")[:300], _now(), rid))
            self._log(c, "prompt_run", rid, "fail_before_start", None, (cause or "")[:100])
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone())

    def report_cas(self, rid, from_states, to_state, bump_attempt=0, **fields):
        """Transição atômica do estado do relatório. None se o estado atual não está em `from_states` (outra janela/chamada já agiu)."""
        if to_state not in self.REPORT_STATES:
            raise StoreError("bad_state", "Estado de relatório inválido.")
        ok = {"report_edited", "queued_at", "forwarded_at", "forward_run_id", "analyzed_at", "report_sent_at", "report_text", "report_sha",
              "report_source", "report_complete", "error", "analysis_code", "analysis_error"}
        if set(fields) - ok:
            raise StoreError("bad_field", "Campo não editável.")
        with self.tx() as c:
            r = c.execute("SELECT report_state FROM prompt_runs WHERE id=?", (rid,)).fetchone()
            if not r or r["report_state"] not in from_states:
                return None
            fields = {**fields, "report_state": to_state, "updated_at": _now()}
            inc = f", analysis_attempts=MAX(0, analysis_attempts+{int(bump_attempt)})" if bump_attempt else ""
            c.execute("UPDATE prompt_runs SET " + ", ".join(f"{k}=?" for k in fields) + inc + " WHERE id=?", [*fields.values(), rid])
            return dict(c.execute("SELECT * FROM prompt_runs WHERE id=?", (rid,)).fetchone())

    # tentativas de análise (histórico por relatório; nunca apagado)
    def attempt_start(self, run, attempt, conv_id, client_msg_id, report_sha):
        with self.tx() as c:
            c.execute("INSERT OR REPLACE INTO report_attempts(id,prompt_run_id,project_key,conv_id,attempt,client_msg_id,state,report_sha,started_at)"
                      " VALUES(?,?,?,?,?,?,?,?,?)", (_id("ra"), run, "", conv_id, attempt, client_msg_id, "sending", report_sha, _now()))
            c.execute("UPDATE report_attempts SET project_key=(SELECT project_key FROM prompt_runs WHERE id=?) WHERE prompt_run_id=? AND attempt=?", (run, run, attempt))

    def attempt_set(self, run, attempt, **f):
        ok = {"brain_run_id", "state", "code", "error", "ended_at"}
        if set(f) - ok:
            raise StoreError("bad_field", "Campo não editável.")
        if not f:
            return
        with self.tx() as c:
            c.execute("UPDATE report_attempts SET " + ", ".join(f"{k}=?" for k in f) + " WHERE prompt_run_id=? AND attempt=?", [*f.values(), run, attempt])

    def attempts_list(self, run):
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM report_attempts WHERE prompt_run_id=? ORDER BY attempt", (run,))]

    def forwarded_runs(self):
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM prompt_runs WHERE report_state='forwarded'")]

    def get_run(self, rid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            return dict(r) if r else None

    def orphan_runs(self, before_ts):
        """Execuções enviadas, sem desfecho, criadas antes de `before_ts` (o processo atual nasceu depois): ninguém mais as executa."""
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT id FROM prompt_runs WHERE outcome IS NULL AND state IN ('opened','sent') AND created_at<?", (before_ts,))]

    def next_queued_report(self, conv_id=None):
        with self.tx(write=False) as c:
            q = "SELECT * FROM prompt_runs WHERE report_state='queued'" + (" AND conv_id=?" if conv_id else "") + " ORDER BY queued_at, created_at LIMIT 1"
            r = c.execute(q, (conv_id,) if conv_id else ()).fetchone()
            return dict(r) if r else None

    def run_by_client_id(self, conv_id, client_msg_id):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM runs WHERE conv_id=? AND client_msg_id=?", (conv_id, client_msg_id)).fetchone()
            return dict(r) if r else None

    def run_by_forward(self, forward_run_id):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM prompt_runs WHERE forward_run_id=?", (forward_run_id,)).fetchone()
            return dict(r) if r else None

    def stale_forwarding(self, older_than):
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM prompt_runs WHERE report_state='forwarding' AND updated_at<?", (older_than,))]

    def get_conversation(self, cid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
            return dict(r) if r else None

    def set_conversation_engine(self, cid, engine):
        with self.tx() as c:
            c.execute("UPDATE conversations SET engine=?, updated_at=? WHERE id=?", (engine, _now(), cid))

    # ── sessões internas do motor, checkpoints e execuções (P10.1.1) ─────────
    def active_session(self, cid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM sessions WHERE conv_id=? AND status='active' ORDER BY created_at DESC LIMIT 1", (cid,)).fetchone()
            return dict(r) if r else None

    def new_session(self, cid, claude_sid, cwd, reason="first") -> dict:
        with self.tx() as c:
            c.execute("UPDATE sessions SET status='retired', ended_at=?, reason=COALESCE(reason,'replaced') WHERE conv_id=? AND status='active'", (_now(), cid))
            sid = _id("ss")
            c.execute("INSERT INTO sessions(id,conv_id,claude_session_id,status,reason,cwd,created_at) VALUES(?,?,?,?,?,?,?)",
                      (sid, cid, claude_sid, "active", reason, cwd, _now()))
            self._log(c, "session", sid, "create", None, reason)
            return dict(c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone())

    def update_session(self, sid, **f):
        allowed = {"turns", "ctx_tokens", "bootstrapped", "claude_session_id"}
        f = {k: v for k, v in f.items() if k in allowed}
        if f:
            with self.tx() as c:
                c.execute("UPDATE sessions SET " + ", ".join(f"{k}=?" for k in f) + " WHERE id=?", [*f.values(), sid])

    def retire_session(self, sid, status, reason):
        with self.tx() as c:
            c.execute("UPDATE sessions SET status=?, reason=?, ended_at=? WHERE id=?", (status, reason, _now(), sid))
            self._log(c, "session", sid, status, None, reason)

    # ── P10.1.34: diagnósticos de erro interno (texto já redigido, sem conteúdo de conversa) ──────────────────────
    def add_diagnostic(self, cid, run_id, msg_id, code, text) -> dict:
        with self.tx() as c:
            did = _id("dg")
            t = _now()
            c.execute("INSERT INTO brain_diagnostics VALUES(?,?,?,?,?,?,?)", (did, cid, run_id, msg_id, code, text[:6000], t))
            return {"id": did, "conv_id": cid, "run_id": run_id, "msg_id": msg_id, "code": code, "text": text[:6000], "created_at": t}

    def get_diagnostic(self, cid, did):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM brain_diagnostics WHERE conv_id=? AND id=?", (cid, did)).fetchone()
            return dict(r) if r else None

    def get_diagnostic_by_code(self, cid, code):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM brain_diagnostics WHERE conv_id=? AND code=? ORDER BY created_at DESC LIMIT 1", (cid, code)).fetchone()
            return dict(r) if r else None

    def recent_internal_failures(self, cid, n=2) -> list[dict]:
        """Os últimos `n` desfechos de execução (mais recente primeiro), para detectar falhas repetidas."""
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT id,status,error_code,ended_at FROM runs WHERE conv_id=? AND status!='running' ORDER BY started_at DESC LIMIT ?", (cid, int(n)))]

    def restart_session(self, cid, claude_sid, cwd, *, expected_id=None, reason="user_restart") -> tuple[dict, dict | None, bool]:
        """P10.1.34 — troca ATÔMICA da sessão ativa por uma nova (nunca toca em mensagens, relatórios, anexos, memórias ou prompts).
        Devolve (sessão_ativa, sessão_anterior, criou). Se `expected_id` não é mais a ativa (outra janela já reiniciou), não cria outra."""
        with self.tx() as c:
            cur = c.execute("SELECT * FROM sessions WHERE conv_id=? AND status='active' ORDER BY created_at DESC LIMIT 1", (cid,)).fetchone()
            if expected_id is not None and (cur is None or cur["id"] != expected_id):
                return (dict(cur) if cur else None), None, False
            if cur is not None and cur["turns"] == 0 and cur["reason"] == reason:      # já reiniciada e ainda sem uso: idempotente
                return dict(cur), None, False
            now = _now()
            if cur is not None:
                c.execute("UPDATE sessions SET status='restarted', reason=?, ended_at=? WHERE id=?", (reason, now, cur["id"]))
                self._log(c, "session", cur["id"], "restarted", None, reason)
            sid = _id("ss")
            c.execute("INSERT INTO sessions(id,conv_id,claude_session_id,status,reason,cwd,created_at) VALUES(?,?,?,?,?,?,?)",
                      (sid, cid, claude_sid, "active", reason, cwd, now))
            self._log(c, "session", sid, "create", None, reason)
            return dict(c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()), (dict(cur) if cur else None), True

    def pending_reports(self, project_key, limit=10) -> list[dict]:
        """Relatórios do projeto que ainda aguardam análise (para reconstruir o contexto de uma sessão nova). Só metadados, sem texto."""
        with self.tx(write=False) as c:
            q = c.execute("SELECT id,code,report_state,analysis_attempts,analysis_error FROM prompt_runs WHERE project_key=? AND report_state IN "
                          "('available','pending_review','queued','analysis_failed','analysis_cancelled','analysis_uncertain') ORDER BY updated_at DESC LIMIT ?",
                          (project_key, int(limit)))
            return [dict(r) for r in q]

    def list_sessions(self, cid):
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM sessions WHERE conv_id=? ORDER BY created_at", (cid,))]

    def add_checkpoint(self, cid, project_key, kind, text, *, status="proposed", upto_seq=None, source="") -> dict:
        text = (text or "").strip()
        if not text or len(text) > 20000:
            raise StoreError("bad_text", "Checkpoint vazio ou longo demais.")
        with self.tx() as c:
            kid = _id("ck")
            c.execute("INSERT INTO checkpoints VALUES(?,?,?,?,?,?,?,?,?,?)", (kid, cid, project_key, kind, text, status, upto_seq, source, _now(), None))
            self._log(c, "checkpoint", kid, "create", None, kind)
            return dict(c.execute("SELECT * FROM checkpoints WHERE id=?", (kid,)).fetchone())

    def list_checkpoints(self, cid, status=None):
        with self.tx(write=False) as c:
            sql = "SELECT * FROM checkpoints WHERE conv_id=?" + (" AND status=?" if status else "") + " ORDER BY created_at"
            return [dict(r) for r in c.execute(sql, [cid] + ([status] if status else []))]

    def update_checkpoint(self, kid, *, text=None, status=None, published_rel=None):
        with self.tx() as c:
            r = c.execute("SELECT * FROM checkpoints WHERE id=?", (kid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Checkpoint inexistente.")
            if status and status not in ("proposed", "validated", "rejected"):
                raise StoreError("bad_status", "Status inválido.")
            c.execute("UPDATE checkpoints SET text=?, status=?, published_rel=? WHERE id=?",
                      ((text if text is not None else r["text"]), status or r["status"], published_rel or r["published_rel"], kid))
            self._log(c, "checkpoint", kid, "update", r["status"], status or r["status"])
            return dict(c.execute("SELECT * FROM checkpoints WHERE id=?", (kid,)).fetchone())

    def begin_run(self, cid, user_msg_id, client_msg_id, engine, session_id=None) -> tuple[dict, bool]:
        """Uma execução por conversa. Mesmo client_msg_id = mesmo envio (idempotente: devolve a execução existente)."""
        with self.tx() as c:
            if client_msg_id:
                r = c.execute("SELECT * FROM runs WHERE conv_id=? AND client_msg_id=?", (cid, client_msg_id)).fetchone()
                if r:
                    return dict(r), False
            r = c.execute("SELECT * FROM runs WHERE conv_id=? AND status='running'", (cid,)).fetchone()
            if r:
                raise StoreError("busy", "O Brain já está respondendo nesta conversa.")
            rid = _id("rn")
            c.execute("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)", (rid, cid, user_msg_id, None, client_msg_id, "running", engine, session_id, _now(), None, None))
            return dict(c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()), True

    def update_run(self, rid, **f):
        allowed = {"user_msg_id", "assistant_msg_id", "status", "session_id", "error_code", "ended_at"}
        f = {k: v for k, v in f.items() if k in allowed}
        if f:
            with self.tx() as c:
                c.execute("UPDATE runs SET " + ", ".join(f"{k}=?" for k in f) + " WHERE id=?", [*f.values(), rid])

    def get_run(self, rid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
            return dict(r) if r else None

    def running_run(self, cid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM runs WHERE conv_id=? AND status='running'", (cid,)).fetchone()
            return dict(r) if r else None

    def last_used_by_project(self) -> dict:
        """Último uso por projeto = última atividade da conversa (conversations.updated_at); sem tabela nova."""
        with self.tx(write=False) as c:
            return {r[0]: r[1] for r in c.execute("SELECT project_key, MAX(updated_at) FROM conversations GROUP BY project_key")}

    def active_project_keys(self) -> set:
        """Projetos com resposta do Brain em andamento (indicador discreto de atividade na barra lateral)."""
        with self.tx(write=False) as c:
            return {r[0] for r in c.execute("SELECT DISTINCT cv.project_key FROM runs r JOIN conversations cv ON cv.id=r.conv_id WHERE r.status='running'")}

    def recover_interrupted(self) -> int:
        """Reinício inesperado: execuções 'running' viram 'interrupted' e a resposta parcial é preservada (nunca reenviada)."""
        with self.tx() as c:
            rows = c.execute("SELECT * FROM runs WHERE status='running'").fetchall()
            for r in rows:
                c.execute("UPDATE runs SET status='interrupted', ended_at=?, error_code='restart' WHERE id=?", (_now(), r["id"]))
                if r["assistant_msg_id"]:
                    c.execute("UPDATE messages SET status='partial' WHERE id=? AND status='streaming'", (r["assistant_msg_id"],))
                self._log(c, "run", r["id"], "interrupted", None, "restart")
            return len(rows)

    def delete_empty_message(self, mid):
        """Remove o espaço reservado de uma resposta que não produziu nada (nunca apaga conteúdo)."""
        with self.tx() as c:
            c.execute("DELETE FROM messages WHERE id=? AND (content='' OR status IN ('streaming','error')) AND role='assistant'", (mid,))

    def update_message(self, mid, *, content=None, status=None, sources=None, model=None):
        with self.tx() as c:
            r = c.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Mensagem inexistente.")
            c.execute("UPDATE messages SET content=?, status=?, sources=?, model=? WHERE id=?",
                      (content if content is not None else r["content"], status or r["status"],
                       json.dumps(sources, ensure_ascii=False) if sources is not None else r["sources"],
                       model if model is not None else r["model"], mid))
            c.execute("UPDATE conversations SET updated_at=? WHERE id=?", (_now(), r["conv_id"]))

    def add_message(self, cid, role, content, *, engine="", model="", status="ok", sources=None) -> dict:
        if role not in ("user", "assistant", "system"):
            raise StoreError("bad_role", "Papel inválido.")
        if not isinstance(content, str) or (not content.strip() and status != "streaming"):
            raise StoreError("empty", "Mensagem vazia.")
        if len(content) > MAX_MSG_CHARS:
            raise StoreError("too_long", "Mensagem acima do limite.")
        with self.tx() as c:
            if not c.execute("SELECT 1 FROM conversations WHERE id=?", (cid,)).fetchone():
                raise StoreError("no_conv", "Conversa inexistente.")
            seq = c.execute("SELECT COALESCE(MAX(seq),0)+1 FROM messages WHERE conv_id=?", (cid,)).fetchone()[0]
            mid = _id("m")
            t = _now()
            c.execute("INSERT INTO messages VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (mid, cid, seq, role, content, engine, model, status,
                       json.dumps(sources, ensure_ascii=False) if sources else None, t))
            c.execute("UPDATE conversations SET updated_at=? WHERE id=?", (t, cid))
            return {"id": mid, "conv_id": cid, "seq": seq, "role": role, "content": content, "engine": engine,
                    "model": model, "status": status, "sources": sources or [], "created_at": t, "attachments": []}

    @staticmethod
    def _msg(r):
        d = dict(r)
        d["sources"] = json.loads(d["sources"]) if d.get("sources") else []
        return d

    def messages(self, cid, *, limit=200, before_seq=None) -> list[dict]:
        limit = max(1, min(int(limit), 500))
        with self.tx(write=False) as c:
            if before_seq:
                rows = c.execute("SELECT * FROM messages WHERE conv_id=? AND seq<? ORDER BY seq DESC LIMIT ?",
                                 (cid, int(before_seq), limit)).fetchall()
            else:
                rows = c.execute("SELECT * FROM messages WHERE conv_id=? ORDER BY seq DESC LIMIT ?", (cid, limit)).fetchall()
        return self._with_refs(self._with_att([self._msg(r) for r in reversed(rows)]))

    def messages_since(self, cid, after_seq=0, *, limit=200) -> list[dict]:
        """Só o que mudou: mensagens novas (seq > after_seq) + as ainda em streaming. Barato para o polling das janelas."""
        with self.tx(write=False) as c:
            rows = c.execute("SELECT * FROM messages WHERE conv_id=? AND (seq>? OR status='streaming') ORDER BY seq LIMIT ?",
                             (cid, int(after_seq or 0), max(1, min(int(limit), 500)))).fetchall()
        return self._with_refs(self._with_att([self._msg(r) for r in rows]))

    def checkpoint_stats(self, cid) -> tuple[int, int]:
        with self.tx(write=False) as c:
            r = c.execute("SELECT COUNT(*), COALESCE(MAX(upto_seq),0) FROM checkpoints WHERE conv_id=? AND status!='rejected'", (cid,)).fetchone()
        return int(r[0]), int(r[1])

    def last_seq(self, cid) -> int:
        with self.tx(write=False) as c:
            r = c.execute("SELECT MAX(seq) FROM messages WHERE conv_id=?", (cid,)).fetchone()
        return int(r[0] or 0)

    def get_message(self, mid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM messages WHERE id=?", (mid,)).fetchone()
            m = self._msg(r) if r else None
        return self._with_refs(self._with_att([m]))[0] if m else None

    def search(self, q: str, project_key: str | None = None, limit=50) -> list[dict]:
        q = (q or "").strip()
        if not q:
            return []
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        out = []
        with self.tx(write=False) as c:
            sql = ("SELECT m.id, m.conv_id, m.seq, m.role, m.content, m.created_at, v.project_key FROM messages m "
                   "JOIN conversations v ON v.id=m.conv_id WHERE m.content LIKE ? ESCAPE '\\'")
            args = [like]
            if project_key:
                sql += " AND v.project_key=?"
                args.append(project_key)
            for r in c.execute(sql + " ORDER BY m.created_at DESC LIMIT ?", args + [limit]).fetchall():
                out.append({"type": "message", "id": r["id"], "conv_id": r["conv_id"], "seq": r["seq"],
                            "project_key": r["project_key"], "role": r["role"], "snippet": _snippet(r["content"], q),
                            "at": r["created_at"]})
            sql = "SELECT * FROM memory WHERE text LIKE ? ESCAPE '\\'" + (" AND project_key=?" if project_key else "")
            for r in c.execute(sql + " ORDER BY updated_at DESC LIMIT ?", args + [limit]).fetchall():
                out.append({"type": "memory", "id": r["id"], "project_key": r["project_key"], "kind": r["kind"],
                            "snippet": _snippet(r["text"], q), "at": r["updated_at"]})
            sql = "SELECT * FROM prompts WHERE (body LIKE ? ESCAPE '\\' OR objective LIKE ? ESCAPE '\\')" + \
                  (" AND project_key=?" if project_key else "")
            a2 = [like, like] + ([project_key] if project_key else [])
            for r in c.execute(sql + " ORDER BY updated_at DESC LIMIT ?", a2 + [limit]).fetchall():
                out.append({"type": "prompt", "id": r["id"], "code": r["code"], "project_key": r["project_key"],
                            "snippet": _snippet(r["objective"] + " — " + r["body"], q), "at": r["updated_at"]})
        out.sort(key=lambda x: -x["at"])
        return out[:limit]

    # ── memória estruturada ─────────────────────────────────────────────────
    def add_memory(self, project_key, kind, text, *, status="active", source_msg=None, origin="manual", conv_id=None, dedupe=False) -> dict:
        if kind not in MEMORY_KINDS:
            raise StoreError("bad_kind", "Tipo de memória inválido.")
        if status not in MEMORY_STATUS:
            raise StoreError("bad_status", "Status inválido.")
        text = (text or "").strip()
        if not text or len(text) > 4000:
            raise StoreError("bad_text", "Texto vazio ou longo demais (máx. 4000).")
        with self.tx() as c:
            if dedupe:       # registro automático: checagem atômica com a gravação
                r0 = c.execute("SELECT * FROM memory WHERE project_key=? AND dedup=? AND status!='rejected' LIMIT 1", (project_key, dedup_key(text))).fetchone()
                if r0:
                    return {**dict(r0), "_reused": True}
            mid, t = _id("mem"), _now()
            c.execute("INSERT INTO memory(id,project_key,kind,text,status,source_msg,created_at,updated_at,origin,conv_id,dedup) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (mid, project_key, kind, text, status, source_msg, t, t, origin, conv_id, dedup_key(text)))
            self._log(c, "memory", mid, "create", None, f"{kind}:{text[:200]}")
            return dict(c.execute("SELECT * FROM memory WHERE id=?", (mid,)).fetchone())

    def list_memory(self, project_key, *, kind=None, status=None, limit=500) -> list[dict]:
        sql, args = "SELECT * FROM memory WHERE project_key=?", [project_key]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        if status:
            sql += " AND status=?"
            args.append(status)
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute(sql + " ORDER BY updated_at DESC LIMIT ?", args + [limit]).fetchall()]

    def update_memory(self, mid, *, text=None, kind=None, status=None, confirm_fact=False) -> dict:
        """Edição/correção. Hipótese -> fato só com `confirm_fact=True` (ação explícita do usuário)."""
        with self.tx() as c:
            r = c.execute("SELECT * FROM memory WHERE id=?", (mid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Item inexistente.")
            new_kind = kind or r["kind"]
            if new_kind not in MEMORY_KINDS:
                raise StoreError("bad_kind", "Tipo inválido.")
            if new_kind == "fact" and r["kind"] != "fact" and not confirm_fact:
                raise StoreError("needs_confirmation", "Transformar em fato exige confirmação explícita.")
            new_status = status or r["status"]
            if new_status not in MEMORY_STATUS:
                raise StoreError("bad_status", "Status inválido.")
            new_text = (text if text is not None else r["text"]).strip()
            if not new_text or len(new_text) > 4000:
                raise StoreError("bad_text", "Texto inválido.")
            c.execute("UPDATE memory SET text=?, kind=?, status=?, updated_at=?, dedup=? WHERE id=?",
                      (new_text, new_kind, new_status, _now(), dedup_key(new_text), mid))
            self._log(c, "memory", mid, "update", f"{r['kind']}/{r['status']}:{r['text'][:200]}",
                      f"{new_kind}/{new_status}:{new_text[:200]}")
            return dict(c.execute("SELECT * FROM memory WHERE id=?", (mid,)).fetchone())

    def delete_memory(self, mid):
        with self.tx() as c:
            r = c.execute("SELECT * FROM memory WHERE id=?", (mid,)).fetchone()
            if not r:
                raise StoreError("not_found", "Item inexistente.")
            c.execute("DELETE FROM memory WHERE id=?", (mid,))
            self._log(c, "memory", mid, "delete", r["text"][:200], None)

    # ── prompts ─────────────────────────────────────────────────────────────
    def next_prompt_code(self, project_key, parent=None) -> str:
        return prompt_ids.next_code(self.prompt_codes(project_key), parent)

    def create_prompt(self, project_key, objective, body, *, code=None, parent=None, status="draft",
                      dependencies="", source_msg=None, conv_id=None, title="", origin="manual", reuse_same_body=False, avoid_codes=()) -> dict:
        """Numeração atômica por projeto (transação IMMEDIATE): duas janelas nunca recebem o mesmo código.
        `avoid_codes` (P10.1.12.2): códigos que existem FORA do banco (arquivos da base de conhecimento) e que o próximo código gerado deve pular:
        o código é escolhido DENTRO da transação (antes: lia fora, escolhia e repetia a cada colisão — 4 tentativas por criação com 6 janelas)."""
        if status not in PROMPT_STATUS:
            raise StoreError("bad_status", "Status inválido.")
        objective, body = (objective or "").strip(), (body or "").strip()
        if not objective or not body:
            raise StoreError("empty", "Objetivo e prompt completo são obrigatórios.")
        if code and prompt_ids.parse(code) is None:
            raise StoreError("bad_code", "Código inválido (ex.: P1, P1.2).")
        from .kb import sha256
        with self.tx() as c:
            if reuse_same_body:       # registro automático: a verificação é ATÔMICA com a criação (duas janelas/conversas não duplicam o mesmo prompt)
                r0 = c.execute("SELECT * FROM prompts WHERE project_key=? AND sha=? ORDER BY created_at LIMIT 1", (project_key, sha256(body))).fetchone()
                if r0:
                    return {**dict(r0), "_reused": True}
            codes = [r[0] for r in c.execute("SELECT code FROM prompts WHERE project_key=?", (project_key,))]
            if code:
                if code in codes:
                    raise StoreError("code_taken", f"{code} já existe neste projeto.")
            else:
                code = prompt_ids.next_code([*codes, *avoid_codes] if avoid_codes else codes, parent)
            pid, t = _id("pr"), _now()
            c.execute("INSERT INTO prompts(id,project_key,code,objective,body,status,dependencies,decisions,report,commits,pending,source_msg,sha,rev,"
                      "created_at,updated_at,conv_id,title,origin) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (pid, project_key, code, objective[:300], body, status, dependencies, "", "", "", "",
                       source_msg, sha256(body), 1, t, t, conv_id, (title or "").strip()[:200], origin))
            self._log(c, "prompt", pid, "create", None, code)
            return dict(c.execute("SELECT * FROM prompts WHERE id=?", (pid,)).fetchone())

    _PROMPT_LIGHT = ("id,project_key,code,objective,status,dependencies,decisions,report,commits,pending,source_msg,sha,rev,created_at,updated_at,conv_id,title,origin,archived")

    def list_prompts(self, project_key, light=False) -> list[dict]:
        """`light=True`: sem o corpo do prompt (a lista da UI não o exibe; o corpo vem por consulta de UM prompt)."""
        with self.tx(write=False) as c:
            rows = [dict(r) for r in c.execute(f"SELECT {self._PROMPT_LIGHT if light else '*'} FROM prompts WHERE project_key=? AND deleted_at IS NULL", (project_key,))]
        rows.sort(key=lambda r: prompt_ids.sort_key(r["code"]))
        return rows

    # ── P10.1.12.2: paginação por cursor (keyset) ────────────────────────────────────────────────────────────────────
    PAGE_DEFAULT = 50
    PAGE_MAX = 200

    @staticmethod
    def encode_cursor(key) -> str:
        """Cursor OPACO (base64url de JSON). A ordem é a natural dos códigos (P1 < P1.1 < P2 < P10) e o cursor guarda a CHAVE do último item
        entregue, não uma posição: inserir/editar prompts durante a navegação nunca duplica nem pula item que já estava na lista."""
        import base64
        return base64.urlsafe_b64encode(json.dumps(key, separators=(",", ":")).encode()).decode().rstrip("=")

    @staticmethod
    def decode_cursor(cur):
        import base64
        try:
            raw = json.loads(base64.urlsafe_b64decode(str(cur) + "=" * (-len(str(cur)) % 4)).decode())
            sk, code = raw
            if not isinstance(code, str) or not isinstance(sk, list) or not all(isinstance(x, int) for x in sk):
                raise ValueError
            return (tuple(sk), code)
        except Exception:
            raise StoreError("bad_cursor", "Cursor inválido; recarregue a lista.")

    def list_prompts_page(self, project_key, *, limit=None, cursor=None, q=None, status=None) -> dict:
        """Página de prompts (colunas leves) em ordem natural de código. Busca `q` e filtro `status` valem para o projeto INTEIRO (não só o
        que já foi carregado). Uma única transação de leitura: `total` e a página são do mesmo instante. Só código/id de todos os prompts
        do filtro são lidos; as colunas completas vêm só para a página pedida."""
        try:
            limit = int(limit) if limit not in (None, "") else self.PAGE_DEFAULT
        except (TypeError, ValueError):
            raise StoreError("bad_limit", "Limite inválido.")
        limit = max(1, min(limit, self.PAGE_MAX))
        after = self.decode_cursor(cursor) if cursor else None
        if status is not None and status != "" and status not in PROMPT_STATUS:
            raise StoreError("bad_status", "Status inválido.")
        needle = (q or "").strip().casefold()[:200]
        with self.tx(write=False) as c:
            where, args = "project_key=? AND deleted_at IS NULL", [project_key]
            if status:
                where += " AND status=?"
                args.append(status)
            if needle:
                c.create_function("cf", 1, lambda v: v.casefold() if isinstance(v, str) else "", deterministic=True)
                where += " AND (instr(cf(code),?)>0 OR instr(cf(objective),?)>0 OR instr(cf(COALESCE(title,'')),?)>0 OR instr(cf(body),?)>0)"
                args += [needle] * 4
            keys = sorted(((prompt_ids.sort_key(code), code, pid) for pid, code in c.execute(f"SELECT id, code FROM prompts WHERE {where}", args)))
            total = len(keys)
            total_all = total if not (status or needle) else c.execute("SELECT COUNT(*) FROM prompts WHERE project_key=? AND deleted_at IS NULL", (project_key,)).fetchone()[0]
            if after is not None:
                import bisect
                keys = keys[bisect.bisect_right(keys, (after[0], after[1], "\U0010ffff")):]
            page = keys[:limit + 1]
            more = len(page) > limit
            page = page[:limit]
            rows = {}
            if page:
                ids = [k[2] for k in page]
                for r in c.execute(f"SELECT {self._PROMPT_LIGHT} FROM prompts WHERE id IN ({','.join('?' * len(ids))})", ids):
                    rows[r["id"]] = dict(r)
            items = [rows[k[2]] for k in page if k[2] in rows]
        return {"items": items, "next_cursor": self.encode_cursor([list(page[-1][0]), page[-1][1]]) if (more and page) else None,
                "has_more": more, "total": total, "total_all": total_all, "limit": limit}

    def get_prompt(self, project_key, code):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM prompts WHERE project_key=? AND code=?", (project_key, code)).fetchone()
            return dict(r) if r else None

    def update_prompt(self, project_key, code, expected_rev=None, **fields) -> dict:
        allowed = {"objective", "body", "status", "dependencies", "decisions", "report", "commits", "pending", "title"}
        bad = set(fields) - allowed
        if bad:
            raise StoreError("bad_field", "Campo não editável: " + ",".join(sorted(bad)))
        if "status" in fields and fields["status"] not in PROMPT_STATUS:
            raise StoreError("bad_status", "Status inválido.")
        from .kb import sha256
        with self.tx() as c:
            r = c.execute("SELECT * FROM prompts WHERE project_key=? AND code=?", (project_key, code)).fetchone()
            if not r:
                raise StoreError("not_found", "Prompt inexistente.")
            if expected_rev is not None and int(expected_rev) != r["rev"]:
                raise StoreError("conflict", "O prompt mudou em outra janela; recarregue antes de salvar.")
            sets = {k: (v or "") if isinstance(v, str) or v is None else str(v) for k, v in fields.items()}
            if "body" in sets:
                if not sets["body"].strip():
                    raise StoreError("empty", "Prompt vazio.")
                sets["sha"] = sha256(sets["body"])
            if not sets:
                return dict(r)
            cols = ", ".join(f"{k}=?" for k in sets)
            if ("body" in sets and sets["body"] != r["body"]) or ("objective" in sets and sets["objective"] != r["objective"]):
                # P10.1.10: a versão anterior fica preservada (nunca sobrescrita sem histórico)
                c.execute("INSERT OR IGNORE INTO prompt_versions VALUES(?,?,?,?,?,?,?,?,?)",
                          (_id("pv"), project_key, code, r["rev"], r["objective"], r["body"], r["sha"], r["status"], _now()))
            c.execute(f"UPDATE prompts SET {cols}, rev=rev+1, updated_at=? WHERE id=?", [*sets.values(), _now(), r["id"]])
            self._log(c, "prompt", r["id"], "update", code, ",".join(sorted(sets)))
            return dict(c.execute("SELECT * FROM prompts WHERE id=?", (r["id"],)).fetchone())

    # ── P10.1.10: memória automática, prompts automáticos, versões, instruções pessoais ──────────────
    def find_memory_dup(self, project_key, text):
        k = dedup_key(text)
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM memory WHERE project_key=? AND dedup=? AND status NOT IN ('rejected') ORDER BY updated_at DESC LIMIT 1",
                          (project_key, k)).fetchone()
            return dict(r) if r else None

    def memory_for_msgs(self, msg_ids) -> dict:
        if not msg_ids:
            return {}
        out: dict = {}
        with self.tx(write=False) as c:
            q = ",".join("?" * len(msg_ids))
            for r in c.execute(f"SELECT id,kind,text,status,origin,source_msg FROM memory WHERE source_msg IN ({q}) ORDER BY created_at", list(msg_ids)):
                out.setdefault(r["source_msg"], []).append({"id": r["id"], "kind": r["kind"], "text": r["text"][:300],
                                                            "status": r["status"], "origin": r["origin"]})
        return out

    def find_prompt_by_sha(self, project_key, sha):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM prompts WHERE project_key=? AND sha=? ORDER BY created_at LIMIT 1", (project_key, sha)).fetchone()
            return dict(r) if r else None

    def set_msg_prompt(self, msg_id, idx, project_key, code):
        with self.tx() as c:
            c.execute("INSERT OR REPLACE INTO msg_prompts VALUES(?,?,?,?)", (msg_id, int(idx), project_key, code))

    def prompt_versions(self, project_key, code) -> list[dict]:
        with self.tx(write=False) as c:
            rows = [dict(r) for r in c.execute("SELECT * FROM prompt_versions WHERE project_key=? AND code=? ORDER BY rev", (project_key, code))]
            cur = c.execute("SELECT * FROM prompts WHERE project_key=? AND code=?", (project_key, code)).fetchone()
        if cur:
            rows.append({"id": cur["id"], "project_key": project_key, "code": code, "rev": cur["rev"], "objective": cur["objective"], "body": cur["body"],
                         "sha": cur["sha"], "status": cur["status"], "created_at": cur["updated_at"], "current": True})
        return rows

    def _with_refs(self, msgs: list[dict]) -> list[dict]:
        ids = [m["id"] for m in msgs if m and m["role"] == "assistant"]
        if not ids:
            return msgs
        q = ",".join("?" * len(ids))
        refs: dict = {}
        with self.tx(write=False) as c:
            for r in c.execute(f"SELECT mp.msg_id, mp.idx, p.code, p.title, p.objective, p.status, p.rev, p.origin FROM msg_prompts mp "
                               f"JOIN prompts p ON p.project_key=mp.project_key AND p.code=mp.code WHERE mp.msg_id IN ({q}) ORDER BY mp.idx", ids):
                refs.setdefault(r["msg_id"], []).append({"idx": r["idx"], "code": r["code"], "title": r["title"] or r["objective"],
                                                         "status": r["status"], "rev": r["rev"]})
        mem = self.memory_for_msgs(ids)
        for m in msgs:
            if m and m["role"] == "assistant":
                m["prompt_refs"] = refs.get(m["id"], [])
                m["memory_refs"] = mem.get(m["id"], [])
        return msgs

    def get_user_instruction(self, scope, key="") -> dict | None:
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM user_instructions WHERE scope=? AND key=?", (scope, key)).fetchone()
            return dict(r) if r else None

    def set_user_instruction(self, scope, key, text) -> dict:
        with self.tx() as c:
            r = c.execute("SELECT * FROM user_instructions WHERE scope=? AND key=?", (scope, key)).fetchone()
            t = _now()
            if r:
                c.execute("UPDATE user_instructions SET text=?, rev=rev+1, updated_at=? WHERE scope=? AND key=?", (text, t, scope, key))
            else:
                c.execute("INSERT INTO user_instructions VALUES(?,?,?,?,?)", (scope, key, text, 1, t))
            self._log(c, "instruction", f"{scope}:{key}", "update", None, f"{len(text)} chars")
            return dict(c.execute("SELECT * FROM user_instructions WHERE scope=? AND key=?", (scope, key)).fetchone())

    # ── P10.1.52: continuações dispensadas da faixa "Pendentes", iguais em todos os aparelhos. Estado (não auditoria) em user_instructions ──
    def followup_dismissed(self, project_key) -> list:
        r = self.get_user_instruction("fu_dismissed", project_key)
        return json.loads(r["text"]) if r else []

    def set_followup_dismissed(self, project_key, origin, on: bool) -> list:
        with self.tx() as c:      # ler e gravar na mesma transação: dois aparelhos ao mesmo tempo não se sobrescrevem
            r = c.execute("SELECT text FROM user_instructions WHERE scope='fu_dismissed' AND key=?", (project_key,)).fetchone()
            keys = [k for k in (json.loads(r["text"]) if r else []) if k != origin] + ([origin] if on else [])
            c.execute("INSERT INTO user_instructions VALUES('fu_dismissed',?,?,1,?) ON CONFLICT(scope,key) DO UPDATE SET "
                      "text=excluded.text, rev=rev+1, updated_at=excluded.updated_at", (project_key, json.dumps(keys), _now()))
            return keys

    # ── promoções (projeto -> global, com revisão) ──────────────────────────
    def add_promotion(self, project_key, base_id, source_rel, title, text) -> dict:
        with self.tx() as c:
            pid = _id("pm")
            c.execute("INSERT INTO promotions VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (pid, project_key, base_id, source_rel, title[:120], text, "pending", _now(), None, None))
            self._log(c, "promotion", pid, "request", None, title[:120])
            return dict(c.execute("SELECT * FROM promotions WHERE id=?", (pid,)).fetchone())

    def list_promotions(self, status=None):
        with self.tx(write=False) as c:
            sql = "SELECT * FROM promotions" + (" WHERE status=?" if status else "") + " ORDER BY created_at DESC"
            return [dict(r) for r in c.execute(sql, ([status] if status else []))]

    def get_promotion(self, pid):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM promotions WHERE id=?", (pid,)).fetchone()
            return dict(r) if r else None

    def resolve_promotion(self, pid, status, target_rel=None):
        with self.tx() as c:
            r = c.execute("SELECT * FROM promotions WHERE id=?", (pid,)).fetchone()
            if not r or r["status"] != "pending":
                raise StoreError("not_pending", "Promoção inexistente ou já resolvida.")
            c.execute("UPDATE promotions SET status=?, reviewed_at=?, target_rel=? WHERE id=?", (status, _now(), target_rel, pid))
            self._log(c, "promotion", pid, status, None, target_rel)

    def history(self, entity=None, limit=100):
        with self.tx(write=False) as c:
            sql = "SELECT * FROM changelog" + (" WHERE entity=?" if entity else "") + " ORDER BY id DESC LIMIT ?"
            return [dict(r) for r in c.execute(sql, ([entity] if entity else []) + [limit])]

    # ── anexos (P10.1.6) ────────────────────────────────────────────────────
    ATT_PUBLIC = ("id", "conv_id", "msg_id", "name", "ext", "mime", "size", "sha256", "kind", "proc", "error", "text_chars", "text_truncated",
                  "share", "shared_rel", "reused_from", "status", "created_at", "meta", "parent_id", "zip_path")

    @classmethod
    def _att_pub(cls, r) -> dict:
        d = {k: r[k] for k in cls.ATT_PUBLIC}
        d["meta"] = json.loads(d["meta"]) if d.get("meta") else {}
        d["meta"].pop("entries", None)      # manifesto completo do ZIP só pela rota própria (pode ter centenas de itens)
        d["has_text"] = bool(r["text_rel"])
        d["text_truncated"] = bool(d["text_truncated"])
        return d

    def _with_att(self, msgs: list[dict]) -> list[dict]:
        ids = [m["id"] for m in msgs if m]
        by: dict = {}
        if ids:
            with self.tx(write=False) as c:
                for i in range(0, len(ids), 400):
                    part = ids[i:i + 400]
                    for r in c.execute(f"SELECT * FROM attachments WHERE msg_id IN ({','.join('?' * len(part))}) AND status='sent' ORDER BY created_at, id", part):
                        by.setdefault(r["msg_id"], []).append(self._att_pub(r))
        for m in msgs:
            if m:
                m["attachments"] = by.get(m["id"], [])
        return msgs

    _INS = ("INSERT INTO attachments(id,project_key,conv_id,msg_id,name,ext,mime,size,sha256,kind,proc,error,blob,text_rel,text_chars,"
            "text_truncated,search_blob,meta,share,shared_rel,reused_from,status,created_at,parent_id,zip_path) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")

    @staticmethod
    def _ins_args(aid, pk, a, now, parent_id=None, zip_path=None, status=None):
        return (aid, pk, a["conv_id"], a.get("msg_id"), a["name"], a.get("ext"), a.get("mime"), a["size"], a["sha256"],
                a["kind"], a["proc"], a.get("error") or "", a["blob"], a.get("text_rel"), int(a.get("text_chars") or 0),
                int(bool(a.get("text_truncated"))), a.get("search_blob") or "", json.dumps(a.get("meta") or {}), "private", None,
                a.get("reused_from"), status or a.get("status") or "pending", now, parent_id, zip_path)

    def add_attachment(self, a: dict, children: list[dict] | None = None) -> dict:
        """Grava o anexo (e, para ZIP, seus arquivos internos como filhos `status='child'`) numa ÚNICA transação."""
        with self.tx() as c:
            cv = c.execute("SELECT project_key FROM conversations WHERE id=?", (a["conv_id"],)).fetchone()
            if not cv:
                raise StoreError("no_conv", "Conversa inexistente.")
            aid, now = _id("att"), _now()
            c.execute(self._INS, self._ins_args(aid, cv["project_key"], a, now))
            for ch in children or []:
                ch = {**ch, "conv_id": a["conv_id"], "msg_id": None}
                c.execute(self._INS, self._ins_args(_id("att"), cv["project_key"], ch, now, parent_id=aid, zip_path=ch["zip_path"], status="child"))
            return self._att_pub(c.execute("SELECT * FROM attachments WHERE id=?", (aid,)).fetchone())

    def attachment_children(self, parent_id) -> list[dict]:
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM attachments WHERE parent_id=? AND status='child' ORDER BY zip_path", (parent_id,))]

    def project_children(self, project_key, *, limit=3000) -> list[dict]:
        """Arquivos internos de ZIPs JÁ ENVIADOS do projeto (o pai tem de estar 'sent')."""
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute(
                "SELECT ch.* FROM attachments ch JOIN attachments p ON p.id=ch.parent_id WHERE ch.project_key=? AND ch.status='child' AND p.status='sent' "
                "ORDER BY p.created_at DESC, ch.zip_path LIMIT ?", (project_key, int(limit)))]

    def get_attachment(self, aid, *, full=False):
        with self.tx(write=False) as c:
            r = c.execute("SELECT * FROM attachments WHERE id=? AND status!='deleted'", (aid,)).fetchone()
        if not r:
            return None
        return dict(r) if full else self._att_pub(r)

    def pending_attachments(self, cid) -> list[dict]:
        with self.tx(write=False) as c:
            return [self._att_pub(r) for r in c.execute("SELECT * FROM attachments WHERE conv_id=? AND status='pending' ORDER BY created_at, id", (cid,))]

    def find_blob(self, project_key, sha, *, exclude_pending=False):
        """Mesmo conteúdo no MESMO projeto (deduplicação nunca cruza projetos)."""
        with self.tx(write=False) as c:
            r = c.execute("SELECT blob,text_rel FROM attachments WHERE project_key=? AND sha256=? AND status!='deleted' LIMIT 1", (project_key, sha)).fetchone()
        return dict(r) if r else None

    def find_blobs(self, project_key, shas) -> dict:
        """Versão em lote de find_blob (um ZIP com centenas de arquivos faz UMA consulta, não uma por arquivo)."""
        out, shas = {}, list(shas)
        with self.tx(write=False) as c:
            for i in range(0, len(shas), 400):
                part = shas[i:i + 400]
                for r in c.execute(f"SELECT sha256,blob,text_rel FROM attachments WHERE project_key=? AND status!='deleted' AND sha256 IN ({','.join('?' * len(part))})",
                                   [project_key, *part]):
                    out.setdefault(r["sha256"], {"blob": r["blob"], "text_rel": r["text_rel"]})
        return out

    def blob_refs(self, blob, exclude_id=None) -> int:
        with self.tx(write=False) as c:
            return c.execute("SELECT COUNT(*) FROM attachments WHERE blob=? AND status!='deleted' AND id!=?", (blob, exclude_id or "")).fetchone()[0]

    def text_refs(self, text_rel, exclude_id=None) -> int:
        if not text_rel:
            return 0
        with self.tx(write=False) as c:
            return c.execute("SELECT COUNT(*) FROM attachments WHERE text_rel=? AND status!='deleted' AND id!=?", (text_rel, exclude_id or "")).fetchone()[0]

    def project_blob_bytes(self, project_key) -> int:
        with self.tx(write=False) as c:
            return int(c.execute("SELECT COALESCE(SUM(size),0) FROM (SELECT DISTINCT blob,size FROM attachments WHERE project_key=? AND status!='deleted')",
                                 (project_key,)).fetchone()[0])

    def link_attachments(self, cid, msg_id, ids: list[str], reuse: list[str]) -> list[dict]:
        """Vincula pendentes à mensagem e cria referências (sem copiar arquivo) para anexos antigos reaproveitados — só do MESMO projeto."""
        out = []
        with self.tx() as c:
            cv = c.execute("SELECT project_key FROM conversations WHERE id=?", (cid,)).fetchone()
            if not cv:
                raise StoreError("no_conv", "Conversa inexistente.")
            for aid in ids:
                r = c.execute("SELECT * FROM attachments WHERE id=? AND conv_id=? AND status='pending'", (aid, cid)).fetchone()
                if not r:
                    raise StoreError("bad_attachment", "Anexo pendente inexistente ou de outra conversa.")
                c.execute("UPDATE attachments SET msg_id=?, status='sent' WHERE id=?", (msg_id, aid))
            for aid in reuse:
                r = c.execute("SELECT * FROM attachments WHERE id=? AND project_key=? AND status='sent'", (aid, cv["project_key"])).fetchone()
                if not r:
                    raise StoreError("bad_attachment", "Anexo anterior inexistente ou de outro projeto.")
                nid = _id("att")
                c.execute("INSERT INTO attachments(id,project_key,conv_id,msg_id,name,ext,mime,size,sha256,kind,proc,error,blob,text_rel,text_chars,"
                          "text_truncated,search_blob,meta,share,shared_rel,reused_from,status,created_at) "
                          "SELECT ?,project_key,?,?,name,ext,mime,size,sha256,kind,proc,error,blob,text_rel,text_chars,text_truncated,search_blob,meta,"
                          "share,shared_rel,?, 'sent',? FROM attachments WHERE id=?", (nid, cid, msg_id, aid, _now(), aid))
                for ch in c.execute("SELECT * FROM attachments WHERE parent_id=? AND status='child'", (aid,)).fetchall():
                    c.execute(self._INS, self._ins_args(_id("att"), ch["project_key"], {**dict(ch), "conv_id": cid, "msg_id": None, "meta": json.loads(ch["meta"] or "{}")}, _now(),
                                                         parent_id=nid, zip_path=ch["zip_path"], status="child"))
                ids = ids + [nid]
            rows = [c.execute("SELECT * FROM attachments WHERE id=?", (a,)).fetchone() for a in ids]
            out = [self._att_pub(r) for r in rows]
        return out

    def attachment_rows_for_msg(self, msg_id) -> list[dict]:
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM attachments WHERE msg_id=? AND status='sent' ORDER BY created_at, id", (msg_id,))]

    def validate_attachments(self, cid, ids: list[str], reuse: list[str]):
        """Pré-validação (antes de gravar a mensagem): pendentes desta conversa e reaproveitados do MESMO projeto."""
        with self.tx(write=False) as c:
            cv = c.execute("SELECT project_key FROM conversations WHERE id=?", (cid,)).fetchone()
            if not cv:
                raise StoreError("no_conv", "Conversa inexistente.")
            for aid in ids:
                if not c.execute("SELECT 1 FROM attachments WHERE id=? AND conv_id=? AND status='pending'", (aid, cid)).fetchone():
                    raise StoreError("bad_attachment", "Anexo pendente inexistente ou de outra conversa.")
            for aid in reuse:
                if not c.execute("SELECT 1 FROM attachments WHERE id=? AND project_key=? AND status='sent'", (aid, cv["project_key"])).fetchone():
                    raise StoreError("bad_attachment", "Anexo anterior inexistente ou de outro projeto.")

    def attachment_rows(self, ids: list[str]) -> list[dict]:
        if not ids:
            return []
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute(f"SELECT * FROM attachments WHERE id IN ({','.join('?' * len(ids))})", ids)]

    def delete_pending(self, aid, cid):
        """Remove um anexo AINDA NÃO ENVIADO. Devolve a linha (para o serviço apagar arquivos sem outra referência)."""
        with self.tx() as c:
            r = c.execute("SELECT * FROM attachments WHERE id=? AND conv_id=? AND status='pending'", (aid, cid)).fetchone()
            if not r:
                raise StoreError("not_pending", "Só anexos ainda não enviados podem ser removidos.")
            kids = [dict(k) for k in c.execute("SELECT * FROM attachments WHERE parent_id=?", (aid,))]
            c.execute("DELETE FROM attachments WHERE parent_id=?", (aid,))
            c.execute("DELETE FROM attachments WHERE id=?", (aid,))
            return {**dict(r), "_children": kids}

    def expired_pending(self, max_age_s) -> list[dict]:
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM attachments WHERE status='pending' AND created_at<?", (_now() - max_age_s,))]

    def drop_rows(self, ids) -> list[dict]:
        """Apaga as linhas (e os filhos de ZIP); devolve os filhos removidos para o serviço limpar arquivos sem outra referência."""
        kids = []
        with self.tx() as c:
            for i in ids:
                kids += [dict(k) for k in c.execute("SELECT * FROM attachments WHERE parent_id=?", (i,))]
                c.execute("DELETE FROM attachments WHERE parent_id=?", (i,))
                c.execute("DELETE FROM attachments WHERE id=?", (i,))
        return kids

    def project_attachments(self, project_key, *, limit=300) -> list[dict]:
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT * FROM attachments WHERE project_key=? AND status='sent' ORDER BY created_at DESC LIMIT ?",
                                               (project_key, int(limit)))]

    def set_share(self, aid, share, shared_rel=None):
        with self.tx() as c:
            c.execute("UPDATE attachments SET share=?, shared_rel=COALESCE(?, shared_rel) WHERE id=?", (share, shared_rel, aid))
            self._log(c, "attachment", aid, "share", None, f"{share}:{shared_rel or ''}")

    def all_attachment_files(self) -> list[dict]:
        with self.tx(write=False) as c:
            return [dict(r) for r in c.execute("SELECT DISTINCT blob, sha256, size FROM attachments WHERE status!='deleted'")]

    def all_text_files(self) -> list[str]:
        with self.tx(write=False) as c:
            return [r[0] for r in c.execute("SELECT DISTINCT text_rel FROM attachments WHERE text_rel IS NOT NULL AND status!='deleted'")]

    # ── exportação / backup / restauração ───────────────────────────────────
    def export(self, project_key=None) -> dict:
        with self.tx(write=False) as c:
            convs = [dict(r) for r in c.execute(
                "SELECT * FROM conversations" + (" WHERE project_key=?" if project_key else ""), ([project_key] if project_key else []))]
            for cv in convs:
                cv["messages"] = [self._msg(r) for r in c.execute("SELECT * FROM messages WHERE conv_id=? ORDER BY seq", (cv["id"],))]
                # P10.1.6: só METADADOS dos anexos (nome, tipo, tamanho, SHA-256); o conteúdo vai no backup criptografado, nunca na exportação
                cv["attachments"] = [self._att_pub(r) for r in c.execute("SELECT * FROM attachments WHERE conv_id=? AND status='sent' ORDER BY created_at", (cv["id"],))]
            keys = [project_key] if project_key else None
            mem = [dict(r) for r in c.execute("SELECT * FROM memory" + (" WHERE project_key=?" if keys else ""), keys or [])]
            pr = [dict(r) for r in c.execute("SELECT * FROM prompts" + (" WHERE project_key=?" if keys else ""), keys or [])]
        return {"format": "orbita-brain-export", "version": 1, "exported_at": _now(), "conversations": convs,
                "memory": mem, "prompts": pr}

    def backup_to(self, dest: str):
        """Cópia consistente (API de backup do SQLite) — segura com o banco em uso."""
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        tmp = dest + ".part"
        src = self._connect()
        try:
            dst = sqlite3.connect(tmp)
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        os.replace(tmp, dest)

    def restore_from(self, src: str, safety_dir: str) -> str:
        """Valida o backup, guarda cópia de segurança do banco atual e troca. Devolve o caminho da cópia."""
        chk = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
        try:
            if chk.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise StoreError("bad_backup", "Backup corrompido.")
            tabs = {r[0] for r in chk.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            ver = chk.execute("PRAGMA user_version").fetchone()[0]
        finally:
            chk.close()
        if not {"conversations", "messages", "memory", "prompts"} <= tabs:
            raise StoreError("bad_backup", "Arquivo não é um backup do Órbita Brain.")
        if ver > SCHEMA_VERSION:
            raise StoreError("db_too_new", "Backup de versão mais nova.")
        os.makedirs(safety_dir, exist_ok=True)
        safety = os.path.join(safety_dir, time.strftime("pre-restore-%Y%m%d-%H%M%S.sqlite3"))
        self.backup_to(safety)
        tmp = self.path + ".restore"
        shutil.copyfile(src, tmp)
        for ext in ("-wal", "-shm"):
            try:
                os.unlink(self.path + ext)
            except OSError:
                pass
        os.replace(tmp, self.path)
        self._migrate()
        return safety


def _snippet(text, q, width=80):
    i = text.lower().find(q.lower())
    if i < 0:
        return text[: width * 2]
    a = max(0, i - width)
    return ("…" if a else "") + text[a:i + len(q) + width].replace("\n", " ")
