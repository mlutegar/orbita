"""P10.1.39 — E2E da tela "Consulta entre projetos" (Playwright) contra o backend REAL com motor MOCK e 35 projetos sintéticos.

  1) python scripts/p10139_server.py --port 8771 --data C:\\tmp\\p10139data
  2) python scripts/p10139_e2e.py --out docs/brain/p10-1-39-prints [--port 8771]
Roda 1280x820 e 390x844, tema claro e escuro.
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain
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


def api(pg, path, body=None):
    return pg.evaluate("([p, b]) => fetch('/api/obrain/' + p, {method: b ? 'POST' : 'GET', headers: {'Content-Type': 'application/json'}, body: b ? JSON.stringify(b) : undefined}).then(r => r.json())", [path, body])


def open_settings(pg):
    pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
    pg.wait_for_timeout(300)
    pg.locator("button[title='Configurações']:visible").first.click()
    pg.wait_for_selector("[data-testid=settings-nav-obrain]", timeout=10000)
    pg.click("[data-testid=settings-nav-obrain]")
    pg.wait_for_selector("[data-testid=ob-access]", timeout=15000)
    pg.wait_for_selector("[data-testid=ob-cross-all]", timeout=15000)


def hscroll_ok(pg):
    return pg.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1 && (document.querySelector('[data-testid=ob-access]')?.scrollWidth || 0) <= (document.querySelector('[data-testid=ob-access]')?.clientWidth || 0) + 1")


def run(p, label, vp, scheme, mobile):
    b = p.chromium.launch()
    ctx = b.new_context(viewport=vp, color_scheme=scheme)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1500)
    open_settings(pg)
    tag = f"[{label}] "
    st = api(pg, "access")
    projs = st["projects"]
    check(tag + "35 projetos cadastrados no estado", len(projs) >= 35, str(len(projs)))
    if label == "desk-claro":      # só a 1ª rodada vê a instalação "nova"; as seguintes herdam o estado das anteriores
        check(tag + "acesso total começa DESLIGADO (padrão)", st["cross_all"] is False and st["cross_folders"] is False)
    check(tag + "sem matriz de checkboxes (só chaves/seletores)", pg.locator("[data-testid=ob-access] input[type=checkbox]:not([role=switch])").count() == 0)
    # restritos primeiro: reinicia estado da corrida anterior
    for p_ in projs:
        if p_["restricted"]:
            api(pg, "access/restrict", {"project": p_["key"], "restricted": False})
    api(pg, "access/cross_all", {"enabled": False, "folders": False})
    for p_ in projs:
        api(pg, "access/cross", {"project": p_["key"], "mode": "default", "targets": []})
    pg.reload()
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1000)
    open_settings(pg)
    pg.locator("[data-testid=ob-cross-all]").scroll_into_view_if_needed()
    pg.screenshot(path=os.path.join(A.out, f"{label}-1-desligado.png"))
    # chave principal
    pg.locator("[data-testid=ob-cross-all-row]").click()
    pg.wait_for_function("document.querySelector('[data-testid=ob-cross-all]').checked", timeout=8000)
    st = api(pg, "access")
    check(tag + "chave principal liga acesso total e pastas (padrão)", st["cross_all"] is True and st["cross_folders"] is True)
    # restritos: busca + chip
    pg.fill("[data-testid=ob-cross-restricted-search]", "proj07")
    check(tag + "busca filtra para 1 resultado", pg.locator("[data-testid=ob-cross-restricted-list] [data-testid=ob-xp-opt]").count() == 1)
    pg.locator("[data-testid=ob-cross-restricted-list] [data-testid=ob-xp-opt]").first.click()
    pg.wait_for_function("document.querySelectorAll('[data-testid=ob-cross-restricted-chips] [data-testid=ob-xp-chip]').length === 1", timeout=8000)
    st = api(pg, "access")
    check(tag + "projeto restrito gravado no servidor", [p_["name"] for p_ in st["projects"] if p_["restricted"]] == ["Proj07"])
    pg.screenshot(path=os.path.join(A.out, f"{label}-2-total-restrito.png"))
    # modo avançado
    pg.locator("[data-testid=ob-cross-adv] summary").click()
    check(tag + "uma linha por Brain no modo avançado", pg.locator("[data-testid=ob-cross-brain]").count() >= 35)
    first = pg.locator("[data-testid=ob-cross-brain]").first
    name0 = first.locator(".ob-xp-brain-name").inner_text()
    first.locator("[data-testid=ob-cross-mode]").select_option("some")
    first.locator("input[type=search]").fill("proj1")
    first.locator("[data-testid=ob-xp-opt]").first.click()
    pg.wait_for_function("document.querySelectorAll('[data-testid=ob-cross-brain]')[0].querySelectorAll('[data-testid=ob-xp-chip]').length === 1", timeout=8000)
    st = api(pg, "access")
    mode0 = [p_["mode"] for p_ in st["projects"] if p_["name"] == name0][0]
    check(tag + "Escolher… com chip grava a lista no servidor", mode0 == "some", name0)
    second = pg.locator("[data-testid=ob-cross-brain]").nth(1)
    n1 = second.locator(".ob-xp-brain-name").inner_text()
    second.locator("[data-testid=ob-cross-mode]").select_option("none")
    pg.wait_for_timeout(700)
    check(tag + "Nenhum grava no servidor", [p_["mode"] for p_ in api(pg, "access")["projects"] if p_["name"] == n1][0] == "none")
    third = pg.locator("[data-testid=ob-cross-brain]").nth(2)
    third.locator("[data-testid=ob-cross-mode]").select_option("all")
    pg.wait_for_timeout(700)
    third.scroll_into_view_if_needed()
    pg.screenshot(path=os.path.join(A.out, f"{label}-3-avancado.png"))
    check(tag + "sem rolagem horizontal", hscroll_ok(pg))
    # texto de bloqueios sempre visível
    t = pg.locator("[data-testid=ob-cross-blocked]").inner_text().lower()
    check(tag + "texto do que fica sempre bloqueado", all(w in t for w in ("segredos", ".env", "chaves", "certificados", "bancos", ".ssh", "disco")))
    # desligar pastas
    pg.locator("[data-testid=ob-cross-folders-row]").scroll_into_view_if_needed()
    pg.locator("[data-testid=ob-cross-folders-row]").click()
    pg.wait_for_function("!document.querySelector('[data-testid=ob-cross-folders]').checked", timeout=8000)
    check(tag + "desligar 'Incluir pastas' grava", api(pg, "access")["cross_folders"] is False)
    pg.locator("[data-testid=ob-cross-folders-row]").click()
    pg.wait_for_function("document.querySelector('[data-testid=ob-cross-folders]').checked", timeout=8000)
    check(tag + "erros de página", not errs, str(errs[:2]))
    return b, ctx, pg


with sync_playwright() as p:
    for label, vp, scheme, mobile in (("desk-claro", {"width": 1280, "height": 820}, "light", False), ("desk-escuro", {"width": 1280, "height": 820}, "dark", False),
                                       ("mob-claro", {"width": 390, "height": 844}, "light", True), ("mob-escuro", {"width": 390, "height": 844}, "dark", True)):
        b, ctx, pg = run(p, label, vp, scheme, mobile)
        b.close()
print("FALHAS:", fails)
sys.exit(1 if fails else 0)
