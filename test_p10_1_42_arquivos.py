# -*- coding: utf-8 -*-
"""P10.1.42 - modo Arquivos (somente leitura): seguranca, limites, Recentes, miniaturas e autenticacao.

Rodar:  python -m pytest test_p10_1_42_arquivos.py -q      (-s mostra as medicoes)
So usa pastas temporarias e dados sinteticos.
"""
import asyncio
import io
import os
import subprocess
import sys
import threading
import time

import pytest
from PIL import Image
from starlette.testclient import TestClient

import claude_web as cw
from cw import filebrowser as fb

TOK = "tok-p10142"
SECRETS = [
    ".env", ".env.local", ".envrc", "prod.env", "server.pem", "tls.key", "cert.crt", "cert.cer", "bundle.p12", "site.pfx",
    "store.jks", "id_rsa", "id_ed25519.pub", "app.db", "data.sqlite", "data.sqlite3", "data.db-wal", "app.db.bak",
    "credentials.json", ".credentials.json", ".netrc", ".npmrc", ".git-credentials", "client_secret_x.json",
    "api_token.txt", "cookies.txt", "claude_web_config.json", ".env.png",
]
SECRET_DIRS = [".ssh", ".aws", ".git", "secrets", "credentials", ".claude", ".gnupg", ".config"]
MARK = "SEGREDO-NAO-VAZAR"


def png(path, color=(10, 120, 200), size=(80, 60)):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.new("RGB", size, color).save(path, "PNG")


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
    if sys.platform.startswith("win"):
        return subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True).returncode == 0
    return False


def set_mtime(path, t):
    os.utime(path, (t, t))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    proj = tmp_path / "proj"
    outside = tmp_path / "fora"
    png(str(proj / "shots" / "novo.png"))
    png(str(proj / "shots" / "antigo.png"))
    write(str(proj / "docs" / "README.md"), "# Titulo\n")
    write(str(proj / "docs" / "ação.txt"), "olá")
    write(str(proj / "node_modules" / "p" / "logo.png"))
    png(str(outside / "externo.png"))
    write(str(outside / "externo.txt"), MARK)
    for n in SECRETS:
        write(str(proj / "cfg" / n), MARK)
    for d in SECRET_DIRS:
        png(str(proj / d / "dentro.png"))
        write(str(proj / d / "nota.txt"), MARK)
    write(str(proj / "mal.svg"), '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><script>alert(2)</script></svg>')
    now = time.time()
    set_mtime(str(proj / "shots" / "antigo.png"), now - 5000)
    set_mtime(str(proj / "shots" / "novo.png"), now + 50)
    monkeypatch.setattr(cw, "TOKEN", TOK)
    monkeypatch.setattr(cw, "DATA_DIR", str(data))
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    monkeypatch.setattr(cw, "USER_SCAN_ROOTS", [])
    monkeypatch.setattr(cw, "USER_PROJECT_FOLDERS", [str(proj)])
    monkeypatch.setattr(cw.S, "paths", {})
    c = TestClient(cw.app)
    c.cookies.set("sid", TOK)
    rid = fb.root_id(str(proj))
    return type("E", (), dict(c=c, rid=rid, proj=proj, outside=outside, data=data, tmp=tmp_path))


def get(env, what, **q):
    q.setdefault("root", env.rid)
    return env.c.get(f"/api/arquivos/{what}", params=q)


def names(resp):
    assert resp.status_code == 200, resp.text
    return {i["name"] for i in resp.json()["items"]}


# ───────────────────────── raizes ─────────────────────────
def test_raizes_sem_fallback_para_a_home(env, monkeypatch):
    monkeypatch.setattr(cw, "USER_PROJECT_FOLDERS", [])
    monkeypatch.setattr(cw, "SCAN_ROOTS", [os.path.expanduser("~")])
    assert env.c.get("/api/arquivos/roots").json()["roots"] == []


