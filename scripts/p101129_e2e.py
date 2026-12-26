"""P10.1.29 - E2E de integração (Playwright): abas Mensagens, Evidências e Prompts convivem; painel de orquestração com a limitação
(automático só com o painel aberto); desktop e mobile. Backend REAL + motor FALSO (scripts/p101_server.py). Dados sintéticos; nenhuma IA real.

  python scripts/p101_server.py --port 8771 --data C:\\tmp\\p101129data   (NUNCA 8765)
  python scripts/p101129_e2e.py --out <pasta> [--port 8771]
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8771)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p101token"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def open_brain(pg):
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(600)
    pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
    pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
    pg.click("[data-testid=menu-obrain]")
    pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)


def goto_tab(pg, tab, mobile):
    if mobile:
        pg.select_option("[data-testid=ob-tabs-select]", tab)
    else:
        pg.click(f"[data-testid=ob-tab-{tab}]")


def run(tag, w, h, mobile):
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:120]))
        pg.goto(URL)
        pg.wait_for_selector("#screens", timeout=30000)
        pg.evaluate("localStorage.setItem('group-by-project','1')")
        pg.reload(); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1200)
        open_brain(pg)
        if mobile:
            pg.locator("button:visible", has_text="Charlote Brain").first.click()      # mobile: lista de Brains (sem barra lateral)
        else:
            click_brain(pg, "Charlote")
        pg.wait_for_selector("[data-testid=ob-tabs-select]" if mobile else "[data-testid=ob-tab-prompts]", timeout=10000)
        opts = pg.evaluate("[...document.querySelectorAll('[data-testid=ob-tabs-select] option')].map(o => o.value)") if mobile else \
            pg.evaluate("[...document.querySelectorAll('[role=tab]')].map(t => t.getAttribute('data-testid').replace('ob-tab-', ''))")
        check(f"{tag}: abas Mensagens, Evidências e Prompts coexistem", all(t in opts for t in ("mensagens", "evidencias", "prompts")), str(opts))
        goto_tab(pg, "mensagens", mobile)
        pg.wait_for_selector("[data-testid=ob-mensagens], [data-testid=ob-msgs]", timeout=8000)
        check(f"{tag}: aba Mensagens abre", True)
        goto_tab(pg, "evidencias", mobile)
        pg.wait_for_selector("[data-testid=ob-evidencias]", timeout=8000)
        check(f"{tag}: aba Evidências abre", "Desligado" in pg.inner_text("[data-testid=ob-ev-state]"))
        goto_tab(pg, "prompts", mobile)
        pg.wait_for_selector("[data-testid=ob-orch]", timeout=8000)
        pg.click("[data-testid=ob-orch-toggle]")
        pg.wait_for_selector("[data-testid=ob-orch-auto-answer]", timeout=8000)
        body = pg.inner_text("[data-testid=ob-orch]")
        check(f"{tag}: automático desligado por padrão (opt-in)", not pg.is_checked("[data-testid=ob-orch-auto-answer]") and not pg.is_checked("[data-testid=ob-orch-auto-close]"))
        check(f"{tag}: limitação de painel aberto explícita", "só age enquanto este painel estiver aberto" in body and "segundo plano" in body)
        check(f"{tag}: sem rolagem horizontal", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        check(f"{tag}: sem erros de JS", not errs, str(errs))
        pg.screenshot(path=os.path.join(A.out, f"{tag}-orquestracao.png"))
        b.close()


run("desktop", 1280, 820, False)
run("mobile", 390, 844, True)
print("FALHAS:", ", ".join(fails) if fails else "nenhuma")
sys.exit(1 if fails else 0)
