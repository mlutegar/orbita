"""P39 - indicador de tarefas em segundo plano (sidebar / drawer / Visão Geral) e "Duplicar aba"
com a opção de fechar a original, no app REAL (Vite) com backend simulado (SSE com eventos bg_task).

  python e2e/p39/check.py --out <pasta de prints> [--port 5199]
"""
import argparse, json, os, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5199)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
vite = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True,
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


PROJECTS = {"folders": [], "quick": [], "default_parent": "C:/proj", "scan_roots": ["C:/proj"],
            "roots_setup": {"needed": False, "suggestions": []}}
MODELS = {"claude": {"models": [
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "description": "x", "input_mtok": 2.0, "output_mtok": 10.0, "context": "1M"}]}}


def tab(key, name):
    return {"key": key, "path": "C:/proj/" + name, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
            "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude"}


TABS = [tab("k1", "alfa"), tab("k2", "beta"), tab("k3", "curto"), tab("k4", "quarta")]
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"},
         "contexts": {}, "session_contexts": {}, "closed_tabs": []}


def bgt(tid, cmd, status="running", code=None):
    return {"id": tid, "kind": "local_bash", "description": cmd, "command": cmd, "status": status,
            "started": time.time() - 125, "ended": None if status == "running" else time.time(),
            "exit_code": code, "tokens": None, "summary": "", "has_output": False}


# k1 (aberta): 1 rodando · k2: 2 rodando · k3: terminou com código 0 · k4: falhou (código 2)
EVENTS = [
    HELLO,
    {"type": "bg_task", "action": "start", "key": "k1", "task": bgt("a", "pytest -q")},
    {"type": "bg_task", "action": "start", "key": "k2", "task": bgt("b", "npm run dev")},
    {"type": "bg_task", "action": "start", "key": "k2", "task": bgt("c", "npm run build")},
    {"type": "bg_task", "action": "start", "key": "k3", "task": bgt("d", "make ok")},
    {"type": "bg_task", "action": "end", "key": "k3", "task": bgt("d", "make ok", "completed", 0)},
    {"type": "bg_task", "action": "start", "key": "k4", "task": bgt("e", "make ruim")},
    {"type": "bg_task", "action": "end", "key": "k4", "task": bgt("e", "make ruim", "failed", 2)},
]
CALLS = []


def new_page(b, w, h, mobile):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1)
    ctx.add_init_script("try{localStorage.setItem('theme','dark')}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))

    def handler(route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]

        def J(o, st=200):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
        if path == "/api/events":
            return route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-cache"},
                                 body="".join("data: " + json.dumps(e) + "\n\n" for e in EVENTS))
        if path == "/api/auth/me":
            return J({"db_enabled": False}, 401)
        if path == "/api/projects":
            return J(PROJECTS)
        if path == "/api/models":
            return J(MODELS)
        if path == "/api/default_model":
            return J({"model": "claude-sonnet-5-5"})
        if path == "/api/bg_tasks/all":
            return J({"tabs": []})
        if path in ("/api/open", "/api/close"):
            CALLS.append(path + " " + (route.request.post_data or ""))
            return J({"ok": True, "key": "novo", "recoverable": True})
        return J({}, 404)
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.add_style_tag(content=".toast { display: none !important; }")
    pg.wait_for_timeout(1200)
    return ctx, pg, errs


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button')].find(x => re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def done_kinds(pg, scope=""):
    d = pg.locator(scope + " [data-testid=bg-done-dot] >> visible=true")
    return sorted(d.nth(i).get_attribute("data-kind") for i in range(d.count()))


