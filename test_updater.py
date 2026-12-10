"""Atualizacao automatica (cw/updater.py + .github/scripts/build_manifest.py).

Rodar:  python -m pytest test_updater.py -q
Cobre: comparacao de versoes (com rc), assinatura valida/invalida/ausente, SHA256 e
tamanho errados recusados, arquivo por plataforma/arquitetura, canal Estavel ignora rc,
allowlist de URL, escolha do Release, fluxo de instalacao (com rede e Popen falsos),
scripts auxiliares e o gerador de manifesto (assinado por openssl, como no CI).
"""
import base64
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import urllib.error

import pytest
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from cw import updater as up

REPO = up.REPO


def _keypair():
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw).hex()
    return k, pub


def _sign(k, data: bytes) -> bytes:
    return base64.b64encode(k.sign(data))


def _file(name, plat, arch, payload=b"x" * 100, tag="v0.2.0-rc3"):
    return {"platform": plat, "arch": arch, "name": name,
            "url": f"https://github.com/{REPO}/releases/download/{tag}/{name}",
            "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def _manifest(version="0.2.0-rc3", files=None, channel=None):
    return {"schema": 1, "version": version,
            "channel": channel or ("rc" if "-rc" in version else "stable"),
            "date": "2026-01-01T00:00:00Z", "notes": "- novidade",
            "files": files if files is not None else [
                _file("Orbita-Setup-0.2.0-rc3.exe", "windows", "x86_64"),
                _file("Orbita-0.2.0-rc3-arm64.dmg", "macos", "arm64"),
                _file("Orbita-0.2.0-rc3-intel.dmg", "macos", "x86_64")]}


# ── versoes ──────────────────────────────────────────────────────────────────
def test_comparacao_de_versoes_com_rc():
    assert up.is_newer("0.2.0-rc3", "0.2.0-rc2")
    assert up.is_newer("0.2.0", "0.2.0-rc9")          # final > qualquer rc da mesma versao
    assert not up.is_newer("0.2.0-rc2", "0.2.0")      # nunca "atualiza" para tras
    assert not up.is_newer("0.2.0-rc2", "0.2.0-rc2")
    assert up.is_newer("0.10.0-rc1", "0.9.9")         # comparacao numerica, nao textual
    assert up.is_newer("v1.0.0", "0.99.99")           # aceita prefixo v
    assert up.is_newer("0.2.1-rc1", "0.2.0")


@pytest.mark.parametrize("bad", ["", "abc", "1.2", "1.2.3-beta", "1.2.3-rc", "1.2.3-rc1-dev", None])
def test_versao_invalida(bad):
    with pytest.raises(up.UpdateError):
        up.parse_version(bad)


# ── assinatura ───────────────────────────────────────────────────────────────
def test_assinatura_valida():
    k, pub = _keypair()
    data = json.dumps(_manifest()).encode()
    m = up.load_manifest(data, _sign(k, data), pub)
    assert m["version"] == "0.2.0-rc3"


def test_assinatura_invalida_outra_chave():
    k, _ = _keypair()
    _, other_pub = _keypair()
    data = json.dumps(_manifest()).encode()
    with pytest.raises(up.UpdateError, match="inválida"):
        up.load_manifest(data, _sign(k, data), other_pub)


def test_assinatura_invalida_manifesto_adulterado():
    k, pub = _keypair()
    data = json.dumps(_manifest()).encode()
    sig = _sign(k, data)
    adulterado = data.replace(b"rc3", b"rc9")
    with pytest.raises(up.UpdateError, match="inválida"):
        up.load_manifest(adulterado, sig, pub)


@pytest.mark.parametrize("sig", [None, b"", "  "])
def test_assinatura_ausente(sig):
    k, pub = _keypair()
    data = json.dumps(_manifest()).encode()
    with pytest.raises(up.UpdateError, match="sem assinatura|ilegível"):
        up.load_manifest(data, sig if sig is None or sig else sig, pub)


def test_assinatura_lixo_nao_base64():
    _, pub = _keypair()
    with pytest.raises(up.UpdateError, match="ilegível"):
        up.load_manifest(b"{}", b"%%%nao-e-base64%%%", pub)


def test_chave_publica_embutida_e_valida():
    assert len(bytes.fromhex(up.UPDATE_PUBLIC_KEY_HEX)) == 32


# ── arquivo por plataforma / arquitetura ─────────────────────────────────────
def test_arquivo_por_plataforma_e_arquitetura():
    m = _manifest()
    assert up.select_file(m, "windows", "x86_64")["name"].endswith(".exe")
    assert up.select_file(m, "macos", "arm64")["name"].endswith("arm64.dmg")
    assert up.select_file(m, "macos", "x86_64")["name"].endswith("intel.dmg")
    with pytest.raises(up.UpdateError, match="não há instalador"):
        up.select_file(m, "windows", "arm64")
    with pytest.raises(up.UpdateError):
        up.select_file(_manifest(files=[_file("Orbita-Setup-0.2.0-rc3.exe", "windows", "x86_64")]), "macos", "arm64")


def test_normaliza_plataforma_e_arquitetura():
    assert up.normalize_platform("win32") == "windows"
    assert up.normalize_platform("darwin") == "macos"
    assert up.normalize_arch("AMD64") == "x86_64"
    assert up.normalize_arch("arm64") == "arm64"
    assert up.normalize_arch("aarch64") == "arm64"


@pytest.mark.parametrize("url", [
    "http://github.com/mlutegar/orbita/releases/download/v1/a.exe",              # sem https
    "https://evil.com/mlutegar/orbita/releases/download/v1/a.exe",               # outro host
    "https://github.com/outro/orbita/releases/download/v1/a.exe",                # outro repo
    "https://github.com/mlutegar/orbita/releases/download/v1/../../x.exe",       # traversal
    "https://github.com/mlutegar/orbita/releases/download/v1/a.exe?x=1",
])
def test_url_fora_do_repositorio_recusada(url):
    f = _file("a.exe", "windows", "x86_64")
    f["url"] = url
    with pytest.raises(up.UpdateError, match="endereço"):
        up.select_file(_manifest(files=[f]), "windows", "x86_64")


@pytest.mark.parametrize("campo,valor", [("sha256", ""), ("sha256", "zz"), ("size", 0), ("size", "100"), ("name", "../a.exe")])
def test_campos_invalidos_no_manifesto(campo, valor):
    f = _file("a.exe", "windows", "x86_64")
    f[campo] = valor
    with pytest.raises(up.UpdateError):
        up.select_file(_manifest(files=[f]), "windows", "x86_64")


# ── canais ───────────────────────────────────────────────────────────────────
def test_canal_estavel_ignora_rc():
    rc = _manifest("0.3.0-rc1")
    assert up.evaluate(rc, "0.2.0", "stable") is False
    assert up.evaluate(rc, "0.2.0", "rc") is True
    final = _manifest("0.3.0")
    assert up.evaluate(final, "0.2.0", "stable") is True
    assert up.evaluate(final, "0.2.0", "rc") is True         # canal rc tambem recebe estavel
    assert up.evaluate(final, "0.3.0", "stable") is False    # mesma versao
    assert up.evaluate(final, "0.4.0-rc1", "stable") is False  # nunca desce


def test_manifesto_com_canal_incoerente():
    with pytest.raises(up.UpdateError, match="canal"):
        up.evaluate(_manifest("0.3.0-rc1", channel="stable"), "0.2.0", "rc") if False else \
            up.evaluate({"version": "0.3.0", "channel": "rc", "files": []}, "0.2.0", "rc")


def _rel(tag, prerelease=False, draft=False, com_manifesto=True):
    assets = [{"name": up.MANIFEST_NAME, "browser_download_url": f"https://github.com/{REPO}/releases/download/{tag}/latest.json"},
              {"name": up.SIG_NAME, "browser_download_url": f"https://github.com/{REPO}/releases/download/{tag}/latest.json.sig"}] \
        if com_manifesto else []
    return {"tag_name": tag, "prerelease": prerelease, "draft": draft, "assets": assets}


def test_pick_release_por_canal():
    rels = [_rel("v0.3.0-rc1", prerelease=True), _rel("v0.2.0"), _rel("v0.2.0-rc2", prerelease=True),
            _rel("v0.4.0", draft=True), _rel("v0.9.0", com_manifesto=False), _rel("nao-versao")]
    assert up.pick_release(rels, "stable")[0] == "0.2.0"
    assert up.pick_release(rels, "rc")[0] == "0.3.0-rc1"
    assert up.pick_release([_rel("v0.2.0-rc2", prerelease=True)], "stable") is None
    assert up.pick_release([], "rc") is None
    assert up.pick_release("lixo", "rc") is None


# ── download / SHA256 ────────────────────────────────────────────────────────
def test_verify_download(tmp_path):
    p = tmp_path / "a.exe"
    p.write_bytes(b"conteudo")
    sha = hashlib.sha256(b"conteudo").hexdigest()
    up.verify_download(str(p), 8, sha)
    with pytest.raises(up.UpdateError, match="SHA256"):
        up.verify_download(str(p), 8, "0" * 64)
    with pytest.raises(up.UpdateError, match="tamanho"):
        up.verify_download(str(p), 9, sha)


# ── fluxo completo com rede e Popen falsos ───────────────────────────────────
class FakeHttp:
    def __init__(self, k, releases, manifest, payload, tamper_payload=False, sig=True):
        self.k, self.releases, self.manifest = k, releases, manifest
        self.payload = payload + (b"!" if tamper_payload else b"")
        self.sig = sig
        self.downloads = 0
        self.hidden = []        # releases que existem mas a lista do GitHub nao mostra

    def tags_extra_or(self, rels):
        return self.hidden + rels

    def get(self, url, limit=0):
        if url == up.API_RELEASES:
            return json.dumps(self.releases).encode()
        if url == up.API_TAGS:
            return json.dumps([{"ref": "refs/tags/" + r["tag_name"]} for r in self.tags_extra_or(self.releases)]).encode()
        if url.startswith(up.API_TAG_RELEASE):
            tag = url[len(up.API_TAG_RELEASE):]
            for r in self.hidden + self.releases:
                if r["tag_name"] == tag:
                    return json.dumps(r).encode()
            raise urllib.error.HTTPError(url, 404, "nf", {}, None)
        data = json.dumps(self.manifest).encode()
        if url.endswith("latest.json"):
            return data
        return _sign(self.k, data) if self.sig else b""

    def download(self, url, dest, expected_size, progress=None):
        self.downloads += 1
        with open(dest, "wb") as f:
            f.write(self.payload)
        if progress:
            progress(len(self.payload), expected_size)


def _updater(tmp_path, k, pub, payload=b"PAYLOAD" * 50, plat="windows", arch="x86_64",
             current="0.2.0-rc2", **kw):
    f = _file("Orbita-Setup-0.2.0-rc3.exe", "windows", "x86_64", payload)
    man = _manifest(files=[f, _file("Orbita-0.2.0-rc3-arm64.dmg", "macos", "arm64", payload)])
    http = FakeHttp(k, [_rel("v0.2.0-rc3", prerelease=True)], man, payload, **kw)
    u = up.Updater(str(tmp_path), current, supported=True, plat=plat, arch=arch, http=http,
                   public_key_hex=pub, executable=str(tmp_path / "Orbita.exe"))
    return u, http


def test_check_encontra_atualizacao_no_canal_rc(tmp_path):
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub)
    u.set_settings(channel="rc")
    st = u.check()
    assert st["available"]["version"] == "0.2.0-rc3" and not st["error"]


