# -*- coding: utf-8 -*-
"""Servidor LOCAL de atualizacao para o teste de ponta a ponta do botao "Atualizar" (P48).

Gera (uma vez) um par de chaves ed25519 de TESTE, escreve latest.json + latest.json.sig para o
instalador indicado e serve tudo em http://127.0.0.1:<porta>/ (com limite de velocidade opcional
para dar tempo de fotografar a barra de download).

Uso:
  python scripts/p48_update_server.py --dir C:\\orbita_test\\srv --installer Setup.exe \\
         --version 0.2.0-rc13-teste --port 8799 --kbps 4000
  (imprime a chave publica: ORBITA_UPDATE_TEST_PUBKEY=<hex>)

Quem usa: build "-teste" com ORBITA_UPDATE_TEST_BASE=http://127.0.0.1:<porta> e
ORBITA_UPDATE_TEST_PUBKEY=<hex>. Builds normais ignoram o canal de teste.
"""
import argparse
import base64
import hashlib
import http.server
import json
import os
import shutil
import threading
import time


def ensure_key(d):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    kf = os.path.join(d, "test_key.pem")
    if os.path.exists(kf):
        with open(kf, "rb") as f:
            priv = serialization.load_pem_private_key(f.read(), None)
    else:
        priv = Ed25519PrivateKey.generate()
        with open(kf, "wb") as f:
            f.write(priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))
    pub = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return priv, pub.hex()


def write_manifest(d, installer, version, base, channel="rc", notes="Build de teste local (P48)."):
    priv, pubhex = ensure_key(d)
    name = f"Orbita-Setup-{version}.exe"
    dest = os.path.join(d, name)
    if os.path.abspath(installer) != os.path.abspath(dest):
        shutil.copyfile(installer, dest)
    h = hashlib.sha256()
    with open(dest, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    manifest = {"channel": channel, "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "files": [{"arch": "x86_64", "name": name, "platform": "windows", "sha256": h.hexdigest(),
                           "size": os.path.getsize(dest), "url": f"{base}/{name}"}],
                "notes": notes, "version": version}
    data = json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True).encode("utf-8")
    with open(os.path.join(d, "latest.json"), "wb") as f:
        f.write(data)
    with open(os.path.join(d, "latest.json.sig"), "wb") as f:
        f.write(base64.b64encode(priv.sign(data)))
    return pubhex, manifest


def make_handler(directory, kbps):
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=directory, **kw)

        def log_message(self, fmt, *args):
            print(time.strftime("%H:%M:%S"), self.address_string(), fmt % args, flush=True)

        def copyfile(self, source, outputfile):
            chunk = 64 * 1024
            while True:
                buf = source.read(chunk)
                if not buf:
                    break
                outputfile.write(buf)
                if kbps:
                    time.sleep(len(buf) / (kbps * 1024.0))
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--installer", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--kbps", type=int, default=0, help="limite de velocidade (0 = sem limite)")
    a = ap.parse_args()
    os.makedirs(a.dir, exist_ok=True)
    base = f"http://127.0.0.1:{a.port}"
    pub, m = write_manifest(a.dir, a.installer, a.version, base)
    with open(os.path.join(a.dir, "pubkey.hex"), "w") as f:
        f.write(pub)
    print(f"ORBITA_UPDATE_TEST_BASE={base}\nORBITA_UPDATE_TEST_PUBKEY={pub}\nservindo {a.dir}", flush=True)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(a.dir, a.kbps))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        srv.shutdown()


if __name__ == "__main__":
    main()