def main(b):
    # ── sidebar (PC) ──
    ctx, pg, errs = new_page(b, 1280, 800, False)
    badges = pg.locator("[data-testid=bg-badge] >> visible=true")
    check("sidebar: engrenagem só nas abas com tarefa rodando (2)", badges.count() == 2, str(badges.count()))
    check("sidebar: contagens 1 e 2", sorted(t.strip() for t in badges.all_inner_texts()) == ["1", "2"])
    tips = [badges.nth(i).get_attribute("title") for i in range(badges.count())]
    check("tooltip: lista comandos e há quanto tempo rodam",
          any(t.startswith("2 tarefas") and "npm run dev · 2min" in t and "npm run build" in t for t in tips), str(tips))
    check("ponto verde (código 0) e vermelho (falhou)", done_kinds(pg) == ["fail", "ok"], str(done_kinds(pg)))
    pg.screenshot(path=os.path.join(A.out, "sidebar-1280.png"))
    pg.locator("div[title]", has_text="curto").first.click()
    pg.wait_for_timeout(400)
    check("abrir a aba apaga o ponto dela", done_kinds(pg) == ["fail"], str(done_kinds(pg)))
    pg.locator("[data-testid=bg-badge] >> visible=true").nth(1).click()
    check("clique na engrenagem abre a lista de tarefas", pg.locator("[data-testid=bg-badge-pop]").count() == 1)
    pg.screenshot(path=os.path.join(A.out, "sidebar-lista-1280.png"))
    check("sem erros de JS (sidebar)", not errs, str(errs)[:200])
    ctx.close()

    # ── drawer e Visão Geral (celular) ──
    ctx, pg, errs = new_page(b, 390, 844, True)
    click_text(pg, "Abrir barra lateral")
    pg.wait_for_timeout(400)
    check("drawer do celular tem a engrenagem", pg.locator("[data-testid=bg-badge] >> visible=true").count() >= 2, str(pg.locator("[data-testid=bg-badge]").count()))
    pg.screenshot(path=os.path.join(A.out, "drawer-390.png"))
    click_text(pg, r"^\s*abas\s*$|todas as abas")
    pg.wait_for_selector("#overview-scr.on", timeout=5000)
    pg.wait_for_timeout(300)
    nb = pg.locator("#overview-scr [data-testid=bg-badge] >> visible=true").count()
    check("Visão Geral: cards com engrenagem (2) e ponto (2)", nb == 2 and len(done_kinds(pg, "#overview-scr")) == 2, f"{nb} / {done_kinds(pg, "#overview-scr")}")
    pg.screenshot(path=os.path.join(A.out, "visao-geral-390.png"))
    check("sem erros de JS (Visão Geral)", not errs, str(errs)[:200])
    ctx.close()

    # ── duplicar ──
    ctx, pg, errs = new_page(b, 1280, 800, False)
    pg.locator("div[title]", has_text="curto").first.click(button="right")
    pg.wait_for_timeout(200)
    click_text(pg, "Duplicar aba")
    pg.wait_for_selector("[data-testid=tnm-close-orig]", timeout=4000)
    cb = pg.locator("[data-testid=tnm-close-orig] input")
    check("duplicar: opção existe e começa desligada", cb.count() == 1 and not cb.is_checked())
    pg.screenshot(path=os.path.join(A.out, "duplicar-1280.png"))
    CALLS.clear()
    pg.get_by_role("button", name="Duplicar", exact=True).click()
    pg.wait_for_timeout(700)
    check("duplicar SEM fechar: abre a cópia e não fecha a original",
          any(c.startswith("/api/open") for c in CALLS) and not any(c.startswith("/api/close") for c in CALLS), str(CALLS))
    pg.locator("div[title]", has_text="curto").first.click(button="right")
    pg.wait_for_timeout(200)
    click_text(pg, "Duplicar aba")
    pg.wait_for_selector("[data-testid=tnm-close-orig]", timeout=4000)
    pg.locator("[data-testid=tnm-close-orig] input").check()
    CALLS.clear()
    pg.get_by_role("button", name="Duplicar", exact=True).click()
    pg.wait_for_timeout(900)
    check("duplicar FECHANDO: abre a cópia e fecha a original (k3)",
          any(c.startswith("/api/open") for c in CALLS) and any(c.startswith("/api/close") and "k3" in c for c in CALLS), str(CALLS))
    check("escolha lembrada neste aparelho", pg.evaluate("localStorage.getItem('orbita:dup-close-orig')") == "1")
    # reabre o modal: já vem ligada (lembrou)
    pg.locator("div[title]", has_text="alfa").first.click(button="right")
    pg.wait_for_timeout(200)
    click_text(pg, "Duplicar aba")
    pg.wait_for_selector("[data-testid=tnm-close-orig]", timeout=4000)
    check("na próxima vez já vem ligada", pg.locator("[data-testid=tnm-close-orig] input").is_checked())
    # aba com tarefa em segundo plano (alfa/k1): pede confirmação; cancelar não abre nada
    CALLS.clear()
    pg.get_by_role("button", name="Duplicar", exact=True).click()
    pg.wait_for_timeout(500)
    check("aba ocupada: aparece a confirmação", pg.get_by_text("Fechar a aba original?").count() == 1)
    pg.screenshot(path=os.path.join(A.out, "duplicar-confirmar-1280.png"))
    click_text(pg, r"^\s*cancelar\s*$")
    pg.wait_for_timeout(400)
    check("cancelar a confirmação: nada aberto nem fechado e o modal continua", not CALLS and pg.locator("[data-testid=tnm-close-orig]").count() == 1, str(CALLS))
    pg.get_by_role("button", name="Duplicar e fechar").count()
    pg.get_by_role("button", name="Duplicar", exact=True).click()
    pg.wait_for_timeout(400)
    click_text(pg, r"duplicar e fechar")
    pg.wait_for_timeout(900)
    check("confirmar: abre a cópia e fecha a original ocupada (k1)",
          any(c.startswith("/api/open") for c in CALLS) and any(c.startswith("/api/close") and "k1" in c for c in CALLS), str(CALLS))
    check("sem erros de JS (duplicar)", not errs, str(errs)[:200])
    ctx.close()


with sync_playwright() as p:
    br = p.chromium.launch()
    try:
        main(br)
    finally:
        br.close()
        vite.terminate()
print("FALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
