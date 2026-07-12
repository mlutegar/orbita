"""Testes das tags de status por aba (planejando/implementando/melhorando/finalizado).

Rodar:  python -m pytest test_tags.py -q
(ou simplesmente: python test_tags.py)
"""
import json
import os
import tempfile

import claude_web as cw


# ── load_tags: valida o vocabulário fixo ─────────────────────────────────────

def _write_tags_file(monkeypatch, data):
    """Aponta cw.TAGS_FILE para um arquivo temporário com o conteúdo `data`."""
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f)
    monkeypatch.setattr(cw, "TAGS_FILE", path)
    return path


def test_load_tags_mantem_apenas_valores_validos(monkeypatch):
    _write_tags_file(monkeypatch, {
        "a": "planejando",
        "b": "implementando",
        "c": "lixo",          # inválido → descartado
        "d": "finalizado",
    })
    tags = cw.load_tags()
    assert tags == {"a": "planejando", "b": "implementando", "d": "finalizado"}


def test_load_tags_arquivo_inexistente_retorna_vazio(monkeypatch):
    monkeypatch.setattr(cw, "TAGS_FILE", "/caminho/que/nao/existe_xyz.json")
    assert cw.load_tags() == {}


def test_load_tags_json_invalido_retorna_vazio(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("{ isto não é json }")
    monkeypatch.setattr(cw, "TAGS_FILE", path)
    assert cw.load_tags() == {}


# ── save_tags: escrita atômica ───────────────────────────────────────────────

def test_save_tags_usa_escrita_atomica(monkeypatch):
    calls = {"n": 0, "data": None}

    def fake_write(path, data):
        calls["n"] += 1
        calls["data"] = data

    monkeypatch.setattr(cw, "_atomic_write_json", fake_write)
    cw.save_tags({"a": "melhorando"})
    assert calls["n"] == 1
    assert calls["data"] == {"a": "melhorando"}


# ── _prune_tags: remove status de projetos que não existem mais ──────────────

def test_prune_tags_remove_orfas(monkeypatch):
    saved = {"n": 0}
    monkeypatch.setattr(cw, "save_tags", lambda t: saved.__setitem__("n", saved["n"] + 1))
    cw.S.session_meta = {"vivo": {"path": "x"}}
    cw.S.tags = {"vivo": "planejando", "morto": "finalizado"}
    cw.S._prune_tags()
    assert cw.S.tags == {"vivo": "planejando"}
    assert saved["n"] == 1  # persistiu porque houve mudança


def test_prune_tags_sem_orfas_nao_regrava(monkeypatch):
    saved = {"n": 0}
    monkeypatch.setattr(cw, "save_tags", lambda t: saved.__setitem__("n", saved["n"] + 1))
    cw.S.session_meta = {"a": {}, "b": {}}
    cw.S.tags = {"a": "planejando", "b": "melhorando"}
    cw.S._prune_tags()
    assert cw.S.tags == {"a": "planejando", "b": "melhorando"}
    assert saved["n"] == 0  # nada mudou → não regrava


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))
