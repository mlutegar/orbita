"""P10.1.7 - E2E (Playwright): barra lateral única com BRAINS, Brain sem aba, instruções, cartão de prompt, execução por clique
(aba SIMULADA), relatório de volta ao Brain, mobile e múltiplas janelas. Backend REAL + CLI FALSO + abas simuladas (nenhuma IA real).

  python scripts/p1017_server.py --port 8817 --data C:\\tmp\\p1017data
  python scripts/p1017_e2e.py --out docs/brain/p10-1-7-prints --port 8817 --data C:\\tmp\\p1017data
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
ap.add_argument("--port", type=int, default=8817)
ap.add_argument("--data", required=True)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p1011token"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(page, name):
    page.screenshot(path=os.path.join(A.out, name + ".png"))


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
    pg.wait_for_timeout(500)


def say(pg, text, n):
    pg.fill("[data-testid=ob-input]", text)
    pg.click("[data-testid=ob-send]")
    wait_reply(pg, n)
    return pg.locator("[data-testid=ob-msg-assistant]").last.inner_text()


def sent_lines():
    p = os.path.join(A.data, "sent.jsonl")
    return [json.loads(x) for x in open(p, encoding="utf-8")] if os.path.exists(p) else []


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 860}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    goto_app(page)

    # 1) barra lateral única com BRAINS; sem segunda barra
    page.wait_for_selector("[data-testid=sb-brains]", timeout=15000)
    names = page.eval_on_selector_all("[data-testid=sb-brain]", "els => els.map(e => e.textContent.trim())")
    check("seção BRAINS lista global + todos os projetos (inclusive sem aba)", "Brain global" in names and any("Ginasio" in n for n in names) and any("Zeta" in n for n in names) and len(names) >= 8, str(names))
    shot(page, "01-barra-unica-brains")
    brain(page, "Ginasio Brain")
    check("sem segunda barra lateral do Brain", page.locator(".ob-side").count() == 0 and page.locator("[data-testid=ob-select]").count() == 0)
    check("título do Brain sem aba aberta", "Ginasio" in page.locator("[data-testid=ob-title]").inner_text())
    tabs_before = page.evaluate("fetch('/api/obrain/config',{credentials:'include'}).then(r=>r.json()).then(j=>j.projects.find(p=>p.name==='Ginasio').open_tab)")
    r1 = say(page, "olá, Brain do Ginasio", 1)
    check("conversa funciona sem aba de execução (Brain independente)", "[fake]" in r1 and tabs_before is False)
    shot(page, "02-brain-sem-aba")

    # 2) recolher/expandir BRAINS persiste; busca por nome
    page.click("[data-testid=sb-brains-toggle]")
    check("seção recolhida", page.locator("[data-testid=sb-brain]").count() == 0)
    page.reload(); page.wait_for_selector("[data-testid=sb-brains]", timeout=15000); page.wait_for_timeout(800)
    check("preferência de recolhimento persiste após recarregar", page.locator("[data-testid=sb-brain]").count() == 0)
    page.click("[data-testid=sb-brains-toggle]")
    page.wait_for_selector("[data-testid=sb-brain]")
    page.fill("[data-testid=sb-brains-q]", "zet")
    page.wait_for_timeout(300)
    only = page.eval_on_selector_all("[data-testid=sb-brain]", "els => els.map(e => e.textContent.trim())")
    check("busca de Brains pelo nome do projeto", len(only) == 1 and "Zeta" in only[0], str(only))
    page.fill("[data-testid=sb-brains-q]", "")
    brain(page, "Ginasio Brain")

    # 3) instruções globais + do projeto valem na PRÓXIMA mensagem, sem conversa nova
    page.click("[data-testid=ob-open-instr]")
    page.wait_for_selector("[data-testid=ob-instr-text-personal]")
    page.fill("[data-testid=ob-instr-text-personal]", "Regra pessoal MARCADOR-ALFA1.")
    page.click("[data-testid=ob-instr-save-personal]")
    page.fill("[data-testid=ob-instr-text-project]", "Regra do projeto MARCADOR-BETA2.")
    page.click("[data-testid=ob-instr-save-project]")
    page.wait_for_timeout(600)
    shot(page, "03-instrucoes")
    page.click("[data-testid=ob-instr-eff-btn]")
    page.wait_for_selector("[data-testid=ob-effective]")
    check("instruções efetivas mostram 4 níveis e precedência (P10.1.10)", page.locator("[data-testid=ob-layer]").count() == 4 and "Nível 2" in page.locator("[data-testid=ob-effective]").inner_text())
    shot(page, "04-instrucoes-efetivas")
    page.click("[data-testid=ob-tab-chat]")
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])")
    r2 = say(page, "ainda vale?", 2)
    check("instruções chegaram ao motor na próxima mensagem (sessão existente)", "MARCADOR-ALFA1" in r2 and "MARCADOR-BETA2" in r2, r2[-120:])
    page.click("[data-testid=ob-tab-instr]")
    page.wait_for_selector("[data-testid=ob-instr-text-personal]")
    page.fill("[data-testid=ob-instr-text-personal]", "Regra pessoal MARCADOR-GAMA3.")
    page.click("[data-testid=ob-instr-save-personal]")
    page.wait_for_timeout(500)
    page.click("[data-testid=ob-tab-chat]")
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])")
    r3 = say(page, "e agora?", 3)
    check("alteração posterior vale sem nova conversa", "MARCADOR-GAMA3" in r3 and "MARCADOR-ALFA1" not in r3)

    # 4) cartão de prompt: sem rolagem horizontal, texto preservado; execução por clique em aba simulada
    reply = say(page, "gere o prompt [[PROMPT]]", 4)
    page.wait_for_selector("[data-testid=ob-pdraft]")
    body = page.locator("[data-testid=ob-pdraft-body]").inner_text()
    ov = page.evaluate("(() => { const e = document.querySelector('[data-testid=ob-pdraft-body]'); return [e.scrollWidth, e.clientWidth] })()")
    check("prompt longo quebra linha (sem rolagem horizontal)", ov[0] <= ov[1] + 1, str(ov))
    check("texto do prompt preservado (indentação, linha longa)", "    Passo 1 (indentado)" in body and "x" * 220 in body and "  - item B" in body, repr(body[-120:]))
    shot(page, "05-cartao-de-prompt")
    page.click("[data-testid=ob-pdraft-exec]")
    page.wait_for_selector("[data-testid=ob-exec-dialog]")
    dirtxt = page.locator("[data-testid=ob-exec-dir]").inner_text()
    check("diálogo mostra o diretório do projeto correto", dirtxt.rstrip().endswith("Ginasio") and "Ginasio" in dirtxt, dirtxt)
    shot(page, "06-dialogo-executar")
    page.click("[data-testid=ob-exec-go]")
    page.wait_for_function("() => document.querySelector('#chat.on, [data-testid=chat-screen].on') || true")
    for _ in range(60):
        if len(sent_lines()) >= 1:
            break
        page.wait_for_timeout(500)
    s = sent_lines()
    check("prompt enviado por inteiro à aba do projeto certo", len(s) == 1 and s[0]["path"].endswith("Ginasio") and "x" * 220 in s[0]["text"] and "    Passo 1 (indentado)" in s[0]["text"], str(s)[:200])
    check("texto enviado idêntico ao do cartão", s and s[0]["text"].strip() == body.strip(), repr(s[0]["text"][-80:]) if s else "")
    page.wait_for_timeout(1500)
    head = page.evaluate("document.body.innerText")
    check("aba criada com o identificador do prompt como nome (P0)", "P0" in head)
    shot(page, "07-aba-de-execucao")
    brain(page, "Ginasio Brain")
    # duplicidade: executar o mesmo prompt de novo oferece abrir a aba existente (não cria outra)
    page.wait_for_selector("[data-testid=ob-pdraft-exec]")
    page.click("[data-testid=ob-pdraft-exec]")
    page.wait_for_selector("[data-testid=ob-exec-dialog]")
    page.click("[data-testid=ob-exec-go]")
    page.wait_for_selector("[data-testid=ob-exec-existing]", timeout=15000)
    check("segundo clique não cria outra aba: oferece a existente", len(sent_lines()) == 1)
    shot(page, "08-duplicidade")
    page.click("[data-testid=ob-exec-close]")

    # 5) Prompts: execução registrada + relatório de volta ao Brain
    page.click("[data-testid=ob-tab-prompts]")
    page.wait_for_selector("[data-testid=ob-prompt-item]")
    page.locator("[data-testid=ob-prompt-item]").first.click()
    page.wait_for_selector("[data-testid=ob-run]")
    check("execução rastreada no prompt", page.locator("[data-testid=ob-run]").count() >= 1 and "P" in page.locator("[data-testid=ob-run]").first.inner_text())
    # P10.1.12: o botão antigo (ob-run-report) deu lugar ao painel de execução; este E2E legado (executor simulado SEM run_send real) usa o
    # retorno por API — o fluxo completo pela interface é coberto por p10112_e2e / p101121_e2e. O texto vem da última resposta da aba (execução legada).
    import urllib.parse
    import urllib.request

    def call(path, body=None):
        rq = urllib.request.Request(f"http://127.0.0.1:{A.port}{path}", data=json.dumps(body).encode() if body is not None else None,
                                    headers={"Content-Type": "application/json", "Cookie": "sid=p1011token"}, method="POST" if body is not None else "GET")
        return json.loads(urllib.request.urlopen(rq, timeout=30).read())

    run_id = page.locator("[data-testid=ob-run]").first.locator("[data-run]").first.get_attribute("data-run") if page.locator("[data-testid=ob-run] [data-run]").count() else None
    rep = call("/api/obrain/prompts/runs/report?run_id=" + run_id)["report"] if run_id else {}
    check("relatório recuperado da aba (execução legada, marcado incompleto)", "Relatório simulado" in (rep.get("report_text") or "") and rep.get("report_complete") is False, str(rep)[:160])
    fw = call("/api/obrain/prompts/runs/report/forward", {"run_id": run_id})
    check("relatório enviado ao Brain pela confirmação", fw.get("forwarded") is True, str(fw)[:120])
    page.click("[data-testid=ob-tab-chat]")
    page.wait_for_function("[...document.querySelectorAll('[data-testid=ob-msg-user]')].some(e => e.innerText.includes('RELATÓRIO DE EXECUÇÃO'))", timeout=30000)
    wait_reply(page, 5)
    check("Brain recebeu o relatório como dado a analisar", True)
    check("sem prompt/aba novo gerado sozinho", len(sent_lines()) == 1)

    # 6) segunda janela compartilha o estado
    p2 = ctx.new_page(); goto_app(p2)
    brain(p2, "Ginasio Brain")
    check("segunda janela vê o mesmo histórico", p2.locator("[data-testid=ob-msg-user]").count() >= 5)
    p2.close()

    # 7) mobile 390 px
    m = b.new_context(viewport={"width": 390, "height": 800}, is_mobile=True, has_touch=True)
    mp = m.new_page(); goto_app(mp)
    mp.wait_for_timeout(800)
    for sel in ("[data-testid=pk-drawer]", "[data-testid=ov-drawer]", "button[title*='barra lateral']", "[data-testid=tabbar] button"):
        if mp.locator(sel).count() and not mp.locator("[data-testid=sb-brain]:visible").count():
            mp.locator(sel).first.click(timeout=3000)
            mp.wait_for_timeout(600)
    check("BRAINS acessível no menu do celular", mp.locator("[data-testid=sb-brain]:visible").count() >= 1)
    click_brain(mp, "Ginasio Brain")
    mp.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    mp.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=15000)
    sw = mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    check("celular: sem rolagem horizontal", sw[0] <= sw[1] + 1, str(sw))
    check("celular: navegação por seletor e campo de mensagem visíveis", mp.locator("[data-testid=ob-tabs-select]").is_visible() and mp.locator("[data-testid=ob-input]").is_visible())
    shot(mp, "10-mobile")
    mp.select_option("[data-testid=ob-tabs-select]", value="prompts")
    mp.wait_for_timeout(500)
    sw = mp.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
    check("celular: Prompts sem rolagem horizontal", sw[0] <= sw[1] + 1, str(sw))
    shot(mp, "11-mobile-prompts")
    m.close()

    # 8) tema escuro
    page.evaluate("localStorage.setItem('theme','dark')"); page.reload(); page.wait_for_selector("[data-testid=sb-brains]", timeout=15000)
    brain(page, "Ginasio Brain")
    shot(page, "12-tema-escuro")
    check("sem erros JS na página", not errors, str(errors[:3]))
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
