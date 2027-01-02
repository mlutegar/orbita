"""Órbita P3.3 - atualização remota no navegador/celular (Playwright, API MOCKADA: nenhum Órbita real é atualizado ou reiniciado).

  python e2e/p3-3/check.py --out <pasta> [--root <frontend>] [--port 5333]
Estados: disponível, aguardando execuções, download, instalação, reconexão, sucesso, falha, remoto desabilitado, VPS, confirmação,
desktop (permissão local) e celular; desktop e celular, temas claro e escuro.
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5333)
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


# Versão atual lida do arquivo VERSION (a interface é compilada com ela); vizinhas derivadas do número final.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "VERSION"), encoding="utf-8") as _f:
    V_CUR = _f.read().strip()
_n = re.search(r"\d+$", V_CUR)
V_NEXT, V_PREV, V_OLD = (V_CUR[:_n.start()] + str(int(_n.group()) + d) for d in (1, -1, -2))

def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def mk(key, path, name):
    return {"key": key, "path": path, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
            "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": name, "folder_name": name}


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
NOTES = "- Atualização remota pelo celular (P3.3).\n- Reconexão automática depois de reiniciar.\n- Correções de estabilidade."
IDLE = {"known": True, "idle": True, "busy_tabs": 0, "queued_blocking": 0, "queued_idle": 0, "running_tools": 0, "pending_ops": 0, "reasons": []}
BUSY = dict(IDLE, idle=False, busy_tabs=2, queued_blocking=3, running_tools=1,
            reasons=["2 aba(s) com o Claude trabalhando", "3 prompt(s) na fila de abas em execução", "1 ferramenta(s)/processo(s) em execução"])
BASE_V = {"instance": {"id": "ab12cd34ef56ab12", "host": "pc-casa", "kind": "desktop", "platform": "windows", "arch": "x86_64",
                       "version": V_CUR, "channel": "rc"},
          "supported": True, "unsupported_reason": "", "enabled": True, "enabled_at": time.time() - 3600, "version": V_CUR,
          "last_check": time.time() - 120, "check_result": {"kind": "available", "version": V_NEXT, "ts": time.time(), "message": "Nova versão " + V_NEXT + " disponível."},
          "available": {"version": V_NEXT, "channel": "rc", "date": "2026-12-10", "notes": NOTES, "size": 52428800},
          "updater_state": "idle", "updater_error": "", "op": None, "waiting": False, "request": None, "activity": IDLE,
          "csrf": "tok-csrf", "server_time": time.time(), "local": False, "device_authorized": True, "secure_transport": True, "devices_count": 1, "history": [], "can_act": True, "account_required": False, "audit": []}


def op(state, **kw):
    return dict({"id": "upd_1", "version": V_NEXT, "from_version": V_CUR, "state": state, "progress": 0.0, "host": "pc-casa",
                 "error": "", "message": ""}, **kw)


VIEWS = {
    "disponivel": dict(BASE_V),
    "ocupado": dict(BASE_V, activity=BUSY),
    "aguardando": dict(BASE_V, activity=BUSY, waiting=True, op=op("waiting_runs", mode="when_idle")),
    "assinatura": dict(BASE_V, op=op("verifying_signature")),
    "download": dict(BASE_V, op=op("downloading", progress=0.42)),
    "integridade": dict(BASE_V, op=op("verifying_integrity", progress=1.0)),
    "instalando": dict(BASE_V, op=op("installing", progress=1.0)),
    "reiniciando": dict(BASE_V, op=op("restarting", progress=1.0)),
    "sucesso": dict(BASE_V, version=V_NEXT, available=None, check_result=None, op=op("done", progress=1.0, message="Órbita atualizado para " + V_NEXT + ".")),
    "falha": dict(BASE_V, op=op("failed", error="Instalador recusado pelo Windows (bloqueado por antivírus/SmartScreen ou sem permissão)",
                                message="A atualização para " + V_NEXT + " não foi concluída; o Órbita continua na versão " + V_CUR + ".")),
    "desabilitada": dict(BASE_V, enabled=False, can_act=False, csrf=""),
    "vps": dict(BASE_V, supported=False, can_act=False, available=None, check_result=None,
                instance=dict(BASE_V["instance"], host="orbita-vps", kind="server", platform="linux", arch="x86_64"),
                unsupported_reason="Esta instância é um servidor/Docker (VPS). O Órbita da VPS é atualizado pelo deploy (git pull + docker compose), nunca pelos instaladores de desktop."),
    "sucesso-novo": dict(BASE_V, version="0.2.0-rc99", available=None, check_result=None, op=op("done", version="0.2.0-rc99", progress=1.0)),
    "interface-antiga": dict(BASE_V, version=V_PREV, available=None, check_result=None, instance=dict(BASE_V["instance"], version=V_PREV)),
    "local-off": dict(BASE_V, enabled=False, local=True, csrf=""),
    "local-on": dict(BASE_V, enabled=True, local=True, device_authorized=False),
    "nao-autorizado": dict(BASE_V, device_authorized=False, can_act=False),
    "http-lan": dict(BASE_V, secure_transport=False, can_act=False),
    "historico": dict(BASE_V, history=[
        {"id": "u0", "state": "done", "version": V_CUR, "from_version": V_PREV, "finished_at": time.time() - 86400, "error": ""},
        {"id": "u9", "state": "failed", "version": V_PREV, "from_version": V_OLD, "finished_at": time.time() - 864000, "error": "Instalador recusado pelo Windows"}]),
}
DEVICES = [
    {"ref": "a1b2c3d4e5", "name": "iPhone · Safari", "paired_at": "2026-12-01T10:00:00", "last_seen_at": "2026-12-10T11:00:00",
     "authorized": True, "authorized_at": "2026-12-10T09:00:00", "last_used": time.time() - 3600},
    {"ref": "f6e5d4c3b2", "name": "Android · Chrome", "paired_at": "2026-12-02T10:00:00", "last_seen_at": "2026-12-09T11:00:00",
     "authorized": False, "authorized_at": None, "last_used": None}]
CUR = {"v": "disponivel", "offline": False, "calls": [], "bodies": []}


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
    if path == "/api/update/remote/status":
        if CUR["offline"]: return route.abort()
        return J(dict(VIEWS[CUR["v"]], server_time=time.time()))
    if path == "/api/update/remote/devices": return J({"devices": DEVICES})
    if path.startswith("/api/update/remote/"):
        CUR["calls"].append(path)
        try: CUR["bodies"].append(json.loads(route.request.post_data or "{}"))
        except Exception: CUR["bodies"].append({})
        if path == "/api/update/remote/authorize":
            if CUR["bodies"][-1].get("password") != "senha": return J({"error": "Senha incorreta.", "code": "bad_password"}, 401)
            return J({"ticket": "tk", "host": "pc-casa", "version": V_NEXT, "expires_at": time.time() + 120})
        if path == "/api/update/remote/install":
            CUR["v"] = "aguardando" if CUR["bodies"][-1].get("mode") == "when_idle" else "assinatura"
            return J({"ok": True, "accepted": True}, 202)
        b = CUR["bodies"][-1]
        if path == "/api/update/remote/devices/authorize":
            for d in DEVICES:
                if d["ref"] == b.get("ref"): d.update(authorized=True, authorized_at="2026-12-10T12:00:00")
            return J({"ok": True})
        if path == "/api/update/remote/devices/revoke":
            for d in DEVICES:
                if d["ref"] == b.get("ref"): d.update(authorized=False, authorized_at=None, last_used=None)
            return J({"ok": True})
        if path == "/api/update/remote/devices/revoke-all":
            for d in DEVICES: d.update(authorized=False, authorized_at=None, last_used=None)
            return J({"ok": True, "removed": 1})
        if path == "/api/update/remote/permission":
            CUR["v"] = "local-on" if CUR["bodies"][-1].get("enabled") else "local-off"
            return J({"ok": True, "enabled": CUR["bodies"][-1].get("enabled")})
        return J({"ok": True})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path == "/api/bg_tasks": return J({"tasks": [], "waiting": None})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/update/status":
        local = CUR["v"].startswith("local")
        return J({"supported": True, "local": local, "version": V_CUR, "hint": "", "settings": {"auto": True, "channel": "rc"}, "state": "idle",
                  "progress": 0, "error": "", "manual_url": "", "last_check": time.time() - 60, "last_result": None,
                  "check_result": None, "stage": "", "available": None, "dismissed": False, "busy_tabs": 0})
    if path == "/api/devices": return J({"devices": []})
    return J({}, 404)


def start(b, theme, w, h, mobile, view, noflag=True):
    CUR["v"], CUR["offline"] = view, False
    CUR["calls"].clear(); CUR["bodies"].clear()
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}');localStorage.setItem('activeKey','C:/proj/alfa::s1')}}catch(e){{}}")
    if noflag:   # a atualização da interface (PWA) é testada à parte: aqui o mock não recarrega a página
        ctx.add_init_script("try{sessionStorage.setItem('orbita-pwa-refreshed-" + V_NEXT + "','1');sessionStorage.setItem('orbita-pwa-refreshed-" + V_CUR + "','1')}catch(e){}")
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_timeout(2000)
    open_updates(pg, mobile)
    return ctx, pg, errs


def open_updates(pg, mobile):
    if mobile:
        pg.evaluate("""() => { const b=[...document.querySelectorAll('button')].find(x=>/abrir barra lateral/i.test((x.getAttribute('aria-label')||'')+' '+(x.title||''))); b&&b.click() }""")
        pg.wait_for_timeout(500)
    pg.evaluate("""() => { const re=/settings|configura/i; const b=[...document.querySelectorAll('button,[role=menuitem],a')].find(x=>x.offsetParent!==null&&re.test((x.getAttribute('aria-label')||'')+' '+(x.title||'')+' '+(x.textContent||''))); b&&b.click() }""")
    pg.wait_for_timeout(700)
    nav = pg.locator("[data-testid=settings-nav-atualizacoes]:visible")
    if nav.count() == 0:
        pg.evaluate("""() => { const b=[...document.querySelectorAll('button')].find(x=>x.offsetParent!==null&&/atualiza/i.test(x.textContent||'')); b&&b.click() }""")
    else:
        nav.first.click()
    pg.wait_for_selector("#settings-updates", timeout=15000)
    pg.wait_for_timeout(900)


def S(pg, view, wait=700):
    CUR["v"] = view
    pg.wait_for_timeout(wait)


def txt(pg): return pg.locator("#settings-updates").inner_text()


def shot(pg, n): pg.screenshot(path=os.path.join(A.out, n + ".png"), full_page=True)


def overflow(pg): return pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")


def state(pg): return pg.locator("#settings-updates").get_attribute("data-ru-state")


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        for dev, (w, h, mob) in {"desktop": (1280, 900, False), "celular": (390, 844, True)}.items():
            for theme in ("light", "dark"):
                tag = f"{dev}-{theme}"
                ctx, pg, errs = start(b, theme, w, h, mob, "disponivel")
                # 01 disponível: identifica computador/versão, changelog, ações
                t = txt(pg)
                check(f"[{tag}] identifica computador e versão", "pc-casa" in t and V_CUR in t and "windows x86_64" in t)
                check(f"[{tag}] mostra o acesso (rede/Tailscale/PWA)", "Acesso:" in t)
                check(f"[{tag}] versão disponível e changelog", V_NEXT in t and "Reconexão automática" in t)
                check(f"[{tag}] botões Atualizar agora / quando terminar", pg.get_by_role("button", name="Atualizar agora").count() == 1 and pg.get_by_role("button", name="Atualizar quando as execuções terminarem").count() == 1)
                check(f"[{tag}] sem rolagem horizontal", not overflow(pg))
                shot(pg, f"01-disponivel-{tag}")
                # confirmação explícita (computador + versão) + senha
                pg.get_by_role("button", name="Atualizar agora").click(); pg.wait_for_timeout(400)
                dlg = pg.locator("[role=dialog]")
                check(f"[{tag}] confirmação cita computador e versões", "pc-casa" in dlg.inner_text() and V_CUR in dlg.inner_text() and V_NEXT in dlg.inner_text())
                check(f"[{tag}] confirmar exige senha", dlg.locator("button.st-btn--primary").is_disabled())
                shot(pg, f"02-confirmacao-{tag}")
                dlg.locator("input[type=password]").fill("errada"); dlg.locator("button.st-btn--primary").click(); pg.wait_for_timeout(500)
                check(f"[{tag}] senha errada: erro e nada instalado", "Senha incorreta" in dlg.inner_text() and "/api/update/remote/install" not in CUR["calls"])
                dlg.locator("input[type=password]").fill("senha"); dlg.locator("button.st-btn--primary").click(); pg.wait_for_timeout(900)
                inst = [b2 for c, b2 in zip(CUR["calls"], CUR["bodies"]) if c.endswith("/install")]
                check(f"[{tag}] pedido: ticket, nonce, idempotência, host e versão confirmados, sem URL/comando",
                      len(inst) == 1 and inst[0]["ticket"] == "tk" and len(inst[0]["nonce"]) >= 16 and len(inst[0]["idempotency_key"]) >= 16
                      and inst[0]["confirm_host"] == "pc-casa" and inst[0]["confirm_version"] == V_NEXT
                      and not ({"url", "path", "cmd", "installer", "argv"} & set(inst[0])))
                check(f"[{tag}] sem erros de página", not errs, str(errs[:2]))
                ctx.close()
                CUR["calls"].clear(); CUR["bodies"].clear()

                # 03 atividade em andamento: "agora" bloqueado, "quando terminar" permitido
                ctx, pg, errs = start(b, theme, w, h, mob, "ocupado")
                check(f"[{tag}] ocupado: Atualizar agora desabilitado", pg.get_by_role("button", name="Atualizar agora").is_disabled() and not pg.get_by_role("button", name="Atualizar quando as execuções terminarem").is_disabled())
                check(f"[{tag}] ocupado: explica o motivo e que nada é encerrado", "2 aba(s)" in txt(pg) and "nenhuma sessão será encerrada" in txt(pg))
                shot(pg, f"03-atividade-em-andamento-{tag}")
                pg.get_by_role("button", name="Atualizar quando as execuções terminarem").click(); pg.wait_for_timeout(300)
                dlg = pg.locator("[role=dialog]")
                check(f"[{tag}] quando terminar: texto correto", "quando todas as execuções terminarem" in dlg.inner_text())
                dlg.locator("input[type=password]").fill("senha"); dlg.locator("button.st-btn--primary").click(); pg.wait_for_timeout(2200)
                inst = [b2 for c, b2 in zip(CUR["calls"], CUR["bodies"]) if c.endswith("/install")]
                check(f"[{tag}] modo when_idle enviado", inst and inst[-1]["mode"] == "when_idle")
                check(f"[{tag}] aguardando execuções", state(pg) == "waiting_runs" and "Aguardando término das execuções" in txt(pg))
                check(f"[{tag}] aguardando: registrada e Cancelar", "continua mesmo se você fechar o navegador" in txt(pg) and pg.get_by_text("Cancelar atualização agendada").count() == 1)
                check(f"[{tag}] aguardando: sem % inventada", "%" not in pg.locator(".ru-progress").inner_text())
                shot(pg, f"04-aguardando-execucoes-{tag}")
                ctx.close()

                # 05.. etapas reais
                ctx, pg, errs = start(b, theme, w, h, mob, "assinatura")
                check(f"[{tag}] verificando assinatura", state(pg) == "verifying_signature" and "Verificando assinatura" in txt(pg))
                S(pg, "download")
                pg.wait_for_timeout(1800)
                check(f"[{tag}] download com % medida", state(pg) == "downloading" and "42%" in txt(pg))
                shot(pg, f"05-download-{tag}")
                S(pg, "integridade", 1800)
                check(f"[{tag}] verificando integridade", state(pg) == "verifying_integrity")
                S(pg, "instalando", 1800)
                check(f"[{tag}] instalando sem %", state(pg) == "installing" and "%" not in pg.locator(".ru-progress").inner_text())
                shot(pg, f"06-instalacao-{tag}")
                S(pg, "reiniciando", 1800)
                check(f"[{tag}] reiniciando", state(pg) == "restarting")
                # reconexão: servidor some (esperado), a tela mostra "Reconectando" sem declarar sucesso
                CUR["offline"] = True
                pg.wait_for_timeout(4500)
                check(f"[{tag}] reconectando (desconexão esperada)", state(pg) == "reconnecting" and "Reconectando" in txt(pg) and "esperada" in txt(pg))
                check(f"[{tag}] reconectando não declara sucesso", "Atualização concluída" not in pg.locator(".ru-progress > div").first.inner_text())
                shot(pg, f"07-reconexao-{tag}")
                # volta o servidor, ainda na versão antiga (state=restarting): continua sem sucesso
                CUR["offline"] = False
                pg.wait_for_timeout(6500)
                check(f"[{tag}] reconectou mas servidor ainda não confirmou: sem sucesso", state(pg) != "done")
                S(pg, "sucesso", 3000)
                check(f"[{tag}] sucesso só com a versão confirmada", state(pg) == "done" and V_NEXT in txt(pg) and "Versão confirmada pelo servidor" in txt(pg))
                check(f"[{tag}] sucesso: sem rolagem horizontal", not overflow(pg))
                shot(pg, f"08-sucesso-{tag}")
                ctx.close()

                ctx, pg, errs = start(b, theme, w, h, mob, "falha")
                check(f"[{tag}] falha com motivo e versão preservada", state(pg) == "failed" and "Instalador recusado" in txt(pg) and "continua na versão " + V_CUR in txt(pg))
                shot(pg, f"09-falha-{tag}")
                ctx.close()

                ctx, pg, errs = start(b, theme, w, h, mob, "desabilitada")
                check(f"[{tag}] remoto desabilitado: aviso e passo a passo no computador", "desativada neste computador" in txt(pg) and "no computador" in txt(pg))
                check(f"[{tag}] remoto desabilitado: sem Atualizar", pg.get_by_role("button", name="Atualizar agora").count() == 0 and pg.get_by_text("Buscar atualizações").first.is_disabled())
                shot(pg, f"10-remoto-desabilitado-{tag}")
                ctx.close()

                ctx, pg, errs = start(b, theme, w, h, mob, "vps")
                check(f"[{tag}] VPS: mecanismo diferente, sem ações de instalar", "servidor/Docker (VPS)" in txt(pg) and "deploy" in txt(pg)
                      and pg.get_by_role("button", name="Atualizar agora").count() == 0 and pg.get_by_text("Buscar atualizações").first.is_disabled())
                check(f"[{tag}] VPS identifica o servidor (host e versão)", V_CUR in txt(pg) and "orbita-vps" in txt(pg))
                shot(pg, f"11-vps-docker-{tag}")
                ctx.close()

        for dev, (w, h, mob) in {"desktop": (1280, 900, False), "celular": (390, 844, True)}.items():
            ctx, pg, errs = start(b, "light", w, h, mob, "interface-antiga")
            check(f"[{dev}] interface ≠ servidor: aviso e botão de recarregar", "Esta tela é da versão " + V_CUR in txt(pg) and V_PREV in txt(pg)
                  and pg.get_by_role("button", name="Recarregar interface").count() == 1)
            shot(pg, f"15-interface-antiga-em-cache-{dev}-light")
            ctx.close()

        # PWA com front antigo em cache: ao reconectar com state=done e backend de outra versão, limpa caches e recarrega 1x
        ctx, pg, errs = start(b, "light", 390, 844, True, "reiniciando", noflag=False)
        navs = []
        pg.on("framenavigated", lambda f: navs.append(f.url) if f == pg.main_frame else None)
        pg.evaluate("async () => { const c = await caches.open('claude-web-antigo'); await c.put('/x', new Response('velho')) }")
        CUR["offline"] = True; pg.wait_for_timeout(3500)
        CUR["offline"] = False; CUR["v"] = "sucesso-novo"; pg.wait_for_timeout(9000)
        left = pg.evaluate("async () => (await caches.keys()).includes('claude-web-antigo')")
        check("[pwa] front antigo: recarregou sozinho depois de confirmar a versão nova", len(navs) >= 1, str(navs))
        check("[pwa] caches antigos apagados", left is False)
        ctx.close()

        # permissão local (no computador): habilitar uma vez / revogar
        for dev, (w, h, mob) in {"desktop": (1280, 900, False), "celular": (390, 844, True)}.items():
            tag = f"{dev}-light"
            ctx, pg, errs = start(b, "light", w, h, mob, "local-off")
            card = pg.locator("#settings-remote-update")
            check(f"[{tag}] local: cartão de atualização remota (desligado)", card.get_attribute("data-ru-permission") == "off"
                  and "Permitir atualização remota do Órbita por dispositivos autorizados." in card.inner_text())
            shot(pg, f"12-permissao-local-desligada-{tag}")
            card.locator("input[type=checkbox]").click(); pg.wait_for_timeout(400)
            shot(pg, f"13-permissao-local-confirmar-{tag}")
            pg.locator("[role=dialog] button.st-btn--primary").click(); pg.wait_for_timeout(2500)
            check(f"[{tag}] local: habilitada chama a rota com enabled=true", any(c.endswith("/permission") for c in CUR["calls"]) and CUR["bodies"][-1].get("enabled") is True)
            check(f"[{tag}] local: ligada", pg.locator("#settings-remote-update").get_attribute("data-ru-permission") == "on")
            shot(pg, f"14-permissao-local-ligada-{tag}")
            pg.locator("#settings-remote-update input[type=checkbox]").click(); pg.wait_for_timeout(2500)
            check(f"[{tag}] local: revogar", pg.locator("#settings-remote-update").get_attribute("data-ru-permission") == "off")
            check(f"[{tag}] local: sem rolagem horizontal", not overflow(pg))
            ctx.close()

        # P3.4: dispositivos autorizados (no computador), dispositivo não autorizado, HTTP sem proteção, histórico
        for dev, (w, h, mob) in {"desktop": (1280, 900, False), "celular": (390, 844, True)}.items():
            tag = f"{dev}-light"
            DEVICES[0].update(authorized=True, last_used=time.time() - 3600)
            DEVICES[1].update(authorized=False, authorized_at=None, last_used=None)
            ctx, pg, errs = start(b, "light", w, h, mob, "local-on")
            lst = pg.locator("[data-ru-devices]")
            check(f"[{tag}] P3.4 lista de dispositivos com autorizado/não autorizado e último uso",
                  lst.count() == 1 and "iPhone" in lst.inner_text() and "Android" in lst.inner_text()
                  and "último uso" in lst.inner_text() and "Não autorizado" in lst.inner_text())
            shot(pg, f"16-dispositivos-autorizados-{tag}")
            pg.locator("[data-device=f6e5d4c3b2] button").click(); pg.wait_for_timeout(1200)
            check(f"[{tag}] P3.4 autorizar chama a rota com o ref", any(c.endswith("/devices/authorize") for c in CUR["calls"]) and CUR["bodies"][-1].get("ref") == "f6e5d4c3b2")
            check(f"[{tag}] P3.4 lista reflete a autorização", pg.locator("[data-device=f6e5d4c3b2]").get_attribute("data-authorized") == "yes")
            pg.locator("[data-device=a1b2c3d4e5] button").click(); pg.wait_for_timeout(1200)
            check(f"[{tag}] P3.4 revogar um dispositivo", pg.locator("[data-device=a1b2c3d4e5]").get_attribute("data-authorized") == "no"
                  and pg.locator("[data-device=f6e5d4c3b2]").get_attribute("data-authorized") == "yes")
            pg.get_by_role("button", name="Revogar todos").click(); pg.wait_for_timeout(1200)
            check(f"[{tag}] P3.4 revogar todos", pg.locator("[data-authorized=yes]").count() == 0 and CUR["calls"][-1].endswith("/devices/revoke-all") or any(c.endswith("/devices/revoke-all") for c in CUR["calls"]))
            check(f"[{tag}] P3.4 sem rolagem horizontal", not overflow(pg))
            ctx.close()
            for view, shotn, must in (("nao-autorizado", "17-dispositivo-nao-autorizado", "não está autorizado"),
                                      ("http-lan", "18-http-sem-protecao", "Conexão sem proteção"),
                                      ("historico", "19-historico", "Histórico de atualizações")):
                ctx, pg, errs = start(b, "light", w, h, mob, view)
                if view == "historico":
                    pg.locator(".ru-history summary").click(); pg.wait_for_timeout(300)
                    check(f"[{tag}] P3.4 histórico mostra resultado concluído e falho", "concluída" in txt(pg) and "falhou" in txt(pg))
                else:
                    check(f"[{tag}] P3.4 {view}: bloqueia com explicação", must in txt(pg) and pg.get_by_role("button", name="Atualizar agora").count() == 0)
                    check(f"[{tag}] P3.4 {view}: Buscar atualizações desabilitado", pg.get_by_text("Buscar atualizações").first.is_disabled())
                shot(pg, f"{shotn}-{tag}")
                check(f"[{tag}] P3.4 {view}: sem rolagem horizontal", not overflow(pg))
                ctx.close()
    finally:
        b.close()
        subprocess.run(f"taskkill /F /T /PID {vite.pid}", shell=True, capture_output=True)

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