def test_adicionar_e_remover_raiz_nao_toca_no_disco(env):
    r = env.c.post("/api/arquivos/roots", json={"path": str(env.outside)})
    assert r.status_code == 200, r.text
    rid = r.json()["id"]
    assert "externo.png" in names(get(env, "list", root=rid))
    assert str(env.outside) not in cw.SCAN_ROOTS and str(env.outside) not in cw.USER_SCAN_ROOTS   # so do modo Arquivos
    r = env.c.post("/api/arquivos/roots/remove", json={"id": rid})
    assert r.status_code == 200 and rid not in [x["id"] for x in r.json()["roots"]]
    assert get(env, "list", root=rid).status_code == 403
    assert (env.outside / "externo.png").exists()
    # raiz de projeto tambem pode sair da lista (e voltar ao adicionar)
    assert env.c.post("/api/arquivos/roots/remove", json={"id": env.rid}).status_code == 200
    assert get(env, "list").status_code == 403
    assert env.c.post("/api/arquivos/roots", json={"path": str(env.proj)}).status_code == 200
    assert get(env, "list").status_code == 200


@pytest.mark.parametrize("path", [
    "", "relativa", "\\\\servidor\\share", "//servidor/share", "\\\\.\\PhysicalDrive0", "\\\\?\\C:\\",
    os.path.abspath(os.sep), os.path.expanduser("~"), os.path.dirname(os.path.expanduser("~")),
])
def test_raizes_recusadas(env, path):
    assert env.c.post("/api/arquivos/roots", json={"path": path}).status_code == 400


def test_nao_adiciona_dados_do_orbita_nem_pasta_de_credenciais(env):
    for p in (env.data, env.tmp, env.proj / ".ssh", env.proj / "secrets"):
        assert env.c.post("/api/arquivos/roots", json={"path": str(p)}).status_code == 400, p


# ───────────────────────── traversal, links, dispositivos ─────────────────────────
@pytest.mark.parametrize("rel", [
    "..", "../fora/externo.txt", "shots/../../fora/externo.txt", "shots\\..\\..\\fora\\externo.txt", "/etc/passwd",
    "C:\\Windows\\win.ini", "\\\\servidor\\share\\x", "//servidor/x", "CON", "shots/NUL.png", "shots/novo.png::$DATA",
    "shots/novo.png.", "a\x00b",
])
def test_traversal_e_dispositivos(env, rel):
    for what in ("info", "text", "raw", "thumb"):
        r = get(env, what, path=rel)
        assert r.status_code in (400, 403, 404), (what, rel, r.status_code)
        assert MARK not in r.text
    r = get(env, "list", dir=rel)
    assert r.status_code in (400, 403, 404)


def test_link_ou_juncao_para_fora(env):
    link = str(env.proj / "atalho")
    if not link_dir(link, str(env.outside)):
        pytest.skip("sem permissao para criar link/juncao")
    assert "atalho" not in names(get(env, "list"))
    assert get(env, "list", dir="atalho").status_code == 403
    for what in ("raw", "text", "info", "thumb"):
        assert get(env, what, path="atalho/externo.txt").status_code == 403
    assert not {"externo.png", "externo.txt"} & names(get(env, "search", q="externo", type="all"))
    assert "externo.png" not in names(get(env, "recent"))


def test_raiz_que_virou_juncao_some(env):
    real = env.tmp / "alvo"
    png(str(real / "a.png"))
    link = str(env.tmp / "raizlink")
    if not link_dir(link, str(real)):
        pytest.skip("sem permissao para criar link/juncao")
    assert env.c.post("/api/arquivos/roots", json={"path": link}).status_code == 400


# ───────────────────────── segredos ─────────────────────────
def test_segredos_invisiveis_na_listagem_busca_e_recentes(env):
    listed = names(get(env, "list", dir="cfg"))
    assert listed == set(), listed
    top = names(get(env, "list"))
    assert not (set(SECRET_DIRS) & top), top
    for n in SECRETS:
        assert n not in names(get(env, "search", q=n, type="all")), n
    for q in ("dentro", "nota", ".env", "secret", "cred"):
        found = names(get(env, "search", q=q, type="all"))
        assert not ({"dentro.png", "nota.txt"} & found) and not (set(SECRETS) & found), (q, found)
    rec = {i["rel"] for i in get(env, "recent", type="all", limit=500).json()["items"]}
    assert not [r for r in rec if r.startswith("cfg/") or r.split("/")[0] in SECRET_DIRS], rec


