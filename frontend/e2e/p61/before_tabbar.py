"""P61 B: prints do 'antes' da barra de abas (rodar com o codigo antigo)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from harness import *
from playwright.sync_api import sync_playwright
v = start_vite()
try:
    tabs = [tab("/home/orbita/plataforma::a1", "Dashboard"), tab("/home/orbita/plataforma::a2", "plataforma")]
    with sync_playwright() as p:
        b = p.chromium.launch()
        for (w, h, mob) in ((1280, 800, False), (390, 800, True)):
            for theme in ("light", "dark"):
                ctx, pg, errs = new_page(b, w, h, mob, theme, events_for(tabs))
                pg.screenshot(path=os.path.join(A.out, f"{A.phase}-tabbar-{w}-{theme}.png"))
                pg.locator("[title='Trocar de aba']").click()
                pg.wait_for_timeout(300)
                pg.screenshot(path=os.path.join(A.out, f"{A.phase}-tabbar-menu-{w}-{theme}.png"))
                ctx.close()
        b.close()
finally:
    stop_vite(v)