def test_check_canal_estavel_nao_ve_rc(tmp_path):
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub)
    st = u.check()                                  # padrao = estavel
    assert st["settings"]["channel"] == "stable" and st["available"] is None and not st["error"]


def test_check_sem_assinatura_mostra_motivo(tmp_path):
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub, sig=False)
    u.set_settings(channel="rc")
    st = u.check()
    assert st["available"] is None and "assinatura" in st["error"]


def test_check_assinatura_de_outra_chave(tmp_path):
    k, _ = _keypair()
    _, pub_outra = _keypair()
    u, _ = _updater(tmp_path, k, pub_outra)
    u.set_settings(channel="rc")
    st = u.check()
    assert st["available"] is None and "inválida" in st["error"]


def test_check_versao_igual_ou_menor_nao_oferece(tmp_path):
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub, current="0.2.0-rc3")
    u.set_settings(channel="rc")
    assert u.check()["available"] is None


def test_check_manifesto_de_versao_diferente_do_release(tmp_path):
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub)
    http.releases = [_rel("v0.2.0-rc4", prerelease=True)]      # release diz rc4, manifesto diz rc3
    u.set_settings(channel="rc")
    assert "não confere" in u.check()["error"]


def test_release_ausente_da_lista_mas_com_tag_e_oferecido(tmp_path):
    """Causa da P43: a lista de releases do GitHub nao mostrava a rc10 (indice defasado)."""
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub)
    rc3 = http.releases[0]
    http.releases = [_rel("v0.2.0-rc2", prerelease=True)]       # a lista so conhece a rc2
    http.hidden = [rc3]                                          # rc3 existe (tag + release por tag)
    u.set_settings(channel="rc")
    st = u.check()
    assert st["error"] == "" and st["available"]["version"] == "0.2.0-rc3"


