"""P30 - localizar o Claude Code no app instalado e nunca falhar calado ao abrir uma aba.

Rodar:  python -m pytest test_claude_locator.py -q
Cobre: PATH vazio, claude em local conhecido (Windows/Mac), CLAUDE_CLI_PATH, caminho
configurado, atalho npm (claude.cmd) resolvido para o claude.exe, e a mensagem de erro ao
abrir aba (Claude Code nao encontrado / sem login / pasta nao permitida / erro do SDK).
"""
import asyncio
import os

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import claude_locator as L

H = r"C:\Users\ana"
APPDATA = H + r"\AppData\Roaming"
LOCAL = H + r"\AppData\Local"
WENV = {"APPDATA": APPDATA, "LOCALAPPDATA": LOCAL, "PATH": ""}
NPM_EXE = APPDATA + r"\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe"


def fs(*paths):
    s = {os.path.normcase(p) for p in paths}
    return lambda p: os.path.normcase(p) in s


def win(env=None, files=(), configured="", home=H):
    return L.find_claude(configured, platform="win32", env={**WENV, **(env or {})}, home=home, exists=fs(*files))


# ── Windows ──────────────────────────────────────────────────────────────────
def test_win_path_vazio_acha_o_npm_em_local_conhecido():
    r = win(files=[NPM_EXE, APPDATA + r"\npm\claude.cmd"])
    assert r == {"path": NPM_EXE, "source": "local-conhecido"}


def test_win_atalho_cmd_no_path_vira_o_exe_real():
    r = win(env={"PATH": APPDATA + r"\npm"}, files=[APPDATA + r"\npm\claude.cmd", NPM_EXE])
    assert r == {"path": NPM_EXE, "source": "path"}


def test_win_exe_nativo_no_path_ou_em_local_bin():
    nat = r"C:\Tools\claude.exe"
    assert win(env={"PATH": r"C:\Tools"}, files=[nat]) == {"path": nat, "source": "path"}
    lb = H + r"\.local\bin\claude.exe"
    assert win(files=[lb]) == {"path": lb, "source": "local-conhecido"}
    pg = LOCAL + r"\Programs\claude\claude.exe"
    assert win(files=[pg]) == {"path": pg, "source": "local-conhecido"}


def test_win_variavel_claude_cli_path_vence_o_path_e_configurado_vence_tudo():
    var, cfg, path_exe = r"D:\v\claude.exe", r"D:\c\claude.exe", r"C:\Tools\claude.exe"
    files = [var, cfg, path_exe]
    assert win(env={"PATH": r"C:\Tools", "CLAUDE_CLI_PATH": var}, files=files)["source"] == "variavel"
    r = win(env={"PATH": r"C:\Tools", "CLAUDE_CLI_PATH": var}, files=files, configured=cfg)
    assert r == {"path": cfg, "source": "configurado"}
    # configurado invalido nao trava: cai para o proximo
    assert win(env={"PATH": r"C:\Tools"}, files=[path_exe], configured=r"D:\nao\existe.exe")["source"] == "path"


def test_win_so_atalho_npm_antigo_sem_exe_nao_serve_ao_sdk():
    files = [APPDATA + r"\npm\claude.cmd"]
    assert win(files=files) is None
    assert L.shim_only("win32", {**WENV}, H, fs(*files)) is True
    assert L.shim_only("win32", {**WENV}, H, fs(NPM_EXE, *files)) is False


def test_win_nada_instalado():
    assert win() is None
    assert L.shim_only("win32", {**WENV}, H, fs()) is False


def test_resolve_shim_le_o_cmd_quando_o_layout_e_diferente(tmp_path):
    base = tmp_path / "bin"
    (base / "pkg").mkdir(parents=True)
    exe = base / "pkg" / "claude.exe"
    exe.write_bytes(b"x")
    shim = base / "claude.cmd"
    shim.write_text('@ECHO off\r\n"%dp0%\\pkg\\claude.exe"   %*\r\n')
    assert L.resolve_shim(str(shim)) == str(exe)
    (base / "pkg" / "claude.exe").unlink()
    assert L.resolve_shim(str(shim)) is None


# ── Mac / Linux ──────────────────────────────────────────────────────────────
MH = "/Users/ana"


def mac(env=None, files=(), configured=""):
    s = set(files)
    return L.find_claude(configured, platform="darwin", env={"PATH": "", **(env or {})}, home=MH,
                         exists=lambda p: p in s, executable=lambda p: p in s)


@pytest.mark.parametrize("onde", ["/opt/homebrew/bin/claude", "/usr/local/bin/claude", MH + "/.local/bin/claude",
                                  MH + "/.npm-global/bin/claude", MH + "/.claude/local/claude"])
def test_mac_locais_conhecidos_com_path_vazio(onde):
    assert mac(files=[onde]) == {"path": onde, "source": "local-conhecido"}


