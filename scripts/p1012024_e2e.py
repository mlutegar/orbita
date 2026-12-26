"""P10.1.24.1 - E2E (Playwright) da integração P10.1.20 (continuidade) + P10.1.24 (central/encerramento). Backend REAL + executor SIMULADO
(scripts/p10112_server.py) + Brain com CLI FALSO. Nenhuma IA real. Dados sintéticos.

  python scripts/p10112_server.py --port 8851 --data C:\\tmp\\p1012024data
  python scripts/p1012024_e2e.py --out <pasta> --port 8851 --data C:\\tmp\\p1012024data [--phase 1|2]
fase 1: fluxo completo; fase 2 (após reiniciar o servidor com a MESMA pasta de dados): persistência.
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
ap.add_argument("--port", type=int, default=8851)
ap.add_argument("--data", required=True)
ap.add_argument("--phase", type=int, default=1)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}"
URL = f"{BASE}/?t=p1011token"
H = {"Content-Type": "application/json", "Cookie": "sid=p1011token"}
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def call(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=H, method="POST" if body is not None else "GET")
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


sim = lambda act, **b: call(f"/__sim/{act}", b)  # noqa: E731
sent = lambda: call("/__sim/state")["sent"]  # noqa: E731
PROJ = A.data.rstrip("\\/") + "_proj/"
runs = lambda: call("/api/obrain/prompts/runs?project=" + PROJ + "Ginasio")  # noqa: E731


def goto_app(pg):
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)


def brain(pg, label="Ginasio Brain"):
    click_brain(pg, label)
    pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=15000)


def wait_reply(pg, n, timeout=40000):
    pg.wait_for_function("n => document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= n && !document.querySelector('[data-testid=ob-thinking]') "
                         "&& ![...document.querySelectorAll('[data-testid=ob-msg-assistant] .ob-caret')].length", arg=n, timeout=timeout)
    pg.wait_for_timeout(500)


def say(pg, text, n):
    pg.fill("[data-testid=ob-input]", text)
    pg.click("[data-testid=ob-send]")
    wait_reply(pg, n)


def life(pg):
    return pg.locator("[data-testid=ob-prompt-item]").first.get_attribute("data-life")


def ensure_brain(pg):
    if not pg.evaluate("!!document.querySelector('[data-testid=obrain-screen].on')"):
        brain(pg)


def prompts_tab(pg):
    ensure_brain(pg)
    pg.evaluate("document.querySelector('[data-testid=ob-tab-prompts]')?.click() || (()=>{const s=document.querySelector('[data-testid=ob-tabs-select]'); s.value='prompts'; s.dispatchEvent(new Event('change',{bubbles:true}))})()")
    pg.wait_for_selector("[data-testid=ob-prompts]", timeout=10000)
    pg.wait_for_selector("[data-testid=ob-prompt-item]", timeout=10000)


def chat_tab(pg):
    ensure_brain(pg)
    pg.evaluate("document.querySelector('[data-testid=ob-tab-chat]')?.click()")
    pg.wait_for_selector("[data-testid=ob-input]", timeout=10000)


def wait_life(pg, want, timeout=15000):
    pg.wait_for_function("w => document.querySelector('[data-testid=ob-prompt-item]')?.getAttribute('data-life') === w", arg=want, timeout=timeout)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 860}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    dialogs = []
    page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
    goto_app(page)

    if A.phase == 2:
        brain(page)
        prompts_tab(page)
        r = runs()["runs"]
        check("fase 2: encerramento persistiu após reiniciar o servidor (closed_at gravado)", any(x.get("closed_at") for x in r), str([(x["attempt"], x["kind"], bool(x.get("closed_at"))) for x in r]))
        check("fase 2: central mostra 'closed' após reinício", life(page) == "closed", life(page))
        n0 = len(sent())
        page.locator("[data-testid=ob-prompt-reopen]").first.click()
        wait_life(page, "completed" if False else life(page) if False else "report_received", 20000) if False else page.wait_for_timeout(1500)
        check("fase 2: reabrir após reinício não reexecuta", len(sent()) == n0)
        check("fase 2: sem erros de página", not errors, str(errors))
        b.close()
        print("FALHAS:", fails or "nenhuma")
        sys.exit(1 if fails else 0)

    brain(page)
    say(page, "gere o prompt [[PROMPT]]", 1)
    page.wait_for_selector("[data-testid=ob-pdraft]")
    code = page.locator("[data-testid=ob-pdraft]").first.get_attribute("data-code")
    check("prompt registrado", bool(code), code)

    # ── ciclo: executar (manual) → agente responde → processo concluído ──
    page.click("[data-testid=ob-pdraft-exec]")
    page.wait_for_selector("[data-testid=ob-exec-dialog]")
    page.click("[data-testid=ob-exec-go]")
    page.wait_for_selector("[data-testid=ob-exec-ok]", timeout=30000)
    page.click("[data-testid=ob-exec-close]")
    page.wait_for_function("() => !document.querySelector('[data-testid=ob-exec-dialog]')")
    page.wait_for_timeout(800)
    sim("text", text="Trabalhando no prompt.")
    sim("finish", result="Implementado. Testes verdes.")
    page.wait_for_selector("[data-testid=ob-xrun][data-state=completed]", timeout=20000)
    check("cartão da conversa tem 'Encerrar prompt'", page.locator("[data-testid=ob-pdraft] [data-testid=ob-prompt-close]").count() == 1)
    n_exec = len(sent())
    check("uma única execução enviada", n_exec == 1, str(n_exec))

    # ── central ──
    prompts_tab(page)
    check("central: estado 'relatório recebido' (processo concluído ≠ resolvido)", life(page) == "report_received", life(page))
    check("central: contadores/filtros por estado", page.locator("[data-testid=ob-life-filters]").count() == 1 and page.locator("[data-testid=ob-life-attention]").count() == 1)
    page.screenshot(path=os.path.join(A.out, "central-desktop.png"))

    # ── continuidade (P10.1.20) com a aba aberta ──
    chat_tab(page)
    say(page, f"continue [[CONT {code}]]", 2)
    page.wait_for_selector("[data-testid=ob-fu]", timeout=15000)
    page.wait_for_selector("[data-testid=ob-fu-send]:not([disabled])", timeout=15000)
    check("continuidade: destino = aba existente, nada enviado sem clique", len(sent()) == n_exec)
    page.dblclick("[data-testid=ob-fu-send]")                        # clique duplicado
    page.wait_for_function("n => fetch('/__sim/state',{credentials:'include'}).then(r=>r.json()).then(j=>j.sent.length>=n)", arg=n_exec + 1, timeout=20000) if False else page.wait_for_timeout(2500)
    check("clique duplicado envia UMA vez", len(sent()) == n_exec + 1, str(len(sent())))
    check("continuidade vai à MESMA aba/sessão", sent()[-1]["key"] == sent()[0]["key"])
    prompts_tab(page)
    check("central: continuidade em andamento aparece como executando/enviado", life(page) in ("running", "sent"), life(page))

    # ── encerrar com execução ativa: pede confirmação e registra cancelamento ──
    dialogs.clear()
    page.locator("[data-testid=ob-prompt-close]").first.click()
    page.wait_for_function("() => document.querySelector('[data-testid=ob-prompt-item]')?.getAttribute('data-life') === 'closed'", timeout=15000)
    check("encerrar execução ativa pediu confirmação", len(dialogs) == 1 and "interrompida" in dialogs[0], str(dialogs))
    r = runs()["runs"][-1]
    check("execução ativa foi registrada como cancelada (não como sucesso)", r["outcome"] == "cancelled" and r["closed_at"], f"{r['outcome']} {r['kind']}")
    check("exec original preservada (relatório/estado)", runs()["runs"][0]["outcome"] == "done" and runs()["runs"][0]["has_report"])
    check("nada novo foi enviado ao encerrar", len(sent()) == n_exec + 1)
    tabs_open = call("/__sim/state")["tabs"]
    check("só a aba técnica foi fechada", not any("ginasio" in t.lower() for t in tabs_open), str(tabs_open))
    check("sessão preservada em 'fechadas' (reabrível)", any("ginasio" in (c.get("path") or "").lower() or "ginasio" in c.get("key", "").lower() for c in call("/api/closed")["items"]))

    # ── continuidade com aba fechada: reabre a mesma sessão, só com clique ──
    chat_tab(page)
    say(page, f"de novo [[CONT {code}]]", 3)
    page.wait_for_selector("[data-testid=ob-fu]:last-of-type, [data-testid=ob-fu]", timeout=15000)
    fu = page.locator("[data-testid=ob-fu]").last
    page.wait_for_function("() => /Fechada/.test([...document.querySelectorAll('[data-testid=ob-fu-tab]')].pop()?.textContent || '')", timeout=15000)
    check("continuidade vê a aba como fechada", True)
    n_before = len(sent())
    fu.locator("[data-testid=ob-fu-send]").click()
    page.wait_for_timeout(4000)
    check("enviar reabre a mesma sessão e envia 1 vez", len(sent()) == n_before + 1 and sent()[-1]["key"] == sent()[0]["key"], str(len(sent())))
    sim("text", text="Resposta da continuidade.")
    sim("finish", result="Pendência: nenhuma. Tudo conferido.")
    page.wait_for_timeout(2500)
    # retorno automático ao Brain / relatório do follow-up
    r = runs()["runs"][-1]
    check("retorno da continuidade registrado (processo concluído, relatório disponível)", r["kind"] == "followup" and r["outcome"] == "done", f"{r['kind']} {r['outcome']} {r['report_state']}")

    # ── encerrar (inativo, sem confirmação) / reabrir / não reexecuta ──
    prompts_tab(page)
    dialogs.clear()
    page.locator("[data-testid=ob-prompt-close]").first.click()
    wait_life(page, "closed")
    check("encerrar prompt já concluído não pede confirmação", dialogs == [])
    n0 = len(sent())
    page.locator("[data-testid=ob-prompt-reopen]").first.click()
    page.wait_for_timeout(3000)
    check("reabrir: prompt volta a aberto (não 'encerrado')", life(page) != "closed", life(page))
    check("reabrir NÃO reexecuta nem envia", len(sent()) == n0)
    check("reabrir retomou a aba técnica", any("ginasio" in t.lower() for t in call("/__sim/state")["tabs"]))
    page.screenshot(path=os.path.join(A.out, "central-reaberto.png"))

    # ── isolamento entre projetos ──
    check("projeto Charlote não vê execuções do Ginasio", call("/api/obrain/prompts/runs?project=" + PROJ + "Charlote")["runs"] == [])

    # ── deixa encerrado para a fase 2 (persistência) ──
    page.locator("[data-testid=ob-prompt-close]").first.click()
    wait_life(page, "closed")

    # ── mobile ──
    m = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, permissions=["clipboard-read", "clipboard-write"])
    mp = m.new_page()
    mp.on("pageerror", lambda e: errors.append(str(e)))
    goto_app(mp)
    mp.wait_for_timeout(500)
    NB = "[data-testid=mode-brain]:visible"
    if mp.locator(NB).count() == 0:
        mp.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
        mp.wait_for_timeout(600)
    mp.locator(NB).first.click()
    try:
        mp.wait_for_selector("[data-testid=ob-picker]", timeout=4000)
        mp.locator("[data-testid=ob-picker-item]", has_text="Ginasio").click()
    except Exception:
        pass
    mp.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    mp.evaluate("(()=>{const s=document.querySelector('[data-testid=ob-tabs-select]'); if(s){s.value='prompts'; s.dispatchEvent(new Event('change',{bubbles:true}))}})()")
    mp.wait_for_selector("[data-testid=ob-prompt-item]", timeout=15000)
    check("mobile: card da central visível com estado e ação", mp.locator("[data-testid=ob-life-badge]").first.is_visible() and mp.locator("[data-testid=ob-prompt-reopen]").first.is_visible())
    ov = mp.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    check("mobile: sem rolagem horizontal", ov <= 1, str(ov))
    mp.screenshot(path=os.path.join(A.out, "central-mobile.png"))
    check("sem erros de página", not errors, str(errors))
    b.close()
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
