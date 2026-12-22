"""Varredura de segredos do pacote (build/scan_secrets.py).

Rodar:  python -m pytest test_scan_secrets.py -q
Garante que o padrao de chave privada acusa chave PEM de verdade (cabecalho +
corpo base64 + END) e NAO acusa a constante so-cabecalho que bibliotecas como a
cryptography trazem. Sem allowlist por arquivo/biblioteca.
"""
import base64
import importlib.util
import os

import pytest

_spec = importlib.util.spec_from_file_location(
    "scan_secrets", os.path.join(os.path.dirname(__file__), "build", "scan_secrets.py"))
scan = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scan)


@pytest.fixture(autouse=True)
def isolado(tmp_path, monkeypatch):
    """Sem .env/token/config reais da maquina: cada teste monta o seu."""
    root = tmp_path / "raiz"
    root.mkdir()
    monkeypatch.setattr(scan, "ROOT", str(root))
    monkeypatch.setenv("APPDATA", str(tmp_path / "sem-appdata"))
    return root


def _pacote(tmp_path, nome, conteudo: bytes):
    d = tmp_path / "pacote"
    d.mkdir(exist_ok=True)
    (d / nome).write_bytes(conteudo)
    return str(d)


def _varre(pasta, capsys):
    rc = scan.main(["scan_secrets.py", pasta])
    return rc, capsys.readouterr().out


def _corpo(n_linhas=3, larg=64):
    # base64 falso (bytes aleatorios fixos): so o formato importa, nao e' chave real
    raw = bytes((i * 37 + 11) % 256 for i in range(n_linhas * 48))
    b64 = base64.b64encode(raw).decode()
    return "\n".join(b64[i:i + larg] for i in range(0, len(b64), larg))


# a. so o cabecalho (como na cryptography) nao e' acusado ----------------------
def test_constante_so_cabecalho_nao_e_acusada(tmp_path, capsys):
    src = (b'_START = b"-----BEGIN OPENSSH PRIVATE KEY-----"\n'
           b'_END = b"-----END OPENSSH PRIVATE KEY-----"\n'
           b'_RSA = b"-----BEGIN RSA PRIVATE KEY-----"\n')
    rc, out = _varre(_pacote(tmp_path, "ssh.py", src), capsys)
    assert rc == 0, out


def test_cabecalho_da_cryptography_real_nao_e_acusado(tmp_path, capsys):
    """O modulo real que reprovou o build do rc2, compilado como no PYZ."""
    ssh = pytest.importorskip("cryptography.hazmat.primitives.serialization.ssh")
    with open(ssh.__file__, "rb") as f:
        codigo = compile(f.read(), "ssh.py", "exec")
    blob = b"\n".join(scan.code_strings(codigo))
    assert b"PRIVATE KEY-----" in blob            # a constante esta mesmo la
    rc, out = _varre(_pacote(tmp_path, "ssh_consts.bin", blob), capsys)
    assert rc == 0, out


# b. chave OpenSSH falsa completa e' acusada -----------------------------------
def test_chave_openssh_completa_e_acusada(tmp_path, capsys):
    chave = ("-----BEGIN OPENSSH PRIVATE KEY-----\n" + _corpo(4, 70) +
             "\n-----END OPENSSH PRIVATE KEY-----\n").encode()
    rc, out = _varre(_pacote(tmp_path, "id_falso.txt", chave), capsys)
    assert rc == 1 and "padrao private-key" in out, out


def test_chave_dentro_de_string_de_codigo_e_acusada(tmp_path, capsys):
    """Como aparece no PYZ: constante str com \\n reais, vinda de code_strings."""
    chave = ("-----BEGIN OPENSSH PRIVATE KEY-----\n" + _corpo(2, 70) +
             "\n-----END OPENSSH PRIVATE KEY-----")
    codigo = compile(f"KEY = {chave!r}\n", "m.py", "exec")
    blob = b"\n".join(scan.code_strings(codigo))
    rc, out = _varre(_pacote(tmp_path, "m.bin", blob), capsys)
    assert rc == 1 and "private-key" in out, out


