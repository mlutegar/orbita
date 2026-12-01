"""Gera build/dmg/background.png (+@2x): fundo da janela do .dmg com a seta
"arraste para Aplicativos". Rodar so quando mudar o desenho (o PNG vai commitado).
Uso: python build/make_dmg_background.py     (requer Pillow)"""
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 660, 400                      # tamanho da janela do dmg (pontos)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dmg")
FONTS = ["arial.ttf", "segoeui.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


def font(size):
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def render(scale):
    img = Image.new("RGB", (W * scale, H * scale), (246, 246, 250))
    d = ImageDraw.Draw(img)
    s = scale
    ink = (110, 90, 200)
    # seta entre o app (x=180) e Aplicativos (x=480), na altura dos icones (y=170)
    y = 170 * s
    d.line([(255 * s, y), (400 * s, y)], fill=ink, width=6 * s)
    d.polygon([(420 * s, y), (394 * s, y - 16 * s), (394 * s, y + 16 * s)], fill=ink)
    f1, f2 = font(22 * s), font(14 * s)
    t = "Arraste o Órbita para Aplicativos"
    d.text((W * s / 2, 48 * s), t, font=f1, fill=(40, 40, 60), anchor="mm")
    t2 = "Na primeira vez o macOS vai bloquear: leia o arquivo abaixo."
    d.text((W * s / 2, 272 * s), t2, font=f2, fill=(90, 90, 110), anchor="mm")
    return img


if __name__ == "__main__":
    render(1).save(os.path.join(OUT, "background.png"))
    render(2).save(os.path.join(OUT, "background@2x.png"), dpi=(144, 144))
    print("ok")
