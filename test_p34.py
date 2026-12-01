"""P34 — subprocessos sem janela de console, suspensão/retomada de abas ociosas e
nome de exibição do projeto.

Sem processo real do Claude e sem rede. Rode com: python -m pytest test_p34.py
"""
import ast
import asyncio
import json
import os
import pathlib
import subprocess
import sys

import pytest

import claude_web as cw
from cw import nowindow

ROOT = pathlib.Path(__file__).resolve().parent
KEY = "c:\\proj::abc"


@pytest.fixture
def tmp_path():
    """tmp_path próprio: o do pytest quebra neste Windows (link 'current' em ponto de montagem)."""
    import shutil, tempfile
    d = tempfile.mkdtemp(prefix="p34_")
    yield pathlib.Path(d)
    shutil.rmtree(d, ignore_errors=True)


# ───────────────────────── 1. nenhum subprocesso sem CREATE_NO_WINDOW ─────────────────────────
SPAWN_CALLS = {
    ("subprocess", "run"), ("subprocess", "Popen"), ("subprocess", "check_output"),
    ("subprocess", "check_call"), ("subprocess", "call"),
    ("asyncio", "create_subprocess_exec"), ("asyncio", "create_subprocess_shell"),
    ("anyio", "open_process"), ("anyio", "run_process"),
}
SKIP_DIRS = {".venv", ".venv-orbita", "node_modules", "build", "dist", "frontend", "static", "__pycache__",
             "obsidian-orbita", "obsidian-gerenciar_claude_no_iphone", ".git", "eslint", "docs"}
# Scripts utilitarios de linha de comando (rodam num terminal, nao no app empacotado) e testes.
SKIP_FILES = {"conftest.py", "check_users.py", "create_admin.py", "reset_password.py"}


def _source_files():
    for p in ROOT.rglob("*.py"):
        rel = p.relative_to(ROOT)
        if set(rel.parts[:-1]) & SKIP_DIRS or p.name.startswith("test_") or p.name in SKIP_FILES:
            continue
        yield p


def _has_no_window(call: ast.Call) -> bool:
    for kw in call.keywords:
        if kw.arg == "creationflags":
            return True
        if kw.arg is None and isinstance(kw.value, ast.Name) and kw.value.id in ("NOWIN", "kw"):
            return True
    return False


def test_no_subprocess_call_without_no_window():
    offenders = []
    for path in _source_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and (node.func.value.id, node.func.attr) in SPAWN_CALLS
                    and not _has_no_window(node)):
                offenders.append(f"{path.relative_to(ROOT)}:{node.lineno} {node.func.value.id}.{node.func.attr}")
    assert not offenders, "subprocesso sem CREATE_NO_WINDOW (use **NOWIN):\n" + "\n".join(offenders)


def test_kw_dicts_carry_the_flag():
    """Os dois modulos que montam kwargs a mao (`**kw`) precisam realmente setar o flag."""
    for rel in ("cw/claude_locator.py", "cw/updater.py"):
        assert "0x08000000" in (ROOT / rel).read_text(encoding="utf-8")


def test_nowin_kwargs_per_platform():
    if sys.platform == "win32":
        assert nowindow.NOWIN == {"creationflags": 0x08000000}
    else:
        assert nowindow.NOWIN == {}


def test_merge_flags_respects_detached_and_new_console():
    assert nowindow.merge_flags(0) == nowindow.CREATE_NO_WINDOW
    assert nowindow.merge_flags(0x200) == 0x200 | nowindow.CREATE_NO_WINDOW
    # CREATE_NO_WINDOW e incompativel com DETACHED_PROCESS / CREATE_NEW_CONSOLE
    assert nowindow.merge_flags(nowindow.DETACHED_PROCESS) == nowindow.DETACHED_PROCESS
    assert nowindow.merge_flags(nowindow.CREATE_NEW_CONSOLE) == nowindow.CREATE_NEW_CONSOLE