def test_chave_com_barra_n_literal_e_acusada(tmp_path, capsys):
    chave = ("-----BEGIN PRIVATE KEY-----\\n" + _corpo(1, 64).replace("\n", "\\n") +
             "\\n-----END PRIVATE KEY-----").encode()
    rc, out = _varre(_pacote(tmp_path, "json.txt", chave), capsys)
    assert rc == 1 and "private-key" in out, out


# c. RSA/EC em PEM e valores reais do .env -------------------------------------
@pytest.mark.parametrize("tipo", ["RSA ", "EC ", "DSA ", ""])
def test_chaves_pem_falsas_sao_acusadas(tmp_path, capsys, tipo):
    chave = (f"-----BEGIN {tipo}PRIVATE KEY-----\n" + _corpo(3, 64) +
             f"\n-----END {tipo}PRIVATE KEY-----\n").encode()
    rc, out = _varre(_pacote(tmp_path, "k.pem.txt", chave), capsys)
    assert rc == 1 and "private-key" in out, (tipo, out)


def test_chave_ec_real_gerada_e_acusada(tmp_path, capsys):
    ec = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ec")
    ser = pytest.importorskip("cryptography.hazmat.primitives.serialization")
    k = ec.generate_private_key(ec.SECP256R1())
    pem = k.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption())
    rc, out = _varre(_pacote(tmp_path, "gerada.txt", pem), capsys)
    assert rc == 1 and "private-key" in out, out


def test_begin_sem_end_correspondente_nao_e_chave(tmp_path, capsys):
    texto = ("-----BEGIN RSA PRIVATE KEY-----\n" + _corpo(2, 64) +
             "\n-----END EC PRIVATE KEY-----\n").encode()
    rc, _ = _varre(_pacote(tmp_path, "x.txt", texto), capsys)
    assert rc == 0


def test_valor_real_do_env_continua_acusado(tmp_path, capsys, isolado):
    (isolado / ".env").write_text("MINHA_CHAVE=valor-super-secreto-123\n", encoding="utf-8")
    rc, out = _varre(_pacote(tmp_path, "cfg.txt", b"x=valor-super-secreto-123;"), capsys)
    assert rc == 1 and "VALOR REAL de .env:MINHA_CHAVE" in out, out
    assert "valor-super-secreto-123" not in out          # nunca imprime o segredo


def test_pacote_limpo_passa(tmp_path, capsys):
    rc, out = _varre(_pacote(tmp_path, "ok.txt", b"nada de segredo aqui"), capsys)
    assert rc == 0 and "OK" in out


def test_padroes_antigos_mantidos(tmp_path, capsys):
    for nome, dado in [("a", b"sk-ant-" + b"A" * 30), ("g", b"ghp_" + b"B" * 36),
                       ("aws", b"AKIA" + b"C" * 16)]:
        rc, out = _varre(_pacote(tmp_path, nome, dado), capsys)
        assert rc == 1, nome
        (tmp_path / "pacote" / nome).unlink()


# rc32: o bundle publico de CAs do certifi (dependencia do edge-tts) e' liberado; outro .pem, ou chave dentro dele, continua acusado
def test_certifi_cacert_liberado_mas_outro_pem_nao(tmp_path, capsys):
    d = tmp_path / "pacote"
    (d / "certifi").mkdir(parents=True)
    (d / "certifi" / "cacert.pem").write_bytes(b"-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n")
    assert _varre(str(d), capsys)[0] == 0
    (d / "outro").mkdir()
    (d / "outro" / "cacert.pem").write_bytes(b"x")
    rc, out = _varre(str(d), capsys)
    assert rc == 1 and "nome de arquivo proibido" in out
    (d / "outro" / "cacert.pem").unlink()
    chave = ("-----BEGIN PRIVATE KEY-----\n" + _corpo(3, 64) + "\n-----END PRIVATE KEY-----\n").encode()
    (d / "certifi" / "cacert.pem").write_bytes(chave)
    rc, out = _varre(str(d), capsys)
    assert rc == 1 and "private-key" in out
