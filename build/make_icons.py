"""Gera TODOS os icones do Orbita a partir dos SVGs em build/icon/ (P34).

Fontes (vetoriais):
  build/icon/orbita-dark.svg   glifo para fundos escuros
  build/icon/orbita-light.svg  glifo para fundos claros
  build/icon/orbita-mono.svg   monocromatico (template da barra de menu do Mac)
  build/icon/orbita-app.svg    glifo sobre o "azulejo" do tema (PWA, .ico, .icns, instalador)

Saidas:
  frontend/public/  favicon.svg, icon-{72..512}.png, icon-maskable-512.png, apple-touch-icon.png
  static/           (copia dos mesmos; o build do Vite tambem copia public/)
  build/orbita.ico (16/24/32/48/64/128/256), build/orbita-tray.ico (16/24/32/48/256),
  build/orbita.icns, build/icon/tray-template.png (+@2x, template monocromatico do Mac)

Rodar na raiz:  python build/make_icons.py     (requer Pillow e playwright+chromium)
"""
import io
import os
import re
import shutil
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICON = os.path.join(ROOT, "build", "icon")
OUT = os.path.join(ROOT, "build")
PUBLIC = os.path.join(ROOT, "frontend", "public")
STATIC = os.path.join(ROOT, "static")

PWA_SIZES = (72, 96, 128, 144, 152, 192, 384, 512)
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
TRAY_ICO_SIZES = (16, 24, 32, 48, 256)
TRAY_RING = "#a78bfa"     # meio-termo: legivel em barra de tarefas clara e escura
TRAY_PLANET = "#7c3aed"


def read(name):
    with open(os.path.join(ICON, name), encoding="utf-8") as f:
        return f.read()


def tray_svg():
    s = read("orbita-dark.svg")
    return s.replace("#8b5cf6", TRAY_PLANET).replace("#c4b5fd", TRAY_RING)


def square_app_svg():
    """Azulejo sem cantos arredondados (apple-touch / maskable: o SO aplica a mascara)."""
    return re.sub(r'rx="\d+" ', "", read("orbita-app.svg"))


def favicon_svg():
    """Favicon unico que troca de cor conforme o tema do navegador (claro/escuro)."""
    s = read("orbita-dark.svg")
    s = s.replace("<defs>", "<style>.p{fill:#8b5cf6}.r{stroke:#c4b5fd}"
                  "@media (prefers-color-scheme:light){.p{fill:#6d28d9}.r{stroke:#7c3aed}}</style><defs>", 1)
    s = s.replace('fill="#8b5cf6"', 'class="p"').replace('stroke="#c4b5fd"', 'class="r"')
    return s


def main() -> int:
    from playwright.sync_api import sync_playwright

    def render(svg: str, size: int) -> Image.Image:
        html = ("<html><body style='margin:0;background:transparent'>"
                f"<div style='width:{size}px;height:{size}px'>"
                + svg.replace("<svg ", f"<svg width='{size}' height='{size}' ", 1) + "</div></body></html>")
        page.set_content(html)
        png = page.screenshot(omit_background=True, clip={"x": 0, "y": 0, "width": size, "height": size})
        return Image.open(io.BytesIO(png)).convert("RGBA")

    written = []

    def save(img, path, **kw):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img.save(path, **kw)
        written.append(path)

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 600, "height": 600})
        app, sq, tray, mono = read("orbita-app.svg"), square_app_svg(), tray_svg(), read("orbita-mono.svg")

        # --- PWA / navegador ---
        for sz in PWA_SIZES:
            for d in (PUBLIC,):
                save(render(app, sz), os.path.join(d, f"icon-{sz}.png"))
        save(render(sq, 512), os.path.join(PUBLIC, "icon-maskable-512.png"))
        save(render(sq, 180), os.path.join(PUBLIC, "apple-touch-icon.png"))
        with open(os.path.join(PUBLIC, "favicon.svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(favicon_svg())
        written.append(os.path.join(PUBLIC, "favicon.svg"))

        # --- Windows: instalador/exe (.ico) e bandeja ---
        base = render(app, 256)
        ico_ims = [render(app, s) for s in ICO_SIZES]
        save(base, os.path.join(OUT, "orbita.ico"), format="ICO", sizes=[(s, s) for s in ICO_SIZES],
             append_images=ico_ims)
        t_ims = [render(tray, s) for s in TRAY_ICO_SIZES]
        save(t_ims[-1], os.path.join(OUT, "orbita-tray.ico"), format="ICO",
             sizes=[(s, s) for s in TRAY_ICO_SIZES], append_images=t_ims)
        save(render(tray, 64), os.path.join(PUBLIC, "icon-tray.png"))

        # --- macOS: .icns do app e template da barra de menu ---
        save(render(app, 512), os.path.join(OUT, "orbita.icns"), format="ICNS",
             append_images=[render(app, s) for s in (16, 32, 64, 128, 256, 1024)])
        save(render(mono, 22), os.path.join(ICON, "tray-template.png"))
        save(render(mono, 44), os.path.join(ICON, "tray-template@2x.png"))
        shutil.copyfile(os.path.join(ICON, "tray-template.png"), os.path.join(PUBLIC, "icon-tray-template.png"))
        shutil.copyfile(os.path.join(ICON, "tray-template@2x.png"), os.path.join(PUBLIC, "icon-tray-template@2x.png"))
        browser.close()

    # static/ recebe uma copia (o `vite build` tambem faz isso; aqui vale mesmo sem rebuild)
    if os.path.isdir(STATIC):
        for name in os.listdir(PUBLIC):
            if name.startswith(("icon-", "apple-touch", "favicon")):
                shutil.copyfile(os.path.join(PUBLIC, name), os.path.join(STATIC, name))

    for path in written:
        print(f"{os.path.relpath(path, ROOT)}  {os.path.getsize(path)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
