"""P22 — Recentes de verdade, pastas de projetos e navegador de pastas.

Rodar:  python -m pytest test_folders.py -q
"""
import json
import os

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import folders as F

TOK = "tok-p22"


def mk(base, *parts):
    p = os.path.join(base, *parts)
    os.makedirs(p, exist_ok=True)
    return p


# ── regras puras ─────────────────────────────────────────────────────────────
def test_ocultas_e_sistema():
    for n in (".aws", ".cache", ".android", "AppData", "node_modules", "Library",
              "$Recycle.Bin", "Windows", "Program Files"):
        assert F.is_hidden_name(n), n
    assert not F.is_hidden_name("meu-projeto")


def test_pyinstaller_e_protegidas_nunca_listadas(tmp_path):
    app = mk(str(tmp_path), "Orbita")
    internal = mk(app, "_internal")
    open(os.path.join(internal, "base_library.zip"), "w").close()
    assert F.is_never_listed(internal)                       # marcador PyInstaller
    assert F.is_never_listed(os.path.join(app, "x"), [app])  # dentro da instalação
    assert F.is_never_listed(app, [app])
    assert not F.is_never_listed(mk(str(tmp_path), "proj"), [app])


def test_list_subfolders_so_pastas_com_selos(tmp_path):
    root = str(tmp_path)
    g = mk(root, "g"); mk(g, ".git")
    n = mk(root, "n"); open(os.path.join(n, "package.json"), "w").close()
    p = mk(root, "p"); open(os.path.join(p, "pyproject.toml"), "w").close()
    mk(root, "plain"); mk(root, ".oculta")
    open(os.path.join(root, "arquivo.txt"), "w").close()
    items = {i["name"]: i for i in F.list_subfolders(root, with_badges=True)}
    assert "arquivo.txt" not in items
    assert items["g"]["badges"] == ["git"]
    assert items["n"]["badges"] == ["node"]
    assert items["p"]["badges"] == ["python"]
    assert items["plain"]["badges"] == []
    assert items[".oculta"]["hidden"] is True


def test_sugestoes_so_existentes(tmp_path):
    home = str(tmp_path)
    mk(home, "Projetos"); mk(home, "Documents", "GitHub")
    got = [os.path.relpath(p, home) for p in F.suggest_roots(home)]
    assert os.path.join("Documents", "GitHub") in got
    assert any(g.lower() == "projetos" for g in got)
    assert not any("repos" in g.lower() for g in got)
    assert len([g for g in got if g.lower() == "projetos"]) == 1  # sem duplicar


def test_browse_confinado_e_sem_arquivos(tmp_path):
    home = mk(str(tmp_path), "home")
    mk(home, "a", "b"); mk(home, ".segredo"); mk(home, "AppData")
    open(os.path.join(home, "senha.txt"), "w").close()
    outside = mk(str(tmp_path), "fora")

    d, err = F.browse(home, [home])
    assert err is None
    names = [e["name"] for e in d["entries"]]
    assert names == ["a"]                       # sem arquivos, sem ocultas
    assert d["parent"] is None and d["crumbs"][0]["path"] == home

    d, _ = F.browse(home, [home], show_hidden=True)
    assert {".segredo", "AppData", "a"} == {e["name"] for e in d["entries"]}

    d, err = F.browse(os.path.join(home, "a", "b"), [home])
    assert err is None and d["parent"] == os.path.join(home, "a")
    assert [c["name"] for c in d["crumbs"]] == ["home", "a", "b"]

    assert F.browse(outside, [home])[1] == "fora"
    assert F.browse(os.path.join(home, "a", ".."), [home])[0]["path"]  # normalizado
    assert F.browse(os.path.join(home, "a", "..", "..", "fora"), [home])[1] == "fora"
    assert F.browse(os.path.join(home, "senha.txt"), [home])[1] == "nao_pasta"


def test_browse_protegida(tmp_path):
    home = mk(str(tmp_path), "home")
    app = mk(home, "Orbita")
    assert F.browse(app, [home], protected=[app])[1] == "protegida"
    d, _ = F.browse(home, [home], protected=[app])
    assert "Orbita" not in [e["name"] for e in d["entries"]]


# ── API ──────────────────────────────────────────────────────────────────────
@pytest.fixture()
def env(tmp_path, monkeypatch):
    home = mk(str(tmp_path), "home")
    data = mk(str(tmp_path), "data")
    monkeypatch.setenv("USERPROFILE", home)
    monkeypatch.setenv("HOME", home)
    monkeypatch.setattr(cw, "TOKEN", TOK)
    monkeypatch.setattr(cw, "DATA_DIR", data)
    monkeypatch.setattr(cw, "RECENTS_FILE", os.path.join(data, "recents.json"))
    monkeypatch.setattr(cw, "is_server_instance", lambda: False)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    monkeypatch.setattr(cw, "USER_SCAN_ROOTS", [])
    monkeypatch.setattr(cw, "USER_PROJECT_FOLDERS", [])
    monkeypatch.setattr(cw, "SCAN_ROOTS", [home])
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [cw._HERE])
    monkeypatch.setattr(cw, "ROOTS_PROMPTED", False)
    monkeypatch.setattr(cw.S, "recents", [])
    monkeypatch.setattr(cw, "_protected_paths", lambda: [data])
    c = TestClient(cw.app)
    return c, home, data


def get(c, path, **kw):
    sep = "&" if "?" in path else "?"
    return c.get(f"{path}{sep}t={TOK}", **kw)


