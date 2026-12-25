"""P38 - encerramento do app, instancia unica, checagem de login dos scripts, versao e frontend (textos)."""
import os
import re
import shutil
import subprocess
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.abspath(__file__))


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


# ── processos / encerramento ─────────────────────────────────────────────────

def _spawn_sleeper():
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])


def test_descendants_e_kill_children():
    from cw import lifecycle
    p = _spawn_sleeper()
    try:
        time.sleep(0.5)
        assert p.pid in lifecycle.descendants()
        killed = lifecycle.kill_children()
        assert p.pid in killed
        p.wait(timeout=5)
        assert p.poll() is not None
        assert not lifecycle.pid_alive(p.pid)
    finally:
        if p.poll() is None:
            p.kill()


def test_pid_alive():
    from cw import lifecycle
    assert lifecycle.pid_alive(os.getpid())
    assert not lifecycle.pid_alive(0) and not lifecycle.pid_alive("x") and not lifecycle.pid_alive(None)
    p = _spawn_sleeper()
    p.kill()
    p.wait()
    assert not lifecycle.pid_alive(p.pid)


def test_shutdown_all_para_servidor_mata_filhos_e_e_idempotente(monkeypatch, tmp_path):
    from cw import lifecycle
    lifecycle.reset_for_tests()
    armed, exits, stopped = [], [], []
    monkeypatch.setattr(lifecycle, "arm_watchdog", lambda d=5.0: armed.append(d))
    monkeypatch.setattr(lifecycle, "hard_exit", lambda code=0: exits.append(code))
    lifecycle.write_lock(str(tmp_path), 8765)
    p = _spawn_sleeper()
    try:
        time.sleep(0.4)
        lifecycle.shutdown_all(lambda: stopped.append(1))
        lifecycle.shutdown_all(lambda: stopped.append(2))     # segunda chamada: nada
        end = time.time() + 8
        while time.time() < end and not exits:
            time.sleep(0.05)
        assert armed == [lifecycle.QUIT_DEADLINE]               # prazo de 5 s armado uma vez
        assert stopped == [1] and exits == [0]
        p.wait(timeout=5)                                       # filho encerrado
        assert not os.path.exists(os.path.join(str(tmp_path), lifecycle.LOCK_FILE))   # trava liberada
    finally:
        lifecycle.reset_for_tests()
        if p.poll() is None:
            p.kill()


def test_prazo_de_encerramento_e_5_segundos():
    from cw import lifecycle
    assert lifecycle.QUIT_DEADLINE == 5.0


def test_watchdog_forca_a_saida_se_o_servidor_travar(monkeypatch):
    from cw import lifecycle
    lifecycle.reset_for_tests()
    exits = []
    monkeypatch.setattr(lifecycle, "hard_exit", lambda code=0: exits.append(code))
    monkeypatch.setattr(lifecycle, "kill_children", lambda grace=1.5: [])
    lifecycle.shutdown_all(lambda: time.sleep(30), exit_process=True, deadline=1.0)   # servidor "trava"
    end = time.time() + 6
    while time.time() < end and len(exits) < 2:      # as duas threads (shutdown e watchdog) chegam ao hard_exit
        time.sleep(0.05)
    lifecycle.reset_for_tests()
    assert len(exits) == 2 and set(exits) == {0}


# ── instancia unica / trava orfa ─────────────────────────────────────────────

def test_trava_estados(tmp_path):
    from cw import lifecycle
    d = str(tmp_path)
    assert lifecycle.evaluate_lock(d) == "none"
    dead = _spawn_sleeper()
    dead.kill()
    dead.wait()
    lifecycle.write_lock(d, 8765)
    import json
    lock = json.load(open(os.path.join(d, lifecycle.LOCK_FILE)))
    lock["pid"] = dead.pid
    json.dump(lock, open(os.path.join(d, lifecycle.LOCK_FILE), "w"))
    assert lifecycle.evaluate_lock(d, ping_fn=lambda port: True) == "orphan_dead"       # processo nao existe mais
    lock["pid"] = os.getppid() or os.getpid() + 0
    live = _spawn_sleeper()
    try:
        lock["pid"] = live.pid
        json.dump(lock, open(os.path.join(d, lifecycle.LOCK_FILE), "w"))
        assert lifecycle.evaluate_lock(d, ping_fn=lambda port: True) == "live"           # vivo e respondendo
        assert lifecycle.evaluate_lock(d, ping_fn=lambda port: False) == "orphan_hung"   # vivo, porta muda
        lifecycle.take_over_orphan(d, "orphan_dead")                                      # limpa a trava
        assert lifecycle.evaluate_lock(d) == "none"
    finally:
        live.kill()


