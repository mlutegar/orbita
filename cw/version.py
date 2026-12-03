# -*- coding: utf-8 -*-
"""Versao do Orbita: UMA fonte so, o arquivo VERSION (raiz do projeto).

Em modo fonte le o VERSION ao lado do codigo; no app instalado o PyInstaller empacota o
mesmo VERSION (orbita.spec) e ele e' lido em tempo de execucao de `sys._MEIPASS`. Nao ha
mais cw/_version.py gerado: ele ficava velho (0.2.0-rc7) e divergia do instalador (P48).
Diagnostico, Atualizacoes, /api/version, bandeja e o atualizador importam daqui.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))


def _candidates():
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        yield os.path.join(meipass, "VERSION")
    if getattr(sys, "frozen", False):
        yield os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "VERSION")
    yield os.path.join(os.path.dirname(_HERE), "VERSION")


def read_version() -> str:
    for path in _candidates():
        try:
            with open(path, encoding="utf-8-sig") as f:
                v = f.read().strip().lstrip("v")
        except OSError:
            continue
        if v:
            return v
    return "dev"


__version__ = read_version()
