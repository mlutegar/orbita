"""P10.1.45 - E2E (Playwright): trabalho pendente não conclui nem fecha; envio com prazo; "Tentar de novo" sem duplicar (duas janelas, uma 390x844).

  python scripts/p10145_server.py --port 8871 --data C:\\tmp\\p10145data
  python scripts/p10145_e2e.py --out <pasta> --port 8871 --data C:\\tmp\\p10145data
"""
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


with sync_playwright() as p:
    b = p.chromium.launch()
    pc = open_app(b, {"width": 1280, "height": 860})
    say(pc, "gere o prompt [[PROMPT]]", 1)

    # 1) turno termina com tarefa em segundo plano
    execute(pc, 0)
    check("prompt enviado uma vez", wait(lambda: len(sent()) == 1))
    close_dialog(pc)
    key = sent()[0]["key"]
    sim("bgstart", key=key)
    sim("text", key=key, text=WAIT)
    sim("finish", key=key, result=WAIT)
    check("cartão: Aguardando tarefa em segundo plano (não concluído)", wait(lambda: card_state(pc) == "waiting_bg"), card_state(pc))
    check("mostra qual tarefa", wait(lambda: "Suíte completa" in card(pc).inner_text(), 10))
    check("sem relatório capturado", pc.locator("[data-testid=ob-xreport]").count() == 0)
    pc.screenshot(path=os.path.join(A.out, "01-aguardando-pc.png"))
    phone = open_app(b, {"width": 390, "height": 844})
    check("390x844: mesmo estado", wait(lambda: card_state(phone) == "waiting_bg"), card_state(phone))
    card(phone).scroll_into_view_if_needed()
    phone.screenshot(path=os.path.join(A.out, "02-aguardando-390.png"))
    check("390x844: sem rolagem horizontal", phone.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
    code, body = http("/api/close", {"key": key})
    check("fechar pede confirmação (409 work_pending)", code == 409 and body.get("code") == "work_pending", f"{code} {body}")

    # 2) notificação -> turno automático -> resposta final
    sim("bgend", key=key)
    sim("text", key=key, text=FINAL)
    sim("finish", key=key, result=FINAL)
    check("concluído depois da resposta final", wait(lambda: card_state(pc) == "completed"), card_state(pc))
    check("390x844 acompanha", wait(lambda: card_state(phone) == "completed"), card_state(phone))
    run_id = card(pc).get_attribute("data-run")
    rep = http(f"/api/obrain/prompts/runs/report?run_id={run_id}")[1].get("report") or {}
    check("relatório = última resposta final", rep.get("report_text") == FINAL, str(rep.get("report_text")))
    check("botão Recuperar relatório disponível", card(pc).locator("[data-testid=ob-xrecover]").count() == 1)

    # 3) abertura que trava (P27 #1): o navegador nunca confirma; o servidor falha no prazo
    pc.route(lambda u: "prompts/exec/opened" in u, lambda route: None)
    say(pc, "gere outro prompt [[PROMPT]]", 2)
    n0 = len(sent())
    execute(pc, -1)
    t0 = time.time()
    check("antes do prazo nunca mostra Iniciando", wait(lambda: card_state(phone) == "prepared", 8), card_state(phone))
    check("sem cronômetro para não enviada", card(phone).locator("[data-testid=ob-xtime]").count() == 0)
    check("Falhou antes de começar dentro do prazo", wait(lambda: card_state(phone) == "failed", 25), f"{card_state(phone)} {time.time() - t0:.0f}s")
    txt = card(phone).inner_text()
    check("rótulo e causa", "Falhou antes de começar" in txt and "Nada foi executado" in txt, txt[:300])
    check("nada enviado", len(sent()) == n0)
    failed_id = card(phone).get_attribute("data-run")
    runs = http("/api/obrain/prompts/runs?project=" + urllib.request.quote(sent()[0]["path"]))[1].get("runs") or []
    r = next((x for x in runs if x["id"] == failed_id), {})
    check("lista/inventário com o mesmo estado", (r.get("real") or {}).get("label") == "Falhou antes de começar", str(r.get("real")))
    back(phone)
    card(phone).scroll_into_view_if_needed()
    phone.screenshot(path=os.path.join(A.out, "03-falhou-390.png"))

    # 4) Tentar de novo: duplo toque no celular + clique na outra janela -> UMA execução
    pc.unroute_all(behavior="ignoreErrors")
    pc2 = open_app(b, {"width": 1280, "height": 860})
    check("outra janela vê a falha", wait(lambda: card_state(pc2) == "failed"), card_state(pc2))
    back(phone)
    back(pc2)
    phone.locator("[data-testid=ob-xretry-send]").last.dblclick()
    try:
        pc2.locator("[data-testid=ob-xretry-send]").last.click(timeout=1500)
    except Exception:
        pass                                   # o botão já sumiu nesta janela: também não duplica
    check("tentativa enviada", wait(lambda: len(sent()) == n0 + 1))
    time.sleep(3)
    check("uma única execução nova", len(sent()) == n0 + 1, str(len(sent()) - n0))
    sim("finish", key=sent()[-1]["key"], result="feito")

    # 5) falha no envio (Claude Code não iniciou) aparece com causa
    back(pc)
    close_dialog(pc)
    sim("mode", open="noclient")
    say(pc, "gere mais um prompt [[PROMPT]]", 3)
    n1 = len(sent())
    execute(pc, -1)
    check("falha no envio -> Falhou antes de começar", wait(lambda: card_state(pc) == "failed", 25), card_state(pc))
    check("causa: Claude Code não iniciou", wait(lambda: "Claude Code não iniciou" in card(pc).inner_text(), 10), card(pc).inner_text()[:300])
    check("nada enviado ao agente", len(sent()) == n1)
    sim("mode", open="ok")
    pc.screenshot(path=os.path.join(A.out, "04-falha-envio-pc.png"))
    for name, pg in (("pc", pc), ("390", phone), ("pc2", pc2)):
        check(f"sem erro de página ({name})", not pg.errors, str(pg.errors[:3]))
    b.close()

print("FALHAS:", len(fails), fails)
sys.exit(1 if fails else 0)
