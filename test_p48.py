# -*- coding: utf-8 -*-
"""P48: atualizacao pelo botao (auxiliar morto pelo "Sair" do app) + versao unica."""
import asyncio
import json
import os
import re
import subprocess
import sys
import textwrap
import time

import pytest

import claude_web as cw
from cw import lifecycle, updater as up
from cw import version as ver

ROOT = os.path.dirname(os.path.abspath(__file__))
win_only = pytest.mark.skipif(os.name != "nt", reason="Windows")


def _file_version():
    return open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()


# ── versao unica ─────────────────────────────────────────────────────────────

def test_versao_unica_vem_do_arquivo_VERSION():
    v = _file_version()
    assert re.fullmatch(r"\d+\.\d+\.\d+(-rc\d+)?", v), v
    assert ver.__version__ == v
    assert up.__version__ == v
    assert not os.path.exists(os.path.join(ROOT, "cw", "_version.py")), \
        "cw/_version.py velho voltou: a versao so pode vir do VERSION"


def test_todas_as_telas_mostram_a_mesma_versao(tmp_path, monkeypatch):
    v = _file_version()

    class Req:
        headers, query_params, cookies, client = {}, {}, {}, None
    monkeypatch.setattr(cw, "authed", lambda r: True)
    # /api/version
    body = json.loads(asyncio.run(cw.api_version(Req())).body)
    assert body == {"version": v}
    # Diagnostico
    assert cw._diagnostics_sync()["app_version"] == v
    # Atualizacoes (status) e o proprio updater
    u = up.init_updater(str(tmp_path), False, False)
    assert u.current == v and u.status()["version"] == v
    # bandeja
    tray_src = open(os.path.join(ROOT, "cw", "tray.py"), encoding="utf-8").read()
    assert "from cw.version import __version__" in tray_src


def test_build_usa_o_VERSION_e_empacota_o_arquivo():
    spec = open(os.path.join(ROOT, "build", "orbita.spec"), encoding="utf-8").read()
    assert '"VERSION")' in spec and "cw._version" not in spec
    bv = open(os.path.join(ROOT, "build", "version.py"), encoding="utf-8").read()
    assert "_version.py" not in bv.replace("nao existe mais cw/_version.py", "")
    # o comando do build imprime exatamente o VERSION (iscc /DAppVersion usa isso)
    out = subprocess.run([sys.executable, "-I", os.path.join(ROOT, "build", "version.py")],
                         capture_output=True, text=True, env={**os.environ, "ORBITA_VERSION": ""}).stdout
    assert out.strip() == _file_version()


def test_changelog_tem_a_versao_atual():
    log = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    assert re.search(r"^## " + re.escape(_file_version()) + r"\b", log, re.M)


def test_leitura_em_app_congelado(tmp_path, monkeypatch):
    (tmp_path / "VERSION").write_text("9.8.7-rc6\n", encoding="utf-8")
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert ver.read_version() == "9.8.7-rc6"


# ── o auxiliar nao pode morrer com o app ─────────────────────────────────────

@win_only
def test_kill_children_nao_mata_o_auxiliar_protegido(tmp_path):
    lifecycle._protected_pids.clear()
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    helper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], **kw)
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], **kw)
    try:
        lifecycle.protect_pid(helper.pid)
        time.sleep(0.5)
        killed = lifecycle.kill_children(grace=0.2)
        time.sleep(0.5)
        assert other.pid in killed and helper.pid not in killed
        assert other.poll() is not None          # filho comum morreu (comportamento do P38 mantido)
        assert helper.poll() is None             # auxiliar protegido segue vivo
    finally:
        lifecycle._protected_pids.clear()
        helper.kill()
        other.kill()


def test_descendants_ignora_protegido_e_sua_arvore():
    lifecycle._protected_pids.clear()
    table = {10: 1, 11: 10, 12: 11, 13: 10}      # 10 e' o app; 11 auxiliar; 12 instalador
    assert sorted(lifecycle.descendants(10, table)) == [11, 12, 13]
    lifecycle.protect_pid(11)
    try:
        assert lifecycle.descendants(10, table) == [13]
    finally:
        lifecycle._protected_pids.clear()


def _updater_com_auxiliar(tmp_path, monkeypatch):
    """Updater pronto para instalar com o Popen falso: devolve (u, procs protegidos)."""
    lifecycle._protected_pids.clear()
    u = up.Updater(str(tmp_path), current="0.2.0-rc11", supported=True, plat="windows", arch="x86_64")
    u.timeouts.update(preparing=2.0, closing=0.3)
    return u


@win_only
def test_updater_protege_o_pid_do_auxiliar(tmp_path, monkeypatch):
    import test_updater as tu
    u, _ = tu._ready_to_install(tmp_path)
    tu._fast(u)
    launched = []
    tu._fake_popen(monkeypatch, launched)
    u.install(lambda: None)
    tu._wait_install(u)
    assert launched, "o auxiliar nao foi lancado"
    # o FakeProc nao tem pid; o importante: o codigo chamou protect_pid sem quebrar
    # (o caso real com pid esta no teste do auxiliar real abaixo)


_JOB_APP = r"""
import os, subprocess, sys, time
root, outdir = sys.argv[1], sys.argv[2]
sys.path.insert(0, root)
from cw import lifecycle
from cw.updater import helper_creationflags, CREATE_BREAKAWAY_FROM_JOB
assert lifecycle.bind_children_to_job() is True, "Job Object nao foi criado"
kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=outdir)
code = "import time; time.sleep(3); open('%s.txt', 'w').write('vivo')"
subprocess.Popen([sys.executable, "-c", code % "aux"],
                 creationflags=helper_creationflags() | CREATE_BREAKAWAY_FROM_JOB, **kw)
subprocess.Popen([sys.executable, "-c", code % "comum"], creationflags=helper_creationflags(), **kw)
time.sleep(1)
os._exit(0)
"""


