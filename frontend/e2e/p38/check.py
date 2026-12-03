"""P38 - prints (antes/depois) e checagens do app REAL (Vite) com backend simulado.

  python e2e/p38/check.py --out <pasta de prints> [--root <frontend>] [--port 5199] [--checks]

Telas: chat, modelo (sheet), Projetos, Visão Geral, Configurações; temas escuro/claro;
1280 e 390 px. Com --checks também valida safe-area (simulada com --sat=47px), voltar nas
telas cheias, tela Modelo (linhas compactas, sem overflow) e nomes longos.
"""
import argparse, json, os, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5199)
ap.add_argument("--checks", action="store_true")
ap.add_argument("--vite-root", default="", help="pasta alternativa com src/ (ex.: .before, para o print de antes)")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
vite = subprocess.Popen(f"npx vite {A.vite_root} --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    try:
        urllib.request.urlopen(BASE, timeout=1)
        break
    except Exception:
        time.sleep(0.5)
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


PROJECTS = {"folders": [{"path": "C:/proj/alfa", "name": "alfa", "folder_name": "alfa", "recent": True, "saved_name": ""},
                        {"path": "C:/proj/gerenciar_claude_no_iphone", "name": "gerenciar_claude_no_iphone",
                         "folder_name": "gerenciar_claude_no_iphone", "recent": True, "saved_name": ""}],
            "quick": [], "default_parent": "C:/proj", "scan_roots": ["C:/proj"],
            "roots_setup": {"needed": False, "suggestions": []}}
MODELS = {"claude": {"models": [
    {"id": "claude-fable-5-1", "name": "Claude Fable 5.1", "description": "Raciocínio avançado, tarefas longas • 1M ctx • $10/50 MTok", "input_mtok": 10.0, "output_mtok": 50.0, "context": "1M"},
    {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "description": "Codificação e enterprise complexo • 1M ctx • $5/25 MTok", "input_mtok": 5.0, "output_mtok": 25.0, "context": "1M"},
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "description": "Equilíbrio velocidade/inteligência • 1M ctx • $2/10 MTok", "input_mtok": 2.0, "output_mtok": 10.0, "context": "1M"},
    {"id": "claude-haiku-5-5", "name": "Claude Haiku 5.5", "description": "Mais rápido, próximo à fronteira • 200K ctx • $1/5 MTok", "input_mtok": 1.0, "output_mtok": 5.0, "context": "200K"},
    {"id": "claude-opus-4-8", "name": "Claude Opus 4.8", "description": "Legado", "input_mtok": 5.0, "output_mtok": 25.0, "context": "1M", "available": False},
]}}
LONG = "gerenciar_claude_no_iphone"


def hello(tabs):
    return {"type": "hello", "tabs": tabs, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
            "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
            "groups": {"groups": {"g1": {"id": "g1", "name": "Grupo", "color": "#7c5cff"}}, "assign": {}, "order": ["g1"], "collapsed": [], "active_key": "k1"},
            "contexts": {}, "session_contexts": {}, "closed_tabs": []}


ITEMS = [{"type": "user", "text": "Mostre um exemplo de código e uma tabela."},
         {"type": "assistant", "text": "Claro! Aqui vai:\n\n```python\ndef soma(a, b):\n    return a + b  # exemplo\n```\n\n| item | valor |\n|---|---|\n| a | 1 |\n| b | 2 |\n\nUse `soma(1, 2)` e **pronto**.\n\n> citação\n"}]


def tab(key, name, items):
    return {"key": key, "path": "C:/proj/" + name, "name": name, "items": items, "busy": False, "ports": [3026], "plan": False,
            "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude"}


TABS = [tab("k1", LONG, ITEMS), tab("k2", "orbita_instalador_windows_mac_release", []), tab("k3", "curto", [])]


def new_page(b, w, h, mobile, theme):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def handler(route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
        if path == "/api/events":
            return route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-cache"},
                                 body="data: " + json.dumps(hello(TABS)) + "\n\n")
        if path == "/api/auth/me":
            return route.fulfill(status=401, content_type="application/json", body=json.dumps({"db_enabled": False}))
        if path == "/api/projects":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(PROJECTS))
        if path == "/api/models":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(MODELS))
        if path == "/api/default_model":
            return route.fulfill(status=200, content_type="application/json", body=json.dumps({"model": "claude-sonnet-5-5"}))
        return route.fulfill(status=404, content_type="application/json", body="{}")
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    # o backend simulado fecha o SSE: esconde o aviso "Desconectado" e o toast só para os prints ficarem limpos
    pg.add_style_tag(content='.flash, .toast { display: none !important; }')
    pg.evaluate("setInterval(() => document.querySelectorAll('div').forEach(d => { if (d.children.length <= 3 && /Desconectado do servidor/.test(d.textContent) && getComputedStyle(d).position === 'fixed') d.style.display = 'none' }), 100)")
    pg.wait_for_timeout(900)
    return ctx, pg, errs


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button')].find(x => re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on') || {}).id || ''")


