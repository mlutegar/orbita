"""Órbita P10.1.26 - fila/envio sem espera silenciosa (UI). A API é MOCKADA (só o frontend roda, via vite), mas os payloads de saúde vêm de e2e/p1-2/make_fixtures.py,
que os gera pelo CÓDIGO REAL do backend com subprocessos descartáveis.

  python e2e/p1-2/check.py --out <pasta> [--port 5312]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5326)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
vite = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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


STATE = {"calls": [], "send_ack": None}
EV = []
Q = [{"id": "q1", "text": "rodar a suíte de testes completa", "created_at": time.time()}, {"id": "q2", "text": "gerar o relatório final", "created_at": time.time()}]
TAB = {"key": "k1", "path": "C:/proj/projeto-exemplo", "name": "projeto-exemplo", "items": [{"type": "user", "id": "u1", "text": "continue a migração", "seq": 1}],
       "busy": False, "ports": [], "plan": False, "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude",
       "project_name": "projeto-exemplo", "folder_name": "projeto-exemplo", "queue": [], "queue_version": 1}
HELLO = {"type": "hello", "tabs": [TAB], "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "contexts": {}, "session_contexts": {}, "closed_tabs": [],
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "max_attachment_mb": 50, "quick_prompts": "", "quick_prompt_cards": []}


class SSE(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        self.send_response(200)
        for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(("data: " + json.dumps(HELLO) + "\n\n").encode())
            self.wfile.write(("data: " + json.dumps(dict(TAB, type="load")) + "\n\n").encode())
            self.wfile.flush()
            i = 0
            while True:
                time.sleep(0.2)
                while i < len(EV):
                    self.wfile.write(("data: " + json.dumps(EV[i]) + "\n\n").encode()); i += 1
                self.wfile.flush()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB = A.port + 1000
threading.Thread(target=_Srv(("127.0.0.1", HUB), SSE).serve_forever, daemon=True).start()


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    body = route.request.post_data or ""

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "usuario@exemplo.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path.startswith("/api/claude-runtime"): return J({"local": True, "orbita_version": "0.2.0-rc35", "models": [], "incompatible": [], "effective": {"version": "2.1.341", "origin": "bundled"}, "external": {"version": None}, "bundled": {"present": True, "version": "2.1.341"}, "update": {"last_check": None}, "actions": {}, "active_sessions": 1})
    if path == "/api/send":
        d = json.loads(body or "{}"); STATE["calls"].append(("send", d)); STATE["last_id"] = d.get("msg_id")
        return J(dict(STATE["send_ack"], msg_id=d.get("msg_id")), STATE["send_ack"].get("_http", 200))
    if path == "/api/runs/cancel":
        d = json.loads(body or "{}"); STATE["calls"].append(("cancel", d))
        return J({"ok": True, "state": "cancelled", "text": "meu texto importante", "attachments": []})
    if path == "/api/runs": return J({"runs": [], "pending": []})
    if path == "/api/send/state":
        return J({"key": "k1", "busy": False, "lock_held": True, "stage": {"stage": "preflight", "label": "verificando o Claude Code", "since_s": 42, "msg_id": STATE.get("last_id")},
                  "queue_len": 0, "queue_held": None, "stage_timeout_s": 90,
                  "runs": [{"msg_id": STATE.get("last_id"), "state": "received", "age_s": 42, "wait": "", "cancellable": True}]})
    if path == "/api/session/recover": return J({"error": "travado"}, 500)
    if path == "/api/exec/health": return J({"error": "x"}, 500)
    if path == "/api/bg_tasks": return J({"tasks": [], "waiting": None})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path in ("/api/claude-login/check",): return J({"state": "authenticated", "logged_in": True, "is_admin": True})
    if path.startswith("/api/claude-login/"): return J({"active": False, "state": "idle"})
    if path.startswith("/api/codex-login"): return J({"logged_in": False, "detail": "", "found": True})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/update/status": return J({"supported": False})
    if path == "/api/devices": return J({"devices": []})
    if path.startswith("/api/draft"): return J({"ok": True})
    return J({}, 404)


def send_text(pg, txt):
    ta = pg.locator("#entry"); ta.fill(txt); ta.press("Control+Enter")


def run(pg):
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector("#entry", timeout=30000)
    pg.wait_for_timeout(800)


with sync_playwright() as p:
    b = p.chromium.launch()
    errs = []
    for tag, vp, mobile in (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True)):
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
        ctx.add_init_script("try{localStorage.setItem('theme','dark')}catch(e){}")
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
        run(pg)
        # 1) 'Na fila' mostra o MOTIVO e oferece cancelar; cancelar devolve o texto ao campo
        STATE["send_ack"] = {"ok": True, "run_id": "r1", "state": "queued", "wait": "Esta aba ainda está executando a mensagem anterior; a sua segue em ordem quando ela terminar."}
        send_text(pg, "meu texto importante")
        pg.wait_for_selector("[data-testid=run-status][data-state=queued]", timeout=8000)
        check(tag + ": 'Na fila' exibe o motivo da espera", "executando a mensagem anterior" in pg.locator("[data-testid=run-wait]").inner_text())
        check(tag + ": botao cancelar envio presente", pg.locator("[data-testid=run-cancel-pending]").count() == 1)
        pg.screenshot(path=os.path.join(A.out, tag + "-1-na-fila-com-motivo.png"))
        pg.locator("[data-testid=run-cancel-pending]").click()
        pg.wait_for_function("document.querySelector('#entry').value.includes('meu texto importante')", timeout=8000)
        check(tag + ": cancelar devolve o texto ao campo", True)
        check(tag + ": cancelamento enviou msg_id correto", any(c[0] == "cancel" and c[1].get("msg_id") == STATE["last_id"] for c in STATE["calls"]))
        # 2) falha ANTES de iniciar chega por SSE com erro acionavel (nada de espera muda)
        STATE["send_ack"] = {"ok": True, "run_id": "r2", "state": "received", "wait": ""}
        send_text(pg, "segundo envio")
        pg.wait_for_selector("[data-testid=run-status][data-state=received]", timeout=8000)
        EV.append({"type": "msg_state", "key": "k1", "msg_id": STATE["last_id"], "run_id": "r2", "state": "failed", "error": "stage_timeout", "wait": ""})
        pg.wait_for_selector("[data-testid=run-status][data-state=failed]", timeout=8000)
        check(tag + ": falha mostra erro acionavel e Recuperar sessao", "não respondeu a tempo" in pg.locator("[data-testid=run-error]").inner_text() and pg.locator("[data-testid=run-recover]").count() == 1)
        pg.screenshot(path=os.path.join(A.out, tag + "-2-falha-antes-de-iniciar.png"))
        # 3) recuperacao cuja verificacao completa travou (500): diagnostico leve ainda aparece e permite cancelar
        STATE["send_ack"] = {"ok": True, "run_id": "r3", "state": "received", "wait": ""}
        send_text(pg, "terceiro")
        pg.wait_for_selector("[data-testid=run-status][data-state=received]", timeout=8000)
        pg.locator("[data-testid=run-recover]").click()
        pg.wait_for_selector("[data-testid=recover-send-state]", timeout=8000)
        t = pg.locator("[data-testid=recover-send-state]").inner_text()
        check(tag + ": diagnostico leve independe da verificacao completa", "verificando o Claude Code" in t and "em uso" in t, t[:90])
        pg.screenshot(path=os.path.join(A.out, tag + "-3-recuperar-diagnostico-leve.png"))
        pg.locator("[data-testid=recover-cancel-pending]").click()
        pg.wait_for_selector("[data-testid=recover-msg]", timeout=8000)
        check(tag + ": cancelar pelo modal preserva o texto", "texto foi preservado" in pg.locator("[data-testid=recover-msg]").inner_text())
        ctx.close()
    check("sem erros de pagina", not errs, str(errs[:2]))
    b.close()
vite.terminate()
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)   # só o PID que ESTE script iniciou
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
