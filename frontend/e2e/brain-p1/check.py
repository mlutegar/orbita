"""Brain-P1 - card "Autenticacao Anthropic": estados, troca de conta, fluxo remoto, API key, nao-admin.

  python e2e/brain-p1/check.py --out <pasta> [--root <frontend>] [--port 5301]

A API e MOCKADA (sem Claude, sem servidor, sem conta real); so o frontend roda (vite).
Nada aqui chama o modelo, faz login ou logout de verdade.
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, queue, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5301)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
URL = "https://claude.ai/oauth/authorize?code=true&client_id=EXEMPLO&state=NAO-VAZAR"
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
    pg.locator("#settings-claude-auth").scroll_into_view_if_needed()
    pg.locator("#settings-claude-auth").screenshot(path=os.path.join(A.out, f"{name}.png"))


TAB = {"key": "k1", "path": "C:/proj/alfa", "name": "alfa", "items": [], "busy": False, "ports": [], "plan": False,
       "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": "Alfa", "folder_name": "alfa"}
HELLO = {"type": "hello", "tabs": [TAB], "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "contexts": {}, "session_contexts": {}, "closed_tabs": [],
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "max_attachment_mb": 50, "quick_prompts": "", "quick_prompt_cards": []}


class SSE(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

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
                time.sleep(5)
                self.wfile.write(b": ka\n\n")
                self.wfile.flush()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB_PORT = A.port + 1000
threading.Thread(target=_Srv(("127.0.0.1", HUB_PORT), SSE).serve_forever, daemon=True).start()

S = {}      # estado simulado do servidor
CALLS = []


def base_check(**kw):
    d = {"provider": "anthropic", "configured_method": "claude_ai", "effective_method": "claude_ai", "method_source": "configurado",
         "state": "authenticated", "logged_in": True, "cli_auth_method": "claude.ai", "api_key_available": False,
         "billing_warning": False, "divergences": [], "operational": {"known": False}, "checked_at": int(time.time()), "error": "",
         "account": "m***@exemplo.com", "plan": "max", "config_dir": "C:/Users/x/.claude", "shared_profile": True,
         "api_key_source": "", "api_key_storage": "dpapi", "cli_path": "C:/sdk/claude.exe",
         "affects": ["abas Claude (SDK)", "gateway /api/ask*", "bot do Telegram"],
         "cli": {"path": "C:/sdk/claude.exe", "origin": "sdk-embutido", "version": "2.1.165",
                 "external_path": "C:/npm/claude.cmd", "external_version": "2.1.337"},
         "found": True, "method": "claude.ai", "detail": "Método: claude.ai", "path": "C:/sdk/claude.exe",
         "login": {"active": False, "state": "idle"}, "is_admin": True}
    d.update(kw)
    return d


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    body = route.request.post_data or ""

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events":
        return route.continue_(url=f"http://127.0.0.1:{HUB_PORT}/events")
    if path == "/api/auth/me":
        return J({"db_enabled": True, "id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": S.get("admin", True)})
    if path == "/api/config":
        return J(CFG)
    if path == "/api/models":
        return J({"claude": {"models": []}})
    if path == "/api/projects":
        return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path == "/api/claude-login/check":
        return J(S["check"]())
    if path == "/api/claude-login/state":
        return J(S["login"])
    if path.startswith("/api/claude-login/"):
        CALLS.append((path, json.loads(body or "{}"), route.request.url))
        r = S.get("post", {}).get(path)
        if r:
            return J(r[1], r[0])
        return J({"ok": True})
    if path.startswith("/api/codex-login"):
        return J({"logged_in": False, "detail": "", "found": True})
    if path in ("/api/bg_tasks/all",):
        return J({"tabs": []})
    if path == "/api/bg_tasks":
        return J({"tasks": [], "waiting": None})
    if path == "/api/telegram/status":
        return J({"enabled": False})
    if path == "/api/update/status":
        return J({"supported": False})
    if path == "/api/devices":
        return J({"devices": []})
    return J({}, 404)


def open_settings(b, w=1280, h=900, mobile=False):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile)
    ctx.add_init_script("try{localStorage.setItem('theme','dark')}catch(e){}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    CALLS.clear()
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1200)
    if mobile:
        pg.evaluate("""() => { const b=[...document.querySelectorAll('button')].find(x=>/barra lateral/i.test(x.getAttribute('aria-label')||'')); b&&b.click() }""")
        pg.wait_for_timeout(400)
    pg.evaluate("""() => { const re=/settings|configura/i; const b=[...document.querySelectorAll('button,[role=menuitem],a')].find(x=>x.offsetParent!==null&&re.test((x.getAttribute('aria-label')||'')+' '+(x.title||'')+' '+(x.textContent||''))); b&&b.click() }""")
    pg.wait_for_timeout(500)
    if mobile:   # no celular o Configuracoes abre a lista de secoes primeiro
        loc = pg.locator("[data-testid=settings-nav-geral]")
        if loc.count():
            loc.first.click()
    pg.wait_for_selector("#settings-claude-auth", timeout=15000)
    pg.wait_for_timeout(800)
    return ctx, pg, errs


def btn(pg, text):
    return pg.locator("#settings-claude-auth button, #settings-claude-auth a", has_text=text)


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        # 1. autenticado (admin): "Trocar conta" continua acessivel; seletor de metodo nao some
        S.update(admin=True, check=lambda: base_check(), login={"active": False, "state": "idle"}, post={})
        ctx, pg, errs = open_settings(b)
        shot(pg, "1-autenticado")
        card = pg.locator("#settings-claude-auth").inner_text()
        check("mostra provedor, metodo configurado, conta mascarada e ultima verificacao",
              all(x in card for x in ("Anthropic", "Conta Claude (assinatura)", "m***@exemplo.com", "Última verificação")))
        check("badge Autenticado", "Autenticado" in card and "Logado" not in card)
        check("'Trocar conta' acessivel enquanto autenticado", btn(pg, "Trocar conta").count() == 1)
        check("'Usar API key' acessivel enquanto autenticado (nao fica preso a 'Logado')", btn(pg, "Usar API key").count() == 1)
        check("mostra CLI embutido x externo", "embutido no SDK" in card and "v2.1.337" in card)
        check("integracao 'nao testada' (credencial presente != operacional)", "não testada" in card)
        check("sem segredo na tela", "sk-ant" not in card and "oauth/authorize" not in card)

        # 2. trocar conta: confirmacao com impacto, depois fluxo oficial
        btn(pg, "Trocar conta").first.click()
        pg.wait_for_timeout(400)
        dlg = pg.locator(".confirm-box").inner_text()
        pg.screenshot(path=os.path.join(A.out, "2-confirmar-troca.png"))
        check("confirmacao informa sessao atual, perfil compartilhado e servicos afetados",
              all(x in dlg for x in ("Sessão atual", "compartilhada", "gateway", "Telegram", "Se você cancelar, nada muda")))
        S["post"]["/api/claude-login/start"] = (200, {"ok": True, "active": True, "state": "awaiting_browser", "kind": "switch",
                                                      "session_id": "sid1", "url": URL, "code_sent": False, "timeout": 600, "error": ""})
        S["login"] = {"active": True, "state": "awaiting_browser", "kind": "switch", "session_id": "sid1", "url": URL,
                      "code_sent": False, "timeout": 600, "error": ""}
        pg.locator(".confirm-box button", has_text="Trocar conta").click()
        pg.wait_for_selector("#settings-claude-auth input[placeholder*='código']", timeout=8000)
        shot(pg, "3-aguardando-autenticacao")
        st = [c for c in CALLS if c[0] == "/api/claude-login/start"]
        check("troca envia kind=switch com confirm=true", st and st[0][1].get("kind") == "switch" and st[0][1].get("confirm") is True)
        check("nenhuma chamada de logout na troca", not any(c[0].endswith("/logout") for c in CALLS))
        card = pg.locator("#settings-claude-auth").inner_text()
        check("fluxo remoto: oferece link oficial para abrir no proprio navegador", "Abrir página da Anthropic" in card and "Copiar link" in card)
        check("link abre com noopener", pg.locator("#settings-claude-auth a[href^='https://claude.ai']").get_attribute("rel") == "noopener noreferrer")
        check("'Cancelar autenticacao' disponivel", btn(pg, "Cancelar autenticação").count() == 1)
        pg.fill("#settings-claude-auth input[placeholder*='código']", "CODIGO-DE-TESTE-123")
        S["login"] = {"active": True, "state": "authenticating", "kind": "switch", "session_id": "sid1", "url": URL, "code_sent": True, "timeout": 600, "error": ""}
        btn(pg, "Enviar").click()
        pg.wait_for_timeout(600)
        sc = [c for c in CALLS if c[0].endswith("/submit-code")]
        check("codigo vai no corpo POST (nunca na URL) com session_id", sc and sc[0][1]["session_id"] == "sid1" and "CODIGO" not in sc[0][2])
        pg.wait_for_timeout(1800)
        shot(pg, "4-autenticando")
        check("estado 'Autenticando' exibido", "Autenticando" in pg.locator("#settings-claude-auth").inner_text())
        S["login"] = {"active": False, "state": "success"}
        S["check"] = lambda: base_check(account="n***@outra.com")
        pg.wait_for_timeout(2600)
        shot(pg, "5-conta-trocada")
        card = pg.locator("#settings-claude-auth").inner_text()
        check("apos sucesso: nova conta e mensagem", "n***@outra.com" in card and "autenticada e verificada" in card)
        ctx.close()

        # 3. cancelar
        S.update(check=lambda: base_check(), login={"active": True, "state": "awaiting_browser", "kind": "login", "session_id": "s2", "url": URL, "code_sent": False, "timeout": 600, "error": ""})
        S["check"] = lambda: base_check(login=S["login"], state="disconnected", logged_in=False, cli_auth_method="none")
        ctx, pg, errs = open_settings(b)
        S["post"]["/api/claude-login/cancel"] = (200, {"ok": True, "cancelled": True})
        btn(pg, "Cancelar autenticação").click()
        S["login"] = {"active": False, "state": "idle"}
        pg.wait_for_timeout(1200)
        check("cancelar chama a rota com session_id", any(c[0].endswith("/cancel") and c[1].get("session_id") == "s2" for c in CALLS))
        check("cancelar informa que nada foi alterado", "Nada foi alterado" in pg.locator("#settings-claude-auth").inner_text())
        ctx.close()

        # 4. API key invalida: chave anterior mantida, sem vazar
        S.update(check=lambda: base_check(), login={"active": False, "state": "idle"})
        S["post"] = {"/api/claude-login/set-method": (409, {"error": "sem chave", "code": "no_key"}),
                     "/api/claude-login/set-key": (400, {"ok": False, "status": "invalid", "error": "A Anthropic recusou esta chave (inválida ou revogada).", "kept_previous": True})}
        ctx, pg, errs = open_settings(b)
        btn(pg, "Usar API key").first.click()
        pg.wait_for_selector("#settings-claude-auth input[placeholder^='sk-ant']", timeout=5000)
        pg.fill("#settings-claude-auth input[placeholder^='sk-ant']", "sk-ant-api03-CHAVE-DE-TESTE-INVALIDA-0000")
        card = pg.locator("#settings-claude-auth").inner_text()
        check("aviso de cobranca independente da assinatura", "independente da assinatura" in card)
        btn(pg, "Validar e salvar").click()
        pg.wait_for_timeout(700)
        shot(pg, "6-api-key-invalida")
        card = pg.locator("#settings-claude-auth").inner_text()
        check("falha de validacao nao vira sucesso e informa que a anterior foi mantida", "recusou" in card and "anterior foi mantida" in card and "salva." not in card)
        check("chave digitada nao aparece em texto na tela (campo password)",
              pg.locator("#settings-claude-auth input[placeholder^='sk-ant']").get_attribute("type") == "password")
        ctx.close()

        # 5. divergencia (API key do ambiente + assinatura) e metodo api_key
        S.update(check=lambda: base_check(state="divergent", divergences=[{"code": "env_credential_ignored",
                 "message": "Há ANTHROPIC_API_KEY no ambiente do servidor; o Órbita o IGNORA para não cobrar pela API enquanto você usa a assinatura."}]),
                 login={"active": False, "state": "idle"}, post={})
        ctx, pg, errs = open_settings(b)
        shot(pg, "7-divergente")
        card = pg.locator("#settings-claude-auth").inner_text()
        check("divergencia explicita", "Configuração divergente" in card and "IGNORA" in card)
        ctx.close()
        S.update(check=lambda: base_check(configured_method="api_key", effective_method="api_key", cli_auth_method="api_key",
                 billing_warning=True, api_key_available=True, api_key_source="dpapi", account="", plan=""))
        ctx, pg, errs = open_settings(b)
        shot(pg, "8-api-key-ativa")
        card = pg.locator("#settings-claude-auth").inner_text()
        check("metodo API key mostra aviso de cobranca por uso", "cobrado por consumo" in card)
        check("acoes de chave: substituir, remover, voltar a conta Claude",
              all(btn(pg, t).count() >= 1 for t in ("Substituir chave", "Remover chave", "Usar conta Claude")))
        ctx.close()

        # 6. estados sem autenticacao / inconclusivo / sessao expirada / erro
        for nome, kw, esperado in [
            ("9-nao-configurado", dict(state="not_configured", logged_in=False, configured_method=None, cli_auth_method="none"), "Não configurado"),
            ("10-sessao-expirada", dict(state="session_expired", logged_in=False, cli_auth_method="none"), "Sessão expirada"),
            ("11-inconclusivo", dict(state="inconclusive", logged_in=None, error="o claude auth status não respondeu em 25s", cli_auth_method=""), "Validação inconclusiva"),
            ("12-erro-sem-cli", dict(state="error", logged_in=None, error="Claude Code não encontrado", next_step="Instale com: npm install -g @anthropic-ai/claude-code", cli_auth_method="", cli={"path": ""}), "Erro")]:
            S["check"] = (lambda kw=kw: base_check(**kw))
            ctx, pg, errs = open_settings(b)
            shot(pg, nome)
            card = pg.locator("#settings-claude-auth").inner_text()
            check(f"estado '{esperado}'", esperado in card)
            if nome.startswith(("9", "10")):
                check(f"{nome}: oferece configurar/reconectar", btn(pg, "Configurar conta Claude").count() + btn(pg, "Reconectar").count() >= 1)
            if nome.startswith("11"):
                check("inconclusivo nao diz que esta deslogado", "não quer dizer que você esteja deslogado" in card)
            ctx.close()

        # 7. usuario comum: so leitura
        S.update(check=lambda: base_check(is_admin=False, account="", plan="", cli={}), admin=False)
        ctx, pg, errs = open_settings(b)
        shot(pg, "13-usuario-comum")
        card = pg.locator("#settings-claude-auth").inner_text()
        check("usuario comum: sem conta e sem acoes de troca", "m***@" not in card and btn(pg, "Trocar conta").count() == 0
              and btn(pg, "Usar API key").count() == 0 and "Somente o administrador" in card)
        check("usuario comum ainda pode verificar status", btn(pg, "Verificar status").count() == 1)
        ctx.close()

        # 8. celular
        S.update(check=lambda: base_check(), admin=True, login={"active": False, "state": "idle"})
        ctx, pg, errs = open_settings(b, 390, 844, mobile=True)
        shot(pg, "14-celular")
        over = pg.evaluate("() => { const e=document.querySelector('#settings-claude-auth'); return e.scrollWidth - e.clientWidth }")
        check("celular: sem rolagem horizontal no card", over <= 1, f"(excesso {over}px)")
        ctx.close()
        check("sem erros de JS na pagina", not errs, str(errs[:2]))
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        fails.append("excecao: %s" % e)
    finally:
        try:
            b.close()
        except Exception:
            pass
        subprocess.run(f"taskkill /F /T /PID {vite.pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
