"""P61 — abas duplicadas (criar aba idempotente, limpeza de vazias) e clonar repositório.

Rodar:  python -m pytest test_p61.py -q      (sem servidor, sem rede)
"""
import asyncio
import json
import os
import subprocess

import pytest

import claude_web as cw
from cw import gitclone as gc


class _Req:
    def __init__(self, body=None, query=None):
        self._b = body or {}
        self.query_params = query or {}
        self.cookies = {}
        self.headers = {}

    async def json(self):
        return self._b


def run(coro):
    return asyncio.run(coro)


def body(resp):
    return json.loads(resp.body)


@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setattr(cw, "broadcast", lambda m: None)
    monkeypatch.setattr(cw, "save_open_tabs", lambda: None)
    monkeypatch.setattr(cw, "save_closed_tabs", lambda c: None)
    monkeypatch.setattr(cw, "_broadcast_closed_tabs", lambda: None)
    monkeypatch.setattr(cw, "_detach_provider_client", _noop)
    monkeypatch.setattr(cw, "term_kill", lambda k: None)
    monkeypatch.setattr(cw.S, "paths", {})
    monkeypatch.setattr(cw.S, "transcripts", {})
    monkeypatch.setattr(cw.S, "session_meta", {})
    monkeypatch.setattr(cw.S, "closed_tabs", {})
    monkeypatch.setattr(cw.S, "busy", {})
    monkeypatch.setattr(cw.S, "labels", {})
    monkeypatch.setattr(cw, "proj_name_for_key", lambda k: cw.S.labels.get(k) or os.path.basename(k.split("::")[0]))
    return tmp_path


async def _noop(*a, **k):
    return None


def add_tab(path, sid, msgs=0, created=1.0, resume=None, name=None):
    key = f"{cw.norm(path)}::{sid}"
    cw.S.paths[key] = path
    cw.S.transcripts[key] = [{"type": "sys", "text": "Pronto."}] + [
        {"type": "user" if i % 2 == 0 else "assistant", "text": "x"} for i in range(msgs)]
    cw.S.session_meta[key] = {"created_at": created, "claude_session_id": resume}
    if name:
        cw.S.labels[key] = name
    return key


# ── a) criar aba idempotente ────────────────────────────────────────────────
def test_mesma_requisicao_nao_cria_duas_abas(srv, monkeypatch):
    opened = []

    async def fake_open(path, session_id, provider):
        opened.append(session_id)
    monkeypatch.setattr(cw, "open_provider_session", fake_open)
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(srv)])
    monkeypatch.setattr(cw, "_claude_cli_available", lambda: True)
    monkeypatch.setattr(cw, "_protected_paths", lambda: [])
    monkeypatch.setattr(cw, "mark_session_meta_dirty", lambda: None)

    async def fake_model(user):
        return "claude-x", None
    monkeypatch.setattr(cw, "resolve_default_model", fake_model)
    monkeypatch.setattr(cw, "_request_user_sync", lambda r: None)
    cw._OPEN_REQS.clear()

    async def go():
        a = await cw.api_open(_Req({"path": str(srv), "request_id": "r1"}))
        b = await cw.api_open(_Req({"path": str(srv), "request_id": "r1"}))
        c = await cw.api_open(_Req({"path": str(srv), "request_id": "r2"}))
        await asyncio.sleep(0)
        return body(a), body(b), body(c)
    a, b, c = run(go())
    assert a["key"] == b["key"] and b.get("duplicate") is True
    assert c["key"] != a["key"]
    assert len(opened) == 2


# ── d) limpeza de duplicadas vazias ─────────────────────────────────────────
def test_lista_so_duplicadas_vazias(srv):
    keep = add_tab("/root/plataforma", "a1", msgs=2, created=1)
    e1 = add_tab("/root/plataforma", "b1", created=2)
    e2 = add_tab("/root/plataforma", "b2", created=3)
    add_tab("/root/plataforma", "c1", created=4, resume="sdk-1")          # tem sessão: nunca entra
    add_tab("/root/outro", "d1", created=5)                                # única do projeto
    add_tab("/root/plataforma", "e1", created=6, name="Dashboard")        # nome diferente
    rows, cands = cw._tab_audit()
    assert len(rows) == 6
    assert {c["key"] for c in cands} == {e1, e2}
    assert all(c["keeps"] == keep for c in cands)


def test_todas_vazias_mantem_a_mais_antiga(srv):
    old = add_tab("/p", "x1", created=1)
    n1 = add_tab("/p", "x2", created=2)
    _, cands = cw._tab_audit()
    assert [c["key"] for c in cands] == [n1] and cands[0]["keeps"] == old


def test_fecha_so_o_confirmado_e_e_desfazivel(srv):
    keep = add_tab("/p", "k1", msgs=2, created=1)
    e1 = add_tab("/p", "e1", created=2)
    e2 = add_tab("/p", "e2", created=3)
    r = body(run(cw.api_tabs_close_duplicates(_Req({"keys": [e1, keep, "nao-existe"]}))))
    assert r["closed"] == [e1] and set(r["skipped"]) == {keep, "nao-existe"}
    assert e1 not in cw.S.paths and keep in cw.S.paths and e2 in cw.S.paths
    assert e1 in cw.S.closed_tabs            # foi para "Fechadas recentemente", mesmo vazia
    assert cw.S.closed_tabs[e1]["path"] == "/p"


def test_aba_que_ganhou_mensagem_nao_e_fechada(srv):
    add_tab("/p", "k1", msgs=2, created=1)
    e1 = add_tab("/p", "e1", created=2)
    cw.S.transcripts[e1].append({"type": "user", "text": "oi"})
    r = body(run(cw.api_tabs_close_duplicates(_Req({"keys": [e1]}))))
    assert r["closed"] == [] and e1 in cw.S.paths


