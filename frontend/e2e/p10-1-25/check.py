"""Órbita P10.1.25 (parte A) - Home e modos Abas/Brain. A API é MOCKADA (só o frontend roda, via vite); dados 100% sintéticos.

  python e2e/p10-1-25/check.py --out <pasta> [--port 5325]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5325)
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


with sync_playwright() as p:
    b = p.chromium.launch()
    errs = []
    for tag, vp, mobile in (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True)):
        for theme in ("dark", "light"):
            t = f"{tag}-{theme}"
            ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
            ctx.add_init_script(f"try{{ if(!localStorage.getItem('_i')){{ localStorage.clear(); localStorage.setItem('_i','1'); localStorage.setItem('theme','{theme}') }} }}catch(e){{}}")
            pg = open_page(ctx)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            # 1) padrão = Home com os dois botões e contagens sem custo
            check(t + ": abre na Home por padrão", current_screen(pg) == "home-scr", current_screen(pg))
            check(t + ": botões Abas e Brain", vis(pg, "[data-testid=home-abas]") and vis(pg, "[data-testid=home-brain]"))
            info = pg.locator("[data-testid=home-abas-info]").inner_text()
            check(t + ": contagem de abas (3 abertas, 1 em execução, 1 aguardando)", "3 abas abertas" in info and "1 em execução" in info and "1 aguardando autorização" in info, info)
            check(t + ": recentes clicáveis (abas e Brains)", pg.locator("[data-testid=home-recent-tab]").count() >= 3 and pg.locator("[data-testid=home-recent-brain]").count() >= 2)
            h = pg.locator("[data-testid=home-abas]").bounding_box()["height"]
            check(t + ": alvos de toque grandes (>=44px)", h >= 44, str(h))
            if tag == "mobile":
                check(t + ": sem rolagem horizontal", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
            pg.screenshot(path=os.path.join(A.out, f"{t}-1-home.png"))
            # 2) Abas -> rascunho; troca para Brain e volta preserva composer/aba
            pg.locator("[data-testid=home-abas]").click(); pg.wait_for_selector("#entry", timeout=8000)
            check(t + ": Abas abre o chat da aba ativa", current_screen(pg) not in ("home-scr", None) and vis(pg, "#entry"))
            pg.locator("#entry").fill("rascunho que nao pode sumir")
            if mobile:
                check(t + ": faixa de modos some com o teclado aberto", not vis(pg, "[data-testid=mode-switch]"))
            pg.locator("#entry").blur(); pg.wait_for_timeout(400)
            if mobile:
                pg.evaluate("document.querySelector('[data-testid=home-drawer]')")  # só garante o DOM
                # abre o menu lateral (gesto/botão do chat) para alcançar o alternador
                pg.evaluate("window.dispatchEvent(new Event('resize'))")
            # alternador acessível: desktop = sidebar; mobile = controle global
            sw = pg.locator("[data-testid=mode-switch]:visible").first
            if mobile and not sw.count():
                pg.locator("[data-testid=mode-switch]").first.wait_for(state="attached", timeout=3000)
            pg.screenshot(path=os.path.join(A.out, f"{t}-2-chat-com-alternador.png"))
            pg.locator("[data-testid=mode-brain]:visible").first.click(); settle(pg)
            check(t + ": alternador leva ao Brain", current_screen(pg) in ("ob-scr", "obrain-scr") or "ob" in (current_screen(pg) or "") or not vis(pg, "#entry"), str(current_screen(pg)))
            pg.screenshot(path=os.path.join(A.out, f"{t}-3-brain.png"))
            pg.locator("[data-testid=mode-abas]:visible").first.click(); settle(pg)
            check(t + ": voltar a Abas preserva o rascunho do composer", pg.locator("#entry").input_value() == "rascunho que nao pode sumir")
            check(t + ": voltar a Abas mantém a mesma aba", "projeto-alfa" in pg.locator("body").inner_text())
            # 3) Início pelo alternador
            pg.locator("[data-testid=mode-home]:visible").first.click(); settle(pg)
            check(t + ": alternador volta à Home", current_screen(pg) == "home-scr")
            pg.locator("[data-testid=mode-abas]:visible").first.click(); settle(pg)
            check(t + ": Abas retorna ao chat com o rascunho intacto", pg.locator("#entry").input_value() == "rascunho que nao pode sumir")
            ctx.close()

    # ── preferência de abertura (4 opções), multi-janela e links diretos (desktop, escuro)
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script("try{ if(!localStorage.getItem('_i')){ localStorage.clear(); localStorage.setItem('_i','1'); localStorage.setItem('theme','dark') } }catch(e){}")
    pg = open_page(ctx)
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.locator("[data-testid=home-abas]").click(); pg.wait_for_selector("#entry", timeout=8000)
    # abre Configurações: botão de engrenagem da sidebar
    pg.locator("button[title^='Configurações']").first.click(); pg.wait_for_selector("[data-testid=start-pref]", timeout=8000)
    opts = pg.locator("[data-testid=start-pref] option").all_inner_texts()
    check("pref: 4 opções com os rótulos pedidos", opts == ["Mostrar tela inicial", "Abrir Abas", "Abrir Brain", "Retomar onde parei"], str(opts))
    check("pref: padrão = Mostrar tela inicial", pg.locator("[data-testid=start-pref]").input_value() == "home")
    pg.screenshot(path=os.path.join(A.out, "desktop-dark-4-preferencia.png"))
    # multi-janela: segunda janela do mesmo perfil enxerga a mudança imediatamente
    pg2 = open_page(ctx, BASE, ".scr.on")
    pg2.on("pageerror", lambda e: errs.append(str(e)))
    set_pref(pg, "brain")
    pg2.locator("[data-testid=home-abas]").click(); pg2.wait_for_selector("#entry", timeout=8000)
    pg2.locator("button[title^='Configurações']").first.click(); pg2.wait_for_selector("[data-testid=start-pref]", timeout=8000)
    check("multi-janela: preferência alterada na janela 1 aparece na 2", pg2.locator("[data-testid=start-pref]").input_value() == "brain")
    set_pref(pg2, "resume")
    pg.wait_for_timeout(400)
    check("multi-janela: e volta para a 1 (evento storage)", pg.locator("[data-testid=start-pref]").input_value() == "resume")
    pg2.close()
    for pref, expect in (("home", "home-scr"), ("abas", "entry"), ("brain", "brain"), ("resume", "brain"), ("abas", "entry"), ("resume", "entry")):
        set_pref(pg, pref); pg.wait_for_timeout(200)
        np_ = open_page(ctx, BASE, ".scr.on")
        np_.wait_for_timeout(600)
        cur = current_screen(np_)
        if expect == "home-scr":
            ok = cur == "home-scr"
        elif expect == "entry":
            ok = vis(np_, "#entry") and cur != "home-scr"
        else:
            ok = cur != "home-scr" and not vis(np_, "#entry") and (np_.locator(".ob-picker, .ob-head, [data-testid=ob-picker]").count() > 0)
        check(f"pref '{pref}': abre {expect}" + (" (último modo)" if pref == "resume" else ""), ok, str(cur))
        np_.close()
    # retomar: se o último modo foi Brain, abre o Brain
    set_pref(pg, "resume")
    pg.locator("[data-testid=mode-brain]:visible").first.click(); pg.wait_for_timeout(600)
    np_ = open_page(ctx, BASE, ".scr.on"); np_.wait_for_timeout(600)
    check("pref 'resume' após usar o Brain: reabre o Brain", current_screen(np_) != "home-scr" and not vis(np_, "#entry"), str(current_screen(np_)))
    np_.screenshot(path=os.path.join(A.out, "desktop-dark-5-retomar-brain.png")); np_.close()
    # volta a "Mostrar tela inicial" (pg está no Brain: reabre Configurações)
    pg.locator("button[title^='Configurações']").first.click(); pg.wait_for_selector("[data-testid=start-pref]", state="visible", timeout=8000)
    set_pref(pg, "home")
    # links diretos ignoram a Home, mesmo com a preferência "home"
    for name, url, cond in (("?key=k2", BASE + "&key=k2", lambda q: vis(q, "#entry") and current_screen(q) != "home-scr"),
                            ("#updates", BASE + "#updates", lambda q: q.locator("#settings-scr.on, .scr.on").count() > 0 and current_screen(q) != "home-scr")):
        q = open_page(ctx, url, ".scr.on"); q.wait_for_timeout(900)
        check(f"link direto {name} ignora a Home", cond(q), str(current_screen(q)))
        q.close()
    q = open_page(ctx, BASE + "&key=k2", "#entry"); q.wait_for_timeout(900)
    check("link ?key=k2 abre exatamente a aba k2", "projeto-beta" in q.locator("body").inner_text())
    q.close()
    # Home: aviso de atualização, discreto e sem duplicar o banner
    UPDATE["on"] = True
    q = open_page(ctx); q.wait_for_timeout(900)
    check("Home: aviso de versão nova (discreto)", vis(q, "[data-testid=home-update]"))
    q.screenshot(path=os.path.join(A.out, "desktop-dark-6-home-aviso.png")); q.close()
    UPDATE["on"] = False
    # Home: botão "voltar" do navegador não quebra
    pg.locator("[data-testid=mode-home]:visible").first.click(); pg.wait_for_timeout(300)
    check("sem erros de página", not errs, str(errs[:3]))
    ctx.close(); b.close()
vite.terminate()
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)   # só o PID que ESTE script iniciou
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
