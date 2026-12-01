"""E2E do app REAL (Vite) com o backend simulado por rotas do Playwright. P35 itens 1, 2 e 3.

  1. Header estreito (1280/1024/768/600/390): o nome da aba nunca some; o resto recolhe no menu ⋯.
  2. Celular 390px: Visão Geral e Projetos têm Voltar; o botão voltar do navegador volta de tela.
  3. Primeira carga LIMPA (sem localStorage) > Projetos > abrir drawer > fechar > abrir projeto.

Rodar (na pasta frontend):  python e2e/mobile-nav/check.py [--shots]
Requer: pip install playwright && playwright install chromium. Sobe o Vite sozinho na porta 5198.
"""
import json, os, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BASE = "http://127.0.0.1:5198/?t=tok"
SHOTS = "--shots" in sys.argv
OUT = os.path.join(os.path.dirname(__file__), "shots")
if SHOTS:
    os.makedirs(OUT, exist_ok=True)

vite = subprocess.Popen("npx vite --port 5198 --host 127.0.0.1 --strictPort", cwd=ROOT, shell=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(80):
    try:
        urllib.request.urlopen(BASE, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


PROJECTS = {
    "folders": [{"path": "C:/proj/alfa", "name": "alfa", "folder_name": "alfa", "recent": True, "saved_name": ""},
                {"path": "C:/proj/beta", "name": "beta", "folder_name": "beta", "recent": False, "saved_name": ""}],
    "quick": [], "default_parent": "C:/proj", "scan_roots": ["C:/proj"],
    "roots_setup": {"needed": False, "suggestions": []},
}
PROJECTS_FIRST_RUN = dict(PROJECTS, roots_setup={"needed": True, "suggestions": ["C:/Users/x/Projetos"]})
LONG = "Plataforma Maia - backoffice de projetos"


def hello(tabs):
    return {"type": "hello", "tabs": tabs, "auto": True, "auto_level": "tudo", "backend": "claude",
            "claude_model": "claude-sonnet-5-5", "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {},
            "tab_usd": {}, "groups": {"groups": {"g1": {"id": "g1", "name": "Grupo", "color": "#7c5cff"}}, "assign": {}, "order": ["g1"], "collapsed": [], "active_key": "k1"}, "tags": {}, "ts_ip": "",
            "lan_ip": "", "contexts": {}, "session_contexts": {}, "closed_tabs": []}


def tab(key="k1", name=LONG, ports=(3026, 3033)):
    return {"key": key, "path": "C:/proj/alfa", "name": name, "items": [], "busy": False, "ports": list(ports),
            "plan": False, "model": "claude-sonnet-5-5", "backend": "claude"}


def new_page(b, w, h, mobile, tabs, projects=PROJECTS):
    opened = []
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def handler(route):
        path = route.request.url.split("?")[0].split("127.0.0.1:5198")[-1]
        if path == "/api/events":
            body = "data: " + json.dumps(hello(tabs)) + "\n\n"
            return route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-cache"}, body=body)
        if path == "/api/auth/me":
            return route.fulfill(status=401, content_type="application/json", body=json.dumps({"db_enabled": False}))
        if path == "/api/projects":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(projects))
        if path == "/api/open":
            opened.append(json.loads(route.request.post_data or "{}"))
            return route.fulfill(status=200, content_type="application/json", body=json.dumps({"ok": True}))
        return route.fulfill(status=404, content_type="application/json", body="{}")
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(700)
    return ctx, pg, errs, opened


def shot(pg, name):
    if SHOTS:
        pg.screenshot(path=os.path.join(OUT, name + ".png"))


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on') || {}).id || ''")


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button')].find(x => re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def to_chat(pg):
    """Home -> Projetos -> Voltar (com aba ativa vindo do hello) = tela de chat."""
    click_text(pg, r"normal|nova|projeto|abrir")
    pg.wait_for_selector("#picker.on", timeout=5000)
    pg.locator("#picker button[aria-label=Voltar]").click()
    pg.wait_for_selector("#chat.on", timeout=5000)
    pg.wait_for_timeout(300)


def topmost(pg, sel):
    """O centro do elemento é clicável (nada o cobre)?"""
    return pg.evaluate("""(sel) => { const e = document.querySelector(sel); if (!e) return false;
        const r = e.getBoundingClientRect(); const t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return !!t && (e === t || e.contains(t)); }""", sel)


with sync_playwright() as p:
    b = p.chromium.launch()

    # ===== ITEM 3: primeira carga limpa > Projetos > drawer > fechar > abrir projeto (390px) =====
    for label, tabs, projects in (("1a execução, sem abas", [], PROJECTS_FIRST_RUN),
                                  ("sem abas", [], PROJECTS), ("com 1 aba", [tab()], PROJECTS)):
        ctx, pg, errs, opened = new_page(b, 390, 844, True, tabs, projects)
        # (contexto novo do navegador = primeira carga limpa, sem localStorage/sessionStorage)
        click_text(pg, r"normal|nova|projeto|abrir")              # Home > Projetos
        pg.wait_for_timeout(600)
        check(f"[{label}] chegou em Projetos", screen(pg) == "picker", screen(pg))
        shot(pg, "3-" + label.replace(" ", "_").replace(",", "") + "-projetos")

        if projects is PROJECTS_FIRST_RUN:
            check(f"[{label}] assistente da 1a execução aparece", pg.locator("[data-testid=roots-wizard]").count() == 1)
            col = pg.evaluate("(() => { const l = document.querySelector('[data-testid=roots-wizard] label'); const c = getComputedStyle(l).color;"
                              " const bg = getComputedStyle(document.querySelector('.confirm-box')).backgroundColor; return [c, bg]; })()")
            check(f"[{label}] texto da pasta legível (cor != fundo)", col[0] != col[1], str(col))
            pg.mouse.click(10, 300)                               # toque no fundo = decidir depois
            pg.wait_for_timeout(300)
            check(f"[{label}] toque no fundo fecha o assistente", pg.locator("[data-testid=roots-wizard]").count() == 0)

        check(f"[{label}] botão do drawer existe em Projetos", pg.locator("[data-testid=pk-drawer]").count() == 1)
        pg.locator("[data-testid=pk-drawer]").tap()
        pg.wait_for_timeout(400)
        drawer = pg.evaluate("(() => { const a = [...document.querySelectorAll('div')].filter(d => getComputedStyle(d).position === 'fixed' && d.style.zIndex === '49'); return a.length })()")
        check(f"[{label}] drawer abriu", drawer == 1, str(drawer))
        top = pg.evaluate("""(() => { const d = [...document.querySelectorAll('div')].find(d => d.style.zIndex === '49' && getComputedStyle(d).position === 'fixed');
            const r = d.getBoundingClientRect(); const t = document.elementFromPoint(r.left + 20, r.top + 300);
            return {inside: d.contains(t), tag: t && (t.tagName + '.' + t.className), r: [r.left, r.top, r.width, r.height]}; })()""")
        check(f"[{label}] drawer sem nada por cima (clicável)", top["inside"], json.dumps(top))
        shot(pg, "3-" + label.replace(" ", "_").replace(",", "") + "-drawer")
        pg.mouse.click(380, 600)                                  # toque no fundo escuro fecha
        pg.wait_for_timeout(300)
        check(f"[{label}] drawer fecha", pg.evaluate("![...document.querySelectorAll('div')].some(d => d.style.zIndex === '49')"))
        pg.locator(".pk-card, [data-path], .pk-row").first.tap() if pg.locator(".pk-card, [data-path], .pk-row").count() else pg.get_by_text("alfa", exact=True).first.tap()
        pg.wait_for_selector(".tnm-modal", timeout=5000)
        pg.keyboard.press("Enter")
        pg.wait_for_timeout(500)
        check(f"[{label}] abrir projeto envia /api/open", len(opened) == 1 and opened[0].get("path") == "C:/proj/alfa", json.dumps(opened))
        check(f"[{label}] sem erros de JS", not errs, str(errs)[:200])
        ctx.close()

    # ===== ITEM 2: voltar nas telas cheias do celular =====
    ctx, pg, errs, _ = new_page(b, 390, 844, True, [tab()])
    to_chat(pg)
    check("chat com 1 aba", screen(pg) == "chat", screen(pg))
    click_text(pg, "Abrir barra lateral"); pg.wait_for_timeout(300)
    click_text(pg, r"^\s*abas\s*$|todas as abas"); pg.wait_for_timeout(500)
    check("Visão Geral aberta", screen(pg) == "overview-scr", screen(pg))
    check("Visão Geral tem botão Voltar no header", pg.locator("[data-testid=ov-back]").count() == 1)
    shot(pg, "2-visao-geral")
    pg.locator("[data-testid=ov-back]").tap(); pg.wait_for_timeout(300)
    check("Voltar da Visão Geral vai ao chat", screen(pg) == "chat", screen(pg))
    click_text(pg, "Abrir barra lateral"); pg.wait_for_timeout(300)
    click_text(pg, r"^\s*abas\s*$|todas as abas"); pg.wait_for_timeout(500)
    check("Visão Geral aberta de novo", screen(pg) == "overview-scr")
    pg.go_back(); pg.wait_for_timeout(400)
    check("botão voltar do navegador: Visão Geral -> chat", screen(pg) == "chat", screen(pg))
    # Projetos -> Configurações -> voltar do navegador duas vezes
    click_text(pg, "Abrir barra lateral"); pg.wait_for_timeout(300)
    click_text(pg, r"^\s*nova\s*$|nova aba"); pg.wait_for_timeout(500)
    check("Projetos aberta", screen(pg) == "picker", screen(pg))
    check("Projetos tem Voltar", pg.locator("#picker button[aria-label=Voltar]").count() == 1)
    pg.locator("[data-testid=pk-drawer]").tap(); pg.wait_for_timeout(300)
    click_text(pg, r"settings|configura"); pg.wait_for_timeout(500)
    check("Configurações aberta", screen(pg) == "settings", screen(pg))
    check("Configurações tem Voltar", pg.locator("#settings .top button", has_text="Voltar").count() == 1)
    pg.go_back(); pg.wait_for_timeout(400)
    check("voltar do navegador: Configurações -> Projetos", screen(pg) == "picker", screen(pg))
    pg.go_back(); pg.wait_for_timeout(400)
    check("voltar do navegador: Projetos -> chat", screen(pg) == "chat", screen(pg))
    ctx.close()

    # ===== ITEM 1: header estreito =====
    for w, h, mobile in ((1280, 800, False), (1024, 768, False), (768, 900, False), (600, 900, False), (390, 844, True)):
        ctx, pg, errs, _ = new_page(b, w, h, mobile, [tab()])
        to_chat(pg)
        t = pg.locator("[data-testid=hdr-title]")
        check(f"[{w}px] nome da aba presente no header", t.count() == 1)
        if t.count():
            box = pg.evaluate("""(() => { const e = document.querySelector('[data-testid=hdr-title]'); const bar = document.querySelector('.chat-context-bar');
                const r = e.getBoundingClientRect(), br = bar.getBoundingClientRect();
                return {w: r.width, inside: r.left >= br.left - 1 && r.right <= br.right + 1, text: e.textContent, trunc: e.scrollWidth > e.clientWidth, overflowX: document.documentElement.scrollWidth > innerWidth}; })()""")
            check(f"[{w}px] nome visível (largura >= 80px) e dentro da barra", box["w"] >= 80 and box["inside"], json.dumps(box))
            check(f"[{w}px] sem rolagem horizontal da página", not box["overflowX"])
        lvl_ports = pg.locator(".port-chip-editable").count()
        mode = pg.locator(".mode-chip:visible").count()
        print(f"     [{w}px] chips de porta={lvl_ports} mode-chips visíveis={mode}")
        shot(pg, f"1-header-{w}")
        # tudo que recolheu está no menu ⋯
        if w <= 768:
            pg.get_by_title("Mais opções").click(); pg.wait_for_timeout(300)
            check(f"[{w}px] menu ⋯ tem as portas", pg.locator("[data-testid=more-ports]").count() == 1)
            if w <= 390:
                check(f"[{w}px] menu ⋯ tem o modo (Auto)", pg.locator("[data-testid=more-mode]").count() == 1)
        check(f"[{w}px] sem erros de JS", not errs, str(errs)[:200])
        ctx.close()
    b.close()

if SHOTS:
    print("prints em", OUT)
vite.terminate()
print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
