"""P10.1.12.2 - E2E (Playwright) da paginação de prompts: milhares de prompts, carregamento incremental, busca/filtro globais, estados vazio/erro,
seleção preservada, criação/edição por outra janela durante a navegação (sem duplicar/perder), duas janelas, 320/390/430/1280 px x claro/escuro.
Backend REAL (scripts/p10112_server.py) + dados SINTÉTICOS. Nenhuma IA real, nenhuma rede externa.

  set CLAUDE_WEB_TOKEN=p1012token
  python scripts/p10112_server.py --port 18731 --data <pasta>
  python scripts/p101222_e2e.py --out <pasta_prints> --port 18731 --data <pasta> --token p1012token [--n 3000] [--shots]
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import json
import os
import sys
import threading
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=18731)
ap.add_argument("--data", required=True)
ap.add_argument("--token", default="p1012token")
ap.add_argument("--n", type=int, default=3000)
ap.add_argument("--shots", action="store_true")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}"
URL = f"{BASE}/?t={A.token}"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra, flush=True)
    if not cond:
        fails.append(name)


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "Cookie": "sid=" + A.token, "Origin": BASE}, method=method)
    try:
        return json.loads(urllib.request.urlopen(req, timeout=60).read())
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


def goto_app(pg):
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)


def brain(pg, label):
    click_brain(pg, label)
    pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)


def prompts_tab(pg):
    pg.click("[data-testid=ob-tab-prompts]")
    pg.wait_for_selector("[data-testid=ob-p-count]", timeout=20000)


def n_items(pg):
    return pg.locator("[data-testid=ob-prompt-item]").count()


def codes(pg):
    return [t.split()[0] for t in pg.locator("[data-testid=ob-prompt-item]").all_inner_texts()]


def count_text(pg):
    return pg.locator("[data-testid=ob-p-count]").inner_text()


# ── dados sintéticos: o projeto é o primeiro 'Brain' do servidor de teste (Ginasio) ──
cfg = call("GET", "/api/obrain/config")
proj = next(p for p in cfg["projects"] if p["name"] == "Ginasio")["path"]
have = call("GET", "/api/obrain/prompts?limit=1&project=" + urllib.parse.quote(proj)).get("total_all", 0)
if have < A.n:
    todo = [i for i in range(have, A.n)]
    errs = []

    def seed(chunk):
        for i in chunk:
            r = call("POST", "/api/obrain/prompts", {"project": proj, "objective": f"objetivo sintetico {i}", "body": f"corpo sintetico do prompt {i} " * 6, "code": f"P{i}"})
            if not r.get("ok"):
                errs.append(r)
    ths = [threading.Thread(target=seed, args=(todo[k::6],)) for k in range(6)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    check(f"{A.n} prompts sintéticos criados", not errs, str(errs[:1]))
for code, st in (("P7", "done"), ("P8", "done"), ("P9", "failed")):
    call("POST", "/api/obrain/prompts/update", {"project": proj, "code": code, "status": st})
call("POST", "/api/obrain/prompts", {"project": proj, "objective": "Prompt com ação única", "body": "corpo com a palavra agulha-xyz-rara no texto", "code": f"P{A.n + 5}"})
total0 = call("GET", "/api/obrain/prompts?limit=1&project=" + urllib.parse.quote(proj))["total_all"]

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 860})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    goto_app(page)
    brain(page, "Ginasio Brain")
    prompts_tab(page)

    # ── carga inicial: UMA página, não milhares ──
    check("carga inicial mostra só a 1ª página (50 de N)", n_items(page) == 50, f"{n_items(page)} | {count_text(page)}")
    check("contador informa o total do projeto", f"de {total0} prompts" in count_text(page), count_text(page))
    check("ordem natural (P0, P1, P2…)", codes(page)[:4] == ["P0", "P1", "P2", "P3"], str(codes(page)[:4]))

    # ── carregamento incremental: botão e rolagem ──
    page.click("[data-testid=ob-p-load-more]")
    page.wait_for_function("n => document.querySelectorAll('[data-testid=ob-prompt-item]').length >= n", arg=100, timeout=15000)
    check("'Carregar mais' traz a próxima página (100)", n_items(page) == 100, str(n_items(page)))
    lst = page.locator(".ob-listcol .ob-list")
    for _ in range(6):
        lst.evaluate("e => { e.scrollTop = e.scrollHeight }")
        page.wait_for_timeout(500)
    check("rolar até o fim carrega mais automaticamente", n_items(page) > 100, str(n_items(page)))
    cs = codes(page)
    check("sem duplicatas na lista carregada", len(cs) == len(set(cs)), f"{len(cs)}")
    full = [x["code"] for x in call("GET", "/api/obrain/prompts?light=1&project=" + urllib.parse.quote(proj))["prompts"]]       # ordem natural do servidor (lista completa legada)
    check("lista carregada é exatamente o prefixo da ordem natural do projeto (sem buracos)", cs == full[:len(cs)], f"{len(cs)} de {len(full)}")

    # ── seleção preservada ao carregar mais ──
    page.locator("[data-testid=ob-prompt-item]", has_text="P12 ").first.click()
    page.wait_for_selector("[data-testid=ob-prompt-detail]", timeout=10000)
    sel_before = page.locator("[data-testid=ob-prompt-detail] h4").inner_text()
    lst.evaluate("e => { e.scrollTop = e.scrollHeight }")
    page.wait_for_timeout(800)
    check("seleção e detalhe preservados ao carregar mais", page.locator("[data-testid=ob-prompt-detail] h4").inner_text() == sel_before and sel_before.startswith("P12"), sel_before)

    # ── busca global (item que NÃO está nas páginas carregadas) ──
    page.fill("[data-testid=ob-p-search]", "agulha-xyz-rara")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-prompt-item]').length === 1", timeout=15000)
    check("busca acha item fora das páginas carregadas (texto do corpo)", codes(page) == [f"P{A.n + 5}"], str(codes(page)))
    check("contador mostra encontrados e total do projeto", "1 de 1 encontrados" in count_text(page) and f"{total0} no projeto" in count_text(page), count_text(page))
    page.fill("[data-testid=ob-p-search]", "zzzz-nao-existe-9")
    page.wait_for_selector("[data-testid=ob-p-empty]", timeout=15000)
    check("estado vazio de busca", "corresponde" in page.locator("[data-testid=ob-p-empty]").inner_text())
    page.fill("[data-testid=ob-p-search]", "")
    page.wait_for_function("n => document.querySelectorAll('[data-testid=ob-prompt-item]').length === n", arg=50, timeout=15000)
    check("limpar a busca volta à 1ª página", n_items(page) == 50)

    # ── filtro por status (global) ──
    page.select_option("[data-testid=ob-p-filter]", "done")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-prompt-item]').length === 2", timeout=15000)
    check("filtro por status vale para o projeto inteiro", codes(page) == ["P7", "P8"], str(codes(page)))
    page.select_option("[data-testid=ob-p-filter]", "")
    page.wait_for_function("n => document.querySelectorAll('[data-testid=ob-prompt-item]').length === n", arg=50, timeout=15000)

    # ── outra janela cria/edita durante a navegação: sem perder nem duplicar ──
    page.click("[data-testid=ob-p-load-more]")
    page.wait_for_function("n => document.querySelectorAll('[data-testid=ob-prompt-item]').length >= n", arg=100, timeout=15000)
    before_codes = codes(page)
    r_new = call("POST", "/api/obrain/prompts", {"project": proj, "objective": "criado por outra janela", "body": "corpo", "parent": "P3"})
    call("POST", "/api/obrain/prompts/update", {"project": proj, "code": "P60", "objective": "editado por outra janela"})
    page.click("[data-testid=ob-p-load-more]")
    page.wait_for_function("n => document.querySelectorAll('[data-testid=ob-prompt-item]').length >= n", arg=150, timeout=15000)
    cs = codes(page)
    check("criar/editar em outra janela não duplica itens já carregados", len(cs) == len(set(cs)), str(len(cs)))
    check("nenhum item carregado sumiu", set(before_codes) <= set(cs), "")
    page.reload(); page.wait_for_selector("#screens"); page.wait_for_timeout(1200)
    brain(page, "Ginasio Brain"); prompts_tab(page)
    check("recarregar mostra o subprompt criado na ordem natural", r_new.get("ok") and r_new["prompt"]["code"] in codes(page), r_new.get("prompt", {}).get("code", "?"))
    check("... logo depois do pai (P3 < P3.n < P4)", codes(page).index("P3") < codes(page).index(r_new["prompt"]["code"]) < codes(page).index("P4"))

    # ── criar pela interface: o novo fica selecionado mesmo fora das páginas carregadas ──
    page.click("[data-testid=ob-new-prompt]")
    page.fill("[data-testid=ob-p-obj]", "criado pela interface")
    page.fill("[data-testid=ob-p-body]", "corpo do prompt criado pela interface")
    page.click("[data-testid=ob-p-create]")
    page.wait_for_selector("[data-testid=ob-prompt-detail]", timeout=15000)
    check("prompt criado fica selecionado (detalhe aberto)", "criado pela interface" in page.locator("[data-testid=ob-prompt-detail] h4").inner_text())

    # ── erro de rede na lista: mensagem e 'Tentar de novo' ──
    page.route("**/api/obrain/prompts?*", lambda route: route.abort())
    page.fill("[data-testid=ob-p-search]", "qualquer")
    page.wait_for_selector("[data-testid=ob-p-error]", timeout=20000)
    check("estado de erro com botão 'Tentar de novo'", page.locator("[data-testid=ob-p-retry]").count() == 1)
    page.unroute("**/api/obrain/prompts?*")
    page.fill("[data-testid=ob-p-search]", "")
    page.click("[data-testid=ob-p-retry]") if page.locator("[data-testid=ob-p-retry]").count() else None
    page.wait_for_selector("[data-testid=ob-prompt-item]", timeout=20000)
    check("depois do erro, a lista volta", n_items(page) >= 1)

    # ── duas janelas ──
    p2 = ctx.new_page()
    goto_app(p2)
    brain(p2, "Ginasio Brain"); prompts_tab(p2)
    check("segunda janela carrega a 1ª página independente", n_items(p2) == 50)
    p2.click("[data-testid=ob-p-load-more]")
    p2.wait_for_function("n => document.querySelectorAll('[data-testid=ob-prompt-item]').length >= n", arg=100, timeout=15000)
    check("janelas independentes (a 1ª continua com sua própria lista)", n_items(page) >= 50)
    p2.close()

    # ── matriz de larguras x temas ──
    for w, h in ((320, 640), (390, 800), (430, 900), (1280, 860)):
        for theme in ("dark", "light"):
            page.set_viewport_size({"width": w, "height": h})
            page.evaluate("t => document.body.classList.toggle('light', t === 'light')", theme)
            page.wait_for_timeout(250)
            ov = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
            inp = page.locator("[data-testid=ob-p-search]").bounding_box()
            lm = page.locator("[data-testid=ob-p-load-more]")
            check(f"{w}px/{theme}: sem rolagem horizontal", ov[0] <= ov[1] + 1, str(ov))
            check(f"{w}px/{theme}: busca dentro da tela e tocável", inp and inp["x"] >= -1 and inp["x"] + inp["width"] <= w + 1 and inp["height"] >= 28, str(inp))
            if lm.count():
                lm.evaluate("e => e.scrollIntoView({block:'center'})")
                bb = lm.bounding_box()
                check(f"{w}px/{theme}: 'Carregar mais' tocável", bb and bb["height"] >= 28 and bb["x"] >= -1 and bb["x"] + bb["width"] <= w + 1, str(bb))
            if A.shots and w in (390, 1280):
                page.screenshot(path=os.path.join(A.out, f"prompts-{w}-{theme}.png"))
    page.evaluate("document.body.classList.remove('light')")
    check("sem erro de JavaScript na página", not errors, str(errors[:2]))
    b.close()

print("\nRESULTADO:", "TUDO OK" if not fails else f"{len(fails)} FALHA(S): {fails}")
sys.exit(1 if fails else 0)
