"""P10.1.12.1 - E2E (Playwright): falha de análise, reanálise sem reexecutar, persistência, duas janelas, 5 larguras x 2 temas, teclado virtual simulado,
histórico longo e composer fixo. Backend REAL + executor SIMULADO + Brain com CLI FALSO (limite de uso simulado por arquivo). Nenhuma IA real.

  python scripts/p10112_server.py --port 8821 --data C:\\tmp\\p101121data
  python scripts/p101121_e2e.py --out <pasta> --port 8821 --data C:\\tmp\\p101121data
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import json
import os
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8821)
ap.add_argument("--data", required=True)
ap.add_argument("--shots", action="store_true")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}"
URL = f"{BASE}/?t=p1011token"
FLAGS = os.path.join(A.data, "fakehome")
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def flag(name, on):
    os.makedirs(FLAGS, exist_ok=True)
    f = os.path.join(FLAGS, name)
    if on:
        open(f, "w").write("1")
    elif os.path.exists(f):
        os.remove(f)


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "Cookie": "sid=p1011token"}, method=method)
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


def sim(act, **body):
    return call("POST", f"/__sim/{act}", body)


def sent():
    return call("GET", "/__sim/state")["sent"]


def goto_app(pg):
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)


def brain(pg, label):
    click_brain(pg, label)
    pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=15000)


def wait_reply(pg, n, timeout=40000):
    pg.wait_for_function("n => document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= n && !document.querySelector('[data-testid=ob-thinking]') "
                         "&& ![...document.querySelectorAll('[data-testid=ob-msg-assistant] .ob-caret')].length", arg=n, timeout=timeout)
    pg.wait_for_timeout(300)


def say(pg, text, n):
    pg.fill("[data-testid=ob-input]", text)
    pg.click("[data-testid=ob-send]")
    wait_reply(pg, n)


def report_attr(pg):
    return pg.locator("[data-testid=ob-xrun-pending], [data-testid=ob-xrun]").first.get_attribute("data-report")


def users_with(pg, needle):
    return [m for m in pg.locator("[data-testid=ob-msg-user]").all_inner_texts() if needle in m]


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 860})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    flag("force_limit", False)
    goto_app(page)
    brain(page, "Ginasio Brain")

    # histórico longo (composer fixo é verificado com ele)
    for i in range(1, 9):
        say(page, f"mensagem de histórico {i} " + "texto longo " * 12, i)
    say(page, "gere o prompt [[PROMPT]]", 9)
    page.wait_for_selector("[data-testid=ob-pdraft]")
    page.click("[data-testid=ob-pdraft-exec]")
    page.wait_for_selector("[data-testid=ob-exec-dialog]")
    page.click("[data-testid=ob-ret-review]")
    page.click("[data-testid=ob-exec-go]")
    page.wait_for_selector("[data-testid=ob-exec-ok]", timeout=20000)
    for _ in range(40):
        if len(sent()) >= 1:
            break
        page.wait_for_timeout(250)
    check("execução técnica iniciada UMA vez", len(sent()) == 1)
    sim("text", text="Trabalhando…")
    sim("finish", result="## Relatório final\n- 12 testes passaram\n- commit abc1234")
    page.wait_for_selector("[data-testid=ob-xpending]", timeout=20000)
    check("resultado aguardando confirmação", report_attr(page) == "pending_review")
    proj = sent()[0]["path"]

    # ── falha de análise (limite de uso simulado) ──
    flag("force_limit", True)
    page.locator("[data-testid=ob-xpending] [data-testid=ob-xrep-open]").click()
    page.wait_for_selector("[data-testid=ob-xrep-forward]")
    page.click("[data-testid=ob-xrep-forward]")
    page.wait_for_function("document.querySelector('[data-testid=ob-xrun-pending]')?.dataset.report === 'analysis_failed'", timeout=40000)
    check("falha da análise é mostrada como falha (não como 'encaminhado')", "Falha ao analisar" in page.locator("[data-testid=ob-xreport-state]").first.inner_text())
    txt = page.locator("[data-testid=ob-xanalysis-err]").inner_text()
    check("erro claro: limite de uso, relatório e execução preservados", "Limite de uso" in txt and "preservados" in txt and "não é executado outra vez" in txt, txt[:140])
    check("botão 'Tentar analisar novamente' disponível", page.locator("[data-testid=ob-xretry]").count() == 1)
    runs = call("GET", "/api/obrain/prompts/runs?project=" + urllib.request.quote(proj))["runs"]
    check("execução técnica intacta (1 execução, desfecho 'done')", len(runs) == 1 and runs[0]["outcome"] == "done" and len(sent()) == 1)
    page.screenshot(path=os.path.join(A.out, "falha-analise.png")) if A.shots else None

    # ── persiste: recarregar o app ──
    page.reload()
    page.wait_for_selector("#screens")
    page.wait_for_timeout(1200)
    brain(page, "Ginasio Brain")
    page.wait_for_selector("[data-testid=ob-xrun-pending]", timeout=15000)
    check("após recarregar, a falha e o botão de nova análise continuam", report_attr(page) == "analysis_failed" and page.locator("[data-testid=ob-xretry]").count() == 1)
    check("nada foi reexecutado ao recarregar", len(sent()) == 1)

    # ── matriz de larguras x temas, teclado virtual e composer fixo (estado de falha na tela) ──
    for w, h in ((320, 640), (390, 800), (430, 900), (768, 1024), (1280, 860)):
        for theme in ("dark", "light"):
            page.set_viewport_size({"width": w, "height": h})
            page.evaluate("t => document.body.classList.toggle('light', t === 'light')", theme)
            page.wait_for_timeout(250)
            ov = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
            comp = page.evaluate("(() => { const e = document.querySelector('[data-testid=ob-composer]'); const r = e.getBoundingClientRect(); return [r.top, r.bottom, window.innerHeight, r.width, window.innerWidth] })()")
            check(f"{w}px/{theme}: sem rolagem horizontal", ov[0] <= ov[1] + 1, str(ov))
            check(f"{w}px/{theme}: composer visível dentro da tela", 0 <= comp[0] and comp[1] <= comp[2] + 1 and comp[3] <= comp[4] + 1, str(comp))
            page.evaluate("document.querySelector('[data-testid=ob-xretry]').scrollIntoView({block:'center'})")
            bb = page.locator("[data-testid=ob-xretry]").bounding_box()
            check(f"{w}px/{theme}: botão de nova análise visível e tocável", bb and bb["height"] >= 32 and bb["x"] >= -1 and bb["x"] + bb["width"] <= w + 1, str(bb))
            if A.shots and w in (390, 1280):
                page.screenshot(path=os.path.join(A.out, f"falha-{w}-{theme}.png"))
    page.evaluate("document.body.classList.remove('light')")
    # teclado virtual simulado: viewport baixo com o campo em foco
    page.set_viewport_size({"width": 390, "height": 360})
    page.click("[data-testid=ob-input]")
    page.wait_for_timeout(300)
    comp = page.evaluate("(() => { const r = document.querySelector('[data-testid=ob-composer]').getBoundingClientRect(); return [r.top, r.bottom, window.innerHeight] })()")
    check("teclado virtual simulado (390x360): composer continua visível", comp[0] >= 0 and comp[1] <= comp[2] + 1, str(comp))
    page.evaluate("document.querySelector('[data-testid=ob-thread], .ob-thread, [data-testid=ob-msgs]')?.scrollTo(0, 0)")
    page.wait_for_timeout(200)
    comp2 = page.evaluate("(() => { const r = document.querySelector('[data-testid=ob-composer]').getBoundingClientRect(); return [r.top, r.bottom, window.innerHeight] })()")
    check("rolando o histórico longo, o composer não sai do lugar", abs(comp2[1] - comp[1]) < 2, f"{comp} {comp2}")
    page.set_viewport_size({"width": 1280, "height": 860})

    # ── duas janelas clicam em 'Tentar analisar novamente' ao mesmo tempo ──
    p2 = ctx.new_page()
    goto_app(p2)
    brain(p2, "Ginasio Brain")
    p2.wait_for_selector("[data-testid=ob-xretry]", timeout=15000)
    check("segunda janela vê a mesma falha", report_attr(p2) == "analysis_failed")
    flag("force_limit", False)                                  # o limite de uso passou
    page.evaluate("window.scrollTo(0,0)")
    page.locator("[data-testid=ob-xretry]").evaluate("e => e.click()")
    p2.locator("[data-testid=ob-xretry]").evaluate("e => e.click()")
    page.wait_for_function("document.querySelector('[data-testid=ob-xrun]')?.dataset.report === 'analyzed'", timeout=60000)
    p2.wait_for_function("document.querySelector('[data-testid=ob-xrun]')?.dataset.report === 'analyzed'", timeout=30000)
    page.wait_for_timeout(500)
    runs = call("GET", "/api/obrain/prompts/runs?project=" + urllib.request.quote(proj))["runs"]
    att = call("GET", "/api/obrain/prompts/runs/report/attempts?run_id=" + runs[0]["id"])["attempts"]
    check("duas janelas, uma única reanálise (2 tentativas no total, 1 enviada ao Brain na reanálise)", runs[0]["analysis_attempts"] == 2 and [a["state"] for a in att] == ["failed", "analyzed"], str(att and [a["state"] for a in att]))
    page.reload(); page.wait_for_selector("#screens"); page.wait_for_timeout(1200); brain(page, "Ginasio Brain")
    n_rel = len(users_with(page, "RELATÓRIO DE EXECUÇÃO"))
    check("no Brain: 2 mensagens de relatório (a original com falha e a reanálise), nenhuma duplicada", n_rel == 2, str(n_rel))
    check("a execução técnica NUNCA foi repetida", len(sent()) == 1 and runs[0]["outcome"] == "done" and len(runs) == 1)
    check("após analisar, o botão de nova análise some", page.locator("[data-testid=ob-xretry]").count() == 0)
    page.locator("[data-testid=ob-xrep-open]").first.click()
    page.wait_for_selector("[data-testid=ob-xattempts]", timeout=10000)
    items = page.locator("[data-testid=ob-xattempts] li").all_inner_texts()
    check("histórico das tentativas visível (1 falhou, 2 analisada)", len(items) == 2 and "falhou" in items[0] and "analisada" in items[1], str(items))
    check("relatório original preservado após a reanálise", "12 testes passaram" in page.locator("[data-testid=ob-xrep-view]").inner_text())
    p2.close()
    check("sem erros de página (JS)", not errors, str(errors)[:200])
    b.close()

print("\nFALHAS:" if fails else "\nTUDO OK", fails)
sys.exit(1 if fails else 0)
