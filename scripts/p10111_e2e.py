"""P10.1.11 - E2E do acesso a arquivos do Brain (Playwright) contra o backend REAL com motor MOCK (nenhuma chamada de IA real).

  1) .venv-orbita\\Scripts\\python.exe scripts/p10111_server.py --port 8821 --data C:\\tmp\\p10111data
  2) python scripts/p10111_e2e.py --out docs/brain/p10-1-11-prints [--port 8821] [--data C:\\tmp\\p10111data]
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8821)
ap.add_argument("--data", default="C:/tmp/p10111data")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p101token"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(pg, name):
    pg.screenshot(path=os.path.join(A.out, name + ".png"))


def open_brain(pg):
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(600)
    pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
    pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
    pg.click("[data-testid=menu-obrain]")
    pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    pg.wait_for_timeout(500)


def open_settings(pg):
    pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
    pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
    pg.locator(".menu-item, button", has_text="Configurações").first.click()
    pg.wait_for_selector("[data-testid=settings-nav-obrain]", timeout=10000)
    pg.click("[data-testid=settings-nav-obrain]")
    pg.wait_for_selector("[data-testid=ob-access]", timeout=15000)


def pick(pg, mobile=False):
    if mobile:
        pg.click("[data-testid=ob-sbtoggle]")
        pg.wait_for_timeout(500)
    click_brain(pg, "Charlote")
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)


def idle(pg):
    pg.wait_for_function("!document.querySelector('.ob-caret') && !document.querySelector('[data-testid=ob-cancel]')", timeout=30000)
    pg.wait_for_timeout(500)


def no_hscroll(pg, sel):
    return pg.evaluate("s => { const e = document.querySelector(s); return !e || e.scrollWidth <= e.clientWidth + 1 }", sel)


def api(pg, path, body=None):
    return pg.evaluate("([p, b]) => fetch('/api/obrain/' + p, {method: b ? 'POST' : 'GET', headers: {'Content-Type': 'application/json'}, body: b ? JSON.stringify(b) : undefined}).then(r => r.json())", [path, body])


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 820})
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(URL)
    page.wait_for_selector("#screens", timeout=30000)
    page.wait_for_timeout(1200)
    page.evaluate("localStorage.setItem('group-by-project','1')")
    page.reload()
    page.wait_for_selector("#screens", timeout=30000)
    page.wait_for_timeout(1000)
    open_brain(page)
    pick(page)
    # 1) relatório que cita arquivo: leitura automática, sem upload
    page.fill("[data-testid=ob-input]", "Relatório do agente: concluí o P0, detalhes em relatorio_p0.md e no .env do servidor")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-msg-assistant]", timeout=20000)
    idle(page)
    msg = page.locator("[data-testid=ob-msg-assistant]").last
    check("auto: o Brain recebeu o conteúdo do relatório citado (sem upload)", "12 testes passaram" in msg.inner_text(), msg.inner_text()[:80])
    page.locator("[data-testid=ob-sources] summary").last.click()
    src = page.locator("[data-testid=ob-sources]").last.inner_text()
    check("fontes: arquivo, estado e raiz visíveis; nenhum ID interno", "relatorio_p0.md" in src and "lido" in src and "Projeto" in src, src.replace("\n", " | ")[:160])
    shot(page, "01-desktop-relatorio-lido")
    # 2) pedido do modelo (rodada) com leitura de intervalo, arquivo sensível e traversal
    spec = json.dumps([{"op": "read", "path": "raw/mapa.md", "start": 100, "end": 103}, {"op": "read", "path": ".env"}, {"op": "read", "path": "../../x"}])
    page.fill("[data-testid=ob-input]", "Confira o mapa [[CONSULTA " + spec + "]]")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-consulta]", timeout=20000)
    check("estado discreto durante a consulta", ("Lendo arquivo" in page.inner_text("[data-testid=ob-consulta]") or "Analisando" in page.inner_text("[data-testid=ob-consulta]")), page.inner_text("[data-testid=ob-consulta]"))
    shot(page, "02-desktop-consultando")
    idle(page)
    last = page.locator("[data-testid=ob-msg-assistant]").last.inner_text()
    check("rodada: resultado LIDO e dois BLOQUEADOS informados", "LIDO diretamente" in last and last.count("BLOQUEADO") == 2, last.replace("\n", " ")[:200])
    check("protocolo interno não aparece na tela", "orbita-consulta" not in page.inner_text(".ob-msgs"))
    page.locator("[data-testid=ob-sources] summary").last.click()
    s2 = page.locator("[data-testid=ob-sources]").last.inner_text()
    check("fontes: linhas e bloqueio exibidos", "raw/mapa.md" in s2 and "linhas 100-103" in s2 and "bloqueado" in s2, s2.replace("\n", " | ")[:200])
    shot(page, "03-desktop-fontes-expandidas")
    # 3) cancelar durante a consulta
    page.fill("[data-testid=ob-input]", "Outra conferência [[CONSULTA " + json.dumps([{"op": "read", "path": "relatorio_p0.md"}]) + "]]")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-consulta]", timeout=20000)
    page.click("[data-testid=ob-cancel]")
    idle(page)
    check("cancelar durante a consulta encerra a execução", page.locator("[data-testid=ob-cancel]").count() == 0 and page.locator("[data-testid=ob-consulta]").count() == 0)
    # 4) configurações: pastas, cross-project, auditoria
    ev = os.path.join(A.data, "evidencias")
    os.makedirs(ev, exist_ok=True)
    r = api(page, "access/roots/add", {"path": ev, "label": "Evidências"})
    check("API: pasta extra autorizada", r.get("ok") is True)
    check("API: pasta ampla/UNC recusada", api(page, "access/roots/add", {"path": "\\\\srv\\share"}).get("ok") is False and api(page, "access/roots/add", {"path": os.path.expanduser("~")}).get("ok") is False)
    open_settings(page)
    page.locator("[data-testid=ob-access]").scroll_into_view_if_needed()
    check("config: pasta extra listada com revogar", "Evidências" in page.inner_text("[data-testid=ob-access]") and page.locator("[data-testid=ob-access-revoke]").count() == 1)
    page.select_option("[data-testid=ob-access-who]", index=1)
    page.wait_for_timeout(600)
    check("config: pastas do Brain selecionado mostradas", page.locator("[data-testid=ob-access-root]").count() >= 1)
    check("config: matriz de consulta entre projetos (padrão: nada autorizado)", page.locator("[data-testid=ob-access-cross]").count() >= 2 and page.locator("[data-testid=ob-access-cross] input:checked").count() == 0)
    page.locator("[data-testid=ob-access-cross] input[type=checkbox]").first.click()
    page.wait_for_timeout(600)
    check("config: autorização entre projetos gravada", api(page, "access")["projects"][0]["can_consult"] != [] or any(x["can_consult"] for x in api(page, "access")["projects"]))
    page.click("[data-testid=ob-access-audit-btn]")
    page.wait_for_selector("[data-testid=ob-access-audit]")
    aud = page.inner_text("[data-testid=ob-access-audit]")
    check("auditoria: operações e estados, sem conteúdo", "read" in aud and "bloqueado" in aud and "segredo-sintetico" not in aud and "12 testes" not in aud)
    page.locator("[data-testid=ob-access]").scroll_into_view_if_needed()
    shot(page, "04-desktop-config-acesso")
    page.click("[data-testid=ob-access-revoke]")
    page.wait_for_timeout(700)
    check("revogar: pasta some", page.locator("[data-testid=ob-access-extra]").count() == 0)
    check("config: sem rolagem horizontal", no_hscroll(page, "[data-testid=settings-content]"))
    # 5) segunda janela vê o estado
    w2 = ctx.new_page()
    w2.goto(URL)
    w2.wait_for_selector("#screens", timeout=30000)
    w2.wait_for_timeout(1000)
    check("2 janelas: mesma configuração", api(w2, "access")["ok"])
    w2.close()
    # 6) mobile
    m = b.new_context(viewport={"width": 390, "height": 800}, is_mobile=True, has_touch=True)
    mp = m.new_page()
    mp.goto(URL)
    mp.wait_for_selector("#screens", timeout=30000)
    mp.wait_for_timeout(1200)
    open_brain(mp)
    pick(mp, True)
    mp.wait_for_selector("[data-testid=ob-msg-assistant]", timeout=20000)
    mp.locator("[data-testid=ob-sources] summary").first.click()
    check("mobile: fontes sem rolagem horizontal", no_hscroll(mp, ".ob-msgs") and mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
    shot(mp, "05-mobile-fontes")
    open_settings(mp)
    mp.locator("[data-testid=ob-access]").scroll_into_view_if_needed()
    check("mobile: card de acesso sem rolagem horizontal", mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
    shot(mp, "06-mobile-config-acesso")
    check("sem erros de JavaScript", not errs, str(errs)[:200])
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
