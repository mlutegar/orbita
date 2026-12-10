"""Órbita P3.1 - Tailscale Connect no navegador (Playwright, API MOCKADA: nenhum Tailscale real é tocado).

  python e2e/p3/check.py --out <pasta> [--root <frontend>] [--port 5331]
Estados: conectado, desconectado, não instalado, autenticação pendente, erro, diagnóstico, dispositivos, guia e acesso remoto
(sem integração local) - desktop e celular, tema claro e escuro.
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5331)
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


def mk(key, path, name):
    return {"key": key, "path": path, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
            "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": name, "folder_name": name}


TABS = [mk("C:/proj/alfa::s1", "C:/proj/alfa", "Alfa")]
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "contexts": {}, "session_contexts": {}, "closed_tabs": [],
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "C:/proj/alfa::s1"}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "max_attachment_mb": 50, "quick_prompts": "", "quick_prompt_cards": []}
LINKS = {"download": "https://tailscale.com/download", "android": "https://play.google.com/store/apps/details?id=com.tailscale.ipn",
         "ios": "https://apps.apple.com/app/tailscale/id1470499037", "cli": "https://tailscale.com/kb/1080/cli",
         "up": "https://tailscale.com/kb/1241/tailscale-up", "tailscaled": "https://tailscale.com/kb/1278/tailscaled",
         "web": "https://tailscale.com/kb/1325/device-web-interface"}
PEERS = [{"name": "iphone-michel", "ip": "100.64.0.20", "os": "iOS", "online": True, "dns": "iphone.tail-exemplo.ts.net", "last_seen": ""},
         {"name": "notebook-trabalho", "ip": "100.64.0.30", "os": "windows", "online": False, "dns": "nb.tail-exemplo.ts.net",
          "last_seen": "2026-12-08T10:00:00Z"}]
SELF = {"name": "pc-casa", "dns": "pc-casa.tail-exemplo.ts.net", "os": "windows", "ip": "100.64.0.10", "online": True}
BASEV = {"local": True, "installed": True, "platform": "win32", "version": "1.104.5", "links": LINKS, "port": 8765, "checked_at": time.time(),
         "peers": [], "self": None, "job": {"state": "idle", "auth_url": "", "error": ""}, "can_open_app": True, "message": "",
         "address": None, "address_dns": None, "tailnet_suffix": ""}
VIEWS = {
    "connected": dict(BASEV, state="connected", label="Conectado", self=SELF, peers=PEERS, tailnet_suffix="tail-exemplo.ts.net",
                      address="http://100.64.0.10:8765/", address_dns="http://pc-casa.tail-exemplo.ts.net:8765/"),
    "disconnected": dict(BASEV, state="disconnected", label="Instalado e desconectado", message="O Tailscale está instalado, mas desconectado."),
    "not_installed": dict(BASEV, state="not_installed", label="Tailscale não instalado", installed=False, version="", can_open_app=False,
                          message="Não encontramos o Tailscale neste computador."),
    "needs_auth": dict(BASEV, state="needs_auth", label="Aguardando autenticação", message="Conclua o login na página oficial do Tailscale.",
                       auth_url="https://login.tailscale.com/a/abc123"),
    "service": dict(BASEV, state="service_unavailable", label="Serviço do Tailscale indisponível", message="O serviço do Tailscale não está em execução."),
    "remote": {"state": "unsupported", "label": "Sem integração local", "local": False, "installed": False, "platform": "", "peers": [],
               "self": None, "links": LINKS, "port": 8765, "checked_at": time.time(),
               "message": "Você está acessando o Órbita por um navegador/PWA ou por um servidor. O navegador não controla o Tailscale do computador: siga o guia e use o aplicativo oficial do Tailscale."},
}
DIAG_OK = {"steps": [{"id": i, "ok": True} for i in ("install", "service", "login", "connected", "peer", "peer_online", "ping", "orbita")]}
DIAG_BAD = {"steps": [{"id": "install", "ok": True}, {"id": "service", "ok": True}, {"id": "login", "ok": True}, {"id": "connected", "ok": True},
                      {"id": "peer", "ok": True}, {"id": "peer_online", "ok": False, "code": "peer_offline",
                                                   "help": "O dispositivo está offline: ligue-o, abra o Tailscale e confirme que não está suspenso."}]}
CUR = {"v": "connected", "fail_connect": False, "diag": DIAG_OK, "calls": []}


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

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "m@x.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path == "/api/tailscale/status": return J(dict(VIEWS[CUR["v"]], checked_at=time.time()))
    if path.startswith("/api/tailscale/"):
        CUR["calls"].append(path)
        if path == "/api/tailscale/connect":
            if CUR["fail_connect"]:
                return J({"error": "O Tailscale recusou a conexão: permissão insuficiente.", "code": "permission_denied"}, 409)
            VIEWS["disconnected"] = dict(VIEWS["disconnected"], state="needs_auth", label="Aguardando autenticação",
                                          auth_url="https://login.tailscale.com/a/abc123",
                                          job={"state": "running", "auth_url": "https://login.tailscale.com/a/abc123", "error": ""})
            return J({"ok": True})
        if path == "/api/tailscale/connect/cancel": return J({"ok": True, "cancelled": True})
        if path == "/api/tailscale/open-app": return J({"ok": True, "error": ""})
        if path == "/api/tailscale/diagnose": return J(dict(CUR["diag"], state="connected", checked_at=time.time()))
        return J({"ok": True})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path == "/api/bg_tasks": return J({"tasks": [], "waiting": None})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/update/status": return J({"supported": False})
    if path == "/api/devices": return J({"devices": []})
    return J({}, 404)


def start(b, theme, w, h, mobile, view):
    CUR["v"] = view
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}');localStorage.setItem('activeKey','C:/proj/alfa::s1')}}catch(e){{}}")
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_timeout(2000)
    open_ts(pg, mobile)
    return ctx, pg, errs


def open_ts(pg, mobile):
    if mobile:
        pg.evaluate("""() => { const b=[...document.querySelectorAll('button')].find(x=>/abrir barra lateral/i.test((x.getAttribute('aria-label')||'')+' '+(x.title||''))); b&&b.click() }""")
        pg.wait_for_timeout(500)
    pg.evaluate("""() => { const re=/settings|configura/i; const b=[...document.querySelectorAll('button,[role=menuitem],a')].find(x=>x.offsetParent!==null&&re.test((x.getAttribute('aria-label')||'')+' '+(x.title||'')+' '+(x.textContent||''))); b&&b.click() }""")
    pg.wait_for_timeout(700)
    nav = pg.locator("[data-testid=settings-nav-tailscale]:visible")
    if os.environ.get("DBG"): pg.screenshot(path=os.path.join(A.out, "_dbg.png"))
    if nav.count() == 0:   # celular: abre o menu de seções
        pg.evaluate("""() => { const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent!==null&&/tailscale/i.test(x.textContent||'')); b&&b.click() }""")
    else:
        nav.first.click()
    pg.wait_for_selector("[data-testid=ts-card]", timeout=15000)
    pg.wait_for_timeout(900)


def T(pg, id): return pg.locator(f"[data-testid={id}]")


def shot(pg, n, full=True): pg.screenshot(path=os.path.join(A.out, n + ".png"), full_page=full)


def overflow(pg):
    return pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        for dev, (w, h, mob) in {"desktop": (1280, 900, False), "celular": (390, 844, True)}.items():
            for theme in ("dark", "light"):
                tag = f"{dev}-{theme}"
                # conectado + dispositivos + copiar
                ctx, pg, errs = start(b, theme, w, h, mob, "connected")
                check(f"[{tag}] conectado: estado", T(pg, "ts-state").get_attribute("data-state") == "connected")
                check(f"[{tag}] versão e IP e nome", "1.104.5" in T(pg, "ts-installed").inner_text() and T(pg, "ts-ip").inner_text() == "100.64.0.10" and T(pg, "ts-name").inner_text() == "pc-casa")
                check(f"[{tag}] lista de dispositivos", T(pg, "ts-devices").count() == 1 and T(pg, "ts-peer-copy").count() == 2)
                check(f"[{tag}] sem Conectar quando conectado", T(pg, "ts-connect").count() == 0)
                check(f"[{tag}] Abrir Tailscale disponível", T(pg, "ts-open").count() == 1)
                T(pg, "ts-copy").click(); pg.wait_for_timeout(300)
                check(f"[{tag}] copiar endereço", "Copiado" in T(pg, "ts-copy").inner_text() and pg.evaluate("navigator.clipboard.readText()") == "http://100.64.0.10:8765/")
                check(f"[{tag}] sem rolagem horizontal", not overflow(pg))
                shot(pg, f"01-conectado-{tag}")
                T(pg, "ts-peer-test").first.click(); pg.wait_for_timeout(600)
                check(f"[{tag}] diagnóstico ok", T(pg, "ts-diag").count() == 1 and T(pg, "ts-step-ping").get_attribute("data-ok") == "true")
                shot(pg, f"02-diagnostico-ok-{tag}")
                CUR["diag"] = DIAG_BAD
                T(pg, "ts-diagnose").click(); pg.wait_for_timeout(600)
                check(f"[{tag}] diagnóstico com falha e ajuda", T(pg, "ts-step-peer_online").get_attribute("data-ok") == "false" and "offline" in T(pg, "ts-diag").inner_text())
                shot(pg, f"03-diagnostico-falha-{tag}")
                CUR["diag"] = DIAG_OK
                T(pg, "ts-open").click(); pg.wait_for_timeout(400)
                check(f"[{tag}] abrir app chama a rota", "/api/tailscale/open-app" in CUR["calls"])
                T(pg, "ts-guide-toggle").click(); pg.wait_for_timeout(400)
                check(f"[{tag}] guia", T(pg, "ts-guide").count() == 1 and "firewall" in T(pg, "ts-guide").inner_text())
                check(f"[{tag}] guia sem rolagem horizontal", not overflow(pg))
                shot(pg, f"04-guia-{tag}")
                check(f"[{tag}] sem erros de página", not errs, str(errs[:2]))
                ctx.close()

                # desconectado → conectar → autenticação pendente → cancelar
                VIEWS["disconnected"] = dict(BASEV, state="disconnected", label="Instalado e desconectado", message="O Tailscale está instalado, mas desconectado.")
                ctx, pg, errs = start(b, theme, w, h, mob, "disconnected")
                check(f"[{tag}] desconectado: Conectar visível", T(pg, "ts-connect").count() == 1 and T(pg, "ts-devices").count() == 0)
                shot(pg, f"05-desconectado-{tag}")
                CUR["calls"].clear(); T(pg, "ts-connect").click(); pg.wait_for_timeout(900)
                check(f"[{tag}] Conectar chama connect uma vez", CUR["calls"].count("/api/tailscale/connect") == 1)
                check(f"[{tag}] autenticação pendente: link oficial e Cancelar", T(pg, "ts-auth-link").count() == 1 and T(pg, "ts-cancel").count() == 1
                      and T(pg, "ts-auth-link").get_attribute("href").startswith("https://login.tailscale.com/"))
                shot(pg, f"06-autenticacao-pendente-{tag}")
                T(pg, "ts-cancel").click(); pg.wait_for_timeout(500)
                check(f"[{tag}] cancelar chama a rota de cancelamento", "/api/tailscale/connect/cancel" in CUR["calls"])
                ctx.close()

                # erro ao conectar
                CUR["fail_connect"] = True
                VIEWS["disconnected"] = dict(BASEV, state="disconnected", label="Instalado e desconectado", message="O Tailscale está instalado, mas desconectado.")
                ctx, pg, errs = start(b, theme, w, h, mob, "disconnected")
                T(pg, "ts-connect").click(); pg.wait_for_timeout(700)
                check(f"[{tag}] mensagem de erro ao conectar", "recusou" in T(pg, "ts-msg").inner_text())
                shot(pg, f"07-erro-conectar-{tag}")
                CUR["fail_connect"] = False
                ctx.close()

                for view, num, nome in (("not_installed", "08", "nao-instalado"), ("service", "09", "servico-indisponivel"), ("remote", "10", "acesso-remoto-sem-integracao")):
                    ctx, pg, errs = start(b, theme, w, h, mob, view)
                    check(f"[{tag}] {view}: estado", T(pg, "ts-state").get_attribute("data-state") in ("not_installed", "service_unavailable", "unsupported"))
                    if view == "not_installed":
                        check(f"[{tag}] sem Conectar/Abrir; Baixar visível", T(pg, "ts-connect").count() == 0 and T(pg, "ts-open").count() == 0 and T(pg, "ts-download").count() == 1)
                    if view == "remote":
                        check(f"[{tag}] remoto: sem botões de controle, só guia", T(pg, "ts-remote-note").count() == 1 and T(pg, "ts-connect").count() == 0
                              and T(pg, "ts-open").count() == 0 and T(pg, "ts-diagnose").count() == 0 and T(pg, "ts-devices").count() == 0)
                    check(f"[{tag}] {view}: sem rolagem horizontal", not overflow(pg))
                    shot(pg, f"{num}-{nome}-{tag}")
                    ctx.close()
    finally:
        b.close()
        subprocess.run(f"taskkill /F /T /PID {vite.pid}", shell=True, capture_output=True)

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