def to_chat(pg):
    if screen(pg) == "chat":
        return
    click_text(pg, r"normal|nova|projeto|abrir")
    pg.wait_for_selector("#picker.on", timeout=5000)
    pg.locator("#picker button[aria-label=Voltar]").click()
    pg.wait_for_selector("#chat.on", timeout=5000)
    pg.wait_for_timeout(400)


def snap(pg, name):
    pg.screenshot(path=os.path.join(A.out, name + ".png"))


def open_model_sheet(pg):
    pg.get_by_title("Mais opções").click()
    pg.wait_for_timeout(300)
    click_text(pg, r"^\s*modelo|modelo\b")
    pg.wait_for_timeout(700)


def shots_for(b, w, h, mobile, theme):
    tag = f"{theme}-{w}"
    ctx, pg, errs = new_page(b, w, h, mobile, theme)
    to_chat(pg)
    snap(pg, f"chat-{tag}")
    pg.get_by_title("Mais opções").click()
    pg.wait_for_timeout(300)
    snap(pg, f"menu-{tag}")
    click_text(pg, r"^\s*modelo|modelo\b")
    pg.wait_for_timeout(700)
    snap(pg, f"modelo-{tag}")
    pg.mouse.click(5, 5)
    pg.wait_for_timeout(300)
    if mobile:
        click_text(pg, "Abrir barra lateral")
        pg.wait_for_timeout(400)
        snap(pg, f"sidebar-{tag}")
        click_text(pg, r"^\s*abas\s*$|todas as abas")
    else:
        snap(pg, f"sidebar-{tag}")
        click_text(pg, r"^\s*abas\s*$|todas as abas|visão geral")
    pg.wait_for_timeout(500)
    snap(pg, f"visao-geral-{tag}")
    if mobile:
        pg.go_back()
        pg.wait_for_timeout(300)
        click_text(pg, "Abrir barra lateral")
        pg.wait_for_timeout(300)
    click_text(pg, r"^\s*nova\s*$|nova aba|projetos")
    pg.wait_for_timeout(600)
    snap(pg, f"projetos-{tag}")
    if mobile:
        pg.locator("[data-testid=pk-drawer]").tap()
        pg.wait_for_timeout(300)
    click_text(pg, r"settings|configura")
    pg.wait_for_timeout(600)
    snap(pg, f"config-{tag}")
    check(f"[{tag}] sem erros de JS", not errs, str(errs)[:200])
    ctx.close()


