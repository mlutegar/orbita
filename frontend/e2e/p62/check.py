"""P62 - aba com pasta sumida: fica marcada 'pasta nao encontrada', com historico, e oferece tentar de novo / reapontar / fechar."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "p61"))
from harness import *
from playwright.sync_api import sync_playwright

fails = []
def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond: fails.append(name)

K = "/home/orbita/psc::4a9da1b9b79b"
items = [{"type": "user", "id": "u1", "seq": 1, "text": "baixe o git nessa pasta", "ts": 1796325464},
         {"type": "assistant", "id": "a1", "seq": 2, "text": "O git não está instalado e a pasta está vazia.", "ts": 1796325470}]
TABS = [tab(K, "Dashboard", "/home/orbita/psc", items=items, missing=True, missing_path="/home/orbita/psc"),
        tab("/root/plataforma::2754151a1611", "plataforma", "/root/plataforma")]
ev = events_for(TABS)
st = {"retry": 409}
MOCK["post"]["/api/tab/retry"] = lambda b: (st["retry"], {"error": "A pasta continua sem existir: /home/orbita/psc"} if st["retry"] != 200 else {"ok": True})
MOCK["post"]["/api/tab/repoint"] = lambda b: (200, {"ok": True, "key": "/home/orbita/projetos/psc::n1"})
MOCK["post"]["/api/close"] = lambda b: (200, {"ok": True})
MOCK["get"]["/api/browse"] = lambda b: (200, {"path": "/home/orbita/projetos", "parent": "/home/orbita", "dirs": [{"name": "psc", "path": "/home/orbita/projetos/psc"}], "allowed": True})

v = start_vite()
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for (w, h, mob) in ((1280, 800, False), (390, 800, True)):
            for theme in ("light", "dark"):
                ctx, pg, errs = new_page(b, w, h, mob, theme, ev)
                pg.wait_for_selector("[data-testid=missing-folder]", timeout=8000)
                pg.wait_for_timeout(400)
                pg.screenshot(path=os.path.join(A.out, f"{A.phase}-pasta-nao-encontrada-{w}-{theme}.png"))
                check(f"aviso aparece ({w},{theme})", pg.locator("[data-testid=missing-folder]").count() == 1)
                check(f"historico continua visivel ({w},{theme})", pg.get_by_text("baixe o git nessa pasta").count() >= 1)
                check(f"3 acoes ({w},{theme})", all(pg.locator(f"[data-testid=missing-{x}]").count() == 1 for x in ("retry", "repoint", "close")))
                if theme == "dark":
                    pg.locator("[data-testid=missing-retry]").click()
                    pg.wait_for_selector("[data-testid=missing-err]", timeout=4000)
                    check(f"tentar de novo sem pasta mostra o motivo ({w})", "continua sem existir" in pg.locator("[data-testid=missing-err]").inner_text())
                    # servidor avisa que a pasta voltou -> o aviso some
                    HUB.q.put({"type": "tab_missing", "key": K, "missing": False})
                    pg.wait_for_timeout(600)
                    check(f"aviso some quando a pasta volta ({w})", pg.locator("[data-testid=missing-folder]").count() == 0)
                ctx.close()
        b.close()
finally:
    stop_vite(v)
print("\nFALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
