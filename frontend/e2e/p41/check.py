"""P41 - emojis viram icones (lucide). Prints antes/depois + conferencias.

  python e2e/p41/check.py --out <pasta> [--phase before|after] [--root <frontend>] [--port 5199]
"""
import argparse, json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--phase", default="after")
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5199)
A = ap.parse_args()
AFTER = A.phase == "after"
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
    if not AFTER:
        return
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(pg, name):
    pg.screenshot(path=os.path.join(A.out, f"{A.phase}-{name}.png"))


PROJECTS = {"folders": [], "quick": [], "default_parent": "C:/proj", "scan_roots": ["C:/proj"],
            "roots_setup": {"needed": False, "suggestions": []}}
MODELS = {"claude": {"models": [
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "description": "x", "input_mtok": 2.0, "output_mtok": 10.0, "context": "1M"}]}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "quick_prompts": "", "max_attachment_mb": 50}
ME = {"db_enabled": True, "id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True}
DEVICES = {"devices": [
    {"id": "d1", "name": "iPhone do Michel", "current": True, "paired_at": "2026-11-20T10:00:00", "last_seen_at": "2026-12-01T17:00:00"},
    {"id": "d2", "name": "iPad", "current": False, "paired_at": "2026-11-10T10:00:00", "last_seen_at": "2026-11-28T09:00:00"}]}
USERS = {"users": [
    {"id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True, "last_login_at": "2026-12-01T17:00:00", "active_sessions": 2},
    {"id": 2, "email": "ana@exemplo.com", "name": "Ana", "is_admin": False, "last_login_at": None, "active_sessions": 0}]}
STATE = {"admin": True}


def tab(key, name, path=None):
    return {"key": key, "path": path or "C:/proj/" + name, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
            "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude"}


TABS = [tab("k1", "alfa"), tab("k2", "beta-com-nome-bem-comprido-demais", "C:/proj/Projeto Beta"), tab("k3", "curto"), tab("k4", "quarta"), tab("k5", "quinta")]
TABS[1]["busy"] = True
TABS[4]["name"] = "🐛 quinta"  # nome antigo com emoji salvo
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {"k1": 1.23, "k2": 0.5}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"},
         "contexts": {}, "session_contexts": {}, "closed_tabs": []}

HEREDOC = ("cd /tmp && cat > check_dns.py <<'EOF'\nimport socket\nfor h in ['a.exemplo.com','b.exemplo.com']:\n"
           "    print(h, socket.gethostbyname(h))\nEOF\npython check_dns.py")
MD = ("**Pronto!** Atualizei o `README.md` e rodei os testes.\n\n## Resumo\n- item **um** com `código`\n- item *dois*\n"
      "Veja [a documentação](http://x.y) para mais detalhes sobre o que mudou nesta versão do projeto.")


def load(key, items):
    t = dict(next(x for x in TABS if x["key"] == key))
    t.update({"type": "load", "items": items})
    return t


def bgt(tid, cmd, desc=None, status="running", code=None, secs=125):
    return {"id": tid, "kind": "local_bash", "description": desc or cmd, "command": cmd, "status": status,
            "started": time.time() - secs, "ended": None if status == "running" else time.time(),
            "exit_code": code, "tokens": None, "summary": "", "has_output": False}


RUNNING_K1 = [
    bgt("a1", HEREDOC, "Check public DNS for the new subdomain"),
    bgt("a2", "npm run build -- --mode production --verbose --no-cache"),
    bgt("a3", "pytest -q tests/test_api.py"),
    bgt("a4", "docker compose up --build web worker"),
    bgt("a5", "rsync -av ./dist/ user@host:/var/www/site/"),
]
DONE_K1 = [dict(t, status="completed", exit_code=0, ended=time.time()) for t in RUNNING_K1]
DONE_K1[2]["status"] = "failed"; DONE_K1[2]["exit_code"] = 2
RESP = {"k1": {"tasks": RUNNING_K1, "waiting": None}}

EVENTS = [
    HELLO,
    load("k1", [{"type": "user", "text": "Verifique o DNS do novo subdomínio e rode os testes.", "ts": 1764600000},
                {"type": "assistant", "text": MD, "ts": 1764600100}]),
    load("k2", [{"type": "assistant", "text": MD, "ts": 1764600500}]),
    load("k3", [{"type": "assistant", "text": "Tudo certo, nada a fazer.", "ts": 1764500000}]),
    load("k4", [{"type": "error", "text": "**Erro:** falha ao conectar no servidor.", "ts": 1764400000}]),
    load("k5", [{"type": "assistant", "text": "Feito.", "ts": 1764300000}]),
] + [{"type": "bg_task", "action": "start", "key": "k1", "task": t} for t in RUNNING_K1] + [
    {"type": "bg_task", "action": "start", "key": "k2", "task": bgt("b1", "npm run dev", secs=10)},
]


def new_page(b, w, h, mobile, theme="dark", admin=True, start="abas"):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    ctx.add_init_script(f"try{{localStorage.setItem('orbita_start_pref:1','{start}')}}catch(e){{}}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    STATE["admin"] = admin
    SSE_N[0] = 0
    RESP["k1"] = {"tasks": RUNNING_K1, "waiting": None}

    def handler(route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
        url = route.request.url

        def J(o, st=200):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
        if path == "/api/events":
            SSE_N[0] += 1
            evs = EVENTS if SSE_N[0] == 1 else []
            return route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-cache"},
                                 body="".join("data: " + json.dumps(e) + "\n\n" for e in evs))
        if path == "/api/auth/me":
            return J(dict(ME, is_admin=STATE["admin"]))
        if path == "/api/projects":
            return J(PROJECTS)
        if path == "/api/models":
            return J(MODELS)
        if path == "/api/config":
            return J(CFG)
        if path == "/api/default_model":
            return J({"model": "claude-sonnet-5-5"})
        if path == "/api/devices":
            return J(DEVICES)
        if path == "/api/users":
            return J(USERS)
        if path == "/api/bg_tasks/all":
            return J({"tabs": []})
        if path == "/api/bg_tasks":
            k = url.split("key=")[-1].split("&")[0]
            r = RESP.get(k)
            return J({"tasks": r["tasks"], "waiting": r["waiting"]} if r else {"tasks": [], "waiting": None})
        if path == "/api/bg_tasks/stop":
            CALLS.append("stop " + (route.request.post_data or ""))
            return J({"ok": True})
        if path == "/api/telegram/status":
            return J(TG)
        if path == "/api/update/status":
            return J(UPD)
        if path == "/api/claude-login/check":
            return J({"logged_in": True, "detail": "Logado como michel@exemplo.com", "found": True})
        if path.startswith("/api/codex-login"):
            return J({"logged_in": False, "detail": "", "found": True})
        return J({}, 404)
    CALLS.clear()
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


CALLS = []
SSE_N = [0]
TG = {"enabled": True, "token_set": True, "bot_username": "orbita_bot", "connected": True, "linked": True, "linked_at": 1764600000,
      "last_contact": 1764600500, "last_error": "", "pairing": None, "audit": [], "notify": {"bg": True, "done": True, "error": True, "permission": True},
      "quiet": {"enabled": False, "start": "22:00", "end": "07:00"}}
UPD = {"supported": True, "local": True, "version": "0.2.0-rc10", "state": "idle", "available": {"version": "0.2.0-rc11", "channel": "rc", "notes": "- Novidade um - Novidade dois"},
       "check_result": {"kind": "available", "message": "Nova versão 0.2.0-rc11 disponível."}, "last_check": 1764600000, "settings": {"auto": True, "channel": "rc"}, "progress": 0}


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button, [role=menuitem], a')].find(x => x.offsetParent !== null && re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on')||{}).id")


