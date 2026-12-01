# -*- coding: utf-8 -*-
"""Versao do Orbita: gerada no build (cw/_version.py); em modo fonte, VERSION."""
import os

try:
    from cw._version import __version__
except ImportError:
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))), "VERSION"), encoding="utf-8") as _f:
            __version__ = _f.read().strip() + "-dev"
    except OSError:
        __version__ = "dev"