def test_tag_sem_release_publicado_nao_vira_erro(tmp_path):
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub, current="0.2.0-rc3")
    http.hidden = [_rel("v0.2.0-rc9", prerelease=True)]
    orig = http.get
    def get(url, limit=0):
        if url.startswith(up.API_TAG_RELEASE):
            raise urllib.error.HTTPError(url, 404, "nf", {}, None)
        return orig(url, limit)
    http.get = get
    u.set_settings(channel="rc")
    st = u.check()
    assert st["error"] == "" and st["check_result"]["kind"] == "latest"


def test_falha_ao_conferir_tags_mostra_erro_e_nao_latest(tmp_path):
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub, current="0.2.0-rc3")
    orig = http.get
    def get(url, limit=0):
        if url == up.API_TAGS:
            raise urllib.error.HTTPError(url, 500, "x", {}, None)
        return orig(url, limit)
    http.get = get
    u.set_settings(channel="rc")
    st = u.check()
    assert st["check_result"]["kind"] == "error" and "500" in st["error"]


def test_rc10_maior_que_rc9_numericamente():
    assert up.is_newer("0.2.0-rc10", "0.2.0-rc9") and not up.is_newer("0.2.0-rc9", "0.2.0-rc10")
    assert up.newest_tag([{"ref": "refs/tags/v0.2.0-rc9"}, {"ref": "refs/tags/v0.2.0-rc10"},
                          {"ref": "refs/tags/lixo"}], "rc")[1] == "0.2.0-rc10"
    assert up.newest_tag([{"ref": "refs/tags/v0.2.0-rc9"}], "stable") is None


