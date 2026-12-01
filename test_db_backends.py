"""Paridade dos backends de banco (SQLite e Postgres) - mesma interface.

Rodar:  python -m pytest test_db_backends.py -q
SQLite roda sempre. Postgres roda se ORBITA_TEST_PG_URL estiver definida, p.ex.
um container temporario:
  docker run -d --name orbita-test-pg -e POSTGRES_PASSWORD=x -e POSTGRES_DB=t \
      -p 127.0.0.1:54329:5432 pgvector/pgvector:pg16
  ORBITA_TEST_PG_URL=postgresql://postgres:x@127.0.0.1:54329/t
"""
import asyncio
import importlib
import os

import pytest

import claude_web_db as db

PG_URL = os.environ.get("ORBITA_TEST_PG_URL", "")


def _backends():
    out = ["sqlite"]
    if PG_URL:
        out.append("postgres")
    return out


async def _fresh(kind, tmp_path):
    importlib.reload(db)          # estado limpo (BACKEND, pool, SQLITE_PATH)
    if kind == "sqlite":
        db.DATABASE_URL = ""
        db.SQLITE_PATH = str(tmp_path / "t.db")
        assert await db.init_db()
        assert db.BACKEND == "sqlite"
    else:
        db.DATABASE_URL = PG_URL
        assert await db.init_db()
        assert db.BACKEND == "postgres"
        async with db._pool.acquire() as c:
            await c.execute("TRUNCATE messages, user_sessions, users "
                            "RESTART IDENTITY CASCADE")
            # O ivfflat (lists=100) criado em tabela vazia devolve resultados
            # incompletos; para comparar a semantica exata, usa varredura exata.
            await c.execute("DROP INDEX IF EXISTS messages_embedding_idx")


def _vec(*head, dim=1536):
    return list(head) + [0.0] * (dim - len(head))


async def _scenario():
    # usuarios
    assert await db.count_users() == 0
    u = await db.create_user("A@x.com ", "Ana", "senha-forte-1", is_admin=True)
    assert u["email"] == "a@x.com" and u["is_admin"] is True and u["id"]
    assert await db.create_user("a@x.com", "Dup", "senha-forte-1") is None
    assert await db.count_users() == 1
    assert (await db.verify_password("a@x.com", "senha-forte-1"))["id"] == u["id"]
    assert await db.verify_password("a@x.com", "errada") is None
    assert await db.verify_password("nao@existe", "x") is None
    got = await db.get_user_by_email("A@X.COM")
    assert got["id"] == u["id"] and got["last_login_at"] is None
    assert (await db.get_user_by_id(u["id"]))["name"] == "Ana"

    # troca/reset de senha
    assert await db.update_user_password(u["id"], "outra-senha-2")
    assert await db.verify_password("a@x.com", "senha-forte-1") is None
    assert await db.verify_password("a@x.com", "outra-senha-2")
    assert await db.reset_user_password("a@x.com", "reset-senha-3")
    assert not await db.reset_user_password("zz@x.com", "reset-senha-3")
    await db.touch_last_login(u["id"])
    assert (await db.get_user_by_email("a@x.com"))["last_login_at"] is not None

    # sessoes
    s1 = await db.create_user_session(u["id"], "ua", "127.0.0.1")
    s2 = await db.create_user_session(u["id"], "ua", "127.0.0.1")
    assert (await db.get_session_user(s1))["email"] == "a@x.com"
    assert await db.get_session_user("00000000-0000-0000-0000-000000000000") is None
    assert await db.get_session_user("lixo") is None
    users = await db.list_users()
    assert users[0]["active_sessions"] == 2
    assert await db.delete_all_user_sessions(u["id"], keep_session_id=s1) == 1
    assert await db.get_session_user(s2) is None
    assert await db.get_session_user(s1)
    await db.delete_user_session(s1)
    assert await db.get_session_user(s1) is None
    await db.create_user_session(u["id"])
    await db.logout_all_user_sessions_by_email("a@x.com")
    await db.cleanup_expired_sessions()

    # mensagens + busca semantica (cosseno)
    await db.save_message("k1", "user", "perto", 1.0, u["id"], _vec(1, 0.1))
    await db.save_message("k1", "assistant", "meio", 2.0, u["id"], _vec(1, 1))
    await db.save_message("k2", "user", "longe", 3.0, None, _vec(0, 1))
    await db.save_message("k2", "user", "sem embedding", 4.0)
    hits = await db.search_messages_semantic(_vec(1, 0), limit=10)
    assert [h["text"] for h in hits] == ["perto", "meio", "longe"]
    assert hits[0]["score"] == pytest.approx(0.995, abs=1e-3)
    assert hits[1]["score"] == pytest.approx(0.7071, abs=1e-3)
    assert hits[2]["score"] == pytest.approx(0.0, abs=1e-6)
    assert set(hits[0]) >= {"session_key", "type", "text", "ts", "score"}
    assert len(await db.search_messages_semantic(_vec(1, 0), limit=1)) == 1
    only = await db.search_messages_semantic(_vec(1, 0), 10, session_key="k2")
    assert [h["text"] for h in only] == ["longe"]

    # remocao
    assert await db.delete_user(u["id"])
    assert await db.count_users() == 0
    assert not await db.delete_user(u["id"])


@pytest.mark.parametrize("kind", _backends())
def test_backend_parity(kind, tmp_path):
    async def go():
        await _fresh(kind, tmp_path)
        try:
            await _scenario()
        finally:
            await db.close_db()
    asyncio.run(go())


def test_sqlite_embedding_is_float32_blob(tmp_path):
    async def go():
        await _fresh("sqlite", tmp_path)
        try:
            await db.save_message("k", "user", "t", 1.0, None, [0.5, -2.0, 3.25])
            row = db._sq._q("SELECT embedding FROM messages", one=True)
            assert isinstance(row["embedding"], bytes) and len(row["embedding"]) == 12
            import struct
            assert struct.unpack("<3f", row["embedding"]) == (0.5, -2.0, 3.25)
            # dimensao diferente nao quebra a busca: e ignorada
            assert await db.search_messages_semantic([1.0, 0.0]) == []
        finally:
            await db.close_db()
    asyncio.run(go())


def test_disabled_without_url_or_sqlite_path():
    async def go():
        importlib.reload(db)
        db.DATABASE_URL = ""
        db.SQLITE_PATH = ""
        assert await db.init_db() is False
        assert db.db_enabled() is False
        assert await db.count_users() == 0
    asyncio.run(go())
