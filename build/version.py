# -*- coding: utf-8 -*-
"""Resolve a versao do build e grava cw/_version.py.

Ordem: variavel ORBITA_VERSION > tag git mais recente (git describe) > arquivo
VERSION. Um prefixo "v" e removido. Imprime a versao (uso: iscc /DAppVersion=...).
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resolve() -> str:
    v = os.environ.get("ORBITA_VERSION", "").strip()
    if not v:
        try:
            v = subprocess.run(["git", "describe", "--tags", "--abbrev=0"], cwd=ROOT,
                               capture_output=True, text=True, check=True).stdout.strip()
        except Exception:
            v = ""
    if not v:
        try:
            v = open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()
        except OSError:
            v = "0.0.0"
    return v.lstrip("v")


if __name__ == "__main__":
    ver = resolve()
    with open(os.path.join(ROOT, "cw", "_version.py"), "w", encoding="utf-8") as f:
        f.write(f'__version__ = "{ver}"\n')
    sys.stdout.write(ver)
