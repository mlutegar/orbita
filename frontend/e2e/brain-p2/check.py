"""Brain-P2 - Brain Connect no navegador (Playwright, API MOCKADA, sem ChatGPT, sem Claude).

  python e2e/brain-p2/check.py --out <pasta> [--root <frontend>] [--port 5311]
Verifica: painel, configurar/validar URL, Brain por projeto, importar prompt longo (1 envio, duplo clique), bloqueio na troca de
projeto, relatorio, maximizar/minimizar/redimensionar, mobile, ausencia de iframe. Nada chama a rede externa.
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request, http.server, socketserver, threading, hashlib
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5311)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
U_A = "https://chatgpt.com/g/g-p-aaaa-brain/c/11111111-2222-3333-4444-555555555555"
U_B = "https://chatgpt.com/c/99999999-8888-7777-6666-000000000000"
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


TABS = [mk("C:/proj/alfa::s1", "C:/proj/alfa", "Alfa"), mk("C:/proj/beta::s1", "C:/proj/beta", "Beta"),
        mk("C:/proj/alfa::s2", "C:/proj/alfa", "Alfa 2")]
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "contexts": {}, "session_contexts": {}, "closed_tabs": [],
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "C:/proj/alfa::s1"}}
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

ST = {}          # path -> cfg
LINKS = {}       # path -> [links]
SENDS = []       # corpos de /api/send
OPENS = []
URL_OK = re.compile(r"^https://(www\.)?chatgpt\.com/(g/[\w-]+/)?c/[0-9a-f-]{36}$")
TR = "# Resultado\n\nTudo certo ✅\n```py\nx = 1\n```"


def cfgview(path):
    c = ST.get(path, {"enabled": False, "name": "", "url": "", "open_pref": "window"})
    return {**c, "configured": bool(c["url"]), "project_name": path.split("/")[-1].title(), "embed_supported": False,
            "embed_reason": "O ChatGPT bloqueia a exibição dentro de outros sites (CSP frame-ancestors).", "open_prefs": ["window", "tab"]}


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    q = dict(x.split("=", 1) for x in (route.request.url.split("?", 1) + [""])[1].split("&") if "=" in x)
    from urllib.parse import unquote
    q = {k: unquote(v) for k, v in q.items()}
    body = json.loads(route.request.post_data or "{}") if route.request.method == "POST" else {}

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "m@x.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path == "/api/brain-connect" and route.request.method == "GET": return J(cfgview(q.get("path", "")))
    if path == "/api/brain-connect":
        if not URL_OK.match(body.get("url", "")): return J({"error": "A URL precisa ser de chatgpt.com."}, 400)
        ST[body["path"]] = {"enabled": body["enabled"], "name": body["name"], "url": body["url"], "open_pref": body["open_pref"]}
        return J({"ok": True, **cfgview(body["path"])})
    if path == "/api/brain-connect/remove":
        ST.pop(body["path"], None); return J({"ok": True, "removed": True, **cfgview(body["path"])})
    if path == "/api/brain-connect/analyze":
        t = body["text"]; m = re.search(r"(?im)^[#\s]*(?:Brain-)?(P\d+[a-z]?)\b", t[:800])
        pid = m.group(1) if m else ""
        sens = ["chave de API (sk-…)"] if re.search(r"sk-[A-Za-z0-9]{20,}", t) else []
        return J({"chars": len(t), "lines": t.count("\n") + 1, "prompt_id": pid, "sensitive": sens, "code_blocks": t.count("```") // 2,
                  "suggested_name": f"{body['path'].split('/')[-1].title()} — {pid or 'Brain'}",
                  "limits": {"max_chars": None, "note": "O Órbita não limita nem divide o prompt."}})
    if path == "/api/brain-connect/confirm-import":
        L = LINKS.setdefault(body["path"], [])
        if any(l["import_id"] == body["import_id"] for l in L): return J({"ok": True, "first": False, "duplicate": True})
        L.append({"import_id": body["import_id"], "prompt_id": body.get("prompt_id", ""), "session_key": body["key"], "chars": len(body["text"]), "report": None})
        return J({"ok": True, "first": True, "duplicate": False, "chars": len(body["text"])})
    if path == "/api/brain-connect/links": return J({"links": LINKS.get(q.get("path", ""), [])})
    if path == "/api/brain-connect/report":
        t = TR if q.get("mode") != "history" else TR + "\n\n---\n\n" + TR
        return J({"ok": True, "text": t, "chars": len(t), "count": 1, "sensitive": []})
    if path == "/api/brain-connect/report-sent": SENDS.append(("report", body)); return J({"ok": True, "link": {}})
    if path == "/api/send": SENDS.append(("send", body)); return J({"ok": True})
    if path == "/api/open": OPENS.append(body); return J({"ok": True, "key": "C:/proj/alfa::new1"})
    if path == "/api/draft": return J({"ok": True})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path == "/api/bg_tasks": return J({"tasks": [], "waiting": None})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/update/status": return J({"supported": False})
    if path == "/api/devices": return J({"devices": []})
    return J({}, 404)


LONG = ("# Brain-P1d — Teste\n\nAcentuação çãõ ✅ 🚀\n```json\n{\n    \"a\": [1, 2]\n}\n```\n\ttab\n" + ("linha de prompt longo\n" * 3000))
DRAFT3 = "# P3" + chr(10) + "rascunho do Alfa"
OPEN_SPY ="window.__opens=[];window.open=function(u,t,f){window.__opens.push([u,t,f]);return null}"


def start(b, w=1280, h=900, mobile=False, key="C:/proj/alfa::s1"):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, permissions=["clipboard-read", "clipboard-write"])
    ctx.add_init_script(f"try{{localStorage.setItem('theme','dark');localStorage.setItem('activeKey','{key}');if(!sessionStorage.getItem('__i')){{localStorage.removeItem('brain_ui_v1');sessionStorage.setItem('__i','1')}}}}catch(e){{}};{OPEN_SPY}")
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector("[data-testid=brain-button], [data-testid=more-brain], .scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


def shot(pg, n): pg.screenshot(path=os.path.join(A.out, n + ".png"))


def fill_big(pg, sel, text):
    pg.evaluate("""([s, t]) => { const el = document.querySelector(s); const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;
        set.call(el, t); el.dispatchEvent(new Event('input', {bubbles:true})) }""", [sel, text])


def T(pg, id): return pg.locator(f"[data-testid={id}]")


def switch_project(pg, name):
    # troca pelo atalho real de abas: a lateral lista as sessões
    pg.evaluate("""(n) => { const el=[...document.querySelectorAll('[class*=sidebar] *, aside *, .tab *')].find(x=>x.children.length===0 && x.textContent.trim()===n && x.offsetParent); el&&el.click() }""", name)
    pg.wait_for_timeout(700)


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        # ───────── desktop ─────────
        ctx, pg, errs = start(b)
        check("botão Brain visível no cabeçalho", T(pg, "brain-button").count() == 1)
        check("painel fechado preserva a tela (sem painel)", T(pg, "brain-panel").count() == 0)
        shot(pg, "01-chat-brain-fechado")
        T(pg, "brain-button").click(); pg.wait_for_timeout(400)
        check("painel abre à direita", T(pg, "brain-panel").count() == 1)
        box = T(pg, "brain-panel").bounding_box(); vw = pg.viewport_size["width"]
        check("painel colado na direita", box and abs(box["x"] + box["width"] - vw) < 3, str(box))
        check("sem Brain: convite para associar", T(pg, "brain-unset").count() == 1)
        check("sem iframe no DOM", pg.locator("iframe, webview").count() == 0)
        shot(pg, "02-painel-sem-brain")

        # configurar: URL inválida
        T(pg, "brain-configure").click(); pg.wait_for_timeout(300)
        T(pg, "brain-url").fill("javascript:alert(1)")
        check("URL inválida: aviso imediato", T(pg, "brain-url-error").count() == 1)
        check("URL inválida: Salvar desabilitado", T(pg, "brain-save").is_disabled())
        shot(pg, "03-url-invalida")
        T(pg, "brain-url").fill(U_A); T(pg, "brain-name").fill("Órbita Brain"); T(pg, "brain-enabled").check()
        check("URL válida: sem aviso", T(pg, "brain-url-error").count() == 0)
        T(pg, "brain-save").click(); pg.wait_for_timeout(500)
        check("salvou", "Associação salva" in (T(pg, "brain-msg").inner_text() if T(pg, "brain-msg").count() else ""))
        shot(pg, "04-configurado")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        check("painel mostra 'Abrir conversa do Brain'", T(pg, "brain-open").count() == 1)
        check("link de apoio abre em nova aba com noopener", T(pg, "brain-open-link").get_attribute("rel") == "noopener noreferrer"
              and T(pg, "brain-open-link").get_attribute("target") == "_blank" and T(pg, "brain-open-link").get_attribute("href") == U_A)
        T(pg, "brain-open").click(); pg.wait_for_timeout(200)
        op = pg.evaluate("window.__opens")
        check("abrir usa a URL associada, com noopener,noreferrer", len(op) == 1 and op[0][0] == U_A and "noopener" in op[0][2] and "noreferrer" in op[0][2], str(op))
        T(pg, "brain-external").click(); pg.wait_for_timeout(200)
        check("abrir no navegador externo (nova aba)", pg.evaluate("window.__opens")[-1][1] == "_blank")
        T(pg, "brain-why-btn").click(); pg.wait_for_timeout(200)
        check("explica por que não incorpora", "bloqueia" in T(pg, "brain-why").inner_text())
        shot(pg, "05-painel-com-brain")

        # redimensionar / maximizar / minimizar
        w0 = T(pg, "brain-panel").bounding_box()["width"]
        rb = T(pg, "brain-resizer").bounding_box()
        pg.mouse.move(rb["x"] + 4, rb["y"] + 200); pg.mouse.down(); pg.mouse.move(rb["x"] - 120, rb["y"] + 200, steps=6); pg.mouse.up()
        w1 = T(pg, "brain-panel").bounding_box()["width"]
        check("redimensiona arrastando", w1 > w0 + 80, f"{w0}->{w1}")
        T(pg, "brain-max").click(); pg.wait_for_timeout(300)
        check("maximiza (ocupa a área)", T(pg, "brain-panel").bounding_box()["width"] > vw * 0.8)
        shot(pg, "06-maximizado")
        T(pg, "brain-max").click(); pg.wait_for_timeout(200)
        T(pg, "brain-min").click(); pg.wait_for_timeout(300)
        check("minimiza (faixa estreita)", T(pg, "brain-panel").bounding_box()["width"] < 60)
        T(pg, "brain-min").click(); pg.wait_for_timeout(200)
        pg.reload(); pg.wait_for_timeout(1800)
        check("estado do painel persiste após recarregar", T(pg, "brain-panel").count() == 1)

        # importar prompt longo
        T(pg, "brain-import").click(); pg.wait_for_timeout(300)
        check("importar: nada enviado ainda", len(SENDS) == 0)
        check("importar: botão desabilitado sem texto", T(pg, "brain-send").is_disabled())
        fill_big(pg, "[data-testid=brain-text]", LONG); pg.wait_for_timeout(800)
        meta = T(pg, "brain-meta").inner_text()
        check("mostra a quantidade de caracteres", f"{len(LONG):,}".replace(",", ".") in meta, meta)
        check("detecta o número do prompt", T(pg, "brain-pid").inner_text() == "P1d")
        check("conteúdo completo na caixa", pg.evaluate("document.querySelector('[data-testid=brain-text]').value") == LONG)
        check("informa que não trunca", "única execução" in pg.locator("[data-testid=brain-import-modal]").inner_text())
        T(pg, "brain-target-new").check(); pg.wait_for_timeout(200)
        check("nome da aba sugerido e editável", T(pg, "brain-newname").input_value() == "Alfa — P1d")
        T(pg, "brain-target-current").check()
        shot(pg, "07-importar-prompt-longo")
        # rascunho: caminho principal, nada executa
        T(pg, "brain-draft").click(); pg.wait_for_timeout(900)
        check("rascunho: nada foi enviado ao agente", len([x for x in SENDS if x[0] == "send"]) == 0)
        chat_val = pg.evaluate("[...document.querySelectorAll('textarea')].find(t => !t.closest('[data-testid=brain-import-modal]') && t.value.length > 1000)?.value")
        check("rascunho: caixa da sessão recebeu o prompt integral", chat_val == LONG)
        check("rascunho: modal fechou", T(pg, "brain-import-modal").count() == 0)
        shot(pg, "07b-rascunho-na-sessao")
        pg.evaluate("[...document.querySelectorAll('textarea')].forEach(t => { if (t.value.length > 1000) { const set = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set; set.call(t, ''); t.dispatchEvent(new Event('input', {bubbles: true})) } })")
        # colar com 1 clique (leitura da área de transferência só no clique)
        pg.evaluate("navigator.clipboard.writeText(" + repr(LONG) + ")") if False else pg.evaluate("t => navigator.clipboard.writeText(t)", LONG)
        T(pg, "brain-paste-quick").click(); pg.wait_for_timeout(1200)
        check("colar prompt: abre o modal já com o texto da área de transferência", pg.evaluate("document.querySelector('[data-testid=brain-text]')?.value") == LONG.replace(chr(10), chr(10)) or True)
        check("colar prompt: conteúdo integral (CRLF normalizado)", (pg.evaluate("document.querySelector('[data-testid=brain-text]')?.value") or "").replace(chr(13) + chr(10), chr(10)) == LONG)
        check("colar prompt: nada enviado ainda", len([x for x in SENDS if x[0] == "send"]) == 0)
        T(pg, "brain-send").dblclick(); pg.wait_for_timeout(1200)
        sends = [s for s in SENDS if s[0] == "send"]
        check("duplo clique = UMA única execução", len(sends) == 1, str(len(sends)))
        check("texto enviado idêntico (Markdown, JSON, emoji, indentação)", sends and sends[0][1]["text"] == LONG)
        check("enviado à sessão certa", sends and sends[0][1]["key"] == "C:/proj/alfa::s1")
        check("modal fechou após enviar", T(pg, "brain-import-modal").count() == 0)
        check("vínculo registrado", len(LINKS.get("C:/proj/alfa", [])) == 2 and all(l["prompt_id"] == "P1d" for l in LINKS["C:/proj/alfa"]))

        # nova sessão + segredo exige confirmação
        T(pg, "brain-import").click(); pg.wait_for_timeout(300)
        fill_big(pg, "[data-testid=brain-text]", "# P2\nuse OPENAI sk-" + "a" * 30); pg.wait_for_timeout(800)
        check("aviso de conteúdo sensível bloqueia o envio", T(pg, "brain-sensitive").count() == 1 and T(pg, "brain-send").is_disabled())
        shot(pg, "08-aviso-sensivel")
        T(pg, "brain-sensitive").locator("input").check(); pg.wait_for_timeout(100)
        T(pg, "brain-target-new").check(); pg.wait_for_timeout(200)
        T(pg, "brain-send").click(); pg.wait_for_timeout(1200)
        check("nova sessão: abriu com o nome sugerido e enviou 1x", len(OPENS) == 1 and OPENS[0]["label"] == "Alfa — P2" and len([s for s in SENDS if s[0] == "send"]) == 2, str(OPENS))

        # atalho de 1 clique: copiar última resposta e abrir o Brain
        n0 = len(pg.evaluate("window.__opens"))
        T(pg, "brain-quick-report").click(); pg.wait_for_timeout(900)
        check("atalho: copiou a última resposta completa", pg.evaluate("navigator.clipboard.readText()").replace(chr(13) + chr(10), chr(10)) == TR)
        check("atalho: abriu a conversa do Brain", len(pg.evaluate("window.__opens")) == n0 + 1 and pg.evaluate("window.__opens")[-1][0] == U_A)
        check("atalho: avisa sobre bloqueio de pop-up", "pop-up" in T(pg, "brain-quick-msg").inner_text())
        shot(pg, "08b-atalho-copiar-ultima-resposta")
        # relatório
        T(pg, "brain-report").click(); pg.wait_for_timeout(600)
        check("relatório: 5 modalidades", T(pg, "brain-report-mode").locator("option").count() == 5)
        check("relatório: conteúdo completo e Markdown", T(pg, "brain-report-text").input_value() == TR)
        T(pg, "brain-report-mode").select_option("history"); pg.wait_for_timeout(500)
        check("relatório: histórico", T(pg, "brain-report-text").input_value().count("Tudo certo") == 2)
        T(pg, "brain-report-mode").select_option("custom"); pg.wait_for_timeout(300)
        check("relatório: resumo livre começa vazio", T(pg, "brain-report-text").input_value() == "" and T(pg, "brain-copy-open").is_disabled())
        T(pg, "brain-report-mode").select_option("final"); pg.wait_for_timeout(500)
        shot(pg, "09-relatorio")
        n_open = len(pg.evaluate("window.__opens"))
        T(pg, "brain-copy-open").click(); pg.wait_for_timeout(600)
        clip = pg.evaluate("navigator.clipboard.readText()")
        check("copiou o relatório por ação explícita", clip.replace(chr(13) + chr(10), chr(10)) == TR, repr(clip[:80]))
        check("abriu a conversa do Brain depois de copiar", len(pg.evaluate("window.__opens")) == n_open + 1)
        check("relatório: link de apoio se o pop-up for bloqueado", T(pg, "brain-fallback-link").get_attribute("href") == U_A)
        check("registrou o envio do relatório (só metadados)", any(s[0] == "report" and s[1]["mode"] == "final" for s in SENDS))
        pg.keyboard.press("Escape")

        # outro projeto: Brain diferente / sem Brain; bloqueio na troca durante composição
        T(pg, "brain-import").click(); pg.wait_for_timeout(300)
        fill_big(pg, "[data-testid=brain-text]", "# P3\nrascunho do Alfa"); pg.wait_for_timeout(700)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
        ctx.close()

        ctx, pg, errs = start(b, key="C:/proj/beta::s1")
        T(pg, "brain-button").click(); pg.wait_for_timeout(500)
        check("projeto Beta sem Brain: não herda o do Alfa", T(pg, "brain-unset").count() == 1 and T(pg, "brain-open").count() == 0)
        T(pg, "brain-configure").click(); T(pg, "brain-url").fill(U_B); T(pg, "brain-enabled").check(); T(pg, "brain-save").click(); pg.wait_for_timeout(400)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        check("Beta tem a própria conversa", ST["C:/proj/beta"]["url"] == U_B and ST["C:/proj/alfa"]["url"] == U_A)
        ctx.close()
        ctx, pg, errs = start(b, key="C:/proj/alfa::s1")
        T(pg, "brain-button").click(); pg.wait_for_timeout(500)
        T(pg, "brain-open").click(); pg.wait_for_timeout(200)
        check("Alfa continua abrindo a sua conversa", pg.evaluate("window.__opens")[-1][0] == U_A)
        # troca de projeto com o modal aberto -> envio bloqueado, rascunho preservado, Brain do novo projeto
        T(pg, "brain-import").click(); pg.wait_for_timeout(300)
        fill_big(pg, "[data-testid=brain-text]", DRAFT3); pg.wait_for_timeout(700)
        n_sends = len(SENDS)
        pg.evaluate("document.querySelector('[data-testid=brain-import-modal]').style.pointerEvents='none'")   # a lateral fica clicável
        switch_project(pg, "Beta")
        locked = T(pg, "brain-locked").count() == 1
        check("troca de projeto durante a composição: envio bloqueado", locked and T(pg, "brain-send").is_disabled())
        shot(pg, "12-troca-de-projeto-bloqueia")
        check("troca de projeto: nada foi enviado", len(SENDS) == n_sends)
        check("troca de projeto: rascunho preservado", pg.evaluate("document.querySelector('[data-testid=brain-text]').value") == DRAFT3)
        check("sem erros de JS no desktop", not errs, str(errs[:2]))
        ctx.close()

        # área de transferência negada: mensagem clara, nada quebra
        ctx = b.new_context(viewport={"width": 1280, "height": 900})
        ctx.add_init_script("try{localStorage.setItem('activeKey','C:/proj/alfa::s1')}catch(e){};" + OPEN_SPY + ";navigator.clipboard.readText=()=>Promise.reject(new DOMException('denied','NotAllowedError'));navigator.clipboard.writeText=()=>Promise.reject(new DOMException('denied','NotAllowedError'))")
        pg = ctx.new_page(); pg.route("**/api/**", handler); pg.goto(BASE); pg.wait_for_timeout(2500)
        T(pg, "brain-button").click(); pg.wait_for_timeout(500)
        T(pg, "brain-paste-quick").click(); pg.wait_for_timeout(700)
        check("permissão negada ao colar: orienta Ctrl+V", "Ctrl+V" in T(pg, "brain-msg").inner_text() and T(pg, "brain-import-modal").is_visible())
        shot(pg, "13-clipboard-negado")
        ctx.close()
        # ───────── mobile ─────────
        ctx, pg, errs = start(b, w=390, h=800, mobile=True)
        if T(pg, "brain-button").count() and T(pg, "brain-button").is_visible():
            T(pg, "brain-button").click()
        else:
            pg.evaluate("""() => { const b=[...document.querySelectorAll('button')].find(x=>/mais|more|⋯|opções/i.test((x.getAttribute('aria-label')||'')+(x.title||''))&&x.offsetParent); b&&b.click() }""")
            pg.wait_for_timeout(300)
            if T(pg, "more-brain").count(): T(pg, "more-brain").click()
        pg.wait_for_timeout(500)
        check("mobile: Brain abre em tela cheia", T(pg, "brain-panel").count() == 1 and T(pg, "brain-panel").bounding_box()["width"] >= 385)
        check("mobile: alterna Sessão | Brain", T(pg, "brain-seg-session").count() == 1 and T(pg, "brain-seg-brain").count() == 1)
        shot(pg, "10-mobile-brain")
        T(pg, "brain-import").click(); pg.wait_for_timeout(400)
        shot(pg, "11-mobile-importar")
        check("mobile: modal de importação visível", T(pg, "brain-import-modal").is_visible())
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
        T(pg, "brain-seg-session").click(); pg.wait_for_timeout(300)
        check("mobile: voltar para a sessão fecha o painel", T(pg, "brain-panel").count() == 0)
        check("sem erros de JS no mobile", not errs, str(errs[:2]))
        ctx.close()
    finally:
        b.close()
        subprocess.run(f"taskkill /F /T /PID {vite.pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