def overflow_x(pg, sel):
    """True se algum elemento do seletor passa da lateral da tela."""
    return pg.evaluate("""(sel) => { const w = window.innerWidth;
        return [...document.querySelectorAll(sel)].filter(e => e.offsetParent !== null).some(e => { const r = e.getBoundingClientRect(); return r.left < -1 || r.right > w + 1; }); }""", sel)


def long_press(pg, selector):
    pg.evaluate("""(sel) => { const el = [...document.querySelectorAll(sel)].pop(); el.scrollIntoView({block:'center'});
        const r = el.getBoundingClientRect();
        const t = new Touch({identifier: 1, target: el, clientX: r.left + 40, clientY: r.top + 20});
        el.dispatchEvent(new TouchEvent('touchstart', {touches: [t], targetTouches: [t], changedTouches: [t], bubbles: true, cancelable: true})); }""", selector)
    pg.wait_for_timeout(1000)


def open_overview(pg):
    click_text(pg, "Abrir barra lateral")
    pg.wait_for_timeout(300)
    click_text(pg, r"^\s*abas\s*$|todas as abas")
    pg.wait_for_selector("#overview-scr.on", timeout=5000)
    pg.wait_for_timeout(300)



EMOJI_RX = __import__("re").compile("[\U0001F000-\U0001FAFF☀-➿⭐⭕⏳⌛✅❌✨✓✕●▶☰↩]")
SECTIONS = ["geral", "aparencia", "modelos", "abas", "projetos", "atualizacoes", "notificacoes", "memoria", "diagnostico", "conta", "dispositivos", "telegram"]