def post(c, path, body):
    return c.post(f"{path}?t={TOK}", json=body)


def test_exige_autenticacao(env):
    c, home, _ = env
    for p in ("/api/browse", "/api/scan_roots", "/api/projects"):
        assert c.get(p).status_code in (401, 403)
    assert c.post("/api/recents/remove", json={"path": home}).status_code in (401, 403)
    assert c.post("/api/pick_folder").status_code in (401, 403)


def test_primeira_execucao_sem_historico(env):
    c, home, _ = env
    mk(home, ".aws"); mk(home, ".cache"); mk(home, "Documents")
    d = get(c, "/api/projects").json()
    assert d["recents"] == [] and d["scan"] == []     # nada do home aparece
    assert d["roots_setup"]["needed"] is True
    assert post(c, "/api/scan_roots/dismiss", {}).json()["ok"]
    assert get(c, "/api/projects").json()["roots_setup"]["needed"] is False


def test_recentes_so_abertos_max_15_e_remocao(env, tmp_path):
    c, home, data = env
    paths = [mk(home, f"p{i:02d}") for i in range(20)]
    cw.S.recents = paths
    cw.save_recents(cw.S.recents)
    app = mk(str(tmp_path), "x"); cw.S.recents.append(data)  # data dir nunca
    cw.save_recents(cw.S.recents)
    d = get(c, "/api/projects").json()
    got = [r["path"] for r in d["recents"]]
    assert got == paths[:15]                    # só abertos, ordem de uso, max 15
    assert data not in got
    assert post(c, "/api/recents/remove", {"path": paths[0]}).json()["ok"]
    got = [r["path"] for r in get(c, "/api/projects").json()["recents"]]
    assert paths[0] not in got and len(got) == 15 and os.path.isdir(paths[0])


def test_recentes_ignora_pasta_do_app(env):
    c, home, data = env
    inner = mk(data, "_internal")
    cw.save_recents([inner, mk(home, "ok")])
    cw.S.recents = cw.load_recents()
    got = [r["path"] for r in get(c, "/api/projects").json()["recents"]]
    assert got == [os.path.join(home, "ok")]


def test_scan_nas_pastas_de_projetos_e_ocultas(env):
    c, home, _ = env
    root = mk(home, "Projetos")
    g = mk(root, "api"); mk(g, ".git")
    mk(root, ".oculto"); mk(root, "node_modules")
    assert post(c, "/api/add_scan_root", {"path": root}).json()["scan_roots"] == [root]
    d = get(c, "/api/projects").json()
    by = {s["name"]: s for s in d["scan"]}
    assert by["api"]["badges"] == ["git"] and by["api"]["hidden"] is False
    assert by[".oculto"]["hidden"] and by["node_modules"]["hidden"]
    assert d["roots_setup"]["needed"] is False
    # remover raiz
    assert post(c, "/api/remove_scan_root", {"path": root}).json()["scan_roots"] == []
    assert get(c, "/api/projects").json()["scan"] == []


def test_add_root_nao_grava_home_de_brinde(env):
    c, home, data = env
    root = mk(home, "dev")
    post(c, "/api/add_scan_root", {"path": root})
    cfg = json.load(open(os.path.join(data, "claude_web_config.json"), encoding="utf-8"))
    assert cfg["scan_roots"] == [root]


def test_add_root_recusa_pasta_do_app(env):
    c, _, data = env
    assert post(c, "/api/add_scan_root", {"path": data}).status_code == 403


def test_config_post_nao_apaga_raizes(env):
    c, home, _ = env
    root = mk(home, "dev")
    post(c, "/api/add_scan_root", {"path": root})
    assert post(c, "/api/config", {"backend": "claude"}).json()["ok"]
    assert get(c, "/api/scan_roots").json()["roots"][0]["path"] == root


def test_api_browse(env):
    c, home, data = env
    mk(home, "a", "b"); mk(home, ".x")
    open(os.path.join(home, "f.txt"), "w").close()
    d = get(c, "/api/browse").json()                       # começa no home
    assert d["path"] == home and [e["name"] for e in d["entries"]] == ["a"]
    assert get(c, "/api/browse?show_hidden=1").json()["entries"][0]["name"] == ".x"
    assert get(c, "/api/browse?path=" + os.path.join(home, "a")).json()["parent"] == home
    assert get(c, "/api/browse?path=" + os.path.dirname(home)).status_code == 403
    assert get(c, "/api/browse?path=" + data).status_code == 404      # P10.1.43: dados do Órbita = inexistente
    assert get(c, "/api/browse?path=" + os.path.join(home, "f.txt")).status_code == 404
    assert d["native"] is False                            # TestClient não é 127.0.0.1


def test_browse_em_servidor_nao_inclui_home(env, monkeypatch):
    c, home, _ = env
    monkeypatch.setattr(cw, "is_server_instance", lambda: True)
    monkeypatch.setattr(cw, "SCAN_ROOTS", [])
    monkeypatch.setattr(cw, "PROJECT_FOLDERS", [])
    assert get(c, "/api/browse?path=" + home).status_code == 403


def test_open_respeita_permitidas(env):
    c, home, data = env
    assert post(c, "/api/open", {"path": data}).status_code == 403
    assert post(c, "/api/open", {"path": os.path.dirname(home)}).status_code == 403


def test_pick_folder_so_local(env):
    c, _, _ = env
    assert post(c, "/api/pick_folder", {}).status_code == 400   # cliente de teste não é loopback
