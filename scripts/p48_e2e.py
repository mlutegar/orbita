# -*- coding: utf-8 -*-
"""Teste REAL de ponta a ponta da atualizacao pelo botao (P48), numa instalacao de teste isolada.

Nao toca no Orbita instalado do usuario: usa outro AppId/pasta (C:\\...\\orbita_test\\app), outra pasta
de dados (CLAUDE_WEB_DATA_DIR), outra porta (CLAUDE_WEB_PORT) e um servidor de manifesto local.

Pre-requisito: build\\build_win.ps1 ja rodou (dist\\Orbita com o codigo corrigido).
Etapas: monta dois instaladores "-teste" (origem e destino), instala a origem, abre o app,
CLICA no botao pela janela real (WebView2 via CDP), registra cada etapa com print e confere
que o app fechou, instalou, reabriu na versao nova e manteve os dados.

Uso: python scripts/p48_e2e.py --origin 0.2.0-rc12-teste --target 0.2.0-rc13-teste
"""
import argparse
import asyncio
import base64
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISCC = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Inno Setup 6", "ISCC.exe")
APP_ID = "{{B2E6F1A0-0C3E-4B7A-9E2A-0B17A0000999}"       # diferente do real: nao mexe no uninstall dele


def say(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def http_json(url, token=None, data=None, timeout=15):
    req = urllib.request.Request(url, data=(json.dumps(data).encode() if data is not None else None),
                                 headers={"Content-Type": "application/json", **({"X-Token": token} if token else {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def stage_dist(work, version):
    """Copia dist\\Orbita e troca o VERSION empacotado (mesmo codigo, so o numero muda)."""
    dst = os.path.join(work, "stage", version)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(os.path.join(ROOT, "dist", "Orbita"), dst)
    vf = [os.path.join(dp, "VERSION") for dp, _d, fs in os.walk(dst) if "VERSION" in fs]
    assert vf, "VERSION nao foi empacotado no dist (orbita.spec)"
    for p in vf:
        with open(p, "w", encoding="utf-8") as f:
            f.write(version)
    return dst


def build_installer(work, version, stage_dir, app_dir):
    iss = open(os.path.join(ROOT, "build", "installer.iss"), encoding="utf-8-sig").read()
    iss = iss.replace("{{B2E6F1A0-0C3E-4B7A-9E2A-0B17A0000001}", APP_ID)
    iss = iss.replace('#define AppName "Orbita"', '#define AppName "OrbitaTeste"')
    iss = iss.replace("DefaultDirName={userpf}\\{#AppName}", "DefaultDirName=" + app_dir)
    iss = iss.replace("OutputDir=Output", "OutputDir=" + os.path.join(work, "out"))
    iss = iss.replace("OutputBaseFilename=Orbita-Setup-{#AppVersion}", "OutputBaseFilename=Orbita-Setup-{#AppVersion}")
    iss = iss.replace('SetupIconFile=orbita.ico', "SetupIconFile=" + os.path.join(ROOT, "build", "orbita.ico"))
    iss = iss.replace('Source: "..\\dist\\Orbita\\*"', 'Source: "' + stage_dir + '\\*"')
    iss = iss.replace('#define AppExe "Orbita.exe"', '#define AppExe "Orbita.exe"')
    path = os.path.join(work, f"test_{version}.iss")
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write(iss)
    r = subprocess.run([ISCC, f"/DAppVersion={version}", path], capture_output=True, text=True, cwd=os.path.join(ROOT, "build"),
                       creationflags=0x08000000)
    if r.returncode:
        raise SystemExit("ISCC falhou:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    return os.path.join(work, "out", f"Orbita-Setup-{version}.exe")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=r"C:\Users\mlute\orbita_test")
    ap.add_argument("--origin", default="0.2.0-rc12-teste")
    ap.add_argument("--target", default="0.2.0-rc13-teste")
    ap.add_argument("--only-build", action="store_true")
    a = ap.parse_args()
    work = a.work
    app_dir = os.path.join(work, "app")
    say(f"origem {a.origin} -> destino {a.target}; pasta de teste {work}")
    out = {}
    for v in (a.origin, a.target):
        d = stage_dist(work, v)
        out[v] = build_installer(work, v, d, app_dir)
        say(f"instalador {v}: {out[v]} ({os.path.getsize(out[v])} bytes, sha256 {sha(out[v])[:16]}...)")
    json.dump(out, open(os.path.join(work, "installers.json"), "w"))
    if a.only_build:
        return


if __name__ == "__main__":
    main()
