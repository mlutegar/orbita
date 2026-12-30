"""P45 - arquivos do projeto: path traversal, tipos, arvore, busca, leitura em partes e cabecalhos.

Rodar:  python -m pytest test_p45.py -q
Nao precisa de servidor: usa pastas temporarias e chama os handlers com pedidos simulados.
"""
import asyncio
import json
import os
import subprocess
import sys

import pytest

from cw import projectfiles as pf

import claude_web as cw


# ───────────────────────────── helpers ─────────────────────────────
def _link_dir(link, target):
    """Link simbolico (ou junction no Windows, que nao pede privilegio). False se nao deu."""
    try:
        os.symlink(target, link, target_is_directory=True)
        return True
    except (OSError, NotImplementedError):
        pass
    if sys.platform.startswith("win"):
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
        return r.returncode == 0
    return False


@pytest.fixture()
def proj(tmp_path):
    root = tmp_path / "proj"
    (root / "src").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "node_modules" / "x").mkdir(parents=True)
    (root / "__pycache__").mkdir()
    (root / ".git").mkdir()
    (root / "venv").mkdir()
    (root / "src" / "app.py").write_text("print('oi')\n", encoding="utf-8")
    (root / "docs" / "README.md").write_text("# Titulo\n", encoding="utf-8")
    (root / "docs" / "dados.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    (root / "docs" / "ação.txt").write_text("olá", encoding="utf-8")
    (root / "node_modules" / "x" / "i.js").write_text("1", encoding="utf-8")
    (root / ".git" / "config").write_text("[core]", encoding="utf-8")
    (root / "img.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
    (root / "x.pyc").write_bytes(b"\x00\x01")
    secret = tmp_path / "segredo.txt"
    secret.write_text("TOP SECRET", encoding="utf-8")
    return root


# ───────────────────────────── path traversal ─────────────────────────────
@pytest.mark.parametrize("rel", [
    "..", "../segredo.txt", "src/../../segredo.txt", "..\\segredo.txt", "src\\..\\..\\segredo.txt",
    "docs/../..", "./../segredo.txt", "src/./../../segredo.txt", "....//segredo.txt/../..",
])
def test_traversal_bloqueado(proj, rel):
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(proj), rel)


def test_traversal_ate_com_dotdot_que_ficaria_dentro_e_recusado(proj):
    # "src/../docs" ficaria dentro, mas ".." nunca e aceito
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(proj), "src/../docs/README.md")


def test_absoluto_fora_bloqueado(proj, tmp_path):
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(proj), str(tmp_path / "segredo.txt"))
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(proj), "/etc/passwd")
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(proj), "C:\\Windows\\win.ini")


def test_absoluto_dentro_ok(proj):
    got = pf.safe_join(str(proj), str(proj / "src" / "app.py"))
    assert got == os.path.realpath(proj / "src" / "app.py")


def test_nul_e_vazio(proj):
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(proj), "src/app.py\x00.png")
    assert pf.safe_join(str(proj), "") == os.path.realpath(proj)


def test_link_simbolico_para_fora_bloqueado(proj, tmp_path):
    outside = tmp_path / "fora"
    outside.mkdir()
    (outside / "dado.txt").write_text("fora", encoding="utf-8")
    if not _link_dir(proj / "atalho", outside):
        pytest.skip("sem permissao para criar link/junction")
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(proj), "atalho/dado.txt")
    with pytest.raises(pf.PathDenied):
        pf.list_dir(str(proj), "atalho")
    # nem aparece na arvore, nem na busca
    names = [i["name"] for i in pf.list_dir(str(proj))["items"]]
    assert "atalho" not in names
    assert not [i for i in pf.search(str(proj), "dado.txt")["items"]]


def test_link_para_dentro_ok(proj):
    if not _link_dir(proj / "alias", proj / "docs"):
        pytest.skip("sem permissao para criar link/junction")
    assert pf.safe_join(str(proj), "alias/README.md").endswith("README.md")


def test_prefixo_irmao_nao_confunde(tmp_path):
    a = tmp_path / "proj"
    b = tmp_path / "proj-outro"
    a.mkdir()
    b.mkdir()
    (b / "f.txt").write_text("x")
    with pytest.raises(pf.PathDenied):
        pf.safe_join(str(a), str(b / "f.txt"))


