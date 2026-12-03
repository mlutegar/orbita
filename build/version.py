# -*- coding: utf-8 -*-
"""Resolve a versao do build a partir do arquivo VERSION (fonte unica, P48).

Ordem: variavel ORBITA_VERSION (o CI a preenche com a tag v*) > arquivo VERSION. Um prefixo "v" e removido.
Se a variavel manda uma versao diferente, o VERSION e reescrito com ela ANTES do PyInstaller empacota-lo,
entao o app instalado, o instalador (iscc /DAppVersion=...) e o updater leem o mesmo numero.
Imprime a versao (uso: iscc /DAppVersion=...).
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
    vfile = os.path.join(ROOT, "VERSION")
    try:
        cur = open(vfile, encoding="utf-8").read().strip()
    except OSError:
        cur = ""
    if cur != ver:      # CI: a tag manda; o VERSION e o que o PyInstaller empacota
        with open(vfile, "w", encoding="utf-8", newline=chr(10)) as f:
            f.write(ver + chr(10))
    sys.stdout.write(ver)
