"""Teste de navegador do modal de nome de aba (duplicar): celular (bottom sheet) e PC (diálogo).

Rodar (na pasta frontend):  python e2e/tab-name-modal/check.py
Requer: pip install playwright && playwright install chromium. Sobe o Vite sozinho na porta 5199.
"""
import json, os, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
URL = "http://127.0.0.1:5199/e2e/tab-name-modal/index.html"
vite = subprocess.Popen("npx vite --port 5199 --host 127.0.0.1 --strictPort", cwd=ROOT, shell=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(60):
    try:
        urllib.request.urlopen(URL, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


with sync_playwright() as p:
    b = p.chromium.launch()

    # ---- celular (390x844, toque) -> bottom sheet ----
    ctx = b.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL)
    pg.wait_for_selector(".tnm-modal")
    check("mobile: layout = sheet", pg.get_attribute(".tnm-modal", "data-layout") == "sheet")
    pg.wait_for_timeout(400)  # termina a animação de entrada
    box = pg.eval_on_selector(".tnm-modal", "e => { const r = e.getBoundingClientRect(); return {l:r.left,r:r.right,b:r.bottom,w:r.width} }")
    check("mobile: sheet ocupa a largura e cola embaixo", box["w"] >= 389 and abs(box["b"] - 844) < 2, str(box))
    check("mobile: campo focado", pg.evaluate("document.activeElement && document.activeElement.classList.contains('tnm-input')"))
    sel = pg.evaluate("(() => { const i = document.activeElement; return [i.selectionStart, i.selectionEnd, i.value] })()")
    check("mobile: texto selecionado inteiro", sel[0] == 0 and sel[1] == len(sel[2]) and sel[2] == "API (cópia)", str(sel))
    check("mobile: fonte do campo >= 16px (sem zoom iOS)", pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.tnm-input')).fontSize)") >= 16)
    check("mobile: modelo da aba original pré-selecionado", pg.input_value("select[aria-label=Modelo]") == "claude-opus-5-5")
    check("mobile: grupo e tag da original", pg.input_value("select[aria-label=Grupo]") == "g2" and pg.input_value("select[aria-label=Tag]") == "testando")
    opts = pg.eval_on_selector_all("select[aria-label=Modelo] option", "els => els.map(e => e.textContent)")
    check("mobile: selo (padrão) no modelo padrão", any("Sonnet 5.5 (padrão)" in o for o in opts), str(opts))
    # digitar por cima substitui; Enter confirma
    pg.keyboard.type("Meu teste")
    pg.keyboard.press("Enter")
    ev = pg.evaluate("window.__ev")
    check("Enter confirma com o nome digitado por cima", ev and ev[0].get("confirm", {}).get("name") == "Meu teste", json.dumps(ev, ensure_ascii=False))
    check("confirm leva modelo/grupo/tag", ev[0]["confirm"]["model"] == "claude-opus-5-5" and ev[0]["confirm"]["groupId"] == "g2" and ev[0]["confirm"]["tag"] == "testando")

    # Esc cancela
    pg.evaluate("window.__ev.length = 0; window.__reopen()")
    pg.wait_for_selector(".tnm-modal")
    pg.keyboard.press("Escape")
    ev = pg.evaluate("window.__ev")
    check("Esc cancela a duplicação", ev == [{"cancel": True}], str(ev))
    check("sem erros de JS", not errs, str(errs))
    pg.screenshot(path=os.path.join(os.path.dirname(__file__), "mobile.png"))
    ctx.close()

    # ---- PC (1280x800) -> dialog centralizado ----
    ctx = b.new_context(viewport={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.goto(URL)
    pg.wait_for_selector(".tnm-modal")
    check("pc: layout = dialog", pg.get_attribute(".tnm-modal", "data-layout") == "dialog")
    box = pg.eval_on_selector(".tnm-modal", "e => { const r = e.getBoundingClientRect(); return {l:r.left,r:r.right,t:r.top,b:r.bottom} }")
    check("pc: centralizado", abs((box["l"] + box["r"]) / 2 - 640) < 2 and box["b"] < 800, str(box))
    # esc / clicar no overlay cancela também
    pg.mouse.click(5, 5)
    check("pc: clicar fora cancela", pg.evaluate("window.__ev")[-1] == {"cancel": True})
    pg.screenshot(path=os.path.join(os.path.dirname(__file__), "pc.png"))
    ctx.close()
    b.close()

print("FALHAS:", fails)
subprocess.call(f"taskkill /F /T /PID {vite.pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if os.name == "nt" else vite.terminate()
sys.exit(1 if fails else 0)