# ───────────────────────────── projeto valido ─────────────────────────────
def test_validate_project(proj, tmp_path):
    assert pf.validate_project(str(proj), known=[str(proj)]) == os.path.realpath(proj)
    assert pf.validate_project(str(proj / "src"), allowed_roots=[str(proj)])
    with pytest.raises(pf.PathDenied):
        pf.validate_project(str(proj), known=[], allowed_roots=[])
    with pytest.raises(pf.PathDenied):
        pf.validate_project("", known=[str(proj)])
    with pytest.raises(pf.PathDenied):
        pf.validate_project(str(tmp_path / "nao-existe"), known=[str(tmp_path / "nao-existe")])


def test_locate(proj):
    root, rel = pf.locate(str(proj / "docs" / "README.md"), [str(proj)])
    assert root == os.path.realpath(proj) and rel == "docs/README.md"
    assert pf.locate("relativo.txt", [str(proj)]) is None
    assert pf.locate(str(proj.parent / "segredo.txt"), [str(proj)]) is None


# ───────────────────────────── tipos ─────────────────────────────
@pytest.mark.parametrize("name,kind", [
    ("a.png", "image"), ("a.JPG", "image"), ("a.svg", "image"), ("a.gif", "image"), ("a.webp", "image"),
    ("a.md", "markdown"), ("a.pdf", "pdf"), ("a.csv", "csv"), ("a.html", "html"),
    ("a.py", "code"), ("a.json", "code"), ("a.yml", "code"), ("a.css", "code"), ("Dockerfile", "code"),
    ("a.txt", "text"), ("a.log", "text"), ("a.mp4", "video"), ("a.webm", "video"), ("a.mp3", "audio"),
    ("a.wav", "audio"), ("a.docx", "office"), ("a.xlsx", "office"), ("a.zip", "archive"), ("a.xyz", "other"),
])
def test_kind_of(name, kind):
    assert pf.kind_of(name) == kind


def test_mime():
    assert pf.mime_of("a.svg") == "image/svg+xml"
    assert pf.mime_of("a.pdf") == "application/pdf"
    assert pf.mime_of("a.unknownext") == "application/octet-stream"


# ───────────────────────────── arvore e busca ─────────────────────────────
def test_arvore_oculta_pastas_de_sistema(proj):
    names = [i["name"] for i in pf.list_dir(str(proj))["items"]]
    for hidden in (".git", "node_modules", "venv", "__pycache__", "x.pyc"):
        assert hidden not in names
    assert names[:2] == ["docs", "src"]          # pastas primeiro
    assert "img.png" in names


def test_arvore_mostrar_ocultos(proj):
    names = [i["name"] for i in pf.list_dir(str(proj), show_hidden=True)["items"]]
    assert "node_modules" in names and ".git" not in names            # P10.1.43: .git nunca aparece


def test_arvore_subpasta_e_inexistente(proj):
    d = pf.list_dir(str(proj), "docs")
    assert d["dir"] == "docs"
    assert {i["name"] for i in d["items"]} == {"README.md", "dados.csv", "ação.txt"}
    with pytest.raises(pf.PathDenied) as e:
        pf.list_dir(str(proj), "nao-existe")
    assert e.value.status == 404


def test_busca_sem_acento_e_sem_ocultos(proj):
    got = [i["rel"] for i in pf.search(str(proj), "ACAO")["items"]]
    assert got == ["docs/ação.txt"]
    assert not pf.search(str(proj), "i.js")["items"]          # dentro de node_modules
    assert pf.search(str(proj), "i.js", show_hidden=True)["items"]
    assert pf.search(str(proj), "")["items"] == []


# ───────────────────────────── info e leitura ─────────────────────────────
def test_info(proj):
    i = pf.file_info(str(proj), "docs/README.md")
    assert i["kind"] == "markdown" and i["text"] and i["mode"] == "full" and i["size"] in (9, 10)
    i = pf.file_info(str(proj), "img.png")
    assert i["kind"] == "image" and not i["text"]
    with pytest.raises(pf.PathDenied) as e:
        pf.file_info(str(proj), "nada.txt")
    assert e.value.status == 404


