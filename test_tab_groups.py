"""Testes do vínculo aba→grupo (persistência no backend).

Rodar:  python -m pytest test_tab_groups.py -q
"""
import asyncio
import json
import os

import claude_web as cw


class _Req:
    def __init__(self, body):
        self._body = body

    async def json(self):
        return self._body


def _setup(monkeypatch, tmp_path, groups=None):
    path = str(tmp_path / "groups.json")
    monkeypatch.setattr(cw, "GROUPS_FILE", path)
    base = cw._default_groups()
    base["groups"] = groups if groups is not None else {"g1": {"id": "g1"}, "g2": {"id": "g2"}}
    monkeypatch.setattr(cw.S, "groups", base)
    monkeypatch.setattr(cw, "broadcast", lambda *a, **k: None)
    monkeypatch.setattr(cw, "authed", lambda r: True)
    return path


def _reload():
    """Simula reinício: relê do disco."""
    return cw.load_groups()


def test_assign_tab_to_group_persiste_apos_reinicio(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    assert cw.assign_tab_to_group("p::abc", "g1") is True
    assert _reload()["assign"]["p::abc"] == "g1"


def test_assign_tab_to_group_ignora_grupo_inexistente(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    assert cw.assign_tab_to_group("p::abc", "nope") is False
    assert "p::abc" not in _reload()["assign"]


def test_api_open_com_group_id_grava_vinculo(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    proj = tmp_path / "proj"
    proj.mkdir()
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [str(tmp_path)])
    monkeypatch.setattr(cw, "SCAN_ROOTS", [])

    async def _noop(*a, **k):
        return None
    monkeypatch.setattr(cw, "open_provider_session", _noop)

    async def run():
        return await cw.api_open(_Req({"path": str(proj), "group_id": "g2"}))

    resp = asyncio.run(run())
    key = json.loads(resp.body)["key"]
    assert _reload()["assign"][key] == "g2"


def test_mover_e_remover_aba_persistem(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    cw.assign_tab_to_group("p::abc", "g1")

    def save(assign):
        g = _reload()
        g["assign"] = assign
        asyncio.run(cw.api_groups_set(_Req(g)))

    save({"p::abc": "g2"})            # mover entre grupos / arrastar
    assert _reload()["assign"] == {"p::abc": "g2"}
    save({})                          # remover do grupo
    assert _reload()["assign"] == {}
