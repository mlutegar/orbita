# -*- coding: utf-8 -*-
"""P10.1.43 - o filtro de segredos e de caminho do modo Arquivos vale tambem nas rotas antigas.

Rodar:  python -m pytest test_p10_1_43_filtro_rotas.py -q
So usa pastas temporarias e dados sinteticos.
"""
import io
import logging
import os
import subprocess
import sys
import zipfile

import pytest
from starlette.testclient import TestClient

import claude_web as cw

TOK = "tok-p10143"
MARK = "SEGREDO-NAO-VAZAR"
WIN = sys.platform.startswith("win")
# caminhos (relativos ao projeto) que nunca podem aparecer, ser lidos nem baixados
SECRETS = [
    ".env", ".env.local", "id_rsa", "server.pem", "tls.key", "app.db", "data.sqlite", "credentials.json",
    ".ssh/config", "secrets/nota.txt", "credentials/nota.txt", ".aws/nota.txt",
]


def write(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def link_dir(link, target):
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    if WIN:
        return subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True).returncode == 0
    return False


def short_name(path):
    """Nome curto 8.3 real do Windows, ou '' se o volume nao gera."""
    if not WIN:
        return ""
    import ctypes
    buf = ctypes.create_unicode_buffer(600)
    if not ctypes.windll.kernel32.GetShortPathNameW(path, buf, 600):
        return ""
    s = os.path.basename(buf.value)
    return "" if s.lower() == os.path.basename(path).lower() else s


@pytest.fixture()
def env(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    proj = tmp_path / "proj"
    outside = tmp_path / "fora"
    up = tmp_path / "uploads"
    up.mkdir()
    write(str(proj / "docs" / "ok.txt"), "conteudo normal")
    write(str(proj / "docs" / "outro.md"), "# ok")
    for s in SECRETS:
        write(str(proj / s), MARK)
    write(str(outside / "externo.txt"), MARK)
    write(str(data / "claude_web_config.json"), MARK)
    monkeypatch.setattr(cw, "TOKEN", TOK)
    monkeypatch.setattr(cw, "DATA_DIR", str(data))
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    monkeypatch.setattr(cw, "SCAN_ROOTS", [str(tmp_path)])      # raiz larga: o data dir fica DENTRO dela
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [str(proj)])
    monkeypatch.setattr(cw, "USER_SCAN_ROOTS", [])
    monkeypatch.setattr(cw, "USER_PROJECT_FOLDERS", [str(proj)])
    monkeypatch.setattr(cw, "UPLOAD_TMP_DIR", str(up))
    monkeypatch.setattr(cw.S, "paths", {"k1": str(proj)})
    c = TestClient(cw.app)
    c.cookies.set("sid", TOK)
    return type("E", (), dict(c=c, proj=proj, outside=outside, data=data, up=up, tmp=tmp_path))


def ab(env, rel):
    return str(env.proj / rel).replace("\\", "/")


# Todas as formas de pedir um arquivo por caminho, em cada rota que le/serve.
def readers(env, rel, absolute=None):
    a = absolute or (str(env.proj).replace("\\", "/") + "/" + rel)
    p = str(env.proj)
    return {
        "pf/info": ("/api/pf/info", {"project": p, "path": rel}),
        "pf/text": ("/api/pf/text", {"project": p, "path": rel}),
        "pf/raw": ("/api/pf/raw", {"project": p, "path": rel}),
        "pf/raw?dl": ("/api/pf/raw", {"key": "k1", "path": rel, "dl": "1"}),
        "file_content(key)": ("/api/file_content", {"key": "k1", "path": rel}),
        "file_content(abs)": ("/api/file_content", {"path": a}),
        "download(key)": ("/api/download", {"key": "k1", "path": rel}),
        "download(abs)": ("/api/download", {"path": a}),
        "download_path": ("/api/download_path", {"path": a}),
        "download_path_zip": ("/api/download_path_zip", {"paths": a}),
    }


def body_of(r):
    if r.headers.get("content-type", "").startswith("application/zip"):
        z = zipfile.ZipFile(io.BytesIO(r.content))
        return b"".join(z.read(n) for n in z.namelist()).decode("utf-8", "replace")
    return r.text


def assert_invisible(env, rel, absolute=None):
    bad = []
    for name, (url, q) in readers(env, rel, absolute).items():
        r = env.c.get(url, params=q)
        if r.status_code != 404 or MARK in body_of(r):
            bad.append((name, r.status_code, MARK in body_of(r)))
    assert not bad, f"{rel}: {bad}"


