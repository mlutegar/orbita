# -*- coding: utf-8 -*-
"""
claude_web_db_sqlite.py - backend SQLite do Orbita (modo instalado/desktop).

Mesma interface do backend Postgres em claude_web_db.py; o despacho entre os
dois fica la. Usa so a stdlib (sem extensao nativa):

  - sqlite3 numa unica conexao, serializada por lock e chamada em thread
    (asyncio.to_thread no despachante), para nao bloquear o event loop.
  - Embedding como BLOB float32 (little-endian). A busca semantica calcula o
    cosseno em Python (sem sqlite-vec). Score = similaridade cosseno, igual
    ao `1 - (embedding <=> q)` do pgvector.
  - Datas: UTC ISO-8601 em TEXT; devolvidas como datetime aware, como o asyncpg.
"""

import array
import logging
import math
import sqlite3
import sys
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

log = logging.getLogger(__name__)

_conn: Optional[sqlite3.Connection] = None
_lock = threading.Lock()


# ── infra ────────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _dt(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def is_open() -> bool:
    return _conn is not None


def open_db(path: str) -> None:
    global _conn
    if _conn is not None:
        return
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    _conn = conn
    _create_tables()


def close_db() -> None:
    global _conn
    with _lock:
        if _conn is not None:
            try:
                _conn.close()
            finally:
                _conn = None


