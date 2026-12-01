"""Gera build/orbita.ico (Windows) e build/orbita.icns (macOS) a partir do
icone do PWA (static/icon-512.png). Rodar na raiz:  python build/make_icons.py
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "static", "icon-512.png")
OUT = os.path.join(ROOT, "build")


def main() -> int:
    if not os.path.exists(SRC):
        print(f"icone de origem nao encontrado: {SRC}")
        return 1
    img = Image.open(SRC).convert("RGBA")
    ico = os.path.join(OUT, "orbita.ico")
    img.save(ico, format="ICO",
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
                    (128, 128), (256, 256)])
    # ICNS: o Pillow exige tamanhos quadrados; 512 e o maximo disponivel na origem.
    icns = os.path.join(OUT, "orbita.icns")
    img.save(icns, format="ICNS")
    for p in (ico, icns):
        print(f"{os.path.relpath(p, ROOT)}  {os.path.getsize(p)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
