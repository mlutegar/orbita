"""Órbita P10.1.37 - composer fixo e abertura no fim do Brain. A API é MOCKADA (só o frontend roda, via vite); dados 100% sintéticos.

  python e2e/p10-1-37/check.py --out <pasta> [--port 5337]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5337)
ap.add_argument("--theme", default="dark")
ap.add_argument("--small", action="store_true", help="inclui o viewport 320x640")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
vite = subprocess.Popen(["node", os.path.join(A.root, "node_modules", "vite", "bin", "vite.js"), "--port", str(A.port), "--host", "127.0.0.1", "--strictPort"], cwd=A.root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)   # node direto: o PID é o do vite
for _ in range(120):
    try:
        urllib.request.urlopen(BASE, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails = []
def CONV():
    msgs = [{"id": f"m{i}", "seq": i, "role": "user" if i % 2 else "assistant", "content": f"mensagem {i} " + "texto longo " * 40, "status": "done", "created_at": "2026-12-25T10:00:00"} for i in range(1, 41)]
    return {"ok": True, "conversation": {"id": "c1", "engine": ""}, "messages": msgs, "linked": [], "link": None, "suggestion": None, "session": None, "run": None}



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
    {"path": "C:/proj/projeto-alfa", "name": "projeto-alfa", "available": True, "active": True}, {"path": "C:/proj/projeto-beta", "name": "projeto-beta", "available": True, "active": True}]}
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
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "usuario@exemplo.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path == "/api/obrain/config": return J(BRAIN_CFG)
    if path == "/api/obrain/conversation": return J(CONV())
    if path == "/api/obrain/run": return J({"ok": True, "run": None, "messages": []})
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


def screen_on(pg, sel):  # tela com classe 'on'
    return pg.locator(sel + ".on").count() == 1


def open_page(ctx, url=BASE, wait=".scr.on"):
    pg = ctx.new_page(); pg.route("**/api/**", handler); pg.goto(url)
    pg.wait_for_selector(wait, timeout=30000); pg.wait_for_timeout(900)
    return pg


def settle(pg):
    pg.wait_for_timeout(500)


def current_screen(pg):
    return pg.evaluate("(() => { const o = document.querySelector('.scr.on'); return o ? o.id : null })()")


def set_pref(pg, value):
    pg.locator("[data-testid=start-pref]").select_option(value)


def go_settings_general(pg):
    # abre Configurações pelo menu/rail; a pref está em Geral
    pg.evaluate("window.location.hash = ''")
    pg.locator("[data-testid=mode-abas]").first.click() if pg.locator("[data-testid=mode-abas]").count() else None



def geom(pg):
    return pg.evaluate("""(() => { const s = document.querySelector('[data-testid=ob-scroll]'); const c = document.querySelector('.ob-composer'); const vh = window.innerHeight;
      const r = c ? c.getBoundingClientRect() : null; const sr = s ? s.getBoundingClientRect() : null;
      return {top: s && s.scrollTop, max: s && (s.scrollHeight - s.clientHeight), docScroll: document.scrollingElement.scrollTop, cb: r && r.bottom, ct: r && r.top, vh, sb: sr && sr.bottom, overflow: s && s.scrollHeight > s.clientHeight} })()""")

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mobile in (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True)) + ((("mobile320", {"width": 320, "height": 640}, True),) if A.small else ()):
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script("try{ if(!localStorage.getItem('_i')){ localStorage.clear(); localStorage.setItem('_i','1'); localStorage.setItem('theme','" + A.theme + "') } }catch(e){}")
        pg = open_page(ctx)
        pg.locator("[data-testid=mode-brain]:visible").first.click() if pg.locator("[data-testid=mode-brain]:visible").count() else pg.locator("[data-testid=home-brain]").click()
        pg.wait_for_selector("[data-testid=ob-picker-item]", timeout=10000); pg.locator("[data-testid=ob-picker-item]").first.click()
        pg.wait_for_selector("[data-testid=ob-scroll]", timeout=10000); pg.wait_for_timeout(1200)
        print(pg.evaluate("""(() => { let e = document.querySelector('[data-testid=ob-scroll]'); const o=[]; while (e && e !== document.body) { const c=getComputedStyle(e); o.push((e.id||'')+'.'+String(e.className).slice(0,40)+' h='+Math.round(e.getBoundingClientRect().height)+' disp='+c.display+' ov='+c.overflowY+' pos='+c.position); e=e.parentElement } return o.join('\\n') })()"""))
        g = geom(pg); print(tag, g)
        pg.screenshot(path=os.path.join(A.out, tag + "-1-abre.png"))
        check(tag + ": histórico longo rola", g["overflow"])
        check(tag + ": abre na última mensagem", g["max"] - g["top"] < 8, str(g))
        check(tag + ": composer dentro da tela e fixo", g["cb"] <= g["vh"] + 1 and g["ct"] > g["sb"] - 2 and g["docScroll"] == 0, str(g))
        # sobe, troca de modo e volta: posição preservada
        pg.evaluate("document.querySelector('[data-testid=ob-scroll]').scrollTop = 600"); pg.wait_for_timeout(300)
        pg.locator("[data-testid=mode-abas]:visible").first.click(); pg.wait_for_timeout(500)
        pg.locator("[data-testid=mode-brain]:visible").first.click(); pg.wait_for_timeout(1000)
        g2 = geom(pg); print(tag, "volta", g2)
        check(tag + ": troca de modo preserva a posição", abs(g2["top"] - 600) < 8, str(g2))
        pg.screenshot(path=os.path.join(A.out, tag + "-2-volta.png"))
        ctx.close()
    b.close()
vite.terminate()
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