def test_arquivo_grande_em_partes(tmp_path, monkeypatch):
    root = tmp_path / "p"
    root.mkdir()
    linhas = "".join(f"linha {i:07d} áéí\n" for i in range(2000))
    (root / "big.log").write_bytes(linhas.encode("utf-8"))
    monkeypatch.setattr(pf, "TEXT_FULL_MAX", 4000)
    assert pf.file_info(str(root), "big.log")["mode"] == "chunked"
    got, off, parts = "", 0, 0
    while off is not None:
        r = pf.read_text(str(root), "big.log", off, 3000)
        got += r["text"]
        off = r["next"]
        parts += 1
        assert parts < 500
    assert (got == linhas) is True and parts > 1                         # nenhuma linha/caractere partido
    monkeypatch.setattr(pf, "TEXT_HARD_MAX", 5000)
    assert pf.file_info(str(root), "big.log")["mode"] == "download"
    with pytest.raises(pf.PathDenied) as e:
        pf.read_text(str(root), "big.log")
    assert e.value.status == 413


def test_binario_nao_le_como_texto(proj):
    (proj / "dados.bin").write_bytes(b"\x00\x01\x02\x03")
    with pytest.raises(pf.PathDenied) as e:
        pf.read_text(str(proj), "dados.bin")
    assert e.value.status == 415


def test_bom_removido(proj):
    (proj / "b.txt").write_bytes(b"\xef\xbb\xbfola")
    assert pf.read_text(str(proj), "b.txt")["text"] == "ola"


# ───────────────────────────── cabecalhos (SVG/HTML sem script) ─────────────────────────────
def test_svg_html_sandbox(proj):
    for n in ("a.svg", "a.html"):
        h = pf.raw_headers(str(proj / n))
        assert h["Content-Security-Policy"].startswith("sandbox")
        assert "allow-scripts" not in h["Content-Security-Policy"]
        assert "allow-same-origin" not in h["Content-Security-Policy"]
        assert h["X-Content-Type-Options"] == "nosniff"
    h = pf.raw_headers(str(proj / "a.zip"))
    assert h["Content-Disposition"].startswith("attachment")
    h = pf.raw_headers(str(proj / "a.png"))
    assert h["Content-Disposition"].startswith("inline")
    assert pf.raw_headers(str(proj / "a.png"), download=True)["Content-Disposition"].startswith("attachment")


# ───────────────────────────── handlers (auth + raiz do projeto) ─────────────────────────────
class _Client:
    def __init__(self, host="127.0.0.1"):
        self.host = host


class _Req:
    def __init__(self, qp=None, auth=True, host="127.0.0.1", body=None):
        self.query_params = dict(qp or {})
        self.cookies = {"sid": cw.TOKEN} if auth else {}
        self.client = _Client(host)
        self.headers = {}   # P54: cw.client_ip lê cf-connecting-ip
        self.state = type("S", (), {"user": None})()
        self._body = body or {}

    async def json(self):
        return self._body


def _call(handler, **kw):
    r = asyncio.run(handler(_Req(**kw)))
    body = r.body if hasattr(r, "body") else b""
    return r, (json.loads(body) if body and r.media_type == "application/json" else None)


@pytest.fixture()
def tab(proj, monkeypatch):
    monkeypatch.setitem(cw.S.paths, "k1", str(proj))
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [])
    monkeypatch.setattr(cw, "SCAN_ROOTS", [])
    return str(proj)


def test_handler_exige_auth(tab):
    for h in (cw.api_pf_tree, cw.api_pf_info, cw.api_pf_text, cw.api_pf_raw, cw.api_pf_search, cw.api_pf_locate):
        r, _ = _call(h, qp={"project": tab, "path": "src/app.py"}, auth=False)
        assert r.status_code == 403


def test_handler_arvore_e_texto(tab):
    r, j = _call(cw.api_pf_tree, qp={"project": tab})
    assert r.status_code == 200 and {"docs", "src"} <= {i["name"] for i in j["items"]}
    r, j = _call(cw.api_pf_text, qp={"project": tab, "path": "src/app.py"})
    assert r.status_code == 200 and j["text"].startswith("print")
    r, j = _call(cw.api_pf_info, qp={"key": "k1", "path": "docs/dados.csv"})
    assert r.status_code == 200 and j["kind"] == "csv"


@pytest.mark.parametrize("handler", ["api_pf_text", "api_pf_info", "api_pf_raw"])
@pytest.mark.parametrize("path", ["../segredo.txt", "src/../../segredo.txt", "..%2Fsegredo.txt", "/etc/passwd"])
def test_handler_traversal_403(tab, handler, path):
    r, _ = _call(getattr(cw, handler), qp={"project": tab, "path": path})
    assert r.status_code in (403, 404)
    assert b"TOP SECRET" not in (getattr(r, "body", b"") or b"")


