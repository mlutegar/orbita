"""Órbita P10.1.40 - abas abertas dentro do modo Brain. A API é MOCKADA (só o frontend roda, via vite); dados 100% sintéticos.

  python e2e/p10-1-40/check.py --out <pasta> [--port 5340]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5340)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
try:   # porta ocupada = servidor de outra execução: medir/testar contra ele daria resultado falso
    urllib.request.urlopen(BASE, timeout=1); sys.exit("porta %d já está em uso; encerre o servidor que VOCÊ iniciou (pelo PID) e rode de novo" % A.port)
except OSError:
    pass
vite = subprocess.Popen(["node", os.path.join(A.root, "node_modules", "vite", "bin", "vite.js"), "--port", str(A.port), "--host", "127.0.0.1", "--strictPort"], cwd=A.root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)   # node direto: o PID é o do vite
import atexit
atexit.register(lambda: os.system("taskkill /F /T /PID %d >NUL 2>&1" % vite.pid))   # so o PID que ESTE script iniciou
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


def mk(key, proj, name, busy=False):
    return {"key": key, "path": f"C:/proj/{proj}", "name": name, "items": [{"type": "user", "id": "u" + key, "text": "continue", "seq": 1, "ts": time.time() - 600}], "busy": busy, "ports": [],
            "plan": False, "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": proj, "folder_name": proj, "queue": [], "queue_version": 1}


ALL = {t["key"]: t for t in (mk("k1", "alfa", "executa", True), mk("k4", "alfa", "ociosa"), mk("k5", "alfa", "concluida"), mk("k6", "alfa", "suja"),
                             mk("k2", "beta", "pergunta"), mk("k3", "beta", "outra"))}
OPEN = set()
EVENTS = []          # eventos SSE emitidos pelas ações (todas as conexões recebem)
CLOSES = []
CLOSED_RUNS = set()


def hello():
    return {"type": "hello", "tabs": [ALL[k] for k in ALL if k in OPEN], "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5", "session_usd": 0,
            "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "", "contexts": {}, "session_contexts": {}, "closed_tabs": [],
            "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k4"}}


BRAIN_CFG = {"ok": True, "global_active": True, "global_base_id": None, "projects": [
    {"path": "C:/proj/alfa", "name": "alfa", "available": True, "active": False}, {"path": "C:/proj/beta", "name": "beta", "available": True, "active": False},
    {"path": "C:/proj/vazio", "name": "vazio", "available": True, "active": False}]}
RUNS = {"C:/proj/alfa": [{"id": "r5", "code": "P18", "project_key": "kalfa", "outcome": "done", "report_state": "analyzed", "state": "sent", "attempt": 1, "created_at": 1, "updated_at": 2, "tab_key": "k5"}],
        "C:/proj/beta": [{"id": "b1", "code": "P1", "project_key": "kbeta", "outcome": None, "report_state": "none", "state": "sent", "attempt": 1, "created_at": 1, "updated_at": 2, "tab_key": "zz-b1"},
                        {"id": "b2", "code": "P2", "project_key": "kbeta", "outcome": "done", "report_state": "available", "state": "sent", "attempt": 1, "created_at": 1, "updated_at": 2, "tab_key": "zz-b2"}]}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True, "idle_suspend_minutes": 30, "project_folders": "",
       "max_attachment_mb": 50, "quick_prompts": "", "quick_prompt_cards": []}


def close_tab(key):
    OPEN.discard(key); EVENTS.append({"type": "closed", "key": key})


class SSE(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        self.send_response(200)
        for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        n = len(EVENTS)

        def send(o): self.wfile.write(("data: " + json.dumps(o) + "\n\n").encode())
        try:
            send(hello())
            for k in [k for k in ALL if k in OPEN]:
                send(dict(ALL[k], type="load"))
            if "k2" in OPEN:
                send({"type": "permission", "key": "k2", "id": "perm1", "name": "Bash", "summary": "ls"})
            self.wfile.flush()
            while True:
                time.sleep(0.15)
                while n < len(EVENTS):
                    send(EVENTS[n]); n += 1
                self.wfile.write(b": ping\n\n"); self.wfile.flush()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB = A.port + 1000
threading.Thread(target=_Srv(("127.0.0.1", HUB), SSE).serve_forever, daemon=True).start()


def handler(route):
    url = route.request.url
    path = url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    q = dict(kv.split("=", 1) for kv in url.split("?", 1)[1].split("&") if "=" in kv) if "?" in url else {}
    from urllib.parse import unquote
    proj = unquote(q.get("project", ""))

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    post = lambda: json.loads(route.request.post_data or "{}")
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/close/check":
        k = unquote(q.get("key", ""))
        if k not in OPEN: return J({"ok": True, "open": False})
        return J({"ok": True, "open": True, "busy": ALL[k]["busy"], "bg": False, "pending": k == "k2",
                  "git": {"state": "dirty", "count": 2} if k == "k6" else {"state": "clean", "count": 0}})
    if path == "/api/close":
        b = post(); CLOSES.append(b); close_tab(b["key"]); return J({"ok": True, "recoverable": True})
    if path == "/api/closed/reopen":
        k = post()["key"]; OPEN.add(k); EVENTS.append(dict(ALL[k], type="load")); return J({"ok": True, "key": k})
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "usuario@exemplo.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path == "/api/obrain/config": return J(BRAIN_CFG)
    if path == "/api/obrain/prompts/runs": return J({"ok": True, "runs": RUNS.get(proj, []), "pref": {"mode": "manual", "auto_analyze": False}})
    if path == "/api/obrain/session-wrap":
        items = [{"run_id": "r5", "code": "P18", "attempt": 1, "suggest": True, "tab_key": "k5"}] if proj == "C:/proj/alfa" and "r5" not in CLOSED_RUNS else []
        return J({"ok": True, "mode": "suggest", "items": items})
    if path == "/api/obrain/session-wrap/close":
        ids = post().get("run_ids", [])
        for i in ids: CLOSED_RUNS.add(i); close_tab("k5")
        return J({"ok": True, "closed": len(ids), "results": [{"run_id": i, "result": "closed"} for i in ids]})
    if path == "/api/obrain/mensagens": return J({"ok": True, "messages": [], "counts": {}, "recipients": [], "total": 0, "waiting": 0})
    if path == "/api/obrain/conversation": return J({"ok": True, "conversation": {"id": "c1", "engine": ""}, "messages": [], "linked": False, "link": None, "suggestion": None, "session": None, "run": None})
    if path.startswith("/api/obrain/"): return J({"ok": True, "items": [], "runs": [], "messages": []})
    if path == "/api/update/status": return J({"supported": False})
    if path == "/api/bg_tasks": return J({"tasks": [], "waiting": None})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path in ("/api/claude-login/check",): return J({"state": "authenticated", "logged_in": True, "is_admin": True})
    if path.startswith("/api/claude-login/"): return J({"active": False, "state": "idle"})
    if path.startswith("/api/codex-login"): return J({"logged_in": False, "detail": "", "found": True})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/devices": return J({"devices": []})
    if path.startswith("/api/draft"): return J({"ok": True})
    if path == "/api/runs": return J({"runs": [], "pending": []})
    return J({}, 404)


def vis(pg, sel):
    return pg.locator(sel).first.is_visible()


def cnt(pg, sel):
    return pg.locator(sel + ":visible").count()


def open_page(ctx, url=BASE, wait=".scr.on"):
    pg = ctx.new_page(); pg.route("**/api/**", handler); pg.goto(url)
    pg.wait_for_selector(wait, timeout=30000); pg.wait_for_timeout(1300)
    return pg


def current_screen(pg):
    return pg.evaluate("(() => { const o = document.querySelector('.scr.on'); return o ? o.id : null })()")


def mode_of_screen(pg):
    return 'brain' if pg.locator('[data-testid=ob-title], [data-testid=ob-picker]').count() and not pg.locator('#entry:visible').count() else 'other'


def drawer(pg, mobile):
    """No celular a barra é uma gaveta: abre pelo botão de menu da tela atual."""
    if not mobile: return
    if cnt(pg, "[data-testid=sidebar]"): return
    pg.evaluate("document.dispatchEvent(new Event('x'))")
    for sel in ("[data-testid=home-drawer]", "[data-testid=ob-sbtoggle]", "[data-testid=ov-drawer]", "[data-testid=pk-drawer]", "[aria-label='Alternar painel lateral']", "[title^='Abrir barra lateral']"):
        if cnt(pg, sel):
            pg.locator(sel + ":visible").first.click(); pg.wait_for_timeout(450); return


def close_drawer(pg, mobile):
    if mobile and cnt(pg, "[data-testid=sidebar]"):
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)


def sb(pg):
    return pg.locator("[data-testid=sidebar]:visible").first


def mode_of(pg):
    # atributo do DOM (a barra do desktop fica montada, mesmo oculta no celular, e a gaveta usa o mesmo modo)
    el = pg.locator("[data-testid=sidebar]:visible")
    return (el if el.count() else pg.locator("[data-testid=sidebar]")).first.get_attribute("data-mode")


def common_footer(pg):
    s = sb(pg)
    return s.locator("button[title^='Configurações']").count() == 1 and s.locator("button[title='Menu global']").count() == 1 and s.locator("button[title='Alternar tema']").count() == 1


def switch(pg, m, mobile):
    pg.locator(f"[data-testid=mode-{m}]:visible").first.click(); pg.wait_for_timeout(700)


def rows(pg):
    return pg.locator("[data-testid=sb-tab]:visible")


def keys(pg):
    return sorted(rows(pg).evaluate_all("els => els.map(e => e.dataset.key)"))


def x(pg, k):
    pg.locator(f"[data-testid=sb-tab][data-key={k}]:visible [data-testid=sb-tab-close]").click(); pg.wait_for_timeout(700)


def badge(pg, name):
    el = pg.locator("[data-testid=sb-brain]:visible", has_text=name + " Brain").locator("[data-testid=sb-brain-tabs]")
    return int(el.inner_text()) if el.count() else 0


with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mobile, theme in (("desktop", {"width": 1280, "height": 900}, False, "dark"), ("mobile", {"width": 390, "height": 844}, True, "light")):
        OPEN.clear(); OPEN.update(ALL); CLOSES.clear(); CLOSED_RUNS.clear()
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, color_scheme=theme)
        ctx.add_init_script("localStorage.setItem('theme', '%s')" % theme)
        pg = open_page(ctx)
        switch(pg, "brain", mobile); drawer(pg, mobile); pg.wait_for_timeout(700)
        pg.locator("[data-testid=sb-brain]:visible", has_text="alfa Brain").click(); pg.wait_for_timeout(700)
        drawer(pg, mobile); pg.wait_for_timeout(700)
        check(tag + " lista do projeto", keys(pg) == ["k1", "k4", "k5", "k6"], keys(pg))
        states = {k: pg.locator(f"[data-testid=sb-tab][data-key={k}]:visible").get_attribute("data-state") for k in ("k1", "k4", "k5")}
        check(tag + " contagem por Brain = lista; sem abas não mostra", (badge(pg, "alfa"), badge(pg, "beta"), badge(pg, "vazio")) == (len(keys(pg)), 2, 0), (badge(pg, "alfa"), badge(pg, "beta"), badge(pg, "vazio")))
        beta = pg.locator("[data-testid=sb-brain]:visible", has_text="beta Brain")
        labels = [beta.locator(f"[data-testid={t}]").get_attribute("aria-label") for t in ("sb-brain-tabs", "sb-brain-runs", "sb-brain-reports")]
        check(tag + " rótulos dos indicadores", labels == ["2 abas abertas", "2 execuções ativas agora", "1 relatório aguardando análise"], labels)
        check(tag + " estados", states == {"k1": "running", "k4": "idle", "k5": "done"}, states)
        t = pg.locator("[data-testid=sb-tab][data-key=k5]:visible").inner_text()
        check(tag + " vínculo com prompt e tempo", "P18" in t and "há 10 min" in t, t)
        pg.locator("[data-testid=sb-tabs-scope-all]:visible").click(); pg.wait_for_timeout(300)
        check(tag + " todas, agrupadas por projeto", len(keys(pg)) == 6 and pg.locator("[data-testid=sb-tabs-group]:visible").all_inner_texts() == ["alfa", "beta"], keys(pg))
        check(tag + " aguardando você", pg.locator("[data-testid=sb-tab][data-key=k2]:visible").get_attribute("data-state") == "waiting")
        check(tag + " filtro salvo", pg.evaluate("localStorage.getItem('orbita.brainTabsScope')") == "all")
        pg.locator("[data-testid=sb-tabs-scope-project]:visible").click(); pg.wait_for_timeout(300)
        if mobile:
            small = pg.evaluate("""() => [...document.querySelectorAll('[data-testid=sb-tabs] button')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 43.5).map(e => e.outerHTML.slice(0, 80))""")
            check(tag + " alvos >= 44 px", not small, small)
        pg.screenshot(path=os.path.join(A.out, tag + ".png"))
        # executando e não commitado: confirmam; cancelar mantém
        for k, why in (("k1", "executando"), ("k6", "não commitadas (2)")):
            x(pg, k)
            box = pg.locator("[data-testid=sb-tab-confirm]:visible")
            check(tag + f" {k} pede confirmação", box.count() == 1 and why in box.inner_text() and not CLOSES)
            pg.locator("[data-testid=sb-tab-confirm-no]:visible").click(); pg.wait_for_timeout(200)
        # ociosa (é a aba ativa): fecha direto, continua no Brain, desfaz
        x(pg, "k4")
        check(tag + " ociosa fecha sem confirmar", CLOSES == [{"key": "k4", "keep": True}] and "k4" not in keys(pg), (CLOSES, keys(pg)))
        check(tag + " continua no Brain", mode_of(pg) == "brain" and current_screen(pg) != "chat", current_screen(pg))
        check(tag + " fechar reduz o número do Brain", badge(pg, "alfa") == 3, badge(pg, "alfa"))
        pg.locator("[data-testid=sb-tab-reopen]:visible").click(); pg.wait_for_timeout(1200)
        check(tag + " reabrir devolve a aba sem sair do Brain", "k4" in keys(pg) and mode_of(pg) == "brain", (keys(pg), current_screen(pg)))
        check(tag + " reabrir devolve o número", badge(pg, "alfa") == 4, badge(pg, "alfa"))
        # lote
        done = pg.locator("[data-testid=sb-tabs-done]:visible")
        check(tag + " botão do lote", done.count() == 1 and "(1)" in done.inner_text())
        done.click(); pg.wait_for_timeout(200)
        check(tag + " lote confirma antes", "k5" in keys(pg))
        pg.locator("[data-testid=sb-tabs-done-yes]:visible").click(); pg.wait_for_timeout(1500)
        check(tag + " lote fecha só as concluídas", keys(pg) == ["k1", "k4", "k6"] and mode_of(pg) == "brain", keys(pg))
        # confirmando: fecha mesmo assim, só aquela
        x(pg, "k1"); pg.locator("[data-testid=sb-tab-confirm-yes]:visible").click(); pg.wait_for_timeout(800)
        check(tag + " confirmado fecha só a escolhida", keys(pg) == ["k4", "k6"] and [c["key"] for c in CLOSES] == ["k4", "k1"], (keys(pg), CLOSES))
        # recolher é lembrado; abrir leva à aba
        pg.locator("[data-testid=sb-tabs-toggle]:visible").click(); pg.wait_for_timeout(200)
        check(tag + " recolhe e lembra", rows(pg).count() == 0 and pg.evaluate("localStorage.getItem('orbita.brainTabsOpen')") == "0")
        pg.locator("[data-testid=sb-tabs-toggle]:visible").click(); pg.wait_for_timeout(200)
        pg.locator("[data-testid=sb-tab][data-key=k6]:visible [data-testid=sb-tab-open]").click(); pg.wait_for_timeout(1200)
        check(tag + " tocar abre a aba", current_screen(pg) != None and mode_of(pg) == "abas" and "suja" in pg.locator("body").inner_text(), (mode_of(pg), current_screen(pg)))
        ctx.close()
    b.close()
print("FALHAS:", fails)
sys.exit(1 if fails else 0)
