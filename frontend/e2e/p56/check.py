"""P56 - Administração dentro de Configurações (Usuários, Cadastro, Acesso do gateway).
App REAL (Vite) com backend simulado e com estado (a lógica real do servidor está em test_p56.py).

  python e2e/p56/check.py --out ../docs/p56-prints [--port 5199]
"""
import argparse, json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5199)
A = ap.parse_args()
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
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(pg, name):
    pg.screenshot(path=os.path.join(A.out, f"{name}.png"))


PROJECTS = {"folders": [], "quick": [], "default_parent": "C:/proj", "scan_roots": ["C:/proj"],
            "roots_setup": {"needed": False, "suggestions": []}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "quick_prompts": "", "max_attachment_mb": 50}
ME = {"db_enabled": True, "id": 1, "email": "mlutegar@gmail.com", "name": "Michel"}
HELLO = {"type": "hello", "tabs": [], "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": None},
         "contexts": {}, "session_contexts": {}, "closed_tabs": []}
S = {}
CALLS = []
import http.server, socketserver, threading


class SSE(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(("data: " + json.dumps(HELLO) + chr(10) + chr(10)).encode())
            self.wfile.flush()
            while True:
                time.sleep(5)
                self.wfile.write(b": ka" + bytes([10, 10]))
                self.wfile.flush()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


_srv = _Srv(("127.0.0.1", A.port + 1000), SSE)
threading.Thread(target=_srv.serve_forever, daemon=True).start()


def reset_state(admin):
    S["admin"] = admin
    S["signup"] = False
    S["users"] = [
        {"id": 1, "email": "mlutegar@gmail.com", "name": "Michel", "is_admin": True, "last_login_at": "2026-12-03T09:00:00", "active_sessions": 2},
        {"id": 2, "email": "ana@exemplo.com", "name": "Ana", "is_admin": False, "last_login_at": "2026-12-01T17:00:00", "active_sessions": 1},
        {"id": 3, "email": "bruno@exemplo.com", "name": "Bruno", "is_admin": False, "last_login_at": None, "active_sessions": 0}]
    CALLS.clear()


def new_page(b, w, h, mobile, theme="dark", admin=True):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1)
    ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=f"http://127.0.0.1:{A.port}")
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    reset_state(admin)

    def handler(route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
        body = json.loads(route.request.post_data or "{}") if route.request.method == "POST" else {}

        def J(o, st=200):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
        if path == "/api/events":
            return route.continue_(url=f"http://127.0.0.1:{A.port + 1000}/")
        if path == "/api/auth/me":
            return J(dict(ME, is_admin=S["admin"]))
        if path == "/api/projects":
            return J(PROJECTS)
        if path == "/api/config":
            return J(CFG)
        if path == "/api/models":
            return J({"claude": {"models": []}})
        if path == "/api/devices":
            return J({"devices": []})
        if path.startswith("/api/users") or path.startswith("/api/admin"):
            if not S["admin"]:
                return J({"error": "acesso restrito a administradores"}, 403)
            CALLS.append((path, body))
            us = S["users"]
            if path == "/api/users" and route.request.method == "GET":
                return J({"users": us, "allow_signup": S["signup"], "signup_env_locked": False})
            if path == "/api/users":
                if len(body.get("password", "")) < 8:
                    return J({"error": "a senha deve ter ao menos 8 caracteres"}, 400)
                u = {"id": 10 + len(us), "email": body["email"], "name": body.get("name") or body["email"].split("@")[0],
                     "is_admin": bool(body.get("is_admin")), "last_login_at": None, "active_sessions": 0}
                us.append(u)
                return J({"ok": True, "user": u})
            if path == "/api/users/allow-signup":
                S["signup"] = bool(body["enabled"])
                return J({"ok": True, "allow_signup": S["signup"]})
            u = next((x for x in us if x["id"] == body.get("id")), None)
            if path == "/api/users/set-admin":
                if not body["is_admin"] and sum(1 for x in us if x["is_admin"]) <= 1:
                    return J({"error": "precisa existir pelo menos um administrador"}, 400)
                u["is_admin"] = body["is_admin"]
                return J({"ok": True})
            if path == "/api/users/delete":
                us.remove(u)
                return J({"ok": True})
            if path == "/api/users/reset-password":
                if len(body.get("password", "")) < 8:
                    return J({"error": "a senha deve ter ao menos 8 caracteres"}, 400)
                u["active_sessions"] = 0
                return J({"ok": True, "sessions_ended": 1})
            if path == "/api/users/end-sessions":
                u["active_sessions"] = 0
                return J({"ok": True, "sessions_ended": 1})
            if path == "/api/admin/gateway":
                return J({"legacy_active": True, "legacy_last4": "wxyz", "per_consumer": False})
        return J({}, 404)
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on')||{}).id")


def open_menu(pg):
    pg.evaluate("""() => { const b = [...document.querySelectorAll('button')].find(x => x.offsetParent !== null && /menu|mais op|⋯|☰/i.test((x.getAttribute('aria-label')||'') + (x.title||'') + x.textContent)); if (b) b.click(); }""")
    pg.wait_for_timeout(400)


def overflow_x(pg):
    return pg.evaluate("""() => { const w = window.innerWidth;
        return [...document.querySelectorAll('#settings *')].filter(e => e.offsetParent !== null && !e.closest('.st-nav'))
          .some(e => { const r = e.getBoundingClientRect(); return r.right > w + 1; }); }""")


def go_admin(pg, mobile, item="usuarios"):
    """Entra em Configurações > Administração pelo menu ⋯."""
    open_menu(pg)
    pg.locator("[data-testid=menu-admin-users]").click()
    pg.wait_for_timeout(500)
    if item != "usuarios":
        pg.locator(f"[data-testid=settings-nav-admin-{item}]").click() if not mobile else (
            pg.locator("[data-testid=settings-back]").click(), pg.wait_for_timeout(200),
            pg.locator(f"[data-testid=settings-nav-admin-{item}]").click())
        pg.wait_for_timeout(400)


def confirm(pg):
    pg.get_by_role("button", name="Remover", exact=True).last.click() if pg.get_by_role("dialog").count() else None


def run(b, w, h, mobile, theme):
    tag = f"{w}-{theme}"
    ctx, pg, errs = new_page(b, w, h, mobile, theme)
    # ── menu ⋯ ──
    open_menu(pg)
    item = pg.locator("[data-testid=menu-admin-users]")
    check(f"[{tag}] ⋯ > Administração aparece para o admin", item.count() == 1)
    item.scroll_into_view_if_needed()
    shot(pg, f"01-menu-admin-{tag}")
    # abre a MESMA tela de Configurações, já na seção Usuários
    item.click()
    pg.wait_for_timeout(500)
    check(f"[{tag}] ⋯ > Administração abre Configurações (sem tela duplicada)", screen(pg) == "settings", screen(pg))
    if mobile:
        check(f"[{tag}] celular: abre direto em Usuários", pg.locator("[data-testid=users-content]").count() == 0
              and pg.get_by_text("Quem pode entrar neste Órbita").count() == 1)
        pg.locator("[data-testid=settings-back]").click()
        pg.wait_for_timeout(300)
    grp = pg.locator("[data-testid=settings-nav-admin-group]")
    check(f"[{tag}] grupo 'Administração' no fim do menu, com linha separadora",
          grp.count() == 1 and grp.inner_text().strip().lower() == "administração"
          and pg.evaluate("() => getComputedStyle(document.querySelector('[data-testid=settings-nav-admin-group]')).borderTopWidth") == "1px")
    ids = pg.evaluate("() => [...document.querySelectorAll('[data-testid^=settings-nav-]')].map(e => e.dataset.testid.replace('settings-nav-',''))")
    check(f"[{tag}] ordem: Dispositivos, grupo, Usuários, Cadastro, Acesso do gateway",
          ids[-5:] == ["dispositivos", "admin-group", "admin-usuarios", "admin-cadastro", "admin-gateway"], str(ids[-5:]))
    pg.evaluate("() => { const n = document.querySelector('.st-nav'); n.scrollTop = n.scrollHeight; }")
    pg.wait_for_timeout(200)
    shot(pg, f"02-configuracoes-{tag}")

    # ── Usuários ──
    pg.locator("[data-testid=settings-nav-admin-usuarios]").click()
    pg.wait_for_timeout(400)
    check(f"[{tag}] lista com e-mail, nome, último login e sessões", pg.locator("[data-testid=user-row]").count() == 3
          and "sessões 2" in pg.locator("[data-testid=user-row]").first.inner_text()
          and "mlutegar@gmail.com" in pg.locator("[data-testid=user-row]").first.inner_text())
    check(f"[{tag}] sem ações sobre si mesmo", pg.locator("[data-testid=user-row]").first.locator("button").count() == 0)
    shot(pg, f"03-usuarios-{tag}")
    # criar: senha curta recusada (sem chamar o servidor)
    pg.locator("[data-testid=new-email]").fill("carla@exemplo.com")
    pg.locator("[data-testid=new-pass]").fill("curta")
    pg.locator("[data-testid=new-submit]").click()
    pg.wait_for_timeout(300)
    check(f"[{tag}] senha curta é recusada", "ao menos 8" in pg.locator(".st-msg.err").first.inner_text() and not any(c[0] == "/api/users" and c[1] for c in CALLS))
    shot(pg, f"04-senha-curta-{tag}")
    # criar válido (admin = sim)
    pg.locator("[data-testid=new-pass]").fill("senha-boa-123")
    pg.locator("[data-testid=new-name]").fill("Carla")
    pg.locator("[data-testid=new-admin]").check()
    pg.locator("[data-testid=new-submit]").click()
    pg.wait_for_selector("[data-testid=created-summary]", timeout=5000)
    summ = pg.locator("[data-testid=created-summary]").inner_text()
    check(f"[{tag}] resumo: e-mail e 'senha definida', nunca a senha", "carla@exemplo.com" in summ and "definida" in summ and "senha-boa-123" not in pg.content())
    check(f"[{tag}] POST de criação com is_admin", any(c[0] == "/api/users" and c[1].get("is_admin") is True for c in CALLS))
    pg.locator("[data-testid=copy-access]").click()
    pg.wait_for_timeout(300)
    clip = pg.evaluate("navigator.clipboard.readText()")
    check(f"[{tag}] copiar instruções: endereço + e-mail, sem senha", "carla@exemplo.com" in clip and "127.0.0.1" in clip and "senha-boa-123" not in clip, repr(clip))
    shot(pg, f"05-criado-{tag}")
    check(f"[{tag}] usuário novo na lista", pg.locator("[data-testid=user-row]").count() == 4)

    # tornar/remover admin (Ana)
    ana = pg.locator("[data-testid=user-row]", has_text="ana@exemplo.com")
    ana.locator("[data-testid=user-toggle-admin]").click()
    pg.wait_for_timeout(300)
    check(f"[{tag}] tornar admin", "admin" in pg.locator("[data-testid=user-row]", has_text="ana@exemplo.com").locator(".st-badge").first.inner_text())
    pg.locator("[data-testid=user-row]", has_text="ana@exemplo.com").locator("[data-testid=user-toggle-admin]").click()
    pg.wait_for_timeout(300)
    check(f"[{tag}] remover admin", "Tornar admin" in pg.locator("[data-testid=user-row]", has_text="ana@exemplo.com").inner_text())
    # redefinir senha
    ana = pg.locator("[data-testid=user-row]", has_text="ana@exemplo.com")
    ana.locator("[data-testid=user-reset]").click()
    ana.locator("[data-testid=reset-pass]").fill("x1")
    ana.locator("[data-testid=reset-submit]").click()
    pg.wait_for_timeout(300)
    check(f"[{tag}] redefinir: senha curta recusada", "ao menos 8" in pg.locator(".st-msg.err").first.inner_text())
    shot(pg, f"06-redefinir-{tag}")
    ana.locator("[data-testid=reset-pass]").fill("outra-senha-99")
    ana.locator("[data-testid=reset-submit]").click()
    pg.wait_for_timeout(400)
    check(f"[{tag}] redefinir senha de outro usuário", any(c[0] == "/api/users/reset-password" and c[1]["id"] == 2 for c in CALLS)
          and "sessões 0" in pg.locator("[data-testid=user-row]", has_text="ana@exemplo.com").inner_text())
    check(f"[{tag}] senha nova nunca aparece na tela", "outra-senha-99" not in pg.content().replace('value="outra-senha-99"', ""))
    # encerrar sessões (Michel tem 2, mas não é listado com ação; use Carla com 0 -> desabilitado)
    check(f"[{tag}] encerrar sessões desabilitado sem sessões", pg.locator("[data-testid=user-row]", has_text="bruno@").locator("[data-testid=user-end-sessions]").is_disabled())
    # remover com confirmação
    pg.locator("[data-testid=user-row]", has_text="bruno@").locator("[data-testid=user-remove]").click()
    pg.wait_for_timeout(300)
    shot(pg, f"07-remover-confirmacao-{tag}")
    check(f"[{tag}] remover pede confirmação (nada removido ainda)", not any(c[0] == "/api/users/delete" for c in CALLS))
    pg.get_by_role("button", name="Remover", exact=True).last.click()
    pg.wait_for_timeout(400)
    check(f"[{tag}] remover após confirmar", any(c[0] == "/api/users/delete" for c in CALLS) and pg.locator("[data-testid=user-row]", has_text="bruno@").count() == 0)
    check(f"[{tag}] sem estouro horizontal", not overflow_x(pg))

    # ── Cadastro ──
    if mobile:
        pg.locator("[data-testid=settings-back]").click(); pg.wait_for_timeout(200)
    pg.locator("[data-testid=settings-nav-admin-cadastro]").click()
    pg.wait_for_timeout(400)
    sw = pg.locator("[data-testid=allow-signup]")
    check(f"[{tag}] Permitir cadastro desligado por padrão", not sw.is_checked())
    check(f"[{tag}] aviso de exposição da tela de cadastro", "expõe a tela de cadastro" in pg.locator("[data-testid=signup-warning]").inner_text())
    sw.check()
    pg.wait_for_timeout(300)
    check(f"[{tag}] ligar grava no servidor", S["signup"] is True and sw.is_checked())
    shot(pg, f"08-cadastro-{tag}")

    # ── Gateway ──
    if mobile:
        pg.locator("[data-testid=settings-back]").click(); pg.wait_for_timeout(200)
    pg.locator("[data-testid=settings-nav-admin-gateway]").click()
    pg.wait_for_selector("[data-testid=gateway-last4]", timeout=5000)
    gt = pg.locator("#settings").inner_text()
    check(f"[{tag}] gateway: só os 4 últimos e aviso do P52", pg.locator("[data-testid=gateway-last4]").inner_text() == "…wxyz"
          and "Tokens por consumidor virão no P52" in gt and pg.locator("#settings input").count() == 0)
    shot(pg, f"09-gateway-{tag}")
    check(f"[{tag}] sem erros de JS", not errs, str(errs))
    ctx.close()


def run_user(b, w, h, mobile, theme):
    tag = f"{w}-{theme}"
    ctx, pg, errs = new_page(b, w, h, mobile, theme, admin=False)
    open_menu(pg)
    check(f"[{tag}] comum: sem 'Administração' no menu ⋯", pg.locator("[data-testid=menu-admin-users]").count() == 0)
    pg.evaluate("""() => { const b = [...document.querySelectorAll('[role=menuitem]')].find(x => /Configura/.test(x.textContent)); if (b) b.click(); }""")
    pg.wait_for_timeout(500)
    check(f"[{tag}] comum: sem o grupo em Configurações", pg.locator("[data-testid=settings-nav-admin-group]").count() == 0
          and pg.locator("[data-testid^=settings-nav-admin-]").count() == 0 and pg.locator("[data-testid=settings-nav-conta]").count() == 1)
    shot(pg, f"10-usuario-comum-{tag}")
    st = pg.evaluate("""async () => (await fetch('/api/users')).status""")
    check(f"[{tag}] comum: /api/users responde 403", st == 403, str(st))
    ctx.close()


with sync_playwright() as p:
    br = p.chromium.launch()
    try:
        run(br, 1280, 800, False, "dark")
        run(br, 1280, 800, False, "light")
        run(br, 390, 844, True, "dark")
        run(br, 390, 844, True, "light")
        run_user(br, 1280, 800, False, "dark")
        run_user(br, 390, 844, True, "light")
    finally:
        br.close()
        vite.terminate()
print("FALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