def _wait_install(u, timeout=10):
    import time
    t0 = time.time()
    while u.state in up.BUSY_STATES and time.time() - t0 < timeout:
        time.sleep(0.02)


class FakeProc:
    def __init__(self, rc=None):
        self.rc, self.killed = rc, False

    def poll(self):
        return self.rc

    def kill(self):
        self.killed = True


def _fake_popen(monkeypatch, launched, ready=True, rc=None):
    """Popen falso; `ready` simula o auxiliar gravando o arquivo de confirmacao."""
    def fake(argv, **kw):
        launched.append((argv, kw))
        if ready:
            with open(argv[argv.index("-Ready") + 1], "w") as f:
                f.write("ok")
        return FakeProc(rc)
    monkeypatch.setattr(up.subprocess, "Popen", fake)


def _fast(u, **kw):
    u.timeouts.update({"downloading": 5, "verifying": 5, "preparing": 0.6, "closing": 0.4, **kw})


def _ready_to_install(tmp_path, **kw):
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub, **kw)
    u.set_settings(channel="rc")
    u.check()
    return u, http


def test_instalacao_ok_chama_script_e_encerra(tmp_path, monkeypatch):
    u, http = _ready_to_install(tmp_path)
    _fast(u, closing=0.2)
    launched, quit_calls = [], []
    _fake_popen(monkeypatch, launched)
    done = __import__("threading").Event()
    states = []
    u.install(lambda: (states.append(u.state), quit_calls.append(1), done.set()))
    assert done.wait(10)
    assert http.downloads == 1 and len(launched) == 1
    assert states == ["closing"]                       # "Fechando o Orbita" visivel antes de sair
    argv, kw = launched[0]
    assert argv[0] == "powershell" and "-File" in argv and str(os.getpid()) in argv
    assert kw["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert not any(k2.startswith("_PYI") for k2 in kw["env"])
    assert os.path.exists(argv[argv.index("-File") + 1])
    assert os.path.exists(argv[argv.index("-Installer") + 1])        # conferido e no lugar
    assert argv[argv.index("-Log") + 1] == str(tmp_path / "updater.log")
    assert not kw["creationflags"] & 0x8                             # nunca DETACHED_PROCESS (bug do 97%)


def test_flags_do_auxiliar_nao_usam_detached_process():
    fl = up.helper_creationflags()
    assert not fl & 0x00000008                  # DETACHED_PROCESS: o powershell sai sem rodar o script
    assert fl & 0x08000000 and fl & 0x00000200  # sem janela, grupo proprio


def test_etapas_aparecem_em_ordem_e_gravam_updater_log(tmp_path, monkeypatch):
    u, _ = _ready_to_install(tmp_path)
    _fast(u, closing=0.2)
    seen = []
    orig = u._set_state
    monkeypatch.setattr(u, "_set_state", lambda st, pr=None: (seen.append(st), orig(st, pr)))
    _fake_popen(monkeypatch, [])
    u.install(lambda: None)
    _wait_install(u)
    assert seen == ["verifying", "preparing", "closing"]
    for h in up.log.handlers:
        h.flush()
    txt = (tmp_path / "updater.log").read_text(encoding="utf-8")
    for trecho in ("instalacao pedida", "etapa Baixando ok", "etapa Verificando ok",
                   "auxiliar confirmou", "etapa -> Fechando o Órbita"):
        assert trecho in txt


def test_auxiliar_que_nao_inicia_nao_fecha_o_app(tmp_path, monkeypatch):
    u, _ = _ready_to_install(tmp_path)
    _fast(u)
    launched, quit_calls = [], []
    _fake_popen(monkeypatch, launched, ready=False)           # nunca grava o "ready"
    u.install(lambda: quit_calls.append(1))
    _wait_install(u)
    st = u.status()
    assert st["state"] == "error" and "Falha ao preparar a instalação" in st["error"] and "não iniciou" in st["error"]
    assert "releases/tag/v0.2.0-rc3" in st["manual_url"] and not quit_calls


def test_auxiliar_que_sai_na_hora_e_detectado(tmp_path, monkeypatch):
    u, _ = _ready_to_install(tmp_path)
    _fast(u)
    quit_calls = []
    _fake_popen(monkeypatch, [], ready=False, rc=0)           # o que o DETACHED_PROCESS causava
    u.install(lambda: quit_calls.append(1))
    _wait_install(u)
    assert u.state == "error" and "encerrou na hora" in u.error and not quit_calls


def test_timeout_do_download(tmp_path, monkeypatch):
    import time
    u, http = _ready_to_install(tmp_path)
    _fast(u, downloading=0.3)
    http.download = lambda url, dest, size, progress=None: time.sleep(3)
    quit_calls = []
    monkeypatch.setattr(up.subprocess, "Popen", lambda *a, **k: quit_calls.append("popen"))
    u.install(lambda: quit_calls.append(1))
    _wait_install(u)
    assert u.state == "error" and "Falha ao baixar" in u.error and "tempo esgotado" in u.error
    assert u.status()["manual_url"] and not quit_calls


def test_timeout_da_verificacao(tmp_path, monkeypatch):
    import time
    u, _ = _ready_to_install(tmp_path)
    _fast(u, verifying=0.3)
    monkeypatch.setattr(up, "verify_download", lambda *a: time.sleep(3))
    u.install(lambda: None)
    _wait_install(u)
    assert u.state == "error" and "Falha ao verificar" in u.error and "tempo esgotado" in u.error


def test_falha_de_rede_no_download_mostra_motivo(tmp_path, monkeypatch):
    import urllib.error
    u, http = _ready_to_install(tmp_path)
    _fast(u)

    def boom(*a, **k):
        raise urllib.error.URLError("sem rede")
    http.download = boom
    u.install(lambda: None)
    _wait_install(u)
    assert u.state == "error" and "Falha ao baixar" in u.error and "sem conexão" in u.error


def test_app_que_nao_fecha_cancela_a_instalacao(tmp_path, monkeypatch):
    u, _ = _ready_to_install(tmp_path)
    _fast(u, closing=0.3)
    _fake_popen(monkeypatch, [])
    u.install(lambda: None)                                  # quit_cb nao encerra nada
    _wait_install(u)
    assert u.state == "error" and "Falha ao fechar o Órbita" in u.error
    assert (tmp_path / "updates" / up.ABORT_NAME).exists()   # o auxiliar le isto e nao instala
    assert u.status()["manual_url"]


def test_instalacao_sha256_errado_recusada(tmp_path, monkeypatch):
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub, tamper_payload=True)
    u.set_settings(channel="rc")
    u.check()
    launched, quit_calls = [], []
    monkeypatch.setattr(up.subprocess, "Popen", lambda *a, **kw: launched.append(1))
    u.install(lambda: quit_calls.append(1))
    _wait_install(u)
    st = u.status()
    assert st["state"] == "error" and ("SHA256" in st["error"] or "tamanho" in st["error"])
    assert "releases/tag/v0.2.0-rc3" in st["manual_url"]           # link para baixar manualmente
    assert not launched and not quit_calls                          # nada instalado, app segue
    assert not any(n.endswith((".exe", ".part")) for n in os.listdir(tmp_path / "updates"))


