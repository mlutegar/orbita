# -*- coding: utf-8 -*-
"""
claude_web_db.py — PostgreSQL + pgvector para o Claude Web

Funcionalidades:
  - Pool de conexão async (asyncpg)
  - Tabelas: users, user_sessions, messages (com embedding vetorial)
  - Hash de senha com bcrypt (passlib)
  - Busca semântica via pgvector (coluna embedding vector(1536))

Uso:
  await init_db()          # no startup do servidor
  await close_db()         # no shutdown

Se DATABASE_URL não estiver definida, o módulo opera em modo
"desabilitado" e todas as funções retornam None/False sem erros.
"""

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

log = logging.getLogger(__name__)

import claude_web_db_sqlite as _sq

# ── Dependências opcionais ───────────────────────────────────────────────────

try:
    import asyncpg
    HAS_ASYNCPG = True
except ImportError:
    HAS_ASYNCPG = False
    log.warning(
        "asyncpg não instalado — banco de dados desabilitado. "
        "Instale com: pip install asyncpg passlib[bcrypt]"
    )

try:
    import bcrypt as _bcrypt
    HAS_PASSLIB = True   # nome mantido por compatibilidade com o restante do módulo
except ImportError:
    HAS_PASSLIB = False
    log.warning("bcrypt não instalado — autenticação por senha desabilitada.")


# ── Hash de senha (bcrypt direto) ──────────────────────────────────────────────
# Usamos a lib `bcrypt` diretamente em vez de passlib: o passlib 1.7.4 está
# abandonado e é incompatível com bcrypt >= 4.1 (quebra ao sondar a versão e ao
# truncar senhas > 72 bytes). O bcrypt tem limite de 72 bytes, então truncamos
# explicitamente antes de hashear/verificar.
_BCRYPT_MAX = 72


def _pw_hash(password: str) -> str:
    pw = password.encode("utf-8")[:_BCRYPT_MAX]
    return _bcrypt.hashpw(pw, _bcrypt.gensalt()).decode("utf-8")


def _pw_verify(password: str, password_hash: str) -> bool:
    try:
        pw = password.encode("utf-8")[:_BCRYPT_MAX]
        return _bcrypt.checkpw(pw, password_hash.encode("utf-8"))
    except Exception:
        return False


# Hash fixo usado para comparação em tempo constante quando o e-mail não existe
# (evita timing attack que revelaria se o e-mail está cadastrado).
_DUMMY_HASH = _bcrypt.hashpw(b"dummy-password", _bcrypt.gensalt()).decode("utf-8") if HAS_PASSLIB else ""

# ── Estado global ─────────────────────────────────────────────────────────────

_pool: Optional[object] = None   # asyncpg.Pool quando conectado
DATABASE_URL: str = os.environ.get("DATABASE_URL", "")
SESSION_TTL_DAYS: int = 30


# ── Inicialização ─────────────────────────────────────────────────────────────

# Backend ativo: "postgres", "sqlite" ou None (desabilitado).
# SQLite e usado quando nao ha DATABASE_URL e SQLITE_PATH foi definido pelo
# claude_web.py (app instalado/congelado, ou ORBITA_DB=sqlite).
BACKEND: Optional[str] = None
SQLITE_PATH: str = ""


async def init_db(database_url: str = "") -> bool:
    """
    Conecta ao banco e cria as tabelas (se nao existirem).
    Postgres se houver DATABASE_URL; senao SQLite se SQLITE_PATH estiver definido.
    Retorna True se bem-sucedido.
    """
    global _pool, DATABASE_URL, BACKEND
    url = database_url or DATABASE_URL
    if not url:
        if SQLITE_PATH:
            try:
                await asyncio.to_thread(_sq.open_db, SQLITE_PATH)
                BACKEND = "sqlite"
                log.info("Banco de dados SQLite aberto: %s", SQLITE_PATH)
                return True
            except Exception as e:
                log.error("Erro ao abrir o SQLite: %s", e)
                return False
        log.info("DATABASE_URL nao definida - banco de dados desabilitado.")
        return False
    if not HAS_ASYNCPG:
        return False
    try:
        _pool = await asyncpg.create_pool(url, min_size=2, max_size=10,
                                           command_timeout=30)
        await _create_tables()
        BACKEND = "postgres"
        log.info("Banco de dados PostgreSQL conectado.")
        return True
    except Exception as e:
        log.error("Erro ao conectar ao banco de dados: %s", e)
        _pool = None
        return False