def test_mac_path_variavel_e_configurado():
    assert mac(env={"PATH": "/x/bin"}, files=["/x/bin/claude", "/opt/homebrew/bin/claude"])["source"] == "path"
    assert mac(env={"CLAUDE_CLI_PATH": "/v/claude"}, files=["/v/claude", "/opt/homebrew/bin/claude"])["source"] == "variavel"
    assert mac(files=["/c/claude", "/opt/homebrew/bin/claude"], configured="/c/claude")["source"] == "configurado"
    assert mac() is None


def test_mac_arquivo_sem_permissao_de_execucao_nao_serve():
    s = {"/opt/homebrew/bin/claude"}
    assert L.find_claude("", "darwin", {"PATH": ""}, MH, exists=lambda p: p in s, executable=lambda p: False) is None


# ── versao ───────────────────────────────────────────────────────────────────
def test_run_version_ok_e_erros(tmp_path):
    import sys
    if sys.platform != "win32":
        pytest.skip("script .cmd so no Windows")
    ok = tmp_path / "fake.cmd"
    ok.write_text("@echo off\r\necho 2.1.333 (Claude Code)\r\n")
    assert L.run_version(str(ok)) == {"ok": True, "version": "2.1.333", "raw": "2.1.333 (Claude Code)"}
    bad = tmp_path / "bad.cmd"
    bad.write_text("@echo off\r\necho quebrou\r\nexit /b 3\r\n")
    r = L.run_version(str(bad))
    assert r["ok"] is False and "quebrou" in r["error"]
    assert L.run_version(str(tmp_path / "nao-existe.exe"))["ok"] is False


def test_run_version_real_se_o_claude_existe():
    f = L.find_claude("")
    if not f:
        pytest.skip("Claude Code nao instalado nesta maquina")
    r = L.run_version(f["path"])
    assert r["ok"] and r["version"][0].isdigit()


# ── mensagens de erro ao abrir aba ───────────────────────────────────────────
class CLINotFoundError(Exception):
    pass


class ProcessError(Exception):
    pass


def test_erro_claude_nao_encontrado_tem_motivo_e_proximo_passo():
    i = L.classify_open_error(CLINotFoundError("Claude Code not found. Install ..."), platform="win32")
    assert i["code"] == "claude_not_found" and "não encontrou o Claude Code" in i["message"]
    assert "irm https://claude.ai/install.ps1" in i["next_step"] and "Caminho do Claude Code" in i["next_step"]
    m = L.classify_open_error(CLINotFoundError("x"), platform="darwin")
    assert "npm install -g @anthropic-ai/claude-code" in m["next_step"]


@pytest.mark.parametrize("msg", ["Not logged in · Please run /login", "Invalid API key", "401 Unauthorized",
                                 "authentication_error: OAuth token has expired"])
def test_erro_sem_login(msg):
    i = L.classify_open_error(RuntimeError(msg))
    assert i["code"] == "claude_not_logged_in" and "login" in i["next_step"].lower()


def test_erro_processo_e_generico():
    assert L.classify_open_error(ProcessError("Command failed with exit code 1"))["code"] == "claude_crashed"
    g = L.classify_open_error(ValueError("algo estranho " + "x" * 500))
    assert g["code"] == "sdk_error" and len(g["message"]) < 260 and "Diagnóstico" in g["next_step"]


def test_erro_de_pasta():
    assert L.classify_open_error(None, folder_error="not_allowed")["code"] == "folder_not_allowed"
    assert "Pastas de projetos" in L.classify_open_error(None, folder_error="not_allowed")["next_step"]
    assert L.classify_open_error(None, folder_error="invalid")["code"] == "folder_invalid"


# ── servidor: /api/open nunca falha calado ───────────────────────────────────
@pytest.fixture
def srv(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    proj = tmp_path / "meu-projeto"
    proj.mkdir()
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(tmp_path)])
    monkeypatch.setattr(cw._folders, "is_never_listed", lambda *a, **k: False)   # tmp fica em AppData
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)

    def client(ip="127.0.0.1"):
        async def app(scope, receive, send):
            if scope["type"] in ("http", "websocket"):
                scope = {**scope, "client": (ip, 50000)}
            await cw.app(scope, receive, send)
        c = TestClient(app, base_url="http://testserver")
        c.cookies.set("sid", cw.TOKEN)
        return c
    return client, str(proj), tmp_path


def test_abrir_aba_sem_claude_code_responde_o_motivo(srv, monkeypatch):
    client, proj, _ = srv
    monkeypatch.setattr(cw, "_claude_cli_available", lambda: False)
    spawned = []
    monkeypatch.setattr(cw, "open_provider_session", lambda *a, **k: spawned.append(a))
    r = client().post("/api/open", json={"path": proj})
    d = r.json()
    assert r.status_code == 409 and d["code"] in ("claude_not_found", "claude_shim")
    assert "Claude Code" in d["message"] and d["next_step"] and d["error"] == d["message"]
    assert not spawned                                    # nada de aba fantasma
    # o mesmo vale vindo do celular (outro IP)
    assert client("100.64.0.9").post("/api/open", json={"path": proj}).status_code == 409


