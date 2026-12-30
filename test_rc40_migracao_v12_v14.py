"""rc40 — migração do banco do Brain da v12 (rc39) direto para a v14 (13 = P10.1.33, 14 = P10.1.34) em uma passada."""
import os
import sqlite3
import time

import pytest

from cw.obrain import store as storemod


def _make_v(path, upto):
    c = sqlite3.connect(path)
    c.execute("PRAGMA foreign_keys=OFF")
    for v in range(1, upto + 1):
        for stmt in [s for s in storemod.MIGRATIONS[v].split(";") if s.strip()]:
            c.execute(stmt)
        c.execute(f"PRAGMA user_version={v}")
    t = time.time()
    c.execute("INSERT INTO conversations VALUES('c1','K','project','Conversa','claude',?,?)", (t, t))
    for i in range(1, 4):
        c.execute("INSERT INTO messages(id,conv_id,seq,role,content,status,created_at) VALUES(?,?,?,?,?,'ok',?)",
                  (f"m{i}", "c1", i, "user" if i % 2 else "assistant", f"mensagem {i} ç", t))
    c.execute("INSERT INTO prompts(id,project_key,code,objective,body,status,rev,sha,created_at,updated_at) VALUES('pr1','K','P1','o','corpo','sent',1,'s',?,?)", (t, t))
    c.execute("INSERT INTO prompt_runs(id,project_key,code,prompt_rev,prompt_sha,attempt,text,text_sha,cwd,state,created_at,updated_at,claude_session_id) "
              "VALUES('run_a','K','P1',1,'s',1,'t','h','/x','completed',?,?,'sess-1')", (t, t))
    c.commit()
    c.close()


def _count(db, t):
    c = sqlite3.connect(db)
    try:
        return c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    finally:
        c.close()


def test_schema_version_14_e_migracoes_sem_buraco():
    assert storemod.SCHEMA_VERSION == 16 and sorted(storemod.MIGRATIONS) == list(range(1, 17))      # P10.1.35 acrescentou a v15 (received_results)
    assert "brain_diagnostics" in storemod.MIGRATIONS[14] and "prompt_runs" in storemod.MIGRATIONS[13]


def test_v12_para_v14_uma_passada_preserva_dados_backup_e_idempotencia(tmp_path):
    db = str(tmp_path / "brain.sqlite3")
    _make_v(db, 12)
    s = storemod.Store(db)
    with s.tx(write=False) as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == storemod.SCHEMA_VERSION
        assert c.execute("SELECT name FROM sqlite_master WHERE name='brain_diagnostics'").fetchone()
        assert "stop_reason" in {r[1] for r in c.execute("PRAGMA table_info(prompt_runs)")}
        assert c.execute("SELECT state, claude_session_id FROM prompt_runs").fetchone()[:] == ("completed", "sess-1")
    assert [_count(db, t) for t in ("conversations", "messages", "prompts", "prompt_runs")] == [1, 3, 1, 1]
    bk = os.path.join(str(tmp_path), "backups", "pre-migracao")
    files = [f for f in os.listdir(bk) if f.endswith(".sqlite3")]
    assert len(files) == 1 and files[0].startswith("brain-v12-")
    storemod.Store(db)                                   # segunda abertura: nada a fazer, nenhum backup novo
    assert len([f for f in os.listdir(bk) if f.endswith(".sqlite3")]) == 1 and s.integrity()


def test_v13_para_v14_e_codigo_antigo_recusa_banco_v14(tmp_path, monkeypatch):
    db = str(tmp_path / "brain.sqlite3")
    _make_v(db, 13)
    storemod.Store(db)
    assert sqlite3.connect(db).execute("PRAGMA user_version").fetchone()[0] == 16
    monkeypatch.setattr(storemod, "SCHEMA_VERSION", 12)  # "código da rc39"
    with pytest.raises(storemod.StoreError) as e:
        storemod.Store(db)
    assert e.value.code == "db_too_new"
    assert sqlite3.connect(db).execute("PRAGMA user_version").fetchone()[0] == 16 and _count(db, "messages") == 3
