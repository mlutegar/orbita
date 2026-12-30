"""Órbita P10.1.44 - avatar, cabeçalho e ações das respostas do Brain. A API é MOCKADA (só o frontend roda, via vite); dados 100% sintéticos.

  python e2e/p10-1-44/check.py --out <pasta> [--port 5344]
"""
import argparse, datetime, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5344)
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
NOW = datetime.datetime.now().replace(hour=0, minute=5, second=0, microsecond=0)
def ts(days): return (NOW - datetime.timedelta(days=days)).timestamp()
def M(i, role, days, content, **kw): return dict({"id": f"m{i}", "seq": i, "role": role, "content": content, "status": "done", "created_at": ts(days)}, **kw)
MSGS = [M(1, "user", 40, "pergunta antiga"), M(2, "assistant", 40, "resposta antiga " * 30, engine="claude"),
        M(3, "user", 1, "pergunta de ontem"), M(4, "assistant", 1, "resposta de ontem", engine="claude"),
        M(5, "user", 0, "pergunta de hoje"), M(6, "assistant", 0, "Primeira parte da resposta. " * 8, engine="claude"),
        M(7, "assistant", 0, "Segunda parte, **sem avatar**.", engine="claude",
          memory_refs=[{"id": "mm1", "kind": "fact", "status": "active", "text": "fato sintético"}, {"id": "mm2", "kind": "decision", "status": "active", "text": "decisão sintética"}],
          sources=[{"type": "kb", "path": "docs/guia.md", "scope": "project"}])]
STREAM = M(9, "assistant", 0, "respondendo agora", status="streaming", engine="claude")
RUN = {"v": None}
def CONV():
    return {"ok": True, "conversation": {"id": "c1", "engine": ""}, "messages": MSGS, "linked": [], "link": None, "suggestion": None, "session": None, "run": None}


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
    if path == "/api/obrain/run": return J({"ok": True, "run": RUN["v"], "messages": [STREAM] if RUN["v"] else []})
    if path == "/api/obrain/send":
        RUN["v"] = {"id": "r1", "status": "running"}
        return J({"ok": True, "run": RUN["v"], "user_message": M(8, "user", 0, "nova pergunta"), "assistant_message": STREAM})
    if path == "/api/tts/status": return J({"available": True, "voices": []})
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


def open_page(ctx):
    pg = ctx.new_page(); pg.route("**/api/**", handler); pg.goto(BASE)
    pg.wait_for_selector(".scr.on", timeout=30000); pg.wait_for_timeout(900)
    return pg

GEOM = """(() => { const q = (s) => [...document.querySelectorAll(s)]; const b = (e) => e.getBoundingClientRect();
  const a = q('[data-testid=ob-msg-assistant]'); const av = q('.ob-avatar')[0]; const meta = a[0].querySelector('.ob-meta b');
  const s = document.querySelector('[data-testid=ob-scroll]'); const c = document.querySelector('.ob-composer');
  return { av: [b(av).width, b(av).height, getComputedStyle(av).borderRadius, getComputedStyle(av).backgroundColor],
    nameX: b(meta).left, textX: a.map(x => b(x.querySelector('[data-testid=ob-body]')).left), avPer: a.map(x => x.querySelectorAll('.ob-avatar').length),
    dates: q('[data-testid=ob-date]').map(e => e.textContent), titles: q('[data-testid=ob-date]').map(e => e.title),
    targets: q('.ob-acts .ob-act').map(e => Math.min(b(e).width, b(e).height)), labels: q('.ob-acts button').filter(e => !e.getAttribute('aria-label')).length,
    hover: s.scrollWidth - s.clientWidth, bottom: s.scrollHeight - s.clientHeight - s.scrollTop, cb: b(c).bottom, vh: innerHeight, doc: document.scrollingElement.scrollTop } })()"""