def test_abrir_aba_com_claude_code_segue(srv, monkeypatch):
    client, proj, _ = srv
    monkeypatch.setattr(cw, "_claude_cli_available", lambda: True)
    calls = []

    async def fake(path, session_id, provider):
        calls.append((path, provider))
    monkeypatch.setattr(cw, "open_provider_session", fake)
    r = client().post("/api/open", json={"path": proj})
    assert r.status_code == 200 and r.json()["ok"] is True


def test_abrir_pasta_nao_permitida_e_invalida(srv, tmp_path):
    client, proj, base = srv
    fora = os.path.dirname(str(base))          # pasta existente, fora das permitidas
    r = client().post("/api/open", json={"path": fora})
    d = r.json()
    assert r.status_code == 403 and d["code"] == "folder_not_allowed" and "Pastas de projetos" in d["next_step"]
    r = client().post("/api/open", json={"path": str(base / "nao-existe")})
    assert r.status_code == 400 and r.json()["code"] == "folder_invalid"


def test_falha_ao_conectar_vira_evento_open_failed(monkeypatch, tmp_path):
    """Erro depois do aceite (sem login, SDK...) chega a TODOS os clientes (PC e celular)."""
    events = []
    monkeypatch.setattr(cw, "broadcast", lambda ev: events.append(ev))
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))

    class Boom:
        def __init__(self, options=None):
            pass

        async def connect(self):
            raise RuntimeError("Not logged in · Please run /login")
    monkeypatch.setattr(cw, "ClaudeSDKClient", Boom)
    asyncio.run(cw.open_session(str(tmp_path), session_id="abc"))
    ev = [e for e in events if e["type"] == "open_failed"]
    assert len(ev) == 1 and ev[0]["code"] == "claude_not_logged_in" and ev[0]["next_step"]
    assert not [e for e in events if e["type"] == "error"]          # sem o evento antigo que criava aba fantasma


# ── configuracao / diagnostico ───────────────────────────────────────────────
def test_cli_kwargs_passa_cli_path_so_quando_precisa(srv, monkeypatch):
    _, _, tmp = srv
    monkeypatch.setattr(cw, "_sdk_bundled_cli", lambda: False)
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: {"path": r"C:\x\claude.exe", "source": "path"})
    assert cw._cli_kwargs() == {"cli_path": r"C:\x\claude.exe"}                  # app instalado
    monkeypatch.setattr(cw, "_sdk_bundled_cli", lambda: True)
    assert cw._cli_kwargs() == {}                                                  # modo codigo: SDK usa o dele
    cw._claude_cli_cfg_save({"configured": r"C:\meu\claude.exe"})
    assert cw._cli_kwargs() == {"cli_path": r"C:\x\claude.exe"}                  # configurado vence o embutido
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: None)
    assert cw._cli_kwargs() == {}


def test_caminho_configurado_validacao_e_somente_local(srv, tmp_path):
    client, _, base = srv
    fake = base / ("claude.exe" if os.name == "nt" else "claude")
    fake.write_bytes(b"x")
    if os.name != "nt":
        os.chmod(fake, 0o755)
    r = client().post("/api/claude/cli/set", json={"path": str(base / "nao-existe.exe")})
    assert r.status_code == 400 and r.json()["ok"] is False
    r = client().post("/api/claude/cli/set", json={"path": str(fake)})
    assert r.status_code == 200 and r.json()["configured"] == str(fake) and r.json()["effective"]["source"] == "configurado"
    assert client().get("/api/claude/cli").json()["configured"] == str(fake)
    assert client().post("/api/claude/cli/set", json={"path": ""}).json()["configured"] == ""     # volta ao automatico
    for url in ("/api/claude/cli/set", "/api/claude/cli/detect", "/api/claude/cli/test"):
        assert client("100.64.0.9").post(url, json={"path": str(fake)}).status_code == 403          # nao pelo celular