def test_instalacao_sha256_errado_mesmo_tamanho(tmp_path, monkeypatch):
    k, pub = _keypair()
    payload = b"PAYLOAD" * 50
    u, http = _updater(tmp_path, k, pub, payload=payload)
    http.payload = b"X" * len(payload)                              # mesmo tamanho, conteudo diferente
    u.set_settings(channel="rc")
    u.check()
    launched = []
    monkeypatch.setattr(up.subprocess, "Popen", lambda *a, **kw: launched.append(1))
    u.install(lambda: launched.append("quit"))
    _wait_install(u)
    assert u.status()["state"] == "error" and "SHA256" in u.status()["error"] and not launched


def test_nao_instala_sem_suporte_ou_sem_versao(tmp_path):
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub)
    with pytest.raises(up.UpdateError, match="nenhuma"):
        u.install(lambda: None)
    fonte = up.Updater(str(tmp_path), "0.2.0-rc2-dev", supported=False)
    with pytest.raises(up.UpdateError, match="git"):
        fonte.install(lambda: None)
    st = fonte.check()
    assert st["supported"] is False and "git" in st["hint"] and st["available"] is None


def test_modo_fonte_e_servidor_sem_atualizador():
    assert up.updater_supported(True, "windows", False) is True
    assert up.updater_supported(False, "windows", False) is False     # modo fonte
    assert up.updater_supported(True, "macos", True) is False         # docker/kvm8
    assert up.updater_supported(True, "linux", False) is False