def test_controle_arquivo_normal_continua_acessivel(env):
    for name, (url, q) in readers(env, "docs/ok.txt").items():
        r = env.c.get(url, params=q)
        assert r.status_code == 200, (name, r.status_code, r.text)


@pytest.mark.parametrize("rel", SECRETS)
def test_segredo_404_em_todas_as_rotas(env, rel):
    assert_invisible(env, rel)


def test_resposta_igual_a_arquivo_inexistente(env):
    real, fake = readers(env, ".env"), readers(env, ".env.nao-existe")
    for name in real:
        a = env.c.get(real[name][0], params=real[name][1])
        b = env.c.get(fake[name][0], params=fake[name][1])
        assert a.status_code == b.status_code == 404, name
        if name != "download_path_zip":          # o zip ecoa o caminho pedido em `skipped`
            assert a.content == b.content, name


def test_listagens_nao_mostram_nem_o_nome(env):
    p = str(env.proj)
    hidden = {"." + "env", ".env.local", "id_rsa", "server.pem", "tls.key", "app.db", "data.sqlite",
              "credentials.json", ".ssh", "secrets", "credentials", ".aws"}
    for hid in ("0", "1"):
        r = env.c.get("/api/pf/tree", params={"project": p, "hidden": hid})
        assert r.status_code == 200
        assert not hidden & {i["name"] for i in r.json()["items"]}
        for q in ("env", "id_", "pem", "key", "db", "sqlite", "cred", "ssh", "secret", "aws", "nota", "config"):
            r = env.c.get("/api/pf/search", params={"project": p, "q": q, "hidden": hid})
            assert r.json()["items"] == [], (q, hid, r.json())
    r = env.c.get("/api/browse", params={"path": p, "show_hidden": "1"})
    assert r.status_code == 200
    assert not hidden & {i["name"] for i in r.json()["entries"]}
    for d in (".ssh", "secrets", "nao-existe"):
        assert env.c.get("/api/browse", params={"path": str(env.proj / d)}).status_code == 404, d


@pytest.mark.parametrize("folder", [".ssh", "secrets"])
def test_pasta_de_credenciais_nao_serve_de_raiz_do_pf(env, folder):
    p = str(env.proj / folder)
    for url, q in (("/api/pf/tree", {"project": p}), ("/api/pf/text", {"project": p, "path": "nota.txt"})):
        r = env.c.get(url, params=q)
        assert r.status_code == 404 and MARK not in r.text, (url, r.status_code)


def test_dados_do_orbita(env):
    a = str(env.data / "claude_web_config.json")
    assert_invisible(env, "../data/claude_web_config.json", a)
    r = env.c.get("/api/pf/tree", params={"project": str(env.tmp)})
    assert "data" not in {i["name"] for i in r.json()["items"]}


def test_existe_nao_confirma_segredo_nem_fora_das_raizes(env, monkeypatch):
    monkeypatch.setattr(cw, "SCAN_ROOTS", [])
    ex = lambda **q: env.c.get("/api/file_exists", params=q).json()["exists"]
    assert ex(key="k1", path="docs/ok.txt") is True
    for s in SECRETS:
        assert ex(key="k1", path=s) is False, s
        assert ex(path=ab(env, s)) is False, s
    assert ex(path=str(env.outside / "externo.txt")) is False


@pytest.mark.parametrize("rel", [
    "../fora/externo.txt", "docs/../../fora/externo.txt", "docs/../.env", "..\\fora\\externo.txt",
])
def test_traversal(env, rel):
    assert_invisible(env, rel, str(env.proj).replace("\\", "/") + "/" + rel.replace("\\", "/"))


@pytest.mark.parametrize("path", [
    "\\\\servidor\\share\\x.txt", "//servidor/share/x.txt", "\\\\?\\C:\\Windows\\win.ini", "\\\\.\\PhysicalDrive0",
])
def test_unc_e_dispositivos(env, path):
    assert_invisible(env, path, path)
    assert env.c.get("/api/pf/tree", params={"project": path}).status_code == 404
    assert env.c.get("/api/browse", params={"path": path}).status_code == 404


@pytest.mark.skipif(not WIN, reason="sintaxe do NTFS/Windows")
@pytest.mark.parametrize("rel", ["server.pem::$DATA", ".env::$DATA", "server.pem.", "tls.key ", "NUL"])
def test_variantes_windows(env, rel):
    assert_invisible(env, rel)