@pytest.mark.parametrize("rel", [f"cfg/{n}" for n in SECRETS] + [f"{d}/nota.txt" for d in SECRET_DIRS])
def test_segredo_nao_e_servido_diretamente(env, rel):
    for what, extra in (("raw", {}), ("raw", {"dl": "1"}), ("text", {}), ("info", {}), ("thumb", {})):
        r = get(env, what, path=rel, **extra)
        assert r.status_code == 404, (what, rel, r.status_code)
        assert MARK not in r.text


def test_maiusculas_e_nome_curto_8_3(env):
    for rel in ("CFG/.ENV", "cfg/Credentials.JSON", ".SSH/nota.txt"):
        assert get(env, "text", path=rel).status_code in (403, 404), rel
    if os.name != "nt":
        return
    import ctypes
    buf = ctypes.create_unicode_buffer(512)
    for name in ("cfg\\credentials.json", "cfg\\server.pem", "cfg\\.env.local"):
        if ctypes.windll.kernel32.GetShortPathNameW(str(env.proj / name), buf, 512):
            short = os.path.basename(buf.value)
            r = get(env, "text", path="cfg/" + short)
            assert r.status_code == 404 and MARK not in r.text, short


def test_dados_do_orbita_invisiveis_no_modo_fonte(tmp_path):
    """DATA_DIR == pasta do codigo: o repositorio continua visivel, os dados do Orbita nao."""
    for n in ("claude_web.py", "claude_web_db.py", "claude_web_transcripts.json", "orbita.log", "arquivos_roots.json",
              "claude_web_history/a.jsonl", "claude_web_attachments/p.png", "orbita_brain/k.md", "src/orbita.png"):
        write(str(tmp_path / n))
    guard = fb.Guard((), data_top=str(tmp_path))
    out = fb.search([{"id": "r", "path": os.path.realpath(tmp_path)}], ".", "all", guard)
    assert {i["rel"] for i in out["items"]} == {"claude_web.py", "claude_web_db.py", "src/orbita.png"}
    with pytest.raises(fb.Denied):
        fb.resolve(str(tmp_path), "claude_web_history/a.jsonl", guard)


# ───────────────────────── svg, cabecalhos, somente leitura ─────────────────────────
def test_svg_com_script_e_servido_em_sandbox(env):
    for what in ("raw", "thumb"):
        r = get(env, what, path="mal.svg")
        assert r.status_code == 200
        csp = r.headers["content-security-policy"]
        assert csp.startswith("sandbox;") and "default-src 'none'" in csp and "allow-scripts" not in csp
        assert r.headers["x-content-type-options"] == "nosniff"


def test_texto_e_html_nunca_abrem_inline_pelo_raw(env):
    write(str(env.proj / "p.html"), "<script>1</script>")
    for n in ("p.html", "docs/README.md"):
        assert get(env, "raw", path=n).headers["content-disposition"].startswith("attachment")
    assert get(env, "raw", path="shots/novo.png").headers["content-disposition"].startswith("inline")


def test_so_leitura_nao_ha_rota_de_escrita(env):
    paths = [(r.path, sorted(r.methods or [])) for r in cw.app.routes if getattr(r, "path", "").startswith("/api/arquivos")]
    writes = sorted(p for p, m in paths if set(m) - {"GET", "HEAD"})
    assert writes == ["/api/arquivos/roots", "/api/arquivos/roots/remove"]
    for what in ("list", "raw", "text"):
        for verb in ("post", "put", "delete", "patch"):
            assert getattr(env.c, verb)(f"/api/arquivos/{what}").status_code == 405