def test_handler_traversal_no_tree_e_busca(tab):
    r, _ = _call(cw.api_pf_tree, qp={"project": tab, "dir": ".."})
    assert r.status_code == 404                                       # P10.1.43
    r, _ = _call(cw.api_pf_tree, qp={"project": os.path.dirname(tab)})   # pasta-mae nao e projeto
    assert r.status_code == 403


def test_handler_projeto_desconhecido(tab, tmp_path):
    outro = tmp_path / "outro"
    outro.mkdir()
    r, _ = _call(cw.api_pf_tree, qp={"project": str(outro)})
    assert r.status_code == 403


def test_handler_raw_svg_com_csp(tab, proj):
    (proj / "x.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>")
    r, _ = _call(cw.api_pf_raw, qp={"project": tab, "path": "x.svg"})
    assert r.status_code == 200
    assert r.headers["content-security-policy"].startswith("sandbox")
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert r.headers["x-content-type-options"] == "nosniff"


def test_handler_locate(tab, proj):
    r, j = _call(cw.api_pf_locate, qp={"path": str(proj / "docs" / "README.md")})
    assert r.status_code == 200 and j["rel"] == "docs/README.md"
    r, _ = _call(cw.api_pf_locate, qp={"path": str(proj.parent / "segredo.txt")})
    assert r.status_code == 403


def test_desktop_so_local(tab):
    r, _ = _call(cw.api_pf_desktop, host="10.0.0.5", body={"project": tab, "path": "src/app.py", "action": "open"})
    assert r.status_code == 403


# ───────────────────────────── Telegram: /arquivo <caminho> manda o link ─────────────────────────────
def test_telegram_arquivo(tmp_path):
    import time
    import test_p42 as t42
    from cw import telegram_bot as tg

    store = tg.TgStore(str(tmp_path), now=lambda: 1_700_000_000.0)
    store.d.update(token=t42.TOKEN, enabled=True, chat_id=t42.ME)
    api, be = t42.FakeApi(), t42.FakeBackend()
    asked = []

    async def file_link(path):
        asked.append(path)
        if "fora" in path:
            return {"error": "esse arquivo não está em nenhum projeto liberado"}
        return {"url": "http://100.64.0.9:8765/?orbita_file=C%3A%5Cp%5Cdocs%5Crel.pdf", "name": "rel.pdf"}

    be.file_link = file_link
    bot = tg.TelegramBot(store, api, be, t42.FakeModel(), now=lambda: 1_700_000_000.0, localtime=time.gmtime)
    asyncio.run(bot.handle_update(t42.msg("/arquivo docs/rel.pdf")))
    out = t42.texts(api)
    assert asked == ["docs/rel.pdf"] and "orbita_file=" in out and "rel.pdf" in out
    assert "?t=" not in out and "code=" not in out            # nunca token nem codigo de pareamento
    asyncio.run(bot.handle_update(t42.msg("/arquivo C:/fora/x.txt")))
    assert "Não consegui gerar o link" in t42.texts(api)
    asyncio.run(bot.handle_update(t42.msg("/arquivo")))
    assert "Uso: /arquivo" in t42.texts(api)
    assert "/arquivo" in tg.HELP_TEXT


def test_backend_file_link_so_dentro_de_pastas_permitidas(tab, proj, tmp_path, monkeypatch):
    async def fake_http(self, method, path, *a, **kw):
        return 200, {"tailscale": "http://100.64.0.9:8765/", "lan": None, "public": None}
    monkeypatch.setattr(cw.OrbitaTgBackend, "_http", fake_http)
    be = cw.OrbitaTgBackend()
    ok = asyncio.run(be.file_link("docs/README.md"))
    assert ok["url"].startswith("http://100.64.0.9:8765/?orbita_file=") and "README.md" in ok["url"] and "t=" not in ok["url"].split("?", 1)[1].split("orbita_file")[0]
    ok = asyncio.run(be.file_link(str(proj / "src" / "app.py")))
    assert "app.py" in ok["url"]
    assert "error" in asyncio.run(be.file_link(str(tmp_path / "segredo.txt")))
    assert "error" in asyncio.run(be.file_link("../segredo.txt"))
    assert "error" in asyncio.run(be.file_link("nao-existe.txt"))