@pytest.mark.skipif(not WIN, reason="nomes curtos 8.3")
def test_nome_curto_8_3(env):
    short = short_name(str(env.proj / ".env"))
    if not short:
        pytest.skip("volume sem nomes 8.3")
    assert_invisible(env, short)


def test_juncao_para_fora_e_para_segredo(env, monkeypatch):
    monkeypatch.setattr(cw, "SCAN_ROOTS", [])
    if not (link_dir(str(env.proj / "sai"), str(env.outside)) and link_dir(str(env.proj / "atalho"), str(env.proj / "secrets"))):
        pytest.skip("sem permissao para criar link/juncao")
    assert_invisible(env, "sai/externo.txt")
    assert_invisible(env, "atalho/nota.txt")
    names = {i["name"] for i in env.c.get("/api/pf/tree", params={"project": str(env.proj)}).json()["items"]}
    assert not {"sai", "atalho"} & names
    r = env.c.get("/api/pf/search", params={"project": str(env.proj), "q": "a", "hidden": "1"})
    assert not {"sai", "atalho"} & {i["name"] for i in r.json()["items"]}


def test_juncao_para_dentro_continua_funcionando(env):
    if not link_dir(str(env.proj / "interno"), str(env.proj / "docs")):
        pytest.skip("sem permissao para criar link/juncao")
    r = env.c.get("/api/pf/text", params={"project": str(env.proj), "path": "interno/ok.txt"})
    assert r.status_code == 200 and r.json()["text"] == "conteudo normal"
    assert env.c.get("/api/download", params={"key": "k1", "path": "interno/ok.txt"}).status_code == 200


def test_locate_vscode_desktop(env, monkeypatch):
    opened = []
    monkeypatch.setattr(cw.subprocess, "Popen", lambda *a, **k: opened.append(a))
    monkeypatch.setattr(cw, "_is_local_request", lambda r: True)
    for s in (".env", "server.pem", ".ssh/config"):
        assert env.c.get("/api/pf/locate", params={"path": ab(env, s)}).status_code == 404, s
        assert env.c.get("/api/open_vscode", params={"key": "k1", "path": s}).status_code == 404, s
        assert env.c.post("/api/pf/desktop", json={"project": str(env.proj), "path": s, "action": "vscode"}).status_code == 404, s
    assert opened == []
    assert env.c.get("/api/pf/locate", params={"path": ab(env, "docs/ok.txt")}).status_code == 200


def test_anexos_do_projeto_e_upload_view(env, monkeypatch):
    att = env.proj / ".orbita" / "attachments" / "s1"
    write(str(att / ".env"), MARK)
    write(str(att / "server.pem"), MARK)
    write(str(att / "ok.txt"), "ok")
    monkeypatch.setattr(cw, "ATTACH_DIR", str(env.tmp / "attdir"))
    write(str(env.up / "0a1b2c3d_.env"), MARK)
    write(str(env.up / "0a1b2c3d_id_rsa"), MARK)
    for n in (".env", "server.pem"):
        r = env.c.get("/api/attachment_view", params={"key": "k1", "rel": f".orbita/attachments/s1/{n}"})
        assert r.status_code == 404 and MARK not in r.text, n
    assert env.c.get("/api/attachment_view", params={"key": "k1", "rel": ".orbita/attachments/s1/ok.txt"}).status_code == 200
    for n in ("0a1b2c3d_.env", "0a1b2c3d_id_rsa"):
        r = env.c.get("/api/upload_view", params={"name": n})
        assert r.status_code == 404 and MARK not in r.text, n


@pytest.mark.parametrize("mode", ["text", "file", "file_summary"])
def test_send_so_aceita_anexo_enviado_pelo_upload(env, mode, monkeypatch):
    """Um caminho qualquer do PC nao pode virar anexo (seria lido, movido ou apagado)."""
    for target in (env.proj / ".env", env.proj / "docs" / "ok.txt", env.outside / "externo.txt", env.tmp / "nao-existe"):
        r = env.c.post("/api/send", json={"key": "k1", "text": "oi", "attachments": [{"path": str(target), "mode": mode}]})
        assert r.status_code == 404, (target, r.status_code, r.text)
    r = env.c.post("/api/send", json={"key": "k1", "text": "oi", "file_path": str(env.proj / ".env")})
    assert r.status_code == 404
    assert (env.proj / ".env").read_text(encoding="utf-8") == MARK and (env.proj / "docs" / "ok.txt").exists()