# ───────────────────────── autenticacao ─────────────────────────
ROUTES = ["roots", "list", "search", "recent", "info", "text", "raw", "thumb"]


def test_sem_login(env):
    anon = TestClient(cw.app)
    for what in ROUTES:
        assert anon.get(f"/api/arquivos/{what}", params={"root": env.rid, "path": "shots/novo.png"}).status_code in (401, 403), what
    assert anon.post("/api/arquivos/roots", json={"path": str(env.outside)}).status_code in (401, 403)


def test_usuario_nao_admin(env, monkeypatch):
    async def session_user(_sid):
        return {"id": 7, "email": "u@exemplo.com", "name": "U", "is_admin": False}

    async def touch(_sid):
        return None
    monkeypatch.setattr(cw._db, "db_enabled", lambda: True)
    monkeypatch.setattr(cw._db, "get_session_user", session_user)
    monkeypatch.setattr(cw._db, "touch_session", touch)
    c = TestClient(cw.app)
    c.cookies.set("auth_sid", "sessao-comum")
    for what in ROUTES:
        r = c.get(f"/api/arquivos/{what}", params={"root": env.rid, "path": "shots/novo.png"})
        assert r.status_code == 403 and r.json()["code"] == "admin_only", (what, r.text)
    assert c.post("/api/arquivos/roots", json={"path": str(env.outside)}).status_code == 403
    assert c.post("/api/arquivos/roots/remove", json={"id": env.rid}).status_code == 403


def test_mutacao_exige_mesma_origem(env):
    h = {"Origin": "http://malicioso.example"}
    assert env.c.post("/api/arquivos/roots", json={"path": str(env.outside)}, headers=h).status_code == 403
    assert env.c.post("/api/arquivos/roots/remove", json={"id": env.rid}, headers=h).status_code == 403
    ok = {"Origin": "http://testserver"}
    assert env.c.post("/api/arquivos/roots", json={"path": str(env.outside)}, headers=ok).status_code == 200


# ───────────────────────── Recentes, filtros, texto, miniaturas ─────────────────────────
def test_recentes_ordem_e_filtro_de_imagens(env):
    items = get(env, "recent", root="").json()["items"]          # padrao: imagens, todas as raizes
    assert all(i["image"] for i in items)
    assert [i["mtime"] for i in items] == sorted((i["mtime"] for i in items), reverse=True)
    rels = [i["rel"] for i in items]
    assert rels[0] == "shots/novo.png" and rels[-1] == "shots/antigo.png"
    assert not [r for r in rels if r.startswith("node_modules")]
    assert "README.md" in names(get(env, "recent", type="all"))
    assert names(get(env, "recent", type="docs")) == {"README.md", "ação.txt"}
    assert len(get(env, "recent", limit=1).json()["items"]) == 1


def test_raizes_aninhadas_nao_duplicam(env):
    assert env.c.post("/api/arquivos/roots", json={"path": str(env.proj / "shots")}).status_code == 200
    items = get(env, "recent", root="").json()["items"]
    assert sum(i["name"] == "novo.png" for i in items) == 1


def test_busca_sem_acento_e_por_pasta_atual(env):
    assert "ação.txt" in names(get(env, "search", q="ACAO", type="all"))
    assert names(get(env, "search", q="a", dir="shots", type="images")) == {"antigo.png"}
    assert get(env, "search", q="a", dir="../fora").status_code == 403


def test_texto_e_miniatura_com_cache_na_pasta_de_dados(env):
    assert get(env, "text", path="docs/README.md").json()["text"].startswith("# Titulo")
    before = sorted(os.listdir(env.proj / "shots"))
    r = get(env, "thumb", path="shots/novo.png")
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
    assert Image.open(io.BytesIO(r.content)).format == "WEBP"
    cached = os.listdir(env.data / "thumbs_arquivos")
    assert len(cached) == 1 and sorted(os.listdir(env.proj / "shots")) == before      # nada na pasta do usuario
    assert get(env, "thumb", path="shots/novo.png").content == r.content
    assert os.listdir(env.data / "thumbs_arquivos") == cached