# ── preferencias, "1 vez por dia", resultado da atualizacao anterior ─────────
def test_preferencias_persistem_e_validam(tmp_path):
    u = up.Updater(str(tmp_path), supported=True)
    assert u.settings() == {"auto": True, "channel": "stable"}       # padroes
    u.set_settings(auto=False, channel="rc")
    u.set_settings(channel="qualquer")                               # ignorado
    u2 = up.Updater(str(tmp_path), supported=True)
    assert u2.settings() == {"auto": False, "channel": "rc"}


def test_verificacao_automatica_no_maximo_1_vez_por_dia(tmp_path):
    u = up.Updater(str(tmp_path), supported=True)
    assert u.due(now=1_000_000)
    u._settings["last_check"] = 1_000_000
    assert not u.due(now=1_000_000 + 3600)
    assert u.due(now=1_000_000 + up.CHECK_INTERVAL + 1)
    u.set_settings(auto=False)
    assert not u.due(now=1_000_000 + 10 * up.CHECK_INTERVAL)
    assert not up.Updater(str(tmp_path), supported=False).due(now=9e9)


def test_resultado_da_atualizacao_anterior(tmp_path):
    (tmp_path / "orbita_update_result.json").write_text(json.dumps({"version": "0.2.0-rc3", "ok": False, "exit_code": 5}))
    u = up.Updater(str(tmp_path), supported=True)
    st = u.status()
    assert st["last_result"] == {"version": "0.2.0-rc3", "ok": False,
                                "error": "a instalação foi interrompida (código 5)"}
    assert "Falha ao instalar: a instalação foi interrompida" in st["error"] and "não foi concluída" in st["error"] and "releases" in st["manual_url"]
    assert not (tmp_path / "orbita_update_result.json").exists()     # consumido uma vez


def test_nao_mexe_nos_dados_do_usuario(tmp_path):
    (tmp_path / "claude_web_config.json").write_text("{}")
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub)
    u.set_settings(channel="rc")
    u.check()
    assert (tmp_path / "claude_web_config.json").read_text() == "{}"


# ── scripts auxiliares ───────────────────────────────────────────────────────
def test_helper_windows_silencioso_por_usuario():
    argv, script, text = up.build_helper_command("windows", "W", "W\\i.exe", "C:\\o\\Orbita.exe", 42, "W\\r.json", "1.0.0")
    assert "/VERYSILENT" in text and "/NORESTART" in text
    assert "Start-Process -FilePath $Exe" in text                    # reabre
    assert "runas" not in text.lower() and "RunAs" not in text      # sem UAC
    assert argv[argv.index("-OldPid") + 1] == "42"
    for k in ("-Log", "-Ready", "-Abort", "-InstLog"):
        assert k in argv
    assert "DETACHED" not in text


def test_helper_mac_troca_o_app_onde_estiver():
    exe = "/Users/x/Applications/Orbita.app/Contents/MacOS/Orbita"
    argv, script, text = up.build_helper_command("macos", "/t", "/t/Orbita.dmg", exe, 7, "/t/r.json", "1.0.0")
    assert argv[argv.index("/t/Orbita.dmg") + 1] == "/Users/x/Applications/Orbita.app"
    for trecho in ("hdiutil attach", "ditto", "hdiutil detach", 'open "$APP"', 'mv "$OLD" "$APP"'):
        assert trecho in text
    assert up.mac_app_bundle("/usr/bin/python3") is None
    with pytest.raises(up.UpdateError):
        up.build_helper_command("macos", "/t", "/t/a.dmg", "/usr/bin/python3", 1, "/t/r", "1.0.0")


@pytest.mark.skipif(not shutil.which("bash"), reason="sem bash")
def test_helper_mac_sintaxe_bash(tmp_path):
    p = tmp_path / "a.sh"
    p.write_text(up.MAC_SCRIPT, newline="\n")
    assert subprocess.run([shutil.which("bash"), "-n", str(p)], capture_output=True).returncode == 0


@pytest.mark.skipif(not shutil.which("powershell"), reason="sem PowerShell")
def test_helper_windows_sintaxe_powershell(tmp_path):
    p = tmp_path / "a.ps1"
    p.write_text(up.WIN_SCRIPT, encoding="utf-8")
    cmd = ("$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
           f"'{p}',[ref]$null,[ref]$e);if($e.Count){{$e;exit 1}}")
    assert subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True).returncode == 0