async def close_db():
    """Fecha o pool/conexao."""
    global _pool, BACKEND
    if _pool:
        await _pool.close()
        _pool = None
    if _sq.is_open():
        await asyncio.to_thread(_sq.close_db)
    BACKEND = None


def db_enabled() -> bool:
    """Retorna True se o banco esta conectado e disponivel."""
    return _pool is not None or _sq.is_open()


async def _create_tables():
    """Cria extensões e tabelas necessárias (idempotente)."""
    async with _pool.acquire() as conn:
        # pgvector — o nome da EXTENSÃO é "vector" (o pacote/imagem chama-se
        # pgvector, mas CREATE EXTENSION usa "vector").
        await conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")

        # Usuários
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id            SERIAL PRIMARY KEY,
                email         TEXT UNIQUE NOT NULL,
                name          TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                is_admin      BOOLEAN NOT NULL DEFAULT false,
                created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
            );
        """)
        # Migração idempotente: coluna de auditoria de último login.
        await conn.execute(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMPTZ;"
        )
        # Migração idempotente: modelo padrão para abas novas (por usuário).
        await conn.execute(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS default_model TEXT;"
        )

        # Sessões de autenticação (login web)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS user_sessions (
                id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                user_id     INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
                expires_at  TIMESTAMPTZ NOT NULL,
                user_agent  TEXT,
                ip          TEXT
            );
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS user_sessions_user_id_idx
            ON user_sessions (user_id);
        """)
        # Pareamento do celular: sessoes de dispositivo + codigos de uso unico.
        await conn.execute("ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS kind TEXT NOT NULL DEFAULT 'web';")
        await conn.execute("ALTER TABLE user_sessions ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMPTZ;")
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS pair_codes (
                code_hash   TEXT PRIMARY KEY,
                user_id     INT REFERENCES users(id) ON DELETE CASCADE,
                created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
                expires_at  TIMESTAMPTZ NOT NULL,
                used_at     TIMESTAMPTZ,
                created_ip  TEXT
            );
        """)

        # Mensagens com suporte a embedding vetorial
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id          BIGSERIAL PRIMARY KEY,
                session_key TEXT NOT NULL,
                user_id     INT REFERENCES users(id) ON DELETE SET NULL,
                type        TEXT NOT NULL,
                text        TEXT NOT NULL,
                ts          DOUBLE PRECISION,
                embedding   vector(1536),
                created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
            );
        """)
        await conn.execute("""
            CREATE INDEX IF NOT EXISTS messages_session_key_idx
            ON messages (session_key);
        """)
        # Índice vetorial só é criado quando há dados suficientes;
        # por ora criamos apenas se a extensão suportar (não falha se não tiver dados)
        try:
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS messages_embedding_idx
                ON messages USING ivfflat (embedding vector_cosine_ops)
                WITH (lists = 100);
            """)
        except Exception:
            pass  # Ignora se não houver dados suficientes para ivfflat


# ── Usuários ──────────────────────────────────────────────────────────────────

async def create_user(email: str, name: str, password: str,
                       is_admin: bool = False) -> Optional[dict]:
    """
    Cria um novo usuário.
    Retorna o usuário criado (sem password_hash) ou None se e-mail já existe.
    """
    if not db_enabled() or not HAS_PASSLIB:
        return None
    password_hash = _pw_hash(password)
    async with _pool.acquire() as conn:
        try:
            row = await conn.fetchrow("""
                INSERT INTO users (email, name, password_hash, is_admin)
                VALUES ($1, $2, $3, $4)
                RETURNING id, email, name, is_admin, created_at
            """, email.lower().strip(), name.strip(), password_hash, is_admin)
            return dict(row) if row else None
        except Exception as e:
            if "unique" in str(e).lower():
                return None
            raise


async def get_user_by_id(user_id: int) -> Optional[dict]:
    if not db_enabled():
        return None
    async with _pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, email, name, is_admin, created_at FROM users WHERE id=$1",
            user_id
        )
        return dict(row) if row else None


async def verify_password(email: str, password: str) -> Optional[dict]:
    """
    Verifica e-mail + senha.
    Retorna o usuário (sem password_hash) se correto, None caso contrário.
    """
    if not db_enabled() or not HAS_PASSLIB:
        return None
    async with _pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, email, name, password_hash, is_admin FROM users WHERE email=$1",
            email.lower().strip()
        )
    if not row:
        # Tempo constante para evitar timing attacks
        _pw_verify(password, _DUMMY_HASH)
        return None
    user = dict(row)
    if not _pw_verify(password, user.pop("password_hash")):
        return None
    return user


async def count_users() -> int:
    """Retorna quantos usuários existem no banco."""
    if not db_enabled():
        return 0
    async with _pool.acquire() as conn:
        return await conn.fetchval("SELECT COUNT(*) FROM users") or 0


async def update_user_password(user_id: int, new_password: str) -> bool:
    if not db_enabled() or not HAS_PASSLIB:
        return False
    password_hash = _pw_hash(new_password)
    async with _pool.acquire() as conn:
        result = await conn.execute(
            "UPDATE users SET password_hash=$1 WHERE id=$2",
            password_hash, user_id
        )
        return result.endswith("1")


# Política de senha única (usada no registro, criação e troca de senha).
PASSWORD_MIN_LEN = 8


def validate_password(password: str) -> Optional[str]:
    """Retorna uma mensagem de erro se a senha for inválida, ou None se OK."""
    if not password or len(password) < PASSWORD_MIN_LEN:
        return f"a senha deve ter ao menos {PASSWORD_MIN_LEN} caracteres"
    if len(password.encode("utf-8")) > _BCRYPT_MAX:
        return f"a senha deve ter no máximo {_BCRYPT_MAX} bytes"
    return None


async def touch_last_login(user_id: int):
    """Registra o momento do último login (auditoria)."""
    if not db_enabled():
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                "UPDATE users SET last_login_at = now() WHERE id=$1", user_id
            )
    except Exception:
        pass


async def get_user_default_model(user_id: int) -> Optional[str]:
    """Modelo padrão para abas novas do usuário (None = nunca definido)."""
    if not db_enabled():
        return None
    async with _pool.acquire() as conn:
        row = await conn.fetchrow("SELECT default_model FROM users WHERE id=$1", user_id)
    return (row["default_model"] if row else None) or None


async def set_user_default_model(user_id: int, model: str) -> bool:
    if not db_enabled():
        return False
    async with _pool.acquire() as conn:
        res = await conn.execute(
            "UPDATE users SET default_model=$2 WHERE id=$1", user_id, model or None)
    return res.endswith(" 1")


async def list_users() -> list:
    """Lista todos os usuários (sem hash), com contagem de sessões ativas."""
    if not db_enabled():
        return []
    async with _pool.acquire() as conn:
        rows = await conn.fetch("""
            SELECT u.id, u.email, u.name, u.is_admin, u.created_at, u.last_login_at,
                   (SELECT COUNT(*) FROM user_sessions s
                    WHERE s.user_id = u.id AND s.expires_at > now()) AS active_sessions
            FROM users u
            ORDER BY u.id
        """)
        return [dict(r) for r in rows]


async def set_user_admin(user_id: int, is_admin: bool) -> bool:
    """Liga/desliga o papel de administrador de um usuário."""
    if not db_enabled():
        return False
    async with _pool.acquire() as conn:
        result = await conn.execute("UPDATE users SET is_admin=$2 WHERE id=$1", user_id, bool(is_admin))
        return result.endswith("1")


async def delete_user(user_id: int) -> bool:
    """Remove um usuário (e suas sessões via ON DELETE CASCADE)."""
    if not db_enabled():
        return False
    async with _pool.acquire() as conn:
        result = await conn.execute("DELETE FROM users WHERE id=$1", user_id)
        return result.endswith("1")


async def get_user_by_email(email: str) -> Optional[dict]:
    """
    Busca um usuário por email.
    Retorna o usuário (sem password_hash) se encontrado, None caso contrário.
    """
    if not db_enabled():
        return None
    async with _pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, email, name, is_admin, created_at, last_login_at FROM users WHERE email=$1",
            email.lower().strip()
        )
    return dict(row) if row else None


async def reset_user_password(email: str, new_password: str) -> bool:
    """
    Redefine a senha de um usuário via email.
    Retorna True se bem-sucedido, False se email não encontrado.
    """
    if not db_enabled() or not HAS_PASSLIB:
        return False
    password_hash = _pw_hash(new_password)
    async with _pool.acquire() as conn:
        result = await conn.execute(
            "UPDATE users SET password_hash=$1 WHERE email=$2",
            password_hash, email.lower().strip()
        )
        return result.endswith("1")


async def logout_all_user_sessions_by_email(email: str):
    """Invalida todas as sessões de um usuário (via email)."""
    if not db_enabled():
        return
    async with _pool.acquire() as conn:
        await conn.execute("""
            DELETE FROM user_sessions
            WHERE user_id = (SELECT id FROM users WHERE email=$1)
        """, email.lower().strip())


# ── Sessões de autenticação ───────────────────────────────────────────────────

async def create_user_session(user_id: int, user_agent: str = "",
                               ip: str = "", kind: str = "web") -> Optional[str]:
    """Cria uma sessão ('web' = login normal; 'device' = celular pareado). Retorna o UUID."""
    if not db_enabled():
        return None
    expires_at = datetime.now(timezone.utc) + timedelta(days=SESSION_TTL_DAYS)
    async with _pool.acquire() as conn:
        row = await conn.fetchrow("""
            INSERT INTO user_sessions (user_id, expires_at, user_agent, ip, kind)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id::text
        """, user_id, expires_at, user_agent[:512], ip[:64], kind)
        return row["id"] if row else None


async def get_session_user(session_id: str) -> Optional[dict]:
    """
    Busca usuário a partir do UUID de sessão.
    Retorna None se a sessão não existir ou estiver expirada.
    """
    if not db_enabled() or not session_id:
        return None
    try:
        async with _pool.acquire() as conn:
            row = await conn.fetchrow("""
                SELECT u.id, u.email, u.name, u.is_admin
                FROM user_sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.id = $1::uuid
                  AND s.expires_at > now()
            """, session_id)
            return dict(row) if row else None
    except Exception:
        return None


async def delete_user_session(session_id: str):
    """Remove uma sessão (logout)."""
    if not db_enabled() or not session_id:
        return
    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM user_sessions WHERE id=$1::uuid", session_id
            )
    except Exception:
        pass


async def delete_all_user_sessions(user_id: int, keep_session_id: str = "") -> int:
    """
    Remove todas as sessões de um usuário (logout em todos os dispositivos).
    Se `keep_session_id` for passado, essa sessão é preservada (ex.: a atual).
    Retorna quantas foram removidas.
    """
    if not db_enabled():
        return 0
    async with _pool.acquire() as conn:
        if keep_session_id:
            try:
                result = await conn.execute(
                    "DELETE FROM user_sessions WHERE user_id=$1 AND id <> $2::uuid",
                    user_id, keep_session_id,
                )
            except Exception:
                result = await conn.execute(
                    "DELETE FROM user_sessions WHERE user_id=$1", user_id
                )
        else:
            result = await conn.execute(
                "DELETE FROM user_sessions WHERE user_id=$1", user_id
            )
    try:
        return int(result.split()[-1])
    except Exception:
        return 0


async def cleanup_expired_sessions():
    """Remove sessões expiradas. Pode ser chamado periodicamente."""
    if not db_enabled():
        return
    async with _pool.acquire() as conn:
        deleted = await conn.execute(
            "DELETE FROM user_sessions WHERE expires_at < now()"
        )
        log.debug("Sessões expiradas removidas: %s", deleted)


# ── Mensagens / Busca semântica ───────────────────────────────────────────────

async def save_message(session_key: str, msg_type: str, text: str, ts: float,
                        user_id: Optional[int] = None,
                        embedding: Optional[list] = None):
    """
    Salva uma mensagem no banco.
    embedding: lista de floats (ex.: 1536 dims para text-embedding-3-small)
    """
    if not db_enabled():
        return
    vec_str = None
    if embedding:
        vec_str = "[" + ",".join(str(float(x)) for x in embedding) + "]"
    async with _pool.acquire() as conn:
        await conn.execute("""
            INSERT INTO messages (session_key, user_id, type, text, ts, embedding)
            VALUES ($1, $2, $3, $4, $5, $6::vector)
        """, session_key, user_id, msg_type, text, ts, vec_str)


async def search_messages_semantic(embedding: list, limit: int = 20,
                                    session_key: str = "") -> list:
    """
    Busca semântica por similaridade coseno.
    Retorna lista de dicts com session_key, type, text, ts, score.
    """
    if not db_enabled():
        return []
    vec_str = "[" + ",".join(str(float(x)) for x in embedding) + "]"
    async with _pool.acquire() as conn:
        if session_key:
            rows = await conn.fetch("""
                SELECT session_key, type, text, ts,
                       1 - (embedding <=> $1::vector) AS score
                FROM messages
                WHERE embedding IS NOT NULL
                  AND session_key = $3
                ORDER BY embedding <=> $1::vector
                LIMIT $2
            """, vec_str, limit, session_key)
        else:
            rows = await conn.fetch("""
                SELECT session_key, type, text, ts,
                       1 - (embedding <=> $1::vector) AS score
                FROM messages
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> $1::vector
                LIMIT $2
            """, vec_str, limit)
        return [dict(r) for r in rows]


# ── Pareamento por QR Code / dispositivos ─────────────────────────────────────

async def create_pair_code(code_hash: str, ttl_seconds: int, user_id=None, ip: str = ""):
    """Guarda o hash de um codigo novo e INVALIDA os anteriores ainda nao usados."""
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)
    async with _pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM pair_codes WHERE used_at IS NULL OR expires_at < now() - interval '1 day'")
            await conn.execute(
                "INSERT INTO pair_codes (code_hash, user_id, expires_at, created_ip) VALUES ($1,$2,$3,$4)",
                code_hash, user_id, expires_at, ip[:64])
    return expires_at


async def peek_pair_code(code_hash: str):
    """{'user_id': id|None} se o codigo existe, nao foi usado e nao expirou; senao None."""
    async with _pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT user_id FROM pair_codes WHERE code_hash=$1 AND used_at IS NULL AND expires_at > now()",
            code_hash)
    return {"user_id": row["user_id"]} if row else None


async def consume_pair_code(code_hash: str):
    """Consome (uso unico, atomico). {'user_id':...} se consumiu agora; None se invalido/usado/expirado."""
    async with _pool.acquire() as conn:
        row = await conn.fetchrow(
            "UPDATE pair_codes SET used_at=now() WHERE code_hash=$1 AND used_at IS NULL "
            "AND expires_at > now() RETURNING user_id", code_hash)
    return {"user_id": row["user_id"]} if row else None


async def get_pair_default_user():
    """Usuario que recebe o dispositivo quando o codigo nao veio de um usuario logado: o admin."""
    async with _pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, email, name, is_admin FROM users ORDER BY is_admin DESC, id LIMIT 1")
    return dict(row) if row else None


async def list_device_sessions(user_id: int) -> list:
    async with _pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT id::text AS id, user_agent, created_at, last_seen_at FROM user_sessions "
            "WHERE user_id=$1 AND kind='device' AND expires_at > now() ORDER BY created_at DESC", user_id)
    return [dict(r) for r in rows]


async def delete_device_session(user_id: int, session_id: str) -> bool:
    try:
        async with _pool.acquire() as conn:
            res = await conn.execute(
                "DELETE FROM user_sessions WHERE id=$1::uuid AND user_id=$2 AND kind='device'",
                session_id, user_id)
        return res.endswith(" 1")
    except Exception:
        return False


async def delete_device_sessions(user_id: int) -> int:
    async with _pool.acquire() as conn:
        res = await conn.execute(
            "DELETE FROM user_sessions WHERE user_id=$1 AND kind='device'", user_id)
    try:
        return int(res.split()[-1])
    except Exception:
        return 0


async def touch_session(session_id: str):
    try:
        async with _pool.acquire() as conn:
            await conn.execute("UPDATE user_sessions SET last_seen_at=now() WHERE id=$1::uuid", session_id)
    except Exception:
        pass


# ── Despacho SQLite ──────────────────────────────────────────────────────────
# Mantem a interface publica acima identica nos dois backends. Cada funcao
# publica abaixo e embrulhada: com BACKEND == "sqlite" roda a versao SQLite
# (em thread, via asyncio.to_thread); caso contrario, a versao Postgres.

async def _sq_create_user(email, name, password, is_admin=False):
    if not HAS_PASSLIB:
        return None
    return await asyncio.to_thread(
        _sq.create_user, email, name, _pw_hash(password), is_admin)


async def _sq_get_user_by_id(user_id):
    return await asyncio.to_thread(_sq.get_user_by_id, user_id)


async def _sq_verify_password(email, password):
    if not HAS_PASSLIB:
        return None
    found = await asyncio.to_thread(_sq.get_user_with_hash, email)
    if not found:
        _pw_verify(password, _DUMMY_HASH)   # tempo constante
        return None
    user, pw_hash = found
    return user if _pw_verify(password, pw_hash) else None


async def _sq_count_users():
    return await asyncio.to_thread(_sq.count_users)


async def _sq_update_user_password(user_id, new_password):
    if not HAS_PASSLIB:
        return False
    return await asyncio.to_thread(
        _sq.set_password_by_id, user_id, _pw_hash(new_password))


async def _sq_touch_last_login(user_id):
    try:
        await asyncio.to_thread(_sq.touch_last_login, user_id)
    except Exception:
        pass


async def _sq_get_user_default_model(user_id):
    return await asyncio.to_thread(_sq.get_user_default_model, user_id)


async def _sq_set_user_default_model(user_id, model):
    return await asyncio.to_thread(_sq.set_user_default_model, user_id, model)


async def _sq_list_users():
    return await asyncio.to_thread(_sq.list_users)


async def _sq_set_user_admin(user_id, is_admin):
    return await asyncio.to_thread(_sq.set_user_admin, user_id, is_admin)


async def _sq_delete_user(user_id):
    return await asyncio.to_thread(_sq.delete_user, user_id)


async def _sq_get_user_by_email(email):
    return await asyncio.to_thread(_sq.get_user_by_email, email)


async def _sq_reset_user_password(email, new_password):
    if not HAS_PASSLIB:
        return False
    return await asyncio.to_thread(
        _sq.set_password_by_email, email, _pw_hash(new_password))


async def _sq_logout_all_user_sessions_by_email(email):
    await asyncio.to_thread(_sq.logout_all_by_email, email)


async def _sq_create_user_session(user_id, user_agent="", ip="", kind="web"):
    return await asyncio.to_thread(
        _sq.create_session, user_id, SESSION_TTL_DAYS, user_agent, ip, kind)


async def _sq_get_session_user(session_id):
    if not session_id:
        return None
    try:
        return await asyncio.to_thread(_sq.get_session_user, session_id)
    except Exception:
        return None


async def _sq_delete_user_session(session_id):
    if session_id:
        try:
            await asyncio.to_thread(_sq.delete_session, session_id)
        except Exception:
            pass


async def _sq_delete_all_user_sessions(user_id, keep_session_id=""):
    return await asyncio.to_thread(
        _sq.delete_all_sessions, user_id, keep_session_id)


async def _sq_cleanup_expired_sessions():
    await asyncio.to_thread(_sq.cleanup_expired_sessions)


async def _sq_save_message(session_key, msg_type, text, ts, user_id=None,
                           embedding=None):
    await asyncio.to_thread(_sq.save_message, session_key, msg_type, text, ts,
                            user_id, embedding)


async def _sq_search_messages_semantic(embedding, limit=20, session_key=""):
    return await asyncio.to_thread(
        _sq.search_messages_semantic, embedding, limit, session_key)


# ── Pareamento (SQLite) ──────────────────────────────────────────────────────

async def _sq_create_pair_code(code_hash, ttl_seconds, user_id=None, ip=""):
    return await asyncio.to_thread(_sq.create_pair_code, code_hash, ttl_seconds, user_id, ip)


async def _sq_peek_pair_code(code_hash):
    return await asyncio.to_thread(_sq.peek_pair_code, code_hash)


async def _sq_consume_pair_code(code_hash):
    return await asyncio.to_thread(_sq.consume_pair_code, code_hash)


async def _sq_get_pair_default_user():
    return await asyncio.to_thread(_sq.get_pair_default_user)


async def _sq_list_device_sessions(user_id):
    return await asyncio.to_thread(_sq.list_device_sessions, user_id)


async def _sq_delete_device_session(user_id, session_id):
    return await asyncio.to_thread(_sq.delete_device_session, user_id, session_id)


async def _sq_delete_device_sessions(user_id):
    return await asyncio.to_thread(_sq.delete_device_sessions, user_id)


async def _sq_touch_session(session_id):
    await asyncio.to_thread(_sq.touch_session, session_id)


def _dispatch(name: str):
    pg_impl = globals()[name]
    sq_impl = globals()["_sq_" + name]

    async def wrapper(*args, **kwargs):
        if BACKEND == "sqlite":
            return await sq_impl(*args, **kwargs)
        return await pg_impl(*args, **kwargs)

    wrapper.__name__ = name
    wrapper.__doc__ = pg_impl.__doc__
    return wrapper


for _n in ("create_user", "get_user_by_id", "verify_password", "count_users",
           "update_user_password", "touch_last_login", "list_users",
           "delete_user", "set_user_admin", "get_user_by_email", "reset_user_password",
           "logout_all_user_sessions_by_email", "create_user_session",
           "get_session_user", "delete_user_session", "delete_all_user_sessions",
           "cleanup_expired_sessions", "save_message",
           "search_messages_semantic", "create_pair_code", "peek_pair_code",
           "consume_pair_code", "get_pair_default_user", "list_device_sessions",
           "delete_device_session", "delete_device_sessions", "touch_session",
           "get_user_default_model", "set_user_default_model"):
    globals()[_n] = _dispatch(_n)
del _n
