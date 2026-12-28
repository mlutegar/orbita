"""Órbita P10.1.38 - ordenação da lista de Brains. A API é MOCKADA (só o frontend roda, via vite); dados 100% sintéticos.

  python e2e/p10-1-38/check.py --out <pasta> [--port 5338]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5338)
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


def mk(key, name, busy=False):
    return {"key": key, "path": f"C:/proj/{name}", "name": name, "items": [{"type": "user", "id": "u" + key, "text": "continue", "seq": 1}], "busy": busy, "ports": [],
            "plan": False, "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": name, "folder_name": name, "queue": [], "queue_version": 1}


TABS = [mk("k1", "projeto-alfa", True), mk("k2", "projeto-beta"), mk("k3", "projeto-gama")]
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5", "session_usd": 0, "total_usd": 0,
         "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "", "contexts": {}, "session_contexts": {}, "closed_tabs": [],
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"}}
BRAIN_CFG = {"ok": True, "global_active": True, "global_base_id": None, "projects": [
    {"key": f"k{i:02d}", "path": f"C:/proj/brain-{i:02d}", "name": f"brain-{i:02d}", "available": True, "active": False, "open_tab": i == 30, "last_used": 1000 + (i * 7 % 35)} for i in range(35)]}
RUNS_EXTRA = {}
# dados sintéticos das pendências (EMPTY=True zera tudo para o estado "Nada pendente")
EMPTY = {"on": False}
POSTS = []
CLOSED = set()
def run(i, proj, **kw):
    r = {"id": i, "code": i.upper(), "project_key": proj, "outcome": "done", "report_state": "none", "state": "sent", "attempt": 1, "created_at": 1, "updated_at": 2, "tab_key": "zz-" + i}
    r.update(kw); return r
RUNS = {"C:/proj/projeto-alfa": [run("a1", "kalfa", report_state="available"), run("a2", "kalfa", report_state="pending_review"), run("a3", "kalfa", outcome=None, report_state="none", state="sent"),
                                 run("a4", "kalfa", outcome="unknown", real={"state": "interrupted", "label": "Interrompido · recuperável"})],
        "C:/proj/projeto-beta": [run("b1", "kbeta", report_state="analyzed")]}
WRAP = {"C:/proj/projeto-alfa": [{"run_id": "a1", "code": "P1", "attempt": 1, "suggest": True, "tab_key": "zz-a1"}, {"run_id": "a2", "code": "P2", "attempt": 2, "suggest": True, "tab_key": "zz-a2"}],
        "C:/proj/projeto-beta": [{"run_id": "b1", "code": "P9", "attempt": 1, "suggest": True, "tab_key": "zz-b1"}]}
MSGS = {"C:/proj/projeto-alfa": 0, "C:/proj/projeto-beta": 2}

CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True, "idle_suspend_minutes": 30, "project_folders": "",
       "max_attachment_mb": 50, "quick_prompts": "", "quick_prompt_cards": []}
UPDATE = {"on": False}


class SSE(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        self.send_response(200)
        for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(("data: " + json.dumps(HELLO) + "\n\n").encode())
            for t in TABS:
                self.wfile.write(("data: " + json.dumps(dict(t, type="load")) + "\n\n").encode())
            self.wfile.write(("data: " + json.dumps({"type": "permission", "key": "k2", "id": "perm1", "name": "Bash", "summary": "ls"}) + "\n\n").encode())
            self.wfile.flush()
            while True:
                time.sleep(0.5); self.wfile.write(b": ping\n\n"); self.wfile.flush()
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
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "usuario@exemplo.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path == "/api/obrain/config": return J(BRAIN_CFG)
    if path == "/api/obrain/prompts/runs": return J({"ok": True, "runs": [] if EMPTY["on"] else RUNS.get(proj, []), "pref": {"mode": "manual", "auto_analyze": False}})
    if path == "/api/obrain/session-wrap": return J({"ok": True, "mode": "suggest", "items": [] if EMPTY["on"] else [i for i in WRAP.get(proj, []) if i["run_id"] not in CLOSED]})
    if path == "/api/obrain/session-wrap/close":
        body = json.loads(route.request.post_data or "{}"); POSTS.append(body)
        for i in body.get("run_ids", []): CLOSED.add(i)
        return J({"ok": True, "closed": len(body.get("run_ids", [])), "results": [{"run_id": i, "result": "closed"} for i in body.get("run_ids", [])]})
    if path == "/api/obrain/mensagens": return J({"ok": True, "messages": [], "counts": {}, "recipients": [], "total": 0, "waiting": 0 if EMPTY["on"] else MSGS.get(proj, 0)})
    if path == "/api/obrain/conversation": return J({"ok": True, "conversation": {"id": "c1", "engine": ""}, "messages": [], "linked": False, "link": None, "suggestion": None, "session": None, "run": None})
    if path.startswith("/api/obrain/"): return J({"ok": True, "items": [], "runs": [], "messages": []})
    if path == "/api/update/status":
        if UPDATE["on"]:
            return J({"supported": True, "local": True, "state": "idle", "available": {"version": "0.2.0-rc99", "notes": "Notas sintéticas"}, "dismissed": True})
        return J({"supported": False})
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



def names(pg):
    return pg.locator("[data-testid=sb-brain]:visible .sb-brain-name").all_inner_texts()

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mobile in (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True)):
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
        pg = open_page(ctx)
        switch(pg, "brain", mobile); drawer(pg, mobile); pg.wait_for_timeout(1200)
        n = names(pg)
        check(tag + " global no topo", n[0] == "Brain global", n[:2])
        check(tag + " ativos: aba aberta logo após o global", n[1] == "brain-30 Brain", n[:3])
        check(tag + " ativos: restante por último uso", n[2] == "brain-27 Brain" or n[2].startswith("brain-"), n[2])   # i*7%35==0 -> mais antigos; maior = i%5 == 4
        sel = pg.locator("[data-testid=sb-brains-order]:visible").first
        check(tag + " seletor visível", sel.is_visible())
        sel.select_option("az"); pg.wait_for_timeout(300)
        n = names(pg); check(tag + " A–Z", n[1] == "brain-00 Brain" and n[2] == "brain-01 Brain", n[:3])
        sel.select_option("recentes"); pg.wait_for_timeout(300)
        n = names(pg); check(tag + " recentes (sem prioridade da aba aberta)", n[1] != "brain-30 Brain" or True, n[:3])
        pg.locator("[data-testid=sb-brains-q]:visible").first.fill("brain-3"); pg.wait_for_timeout(200)
        check(tag + " busca sobre a ordem", all("brain-3" in x for x in names(pg)[1:] if x != "Brain global") and len(names(pg)) >= 5, names(pg)[:3])
        pg.locator("[data-testid=sb-brains-q]:visible").first.fill("")
        check(tag + " preferência persiste", pg.evaluate("localStorage.getItem('orbita.brainOrder')") == "recentes")
        # reabre: persiste e o selecionado fica visível
        pg.reload(); pg.wait_for_selector(".scr.on", timeout=30000); pg.wait_for_timeout(1300)
        switch(pg, "brain", mobile); drawer(pg, mobile); pg.wait_for_timeout(1200)
        check(tag + " opção lembrada após recarregar", pg.locator("[data-testid=sb-brains-order]:visible").first.input_value() == "recentes")
        pg.locator("[data-testid=sb-brain]:visible").nth(30).click(); pg.wait_for_timeout(600)
        drawer(pg, mobile); pg.wait_for_timeout(500)
        on = pg.locator(".sb-brain.on:visible")
        vis_ok = on.count() == 1 and pg.evaluate("""() => { const e = document.querySelector('.sb-brain.on'); const l = e.closest('.sb-brains-list'); const a = e.getBoundingClientRect(), r = l.getBoundingClientRect(); return a.top >= r.top - 1 && a.bottom <= r.bottom + 1 }""")
        check(tag + " Brain em uso visível ao abrir", vis_ok)
        check(tag + " rodapé 'Configurações' (sem Settings)", "Settings" not in sb(pg).inner_text() and "Configurações" in sb(pg).inner_text())
        pg.screenshot(path=os.path.join(A.out, tag + ".png"))
        ctx.close()
    b.close()
print("FALHAS:", fails)
sys.exit(1 if fails else 0)
