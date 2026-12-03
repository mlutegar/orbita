"""Harness do P61: vite + API simulada + SSE de verdade (sem Claude, sem servidor)."""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, queue, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--phase", default="after")
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5261)
A = ap.parse_args()
AFTER = A.phase == "after"
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"


def start_vite():
    p = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE, timeout=1)
            return p
        except Exception:
            time.sleep(0.5)
    return p


def stop_vite(p):
    subprocess.run(f"taskkill /F /T /PID {p.pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tab(key, name, path="/home/orbita/plataforma", **kw):
    t = {"key": key, "path": path, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
         "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": "", "folder_name": ""}
    t.update(kw)
    return t


def hello(tabs):
    return {"type": "hello", "tabs": tabs, "auto": True, "auto_level": "tudo", "backend": "claude",
            "claude_model": "claude-sonnet-5-5", "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {},
            "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "", "contexts": {}, "session_contexts": {}, "closed_tabs": [],
            "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": tabs[0]["key"] if tabs else None}}


def events_for(tabs):
    return [hello(tabs)] + [dict(t, type="load") for t in tabs]


class Hub:
    def __init__(self):
        self.q, self.initial, self.gen = queue.Queue(), [], 0


HUB = Hub()


class SSEHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _w(self, txt):
        self.wfile.write(txt.encode("utf-8")); self.wfile.flush()

    def do_GET(self):
        self.send_response(200)
        for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        gen = HUB.gen
        try:
            for e in HUB.initial:
                self._w("data: " + json.dumps(e) + "\n\n")
            last = time.time()
            while HUB.gen == gen:
                try:
                    self._w("data: " + json.dumps(HUB.q.get(timeout=0.2)) + "\n\n")
                except queue.Empty:
                    if time.time() - last > 10:
                        self._w(": ka\n\n"); last = time.time()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB_PORT = A.port + 1000
threading.Thread(target=_Srv(("127.0.0.1", HUB_PORT), SSEHandler).serve_forever, daemon=True).start()

CALLS = []
MOCK = {"post": {}, "get": {}}   # path -> callable(body)->(status, obj)
PROJECTS = {"folders": [{"path": "/home/orbita/plataforma", "name": "plataforma"}], "quick": [], "default_parent": "/home/orbita",
            "scan_roots": ["/home/orbita"], "roots_setup": {"needed": False, "suggestions": []}}
ME = {"db_enabled": True, "id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True}


def new_page(b, w, h, mobile, theme="dark", events=None):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    CALLS.clear()
    HUB.gen += 1
    while not HUB.q.empty():
        HUB.q.get_nowait()
    HUB.initial = events or []

    def handler(route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
        def J(o, st=200):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
        raw = route.request.post_data or ""
        body = json.loads(raw) if raw.startswith("{") else {}
        method = route.request.method.lower()
        if path == "/api/events":
            return route.continue_(url=f"http://127.0.0.1:{HUB_PORT}/events")
        fn = MOCK["post" if method == "post" else "get"].get(path)
        if fn:
            CALLS.append((path, body))
            st, obj = fn(body)
            return J(obj, st)
        if path == "/api/auth/me": return J(ME)
        if path == "/api/projects": return J(PROJECTS)
        if path == "/api/models": return J({"claude": {"models": []}})
        if path == "/api/config": return J({"backend": "claude", "auto_aprovar": "perguntar", "quick_prompt_cards": []})
        if path == "/api/default_model": return J({"model": "claude-sonnet-5-5"})
        if path == "/api/quick_prompts": return J({"cards": []})
        if path in ("/api/bg_tasks/all",): return J({"tabs": []})
        if path == "/api/telegram/status": return J({"enabled": False})
        if path == "/api/update/status": return J({"supported": False})
        if path == "/api/claude-login/check": return J({"logged_in": True, "detail": "Logado", "found": True})
        if path == "/api/devices": return J({"devices": []})
        return J({}, 404)
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs
