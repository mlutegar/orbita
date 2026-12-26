"""P10.1.34 - E2E real em Chromium: erro interno com código + "Copiar diagnóstico", sugestão e reinício de sessão (desktop/mobile, claro/escuro).
Servidor: scripts/p10134_server.py (CLI FALSO). Uso: python scripts/p10134_e2e.py --out DIR --port 8874 --data DATA"""
import argparse, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=8874); ap.add_argument("--data", required=True)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p10134token"
FLAG = os.path.join(A.data, "force_valueerror")
fails = []
SEG = "sk-ABCDEF1234567890SEGREDO"


def check(n, c, extra=""):
    print(("OK   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)


def open_brain(pg, mobile):
    pg.evaluate("localStorage.setItem('obrain_ui_v1', JSON.stringify({project: 'Charlote', tab: 'chat', sbOpen: true, chosen: false}))")
    pg.reload(); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1000)
    NB = "[data-testid=mode-brain]:visible"
    if pg.locator(NB).count() == 0:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
        pg.wait_for_timeout(600)
    pg.locator(NB).first.click()
    try:
        pg.wait_for_selector("[data-testid=ob-picker]", timeout=4000)
        pg.locator("[data-testid=ob-picker-item]", has_text="Charlote").click()
    except Exception:
        pass
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=15000)


def send(pg, text, n_user):
    pg.fill("[data-testid=ob-input]", text)
    pg.keyboard.press("Enter") if False else pg.locator("[data-testid=ob-send]").first.click()
    pg.wait_for_function("n => document.querySelectorAll('[data-testid=ob-msg-user]').length >= n", arg=n_user, timeout=15000)
    pg.wait_for_function("() => !document.querySelector('.ob-caret') && !document.querySelector('[data-testid=ob-cancel]')", timeout=30000)
    pg.wait_for_timeout(700)


def shot(pg, name, theme):
    pg.evaluate("t => document.body.classList.toggle('light', t === 'light')", theme)
    pg.wait_for_timeout(250)
    pg.screenshot(path=os.path.join(A.out, f"{name}-{theme}.png"))


with sync_playwright() as p:
    br = p.chromium.launch()
    for label, vp, mobile in (("desktop", {"width": 1280, "height": 860}, False), ("mobile", {"width": 390, "height": 780}, True)):
        if os.path.exists(FLAG):
            os.remove(FLAG)
        ctx = br.new_context(viewport=vp, permissions=["clipboard-read", "clipboard-write"], is_mobile=mobile, has_touch=mobile)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(URL)
        open_brain(pg, mobile)
        n = pg.locator("[data-testid=ob-msg-user]").count()
        send(pg, f"primeira mensagem {label}", n + 1)
        open(FLAG, "w").write("1")
        send(pg, "segunda (vai falhar)", n + 2)
        sysmsg = pg.locator("[data-testid=ob-msg-system]").last.inner_text()
        check(f"{label}: mensagem amigavel com codigo", "BRN-ValueError-" in sysmsg and "Erro interno (ValueError)" not in sysmsg and "Nada foi perdido" in sysmsg)
        check(f"{label}: sem sugestao com 1 erro", pg.locator("[data-testid=ob-restart-suggest]").count() == 0)
        pg.locator("[data-testid=ob-copy-diag]").last.click(); pg.wait_for_timeout(600)
        clip = pg.evaluate("navigator.clipboard.readText()")
        check(f"{label}: diagnostico copiado sem segredo/conteudo", "BRN-ValueError-" in clip and SEG not in clip and "PRIVADO" not in clip and "segunda" not in clip, clip.splitlines()[0] if clip else "")
        shot(pg, f"{label}-erro-com-diagnostico", "dark"); shot(pg, f"{label}-erro-com-diagnostico", "light")
        send(pg, "terceira (falha de novo)", n + 3)
        pg.wait_for_selector("[data-testid=ob-restart-suggest]", timeout=8000)
        check(f"{label}: sugestao de reinicio apos 2 erros", True)
        shot(pg, f"{label}-sugestao-reinicio", "dark"); shot(pg, f"{label}-sugestao-reinicio", "light")
        pg.locator("[data-testid=ob-restart-suggest] [data-testid=ob-restart-open]").click()
        pg.wait_for_selector("[data-testid=ob-restart-confirm]")
        shot(pg, f"{label}-confirmacao", "dark"); shot(pg, f"{label}-confirmacao", "light")
        before = pg.locator("[data-testid=ob-msg-user]").count()
        pg.locator("[data-testid=ob-restart-confirm-btn]").click()
        pg.wait_for_function("() => !document.querySelector('[data-testid=ob-restart-suggest]')", timeout=10000)
        check(f"{label}: sugestao some e historico mantido", pg.locator("[data-testid=ob-msg-user]").count() == before)
        pg.wait_for_timeout(500)
        check(f"{label}: evento discreto de reinicio", "Sessão do Brain reiniciada" in pg.locator("[data-testid=ob-msgs],.ob-msgs").first.inner_text())
        os.remove(FLAG)
        send(pg, "quarta (depois do reinicio)", before + 1)
        last = pg.locator("[data-testid=ob-msg-assistant]").last.inner_text()
        check(f"{label}: Brain responde apos reinicio com contexto", "primeira mensagem" in last or "turno 1" in last, last[:80])
        shot(pg, f"{label}-depois-do-reinicio", "dark"); shot(pg, f"{label}-depois-do-reinicio", "light")
        # aba Sessão (desktop: botão; mobile: seletor)
        if mobile:
            pg.select_option("[data-testid=ob-tabs-select]:visible", "session")
        else:
            pg.locator("[data-testid=ob-tab-session]").click()
        pg.wait_for_selector("[data-testid=ob-session-info]", timeout=15000); pg.wait_for_timeout(500)
        check(f"{label}: aba Sessao lista sessao anterior", pg.locator("[data-testid=ob-session-previous]").count() == 1)
        shot(pg, f"{label}-aba-sessao", "dark"); shot(pg, f"{label}-aba-sessao", "light")
        check(f"{label}: sem erro de JS", not errs, str(errs[:2]))
        ctx.close()
    br.close()
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
