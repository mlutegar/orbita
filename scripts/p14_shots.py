"""P1.4 - captura SO as janelas do Orbita (PrintWindow), nunca a tela inteira (privacidade).

  python scripts/p14_shots.py <pid> <pasta_saida> <prefixo>
Salva <prefixo>-1.png, <prefixo>-2.png ... (uma por janela visivel do processo) e escreve
no stdout 'hwnd x y w h titulo' de cada uma.
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys

from PIL import Image

u32 = ctypes.windll.user32
g32 = ctypes.windll.gdi32
u32.SetProcessDPIAware()


def windows_of(pid):
    out = []
    EP = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def cb(h, _):
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(h):
            n = u32.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(n + 1)
            u32.GetWindowTextW(h, buf, n + 1)
            r = wt.RECT()
            u32.GetWindowRect(h, ctypes.byref(r))
            w, hh = r.right - r.left, r.bottom - r.top
            if w > 300 and hh > 200 and buf.value:
                out.append((h, r.left, r.top, w, hh, buf.value))
        return True
    u32.EnumWindows(EP(cb), 0)
    return out


def grab(h, w, hh):
    hdc = u32.GetWindowDC(h)
    mdc = g32.CreateCompatibleDC(hdc)
    bmp = g32.CreateCompatibleBitmap(hdc, w, hh)
    g32.SelectObject(mdc, bmp)
    u32.PrintWindow(h, mdc, 2)          # PW_RENDERFULLCONTENT
    class BI(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                    ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("x", wt.LONG), ("y", wt.LONG), ("a", wt.DWORD), ("b", wt.DWORD)]
    bi = BI(ctypes.sizeof(BI), w, -hh, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * hh * 4)
    g32.GetDIBits(mdc, bmp, 0, hh, buf, ctypes.byref(bi), 0)
    g32.DeleteObject(bmp); g32.DeleteDC(mdc); u32.ReleaseDC(h, hdc)
    return Image.frombuffer("RGBA", (w, hh), buf, "raw", "BGRA", 0, 1).convert("RGB")


if __name__ == "__main__":
    pid, outdir, prefix = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    os.makedirs(outdir, exist_ok=True)
    for i, (h, x, y, w, hh, t) in enumerate(windows_of(pid), 1):
        grab(h, w, hh).save(os.path.join(outdir, f"{prefix}-{i}.png"))
        print(h, x, y, w, hh, t)
