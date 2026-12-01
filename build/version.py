# -*- coding: utf-8 -*-
"""Resolve a versao do build e grava cw/_version.py.

Ordem: variavel ORBITA_VERSION (o CI a preenche com a tag v*) > arquivo VERSION. Um prefixo "v" e removido. Imprime a versao (uso: iscc /DAppVersion=...).
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resolve() -> str:
    v = os.environ.get("ORBITA_VERSION", "").strip()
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
