"""P10.1.30 - seletor de modelos com catálogo dinâmico (app REAL via Vite, backend simulado; nenhuma inferência).

  python e2e/p10-1-30/check.py --out <pasta de prints> [--port 5231]

Valida em 1280px e 390px, tema escuro e claro: selos "novo"/"não verificado", aviso de versão mínima,
horário da última consulta, "Atualizar modelos", ID personalizado (válido, inválido, injeção),
cartão de erro "não suportado por esta versão" com atalho ao Motor Claude e ausência de overflow horizontal.
"""
import argparse, json, os, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5231)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
vite = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print("VITE_PID", vite.pid)
for _ in range(120):
    try:
        urllib.request.urlopen(BASE, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


NOW = time.time()
def models(refreshed=False):
    base = [
        {"id": "claude-opus-5-6", "name": "Claude Opus 5.6", "description": "Trabalho complexo e tarefas do dia a dia", "source": "cli", "verified": True, "is_new": True, "min_cli": "2.1.354", "available": True},
        {"id": "claude-sonnet-5-6", "name": "Claude Sonnet 5.6", "description": "Mais eficiente", "source": "cli", "verified": True, "is_new": False, "min_cli": "2.1.354",
         "cli_warning": "Exige Claude Code 2.1.354 ou mais novo; o instalado é 2.1.299. Atualize em Diagnóstico → Motor Claude.", "available": True},
        {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "description": "Codificação • 1M ctx • $5/25 MTok", "input_mtok": 5, "output_mtok": 25, "source": "cli", "verified": True, "available": True},
        {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "description": "Equilíbrio • 1M ctx • $2/10 MTok", "source": "built-in", "verified": False, "available": True},
        {"id": "claude-opus-5-9", "name": "claude-opus-5-9", "description": "ID personalizado", "source": "custom", "verified": False, "available": True},
    ]
    return {"claude": {"models": base, "source": "fallback",
                       "catalog": {"last_ok": NOW - 120, "source": "cli", "error": "" if refreshed else "", "installed_cli": "2.1.299", "count": 6}}}


def hello(tabs):
    return {"type": "hello", "tabs": tabs, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
            "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
            "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"},
            "contexts": {}, "session_contexts": {}, "closed_tabs": []}


def tab(key, name, extra=None):
    t = {"key": key, "path": "C:/proj/" + name, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
         "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude"}
    t.update(extra or {})
    return t


PROJECTS = {"folders": [{"path": "C:/proj/alfa", "name": "alfa", "folder_name": "alfa", "recent": True, "saved_name": ""}], "quick": [],
            "default_parent": "C:/proj", "scan_roots": ["C:/proj"], "roots_setup": {"needed": False, "suggestions": []}}
UNSUP = {"type": "model_unavailable", "key": "k1", "model": "claude-opus-7-0", "model_name": "claude-opus-7-0",
         "default_model": "claude-sonnet-5-5", "default_name": "Claude Sonnet 5.5", "on_open": False, "can_resend": False,
         "action": "claude_runtime", "cli_version": "2.1.299",
         "text": "O modelo claude-opus-7-0 não é suportado por esta versão do Claude Code — atualize em Diagnóstico → Motor Claude."}


def new_page(b, w, h, mobile, theme, tabs, calls, extra=None):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def handler(route):
        req = route.request
        path = req.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
        if req.method == "POST":
            calls.append((path, req.post_data))
        j = lambda o, s=200: route.fulfill(status=s, content_type="application/json", body=json.dumps(o))
        if path == "/api/events":
            return route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-cache"},
                                 body="".join("data: " + json.dumps(e) + "\n\n" for e in [hello(tabs)] + (extra or [])))
        if path == "/api/auth/me": return j({"db_enabled": False}, 401)
        if path == "/api/projects": return j(PROJECTS)
        if path == "/api/models": return j(models())
        if path == "/api/models/refresh": return j(models(True))
        if path == "/api/default_model": return j({"model": "claude-sonnet-5-5"})
        if path == "/api/tab_model":
            body = json.loads(req.post_data or "{}")
            return j({"ok": True, "model": body.get("model"), "deferred": False, "unknown": body.get("custom", False), "resent": False})
        return j({}, 404)
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.add_style_tag(content='.toast { display: none !important; }')
    pg.wait_for_timeout(900)
    return ctx, pg, errs


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button')].find(x => re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def to_chat(pg):
    if pg.evaluate("(document.querySelector('.scr.on')||{}).id||''") == "chat":
        return
    click_text(pg, r"normal|nova|projeto|abrir")
    pg.wait_for_selector("#picker.on", timeout=5000)
    pg.locator("#picker button[aria-label=Voltar]").click()
    pg.wait_for_selector("#chat.on", timeout=5000)
    pg.wait_for_timeout(300)


