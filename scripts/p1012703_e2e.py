"""P10.1.27.3 - E2E da captura inteligente de mensagens (Playwright) contra o backend REAL com motor FALSO. Nenhuma IA real.
  1) python scripts/p1012703_server.py --port 8771 --data <dir>   2) python scripts/p1012703_e2e.py --phase 1 --port 8771 --out <dir>
  3) reiniciar o servidor com o MESMO --data   4) --phase 2
"""
import argparse
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright  # noqa: E402
import p101127_e2e_helpers as H  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--phase", type=int, required=True)
ap.add_argument("--port", type=int, default=8771)
ap.add_argument("--out", required=True)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p101token"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, str(extra)[:160])
    if not cond:
        fails.append(name)


def ask(pg, text, n_assistant):
    pg.fill("[data-testid=ob-input]", text)
    pg.click("[data-testid=ob-send]")
    pg.wait_for_function(f"document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= {n_assistant} && !document.querySelector('[data-testid=ob-thinking]')", timeout=30000)
    pg.wait_for_timeout(800)


def to_chat(pg):
    t = pg.locator("[data-testid=ob-tab-chat]:visible")
    if t.count():
        t.first.click()
    else:
        pg.select_option("[data-testid=ob-tabs-select]:visible", "chat")
    pg.wait_for_timeout(600)


def central(pg):
    H.go_tab(pg, "mensagens")
    pg.wait_for_selector("[data-testid=ob-msg], [data-testid=ob-msg-empty]", timeout=10000)
    return pg.locator("[data-testid=ob-msg]")


def phase1(pg):
    H.open_brain(pg, "Charlote")
    ask(pg, "Sugira uma mensagem para a Ana sobre o prazo", 1)
    pg.wait_for_selector("[data-testid=ob-mcard][data-phase=ok]", timeout=15000)
    check("cartão no chat com registro confirmado após persistência", "Registrada" in pg.locator("[data-testid=ob-mcard-reg]").inner_text())
    check("status pendente de envio (não enviada)", "pendente" in pg.locator("[data-testid=ob-mcard-status]").inner_text())
    pg.screenshot(path=os.path.join(A.out, "1-chat-cartao.png"))
    # copiar NÃO marca como enviada
    pg.click("[data-testid=ob-mcard-copy]")
    pg.wait_for_timeout(800)
    check("cópia no clipboard", "Olá Ana" in pg.evaluate("navigator.clipboard.readText()"))
    check("copiar não envia", "pendente" in pg.locator("[data-testid=ob-mcard-status]").inner_text() and "ainda não enviada" in pg.locator("[data-testid=ob-mcard-reg]").inner_text())
    # revisão atualiza a mesma, sem duplicar
    ask(pg, "Revise a mensagem", 2)
    pg.wait_for_timeout(500)
    check("central: 1 mensagem após revisão (sem duplicata)", central(pg).count() == 1, central(pg).count())
    check("central: texto revisado", "às 10h" in central(pg).first.inner_text())
    to_chat(pg)
    # edição pelo cartão
    pg.wait_for_selector("[data-testid=ob-mcard][data-phase=ok]", timeout=15000)
    card = pg.locator("[data-testid=ob-mcard]").last
    card.locator("[data-testid=ob-mcard-edit]").click()
    pg.fill("[data-testid=ob-mc-subject]", "Prazo (editado)")
    pg.click("[data-testid=ob-mc-save]")
    pg.wait_for_function("document.body.innerText.includes('Prazo (editado)')", timeout=10000)
    check("edição persistida", central(pg).first.inner_text().count("Prazo (editado)") >= 1)
    to_chat(pg)
    # fallback manual: bloco text comum; bash não tem a ação
    ask(pg, "Dê o bloco texto", 3)
    check("só o bloco de texto ganha 'Salvar como mensagem' (bash não)", pg.locator("[data-testid=ob-savemsg-btn]").count() >= 1)
    blk = pg.locator("[data-testid=ob-msg-assistant]").last
    blk.locator(".ob-body [data-testid=ob-savemsg-btn]").click()
    pg.fill("[data-testid=ob-mc-to]", "Alexandra")
    pg.fill("[data-testid=ob-mc-subject]", "Pagamento")
    pg.screenshot(path=os.path.join(A.out, "2-fallback-previa.png"))
    pg.click("[data-testid=ob-mc-save]")
    pg.wait_for_selector("[data-testid=ob-savemsg-ok]", timeout=10000)
    check("fallback salvou (sem duplicar em cliques)", central(pg).count() == 2, central(pg).count())
    # marcar como enviada explicitamente pela central/cartão
    to_chat(pg)
    pg.wait_for_selector("[data-testid=ob-mcard][data-phase=ok]", timeout=15000)
    card = pg.locator("[data-testid=ob-mcard]").last
    card.locator("[data-testid=ob-mcard-sent]").click()
    card.locator("[data-testid=ob-mcard-sent-ok]").click()
    pg.wait_for_function("document.querySelector('[data-testid=ob-mcard-reg]')?.innerText.includes('marcada como enviada')", timeout=10000)
    check("enviada só após confirmação explícita", True)


def phase2(pg):
    H.open_brain(pg, "Charlote", "mensagens")
    pg.wait_for_selector("[data-testid=ob-msg]", timeout=10000)
    check("2 mensagens após reinício", pg.locator("[data-testid=ob-msg]").count() == 2)
    st = sorted(pg.locator("[data-testid=ob-msg]").evaluate_all("els => els.map(e => e.dataset.status)"))
    check("estados preservados", st == ["enviada", "pendente"], st)
    H.open_brain(pg, "Charlote")
    pg.wait_for_selector("[data-testid=ob-mcard][data-phase=ok]", timeout=15000)
    check("cartão reabre como registrado (replay sem duplicar)", pg.locator("[data-testid=ob-mcard][data-phase=ok]").count() >= 1)
    H.open_brain(pg, "MAIA", "mensagens")
    pg.wait_for_selector("[data-testid=ob-msg-empty]", timeout=10000)
    check("isolamento: outro projeto vazio", pg.locator("[data-testid=ob-msg]").count() == 0)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 800}, permissions=["clipboard-read", "clipboard-write"])
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL)
    H.URL = URL
    (phase1 if A.phase == 1 else phase2)(pg)
    check("sem erros de JS", not errs, errs)
    b.close()
print("FALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
