"""Órbita P10.1.36 - barra lateral por modo (Início | Abas | Brain). A API é MOCKADA (só o frontend roda, via vite); dados 100% sintéticos.

  python e2e/p10-1-36/check.py --out <pasta> [--port 5336]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5336)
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
    {"path": "C:/proj/projeto-alfa", "name": "projeto-alfa", "available": True, "active": True}, {"path": "C:/proj/projeto-beta", "name": "projeto-beta", "available": True, "active": False}]}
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


with sync_playwright() as p:
    b = p.chromium.launch()
    errs = []
    VPS = (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True), ("mobile320", {"width": 320, "height": 640}, True))
    for tag, vp, mobile in VPS:
        for theme in (("dark", "light") if tag != "mobile320" else ("dark",)):
            t = f"{tag}-{theme}"
            CLOSED.clear(); POSTS.clear(); EMPTY["on"] = False
            ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
            ctx.add_init_script(f"try{{ if(!localStorage.getItem('_i')){{ localStorage.clear(); localStorage.setItem('_i','1'); localStorage.setItem('theme','{theme}') }} }}catch(e){{}}")
            pg = open_page(ctx)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            # ── Início ──────────────────────────────────────────────────────────────────────
            check(t + ": abre no Início", current_screen(pg) == "home-scr")
            drawer(pg, mobile); pg.wait_for_timeout(1200)   # no celular a gaveta só lê os Brains ao abrir
            check(t + ": barra do Início (data-mode=home)", mode_of(pg) == "home")
            check(t + ": Início mostra atalhos Nova aba e Abrir Brain", cnt(pg, "[data-testid=sbh-new-tab]") == 1 and cnt(pg, "[data-testid=sbh-open-brain]") == 1)
            need = {"waiting": 1, "reports": 2, "interrupted": 1, "wrap": 3, "messages": 2}
            got = {k: (int(pg.locator(f"[data-testid=sbh-pend-{k}]:visible").first.get_attribute("data-count")) if cnt(pg, f"[data-testid=sbh-pend-{k}]") else None) for k in need}
            check(t + ": pendências com contagens corretas", got == need, str(got))
            check(t + ": texto 'N sessões concluídas podem ser fechadas'", "3" in pg.locator("[data-testid=sbh-pend-wrap]:visible").first.inner_text() and "sessões concluídas podem ser fechadas" in pg.locator("[data-testid=sbh-pend-wrap]:visible").first.inner_text())
            check(t + ": sem estado vazio quando há pendências", cnt(pg, "[data-testid=sbh-empty]") == 0)
            check(t + ": Início sem lista de abas, sem Brains e sem Fechadas", cnt(pg, "[data-tab-key]") == 0 and cnt(pg, "[data-testid=sb-brains]") == 0 and cnt(pg, "[data-testid=sb-nav-abas]") == 0)
            check(t + ": Início tem recentes (abas e Brains)", cnt(pg, "[data-testid=sbh-recent-tab]") >= 3 and cnt(pg, "[data-testid=sbh-recent-brain]") >= 2)
            check(t + ": rodapé comum no Início", common_footer(pg))
            if mobile:
                check(t + ": sem rolagem horizontal", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
                tgt = pg.locator("[data-testid=sbh-pend-wrap]:visible").first.bounding_box()["height"]
                check(t + ": alvos de toque >= 44px", tgt >= 44, str(tgt))
            pg.screenshot(path=os.path.join(A.out, f"{t}-1-inicio.png"))
            # lote: confirmação obrigatória (nada é fechado antes do botão)
            pg.locator("[data-testid=sbh-pend-wrap]:visible").first.click(); pg.wait_for_timeout(300)
            check(t + ": lote abre lista com confirmação, sem fechar nada", cnt(pg, "[data-testid=sbh-wrap-list]") == 1 and not POSTS and cnt(pg, "[data-testid=sbh-wrap-confirm]") == 1)
            pg.screenshot(path=os.path.join(A.out, f"{t}-2-inicio-lote.png"))
            pg.locator("[data-testid=sbh-wrap-list]:visible input[type=checkbox]").first.uncheck()
            pg.locator("[data-testid=sbh-wrap-confirm]:visible").first.click(); pg.wait_for_timeout(900)
            closed_ids = sorted(i for body in POSTS for i in body.get("run_ids", []))
            check(t + ": fechar lote envia só os marcados (2 de 3), por projeto", closed_ids == ["a2", "b1"] and len(POSTS) == 2, str(POSTS))
            check(t + ": contagem do lote cai para 1 (o desmarcado)", pg.locator("[data-testid=sbh-pend-wrap]:visible").first.first.get_attribute("data-count") == "1")
            # navegação das pendências
            pg.locator("[data-testid=sbh-pend-reports]:visible").first.click(); pg.wait_for_timeout(700)
            check(t + ": 'relatórios aguardando' leva ao Brain do projeto (aba Prompts)", current_screen(pg) in ("obrain-scr", "ob-scr") or "obrain" in (current_screen(pg) or ""), str(current_screen(pg)))
            check(t + ": ...e a barra vira a do Brain", (drawer(pg, mobile) or True) and mode_of(pg) == "brain")
            close_drawer(pg, mobile)
            switch(pg, "home", mobile)
            drawer(pg, mobile)
            pg.locator("[data-testid=sbh-pend-waiting]:visible").first.click(); pg.wait_for_timeout(700)
            check(t + ": 'aguardando você' abre a aba com autorização pendente (k2)", vis(pg, "#entry") and "projeto-beta" in pg.locator("body").inner_text())
            # ── Abas ────────────────────────────────────────────────────────────────────────
            drawer(pg, mobile)
            check(t + ": barra do modo Abas", mode_of(pg) == "abas")
            check(t + ": Abas mostra as abas abertas com estado", cnt(pg, "[data-tab-key]") == 3)
            check(t + ": Abas mostra Nova aba, Terminal e Todas as abas", sb(pg).locator("button[title='Terminal do projeto']").count() == 1 and sb(pg).locator("button[title='Todas as abas']").count() == 1 and cnt(pg, "[data-testid=sb-nav-abas] button") == 4)
            check(t + ": Abas SEM lista de Brains e sem pendências do Início", cnt(pg, "[data-testid=sb-brains]") == 0 and cnt(pg, "[data-testid=sb-brain]") == 0 and cnt(pg, "[data-testid=sidebar-home]") == 0)
            check(t + ": Abas tem busca de aba e seleção", cnt(pg, "input[placeholder^='Buscar aba']") == 1)
            check(t + ": rodapé comum nas Abas", common_footer(pg))
            pg.screenshot(path=os.path.join(A.out, f"{t}-3-abas.png"))
            close_drawer(pg, mobile)
            pg.locator("#entry").fill("rascunho que nao pode sumir"); pg.locator("#entry").blur(); pg.wait_for_timeout(300)
            # ── Brain ───────────────────────────────────────────────────────────────────────
            switch(pg, "brain", mobile)
            drawer(pg, mobile)
            check(t + ": barra do modo Brain", mode_of(pg) == "brain")
            check(t + ": Brain lista os Brains (global + 2)", cnt(pg, "[data-testid=sb-brain]") == 3)
            check(t + ": Brain SEM abas, sem Fechadas e sem navegação de abas", cnt(pg, "[data-tab-key]") == 0 and cnt(pg, "[data-testid=sb-nav-abas]") == 0 and cnt(pg, "[data-testid=sidebar-home]") == 0)
            ind = {k: sorted(e.inner_text() for e in pg.locator(f"[data-testid=sb-brain-{k}]:visible").all()) for k in ("runs", "halted", "reports")}
            # P10.1.47: verde = ativas agora (alfa: aba ocupada + execução sem aba = 2; beta: aba aguardando autorização = 1); interrompida em cinza
            check(t + ": indicadores discretos (execuções ativas e relatórios)", ind == {"runs": ["1", "2"], "halted": ["1"], "reports": ["2"]}, ind)
            check(t + ": bloco do Brain selecionado (conversa permanente + nova sessão)", cnt(pg, "[data-testid=sb-conv-chat]") == 1 and cnt(pg, "[data-testid=sb-conv-new]") == 1)
            check(t + ": rodapé comum no Brain", common_footer(pg))
            pg.screenshot(path=os.path.join(A.out, f"{t}-4-brain.png"))
            pg.locator("[data-testid=sb-conv-new]:visible").first.click(); pg.wait_for_timeout(500)
            check(t + ": 'Nova sessão' abre a aba Sessão do Brain", json.loads(pg.evaluate("localStorage.getItem('obrain_ui_v1')")).get("tab") == "session" and mode_of_screen(pg) == "brain")
            close_drawer(pg, mobile)
            # Configurações mantém a barra do modo de origem (não vira Abas)
            drawer(pg, mobile)
            sb(pg).locator("button[title^='Configurações']").click(); pg.wait_for_timeout(700)
            drawer(pg, mobile)
            check(t + ": Configurações a partir do Brain mantém a barra do Brain", mode_of(pg) == "brain")
            close_drawer(pg, mobile)
            # troca de modo preserva o estado
            switch(pg, "abas", mobile)
            check(t + ": voltar a Abas preserva o rascunho", pg.locator("#entry").input_value() == "rascunho que nao pode sumir")
            # ── Início zerado ───────────────────────────────────────────────────────────────
            ctx.close()
            EMPTY["on"] = True
            ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
            ctx.add_init_script(f"try{{ if(!localStorage.getItem('_i')){{ localStorage.clear(); localStorage.setItem('_i','1'); localStorage.setItem('theme','{theme}') }} }}catch(e){{}}")
            pg = open_page(ctx); pg.on("pageerror", lambda e: errs.append(str(e)))
            drawer(pg, mobile); pg.wait_for_timeout(1200)
            got0 = sum(cnt(pg, f"[data-testid=sbh-pend-{k}]") for k in ("wrap", "reports", "interrupted", "messages"))
            # a aba k2 ainda pede autorização (vem do SSE): só essa pendência resta
            check(t + ": zerando Brains, restam só as abas aguardando", got0 == 0 and cnt(pg, "[data-testid=sbh-pend-waiting]") == 1)
            ctx.close(); EMPTY["on"] = False

    # ── recolhida (desktop) ─────────────────────────────────────────────────────────────────
    CLOSED.clear(); POSTS.clear(); EMPTY["on"] = False
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script("try{ if(!localStorage.getItem('_i')){ localStorage.clear(); localStorage.setItem('_i','1'); localStorage.setItem('theme','dark'); localStorage.setItem('sidebarCollapsed','1') } }catch(e){}")
    pg = open_page(ctx); pg.on("pageerror", lambda e: errs.append(str(e)))
    rail = lambda: pg.locator("aside.sidebar.rail").count() == 1
    if not rail():
        pg.locator("[data-rail-btn]").first.click() if pg.locator("[data-rail-btn]").count() else None
        pg.keyboard.press("Control+b"); pg.wait_for_timeout(300)
    if not rail():
        pg.evaluate("document.querySelector('[title^=\"Recolher\"], [aria-label^=\"Recolher\"]')?.click()")
    check("recolhida: barra recolhida ativa", rail())
    check("recolhida/Início: alternador de 4 modos (P10.1.42) + Nova aba + pendências", pg.locator("[data-testid=rail-modes] [data-rail-btn]").count() == 4 and pg.locator("[data-testid=rail-home]").count() == 1)
    badge = pg.locator("[data-testid=rail-home] .rail-badge").inner_text() if pg.locator("[data-testid=rail-home] .rail-badge").count() else ""
    check("recolhida/Início: selo com o total de pendências (1+2+1+3+2=9)", badge == "9", badge)
    pg.screenshot(path=os.path.join(A.out, "desktop-dark-5-recolhida-inicio.png"))
    pg.locator("[data-testid=rail-modes] [data-rail-btn]").nth(1).click(); pg.wait_for_timeout(600)
    check("recolhida/Abas: grupos e busca de abas (sem Brains)", pg.locator("[data-testid=rail-brains]").count() == 0 and pg.locator("[data-tip='Buscar aba ou grupo']").count() == 1 and pg.locator("[data-tip='Terminal']").count() == 1)
    pg.screenshot(path=os.path.join(A.out, "desktop-dark-6-recolhida-abas.png"))
    pg.locator("[data-testid=rail-modes] [data-rail-btn]").nth(2).click(); pg.wait_for_timeout(600)
    check("recolhida/Brain: só Brains (global + 2), sem busca de abas", pg.locator("[data-testid=rail-brains] [data-rail-btn]").count() == 3 and pg.locator("[data-tip='Buscar aba ou grupo']").count() == 0)
    pg.screenshot(path=os.path.join(A.out, "desktop-dark-7-recolhida-brain.png"))
    check("recolhida: rodapé comum (Configurações, Menu, tema, expandir)", all(pg.locator(f"[data-tip^='{x}']").count() >= 1 for x in ("Configurações", "Menu global", "Tema", "Expandir")))
    ctx.close()

    # ── aviso de atualização no Início + multi-janela ───────────────────────────────────────
    UPDATE["on"] = True
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_init_script("try{ if(!localStorage.getItem('_i')){ localStorage.clear(); localStorage.setItem('_i','1'); localStorage.setItem('theme','dark') } }catch(e){}")
    pg = open_page(ctx); pg.wait_for_timeout(600)
    check("Início: aviso de atualização na barra (reaproveitado)", cnt(pg, "[data-testid=sbh-update]") == 1)
    pg.screenshot(path=os.path.join(A.out, "desktop-dark-8-inicio-aviso.png"))
    pg2 = open_page(ctx)
    pg2.on("pageerror", lambda e: errs.append(str(e)))
    pg.locator("[data-testid=mode-brain]:visible").first.click(); pg.wait_for_timeout(500)
    check("multi-janela: cada janela mantém a barra do seu modo", mode_of(pg) == "brain" and mode_of(pg2) == "home")
    # link direto
    q = open_page(ctx, BASE + "&key=k2", "#entry")
    check("link direto ?key=k2 abre a aba e a barra de Abas", "projeto-beta" in q.locator("body").inner_text() and mode_of(q) == "abas")
    UPDATE["on"] = False
    check("sem erros de página", not errs, str(errs[:3]))
    ctx.close(); b.close()
vite.terminate()
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)   # só o PID que ESTE script iniciou
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
