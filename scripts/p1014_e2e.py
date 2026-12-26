"""P10.1.4 - E2E (Playwright) do onboarding do Brain, associacao em varias janelas, Markdown/XSS e painel de sincronizacao.

  python scripts/p1011_server.py --port 8814 --data C:\\tmp\\p1014data     (backend REAL + CLI FALSO, dados descartaveis)
  python scripts/p1014_e2e.py --out C:\\tmp\\p1014shots --port 8814 --data C:\\tmp\\p1014data

Nunca usa Documentos reais nem repositorios reais: a base e criada dentro de --data.
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import json
import os
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8814)
ap.add_argument("--data", default="C:/tmp/p1014data")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
TOKEN = "p1011token"
URL = f"http://127.0.0.1:{A.port}/?t={TOKEN}"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(page, name):
    page.screenshot(path=os.path.join(A.out, name + ".png"))


def _mobile_brain(pg, label):
    """Celular: a barra principal é uma gaveta; abre e escolhe o Brain na seção BRAINS (P10.1.7 removeu o seletor do topo)."""
    for sel in ("[data-testid=pk-drawer]", "[data-testid=ov-drawer]", "button[title*='barra lateral']", "[data-testid=ob-sbtoggle]", "[data-testid=tabbar] button"):
        if pg.locator("[data-testid=sb-brain]:visible").count():
            break
        if pg.locator(sel).count():
            try:
                pg.locator(sel).first.click(timeout=3000); pg.wait_for_timeout(600)
            except Exception:  # noqa: BLE001
                pass
    click_brain(pg, label)


def goto_app(pg):
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)


def open_brain(pg, label):
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(300)
    if not pg.locator("[data-testid=obrain-screen].on").count():
        pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
        pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
        pg.click("[data-testid=menu-obrain]")
        pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    btn = pg.locator("[data-testid=sb-brain]:visible", has_text=label).first
    try:
        btn.wait_for(state="visible", timeout=4000)
        btn.click()
    except Exception:
        _mobile_brain(pg, label)
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)


BASE = os.path.join(A.data, "MeuBrainE2E")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 820})
    page = ctx.new_page()
    goto_app(page)
    # agrupamento por projeto: padrao LIGADO e migracao unica
    check("agrupamento por projeto ligado por padrao (migrado)", page.evaluate("localStorage.getItem('group-by-project')") == "1")
    check("marcador de migracao gravado", page.evaluate("localStorage.getItem('group-by-project-default-on-v1')") == "1")
    page.evaluate("localStorage.setItem('group-by-project','0')")
    page.reload()
    page.wait_for_selector("#screens", timeout=30000)
    check("desativar depois da migracao e respeitado", page.evaluate("localStorage.getItem('group-by-project')") == "0")

    # ── janela 2 abre o mesmo Brain (sem base) ──
    w2 = ctx.new_page()
    goto_app(w2)
    open_brain(page, "Charlote")
    open_brain(w2, "Charlote")
    check("sem base: aviso discreto com acao direta (nao o aviso vermelho antigo)", page.locator("[data-testid=ob-unlinked]").count() == 1
          and page.locator("[data-testid=ob-associate-now]").count() == 1)
    shot(page, "01-sem-base")

    # ── assistente ──
    page.click("[data-testid=ob-associate-now]")
    page.wait_for_selector("[data-testid=ob-setup-start]")
    txt = page.inner_text("[data-testid=ob-setup]")
    check("assistente explica Brain, base, GitHub e Obsidian opcional", all(w in txt for w in ("Markdown", "GitHub", "Obsidian", "neste computador")))
    shot(page, "02-assistente-intro")
    page.click("[data-testid=ob-setup-start]")
    page.wait_for_selector("[data-testid=ob-opt-new]")
    check("opcoes do passo 1", all(page.locator(f"[data-testid=ob-opt-{k}]").count() for k in ("new", "folder", "clone")))
    page.click("[data-testid=ob-opt-new]")
    page.click("[data-testid=ob-next-1]")
    page.wait_for_selector("[data-testid=ob-setup-path]")
    default_path = page.input_value("[data-testid=ob-setup-path]")
    check("caminho padrao ja preenchido (Documents/Orbita/Brain)", default_path.replace("\\", "/").endswith("Orbita/Brain"), default_path)
    check("seletor de pasta disponivel", page.locator("[data-testid=ob-setup-pick]").count() == 1)
    page.fill("[data-testid=ob-setup-path]", BASE)         # NUNCA cria em Documentos reais no teste
    page.fill("[data-testid=ob-setup-name]", "Brain E2E")
    shot(page, "03-assistente-local")
    page.click("[data-testid=ob-next-2]")
    page.wait_for_selector("[data-testid=ob-setup-pid]")
    check("identificador sugerido (slug do projeto)", page.input_value("[data-testid=ob-setup-pid]") == "charlote")
    page.click("[data-testid=ob-setup-finish]")
    page.wait_for_selector("[data-testid=ob-linked]", timeout=15000)
    check("aviso removido imediatamente apos associar", page.locator("[data-testid=ob-unlinked]").count() == 0)
    check("mostra a base associada", "Brain E2E" in page.inner_text("[data-testid=ob-linked]"))
    check("pasta criada so apos confirmar e com estrutura", os.path.isfile(os.path.join(BASE, "registry.json")))
    w2.wait_for_selector("[data-testid=ob-linked]", timeout=15000)
    check("OUTRA janela tambem atualizou sem recarregar", w2.locator("[data-testid=ob-unlinked]").count() == 0)
    shot(page, "04-associado")

    # ── base padrao sugerida em outro projeto ──
    open_brain(page, "MAIA")
    page.wait_for_selector("[data-testid=ob-suggest-accept]", timeout=10000)
    check("outro projeto: sugere a base padrao (nao associa sozinho)", "Brain E2E" in page.inner_text("[data-testid=ob-setup]")
          and page.locator("[data-testid=ob-linked]").count() == 0)
    shot(page, "05-sugestao-base-padrao")
    page.click("[data-testid=ob-suggest-accept]")
    page.wait_for_selector("[data-testid=ob-linked]", timeout=15000)
    check("associado com um clique", "maia" in page.inner_text("[data-testid=ob-linked]").lower())

    # ── Markdown (streaming e final) + seguranca ──
    open_brain(page, "Charlote")
    page.fill("[data-testid=ob-input]", "quero o plano [[MD]]")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-msg-assistant] strong", timeout=20000)
    page.wait_for_function("!document.querySelector('[data-testid=ob-thinking]') && !document.querySelector('.ob-caret')", timeout=20000)
    body = page.locator("[data-testid=ob-msg-assistant] .ob-md").last
    check("negrito renderizado (sem ** literais)", body.locator("strong").first.inner_text() == "Planejar" and "**" not in body.inner_text())
    check("titulo, listas, checklist, citacao, divisor",
          body.locator("h2").count() == 1 and body.locator("ol li").count() == 2 and body.locator("input[type=checkbox]").count() == 2
          and body.locator("blockquote").count() == 1 and body.locator("hr").count() == 1)
    check("tabela renderizada e com rolagem propria", body.locator("table").count() == 1 and page.locator(".ob-md-tablewrap").count() == 1)
    check("bloco de codigo com botao de copiar", body.locator(".md-codeblock").count() == 1 and body.locator(".md-codeblock-copy").count() == 1)
    check("link seguro abre fora; javascript: bloqueado", body.locator("a[href^='https://example.com']").count() == 1
          and body.locator("a[href^='javascript']").count() == 0 and body.locator(".ob-md-badlink").count() == 1)
    check("HTML cru nao executa (XSS)", page.evaluate("window.__xss") is None and body.locator("script").count() == 0 and body.locator("img").count() == 0)
    shot(page, "06-markdown")
    # Markdown ORIGINAL preservado no SQLite e copiavel
    got = json.loads(urllib.request.urlopen(urllib.request.Request(
        f"http://127.0.0.1:{A.port}/api/obrain/messages?conv={json.loads(urllib.request.urlopen(f'http://127.0.0.1:{A.port}/api/obrain/conversation?project=' + urllib.parse.quote(os.path.join(A.data, 'projetos', 'Charlote')) + f'&t={TOKEN}').read())['conversation']['id']}&t={TOKEN}")).read())
    check("Markdown original (com ** e tabela) segue no historico", any("**Planejar**" in m["content"] and "| coluna A |" in m["content"] for m in got["messages"]))

    # ── painel de sincronizacao simplificado ──
    page.click("[data-testid=ob-tab-kb]")
    page.wait_for_selector("details.ob-sync summary", timeout=10000)
    page.click("details.ob-sync summary")
    page.wait_for_selector("[data-testid=ob-sync-state]", timeout=15000)
    check("estado da base sem Git explicado", "sem Git" in page.inner_text("[data-testid=ob-sync-state]") or "Só neste" in page.inner_text("[data-testid=ob-sync-state]"))
    page.click("[data-testid=ob-git-init]")
    page.wait_for_selector("[data-testid=ob-publish]", timeout=15000)
    check("sem remoto: oferece publicar no GitHub (repositorio privado)", "privado" in page.inner_text("[data-testid=ob-publish]"))
    shot(page, "07-sincronizacao")

    # ── mobile ──
    m = b.new_context(viewport={"width": 390, "height": 800}, is_mobile=True)
    mp = m.new_page()
    goto_app(mp)
    open_brain(mp, "Charlote")
    mp.wait_for_selector("[data-testid=ob-msg-assistant] table")
    sw = mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    check("mobile: sem rolagem horizontal da pagina (tabela rola dentro do bloco)", sw)
    shot(mp, "08-mobile-markdown")
    mp.select_option("[data-testid=ob-tabs-select]", "kb")
    mp.wait_for_selector("details.ob-sync summary", timeout=10000)
    mp.click("details.ob-sync summary")
    mp.wait_for_selector("[data-testid=ob-sync-state]", timeout=15000)
    check("mobile: acao principal de sincronizacao acessivel", mp.locator("[data-testid=ob-git-init], [data-testid=ob-sync-btn], [data-testid=ob-remote-save]").first.is_visible())
    shot(mp, "09-mobile-sync")
    b.close()

print("\nFALHAS: " + (", ".join(fails) if fails else "nenhuma"))
sys.exit(1 if fails else 0)
