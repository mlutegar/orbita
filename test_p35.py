"""P35 — criar pasta: motivo em português (code + error) e duplicar nunca fecha a aba original.

Rodar:  python -m pytest test_p35.py -q
"""
import os
import re

import pytest
from starlette.testclient import TestClient

import claude_web as cw

TOK = "tok-p35"
ROOT = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(cw, "TOKEN", TOK)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    monkeypatch.setattr(cw, "SCAN_ROOTS", [str(home)])
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [])
    monkeypatch.setattr(cw.S, "recents", [])
    return TestClient(cw.app, raise_server_exceptions=False), home, tmp_path


def post(c, body, raw=None):
    if raw is not None:
        return c.post(f"/api/create_folder?t={TOK}", content=raw, headers={"content-type": "application/json"})
    return c.post(f"/api/create_folder?t={TOK}", json=body)


def test_cria_pasta(env):
    c, home, _ = env
    r = post(c, {"parent_path": str(home), "name": "novo"})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert os.path.isdir(os.path.join(str(home), "novo"))


@pytest.mark.parametrize("name,code", [
    ("", "empty_name"), ("a/b", "invalid_name"), ("..", "invalid_name"), ("x:y", "invalid_name"),
    ("CON", "invalid_name"), ("fim.", "invalid_name"),
])
def test_nome_invalido(env, name, code):
    c, home, _ = env
    r = post(c, {"parent_path": str(home), "name": name})
    assert r.status_code == 400 and r.json()["code"] == code
    assert r.json()["error"] and "invalid" not in r.json()["error"].lower()


def test_ja_existe(env):
    c, home, _ = env
    (home / "dup").mkdir()
    r = post(c, {"parent_path": str(home), "name": "dup"})
    assert r.status_code == 409 and r.json()["code"] == "exists"
    assert r.json()["error"] == "Já existe uma pasta com esse nome."


def test_fora_das_pastas_permitidas(env):
    c, _, tmp = env
    outro = tmp / "fora"
    outro.mkdir()
    r = post(c, {"parent_path": str(outro), "name": "x"})
    assert r.status_code == 403 and r.json()["code"] == "not_allowed"
    assert "pastas permitidas" in r.json()["error"]
    assert not (outro / "x").exists()


def test_caminho_relativo_e_pai_inexistente(env):
    c, home, _ = env
    assert post(c, {"parent_path": "relativo", "name": "x"}).json()["code"] == "relative_path"
    r = post(c, {"parent_path": str(home / "nao_existe"), "name": "x"})
    assert r.json()["code"] == "parent_missing"


def test_corpo_invalido_vira_json(env):
    c, _, _ = env
    r = post(c, None, raw="isto nao e json")
    assert r.status_code == 400 and r.json()["code"] == "bad_request"


def test_sem_autenticacao_devolve_json(env):
    c, home, _ = env
    r = c.post("/api/create_folder", json={"parent_path": str(home), "name": "x"})
    assert r.status_code in (401, 403)
    assert r.json().get("error")


def test_duplicar_nunca_fecha_a_aba_original():
    """O fluxo de duplicar só abre uma aba nova: não pode chamar fechar/limpar a original."""
    src = open(os.path.join(ROOT, "frontend", "src", "components", "TabNameHost.jsx"), encoding="utf-8").read()
    dup = src[src.index("// duplicar:"):]
    assert "/api/open" in src or "openProject(" in dup
    # P39: fechar a original é OPT-IN (checkbox "Fechar a original", `closeOrig`) e avisa se ela está ocupada; sem a escolha, nunca fecha.
    assert "if (closeOrig)" in dup
    uses = [m.start() for m in re.finditer(r"closeTab|/api/close", dup)]
    gate = dup.index("if (closeOrig)")
    assert all(u > gate for u in uses), "fechar/limpar a original fora do `if (closeOrig)`"
    modal = open(os.path.join(ROOT, "frontend", "src", "components", "TabNameModal.jsx"), encoding="utf-8").read()
    assert not re.search(r"excluir|closeCurrent|close_original", modal, re.I)
    assert "showCloseOrig = false" in modal           # P39: a opção de fechar a original existe, mas desligada por padrão (opt-in)
    assert len(re.findall(r"fechar a aba", modal, re.I)) <= 2     # só o rótulo/comentário do checkbox
