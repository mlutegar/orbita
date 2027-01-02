# -*- coding: utf-8 -*-
"""P10.1.52 — dispensar continuação vale em todos os aparelhos; reabrir em duplo toque/duas janelas abre a sessão uma vez só.

Rodar:  python -m pytest test_p10_1_52_continuacoes.py -q
"""
import asyncio

import claude_web as cw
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