def emoji_leaks(pg):
    txt = pg.evaluate("document.body.innerText + ' ' + [...document.querySelectorAll('[title],[aria-label],[placeholder]')].filter(e=>e.offsetParent!==null).map(e=>(e.title||'')+(e.getAttribute('aria-label')||'')+(e.placeholder||'')).join(' ')")
    return sorted(set(EMOJI_RX.findall(txt)))


def open_settings(pg, mob):
    if mob:
        click_text(pg, "Abrir barra lateral"); pg.wait_for_timeout(300)
    click_text(pg, r"settings|configura")
    pg.wait_for_timeout(500)
    if screen(pg) != "settings":
        pg.keyboard.press("Control+,"); pg.wait_for_timeout(400)


def main(b):
    for (w, h, mob, theme) in ((390, 844, True, "dark"), (390, 844, True, "light"), (1280, 800, False, "dark"), (1280, 800, False, "light")):
        tag = f"{w}-{theme}"
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        pg.wait_for_timeout(500)
        shot(pg, f"inicio-{tag}")
        if AFTER:
            check(f"inicio {tag}: sem emoji na tela", not emoji_leaks(pg), str(emoji_leaks(pg)))
            check(f"inicio {tag}: aba trabalhando tem icone girando", pg.locator(".ic-spin").count() >= 1)
        if mob:
            click_text(pg, "Abrir barra lateral"); pg.wait_for_timeout(400)
            shot(pg, f"sidebar-{tag}")
            if AFTER:
                check(f"sidebar {tag}: sem emoji", not emoji_leaks(pg), str(emoji_leaks(pg)))
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
            ctx.close()
            ctx, pg, errs = new_page(b, w, h, mob, theme)
        open_overview(pg) if mob else None
        if not mob:
            for _ in range(8):
                pg.locator("button[title='Todas as abas']").first.dispatch_event("click")
                pg.wait_for_timeout(300)
                if screen(pg) == "overview-scr":
                    break
        pg.wait_for_timeout(300)
        shot(pg, f"visao-geral-{tag}")
        if AFTER:
            check(f"visao geral {tag}: sem emoji", not emoji_leaks(pg), str(emoji_leaks(pg)))
        ctx.close()

        ctx, pg, errs = new_page(b, w, h, mob, theme)
        open_settings(pg, mob)
        shot(pg, f"config-{tag}")
        if AFTER:
            check(f"config {tag}: menu sem emoji", not emoji_leaks(pg), str(emoji_leaks(pg)))
            check(f"config {tag}: icones no menu", pg.locator("[data-testid=settings-nav] svg.ic").count() >= 10, str(pg.locator("[data-testid=settings-nav] svg.ic").count()))
        for sec in SECTIONS:
            loc = pg.locator(f"[data-testid=settings-nav-{sec}]")
            if not loc.count():
                continue
            loc.dispatch_event("click"); pg.wait_for_timeout(450)
            shot(pg, f"config-{sec}-{tag}")
            if AFTER:
                check(f"config/{sec} {tag}: sem emoji", not emoji_leaks(pg), str(emoji_leaks(pg)))
                check(f"config/{sec} {tag}: sem corte lateral", not overflow_x(pg, "#settings .st-card, #settings .st-content"))
            if mob:
                pg.locator("[data-testid=settings-back]").dispatch_event("click"); pg.wait_for_timeout(250)
        if AFTER:
            check(f"sem erros de JS (config {tag})", not errs, str(errs)[:200])
        ctx.close()

    # ------- tela Início e barra lateral do Início: aba com emoji salvo mostra o ícone -------
    for (w, h, mob, theme) in ((390, 844, True, "dark"), (390, 844, True, "light"), (1280, 800, False, "dark"), (1280, 800, False, "light")):
        tag = f"{w}-{theme}"
        ctx, pg, errs = new_page(b, w, h, mob, theme, start="home")
        check(f"home {tag}: aberta", screen(pg) == "home-scr", screen(pg))
        for where, sel in (("home", "[data-testid=home-recent-tab]"), ("barra do Início", "[data-testid=sbh-recent-tab]")):
            if where != "home" and mob:
                pg.locator("[data-testid=home-drawer]").click(); pg.wait_for_timeout(400)
            row = pg.locator(sel + ":visible", has_text="quinta")
            ok = row.count() == 1
            check(f"{where} {tag}: aba antiga com ícone Bug", ok and row.locator("[data-icon=bug]").count() == 1)
            check(f"{where} {tag}: sem o emoji cru", ok and "🐛" not in row.inner_text(), row.inner_text() if ok else "linha ausente")
            shot(pg, f"{'home' if where == 'home' else 'home-sidebar'}-{tag}")
        check(f"sem erros de JS (Início {tag})", not errs, str(errs)[:200])
        ctx.close()

    # menu global + toast de permissao + modal de nome (1280, claro e escuro)
    for theme in ("dark", "light"):
        ctx, pg, errs = new_page(b, 1280, 800, False, theme)
        pg.evaluate("""() => { const b = [...document.querySelectorAll('button')].find(x => /menu|⋯|☰|mais/i.test((x.getAttribute('aria-label')||'') + (x.title||'') + x.textContent)); if (b) b.click(); }""")
        pg.wait_for_timeout(400)
        shot(pg, f"menu-1280-{theme}")
        if AFTER:
            check(f"menu global {theme}: sem emoji", not emoji_leaks(pg), str(emoji_leaks(pg)))
        ctx.close()

    # ------- modal de nome com tags (icones) + nomes antigos com emoji -------
    for (w, h, mob, theme) in ((390, 844, True, "dark"), (390, 844, True, "light"), (1280, 800, False, "dark"), (1280, 800, False, "light")):
        ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mob, is_mobile=mob)
        ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
        pg = ctx.new_page()
        pg.goto(f"http://127.0.0.1:{A.port}/e2e/tab-name-modal/index.html")
        pg.wait_for_selector(".tnm-modal")
        pg.wait_for_timeout(300)
        shot(pg, f"modal-nome-{w}-{theme}")
        if AFTER:
            check(f"modal nome {w}-{theme}: 8 tags como icone", pg.locator(".tnm-emoji svg.ic").count() == 8, str(pg.locator(".tnm-emoji svg.ic").count()))
            check(f"modal nome {w}-{theme}: sem emoji visivel", not emoji_leaks(pg), str(emoji_leaks(pg)))
            pg.locator("[data-tag=bug]").dispatch_event("click")
            val = pg.locator(".tnm-input").input_value()
            check(f"modal nome {w}-{theme}: tag Bug grava o emoji no nome (compat.)", val.startswith("🐛 "), val)
        ctx.close()
    if AFTER:
        ctx = b.new_context()
        pg = ctx.new_page()
        pg.goto(BASE)
        res = pg.evaluate("""async () => { const m = await import('/src/utils/iconMap.js');
            return [m.splitLeadingTag('🐛 login quebrado'), m.splitLeadingTag('🚀  deploy'), m.splitLeadingTag('sem tag'), m.splitLeadingTag('✨ x')]; }""")
        check("mapa de tags: emoji salvo -> icone na exibicao", res[0] == {"icon": "bug", "rest": "login quebrado"} and res[1]["icon"] == "rocket" and res[2]["icon"] is None and res[3]["icon"] == "sparkles", str(res))
        ctx.close()
        ctx, pg, errs = new_page(b, 1280, 800, False)
        check("aba antiga com emoji salvo: sidebar mostra icone Bug", pg.locator(".sidebar [data-icon=bug]").count() >= 1, str(pg.locator("[data-icon]").count()))
        shot(pg, "sidebar-tag-antiga-1280")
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