# ── gerador de manifesto + assinatura openssl (igual ao CI) ──────────────────
def _load_build_manifest():
    spec = importlib.util.spec_from_file_location("build_manifest", os.path.join(".github", "scripts", "build_manifest.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_manifest(tmp_path):
    bm = _load_build_manifest()
    (tmp_path / "Orbita-Setup-0.2.0-rc2.exe").write_bytes(b"exe")
    (tmp_path / "Orbita-0.2.0-rc2-arm64.dmg").write_bytes(b"dmg1")
    (tmp_path / "Orbita-0.2.0-rc2-intel.dmg").write_bytes(b"dmg22")
    (tmp_path / "latest.json").write_text("ignorado")
    cl = tmp_path / "CHANGELOG.md"
    cl.write_text("# Changelog\n\n## 0.2.0-rc2\n\n- Nova janela\n\n## 0.2.0-rc1\n\n- antigo\n", encoding="utf-8")
    m = bm.build("v0.2.0-rc2", REPO, str(tmp_path), str(cl))
    assert m["version"] == "0.2.0-rc2" and m["channel"] == "rc" and m["notes"] == "- Nova janela"
    por = {(f["platform"], f["arch"]): f for f in m["files"]}
    assert set(por) == {("windows", "x86_64"), ("macos", "arm64"), ("macos", "x86_64")}
    assert por[("windows", "x86_64")]["sha256"] == hashlib.sha256(b"exe").hexdigest()
    assert por[("macos", "x86_64")]["size"] == 5
    assert por[("macos", "arm64")]["url"] == f"https://github.com/{REPO}/releases/download/v0.2.0-rc2/Orbita-0.2.0-rc2-arm64.dmg"
    assert bm.build("v0.2.0-rc2", REPO, str(tmp_path), str(cl))["files"]
    # e o app aceita o que o gerador produz (URLs/campos passam na validacao)
    for plat, arch in por:
        up.select_file(m, plat, arch)


@pytest.mark.skipif(not shutil.which("openssl"), reason="sem openssl")
def test_assinatura_openssl_do_ci_e_aceita_pelo_app(tmp_path):
    k = Ed25519PrivateKey.generate()
    pem = tmp_path / "k.pem"
    pem.write_bytes(k.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()).rstrip())  # sem \n final, como o printf do CI
    pub = k.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw).hex()
    data = json.dumps(_manifest(), sort_keys=True).encode()
    (tmp_path / "latest.json").write_bytes(data)
    sig = tmp_path / "sig"
    r = subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", str(pem), "-rawin",
                        "-in", str(tmp_path / "latest.json"), "-out", str(sig)], capture_output=True)
    assert r.returncode == 0, r.stderr
    b64 = subprocess.run(["openssl", "base64", "-A", "-in", str(sig)], capture_output=True, check=True).stdout
    assert up.load_manifest(data, b64, pub)["version"] == "0.2.0-rc3"


# ── endpoints ────────────────────────────────────────────────────────────────
def test_endpoints_status_busy_e_local(tmp_path, monkeypatch):
    from starlette.testclient import TestClient
    import claude_web as cw
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub)
    u.set_settings(channel="rc")
    u.check()
    monkeypatch.setattr(up, "_updater", u)
    monkeypatch.setitem(cw.S.busy, "aba-1", True)

    def client(host):
        async def app(scope, receive, send):
            if scope["type"] in ("http", "websocket"):
                scope = {**scope, "client": (host, 50000)}
            await cw.app(scope, receive, send)
        cl = TestClient(app, base_url="http://testserver")
        cl.cookies.set("sid", cw.TOKEN)
        return cl

    cw._RU = None
    cw._ru_coordinator().started = 0          # P3.4: logo após subir o estado das execuções é "desconhecido"; aqui já subiu
    c = client("127.0.0.1")
    st = c.get("/api/update/status").json()
    assert st["supported"] and st["busy_tabs"] == 1 and st["local"] is True
    assert st["available"]["version"] == "0.2.0-rc3"
    r = c.post("/api/update/install", json={})
    assert r.status_code == 409 and r.json()["busy"] == 1           # pede confirmacao
    assert u.state == "idle"
    r = c.post("/api/update/settings", json={"auto": False, "channel": "stable"})
    assert r.json()["settings"] == {"auto": False, "channel": "stable"}
    remoto = client("100.64.0.9")                                   # celular/Tailscale
    assert remoto.get("/api/update/status").json()["local"] is False
    assert remoto.post("/api/update/install", json={"force": True}).status_code == 403
    assert remoto.post("/api/update/check", json={}).status_code == 403
    monkeypatch.delitem(cw.S.busy, "aba-1")


# ── "Buscar atualizacoes" sempre responde ────────────────────────────────────
def test_busca_sempre_devolve_resultado(tmp_path):
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub, current="0.2.0-rc3")
    u.set_settings(channel="rc")
    cr = u.check(manual=True)["check_result"]
    assert cr["kind"] == "latest" and "mais recente (0.2.0-rc3)" in cr["message"]
    u2, _ = _updater(tmp_path / "b", k, pub)
    u2.set_settings(channel="rc")
    cr = u2.check(manual=True)["check_result"]
    assert cr["kind"] == "available" and cr["message"] == "Nova versão 0.2.0-rc3 disponível."