def run_checks(b):
    # --- tela Modelo (390): linhas compactas, nome visível, sem overflow horizontal ---
    for theme in ("dark", "light"):
        ctx, pg, errs = new_page(b, 390, 844, True, theme)
        to_chat(pg)
        open_model_sheet(pg)
        check(f"[{theme}] modelo: 5 linhas", pg.locator(".model-row").count() == 5, str(pg.locator(".model-row").count()))
        info = pg.evaluate("""(() => { const sh = document.querySelector('.menu-sheet');
          const rs = [...document.querySelectorAll('.model-row')].map(r => { const b = r.getBoundingClientRect(); const n = r.querySelector('.model-row-name');
            return {h: Math.round(b.height), name: n && n.textContent, nameVisible: !!n && n.getBoundingClientRect().width > 40, right: Math.round(b.right)}; });
          return {rows: rs, overflowX: sh.scrollWidth > sh.clientWidth}; })()""")
        check(f"[{theme}] modelo: linhas baixas (<= 96px) e nome visível", all(r["h"] <= 96 and r["nameVisible"] for r in info["rows"]), json.dumps(info["rows"]))
        check(f"[{theme}] modelo: sem overflow horizontal", not info["overflowX"] and all(r["right"] <= 390 for r in info["rows"]))
        check(f"[{theme}] modelo: selo padrão e em uso", pg.locator("[data-testid=default-badge]").count() == 1 and pg.locator(".model-badge--use").count() == 1)
        check(f"[{theme}] modelo: estrela só nos não padrão e disponíveis", pg.locator(".model-row-star").count() == 3, str(pg.locator(".model-row-star").count()))
        check(f"[{theme}] modelo: indisponível esmaecido", pg.locator(".model-row--off").count() == 1)
        check(f"[{theme}] modelo: sem 'Definir como padrão' solto", "Definir como padrão" not in pg.locator(".model-list").inner_text())
        check(f"[{theme}] sem erros de JS", not errs, str(errs)[:200])
        ctx.close()
    # --- Linha de Produção: sem barra no topo; item no menu ⋯ ---
    ctx, pg, errs = new_page(b, 390, 844, True, "dark")
    to_chat(pg)
    check("sem 'Ativar Linha de Produção' no topo do chat", "Ativar Linha de Produção" not in pg.inner_text("#chat"))
    pg.get_by_title("Mais opções").click()
    pg.wait_for_timeout(300)
    check("menu ⋯ sem 'Ativar Linha de Produção' (P55 removeu)", pg.locator("[data-testid=more-pipeline]").count() == 0)
    ctx.close()
    # --- safe-area (simulada): header abaixo da status bar e botões tocáveis ---
    for theme in ("dark", "light"):
        ctx, pg, errs = new_page(b, 390, 844, True, theme)
        pg.evaluate("document.documentElement.style.setProperty('--sat','47px')")
        pg.wait_for_timeout(300)
        to_chat(pg)
        pg.wait_for_timeout(300)
        snap(pg, f"pwa-topo-chat-{theme}")
        top = pg.evaluate("""(() => { const bar = document.querySelector('.chat-context-bar'); const r = bar.getBoundingClientRect();
            const btn = bar.querySelector('button'); const br = btn.getBoundingClientRect();
            const t = document.elementFromPoint(br.left + br.width/2, br.top + br.height/2);
            return {barTop: Math.round(r.top), btnTop: Math.round(br.top), hit: btn === t || btn.contains(t)}; })()""")
        check(f"[{theme}] PWA: header começa abaixo da status bar (>= 47px)", top["barTop"] >= 47, json.dumps(top))
        check(f"[{theme}] PWA: botão do header tocável", top["hit"], json.dumps(top))
        for nm, rx in (("projetos", r"^\s*nova\s*$|nova aba"), ("visao-geral", r"^\s*abas\s*$|todas as abas")):
            click_text(pg, "Abrir barra lateral")
            pg.wait_for_timeout(300)
            click_text(pg, rx)
            pg.wait_for_timeout(600)
            t = pg.evaluate("(() => { const s = document.querySelector('.scr.on'); const e = s.querySelector('button[aria-label=Voltar], [data-testid=ov-back], .top'); return e ? Math.round(e.getBoundingClientRect().top) : -1 })()")
            check(f"[{theme}] PWA: {nm} abaixo da status bar", t >= 47, str(t))
            sel = ".scr.on button[aria-label=Voltar], .scr.on [data-testid=ov-back]"
            check(f"[{theme}] PWA: {nm} tem Voltar visível", pg.locator(sel).count() >= 1)
            snap(pg, f"pwa-topo-{nm}-{theme}")
            pg.locator(sel).first.tap()
            pg.wait_for_timeout(400)
        pg.get_by_title("Mais opções").click()
        pg.wait_for_timeout(300)
        snap(pg, f"pwa-topo-sheet-{theme}")
        check(f"[{theme}] sem erros de JS (PWA)", not errs, str(errs)[:200])
        ctx.close()
    # --- nomes longos na sidebar (1280): reticências no meio + tooltip com o nome completo ---
    ctx, pg, errs = new_page(b, 1280, 800, False, "dark")
    to_chat(pg)
    info = pg.evaluate("""(() => [...document.querySelectorAll('.mid-ellipsis')].map(e => { const h = e.querySelector('.mid-head'), t = e.querySelector('.mid-tail');
        return {full: e.getAttribute('data-fullname'), title: e.title, headClipped: h.scrollWidth > h.clientWidth, tail: t && t.textContent,
                tailVisible: !!t && t.getBoundingClientRect().right <= e.getBoundingClientRect().right + 1}; }))()""")
    LONG2 = "orbita_instalador_windows_mac_release"
    long_ = [i for i in info if i["full"] == LONG2]
    check("sidebar: nome longo com começo cortado e fim visível", bool(long_) and long_[0]["headClipped"] and long_[0]["tailVisible"] and long_[0]["tail"] == "release", json.dumps(long_, ensure_ascii=False))
    check("sidebar: tooltip com o nome completo", bool(long_) and long_[0]["title"] == LONG2)
    check("sidebar: nome curto aparece inteiro", any(i["full"] == "curto" and not i["headClipped"] for i in info))
    pg.evaluate("localStorage.setItem('wrapNames','1'); document.documentElement.classList.add('names-wrap')")
    pg.wait_for_timeout(200)
    two = pg.evaluate("(() => { const e = [...document.querySelectorAll('.mid-ellipsis')].find(x => x.getAttribute('data-fullname').startsWith('orbita_instalador')); const lh = parseFloat(getComputedStyle(e).lineHeight) || 16; return {h: e.getBoundingClientRect().height, lh}; })()")
    check("opção 'quebrar em 2 linhas' mostra o nome completo em 2 linhas", two["h"] > two["lh"] * 1.4, json.dumps(two))
    snap(pg, "sidebar-nomes-quebrados-1280")
    ctx.close()


with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ("dark", "light"):
        shots_for(b, 1280, 800, False, theme)
        shots_for(b, 390, 844, True, theme)
    if A.checks:
        run_checks(b)
    b.close()
vite.terminate()
print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
