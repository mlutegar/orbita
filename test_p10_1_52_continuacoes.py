# -*- coding: utf-8 -*-
"""P10.1.52 — dispensar continuação vale em todos os aparelhos; reabrir em duplo toque/duas janelas abre a sessão uma vez só.

Rodar:  python -m pytest test_p10_1_52_continuacoes.py -q
"""
import asyncio

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw.obrain.service import ServiceError
from cw.obrain.store import Store


def test_dispensar_restaurar_em_dois_aparelhos(tmp_path):
    pc, cel = Store(str(tmp_path / "b.db")), Store(str(tmp_path / "b.db"))
    antes = _count(pc)
    assert pc.set_followup_dismissed("proj", "m1#aa", True) == ["m1#aa"]
    assert cel.followup_dismissed("proj") == ["m1#aa"] and cel.followup_dismissed("outro") == []
    assert cel.set_followup_dismissed("proj", "m2#bb", True) == ["m1#aa", "m2#bb"]
    assert pc.set_followup_dismissed("proj", "m2#bb", True) == ["m1#aa", "m2#bb"]      # repetir não duplica
    assert cel.set_followup_dismissed("proj", "m1#aa", False) == ["m2#bb"]
    assert pc.followup_dismissed("proj") == ["m2#bb"]
    assert _count(pc) == antes      # estado, não auditoria


def _count(store):
    with store.tx(write=False) as c:
        return c.execute("SELECT COUNT(*) FROM changelog").fetchone()[0]


def test_reabertura_simultanea_abre_uma_vez(tmp_path, monkeypatch):
    key, opened = f"{cw.norm(str(tmp_path))}::s1", []

    async def fake_open(path, session_id=None, provider=None, **kw):
        opened.append(session_id)
        await asyncio.sleep(0.05)
        cw.S.clients[key] = object()

    monkeypatch.setattr(cw, "open_provider_session", fake_open)
    for fn in ("save_closed_tabs", "save_session_meta", "_broadcast_closed_tabs", "save_groups", "broadcast"):
        monkeypatch.setattr(cw, fn, lambda *a, **k: None)
    monkeypatch.setitem(cw.S.closed_tabs, key, {"path": str(tmp_path)})
    monkeypatch.setitem(cw.S.session_meta, key, {})
    try:
        async def duas():
            return await asyncio.gather(cw._closed_reopen_core(key), cw._closed_reopen_core(key))
        a, b = asyncio.run(duas())
        assert opened == ["s1"] and a[1] == b[1] == 200 and b[0]["already_open"]
    finally:
        cw.S.clients.pop(key, None)


def test_estado_dispensado_nunca_vira_instrucao_nem_exportacao(tmp_path, monkeypatch):
    """`fu_dismissed` divide a tabela user_instructions com as instruções: nenhuma leitura de instrução, contexto ou exportação pode vê-lo."""
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path / "d"))
    (tmp_path / "d").mkdir()
    (tmp_path / "P").mkdir()
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    monkeypatch.setattr(cw, "_OB_SVC", None)
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(tmp_path)])
    monkeypatch.setattr(cw.S, "paths", {f"{cw.norm(str(tmp_path / 'P'))}::a": str(tmp_path / "P")}, raising=False)
    mark = "SENTINELA_FU_DISPENSADA"
    with TestClient(cw.app, base_url="http://testserver") as c:
        c.cookies.set("sid", cw.TOKEN)
        assert c.get("/api/obrain/config").status_code == 200
        svc = cw._OB_SVC
        key = svc.norm(str(tmp_path / "P"))
        svc.sync_projects([{"path": str(tmp_path / "P"), "name": "P"}])
        svc.store.get_or_create_conversation(key, "P Brain", "")
        for k in ("", key, "global"):      # inclusive nas mesmas chaves que as instruções usam
            svc.store.set_followup_dismissed(k, mark, True)
        assert svc.store.followup_dismissed(key) == [mark]

        seen = [svc.instructions(), svc._guidelines(svc.load_cfg(), key), svc._guidelines(svc.load_cfg(), "global"),
                svc.instr_effective(key), svc.store.export(), svc.store.export(key), svc.export_markdown(None)]
        seen += [svc.instr_get(key, s) for s in ("corporate", "personal", "project")]
        seen += [svc.instr_export(key, s) for s in ("corporate", "personal", "project")]
        urls = ["config", "instructions", f"instr/effective?project={key}", f"export?project={key}", "export", "export?format=md"]
        urls += [f"{r}?project={key}&scope={s}" for r in ("instr", "instr/export") for s in ("corporate", "personal", "project")]
        for u in urls:
            r = c.get("/api/obrain/" + u)
            assert r.status_code == 200, (u, r.status_code)
            seen.append(r.text)
        assert mark not in repr(seen)
        with pytest.raises(ServiceError):
            svc.instr_get(key, "fu_dismissed")