def test_ask_nao_injeta_segredo(env):
    files = [str(env.proj / s) for s in SECRETS] + [str(env.data / "claude_web_config.json"), str(env.proj / "docs" / "ok.txt")]
    prompt = cw._ask_build_prompt({"system": "", "message": "m", "conv_id": "", "file_paths_raw": files})
    assert MARK not in prompt and "conteudo normal" in prompt


def test_criar_pasta_nao_confirma_pasta_sensivel(env):
    def mk(parent, name):
        return env.c.post("/api/create_folder", json={"parent_path": parent, "name": name})
    a, b = mk(str(env.proj), ".ssh"), mk(str(env.proj), "secrets")
    assert a.status_code == b.status_code == 400
    assert mk(str(env.proj / "secrets"), "x").json() == mk(str(env.proj / "secrets"), "y").json()
    assert not (env.proj / "secrets" / "x").exists()


ROUTES = [
    "/api/pf/tree", "/api/pf/search", "/api/pf/info", "/api/pf/text", "/api/pf/raw", "/api/pf/locate",
    "/api/file_content", "/api/file_exists", "/api/download", "/api/download_path", "/api/download_path_zip",
    "/api/upload_view", "/api/attachment_view", "/api/open_vscode", "/api/browse",
]


@pytest.mark.parametrize("route", ROUTES)
def test_sem_login(env, route):
    env.c.cookies.clear()
    r = env.c.get(route, params={"path": ab(env, "docs/ok.txt"), "paths": ab(env, "docs/ok.txt"),
                                 "project": str(env.proj), "name": "x", "key": "k1", "rel": "x"})
    assert r.status_code in (401, 403) and "conteudo" not in r.text, (route, r.status_code)


def test_logs_sem_conteudo(env, caplog):
    with caplog.at_level(logging.DEBUG):
        for url, q in readers(env, ".env").values():
            env.c.get(url, params=q)
        for url, q in readers(env, "docs/ok.txt").values():
            env.c.get(url, params=q)
    assert MARK not in caplog.text and "conteudo normal" not in caplog.text


# ───────────────────────── rotas do Brain que leem arquivos (base de conhecimento e anexos) ─────────────────────────
from test_p10_1_6_attachments import conv_of, http  # noqa: E402,F401  (mesmo app e fixture dos anexos do Brain)


def test_brain_base_de_conhecimento_sem_segredos(http):
    c = http.client()
    root = str(http.tmp / "kb43")
    r = c.post("/api/obrain/bases", json={"path": root, "name": "K", "scope": "corporate", "init": True})
    assert r.status_code == 200, r.text
    bid = r.json()["base"]["id"]
    names = ("global/credentials.json", "global/api_token.txt", "global/secrets/a.md")
    for n in names:
        write(os.path.join(root, n), MARK)
    write(os.path.join(root, "global", "ok.md"), "# ok")
    tree = c.get("/api/obrain/kb/tree", params={"base": bid}).json()
    listed = {d["rel"] for d in tree["global"]}
    assert "global/ok.md" in listed and not set(names) & listed
    for n in names:
        r = c.get("/api/obrain/kb/doc", params={"base": bid, "rel": n})
        assert r.status_code == 404 and MARK not in r.text, n
    assert c.get("/api/obrain/kb/doc", params={"base": bid, "rel": "global/ok.md"}).status_code == 200


def test_brain_anexo_sensivel_nao_e_listado_nem_baixado(http):
    c = http.client()
    cid = conv_of(c, http.pa)
    up = lambda name, body: c.post("/api/obrain/attachments/upload", params={"conv": cid, "name": name}, content=body)
    r = up("credentials.json", ('{"x": "%s"}' % MARK).encode())
    ok = up("normal.txt", b"oi").json()["attachment"]
    if r.status_code != 200:
        pytest.skip("o upload ja recusa este nome")
    aid = r.json()["attachment"]["id"]
    c.post("/api/obrain/send", json={"conv_id": cid, "text": "veja", "attachment_ids": [aid, ok["id"]], "wait": True})
    listed = [a["name"] for a in c.get("/api/obrain/attachments", params={"project": http.pa}).json()["attachments"]]
    assert listed == ["normal.txt"], listed
    for what in ("info", "file", "text", "thumb"):
        r = c.get(f"/api/obrain/attachments/{what}", params={"id": aid})
        assert r.status_code == 404 and MARK not in r.text, (what, r.status_code)
