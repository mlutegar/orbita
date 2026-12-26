"""P10.1.11.1 - E2E do acesso rápido ao Brain e do composer fixo (Playwright) contra o backend REAL com motor MOCK.

  1) .venv-orbita\\Scripts\\python.exe scripts/p10111_server.py --port 8831 --data C:\\tmp\\p101111data
  2) python scripts/p101111_e2e.py --out docs/brain/p10-1-11-1-prints --port 8831
Nenhuma chamada de IA real. Dados sintéticos.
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
ap.add_argument("--port", type=int, default=8831)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p101token"
fails = []
LONG = "\n".join(f"linha {i} do pedido longo para encher o histórico da conversa" for i in range(1, 16))


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(pg, name):
    pg.screenshot(path=os.path.join(A.out, name + ".png"))


def api(pg, path, body=None):
    return pg.evaluate("([p, b]) => fetch('/api/obrain/' + p, {method: b ? 'POST' : 'GET', headers: {'Content-Type': 'application/json'}, body: b ? JSON.stringify(b) : undefined}).then(r => r.json())", [path, body])


def hscroll_free(pg):
    return pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1 && [...document.querySelectorAll('.ob-scroll,.ob-composer,.ob-dock,.ob-chat')].every(e => e.scrollWidth <= e.clientWidth + 1)")


def rect(pg, sel):
    return pg.evaluate("s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return {top: r.top, bottom: r.bottom, left: r.left, right: r.right, h: r.height, w: r.width} }", sel)


def composer_visible(pg):
    r = rect(pg, "[data-testid=ob-composer]")
    vh = pg.evaluate("window.visualViewport ? window.visualViewport.height : window.innerHeight")
    vw = pg.evaluate("window.innerWidth")
    return bool(r) and r["bottom"] <= vh + 1 and r["top"] >= 0 and r["left"] >= 0 and r["right"] <= vw + 1


def idle(pg):
    pg.wait_for_function("!document.querySelector('.ob-caret') && !document.querySelector('[data-testid=ob-cancel]')", timeout=30000)
    pg.wait_for_timeout(400)


def boot(b, w, h, mobile=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile)
    pg = ctx.new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)
    return ctx, pg


def open_menu_mobile(pg):
    pg.evaluate("document.querySelector('[data-testid=sidebar]') ? 0 : 0")


with sync_playwright() as p:
    b = p.chromium.launch()

    # ── desktop ─────────────────────────────────────────────────────────────────────────────
    ctx, page = boot(b, 1280, 820)
    page.evaluate("localStorage.removeItem('obrain_ui_v1')")
    page.reload()
    page.wait_for_selector("[data-testid=mode-brain]", timeout=30000)
    check("sidebar: item principal Brain presente", page.locator("[data-testid=mode-brain]").count() == 1 and "Brain" in page.inner_text("[data-testid=mode-brain]"))
    nav_labels = page.evaluate("[...document.querySelectorAll('[data-testid=sidebar] nav > button')].map(b => b.innerText.trim().split('\\n')[0])")
    check("sidebar: Brain junto a Chat, Abas, Nova e Terminal", all(x in nav_labels for x in ("Chat", "Abas", "Nova", "Terminal", "Brain")), str(nav_labels))
    page.click("[data-testid=mode-brain]")
    page.wait_for_selector("[data-testid=ob-picker]", timeout=10000)
    check("sem Brain usado: mostra a seleção com o global e os projetos", page.locator("[data-testid=ob-picker-item]").count() >= 4)
    check("seção BRAINS preservada (todos os projetos)", page.locator("[data-testid=sb-brain]").count() >= 4 and page.locator("[data-testid=sidebar]").count() == 1)
    shot(page, "01-desktop-selecao-brain")
    page.locator("[data-testid=ob-picker-item]", has_text="Charlote").click()
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
    check("seleção abre a conversa do projeto", "Charlote" in page.inner_text("[data-testid=ob-title]"))
    check("item Brain destacado como ativo", page.get_attribute("[data-testid=mode-brain]", "aria-selected") == "true")
    page.locator("[data-testid=sidebar] nav button", has_text="Abas").first.click()
    page.wait_for_timeout(500)
    page.click("[data-testid=mode-brain]")
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
    check("item Brain reabre o último Brain usado (sem seleção)", "Charlote" in page.inner_text("[data-testid=ob-title]") and page.locator("[data-testid=ob-picker]").count() == 0)
    page.reload()
    page.wait_for_selector("[data-testid=mode-brain]", timeout=30000)
    page.click("[data-testid=mode-brain]")
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
    check("último Brain lembrado após recarregar", "Charlote" in page.inner_text("[data-testid=ob-title]"))

    # histórico longo
    for i in range(14):
        page.fill("[data-testid=ob-input]", f"Pedido {i}\n{LONG}")
        page.keyboard.press("Control+Enter")
        page.wait_for_function(f"document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= {i + 1}", timeout=20000)
        idle(page)
    scroll = page.evaluate("(() => { const s = document.querySelector('.ob-scroll'); return {sh: s.scrollHeight, ch: s.clientHeight, top: s.scrollTop} })()")
    check("histórico longo rola dentro da área de conversa", scroll["sh"] > scroll["ch"] * 2, str(scroll))
    check("abre/acompanha no final da conversa", scroll["sh"] - scroll["top"] - scroll["ch"] < 6, str(scroll))
    check("página e área de conteúdo não rolam (sem rolagem dupla)", page.evaluate("document.documentElement.scrollHeight <= window.innerHeight + 1 && (() => { const c = document.querySelector('.ob-content'); return c.scrollHeight <= c.clientHeight + 1 })()"))
    r0 = rect(page, "[data-testid=ob-composer]")
    page.evaluate("document.querySelector('.ob-scroll').scrollTop = 0")
    page.wait_for_timeout(300)
    r1 = rect(page, "[data-testid=ob-composer]")
    check("composer fixo ao rolar o histórico", abs(r0["top"] - r1["top"]) < 1 and composer_visible(page), f"{r0['top']} -> {r1['top']}")
    check("botão 'ir ao final' aparece ao ler mensagens antigas", page.locator("[data-testid=ob-tobottom]").count() == 1)
    shot(page, "02-desktop-historico-antigo")
    page.click("[data-testid=ob-tobottom]")
    page.wait_for_timeout(700)
    check("'ir ao final' leva ao fim e some", page.locator("[data-testid=ob-tobottom]").count() == 0)

    # campo cresce até o limite
    h1 = rect(page, "[data-testid=ob-input]")["h"]
    page.fill("[data-testid=ob-input]", "\n".join(f"l{i}" for i in range(6)))
    page.wait_for_timeout(100)
    h6 = rect(page, "[data-testid=ob-input]")["h"]
    page.fill("[data-testid=ob-input]", "\n".join(f"l{i}" for i in range(80)))
    page.wait_for_timeout(100)
    h80 = rect(page, "[data-testid=ob-input]")["h"]
    inner = page.evaluate("(() => { const t = document.querySelector('[data-testid=ob-input]'); return t.scrollHeight > t.clientHeight })()")
    check("campo de texto cresce e respeita limite com rolagem interna", h1 < h6 < h80 <= 221 and inner, f"{h1:.0f}/{h6:.0f}/{h80:.0f}")
    check("composer visível com prompt expandido", composer_visible(page))
    shot(page, "03-desktop-prompt-expandido")
    page.fill("[data-testid=ob-input]", "")

    # menu +
    check("sem botões soltos de anexo; só o +", page.locator("[data-testid=ob-attach]").count() == 0 and page.locator("[data-testid=ob-plus]").count() == 1)
    page.click("[data-testid=ob-plus]")
    check("menu +: anexar e anexos anteriores", page.locator("[data-testid=ob-attach]").is_visible() and page.locator("[data-testid=ob-reuse-btn]").is_visible())
    check("menu +: sem câmera no desktop; sem microfone", page.locator("[data-testid=ob-camera]").count() == 0 and "microfone" not in page.inner_text("[data-testid=ob-composer]").lower())
    shot(page, "04-desktop-menu-mais")
    page.keyboard.press("Escape")
    check("Esc fecha o menu e devolve o foco ao +", page.locator("[data-testid=ob-plusmenu]").count() == 0 and page.evaluate("document.activeElement?.dataset?.testid") == "ob-plus")
    page.click("[data-testid=ob-plus]")
    page.click("[data-testid=ob-reuse-btn]")
    page.wait_for_selector("[data-testid=ob-prev-picker]", timeout=5000)
    check("anexos anteriores abre o seletor", True)
    page.keyboard.press("Escape")
    page.evaluate("document.querySelector('[data-testid=ob-prev-picker] button[aria-label=Fechar]')?.click()")
    page.set_input_files("[data-testid=ob-file-input]", {"name": "nota.md", "mimeType": "text/markdown", "buffer": b"# nota\nconteudo sintetico"})
    page.wait_for_selector("[data-testid=ob-attchip][data-state=ready]", timeout=15000)
    check("anexo adicionado aparece como chip", page.locator("[data-testid=ob-attchip]").count() == 1)
    check("composer visível com anexo pendente", composer_visible(page))
    page.reload()
    page.wait_for_selector("[data-testid=mode-brain]", timeout=30000)
    page.click("[data-testid=mode-brain]")
    page.wait_for_selector("[data-testid=ob-attchip]", timeout=15000)
    check("anexo pendente preservado após recarregar", page.locator("[data-testid=ob-attchip]").count() == 1)
    page.click("[data-testid=ob-att-remove]")
    page.wait_for_timeout(700)
    check("remoção do anexo", page.locator("[data-testid=ob-attchip]").count() == 0)

    # rascunho
    page.fill("[data-testid=ob-input]", "rascunho que não pode se perder")
    page.wait_for_timeout(300)
    click_brain(page, "MAIA")
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
    click_brain(page, "Charlote")
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
    page.wait_for_timeout(500)
    check("rascunho preservado na troca de projeto", page.input_value("[data-testid=ob-input]") == "rascunho que não pode se perder")
    page.reload()
    page.wait_for_selector("[data-testid=mode-brain]", timeout=30000)
    page.click("[data-testid=mode-brain]")
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
    page.wait_for_timeout(500)
    check("rascunho preservado após recarregar", page.input_value("[data-testid=ob-input]") == "rascunho que não pode se perder")
    page.fill("[data-testid=ob-input]", "")

    # execução em andamento: cancelar, rascunho editável, sem forçar rolagem, duas janelas
    n0 = page.locator("[data-testid=ob-msg-user]").count()
    page.fill("[data-testid=ob-input]", "Confira [[CONSULTA " + json.dumps([{"op": "read", "path": "raw/mapa.md", "lines": "1-5"}]) + "]]")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-cancel]", timeout=10000)
    check("durante a resposta: cancelar disponível e enviar oculto", page.locator("[data-testid=ob-send]").is_hidden() and page.locator("[data-testid=ob-send]").is_disabled())
    page.fill("[data-testid=ob-input]", "próximo rascunho durante a resposta")
    check("rascunho editável durante a resposta", page.input_value("[data-testid=ob-input]") == "próximo rascunho durante a resposta" and page.locator("[data-testid=ob-input]").is_enabled())
    page.evaluate("document.querySelector('.ob-scroll').scrollTop = 0")
    page.wait_for_timeout(500)
    top_now = page.evaluate("document.querySelector('.ob-scroll').scrollTop")
    check("lendo mensagens antigas: a resposta não força a rolagem", top_now < 5, str(top_now))
    w2 = ctx.new_page()
    w2.goto(URL)
    w2.wait_for_selector("[data-testid=mode-brain]", timeout=30000)
    w2.click("[data-testid=mode-brain]")
    w2.wait_for_selector("[data-testid=ob-cancel]", timeout=10000)
    check("2 janelas: a segunda vê a execução e o cancelar", True)
    w2.close()
    page.click("[data-testid=ob-cancel]")
    page.wait_for_selector("[data-testid=ob-cancel]", state="detached", timeout=15000)
    page.wait_for_timeout(500)
    check("cancelar encerra a execução e preserva o rascunho", page.input_value("[data-testid=ob-input]") == "próximo rascunho durante a resposta" and page.locator("[data-testid=ob-send]").is_visible())
    check("sem duplicidade: uma mensagem do usuário a mais", page.locator("[data-testid=ob-msg-user]").count() == n0 + 1, f"{n0} -> {page.locator('[data-testid=ob-msg-user]').count()}")
    page.fill("[data-testid=ob-input]", "")

    # tema claro
    page.evaluate("document.body.classList.add('light')")
    page.wait_for_timeout(300)
    shot(page, "05-desktop-tema-claro")
    comp_bg = page.evaluate("getComputedStyle(document.querySelector('.ob-composer')).backgroundColor")
    check("tema claro: composer usa as cores do tema", comp_bg != "rgb(24, 24, 27)", comp_bg)
    page.evaluate("document.body.classList.remove('light')")
    check("desktop: sem rolagem horizontal", hscroll_free(page))
    check("desktop: sem erros de JavaScript", not page.errs, str(page.errs)[:200])
    ctx.close()

    # ── mobile / tablet: 320, 390, 430, 768 ───────────────────────────────────────────────────
    for (w, h) in ((320, 640), (390, 800), (430, 900), (768, 1024)):
        mctx, mp = boot(b, w, h, mobile=(w < 700))
        mp.evaluate("localStorage.setItem('obrain_ui_v1', JSON.stringify({project: '" + "Charlote" + "', tab: 'chat', sbOpen: true, chosen: false}))")
        mp.reload()
        mp.wait_for_selector("#screens", timeout=30000)
        mp.wait_for_timeout(1000)
        NB = "[data-testid=mode-brain]:visible"
        if mp.locator(NB).count() == 0:
            mp.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
            mp.wait_for_timeout(600)
        check(f"{w}px: item Brain acessível no menu", mp.locator(NB).count() >= 1)
        mp.locator(NB).first.click()
        mp.wait_for_selector("[data-testid=ob-picker]", timeout=10000)
        mp.locator("[data-testid=ob-picker-item]", has_text="Charlote").click()
        mp.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
        mp.wait_for_timeout(500)
        tag = f"{w}px"
        if w < 700:
            check(f"{tag}: menu fecha após abrir o Brain", mp.locator("[data-testid=mode-brain]:visible").count() == 0)
        check(f"{tag}: composer visível e sem rolagem horizontal", composer_visible(mp) and hscroll_free(mp))
        check(f"{tag}: sem rolagem dupla", mp.evaluate("document.documentElement.scrollHeight <= window.innerHeight + 1"))
        pb = rect(mp, "[data-testid=ob-plus]")
        sb = rect(mp, "[data-testid=ob-send]")
        check(f"{tag}: alvos de toque >= 40px", pb["w"] >= 40 and pb["h"] >= 40 and sb["w"] >= 40)
        check(f"{tag}: sem instrução longa de teclado no celular", (w >= 700) or not mp.locator(".ob-hint").is_visible())
        # teclado virtual: viewport mais baixa
        mp.set_viewport_size({"width": w, "height": int(h * 0.5)})
        mp.wait_for_timeout(400)
        check(f"{tag}: composer visível com teclado virtual (viewport reduzida)", composer_visible(mp) and rect(mp, ".ob-scroll")["h"] > 40)
        mp.fill("[data-testid=ob-input]", "\n".join(f"l{i}" for i in range(30)))
        check(f"{tag}: prompt expandido não esconde o composer", composer_visible(mp))
        shot(mp, f"06-{w}-teclado-prompt-expandido")
        mp.fill("[data-testid=ob-input]", "")
        mp.set_viewport_size({"width": h if w < 700 else h, "height": w})   # orientação paisagem
        mp.wait_for_timeout(400)
        check(f"{tag}: paisagem mantém o composer visível", composer_visible(mp) and hscroll_free(mp))
        mp.set_viewport_size({"width": w, "height": h})
        mp.wait_for_timeout(400)
        mp.click("[data-testid=ob-plus]")
        check(f"{tag}: menu + cabe na tela", mp.evaluate("(() => { const r = document.querySelector('[data-testid=ob-plusmenu]').getBoundingClientRect(); return r.left >= 0 && r.right <= window.innerWidth + 1 && r.top >= 0 })()"))
        if w < 700:
            check(f"{tag}: menu + oferece foto/câmera", mp.locator("[data-testid=ob-camera]").count() == 1 or not mp.evaluate("/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)"))
        shot(mp, f"07-{w}-menu-mais")
        mp.keyboard.press("Escape")
        if w == 390:
            mp.evaluate("document.body.classList.add('light')")
            mp.wait_for_timeout(200)
            shot(mp, "08-390-tema-claro")
            mp.evaluate("document.body.classList.remove('light')")
            shot(mp, "09-390-conversa")
        check(f"{tag}: sem erros de JavaScript", not mp.errs, str(mp.errs)[:200])
        mctx.close()
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