def test_take_over_so_mata_se_for_o_orbita(tmp_path, monkeypatch):
    from cw import lifecycle
    d = str(tmp_path)
    live = _spawn_sleeper()
    try:
        import json
        json.dump({"pid": live.pid, "port": 1, "exe": "orbita.exe"}, open(os.path.join(d, lifecycle.LOCK_FILE), "w"))
        lifecycle.take_over_orphan(d, "orphan_hung")        # PID reaproveitado por outro programa: nao mata
        assert live.poll() is None
        assert not os.path.exists(os.path.join(d, lifecycle.LOCK_FILE))
        json.dump({"pid": live.pid, "port": 1, "exe": os.path.basename(sys.executable).lower()},
                  open(os.path.join(d, lifecycle.LOCK_FILE), "w"))
        lifecycle.take_over_orphan(d, "orphan_hung")        # mesmo executavel e travado: encerra
        live.wait(timeout=5)
    finally:
        if live.poll() is None:
            live.kill()


def test_main_usa_a_trava_e_o_encerramento():
    src = _read("claude_web.py")
    assert "lifecycle.evaluate_lock(DATA_DIR)" in src and "lifecycle.take_over_orphan" in src
    assert "lifecycle.write_lock(DATA_DIR, _LOCAL_PORT, public=_port)" in src and "lifecycle.shutdown_all(_stop_server)" in src
    assert "lifecycle.free_port_posix(_port)" in src


# ── janela: Cmd+Q / Sair ─────────────────────────────────────────────────────

def test_fechar_janela_esconde_mas_encerrar_o_app_encerra(monkeypatch, tmp_path):
    from cw import appwindow
    ctl = appwindow.AppController("http://127.0.0.1:1/", str(tmp_path), str(tmp_path), 1)

    class Win:
        hidden = 0

        def hide(self):
            Win.hidden += 1
    ctl._window = Win()
    ctl._tray = object()
    quits = []
    monkeypatch.setattr(ctl, "quit", lambda: quits.append(1))
    monkeypatch.setattr(appwindow, "_quit_requested_by_system", lambda: False)
    assert ctl._on_closing() is False               # botao fechar: esconde (cancela o fechamento)
    assert ctl._hidden is True and not quits
    monkeypatch.setattr(appwindow, "_quit_requested_by_system", lambda: True)
    assert ctl._on_closing() is True                # Cmd+Q: nao cancela, encerra
    assert quits == [1]


def test_quit_chama_shutdown_com_o_servidor(monkeypatch, tmp_path):
    from cw import appwindow, lifecycle
    ctl = appwindow.AppController("http://127.0.0.1:1/", str(tmp_path), str(tmp_path), 1)
    calls = []
    monkeypatch.setattr(lifecycle, "shutdown_all", lambda stop=None, **k: calls.append(stop))
    ctl._stop_server = lambda: None
    ctl.quit()
    assert calls == [ctl._stop_server] and ctl._quitting


def test_quit_requested_so_no_mac(monkeypatch):
    from cw import appwindow
    monkeypatch.setattr(sys, "platform", "win32")
    assert appwindow._quit_requested_by_system() is False


# ── scripts de instalacao: checagem de login ─────────────────────────────────

def _bash():
    """Um bash que funcione (no Windows o 'bash' do PATH pode ser o WSL, sem distro)."""
    for c in ("C:/Program Files/Git/bin/bash.exe", shutil.which("bash")):
        if c and os.path.exists(c):
            try:
                if subprocess.run([c, "-c", "echo ok"], capture_output=True, text=True, timeout=20).stdout.strip() == "ok":
                    return c
            except Exception:
                pass
    return None


@pytest.mark.skipif(_bash() is None, reason="sem bash")
@pytest.mark.parametrize("saida,rc,esperado", [
    ('{"loggedIn": true, "authMethod": "claude.ai"}', 0, "sim"),
    ('{"loggedIn": false}', 0, "nao"),
    ('{"loggedIn": false}', 1, "nao"),
    ("Not logged in. Run claude login", 0, "nao"),
    ("Logged in as fulano@x.com", 0, "sim"),
    ("Logged in as fulano@x.com", 1, "desconhecido"),
    ("algo inesperado", 0, "desconhecido"),
    ("", 0, "desconhecido"),
    ("", 1, "desconhecido"),
])
def test_interpretar_login_mac(saida, rc, esperado):
    src = _read("scripts", "install-mac.sh")
    fn = re.search(r"^interpretar_login\(\) \{.*?^\}", src, re.S | re.M).group(0)
    out = subprocess.run([_bash(), "-c", fn + '\ninterpretar_login "$1" "$2"', "x", saida, str(rc)],
                         capture_output=True, text=True, check=True).stdout.strip()
    assert out == esperado


