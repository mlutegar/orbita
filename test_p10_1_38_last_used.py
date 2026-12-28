# -*- coding: utf-8 -*-
"""P10.1.38 — `last_used` em /api/obrain/config (ordenação «Recentes» da barra do modo Brain).
Dados sintéticos; sem chamada real de IA.

Rodar:  python -m pytest test_p10_1_38_last_used.py -q
"""
import os
import sys
import time

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw.obrain import claude_cli
from cw.obrain import engine as eng

FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts", "fake_claude.py")


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_HOME", str(tmp_path / "fakehome"))
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path / "d"))
    os.makedirs(tmp_path / "d", exist_ok=True)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    from cw import gateway_errors
    e = claude_cli.ClaudeCliSessionEngine(lambda: [sys.executable, FAKE], lambda: dict(os.environ), str(tmp_path / "wd"), classify=gateway_errors.classify)
    reg = eng.Registry()
    reg.register(e)
    monkeypatch.setattr(cw, "_OB_ENGINES", reg)
    monkeypatch.setattr(cw, "_OB_SVC", None)
    pa, pb, pc = tmp_path / "ProjA", tmp_path / "ProjB", tmp_path / "ProjC"
    for p in (pa, pb, pc):
        p.mkdir()
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(tmp_path)])
    monkeypatch.setattr(cw.S, "paths", {f"{cw.norm(str(p))}::{i}": str(p) for i, p in enumerate((pa, pb, pc))}, raising=False)
    monkeypatch.setattr(cw.S, "session_meta", {}, raising=False)
    c = TestClient(cw.app, base_url="http://testserver")
    c.cookies.set("sid", cw.TOKEN)
    return type("E", (), dict(c=c, pa=str(pa), pb=str(pb), pc=str(pc)))


def rows(env):
    cfg = env.c.get("/api/obrain/config").json()
    return {r["name"]: r for r in cfg["projects"]}, cfg


def svc():
    return cw._OB_SVC


def test_last_used_presente_e_nulo_sem_conversa(env):
    r, _ = rows(env)
    assert {"ProjA", "ProjB", "ProjC"} <= set(r)
    for n in ("ProjA", "ProjB", "ProjC"):
        assert "last_used" in r[n] and r[n]["last_used"] is None          # Brain sem conversa: não quebra, vem nulo


def test_last_used_vem_de_conversations_updated_at_e_isola_projetos(env):
    r, _ = rows(env)
    s = svc()
    ka, kb = r["ProjA"]["key"], r["ProjB"]["key"]
    cva = s.open_conversation(ka)["conversation"]["id"]
    cvb = s.open_conversation(kb)["conversation"]["id"]
    s.store.add_message(cva, "user", "oi A")
    time.sleep(0.05)                                                           # resolução do relógio no Windows
    s.store.add_message(cvb, "user", "oi B")
    time.sleep(0.05)
    s.store.add_message(cva, "user", "de novo A")                         # A usado por último
    with s.store.tx(write=False) as c:
        ua = c.execute("SELECT updated_at FROM conversations WHERE id=?", (cva,)).fetchone()[0]
        ub = c.execute("SELECT updated_at FROM conversations WHERE id=?", (cvb,)).fetchone()[0]
    r2, _ = rows(env)
    assert r2["ProjA"]["last_used"] == ua and r2["ProjB"]["last_used"] == ub   # valor = conversations.updated_at
    assert r2["ProjA"]["last_used"] > r2["ProjB"]["last_used"]
    assert r2["ProjC"]["last_used"] is None                                    # outro projeto não contamina
    time.sleep(0.05)
    s.store.add_message(cvb, "user", "B agora")                                # só B muda
    r3, _ = rows(env)
    assert r3["ProjB"]["last_used"] > ub and r3["ProjA"]["last_used"] == ua and r3["ProjC"]["last_used"] is None