def test_sem_keys_recusa(srv):
    assert run(cw.api_tabs_close_duplicates(_Req({}))).status_code == 400


# ── c) clonar: validação ────────────────────────────────────────────────────
@pytest.mark.parametrize("url", [
    "https://github.com/dono/repo.git", "https://github.com/dono/repo", "git@github.com:dono/repo.git",
    "ssh://git@github.com/dono/repo.git", "https://gitlab.com/g/sub/repo.git/"])
def test_urls_validas(url):
    assert gc.validate_url(url) == url


@pytest.mark.parametrize("url", [
    "https://user:token@github.com/dono/repo.git", "https://ghp_abc123@github.com/dono/repo.git",
    "ssh://user:senha@host/repo.git"])
def test_recusa_credencial_embutida(url):
    with pytest.raises(gc.CloneError) as e:
        gc.validate_url(url)
    assert e.value.code == "embedded_credentials" and "credencial" in e.value.message


@pytest.mark.parametrize("url", ["", "oi", "file:///etc/passwd", "ext::sh -c id", "--upload-pack=x",
                                 "https://a.com/x y", "/tmp/repo", "ftp://a.com/r.git"])
def test_recusa_url_invalida(url):
    with pytest.raises(gc.CloneError) as e:
        gc.validate_url(url)
    assert e.value.code == "invalid_url"


def test_nome_sugerido():
    assert gc.suggest_name("https://github.com/dono/meu-repo.git") == "meu-repo"
    assert gc.suggest_name("git@github.com:dono/meu-repo.git") == "meu-repo"
    assert gc.suggest_name("https://github.com/dono/meu-repo/") == "meu-repo"


def test_branch():
    assert gc.validate_branch("") == "" and gc.validate_branch("feat/x-1") == "feat/x-1"
    for bad in ("-x", "a..b", "a b", "x;rm"):
        with pytest.raises(gc.CloneError):
            gc.validate_branch(bad)


def test_erros_em_portugues():
    assert gc.explain_failure("fatal: Authentication failed for 'https://x'")[0] == "auth"
    assert gc.explain_failure("git@github.com: Permission denied (publickey).")[0] == "auth"
    assert gc.explain_failure("remote: Repository not found.\nfatal: repository 'x' not found")[0] == "not_found"
    assert gc.explain_failure("fatal: Remote branch zzz not found in upstream origin")[0] == "branch_not_found"
    assert gc.explain_failure("fatal: Could not resolve host: x")[0] == "network"


# ── c/d/f) endpoint de clone ────────────────────────────────────────────────
@pytest.fixture
def clone_env(srv, monkeypatch):
    root = srv / "projetos"
    root.mkdir()
    monkeypatch.setattr(cw, "SCAN_ROOTS", [str(root)])
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [])
    monkeypatch.setattr(cw.S, "recents", [])
    cw._CLONE_JOBS.clear()
    return root


def _clone(root, **kw):
    b = {"parent_path": str(root), **kw}
    return run(cw.api_clone(_Req(b)))


def test_clone_recusa_credencial_embutida(clone_env):
    r = _clone(clone_env, url="https://u:tok@github.com/a/b.git", name="b")
    assert r.status_code == 400 and body(r)["code"] == "embedded_credentials"
    assert not (clone_env / "b").exists()


def test_clone_fora_das_pastas_permitidas(clone_env, srv):
    outro = srv / "fora"
    outro.mkdir()
    r = run(cw.api_clone(_Req({"parent_path": str(outro), "url": "https://github.com/a/b.git"})))
    assert r.status_code == 403 and body(r)["code"] == "not_allowed"


def test_clone_nome_invalido_e_pasta_existente(clone_env):
    assert body(_clone(clone_env, url="https://github.com/a/b.git", name="../x"))["code"] == "invalid_name"
    (clone_env / "b").mkdir()
    r = _clone(clone_env, url="https://github.com/a/b.git", name="b")
    assert r.status_code == 409 and body(r)["code"] == "exists"


def test_clone_sem_git_diz_para_configurar(clone_env, monkeypatch):
    monkeypatch.setattr(gc, "git_path", lambda: None)
    monkeypatch.setenv("ORBITA_TOOLS_HINT", "1")
    r = _clone(clone_env, url="https://github.com/a/b.git", name="b")
    assert r.status_code == 409 and body(r)["code"] == "no_git" and "P60" in body(r)["error"]


def test_clone_real_de_repositorio_local(clone_env, srv):
    """Clona de verdade um repositório criado na hora (via file://, só no teste: a API recusa file://)."""
    git = gc.git_path()
    if not git:
        pytest.skip("git não instalado")
    origem = srv / "origem"
    origem.mkdir()
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}
    for cmd in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "i"]):
        subprocess.run([git, *cmd], cwd=origem, env=env, check=True)
    dest = clone_env / "copia"

    async def go():
        job = gc.CloneJob("t1", origem.as_posix(), str(dest), "main")
        await gc.run_clone(job)
        bad = gc.CloneJob("t2", origem.as_posix(), str(clone_env / "ruim"), "nao-existe")
        await gc.run_clone(bad)
        return job, bad
    job, bad = run(go())
    assert job.status == "done" and (dest / ".git").is_dir()
    assert bad.status == "error" and bad.code == "branch_not_found" and not (clone_env / "ruim").exists()


def test_status_de_clone_inexistente(clone_env):
    assert run(cw.api_clone_status(_Req(query={"id": "zzz"}))).status_code == 404