@pytest.mark.skipif(sys.platform != "win32", reason="CREATE_NO_WINDOW so existe no Windows")
def test_sdk_transport_path_gets_the_flag(monkeypatch):
    """O SDK usa anyio.open_process (sem creationflags): a rede de seguranca do Popen tem que cobrir."""
    import anyio
    assert cw._install_nowindow is nowindow.install
    nowindow.install()
    seen = []
    real = nowindow._orig_init

    def spy(self, *a, **kw):
        seen.append(kw.get("creationflags"))
        return real(self, *a, **kw)

    # o wrapper instalado chama nowindow._orig_init -> espiona nele
    monkeypatch.setattr(nowindow, "_orig_init", spy)

    async def go():
        p = await anyio.open_process([sys.executable, "-c", "print(1)"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)
        await p.wait()

    asyncio.run(go())
    assert seen and all(f and f & nowindow.CREATE_NO_WINDOW for f in seen), seen


@pytest.mark.skipif(sys.platform != "win32", reason="CREATE_NO_WINDOW so existe no Windows")
def test_asyncio_shell_and_exec_get_the_flag(monkeypatch):
    nowindow.install()
    seen = []
    real = nowindow._orig_init
    monkeypatch.setattr(nowindow, "_orig_init", lambda self, *a, **kw: (seen.append(kw.get("creationflags")), real(self, *a, **kw))[1])

    async def go():
        p = await asyncio.create_subprocess_exec(sys.executable, "-c", "pass", **cw.NOWIN)
        await p.wait()
        p = await asyncio.create_subprocess_shell("exit 0", **cw.NOWIN)
        await p.wait()

    asyncio.run(go())
    assert len(seen) == 2 and all(f & nowindow.CREATE_NO_WINDOW for f in seen)


# ───────────────────────── 2. suspensão e retomada de aba ociosa ─────────────────────────
class FakeClient(cw.ClaudeSDKClient):
    """ClaudeSDKClient sem processo: conta conexões/desconexões."""
    def __init__(self):             # nao chama super().__init__ (nao cria transporte)
        self.disconnected = 0

    async def disconnect(self):
        self.disconnected += 1


@pytest.fixture
def tabs(monkeypatch):
    clients, busy, locks, pend, meta, last = {}, {}, {}, {}, {}, {}
    monkeypatch.setattr(cw.S, "clients", clients)
    monkeypatch.setattr(cw.S, "busy", busy)
    monkeypatch.setattr(cw.S, "send_locks", locks)
    monkeypatch.setattr(cw.S, "pending_info", pend)
    monkeypatch.setattr(cw.S, "session_meta", meta)
    monkeypatch.setattr(cw, "_LAST_USED", last)
    monkeypatch.setattr(cw, "broadcast", lambda ev: events.append(ev))
    events.clear()
    return types.SimpleNamespace(clients=clients, busy=busy, locks=locks, pend=pend, meta=meta, last=last)


import types  # noqa: E402
events = []


def run(coro):
    return asyncio.run(coro)


def test_idle_tab_is_suspended_after_timeout(tabs):
    c = FakeClient()
    tabs.clients[KEY] = c
    tabs.last[KEY] = 1000.0
    assert run(cw._suspend_idle_once(now=1000.0 + 29 * 60, minutes=30)) == []        # ainda dentro dos 30 min
    assert isinstance(tabs.clients[KEY], cw.ClaudeSDKClient)
    assert run(cw._suspend_idle_once(now=1000.0 + 31 * 60, minutes=30)) == [KEY]
    assert c.disconnected == 1                                                      # processo encerrado
    assert isinstance(tabs.clients[KEY], cw.SuspendedClaude)
    assert KEY in tabs.clients                                                      # a aba continua aberta
    assert {"type": "tab_suspended", "key": KEY, "suspended": True} in events


def test_working_tabs_are_never_suspended(tabs, monkeypatch):
    c = FakeClient()
    tabs.clients[KEY] = c
    tabs.last[KEY] = 0.001
    tabs.busy[KEY] = True                                                           # Claude trabalhando
    assert run(cw._suspend_idle_once(now=10 ** 9, minutes=30)) == []
    tabs.busy[KEY] = False
    tabs.pend["p1"] = {"key": KEY}                                                  # esperando permissao
    assert run(cw._suspend_idle_once(now=10 ** 9, minutes=30)) == []
    tabs.pend.clear()
    monkeypatch.setattr(cw.BG, "active", lambda k: True)                            # tarefa em segundo plano
    assert run(cw._suspend_idle_once(now=10 ** 9, minutes=30)) == []
    monkeypatch.setattr(cw.BG, "active", lambda k: False)
    assert run(cw._suspend_idle_once(now=10 ** 9, minutes=0)) == []                 # 0 = nunca suspender
    assert c.disconnected == 0
    assert run(cw._suspend_idle_once(now=10 ** 9, minutes=30)) == [KEY]


def test_wake_resumes_by_session_and_counts_processes(tabs, monkeypatch):
    tabs.clients[KEY] = cw.SuspendedClaude("idle")
    tabs.clients["d:\\b::x"] = FakeClient()
    assert cw._running_claude_processes() == 1                                      # a suspensa nao conta
    new = FakeClient()
    calls = []

    async def fake_reconnect(key):
        calls.append(key)                                                           # resume pelo claude_session_id
        tabs.clients[key] = new
        return new

    monkeypatch.setattr(cw, "_reconnect_client", fake_reconnect)
    assert run(cw._wake_session(KEY)) is new
    assert calls == [KEY]
    assert cw._running_claude_processes() == 2
    assert tabs.last[KEY] > 0
    # acordar de novo e no-op (nao sobe segundo processo)
    assert run(cw._wake_session(KEY)) is new and calls == [KEY]


def test_send_on_suspended_tab_wakes_it_first(tabs, monkeypatch):
    tabs.clients[KEY] = cw.SuspendedClaude("lazy")
    woke = []

    async def fake_wake(key):
        woke.append(key)
        return None                                                                 # falhou: nao deve mandar nada

    monkeypatch.setattr(cw, "_wake_session", fake_wake)
    monkeypatch.setattr(cw.S, "paths", {KEY: "c:\\proj"})
    run(cw._run_send_locked("oi", KEY))
    assert woke == [KEY]
    assert any(e.get("type") == "error" for e in events)


def test_activate_endpoint_wakes_suspended_tab(tabs, monkeypatch):
    from starlette.testclient import TestClient
    from starlette.applications import Starlette
    from starlette.routing import Route
    tabs.clients[KEY] = cw.SuspendedClaude("lazy")
    monkeypatch.setattr(cw, "authed", lambda r: True)
    new = FakeClient()

    async def fake_reconnect(key):
        tabs.clients[key] = new
        return new

    monkeypatch.setattr(cw, "_reconnect_client", fake_reconnect)
    app = Starlette(routes=[Route("/api/tab/activate", cw.api_tab_activate, methods=["POST"])])
    c = TestClient(app)
    r = c.post("/api/tab/activate", json={"key": KEY})
    assert r.status_code == 200 and r.json() == {"ok": True, "woke": True, "suspended": False}
    assert c.post("/api/tab/activate", json={"key": "nao::existe"}).status_code == 404


def test_idle_settings_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    (tmp_path / "claude_web_config.json").write_text(
        json.dumps({"lazy_start": False, "idle_suspend_minutes": 5}), encoding="utf-8")
    monkeypatch.setattr(cw, "LAZY_START", True)
    monkeypatch.setattr(cw, "IDLE_SUSPEND_MINUTES", 30)
    cw.load_config()
    assert cw.LAZY_START is False and cw.IDLE_SUSPEND_MINUTES == 5


# ───────────────────────── 3. nome de exibição do projeto ─────────────────────────
@pytest.fixture
def pnames(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "PROJECT_NAMES_FILE", str(tmp_path / "names.json"))
    names = {}
    monkeypatch.setattr(cw.S, "project_names", names)
    monkeypatch.setattr(cw.S, "labels", {})
    monkeypatch.setattr(cw.S, "paths", {})
    monkeypatch.setattr(cw, "authed", lambda r: True)
    monkeypatch.setattr(cw, "broadcast", lambda ev: events.append(ev))
    events.clear()
    return names


def _client():
    from starlette.testclient import TestClient
    from starlette.applications import Starlette
    from starlette.routing import Route
    return TestClient(Starlette(routes=[Route("/api/project/rename", cw.api_project_rename, methods=["POST"])]))


def test_project_display_name_saved_and_restored(pnames, tmp_path):
    folder = tmp_path / "meu-projeto"
    folder.mkdir()
    path = str(folder)
    c = _client()
    assert cw.project_display_name(path) == "meu-projeto"

    r = c.post("/api/project/rename", json={"path": path, "name": "  Loja   da Maria  "})
    assert r.json() == {"ok": True, "name": "Loja da Maria", "folder_name": "meu-projeto", "renamed": True}
    assert cw.project_display_name(path) == "Loja da Maria"
    assert folder.is_dir() and [p.name for p in tmp_path.iterdir() if p.is_dir()] == ["meu-projeto"]   # pasta intacta
    # persistido por caminho e recarregado do disco
    assert cw.load_project_names() == {cw.norm(path): "Loja da Maria"}
    assert any(e["type"] == "project_renamed" and e["name"] == "Loja da Maria" for e in events)

    r = c.post("/api/project/rename", json={"path": path, "name": ""})                # restaurar nome original
    assert r.json()["renamed"] is False and r.json()["name"] == "meu-projeto"
    assert cw.project_display_name(path) == "meu-projeto"
    assert cw.load_project_names() == {}


def test_renaming_to_the_folder_name_counts_as_restore(pnames, tmp_path):
    path = str(tmp_path / "abc")
    c = _client()
    c.post("/api/project/rename", json={"path": path, "name": "Outro"})
    r = c.post("/api/project/rename", json={"path": path, "name": "abc"})
    assert r.json()["renamed"] is False and cw.norm(path) not in pnames


def test_new_tabs_use_display_name_as_base(pnames, tmp_path):
    path = str(tmp_path / "api-vendas")
    key = f"{cw.norm(path)}::s1"
    cw.S.paths[key] = path
    assert cw.proj_name_for_key(key) == "api-vendas"
    _client().post("/api/project/rename", json={"path": path, "name": "Vendas"})
    assert cw.proj_name_for_key(key) == "Vendas"                                      # aba sem nome proprio herda
    cw.S.labels[key] = "Minha aba"                                                    # nome proprio da aba vence
    assert cw.proj_name_for_key(key) == "Minha aba"
    # abas deste projeto recebem o nome de exibicao no evento de carga
    assert cw._proj_fields(path) == {"project_name": "Vendas", "folder_name": "api-vendas", "project_renamed": True}


def test_rename_requires_path(pnames):
    assert _client().post("/api/project/rename", json={"name": "x"}).status_code == 400