def _create_tables() -> None:
    with _lock:
        _conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                email         TEXT UNIQUE NOT NULL,
                name          TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                is_admin      INTEGER NOT NULL DEFAULT 0,
                created_at    TEXT NOT NULL,
                last_login_at TEXT
            );
            CREATE TABLE IF NOT EXISTS user_sessions (
                id          TEXT PRIMARY KEY,
                user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at  TEXT NOT NULL,
                expires_at  TEXT NOT NULL,
                user_agent  TEXT,
                ip          TEXT
            );
            CREATE INDEX IF NOT EXISTS user_sessions_user_id_idx
                ON user_sessions (user_id);
            CREATE TABLE IF NOT EXISTS messages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_key TEXT NOT NULL,
                user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
                type        TEXT NOT NULL,
                text        TEXT NOT NULL,
                ts          REAL,
                embedding   BLOB,
                created_at  TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS messages_session_key_idx
                ON messages (session_key);
            CREATE TABLE IF NOT EXISTS pair_codes (
                code_hash   TEXT PRIMARY KEY,
                user_id     INTEGER REFERENCES users(id) ON DELETE CASCADE,
                created_at  TEXT NOT NULL,
                expires_at  TEXT NOT NULL,
                used_at     TEXT,
                created_ip  TEXT
            );
        """)
        # migracao: sessoes de dispositivo (pareamento)
        cols = {r["name"] for r in _conn.execute("PRAGMA table_info(user_sessions)")}
        if "kind" not in cols:
            _conn.execute("ALTER TABLE user_sessions ADD COLUMN kind TEXT NOT NULL DEFAULT 'web'")
        if "last_seen_at" not in cols:
            _conn.execute("ALTER TABLE user_sessions ADD COLUMN last_seen_at TEXT")
        # migracao: modelo padrao para abas novas (por usuario)
        ucols = {r["name"] for r in _conn.execute("PRAGMA table_info(users)")}
        if "default_model" not in ucols:
            _conn.execute("ALTER TABLE users ADD COLUMN default_model TEXT")


def _q(sql: str, params=(), *, one=False, all_=False, rowcount=False):
    """Executa uma query sob lock."""
    with _lock:
        cur = _conn.execute(sql, params)
        if one:
            return cur.fetchone()
        if all_:
            return cur.fetchall()
        if rowcount:
            return cur.rowcount
        return cur.lastrowid


# ── embedding ────────────────────────────────────────────────────────────────

def _pack(embedding) -> bytes:
    a = array.array("f", (float(x) for x in embedding))
    if sys.byteorder == "big":
        a.byteswap()
    return a.tobytes()


def _unpack(blob: bytes) -> array.array:
    a = array.array("f")
    a.frombytes(blob)
    if sys.byteorder == "big":
        a.byteswap()
    return a


def _cosine(a, b, norm_a: float) -> float:
    dot = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        nb += y * y
    if norm_a == 0.0 or nb == 0.0:
        return 0.0
    return dot / (norm_a * math.sqrt(nb))


# ── usuarios ─────────────────────────────────────────────────────────────────

def _user(row, *keys) -> dict:
    d = {k: row[k] for k in keys}
    if "is_admin" in d:
        d["is_admin"] = bool(d["is_admin"])
    for k in ("created_at", "last_login_at"):
        if k in d:
            d[k] = _dt(d[k])
    return d


_U = ("id", "email", "name", "is_admin", "created_at")


def create_user(email, name, password_hash, is_admin):
    email = email.lower().strip()
    now = _iso(_now())
    try:
        uid = _q(
            "INSERT INTO users (email, name, password_hash, is_admin, created_at) "
            "VALUES (?,?,?,?,?)",
            (email, name.strip(), password_hash, 1 if is_admin else 0, now),
        )
    except sqlite3.IntegrityError:
        return None
    return {"id": uid, "email": email, "name": name.strip(),
            "is_admin": bool(is_admin), "created_at": _dt(now)}


def get_user_by_id(user_id):
    r = _q("SELECT id,email,name,is_admin,created_at FROM users WHERE id=?",
           (user_id,), one=True)
    return _user(r, *_U) if r else None


def get_user_by_email(email):
    r = _q("SELECT id,email,name,is_admin,created_at,last_login_at "
           "FROM users WHERE email=?", (email.lower().strip(),), one=True)
    return _user(r, *_U, "last_login_at") if r else None


def get_user_with_hash(email):
    """(usuario_sem_hash, password_hash) ou None; usado por verify_password."""
    r = _q("SELECT id,email,name,password_hash,is_admin FROM users WHERE email=?",
           (email.lower().strip(),), one=True)
    if not r:
        return None
    return _user(r, "id", "email", "name", "is_admin"), r["password_hash"]


def count_users() -> int:
    return _q("SELECT COUNT(*) AS n FROM users", one=True)["n"]


def set_password_by_id(user_id, password_hash) -> bool:
    return _q("UPDATE users SET password_hash=? WHERE id=?",
              (password_hash, user_id), rowcount=True) == 1


def set_password_by_email(email, password_hash) -> bool:
    return _q("UPDATE users SET password_hash=? WHERE email=?",
              (password_hash, email.lower().strip()), rowcount=True) == 1


def touch_last_login(user_id):
    _q("UPDATE users SET last_login_at=? WHERE id=?", (_iso(_now()), user_id))


def get_user_default_model(user_id):
    row = _q("SELECT default_model FROM users WHERE id=?", (user_id,), one=True)
    return (row["default_model"] if row else None) or None


def set_user_default_model(user_id, model):
    return _q("UPDATE users SET default_model=? WHERE id=?", (model or None, user_id),
              rowcount=True) > 0


def list_users() -> list:
    rows = _q("""
        SELECT u.id,u.email,u.name,u.is_admin,u.created_at,u.last_login_at,
               (SELECT COUNT(*) FROM user_sessions s
                 WHERE s.user_id=u.id AND s.expires_at > ?) AS active_sessions
        FROM users u ORDER BY u.id
    """, (_iso(_now()),), all_=True)
    out = []
    for r in rows:
        d = _user(r, *_U, "last_login_at")
        d["active_sessions"] = r["active_sessions"]
        out.append(d)
    return out


def set_user_admin(user_id, is_admin) -> bool:
    return _q("UPDATE users SET is_admin=? WHERE id=?", (1 if is_admin else 0, user_id),
              rowcount=True) == 1


def delete_user(user_id) -> bool:
    return _q("DELETE FROM users WHERE id=?", (user_id,), rowcount=True) == 1


def logout_all_by_email(email):
    _q("DELETE FROM user_sessions WHERE user_id="
       "(SELECT id FROM users WHERE email=?)", (email.lower().strip(),))


# ── sessoes ──────────────────────────────────────────────────────────────────

def create_session(user_id, ttl_days, user_agent, ip, kind="web"):
    sid = str(uuid.uuid4())
    now = _now()
    _q("INSERT INTO user_sessions (id,user_id,created_at,expires_at,user_agent,ip,kind)"
       " VALUES (?,?,?,?,?,?,?)",
       (sid, user_id, _iso(now), _iso(now + timedelta(days=ttl_days)),
        user_agent[:512], ip[:64], kind))
    return sid


def get_session_user(session_id):
    r = _q("""SELECT u.id,u.email,u.name,u.is_admin
              FROM user_sessions s JOIN users u ON u.id=s.user_id
              WHERE s.id=? AND s.expires_at > ?""",
           (session_id, _iso(_now())), one=True)
    return _user(r, "id", "email", "name", "is_admin") if r else None


def delete_session(session_id):
    _q("DELETE FROM user_sessions WHERE id=?", (session_id,))


def delete_all_sessions(user_id, keep_session_id="") -> int:
    if keep_session_id:
        return _q("DELETE FROM user_sessions WHERE user_id=? AND id<>?",
                  (user_id, keep_session_id), rowcount=True)
    return _q("DELETE FROM user_sessions WHERE user_id=?", (user_id,),
              rowcount=True)


def cleanup_expired_sessions():
    _q("DELETE FROM user_sessions WHERE expires_at < ?", (_iso(_now()),))


# ── pareamento por QR Code / dispositivos ────────────────────────────────────

def create_pair_code(code_hash, ttl_seconds, user_id=None, ip=""):
    now = _now()
    expires = now + timedelta(seconds=ttl_seconds)
    with _lock:
        _conn.execute("BEGIN")
        try:
            _conn.execute("DELETE FROM pair_codes WHERE used_at IS NULL OR expires_at < ?",
                          (_iso(now - timedelta(days=1)),))
            _conn.execute("INSERT INTO pair_codes (code_hash,user_id,created_at,expires_at,created_ip)"
                          " VALUES (?,?,?,?,?)", (code_hash, user_id, _iso(now), _iso(expires), ip[:64]))
            _conn.execute("COMMIT")
        except Exception:
            _conn.execute("ROLLBACK")
            raise
    return expires


def peek_pair_code(code_hash):
    r = _q("SELECT user_id FROM pair_codes WHERE code_hash=? AND used_at IS NULL AND expires_at > ?",
           (code_hash, _iso(_now())), one=True)
    return {"user_id": r["user_id"]} if r else None


def consume_pair_code(code_hash):
    """Uso unico atomico: so quem muda used_at de NULL para agora ganha."""
    with _lock:
        r = _conn.execute("SELECT user_id FROM pair_codes WHERE code_hash=? AND used_at IS NULL "
                          "AND expires_at > ?", (code_hash, _iso(_now()))).fetchone()
        if not r:
            return None
        cur = _conn.execute("UPDATE pair_codes SET used_at=? WHERE code_hash=? AND used_at IS NULL",
                            (_iso(_now()), code_hash))
        return {"user_id": r["user_id"]} if cur.rowcount == 1 else None


def get_pair_default_user():
    r = _q("SELECT id,email,name,is_admin FROM users ORDER BY is_admin DESC, id LIMIT 1", one=True)
    return _user(r, "id", "email", "name", "is_admin") if r else None


def list_device_sessions(user_id):
    rows = _q("SELECT id,user_agent,created_at,last_seen_at FROM user_sessions "
              "WHERE user_id=? AND kind='device' AND expires_at > ? ORDER BY created_at DESC",
              (user_id, _iso(_now())), all_=True)
    return [{"id": r["id"], "user_agent": r["user_agent"], "created_at": _dt(r["created_at"]),
             "last_seen_at": _dt(r["last_seen_at"])} for r in rows]


def delete_device_session(user_id, session_id) -> bool:
    return _q("DELETE FROM user_sessions WHERE id=? AND user_id=? AND kind='device'",
              (session_id, user_id), rowcount=True) == 1


def delete_device_sessions(user_id) -> int:
    return _q("DELETE FROM user_sessions WHERE user_id=? AND kind='device'", (user_id,), rowcount=True)


def touch_session(session_id):
    _q("UPDATE user_sessions SET last_seen_at=? WHERE id=?", (_iso(_now()), session_id))


# ── mensagens / busca semantica ──────────────────────────────────────────────

def save_message(session_key, msg_type, text, ts, user_id, embedding):
    blob = _pack(embedding) if embedding else None
    _q("INSERT INTO messages (session_key,user_id,type,text,ts,embedding,created_at)"
       " VALUES (?,?,?,?,?,?,?)",
       (session_key, user_id, msg_type, text, ts, blob, _iso(_now())))


def search_messages_semantic(embedding, limit, session_key) -> list:
    q = array.array("f", (float(x) for x in embedding))
    norm_q = math.sqrt(sum(x * x for x in q))
    if session_key:
        rows = _q("SELECT session_key,type,text,ts,embedding FROM messages "
                  "WHERE embedding IS NOT NULL AND session_key=?",
                  (session_key,), all_=True)
    else:
        rows = _q("SELECT session_key,type,text,ts,embedding FROM messages "
                  "WHERE embedding IS NOT NULL", all_=True)
    scored = []
    for r in rows:
        v = _unpack(r["embedding"])
        if len(v) != len(q):      # dimensao diferente: nao comparavel
            continue
        scored.append({"session_key": r["session_key"], "type": r["type"],
                       "text": r["text"], "ts": r["ts"],
                       "score": _cosine(q, v, norm_q)})
    scored.sort(key=lambda d: d["score"], reverse=True)
    return scored[:limit]