with sync_playwright() as p:
    br = p.chromium.launch()
    for theme in ("dark", "light"):
        for tag, vp, mobile in (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True)):
            T = f"{tag}-{theme}"; RUN["v"] = None
            ctx = br.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, permissions=["clipboard-read", "clipboard-write"])
            ctx.add_init_script("try{ localStorage.clear(); localStorage.setItem('theme','" + theme + "') }catch(e){}")
            pg = open_page(ctx)
            pg.locator("[data-testid=mode-brain]:visible").first.click() if pg.locator("[data-testid=mode-brain]:visible").count() else pg.locator("[data-testid=home-brain]").click()
            pg.wait_for_selector("[data-testid=ob-picker-item]", timeout=10000); pg.locator("[data-testid=ob-picker-item]", has_text="projeto-alfa").first.click()
            pg.wait_for_selector("[data-testid=ob-avatar]", timeout=10000); pg.wait_for_timeout(1200)
            g = pg.evaluate(GEOM)
            pg.screenshot(path=os.path.join(A.out, T + ".png"))
            size = 28 if mobile else 36
            check(T + ": avatar redondo no tamanho", g["av"][:3] == [size, size, "50%"], str(g["av"]))
            check(T + ": avatar só na primeira do grupo", g["avPer"] == [1, 1, 1, 0], str(g["avPer"]))
            check(T + ": texto alinhado ao nome", all(abs(x - g["nameX"]) < 1 for x in g["textX"]), str((g["nameX"], g["textX"])))
            check(T + ": datas relativas", len(g["dates"]) == 3 and g["dates"][0][2] == "/" and g["dates"][1:] == ["Ontem, 00:05", "Hoje, 00:05"], str(g["dates"]))
            check(T + ": title com data completa e modelo", all("claude" in t and "de 20" in t for t in g["titles"]), str(g["titles"][:1]))
            check(T + ": botões com aria-label", g["labels"] == 0)
            if mobile:
                check(T + ": alvos >= 40px", min(g["targets"]) >= 40, str(g["targets"]))
                check(T + ": rótulos ocultos", not pg.locator(".ob-act-t").first.is_visible())
            else:
                check(T + ": rótulos visíveis", pg.locator(".ob-act-t").first.is_visible())
            check(T + ": sem rolagem horizontal, abre no fim, composer na tela", g["hover"] <= 0 and g["bottom"] < 8 and g["cb"] <= g["vh"] + 1 and g["doc"] == 0, str(g))
            last = pg.locator("[data-testid=ob-msg-assistant]").last
            last.locator("[data-testid=ob-copy]").click()
            check(T + ": copiar", "Segunda parte" in pg.evaluate("navigator.clipboard.readText()"))
            last.locator("[data-testid=ob-memnote] > summary").click(); last.locator("[data-testid=ob-sources] > summary").click()
            check(T + ": memória e origem abrem", last.locator("text=fato sintético").is_visible() and last.locator("text=docs/guia.md").is_visible())
            last.locator("[data-testid=tts-cfg]").click(); check(T + ": ajustes de voz abrem", last.locator("[data-testid=tts-panel]").is_visible()); last.locator("[data-testid=tts-cfg]").click()
            last.locator("[data-testid=tts-btn]").click(); check(T + ": ouvir pede autorização", pg.locator("[data-testid=tts-consent]").is_visible()); pg.locator("[data-testid=tts-consent] button", has_text="Cancelar").click()
            last.locator("[data-testid=ob-savemsg-btn]").click()
            check(T + ": salvar como mensagem abre o formulário", last.locator("[data-testid=ob-mc-form]").is_visible())
            pg.screenshot(path=os.path.join(A.out, T + "-abertos.png"))
            pg.fill("[data-testid=ob-input]", "nova pergunta"); pg.locator("[data-testid=ob-send]").click()
            pg.wait_for_selector(".ob-caret", timeout=10000); pg.wait_for_timeout(600)
            s = pg.locator("[data-testid=ob-msg-assistant]").last
            check(T + ": streaming com cabeçalho e sem ouvir/salvar", s.locator(".ob-avatar").count() == 1 and s.locator("[data-testid=tts-btn], [data-testid=ob-savemsg-btn]").count() == 0 and pg.locator("[data-testid=ob-cancel]").is_visible())
            ctx.close()
    br.close()
vite.terminate()
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