def test_diagnostico_sem_segredos(srv, monkeypatch):
    client, _, base = srv
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: {"path": r"C:\x\claude.exe", "source": "path"})
    monkeypatch.setattr(L, "run_version", lambda p, timeout=0: {"ok": True, "version": "2.1.333"})

    class R:
        returncode = 0
        stdout = ('{"loggedIn": true, "authMethod": "claude.ai", "email": "pessoa@exemplo.com", '
                  '"orgId": "ORG-123", "orgName": "Empresa Secreta"}')
    monkeypatch.setattr(cw.subprocess, "run", lambda *a, **k: R())
    monkeypatch.setattr(cw, "tailscale_ip", lambda: "100.64.0.1")
    d = client().get("/api/diagnostics").json()
    assert d["claude"]["path"] == r"C:\x\claude.exe" and d["claude"]["version"] == "2.1.333"
    assert d["claude"]["logged_in"] is True and d["claude"]["auth_method"] == "claude.ai"
    assert d["tailscale_ip"] == "100.64.0.1" and d["port"] and d["app_version"] and d["allowed_roots"] == [str(base)]
    texto = str(d)
    for segredo in (cw.TOKEN, "pessoa@exemplo.com", "ORG-123", "Empresa Secreta"):
        assert segredo not in texto
    assert "Claude Code:" in d["report"] and "logado: sim" in d["report"]
    assert client().get("/api/diagnostics").status_code == 200
    anon = TestClient(cw.app)
    assert anon.get("/api/diagnostics").status_code == 401


def test_diagnostico_quando_nao_acha_o_claude(srv, monkeypatch):
    client, _, _ = srv
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: None)
    d = client().get("/api/diagnostics").json()
    assert d["claude"]["path"] == "" and "NÃO ENCONTRADO" in d["report"]


# ── P31: checagem unica de login (Diagnostico e painel "Autenticacao Anthropic") ─
class _R:
    def __init__(self, stdout="", stderr="", rc=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, rc


def test_auth_status_logado_e_nao_logado():
    ok = L.auth_status("claude.exe", run=lambda *a, **k: _R('{"loggedIn": true, "authMethod": "claude.ai", "email": "x@y"}'))
    assert ok == {"logged_in": True, "method": "claude.ai", "error": ""}          # sem e-mail no retorno
    no = L.auth_status("claude.exe", run=lambda *a, **k: _R('{"loggedIn": false}', rc=1))
    assert no["logged_in"] is False
    # lixo antes do JSON (avisos do CLI) nao atrapalha
    assert L.auth_status("c", run=lambda *a, **k: _R('aviso\n{"loggedIn": true}'))["logged_in"] is True


def test_auth_status_timeout_ou_erro_nunca_vira_nao_autenticado():
    import subprocess as sp
    calls = []

    def lento(*a, **k):
        calls.append(1)
        raise sp.TimeoutExpired("claude", 1)
    r = L.auth_status("claude.exe", timeout=1, retries=1, run=lento)
    assert r["logged_in"] is None and "não respondeu" in r["error"] and len(calls) == 2   # tentou de novo
    assert L.auth_status("c", run=lambda *a, **k: _R("", "boom: algo", 2))["logged_in"] is None
    assert L.auth_status("c", run=lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()))["logged_in"] is None
    assert L.auth_status("")["logged_in"] is None


def test_auth_status_segunda_tentativa_acerta():
    import subprocess as sp
    seq = [sp.TimeoutExpired("c", 1), _R('{"loggedIn": true, "authMethod": "claude.ai"}')]

    def run(*a, **k):
        v = seq.pop(0)
        if isinstance(v, Exception):
            raise v
        return v
    assert L.auth_status("c", retries=1, run=run)["logged_in"] is True


def test_painel_de_login_usa_a_mesma_checagem_do_diagnostico(srv, monkeypatch):
    client, _, _ = srv
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: {"path": r"C:\x\claude.exe", "source": "path"})
    # Brain-P1: o painel consulta o CLI que as SESSOES usam (cli_path do SDK), nao o do PATH.
    monkeypatch.setattr(cw, "_session_cli", lambda: (r"C:\x\claude.exe", "externo"))
    monkeypatch.setattr(L, "run_version", lambda p, timeout=0: {"ok": True, "version": "2.1.333"})
    monkeypatch.setattr(cw, "tailscale_ip", lambda: "")
    estados = [{"logged_in": True, "method": "claude.ai", "error": ""},
               {"logged_in": None, "method": "", "error": "o claude auth status não respondeu em 25s"},
               {"logged_in": False, "method": "", "error": ""}]
    for est in estados:
        monkeypatch.setattr(L, "auth_status", lambda path, *a, _e=est, **k: _e)
        painel = client().get("/api/claude-login/check").json()
        diag = client().get("/api/diagnostics").json()["claude"]
        assert painel["logged_in"] == diag["logged_in"] == est["logged_in"]       # unificado
    assert painel["found"] is True and painel["path"] == r"C:\x\claude.exe"


def test_painel_de_login_sem_claude_code_instalado(srv, monkeypatch):
    client, _, _ = srv
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: None)
    monkeypatch.setattr(cw, "_session_cli", lambda: ("", ""))     # Brain-P1: nem CLI externo nem o embutido do SDK
    d = client().get("/api/claude-login/check").json()
    assert d["logged_in"] is None and d["found"] is False and "Instale" in d["next_step"]