def test_scripts_nao_confiam_so_no_codigo_de_saida():
    mac, win = _read("scripts", "install-mac.sh"), _read("scripts", "install-windows.ps1")
    assert 'if st="$(com_limite 20 "$cl" auth status 2>&1)"; then' not in mac
    assert "interpretar_login" in mac and "Não foi possível verificar se o Claude Code está logado" in mac
    assert "$a.Code -eq 0) {" not in win.split("function Test-ClaudeCode")[1].split("function Install-Orbita")[0]
    assert "Get-LoginState" in win and "verificar se o Claude Code" in win.replace("\\u00e3", "ã")


def test_ps1_continua_ascii_e_valido():
    raw = open(os.path.join(ROOT, "scripts", "install-windows.ps1"), "rb").read()
    assert all(b < 128 for b in raw), "o .ps1 precisa ficar ASCII (acentos como \\uXXXX)"
    if os.name == "nt" and shutil.which("powershell"):
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "$null=[scriptblock]::Create((Get-Content scripts/install-windows.ps1 -Raw)); 'ok'"],
                           cwd=ROOT, capture_output=True, text=True)
        assert r.stdout.strip() == "ok", r.stderr


@pytest.mark.skipif(os.name != "nt" or not shutil.which("powershell"), reason="so no Windows")
@pytest.mark.parametrize("saida,code,esperado", [
    ('{"loggedIn": true}', 0, "sim"), ('{"loggedIn": false}', 0, "nao"),
    ("Not logged in", 0, "nao"), ("Logged in as a@b", 0, "sim"), ("Logged in as a@b", 1, "desconhecido"),
    ("???", 0, "desconhecido"), ("", -1, "desconhecido"),
])
def test_get_loginstate_windows(saida, code, esperado):
    src = _read("scripts", "install-windows.ps1")
    fn = re.search(r"^function Get-LoginState.*?^\}", src, re.S | re.M).group(0)
    ps = fn + "\nWrite-Output (Get-LoginState $env:T_OUT ([int]$env:T_CODE))"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                       env={**os.environ, "T_OUT": saida, "T_CODE": str(code)})
    assert r.stdout.strip() == esperado, r.stderr


# ── versao e frontend (conteudo) ─────────────────────────────────────────────

def test_versao_rc8():
    # a secao rc8 continua unica e completa (a versao atual avancou para rc9 no P39)
    cl = _read("CHANGELOG.md")
    assert len(re.findall(r"^## 0\.2\.0-rc8\s*$", cl, re.M)) == 1
    sec = cl.split("## 0.2.0-rc8")[1].split("## 0.2.0-rc9")[0]
    for k in ("Cmd+Q", "orbita_instance.json", "Linha de Produção", "Nomes longos", "Modelo", "safe-area-inset-top", "Modo claro", "verificar se o Claude Code"):
        assert k in sec, k


def test_front_linha_de_producao_so_no_menu_da_aba():
    bar = _read("frontend", "src", "components", "chat", "PipelineStatusBar.jsx")
    assert "Ativar Linha de Produção" not in bar and "onActivate" not in bar
    chat = _read("frontend", "src", "components", "screens", "ChatScreen.jsx")
    # P55 removeu o Modo Normal/Linha de Produção: o item do menu da aba também saiu.
    assert 'data-testid="more-pipeline"' not in chat and "Ativar Linha de Produção" not in chat
    assert "onActivate" not in chat


def test_front_safe_area_e_viewport():
    html = _read("frontend", "index.html")
    assert "viewport-fit=cover" in html and "apple-mobile-web-app-status-bar-style" in html
    css = _read("frontend", "src", "index.css")
    assert "env(safe-area-inset-top, 0px)" in css and "padding-top: var(--sat, 0px)" in css
    assert ".menu-overlay" in css.split("P38: overlays/sheets/modais respeitam as áreas seguras")[1][:400]


def test_front_modo_claro_sem_cores_escuras_fixas_nos_componentes():
    """Nenhum fundo escuro literal (fora de tokens) nos componentes: quebraria o tema claro."""
    pat = re.compile(r"(?<![-\w])background(?:-color)?\s*:\s*['\"]?(#[0-9a-fA-F]{6}|#[0-9a-fA-F]{3})\b")
    ruins = []
    base = os.path.join(ROOT, "frontend", "src", "components")
    for dp, _d, fs in os.walk(base):
        for f in fs:
            if not f.endswith(".jsx"):
                continue
            for i, line in enumerate(open(os.path.join(dp, f), encoding="utf-8"), 1):
                for m in pat.finditer(line):
                    h = m.group(1).lstrip("#")
                    h = "".join(c * 2 for c in h) if len(h) == 3 else h
                    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
                    if 0.299 * r + 0.587 * g + 0.114 * b < 60 and (r, g, b) != (0, 0, 0):
                        ruins.append(f"{f}:{i}:{m.group(1)}")
    assert not ruins, ruins