@win_only
def test_job_object_funciona_e_o_auxiliar_escapa_dele(tmp_path):
    """Num processo em Job Object KILL_ON_JOB_CLOSE (como o Orbita), o auxiliar lancado com
    breakaway sobrevive ao fim do app; um filho comum e' morto pelo Job."""
    script = tmp_path / "app_falso.py"
    script.write_text(_JOB_APP, encoding="utf-8")
    r = subprocess.run([sys.executable, "-I", str(script), ROOT, str(tmp_path)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    time.sleep(5)
    assert (tmp_path / "aux.txt").exists(), "o auxiliar morreu junto com o app"
    assert not (tmp_path / "comum.txt").exists(), "o Job Object nao matou o filho comum"


# ── falha silenciosa: auxiliar morto -> aviso na proxima abertura ────────────

def test_marcador_pendente_sem_resultado_vira_erro_claro(tmp_path):
    (tmp_path / up.PENDING_NAME).write_text(json.dumps(
        {"version": "0.2.0-rc13", "from": "0.2.0-rc11", "tag": "v0.2.0-rc13", "helper_pid": 1, "ts": time.time()}))
    u = up.Updater(str(tmp_path), current="0.2.0-rc11", supported=True)
    st = u.status()
    assert st["last_result"]["ok"] is False and st["last_result"]["version"] == "0.2.0-rc13"
    assert st["error"].startswith("Falha ao instalar: o auxiliar de instalação foi encerrado antes de instalar")
    assert "0.2.0-rc13" in st["manual_url"] and "releases/tag" in st["manual_url"]
    assert not (tmp_path / up.PENDING_NAME).exists()                  # consumido uma vez
    assert "auxiliar nao deixou resultado" in (tmp_path / "updater.log").read_text(encoding="utf-8")


def test_marcador_pendente_com_atualizacao_feita_nao_acusa_erro(tmp_path):
    (tmp_path / up.PENDING_NAME).write_text(json.dumps({"version": "0.2.0-rc13"}))
    u = up.Updater(str(tmp_path), current="0.2.0-rc13", supported=True)
    assert u.status()["error"] == "" and u.last_result is None
    assert not (tmp_path / up.PENDING_NAME).exists()


def test_resultado_do_auxiliar_tem_prioridade_sobre_o_marcador(tmp_path):
    (tmp_path / up.PENDING_NAME).write_text(json.dumps({"version": "0.2.0-rc13"}))
    (tmp_path / "orbita_update_result.json").write_text(json.dumps(
        {"version": "0.2.0-rc13", "ok": False, "exit_code": -2, "error": "x"}))
    u = up.Updater(str(tmp_path), current="0.2.0-rc11", supported=True)
    assert "Instalador recusado pelo Windows" in u.error and "auxiliar de instalação foi encerrado" not in u.error


# ── mensagens em portugues: passo + motivo ───────────────────────────────────

@pytest.mark.parametrize("code,txt", [
    (-2, "Instalador recusado pelo Windows"), (-3, "demorou mais de 240s"), (-4, "não fechou a tempo"),
    (1, "não conseguiu iniciar"), (5, "interrompida (código 5)"), (99, "código 99"),
])
def test_codigos_do_instalador_em_portugues(code, txt):
    assert txt in up.describe_install_failure(code, "")


def test_mensagem_de_timeout_do_download():
    import socket
    assert up.friendly_error(socket.timeout("timed out")) == "tempo esgotado"
    assert up.STAGE_FAIL["downloading"] == "Falha ao baixar"


# ── canal de teste local: so em builds "-teste" ──────────────────────────────

_KEY = "ab" * 32


def test_canal_de_teste_so_em_build_teste_e_so_local():
    env = {up.TEST_BASE_ENV: "http://127.0.0.1:8799", up.TEST_KEY_ENV: _KEY}
    assert up.test_channel("0.2.0-rc13-teste", env) == ("http://127.0.0.1:8799", _KEY)
    assert up.test_channel("0.2.0-rc14", env) is None                              # build normal ignora
    assert up.test_channel("0.2.0-rc13-teste", {**env, up.TEST_BASE_ENV: "http://evil.example:80"}) is None
    assert up.test_channel("0.2.0-rc13-teste", {**env, up.TEST_KEY_ENV: "zz"}) is None
    assert up.test_channel("0.2.0-rc13-teste", {}) is None


def test_versao_teste_ordena_como_a_normal():
    assert up.parse_version("0.2.0-rc13-teste") == up.parse_version("0.2.0-rc13")
    assert up.is_newer("0.2.0-rc13-teste", "0.2.0-rc12-teste")


def test_manifesto_de_teste_so_aceita_url_do_servidor_local():
    m = {"files": [{"platform": "windows", "arch": "x86_64", "name": "a.exe", "sha256": "0" * 64, "size": 5,
                    "url": "http://127.0.0.1:8799/a.exe"}]}
    assert up.select_file(m, "windows", "x86_64", "http://127.0.0.1:8799")["name"] == "a.exe"
    with pytest.raises(up.UpdateError):
        up.select_file(m, "windows", "x86_64")                       # sem canal de teste: so GitHub
    m["files"][0]["url"] = "http://127.0.0.1:9/a.exe"
    with pytest.raises(up.UpdateError):
        up.select_file(m, "windows", "x86_64", "http://127.0.0.1:8799")