def test_miniatura_limites_e_extensao_falsa(env, monkeypatch):
    with monkeypatch.context() as m:          # undo() aqui desfaria tambem o token da fixture
        m.setattr(fb, "THUMB_MAX_SOURCE", 10)
        assert get(env, "thumb", path="shots/novo.png").status_code == 413
    write(str(env.proj / "falso.png"), "%!PS-Adobe-3.0 EPSF-3.0\n")
    assert get(env, "thumb", path="falso.png").status_code == 415


def test_logs_nao_registram_conteudo(env, caplog):
    write(str(env.proj / "docs" / "log.txt"), MARK)
    caplog.set_level("DEBUG")
    assert MARK in get(env, "text", path="docs/log.txt").text
    env.c.post("/api/arquivos/roots", json={"path": str(env.outside)})
    assert MARK not in caplog.text


# ───────────────────────── limites e desempenho ─────────────────────────
@pytest.mark.parametrize("attr,value,reason,q", [
    ("MAX_VISIT", 3, "quantidade", "a"), ("MAX_SECONDS", -1.0, "tempo", "a"), ("MAX_DEPTH", 0, "profundidade", "a"),
])
def test_busca_parcial_por_limite(env, monkeypatch, attr, value, reason, q):
    monkeypatch.setattr(fb, attr, value)
    for what in ("search", "recent"):
        d = get(env, what, q=q, type="all").json()
        assert d["partial"] and reason in d["limits"], (what, d)


def test_busca_parcial_por_numero_de_resultados(env):
    for i in range(fb.MAX_RESULTS + 5):
        write(str(env.proj / "muitos" / f"zz-{i}.txt"))
    d = get(env, "search", q="zz-", type="all").json()
    assert d["partial"] and d["limits"] == ["resultados"] and len(d["items"]) == fb.MAX_RESULTS


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    root = tmp_path_factory.mktemp("grande")
    for d in range(250):
        folder = root / f"g{d % 10}" / f"d{d:03d}"
        os.makedirs(folder)
        for i in range(220):
            open(folder / (f"img-{i:03d}.png" if i % 4 == 0 else f"arq-{i:03d}.txt"), "wb").close()
    return root          # 55.000 arquivos


def test_raiz_com_55_mil_arquivos_sem_travar_o_servidor(big, env):
    assert env.c.post("/api/arquivos/roots", json={"path": str(big)}).status_code == 200
    rid = fb.root_id(str(big))
    for label, what, q in (("recentes", "recent", {}), ("busca rara", "search", {"q": "nao-existe", "type": "all"}),
                           ("busca comum", "search", {"q": "img-", "type": "all"})):
        t = time.perf_counter()
        r = get(env, what, root=rid, **q)
        dt = time.perf_counter() - t
        d = r.json()
        print(f"\n[medida] {label}: {dt:.2f}s visitados={d['visited']} itens={len(d['items'])} parcial={d['partial']} {d['limits']}")
        assert r.status_code == 200 and dt < fb.MAX_SECONDS + 3

    # o event loop continua respondendo enquanto a busca roda no pool proprio
    async def measure():
        lags, done = [], asyncio.Event()

        async def ticker():
            while not done.is_set():
                t0 = time.perf_counter()
                await asyncio.sleep(0.01)
                lags.append(time.perf_counter() - t0 - 0.01)
        task = asyncio.create_task(ticker())
        roots = [{"id": rid, "path": os.path.realpath(big)}]
        await cw._fb_run(fb.search, roots, "nao-existe", "all", fb.Guard())
        done.set()
        await task
        return lags
    lags = asyncio.run(measure())
    print(f"[medida] loop: {len(lags)} ticks, atraso max {max(lags) * 1000:.0f} ms, mediana {sorted(lags)[len(lags) // 2] * 1000:.1f} ms")
    assert len(lags) > 3 and max(lags) < 0.5