def test_busca_com_erro_devolve_motivo_e_notifica(tmp_path):
    import urllib.error
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub)
    u.set_settings(channel="rc")

    def sem_internet(*a, **kw):
        raise urllib.error.URLError("sem rede")
    http.get = sem_internet
    avisos = []
    u.notifier = lambda t, m: avisos.append((t, m))
    st = u.check(manual=True)
    assert st["check_result"]["kind"] == "error" and "sem conexão" in st["check_result"]["message"]
    assert avisos and "sem conexão" in avisos[0][1]
    http.get = lambda *a, **kw: b"nao e json"
    st = u.check(manual=True)
    assert st["check_result"]["kind"] == "error" and avisos[-1][0] == "Órbita"


def test_busca_manual_notifica_mesmo_versao_dispensada(tmp_path):
    u, _ = _ready_to_install(tmp_path)
    avisos = []
    u.notifier = lambda t, m: avisos.append((t, m))
    u.dismiss()
    u.check(manual=True)
    assert avisos and "0.2.0-rc3" in avisos[-1][0]
    n = len(avisos)
    u.check()                                          # automatica + dispensada: silencio
    assert len(avisos) == n


# ── auxiliar do Windows de verdade (PowerShell real + "instalador" falso) ────
win_only = pytest.mark.skipif(sys.platform != "win32" or not shutil.which("powershell"),
                              reason="so Windows com PowerShell")


def _run_helper(tmp_path, installer_exit, abort=False, old_pid=None):
    import time
    work = tmp_path / "updates"
    work.mkdir(exist_ok=True)
    marker = tmp_path / "reaberto.txt"
    inst = work / "Orbita-Setup-9.9.9.cmd"
    inst.write_text(f"@echo off\r\necho instalou> \"{tmp_path}\\instalou.txt\"\r\nexit /b {installer_exit}\r\n")
    exe = tmp_path / "Orbita.cmd"
    exe.write_text(f"@echo off\r\necho aberto> \"{marker}\"\r\n")
    result = tmp_path / "orbita_update_result.json"
    if abort:
        (work / up.ABORT_NAME).write_text("x")
    argv, script, text = up.build_helper_command(
        "windows", str(work), str(inst), str(exe), old_pid or 99999999, str(result), "9.9.9",
        str(tmp_path / "updater.log"))
    with open(script, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    subprocess.run(argv, creationflags=up.helper_creationflags(), timeout=120, capture_output=True)
    t0 = time.time()
    while not marker.exists() and time.time() - t0 < 15:     # Start-Process do app e' assincrono
        time.sleep(0.1)
    return work, result, marker


@win_only
def test_auxiliar_real_instala_e_reabre(tmp_path):
    work, result, marker = _run_helper(tmp_path, 0)
    r = json.loads(result.read_text(encoding="utf-8"))
    assert r["ok"] is True and r["version"] == "9.9.9" and r["exit_code"] == 0
    assert (tmp_path / "instalou.txt").exists() and marker.exists()
    assert (work / up.READY_NAME).exists()                    # confirmou que estava vivo
    assert not (work / "Orbita-Setup-9.9.9.cmd").exists()     # instalador apagado
    log = (tmp_path / "updater.log").read_text(encoding="utf-8")
    assert "auxiliar iniciado" in log and "terminou com codigo 0" in log


@win_only
def test_auxiliar_real_falha_do_instalador_reabre_a_versao_antiga(tmp_path):
    work, result, marker = _run_helper(tmp_path, 5)
    r = json.loads(result.read_text(encoding="utf-8"))
    assert r["ok"] is False and r["exit_code"] == 5 and "codigo 5" in r["error"]
    assert marker.exists()                                    # reabriu o app antigo mesmo assim
    assert "FALHA" in (tmp_path / "updater.log").read_text(encoding="utf-8")
    # na proxima abertura o app mostra o motivo
    u = up.Updater(str(tmp_path), supported=True)
    assert u.last_result["ok"] is False and "código 5" in u.error and u.manual_url


@win_only
def test_auxiliar_real_abort_nao_instala(tmp_path):
    work, result, marker = _run_helper(tmp_path, 0, abort=True)
    r = json.loads(result.read_text(encoding="utf-8"))
    assert r["ok"] is False and "nao fechou" in r["error"]
    assert not (tmp_path / "instalou.txt").exists() and marker.exists()


@win_only
def test_auxiliar_real_espera_o_app_sair(tmp_path):
    import time
    sleeper = subprocess.Popen(["powershell", "-NoProfile", "-Command", "Start-Sleep 4"])
    t0 = time.time()
    _run_helper(tmp_path, 0, old_pid=sleeper.pid)
    assert time.time() - t0 >= 3                              # so instalou depois do PID sair
    assert (tmp_path / "instalou.txt").exists()
