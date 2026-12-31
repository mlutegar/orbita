"""P10.1.48 - E2E: "Não esperar esta tarefa" no cartão (390x844) e na barra "Em segundo plano" (1280). Servidor: scripts/p10145_server.py."""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _orbita_nav import click_brain  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8871)
ap.add_argument("--data", required=True)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}"
HDR = {"Content-Type": "application/json", "Cookie": "sid=p1011token"}
WAIT, FINAL = "Aguardo a suíte em segundo plano.", "Relatório final do P10.1.45: suíte passou."
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def http(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=HDR, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def sim(act, **b):
    return http(f"/__sim/{act}", b)[1]


def sent():
    return http("/__sim/state")[1]["sent"]


def wait(fn, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        time.sleep(0.25)
    return False


def open_app(browser, vp):
    pg = browser.new_context(viewport=vp, service_workers="block").new_page()
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(f"{BASE}/?t=p1011token")
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)
    click_brain(pg, "Ginasio Brain")
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=20000)
    return pg


def say(pg, text, n):
    pg.fill("[data-testid=ob-input]", text)
    pg.click("[data-testid=ob-send]")
    pg.wait_for_function("n => document.querySelectorAll('[data-testid=ob-pdraft-exec]').length >= n", arg=n, timeout=40000)
    pg.wait_for_timeout(500)


def execute(pg, idx):
    pg.locator("[data-testid=ob-pdraft-exec]").nth(idx).click()
    pg.wait_for_selector("[data-testid=ob-exec-dialog]")
    pg.click("[data-testid=ob-exec-go]")


def close_dialog(pg):
    if pg.locator("[data-testid=ob-exec-close]").count():
        pg.click("[data-testid=ob-exec-close]")


def back(pg):
    """Outra janela abrindo uma aba pode levar esta para o chat (comportamento existente): volta ao Brain."""
    if not pg.locator("[data-testid=obrain-screen].on").count():
        click_brain(pg, "Ginasio Brain")
        pg.wait_for_timeout(800)


def card(pg, nth=-1):
    return pg.locator("[data-testid=ob-xrun]").nth(nth)


def card_state(pg, nth=-1):
    return card(pg, nth).get_attribute("data-state", timeout=2000)


def bg_status(key):
    return [(t["id"], t["status"], t["ignored"]) for t in http("/api/bg_tasks?key=" + urllib.request.quote(key))[1]["tasks"]]


def waiting_run(pg, idx, n):
    execute(pg, idx)
    check("prompt enviado", wait(lambda: len(sent()) == n))
    close_dialog(pg)
    key = sent()[-1]["key"]
    sim("bgstart", key=key)
    sim("text", key=key, text=WAIT)
    sim("finish", key=key, result=WAIT)
    return key


def confirm(pg, yes=True):
    pg.get_by_role("button", name="Não esperar" if yes else "Cancelar", exact=True).click()


def done_ok(tag, pg, key):
    check(f"{tag}: concluído", wait(lambda: card_state(pg) == "completed"), card_state(pg))
    note = card(pg).locator("[data-testid=ob-xbg-ignored]")
    check(f"{tag}: nota de tarefa ainda ativa", wait(lambda: "ainda ativa" in note.inner_text(timeout=1000), 10))
    check(f"{tag}: processo não encerrado", bg_status(key) == [("bg1", "running", True)], str(bg_status(key)))
    rep = http(f"/api/obrain/prompts/runs/report?run_id={card(pg).get_attribute('data-run')}")[1].get("report") or {}
    check(f"{tag}: relatório = última resposta final", rep.get("report_text") == WAIT, str(rep.get("report_text")))


def no_hscroll(tag, pg):
    check(f"{tag}: sem rolagem horizontal", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))


with sync_playwright() as p:
    b = p.chromium.launch()
    pc = open_app(b, {"width": 1280, "height": 860})
    say(pc, "gere o prompt [[PROMPT]]", 1)
    key = waiting_run(pc, 0, 1)
    phone = open_app(b, {"width": 390, "height": 844})
    btn = card(phone).locator("[data-testid=ob-xbg-ignore]")
    check("390: botão no cartão", wait(lambda: card_state(phone) == "waiting_bg" and btn.count() == 1), card_state(phone))
    btn.scroll_into_view_if_needed()
    no_hscroll("390", phone)
    phone.screenshot(path=os.path.join(A.out, "01-botao-390.png"))
    btn.click()
    phone.screenshot(path=os.path.join(A.out, "02-confirmacao-390.png"))
    confirm(phone, False)
    phone.wait_for_timeout(3000)
    check("cancelar não muda nada", card_state(phone) == "waiting_bg" and bg_status(key) == [("bg1", "running", False)])
    btn.click()
    confirm(phone)
    done_ok("390", phone, key)
    card(phone).scroll_into_view_if_needed()
    phone.screenshot(path=os.path.join(A.out, "03-concluido-390.png"))

    back(pc)
    say(pc, "gere outro prompt [[PROMPT]]", 2)
    key2 = waiting_run(pc, -1, 2)
    check("1280: cartão aguardando com botão", wait(lambda: card_state(pc) == "waiting_bg" and card(pc).locator("[data-testid=ob-xbg-ignore]").count() == 1), card_state(pc))
    card(pc).locator("[data-testid=ob-xopen-tab]").click()
    bar = pc.locator("[data-testid=bg-ignore]")
    check("1280: botão na barra Em segundo plano", wait(lambda: bar.count() == 1))
    pc.screenshot(path=os.path.join(A.out, "04-barra-1280.png"))
    bar.click()
    confirm(pc)
    check("1280: botão some e tarefa segue na barra", wait(lambda: bar.count() == 0 and "não esperada" in pc.locator("[data-testid=bg-bar]").inner_text()))
    back(pc)
    done_ok("1280", pc, key2)
    no_hscroll("1280", pc)
    card(pc).scroll_into_view_if_needed()
    pc.screenshot(path=os.path.join(A.out, "05-concluido-1280.png"))
    for name, pg in (("pc", pc), ("390", phone)):
        check(f"sem erro de página ({name})", not pg.errors, str(pg.errors[:3]))
    b.close()

print("FALHAS:", len(fails), fails)
