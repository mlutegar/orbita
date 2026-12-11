"""Órbita P1.2 - monitor de execução, cancelamento com estados, encerramento forçado, recuperar sessão, fila retida e
tarefas órfãs. A API é MOCKADA (só o frontend roda, via vite), mas os payloads de saúde vêm de e2e/p1-2/make_fixtures.py,
que os gera pelo CÓDIGO REAL do backend com subprocessos descartáveis.

  python e2e/p1-2/check.py --out <pasta> [--port 5312]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5312)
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


FX = lambda n: json.load(open(os.path.join(os.path.dirname(__file__), n), encoding="utf-8"))
HEALTH = FX("health_stuck.json")
LONG = FX("health_long.json")
REC = FX("recover_inspect.json")
BG = FX("bg_tasks_orphan.json")
BG_AFTER = FX("bg_tasks_after.json")
INC = FX("incidents.json")
INC_DIAG = FX("incidents_diag.json")
HELD = FX("queue_held.json")
STATE = {"health": HEALTH, "forced": False, "calls": []}
Q = [{"id": "q1", "text": "rodar a suíte de testes completa", "created_at": time.time()}, {"id": "q2", "text": "gerar o relatório final", "created_at": time.time()}]
TAB = {"key": "k1", "path": "C:/proj/projeto-exemplo", "name": "projeto-exemplo", "items": [{"type": "user", "id": "u1", "text": "continue a migração", "seq": 1}],
       "busy": True, "ports": [], "plan": False, "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude",
       "project_name": "projeto-exemplo", "folder_name": "projeto-exemplo", "queue": Q, "queue_version": 1}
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
            while True:
                time.sleep(5); self.wfile.write(b": ka\n\n"); self.wfile.flush()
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
    if path.startswith("/api/claude-runtime"): return J({"local": True, "orbita_version": "0.2.0-rc20", "models": [], "incompatible": [], "effective": {"version": "2.1.341", "origin": "bundled"}, "external": {"version": None}, "bundled": {"present": True, "version": "2.1.341"}, "update": {"last_check": None}, "actions": {}, "active_sessions": 1})
    if path == "/api/exec/health": return J(STATE["health"])
    if path == "/api/exec/cancel":
        STATE["calls"].append(("cancel", json.loads(body or "{}"))); return J({"ok": True, "created": False, "cancel": HEALTH["cancel"]})
    if path == "/api/exec/force":
        STATE["calls"].append(("force", json.loads(body or "{}")))
        STATE["forced"] = True
        STATE["health"] = dict(HEALTH, busy=False, status="idle", reason="", cancel=dict(HEALTH["cancel"], state="unknown", terminal=True, force_available=False))
        return J({"ok": True, "released": True, "verified": True, "killed": [1], "survivors": [], "unproven": []})
    if path == "/api/session/recover":
        d = json.loads(body or "{}")
        STATE["calls"].append(("recover", d)); return J(REC)
    if path == "/api/session/diagnostic": return J({"text": "# Diagnóstico da sessão (Órbita)\nduracao: 8h02min"})
    if path == "/api/queue/hold":
        STATE["calls"].append(("hold", json.loads(body or "{}"))); return J({"ok": True, "queue": Q})
    if path == "/api/bg_tasks/dismiss": return J({"ok": True})
    if path == "/api/exec/incidents": return J(INC)
    if path == "/api/exec/incidents/diagnostic": return J(INC_DIAG)
    if path == "/api/bg_tasks": return J({"tasks": BG_AFTER if STATE["forced"] else BG, "waiting": None})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path in ("/api/claude-login/check",): return J({"state": "authenticated", "logged_in": True, "is_admin": True})
    if path.startswith("/api/claude-login/"): return J({"active": False, "state": "idle"})
    if path.startswith("/api/codex-login"): return J({"logged_in": False, "detail": "", "found": True})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/update/status": return J({"supported": False})
    if path == "/api/devices": return J({"devices": []})
    return J({}, 404)


def run(pg, tag):
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_selector("[data-testid=exec-health]", timeout=20000)
    pg.wait_for_timeout(800)


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script("try{localStorage.setItem('theme','dark')}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    run(pg, "desktop")
    pn = pg.locator("[data-testid=exec-health]")
    txt = pn.inner_text()
    check("titulo: possivel execucao travada", "Possível execução travada" in txt, txt[:80])
    check("tempo em execucao vem do estado real (8h)", "8h0" in txt, txt)
    check("ultima atividade (7h)", "há 7h" in txt)
    check("cancelamento solicitado (7h)", "Cancelamento solicitado" in txt and "3 cliques" in txt)
    check("2 tarefas em segundo plano", "Tarefas em segundo plano: 2" in txt)
    check("acoes: diagnostico, recuperar, forcar", all(pn.locator(f"[data-testid={t}]").count() == 1 for t in ("exec-diag", "exec-recover", "exec-force")))
    check("sem 'parando...' infinito", pg.locator("text=parando...").count() == 0)
    check("fila exibida", pg.locator(".prompt-queue-chip").count() == 2)
    pg.screenshot(path=os.path.join(A.out, "1-possivel-execucao-travada.png"))
    # recuperar sessao
    pn.locator("[data-testid=exec-recover]").click()
    pg.wait_for_selector("[data-testid=recover-modal]", timeout=8000)
    for t in ("recover-recheck", "recover-cancel", "recover-force", "recover-diag"):
        check("recuperar: " + t, pg.locator(f"[data-testid={t}]").count() == 1)
    pg.locator("[data-testid=recover-force]").click()
    check("forcar mostra os processos e a garantia", pg.locator("[data-testid=recover-force-box]").count() == 1)
    pg.screenshot(path=os.path.join(A.out, "2-recuperar-sessao-forcar.png"))
    pg.keyboard.press("Escape")
    pg.locator("[data-testid=recover-modal]").click(position={"x": 2, "y": 2})
    pg.wait_for_timeout(300)
    # encerramento forcado com confirmacao
    pg.locator("[data-testid=exec-force]").click()
    pg.wait_for_timeout(500)
    check("forcar pede confirmacao (nada enviado antes)", not any(c[0] == "force" for c in STATE["calls"]))
    pg.screenshot(path=os.path.join(A.out, "3-confirmar-encerramento-forcado.png"))
    pg.locator("button:has-text('Forçar encerramento')").last.click()
    pg.wait_for_timeout(1200)
    check("force enviado com confirm=true", ("force", {"key": "k1", "confirm": True}) in STATE["calls"], str(STATE["calls"][-2:]))
    pg.screenshot(path=os.path.join(A.out, "4-apos-encerramento-forcado.png"))
    # execucao longa legitima
    STATE.update(health=LONG, forced=False)
    pg.reload(); pg.wait_for_selector("[data-testid=exec-health]", timeout=20000)
    lt = pg.locator("[data-testid=exec-health]").inner_text()
    check("longa legitima nao e alarmista", "Execução longa" in lt and "Isto não é um travamento" in lt and pg.locator("[data-testid=exec-force]").count() == 0, lt[:60])
    pg.screenshot(path=os.path.join(A.out, "5-execucao-longa-legitima.png"))
    # tarefas em segundo plano (orfas) + fila retida
    HELLO["tabs"][0]["queue_held"] = HELD; TAB["queue_held"] = HELD
    STATE.update(health=dict(HEALTH, busy=False, status="idle", cancel=None), forced=True)
    pg.reload(); pg.wait_for_selector("[data-testid=queue-hold]", timeout=20000)
    check("fila retida com decisao do usuario", pg.locator("[data-testid=queue-hold-continue]").count() == 1 and pg.locator("[data-testid=queue-hold-discard]").count() == 1)
    pg.locator("[data-testid=bg-toggle]").click() if pg.locator("[data-testid=bg-bar].collapsed").count() else None
    for _try in range(4):  # a carga das tarefas pode correr antes da aba existir (so no mock); recarrega ate aparecer
        try:
            pg.wait_for_selector("[data-testid=bg-bar]", timeout=5000); break
        except Exception:
            pg.reload(); pg.wait_for_selector("[data-testid=queue-hold]", timeout=20000)
    pg.wait_for_selector("[data-testid=bg-bar]", timeout=5000)
    pg.wait_for_timeout(400)
    check("tarefas orfas identificadas", pg.locator("[data-testid=bg-orphan]").count() == 2, str(pg.locator("[data-testid=bg-bar]").inner_text()[:120]))
    pg.screenshot(path=os.path.join(A.out, "6-fila-retida-e-tarefas-orfas.png"))
    # Configurações -> Diagnóstico -> Histórico de execuções e incidentes
    pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
    for sel in ("[aria-label^=Configura]", "button:has-text('Settings')", "[title^=Configura]", "text=Settings"):
        if pg.locator(sel).count():
            pg.locator(sel).first.click(); break
    pg.wait_for_timeout(600)
    nav = pg.locator("[data-testid=settings-nav-diagnostico]")
    if nav.count(): nav.first.click()
    pg.wait_for_timeout(1500)
    pg.wait_for_selector("[data-testid=exec-incidents]", timeout=15000)
    pg.wait_for_selector("[data-testid=exec-incident]", timeout=8000)
    itxt = pg.locator("[data-testid=exec-incidents]").inner_text()
    check("incidentes: lista persistida", pg.locator("[data-testid=exec-incident]").count() == 3, itxt[:80])
    check("incidentes: tipos (forcado, sem resposta, reinicio)", all(k in itxt for k in ("Encerramento forçado", "Cancelamento sem resposta", "reinício")))
    check("incidentes: resultado desconhecido", "desconhecido" in itxt)
    check("incidentes: capacidade da plataforma", pg.locator("[data-testid=exec-force-capability]").count() == 1)
    check("incidentes: copiar diagnostico", pg.locator("[data-testid=exec-incidents-copy]").count() == 1)
    pg.locator("[data-testid=exec-incidents]").screenshot(path=os.path.join(A.out, "9-historico-de-incidentes.png"))
    # mobile
    STATE.update(health=HEALTH, forced=False)
    HELLO["tabs"][0].pop("queue_held", None); TAB.pop("queue_held", None)
    mctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mctx.add_init_script("try{localStorage.setItem('theme','dark')}catch(e){}")
    mp = mctx.new_page()
    mp.on("pageerror", lambda e: errs.append(str(e)))
    run(mp, "mobile")
    mp.screenshot(path=os.path.join(A.out, "7-mobile-possivel-execucao-travada.png"))
    mp.locator("[data-testid=exec-recover]").click()
    mp.wait_for_selector("[data-testid=recover-modal]", timeout=8000)
    mp.wait_for_selector("[data-testid=recover-force]", timeout=8000)
    check("mobile: recuperar sessao disponivel", mp.locator("[data-testid=recover-force]").count() == 1)
    mp.screenshot(path=os.path.join(A.out, "8-mobile-recuperar-sessao.png"))
    check("sem erros de pagina", not errs, str(errs[:2]))
    b.close()
vite.terminate()
_o = subprocess.run('netstat -ano | findstr ":%d " | findstr LISTENING' % A.port, shell=True, capture_output=True, text=True).stdout
for _l in _o.splitlines():
    subprocess.run("taskkill /F /T /PID " + _l.split()[-1], shell=True, capture_output=True)
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
