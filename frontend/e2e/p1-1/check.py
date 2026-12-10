"""Órbita P1.1 - painel "Motor Claude", cartao de erro classificado, faixa de estado da mensagem e
"Recuperar sessao". API MOCKADA (sem Claude, sem servidor real, sem conta); so o frontend roda (vite).

  python e2e/p1-1/check.py --out <pasta> [--port 5311]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5311)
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


ERR = {"type": "error", "id": "e1", "text": "Claude Code desatualizado — O Claude Code utilizado pelo Órbita (2.1.251) está desatualizado e não é compatível com o modelo selecionado (exige 2.1.280 ou mais novo). Seu histórico foi preservado.",
       "kind": "version_incompatible", "title": "Claude Code desatualizado",
       "next_step": "Atualize o Claude Code (Configurações > Motor Claude > Atualizar Claude Code) e use “Recuperar sessão” para retomar.",
       "details": "Prompt is too long · automatic compaction failed: API Error: 400 Claude Code 2.1.251 does not support this model; version 2.1.280 or newer is required.", "recoverable": True}
TAB = {"key": "k1", "path": "C:/proj/lavmac-sistema", "name": "lavmac-sistema", "items": [{"type": "user", "id": "u1", "text": "continue a tarefa", "seq": 1}, ERR],
       "busy": False, "ports": [], "plan": False, "model": "claude-opus-5-5", "backend": "claude", "provider": "claude",
       "project_name": "lavmac-sistema", "folder_name": "lavmac-sistema"}
HELLO = {"type": "hello", "tabs": [TAB], "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-opus-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "contexts": {}, "session_contexts": {}, "closed_tabs": [],
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "max_attachment_mb": 50, "quick_prompts": "", "quick_prompt_cards": []}
RT = {"local": True, "orbita_version": "0.2.0-rc17", "sdk_version": "0.2.189", "os": "darwin", "arch": "arm64",
      "effective": {"version": "2.1.251", "origin": "externo", "kind": "externo"},
      "external": {"version": "2.1.251", "path": True, "source": "path"}, "bundled": {"version": "", "present": False}, "differs": False,
      "models": [{"model": "claude-opus-5-5", "status": "incompativel", "required": "2.1.280", "level": "confirmado", "cli_version": "2.1.251"},
                 {"model": "claude-sonnet-5-5", "status": "aviso", "required": "2.1.284", "level": "reportado", "cli_version": "2.1.251"}],
      "incompatible": ["claude-opus-5-5"],
      "update": {"status": "desatualizado", "latest": "2.1.337", "latest_error": "", "last_check": time.time(), "last_result": None},
      "actions": {"update_claude_code": True, "update_orbita": False, "why": "O Órbita usa o Claude Code instalado neste computador (externo): `claude update` o atualiza."},
      "active_sessions": 0}
SEND = {"status": 404, "body": {"ok": False, "code": "session_not_found", "state": "rejected", "error": "Esta sessão não existe mais neste Órbita. Reabra o projeto; a mensagem NÃO foi enviada."}}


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
            while True:
                time.sleep(5); self.wfile.write(b": ka\n\n"); self.wfile.flush()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB = A.port + 1000
threading.Thread(target=_Srv(("127.0.0.1", HUB), SSE).serve_forever, daemon=True).start()
CALLS = []


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    body = route.request.post_data or ""

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "m@exemplo.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path.startswith("/api/claude-runtime"): return J(RT)
    if path == "/api/send":
        CALLS.append(json.loads(body or "{}")); return J(SEND["body"], SEND["status"])
    if path == "/api/runs": return J({"key": "k1", "known": True, "busy": False, "stuck": "", "process_alive": None, "runs": [], "pending": []})
    if path == "/api/session/recover":
        d = json.loads(body or "{}")
        if d.get("action") == "cancel": return J({"ok": True})
        return J({"ok": True, "busy": True, "stuck": "process_dead", "process_alive": False, "runs": [], "pending": [{"msg_id": "m1"}],
                  "incompatible": {"kind": "version_incompatible", "message": "O Claude Code utilizado pelo Órbita está desatualizado.", "next_step": "Atualize o Claude Code."},
                  "options": [{"id": "update_runtime"}, {"id": "cancel", "needs_confirm": True}, {"id": "reconnect"}, {"id": "draft"}],
                  "warning": "Há execuções com resultado desconhecido: podem ter alterado arquivos. O Órbita NÃO as repete sozinho."})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path == "/api/bg_tasks": return J({"tasks": [], "waiting": None})
    if path in ("/api/claude-login/check",): return J({"state": "authenticated", "logged_in": True, "is_admin": True})
    if path.startswith("/api/claude-login/"): return J({"active": False, "state": "idle"})
    if path.startswith("/api/codex-login"): return J({"logged_in": False, "detail": "", "found": True})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/update/status": return J({"supported": False})
    if path == "/api/devices": return J({"devices": []})
    if path == "/api/diagnostics": return J({}, 500)   # painel antigo fora do escopo deste e2e
    if path == "/api/claude/cli": return J({}, 500)
    return J({}, 404)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script("try{localStorage.setItem('theme','dark')}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    # 1. cartao de erro classificado + envio recusado
    check("cartao de erro classificado", pg.locator("[data-testid=err-card][data-kind=version_incompatible]").count() == 1)
    check("detalhes tecnicos disponiveis", pg.locator("[data-testid=err-card] details").count() == 1)
    ta = pg.locator("textarea").last
    ta.fill("mensagem curta de teste")
    pg.locator("button[title^=Enviar]").click()
    try:
        pg.wait_for_selector("[data-testid=run-status][data-state=failed]", timeout=8000)
    except Exception:
        pg.screenshot(path=os.path.join(A.out, "debug-falha.png")); print("CALLS", CALLS, errs)
        subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True); raise
    check("mensagem recusada NAO parece enviada", pg.locator("[data-testid=run-status]").get_attribute("data-state") == "failed")
    check("msg_id enviado ao backend", bool(CALLS and CALLS[0].get("msg_id", "").startswith("m_")), str(CALLS[:1]))
    check("texto restaurado no campo", ta.input_value() == "mensagem curta de teste")
    pg.screenshot(path=os.path.join(A.out, "1-erro-e-estado.png"))
    # 2. recuperar sessao
    pg.locator("[data-testid=run-recover]").click()
    pg.wait_for_selector("[data-testid=recover-modal]", timeout=8000)
    check("retomar desabilitado enquanto incompativel", pg.locator("[data-testid=recover-reconnect]").is_disabled())
    pg.locator("[data-testid=recover-cancel]").click()
    check("cancelar exige confirmacao", pg.locator("[data-testid=recover-cancel-confirm]").count() == 1)
    pg.screenshot(path=os.path.join(A.out, "2-recuperar-sessao.png"))
    pg.keyboard.press("Escape")
    # 3. painel do motor Claude
    pg.evaluate("""() => { const re=/settings|configura/i; const b=[...document.querySelectorAll('button,[role=menuitem],a')].find(x=>x.offsetParent!==null&&re.test((x.getAttribute('aria-label')||'')+' '+(x.title||'')+' '+(x.textContent||''))); b&&b.click() }""")
    pg.wait_for_timeout(600)
    nav = pg.locator("[data-testid=settings-nav-diagnostico]")
    if nav.count(): nav.first.click()
    pg.wait_for_selector("[data-testid=claude-runtime]", timeout=15000)
    pg.wait_for_timeout(800)
    check("aviso de incompatibilidade", pg.locator("[data-testid=runtime-incompatible]").count() == 1)
    check("compat por modelo", pg.locator("[data-testid=compat-claude-opus-5-5]").count() == 1)
    check("botao atualizar claude code", pg.locator("[data-testid=runtime-update]").count() == 1)
    pg.locator("[data-testid=claude-runtime]").screenshot(path=os.path.join(A.out, "3-motor-claude.png"))
    check("sem erros de pagina", not errs, str(errs[:2]))
    b.close()
vite.terminate()
_o = subprocess.run('netstat -ano | findstr ":%d " | findstr LISTENING' % A.port, shell=True, capture_output=True, text=True).stdout
for _l in _o.splitlines():
    subprocess.run("taskkill /F /T /PID " + _l.split()[-1], shell=True, capture_output=True)
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
