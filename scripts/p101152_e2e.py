"""P10.1.15.2 - E2E da aba Evidências no navegador (Playwright), desktop e mobile, com imagens SINTÉTICAS e o CLI/motor FALSO.

  1) python scripts/p101_server.py --port 8771 --data C:\\tmp\\p101152data      (porta de teste; NUNCA 8765)
  2) python scripts/p101152_e2e.py --out docs/brain/p10-1-15-2-evidencias [--port 8771]
Nenhuma IA real, nenhuma captura de tela do usuário: as imagens são geradas aqui (Pillow).
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import io
import json
import os
import sys
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from PIL import Image, ImageDraw  # noqa: E402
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


def synth(label, color):
    im = Image.new("RGB", (640, 400), color)
    d = ImageDraw.Draw(im)
    d.rectangle((40, 40, 600, 120), fill=(255, 255, 255))
    d.text((60, 70), f"TELA SINTETICA: {label}", fill=(0, 0, 0))
    b = io.BytesIO(); im.save(b, "PNG")
    p = os.path.join(A.out, f"_{label}.png")
    open(p, "wb").write(b.getvalue())
    return p, b.getvalue()


def agent_post(tok, data, name="agente.png"):
    rq = urllib.request.Request(f"http://127.0.0.1:{A.port}/api/obrain/evidence/agent?name={name}&desc=print+do+agente+sintetico", data=data, method="POST",
                                headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/octet-stream"})
    try:
        return urllib.request.urlopen(rq, timeout=15).status
    except urllib.error.HTTPError as e:
        return e.code


def shot(page, name):
    page.screenshot(path=os.path.join(A.out, name + ".png"))


def open_brain(pg):
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(600)
    pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
    pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
    pg.click("[data-testid=menu-obrain]")
    pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)


def go_tab(page, project="Charlote"):
    click_brain(page, project)
    page.wait_for_selector("[data-testid=ob-tab-evidencias]", timeout=10000)
    page.click("[data-testid=ob-tab-evidencias]")
    page.wait_for_selector("[data-testid=ob-evidencias]", timeout=10000)


img1, b1 = synth("cadastro", (60, 120, 200))
img2, b2 = synth("relatorio", (40, 160, 90))
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 820}, accept_downloads=True)
    page = ctx.new_page()
    page.goto(URL)
    page.wait_for_selector("#screens", timeout=30000)
    page.evaluate("localStorage.setItem('group-by-project','1')")
    page.reload(); page.wait_for_selector("#screens", timeout=30000); page.wait_for_timeout(1200)
    open_brain(page)
    go_tab(page)
    page.wait_for_selector("[data-testid=ob-ev-state]")
    check("desktop: autorização desligada por padrão", "Desligado" in page.inner_text("[data-testid=ob-ev-state]"))
    check("desktop: sem evidências", "Nenhuma evidência" in page.inner_text("[data-testid=ob-evidencias]"))
    check("desktop: sem autorização listada", page.locator("[data-testid=ob-ev-grant]").count() == 0)
    shot(page, "01-desktop-vazio-desligado")

    page.fill("[data-testid=ob-ev-impdesc]", "tela de cadastro (dados sintéticos)")
    page.set_input_files("[data-testid=ob-ev-file]", img1)
    page.wait_for_selector("[data-testid=ob-ev-item]", timeout=15000)
    check("import: item listado com miniatura", page.locator("[data-testid=ob-ev-item] img").count() == 1)
    page.wait_for_function("document.querySelector('[data-testid=ob-ev-item] img')?.naturalWidth > 0", timeout=8000)
    check("import: miniatura carregou (imagem real servida)", True)
    check("import: Brain NÃO consulta por padrão", not page.is_checked("[data-testid=ob-ev-brain]"))
    shot(page, "02-desktop-importada")

    page.click("[data-testid=ob-ev-item] .ob-evthumb")
    page.wait_for_selector("[data-testid=ob-ev-viewer]")
    page.wait_for_function("document.querySelector('.ob-evfull')?.naturalWidth > 0", timeout=8000)
    check("viewer: imagem exibida em tamanho real", page.evaluate("document.querySelector('.ob-evfull').naturalWidth") == 640)
    check("viewer: origem/data/estado", all(w in page.inner_text("[data-testid=ob-ev-viewer]") for w in ("importada por você", "Origem", "Autorização", "sintéticos")))
    page.fill("[data-testid=ob-ev-desc]", "descrição editada")
    page.click("[data-testid=ob-ev-save]")
    page.wait_for_selector("text=Descrição salva")
    with page.expect_download() as dl:
        page.click("[data-testid=ob-ev-download]")
    check("viewer: download entrega o PNG original", open(dl.value.path(), "rb").read(8) == b"\x89PNG\r\n\x1a\n")
    shot(page, "03-desktop-viewer")
    page.keyboard.press("Escape")
    page.click("[data-testid=ob-ev-viewer] >> text=fechar")

    page.click("[data-testid=ob-ev-brain]")
    page.wait_for_function("document.querySelector('[data-testid=ob-ev-brain]').checked")
    check("brain: liberar metadados é opt-in do usuário", page.is_checked("[data-testid=ob-ev-brain]"))

    # autorização: criar (não captura nada), copiar instrução, token só uma vez
    page.click("[data-testid=ob-ev-allow]")
    page.select_option("[data-testid=ob-ev-scope]", "prompt")
    check("grant: escopo prompt exige prompt", page.is_disabled("[data-testid=ob-ev-grant-go]"))
    page.select_option("[data-testid=ob-ev-scope]", "project")
    page.click("[data-testid=ob-ev-grant-go]")
    page.wait_for_selector("[data-testid=ob-ev-fresh]")
    instr = page.input_value("[data-testid=ob-ev-instr]")
    tok = [w for w in instr.split() if w.startswith("orb_evd_")][0]
    check("grant: autorizar não capturou nada (continua 1 evidência)", page.locator("[data-testid=ob-ev-item]").count() == 1)
    check("grant: estado visível 'ativa'", "1 autorização" in page.inner_text("[data-testid=ob-ev-state]") and page.locator("[data-testid=ob-ev-grant]").count() == 1)
    shot(page, "04-desktop-autorizacao-token-unico")
    check("agent: registra com o token (local)", agent_post(tok, b2) == 200)
    check("agent: sem token = 401", agent_post("orb_evd_falso", b2) == 401)
    page.click("text=Já copiei")
    page.reload(); page.wait_for_selector("#screens"); page.wait_for_timeout(800)
    open_brain(page); go_tab(page)
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-ev-item]').length === 2", timeout=10000)
    check("agent: evidência do agente aparece com origem", "agente" in page.inner_text("[data-testid=ob-evidencias]"))
    check("token não reaparece após recarregar", tok not in page.content())
    shot(page, "05-desktop-registrada-por-agente")

    page.once("dialog", lambda d: d.accept())
    page.click("[data-testid=ob-ev-revoke]")
    page.wait_for_selector("text=revogada", timeout=8000)
    check("revogação: estado 'revogada' e Desligado", "Desligado" in page.inner_text("[data-testid=ob-ev-state]"))
    check("revogação: token não vale mais (401)", agent_post(tok, b2) == 401)
    check("revogação: imagens preservadas (2)", page.locator("[data-testid=ob-ev-item]").count() == 2)
    shot(page, "06-desktop-revogada")

    page.click("[data-testid=ob-ev-pref-no]"); page.wait_for_selector("[data-testid=ob-ev-pref-no][aria-pressed=true]")
    check("pref: decisão 'não quero' persistida", True)

    # exclusão
    page.once("dialog", lambda d: d.accept())
    page.locator("[data-testid=ob-ev-del]").first.click()
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-ev-item]').length === 1", timeout=8000)
    check("exclusão remove a evidência", True)

    # arquivo inválido pela UI
    bad = os.path.join(A.out, "_falso.png"); open(bad, "wb").write(b"MZ" + b"0" * 200)
    page.set_input_files("[data-testid=ob-ev-file]", bad)
    page.wait_for_selector("[role=alert]", timeout=8000)
    check("inválido: erro claro e nada registrado", page.locator("[data-testid=ob-ev-item]").count() == 1, page.inner_text("[role=alert]")[:80])
    os.remove(bad)

    # isolamento: outro projeto não vê
    click_brain(page, "MAIA")
    page.wait_for_selector("[data-testid=ob-tab-evidencias]"); page.click("[data-testid=ob-tab-evidencias]")
    page.wait_for_selector("[data-testid=ob-evidencias]"); page.wait_for_timeout(600)
    check("isolamento: projeto MAIA sem as evidências da Charlote", page.locator("[data-testid=ob-ev-item]").count() == 0)

    # mobile
    m = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = m.new_page(); mp.goto(URL); mp.wait_for_selector("#screens", timeout=30000)
    mp.evaluate("localStorage.setItem('group-by-project','1')"); mp.reload(); mp.wait_for_selector("#screens"); mp.wait_for_timeout(1200)
    open_brain(mp)
    mp.locator("button:visible", has_text="Charlote Brain").first.click()      # mobile: lista de Brains (sem barra lateral)
    mp.wait_for_selector("[data-testid=ob-tabs-select]", timeout=10000)        # mobile: as abas viram um seletor
    mp.select_option("[data-testid=ob-tabs-select]", "evidencias")
    mp.wait_for_selector("[data-testid=ob-evidencias]", timeout=10000)
    mp.wait_for_function("document.querySelectorAll('[data-testid=ob-ev-item]').length === 1", timeout=10000)
    ov = mp.evaluate("document.querySelector('[data-testid=ob-evidencias]').scrollWidth - document.querySelector('[data-testid=ob-evidencias]').clientWidth")
    check("mobile: sem rolagem horizontal", ov <= 1, str(ov))
    shot(mp, "07-mobile-lista")
    mp.click("[data-testid=ob-ev-item] .ob-evthumb"); mp.wait_for_selector("[data-testid=ob-ev-viewer]")
    mp.wait_for_function("document.querySelector('.ob-evfull')?.naturalWidth > 0")
    box = mp.evaluate("(() => { const r = document.querySelector('.ob-modalbox').getBoundingClientRect(); return [r.left, r.right, innerWidth] })()")
    check("mobile: visualizador cabe na tela", box[0] >= 0 and box[1] <= box[2] + 1, str(box))
    shot(mp, "08-mobile-viewer")
    b.close()

for f in os.listdir(A.out):
    if f.startswith("_"):
        os.remove(os.path.join(A.out, f))
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