def open_model_sheet(pg):
    pg.get_by_title("Mais opções").click()
    pg.wait_for_timeout(300)
    pg.get_by_text("Modelo:", exact=False).first.click()
    pg.wait_for_timeout(900)
    return pg.locator("[data-testid=model-list]").count() > 0


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        for (w, h, mobile, label) in [(1280, 800, False, "desktop"), (390, 800, True, "mobile")]:
            for theme in ("dark", "light"):
                tag = f"{label}-{theme}"
                calls = []
                ctx, pg, errs = new_page(b, w, h, mobile, theme, [tab("k1", "alfa")], calls)
                to_chat(pg)
                ok = open_model_sheet(pg)
                check(f"[{tag}] seletor de modelos abre", ok)
                if not ok:
                    pg.screenshot(path=os.path.join(A.out, f"{tag}-FALHA.png")); ctx.close(); continue
                pg.wait_for_selector("[data-testid=model-catalog-bar]", timeout=5000)
                check(f"[{tag}] 5.6 aparece e tem selo 'novo'", pg.locator("[data-testid=new-badge]").count() == 1
                      and "Opus 5.6" in pg.locator(".model-row").first.inner_text())
                check(f"[{tag}] 'não verificado' só em modelo sem verificação", pg.locator("[data-testid=unverified-badge]").count() == 2)
                check(f"[{tag}] aviso de versão mínima no 5.6", "2.1.354" in (pg.locator("[data-testid=cli-warning]").first.inner_text() if pg.locator("[data-testid=cli-warning]").count() else ""))
                check(f"[{tag}] horário da última consulta", "Atualizado hoje" in pg.locator("[data-testid=catalog-checked]").inner_text())
                pg.screenshot(path=os.path.join(A.out, f"{tag}-seletor.png"))
                # atualizar
                pg.locator("[data-testid=catalog-refresh]").click(); pg.wait_for_timeout(500)
                check(f"[{tag}] 'Atualizar modelos' chama /api/models/refresh", any(c[0] == "/api/models/refresh" for c in calls))
                # inválidos/injeção: nada vai ao servidor
                before = len([c for c in calls if c[0] == "/api/tab_model"])
                inp = pg.locator("[data-testid=model-custom-input]")
                # o botão só habilita com texto; Enter no formulário também valida
                for bad in ["claude opus", "x; calc.exe", "$(whoami)", "--model", "a|b", "`id`"]:
                    inp.fill(bad); inp.press("Enter"); pg.wait_for_timeout(120)
                    if not pg.locator("[data-testid=model-custom-error]").count():
                        check(f"[{tag}] injeção barrada no front: {bad}", False)
                check(f"[{tag}] entradas inválidas/maliciosas mostram erro e NÃO chamam o servidor",
                      len([c for c in calls if c[0] == "/api/tab_model"]) == before and pg.locator("[data-testid=model-custom-error]").count() == 1)
                pg.screenshot(path=os.path.join(A.out, f"{tag}-id-invalido.png"))
                # válido
                inp.fill("claude-opus-5-9"); pg.locator("[data-testid=model-custom-use]").click(); pg.wait_for_timeout(600)
                tm = [json.loads(c[1]) for c in calls if c[0] == "/api/tab_model"]
                check(f"[{tag}] ID personalizado válido segue ao servidor com custom=true", bool(tm) and tm[-1].get("model") == "claude-opus-5-9" and tm[-1].get("custom") is True, str(tm[-1:]))
                ov = pg.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                check(f"[{tag}] sem overflow horizontal", ov <= 1, str(ov))
                check(f"[{tag}] sem erros de página", not errs, str(errs[:2]))
                ctx.close()
        # cartão de erro de modelo não suportado -> Motor Claude
        for (w, h, mobile, label) in [(1280, 800, False, "desktop"), (390, 800, True, "mobile")]:
            calls = []
            ctx, pg, errs = new_page(b, w, h, mobile, "dark", [tab("k1", "alfa")], calls, extra=[UNSUP])
            to_chat(pg)
            pg.wait_for_timeout(500)
            card = pg.locator("[data-testid=model-unavailable]")
            check(f"[{label}] cartão de erro acionável", card.count() == 1 and "Motor Claude" in card.inner_text())
            pg.screenshot(path=os.path.join(A.out, f"{label}-erro-nao-suportado.png"))
            if pg.locator("[data-testid=model-open-runtime]").count():
                pg.locator("[data-testid=model-open-runtime]").click(); pg.wait_for_timeout(700)
                check(f"[{label}] atalho abre Configurações", pg.evaluate("(document.querySelector('.scr.on')||{}).id||''") == "settings")
            else:
                check(f"[{label}] botão 'Abrir Diagnóstico → Motor Claude' presente", False)
            ctx.close()
    finally:
        b.close()
        subprocess.run(["taskkill", "/PID", str(vite.pid), "/T", "/F"], capture_output=True)
print("FALHAS:", fails)
sys.exit(1 if fails else 0)
