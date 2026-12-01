"""P37 - scripts de instalacao e notas do Release (checagens que nao dependem de Mac/Windows)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.abspath(__file__))


def _read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def _notas(tag, com_mac="true", com_scripts="true", tmp_path=None):
    out = os.path.join(tempfile.mkdtemp(prefix="p37-"), "notes.md")
    subprocess.run([sys.executable, ".github/scripts/build_release_notes.py", tag, "mlutegar/orbita",
                    com_mac, out, com_scripts], cwd=ROOT, check=True, capture_output=True)
    return open(out, encoding="utf-8").read()


def test_versao_consolidada_rc7():
    # a secao rc7 continua unica e completa (a versao atual avancou para rc8 no P38)
    cl = _read("CHANGELOG.md")
    assert len(re.findall(r"^## 0\.2\.0-rc7\s*$", cl, re.M)) == 1
    sec = cl.split("## 0.2.0-rc7")[1].split("## 0.2.0-rc8")[0]
    assert "install-mac.sh" in sec and "Instalação no Mac, passo a passo" in sec and "Header da aba" in sec


def test_notas_rc_ordem_e_urls():
    n = _notas("v0.2.0-rc7")
    i1 = n.index("#### 1. Instalar com o Claude Code")
    i2 = n.index("#### 2. Comando de uma linha")
    i3 = n.index("#### 3. Instalação manual")
    assert i1 < i2 < i3
    base = "https://github.com/mlutegar/orbita/releases/download/v0.2.0-rc7"
    assert f"{base}/install-mac.sh | bash" in n and f"irm {base}/install-windows.ps1 | iex" in n
    assert "abra o Terminal" in n and "rode `claude`" in n
    assert "~/Library/Application Support/Orbita/claude_web.log" in n and r"%APPDATA%\Orbita\claude_web.log" in n
    assert "Abrir Mesmo Assim" in n[i3:]
    assert "{{" not in n


def test_notas_sem_scripts_omite_secoes():
    n = _notas("v0.2.0-rc7", com_scripts="false")
    assert "Instalar com o Claude Code" not in n and "Comando de uma linha" not in n
    assert "Instalação manual" in n


def test_windows_script_so_ascii_e_sem_pino():
    b = open(os.path.join(ROOT, "scripts", "install-windows.ps1"), "rb").read()
    assert all(c < 128 for c in b), "install-windows.ps1 tem byte nao-ASCII"
    t = b.decode("ascii")
    assert "$script:PINNED_TAG = ''" in t
    assert "ca70cd4b83e231c7582e487e4ed26dfc43007cbb718bf33cead38b7c741e67c8" in t


def test_chave_publica_igual_a_do_app():
    from cw.updater import UPDATE_PUBLIC_KEY_HEX
    assert UPDATE_PUBLIC_KEY_HEX in _read("scripts", "install-mac.sh")
    assert UPDATE_PUBLIC_KEY_HEX in _read("scripts", "install-windows.ps1")
    assert re.search(r'^PINNED_TAG=""', _read("scripts", "install-mac.sh"), re.M)


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("bash"), reason="bash real so no Mac/Linux (CI cobre)")
def test_mac_script_sintaxe_e_sem_sudo():
    subprocess.run(["bash", "-n", os.path.join(ROOT, "scripts", "install-mac.sh")], check=True)
    codigo = "\n".join(l for l in _read("scripts", "install-mac.sh").splitlines() if not l.lstrip().startswith("#"))
    assert not re.search(r"\bsudo\b", codigo)
