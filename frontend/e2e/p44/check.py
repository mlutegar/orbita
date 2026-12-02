"""P44 - emojis restantes, caixa de texto, Quick Prompts em cards, editar mensagem (versoes 1/2), agrupar abas por projeto.

  python e2e/p44/check.py --out <pasta> [--phase before|after] [--root <frontend>] [--port 5198]

phase=before: prints do estado anterior (rc10) para comparar. phase=after: prints + conferencias (OK/FAIL).
A API e mockada (sem Claude, sem servidor); so o frontend roda (vite).
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--phase", default="after")
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5198)
A = ap.parse_args()
AFTER = A.phase == "after"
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
    if not AFTER:
        return
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(pg, name, full=False):
    pg.screenshot(path=os.path.join(A.out, f"{A.phase}-{name}.png"), full_page=full)


# ───────────────────────────── dados simulados ─────────────────────────────
LEGACY = [
    "resuma o estado atual do projeto", "implemente", "sugere melhorias?", "continue",
    "Dê git add . (TUDO, NÃO SÓ O QUE FOI FEITO AQUI), dê commit e dê push. Faz git pull também, me fale se tiver conflito.",
    "📱 Rode pro celular: Leia o projeto completo para entender sua estrutura.\n\n## ETAPA 1 — Analise o projeto\nLeia a estrutura de arquivos e identifique:\n- FRONT-END: package.json com script 'dev'?\n- BACK-END: requirements.txt, app.py?\n\n## ETAPA 2 — Portas\n- Vite: 5173 | Next.js: 3000 | FastAPI: 8000\n\n## ETAPA 3 — Suba os servidores em 0.0.0.0 e me passe o link.",
    "💻 Analise este projeto e execute tudo o que for necessário para que a aplicação rode no computador.\n\n1. Instale as dependências\n2. Suba o front e o back\n3. Teste as rotas principais",
    "faca commit das mudancas com uma boa mensagem e de push",
]
from cw import quickprompts as qp
CARDS = qp.migrate(LEGACY)
CARDS[2]["action"] = "insert"
CARDS[3]["devices"] = "desktop"
CARDS[4]["action"] = "queue"
CARDS[7].update({"scope": "projects", "projects": ["C:/proj/alfa"]})
CARDS[1]["enabled"] = False
STATE = {"admin": True, "cards": [dict(c) for c in CARDS]}

PROJECTS = {"folders": [{"path": "C:/proj/alfa", "name": "alfa"}, {"path": "C:/proj/Projeto Beta", "name": "Projeto Beta"}],
            "quick": CARDS, "default_parent": "C:/proj", "scan_roots": ["C:/proj"],
            "roots_setup": {"needed": False, "suggestions": []}}
# lista SEM o id do modelo da aba: o nome vem do fallback (bug "Sonnet 5 5")
MODELS = {"claude": {"models": [
    {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "description": "x", "input_mtok": 5.0, "output_mtok": 25.0, "context": "1M"}]}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "max_attachment_mb": 50,
       "quick_prompts": "\n".join(LEGACY), "quick_prompt_cards": CARDS}
ME = {"db_enabled": True, "id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True}


def tab(key, name, path=None, **kw):
    t = {"key": key, "path": path or "C:/proj/" + name, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
         "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": kw.pop("project_name", ""),
         "folder_name": kw.pop("folder_name", "")}
    t.update(kw)
    return t


TABS = [
    tab("k1", "alfa", "C:/proj/alfa", project_name="Alfa", folder_name="alfa"),
    tab("k2", "beta", "C:/proj/Projeto Beta", busy=True, project_name="Projeto Beta"),
    tab("k3", "alfa-api", "C:/proj/alfa", project_name="Alfa", folder_name="alfa"),
    tab("k4", "gama", "C:/proj/gama", folder_name="gama"),
    tab("k5", "alfa-docs", "C:/proj/alfa", busy=True, project_name="Alfa", folder_name="alfa"),
]
GROUPS = {"groups": {"g1": {"name": "Meu grupo", "color": "#6366f1"}}, "assign": {"k4": "g1"}, "order": ["g1"],
          "collapsed": [], "active_key": "k1"}
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {"k1": 1.23, "k2": 0.5, "k3": 0.77, "k5": 0.1},
         "tags": {}, "ts_ip": "", "lan_ip": "", "groups": GROUPS,
         "contexts": {}, "session_contexts": {}, "closed_tabs": []}
MD = "**Pronto!** Atualizei o `README.md` e rodei os testes.\n\n- item **um**\n- item *dois*"


def load(key, items, edits=None):
    t = dict(next(x for x in TABS if x["key"] == key))
    t.update({"type": "load", "items": items, "edits": edits or []})
    return t


def U(i, text, seq, **kw):
    return dict({"type": "user", "id": i, "seq": seq, "text": text, "ts": 1764600000 + seq}, **kw)


def As(i, text, seq):
    return {"type": "assistant", "id": i, "seq": seq, "text": text, "ts": 1764600000 + seq}


SYS_MSGS = [
    {"type": "sys", "text": "⏳ Tarefa em segundo plano iniciada: npm run build", "id": "s1", "seq": 5},
    {"type": "sys", "text": "✅ Tarefa em segundo plano concluída: npm run build (código 0)", "id": "s2", "seq": 6},
    {"type": "sys", "text": "❌ Tarefa em segundo plano falhou: pytest -q (código 2)", "id": "s3", "seq": 7},
    {"type": "sys", "text": "⚠️ Sessão caiu — reconectando...", "id": "s4", "seq": 8},
    {"type": "sys", "text": "📌 2 contextos fixos injetados (🌐 global, 🧠 projeto).", "id": "s5", "seq": 9},
]
CONV = [U("u1", "Crie um endpoint /saude 🚀 que devolve ok", 1), As("a1", "Feito: criei `/saude`.\n\n" + MD, 2),
        U("u2", "Agora adicione testes para ele", 3), As("a2", "Adicionei 3 testes em `tests/test_saude.py`.", 4)] + SYS_MSGS
EDITED = [U("u1", "Crie um endpoint /saude 🚀 que devolve ok", 1), As("a1", "Feito: criei `/saude`.\n\n" + MD, 2),
          U("u2b", "Agora adicione testes de integração para ele, usando pytest-asyncio", 12),
          As("a2b", "Criei 2 testes de integração com `pytest-asyncio`.", 13)]
CALLS = []
EVENTS = [HELLO, {"type": "usage", "session_usd": 2.6, "total_usd": 2.6, "by_project": {}, "by_day": {}, "tab_usd": HELLO["tab_usd"]}, load("k1", CONV, [])] + [load(k, [As("x" + k, MD, 1)]) for k in ("k2", "k3", "k4", "k5")]

# ── servidor SSE de verdade (conexao longa): sem banner "Desconectado" nos prints e eventos entregues na hora ──
import http.server, queue, socketserver, threading


class Hub:
    def __init__(self):
        self.q = queue.Queue()
        self.initial = []
        self.gen = 0


HUB = Hub()


class SSEHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _w(self, txt):
        self.wfile.write(txt.encode("utf-8"))
        self.wfile.flush()

    def do_GET(self):
        self.send_response(200)
        for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        gen = HUB.gen
        try:
            for e in HUB.initial:
                self._w("data: " + json.dumps(e) + chr(10) + chr(10))
            last = time.time()
            while HUB.gen == gen:
                try:
                    self._w("data: " + json.dumps(HUB.q.get(timeout=0.2)) + chr(10) + chr(10))
                except queue.Empty:
                    if time.time() - last > 10:
                        self._w(": ka" + chr(10) + chr(10))
                        last = time.time()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB_PORT = A.port + 1000
_srv = _Srv(("127.0.0.1", HUB_PORT), SSEHandler)
threading.Thread(target=_srv.serve_forever, daemon=True).start()


def new_page(b, w, h, mobile, theme="dark", events=None, extra_init=""):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1,
                        accept_downloads=True)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}};{extra_init}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    CALLS.clear()
    HUB.gen += 1
    while not HUB.q.empty():
        HUB.q.get_nowait()
    HUB.initial = events or EVENTS
    STATE["cards"] = [dict(c) for c in CARDS]

    def handler(route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]

        def J(o, st=200):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
        body = route.request.post_data or ""
        if path == "/api/events":
            return route.continue_(url=f"http://127.0.0.1:{HUB_PORT}/events")
        if path == "/api/auth/me":
            return J(ME)
        if path == "/api/projects":
            return J(dict(PROJECTS, quick=STATE["cards"]))
        if path == "/api/models":
            return J(MODELS)
        if path == "/api/config":
            return J(CFG)
        if path == "/api/quick_prompts":
            if route.request.method == "POST":
                STATE["cards"] = json.loads(body)["cards"]
                CALLS.append(("qp_save", len(STATE["cards"])))
                return J({"ok": True, "cards": STATE["cards"]})
            return J({"cards": STATE["cards"]})
        if path == "/api/default_model":
            return J({"model": "claude-sonnet-5-5"})
        if path.startswith("/api/upload"):
            return J({"ok": True, "name": "relatorio.pdf", "path": "C:/tmp/relatorio.pdf"})
        if path == "/api/send":
            CALLS.append(("send", json.loads(body)))
            return J({"ok": True})
        if path == "/api/queue/add":
            CALLS.append(("queue", json.loads(body)))
            return J({"ok": True})
        if path == "/api/edit_message":
            d = json.loads(body)
            CALLS.append(("edit", d))
            HUB.q.put(load("k1", EDITED, [{"gid": "u2", "active": 1, "total": 2, "anchor": "u2b"}]))
            return J({"ok": True, "id": "u2b"})
        if path == "/api/edit_switch":
            d = json.loads(body)
            CALLS.append(("switch", d))
            if d["version"] == 0:
                HUB.q.put(load("k1", CONV, [{"gid": "u2", "active": 0, "total": 2, "anchor": "u2"}]))
            else:
                HUB.q.put(load("k1", EDITED, [{"gid": "u2", "active": 1, "total": 2, "anchor": "u2b"}]))
            return J({"ok": True})
        if path in ("/api/bg_tasks/all",):
            return J({"tabs": []})
        if path == "/api/bg_tasks":
            return J({"tasks": [], "waiting": None})
        if path == "/api/telegram/status":
            return J({"enabled": False})
        if path == "/api/update/status":
            return J({"supported": False})
        if path == "/api/claude-login/check":
            return J({"logged_in": True, "detail": "Logado", "found": True})
        if path.startswith("/api/codex-login"):
            return J({"logged_in": False, "detail": "", "found": True})
        if path == "/api/devices":
            return J({"devices": []})
        return J({}, 404)
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button, [role=menuitem], a')].find(x => x.offsetParent !== null && re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on')||{}).id")


EMOJI_RX = re.compile("[\U0001F000-\U0001FAFF☀-➿⭐⭕⏳⌛✅❌✨ℹ⟳]")


def emoji_leaks(pg, ignore_user=True):
    """Emoji na interface. Texto digitado pelo usuario (mensagens .msg-user / textarea) e ignorado de proposito."""
    txt = pg.evaluate("""() => {
        const skip = e => e.closest('[data-testid=user-msg], textarea, .edit-box, .qp-chip, .qp-row');
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        let out = [];
        while (walker.nextNode()) { const n = walker.currentNode; const p = n.parentElement;
          if (!p || !p.offsetParent && p.tagName !== 'BODY') continue; if (skip(p)) continue; out.push(n.nodeValue); }
        const attrs = [...document.querySelectorAll('[title],[aria-label],[placeholder]')].filter(e => e.offsetParent !== null && !skip(e))
          .map(e => (e.title||'') + (e.getAttribute('aria-label')||'') + (e.placeholder||''));
        return out.join(' ') + ' ' + attrs.join(' '); }""")
    return sorted(set(EMOJI_RX.findall(txt)))


def open_sidebar_mobile(pg):
    click_text(pg, "Abrir barra lateral")
    pg.wait_for_timeout(400)


def goto_settings(pg, mob, section=None):
    if mob:
        open_sidebar_mobile(pg)
    click_text(pg, r"settings|configura")
    pg.wait_for_timeout(500)
    if screen(pg) != "settings":
        pg.keyboard.press("Control+,")
        pg.wait_for_timeout(400)
    if section:
        loc = pg.locator(f"[data-testid=settings-nav-{section}]")
        if loc.count():
            loc.first.click()
            pg.wait_for_timeout(500)


def goto_chat(pg, mob, key_text="alfa"):
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(400)


COMBOS = ((390, 844, True, "dark"), (390, 844, True, "light"), (1280, 800, False, "dark"), (1280, 800, False, "light"))


def main(b):
    for (w, h, mob, theme) in COMBOS:
        tag = f"{w}-{theme}"
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        pg.wait_for_selector("#entry", timeout=8000)

        # ── 1. emojis restantes (chat com mensagens de sistema do servidor) ──
        shot(pg, f"emojis-chat-{tag}")
        body = pg.evaluate("document.body.innerText")
        if AFTER:
            check(f"emojis {tag}: nenhum emoji na interface do chat", not emoji_leaks(pg), str(emoji_leaks(pg)))
            check(f"emojis {tag}: mensagem de segundo plano virou icone", pg.locator(".msg.sys .ic").count() >= 4)
            check(f"emojis {tag}: nome do modelo sem 'Sonnet 5 5' ({'aparece como 5.5' if 'Sonnet 5.5' in body else 'nao exibido neste tamanho'})", "Sonnet 5 5" not in body and (mob or "Sonnet 5.5" in body))
            check(f"emojis {tag}: emoji digitado na mensagem continua", "🚀" in pg.locator("[data-testid=user-msg]").first.inner_text())
        if mob:
            open_sidebar_mobile(pg)
            shot(pg, f"emojis-sidebar-{tag}")
            if AFTER:
                check(f"emojis {tag}: sidebar sem emoji", not emoji_leaks(pg), str(emoji_leaks(pg)))
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)

        # ── 2. caixa de texto ──
        pg.evaluate("window.scrollTo(0,0)")
        ta = pg.locator("#entry")
        if mob:
            pg.evaluate("document.querySelector('.sidebar-backdrop, .sb-backdrop')?.click()")
        shot(pg, f"caixa-vazia-{tag}")
        if AFTER:
            top = pg.evaluate("""() => { const t = document.querySelector('#entry'); const box = t.closest('.composer-box') || t.parentElement.parentElement;
                return t.getBoundingClientRect().top - box.getBoundingClientRect().top }""")
            check(f"caixa {tag}: respiro superior >= 10px entre a borda e o texto/placeholder", top >= 10, f"{top:.0f}px")
            gap = pg.evaluate("""() => { const q = [...document.querySelectorAll('.qp-chip')].pop(); const t = document.querySelector('#entry');
                if (!q) return null; return t.closest('.composer-box').getBoundingClientRect().top - q.getBoundingClientRect().bottom }""")
            check(f"caixa {tag}: chips de Quick Prompt acima, com distancia", gap is not None and 6 <= gap <= 30, f"{gap}")
        ta.fill("Primeira linha da mensagem\nSegunda linha com mais texto para conferir o espaçamento\nTerceira linha\nQuarta linha")
        pg.wait_for_timeout(300)
        shot(pg, f"caixa-varias-linhas-{tag}")
        ta.fill("")
        pg.set_input_files("input[type=file]", {"name": "relatorio.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 teste"})
        pg.wait_for_timeout(900)
        ta.fill("Resuma o relatório em anexo")
        shot(pg, f"caixa-anexo-{tag}")
        ta.fill("")
        # modo fila: aba k2 esta trabalhando
        pg.evaluate("window.dispatchEvent(new Event('resize'))")
        if mob:
            open_sidebar_mobile(pg)
        try:
            pg.locator("[data-tab-key=k2]").first.get_by_text("beta").first.dispatch_event("click", timeout=4000)
        except Exception:
            if AFTER:
                raise
            pg.get_by_text("beta").first.dispatch_event("click")
        pg.wait_for_timeout(700)
        ph = pg.get_attribute("#entry", "placeholder") or ""
        shot(pg, f"caixa-fila-{tag}")
        if AFTER:
            check(f"caixa {tag}: modo fila mostra o placeholder de fila", "enfileirar" in ph, ph)
        ctx.close()

    # ── 3/4. Quick Prompts em cards + chips (claro/escuro, 390/1280) ──
    for (w, h, mob, theme) in COMBOS:
        tag = f"{w}-{theme}"
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        goto_settings(pg, mob, "quickprompts" if AFTER else "geral")
        pg.wait_for_timeout(500)
        if not AFTER:
            shot(pg, f"qp-config-{tag}", full=True)
            ctx.close()
            continue
        shot(pg, f"qp-lista-migrada-{tag}", full=True)
        cards = pg.locator("[data-testid=qp-card]")
        n0 = cards.count()
        check(f"qp {tag}: todos os prompts antigos viraram card", n0 == len(LEGACY), f"{n0}")
        check(f"qp {tag}: 'Rode pro celular' e 'Analise este projeto…' tem card proprio, sem emoji no nome",
              pg.locator(".qpe-head-name", has_text="Rode pro celular").count() == 1
              and pg.locator(".qpe-head-name", has_text=re.compile("Analise este projeto")).count() == 1
              and not EMOJI_RX.search(pg.locator("[data-testid=qp-card]").all_inner_texts().__str__()))
        # editar o card longo
        pg.locator(".qpe-head-name", has_text="Rode pro celular").click()
        pg.wait_for_timeout(300)
        shot(pg, f"qp-card-aberto-{tag}", full=True)
        txt = pg.locator("[data-testid=qp-text]").input_value()
        check(f"qp {tag}: texto longo com varias linhas intacto", txt == LEGACY[5], f"{len(txt)} car.")
        pg.locator(".qpe-btn", has_text="Prévia").first.click()
        pg.wait_for_timeout(300)
        check(f"qp {tag}: previa em markdown renderiza titulo", pg.locator(".qpe-preview h2").count() >= 1)
        shot(pg, f"qp-card-previa-{tag}", full=True)
        pg.locator(".qpe-btn", has_text="Editar").first.click()
        pg.fill("[data-testid=qp-name]", "Rode no celular")
        pg.locator(".qpe-icon[title=rocket]").click()
        pg.select_option("[data-testid=qp-action]", "queue")
        pg.select_option("[data-testid=qp-devices]", "mobile")
        pg.select_option("[data-testid=qp-scope]", "projects")
        pg.wait_for_timeout(300)
        shot(pg, f"qp-opcoes-projetos-{tag}", full=True)
        pg.locator(".qpe-projects label", has_text="alfa").first.click()
        pg.wait_for_timeout(900)
        saved = STATE["cards"][5]
        check(f"qp {tag}: opcoes salvas (nome, icone, acao, aparelho, projetos)",
              saved["name"] == "Rode no celular" and saved["icon"] == "rocket" and saved["action"] == "queue"
              and saved["devices"] == "mobile" and saved["scope"] == "projects" and saved["projects"] == ["C:/proj/alfa"], str({k: saved[k] for k in ("name", "icon", "action", "devices", "scope", "projects")}))
        # novo / duplicar / excluir + desfazer
        pg.click("[data-testid=qp-add]")
        pg.wait_for_timeout(500)
        check(f"qp {tag}: novo card", pg.locator("[data-testid=qp-card]").count() == n0 + 1)
        pg.locator("[data-testid=qp-dup]").first.click()
        pg.wait_for_timeout(500)
        check(f"qp {tag}: duplicar", pg.locator("[data-testid=qp-card]").count() == n0 + 2)
        pg.locator("[data-testid=qp-del]").first.click()
        pg.wait_for_timeout(400)
        check(f"qp {tag}: excluir mostra Desfazer", pg.locator("[data-testid=qp-undo]").count() == 1)
        shot(pg, f"qp-excluir-desfazer-{tag}", full=True)
        pg.click("[data-testid=qp-undo-btn]")
        pg.wait_for_timeout(500)
        check(f"qp {tag}: desfazer restaura", pg.locator("[data-testid=qp-card]").count() == n0 + 2)
        # reordenar arrastando (ponteiro)
        names0 = [x.strip() for x in pg.locator(".qpe-head-name").all_inner_texts()]
        pg.locator("[data-testid=qp-grip]").nth(0).scroll_into_view_if_needed()
        pg.evaluate("document.querySelector('[data-testid=settings-content]').scrollTop = 0")
        pg.wait_for_timeout(200)
        g0 = pg.locator("[data-testid=qp-grip]").nth(0).bounding_box()
        g2 = pg.locator("[data-testid=qp-grip]").nth(2).bounding_box()
        pg.mouse.move(g0["x"] + 8, g0["y"] + 8)
        pg.mouse.down()
        pg.mouse.move(g2["x"] + 8, g2["y"] + 10, steps=8)
        pg.mouse.up()
        pg.wait_for_timeout(700)
        names1 = [x.strip() for x in pg.locator(".qpe-head-name").all_inner_texts()]
        check(f"qp {tag}: reordenar arrastando", names1.index(names0[0]) >= 2 and names1 != names0 and sorted(names1) == sorted(names0), f"{names0[:3]} -> {names1[:3]}")
        check(f"qp {tag}: ordem salva no servidor", [c["name"] for c in STATE["cards"]][:3] == names1[:3])
        # exportar / importar
        with pg.expect_download() as dl:
            pg.click("[data-testid=qp-export]")
        exp = json.loads(open(dl.value.path(), encoding="utf-8").read())
        check(f"qp {tag}: exportar JSON", exp["kind"] == "quick-prompts" and len(exp["cards"]) == len(STATE["cards"]))
        imp = json.dumps({"cards": [{"name": "Importado", "text": "texto importado", "icon": "zap"}]})
        pg.set_input_files("[data-testid=qp-import-file]", {"name": "qp.json", "mimeType": "application/json", "buffer": imp.encode()})
        pg.wait_for_timeout(800)
        check(f"qp {tag}: importar JSON", any(c["name"] == "Importado" for c in STATE["cards"]))
        check(f"qp {tag}: sem erro de pagina", not errs, str(errs[:2]))
        ctx.close()

        # chips na barra de entrada
        STATE_CARDS_BACKUP = None
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        pg.wait_for_selector("[data-testid=qp-chips]", timeout=8000)
        names = [x.strip() for x in pg.locator(".qp-chip").all_inner_texts()]
        shot(pg, f"qp-chips-{tag}")
        check(f"qp {tag}: chip desativado nao aparece", "implemente" not in names, str(names))
        check(f"qp {tag}: chip 'so PC' {'some' if mob else 'aparece'} no {'celular' if mob else 'PC'}",
              (CARDS[3]["name"] not in names) if mob else (CARDS[3]["name"] in names), str(names))
        check(f"qp {tag}: chip do projeto alfa aparece na aba alfa", CARDS[7]["name"] in names, str(names))
        check(f"qp {tag}: chips tem icone", pg.locator(".qp-chip svg").count() == len(names))
        scrolls = pg.evaluate("() => { const e = document.querySelector('[data-testid=qp-chips]'); return e.scrollWidth > e.clientWidth }")
        check(f"qp {tag}: rolagem horizontal quando nao cabe", scrolls == mob or not mob or scrolls, f"{scrolls}")
        pg.locator(".qp-all").click()
        pg.wait_for_timeout(300)
        shot(pg, f"qp-ver-todos-{tag}")
        check(f"qp {tag}: 'ver todos (N)' abre lista", pg.locator(".qp-row").count() == len(names), f"{pg.locator('.qp-row').count()} vs {len(names)}")
        pg.fill(".qp-search", "commit")
        pg.wait_for_timeout(200)
        check(f"qp {tag}: busca filtra a lista", 1 <= pg.locator(".qp-row").count() < len(names), f"{pg.locator('.qp-row').count()}")
        shot(pg, f"qp-busca-{tag}")
        pg.locator(".qp-row").first.click()
        pg.wait_for_timeout(300)
        # acoes: inserir / enviar / enfileirar
        CALLS.clear()
        pg.locator(".qp-chip", has_text=CARDS[2]["name"]).click()
        pg.wait_for_timeout(300)
        check(f"qp {tag}: acao 'inserir na caixa'", pg.input_value("#entry") == CARDS[2]["text"] and not CALLS, pg.input_value("#entry")[:40])
        pg.fill("#entry", "")
        pg.locator(".qp-chip", has_text=CARDS[0]["name"]).click()
        pg.wait_for_timeout(300)
        check(f"qp {tag}: acao 'enviar direto'", any(c[0] == "send" and c[1]["text"] == CARDS[0]["text"] for c in CALLS), str(CALLS))
        pg.locator(".qp-chip", has_text=CARDS[4]["name"]).click()
        pg.wait_for_timeout(300)
        check(f"qp {tag}: acao 'enfileirar'", any(c[0] == "queue" and c[1]["text"] == CARDS[4]["text"] for c in CALLS), str(CALLS))
        ctx.close()

    # ── 5. editar mensagem enviada ──
    for (w, h, mob, theme) in COMBOS:
        tag = f"{w}-{theme}"
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        pg.wait_for_selector("#entry", timeout=8000)
        if not AFTER:
            pg.locator("[title='Editar e reenviar']").last.dispatch_event("click")
            pg.wait_for_timeout(400)
            shot(pg, f"editar-antigo-copia-para-caixa-{tag}")
            ctx.close()
            continue
        btn = pg.locator("[data-testid=edit-btn]").nth(1)
        btn.scroll_into_view_if_needed()
        btn.dispatch_event("click")
        pg.wait_for_selector("[data-testid=edit-textarea]", timeout=3000)
        pg.wait_for_timeout(300)
        shot(pg, f"editar-editor-no-lugar-{tag}")
        check(f"editar {tag}: vira editor no proprio lugar (Cancelar/Enviar)", pg.locator("[data-testid=edit-cancel]").count() == 1 and pg.locator("[data-testid=edit-send]").count() == 1)
        check(f"editar {tag}: aviso de arquivos alterados no disco", "não voltam ao estado anterior" in pg.inner_text("[data-testid=edit-warn]"))
        check(f"editar {tag}: NAO copiou o texto para a caixa de baixo", pg.input_value("#entry") == "")
        pg.click("[data-testid=edit-cancel]")
        pg.wait_for_timeout(200)
        check(f"editar {tag}: cancelar fecha o editor", pg.locator("[data-testid=edit-textarea]").count() == 0)
        btn.dispatch_event("click")
        pg.wait_for_selector("[data-testid=edit-textarea]")
        pg.fill("[data-testid=edit-textarea]", "Agora adicione testes de integração para ele, usando pytest-asyncio")
        pg.click("[data-testid=edit-send]")
        pg.wait_for_selector("[data-testid=edit-nav]", timeout=15000)
        pg.wait_for_timeout(500)
        ed = [c for c in CALLS if c[0] == "edit"]
        check(f"editar {tag}: envia a edicao (key, id, texto)", ed and ed[0][1]["id"] == "u2" and ed[0][1]["key"] == "k1" and "pytest-asyncio" in ed[0][1]["text"], str(ed))
        check(f"editar {tag}: navegacao de versoes 2/2", pg.inner_text("[data-testid=edit-nav-label]").strip() == "2/2")
        check(f"editar {tag}: respostas do ramo antigo somem", "3 testes" not in pg.inner_text("body") and "2 testes de integração" in pg.inner_text("body"))
        shot(pg, f"editar-versao-2de2-{tag}")
        CALLS.clear()
        pg.locator("[data-testid=edit-nav] button").first.click()
        pg.wait_for_function("document.querySelector('[data-testid=edit-nav-label]')?.textContent.trim() === '1/2'", timeout=15000)
        sw = [c for c in CALLS if c[0] == "switch"]
        check(f"editar {tag}: '<' volta para a versao 1/2", sw and sw[0][1]["version"] == 0 and sw[0][1]["gid"] == "u2")
        check(f"editar {tag}: versao anterior reaparece", "3 testes" in pg.inner_text("body") and "2 testes de integração" not in pg.inner_text("body"))
        shot(pg, f"editar-versao-1de2-{tag}")
        ctx.close()

    # editar com a aba trabalhando: bloqueado
    for (w, h, mob, theme) in ((390, 844, True, "dark"), (1280, 800, False, "light")):
        tag = f"{w}-{theme}"
        busy_tabs = [dict(t) for t in TABS]
        busy_tabs[0] = dict(busy_tabs[0], busy=True)
        ev = [dict(HELLO, tabs=busy_tabs), EVENTS[1], dict(load("k1", CONV, []), busy=True)] + EVENTS[3:]
        ctx, pg, errs = new_page(b, w, h, mob, theme, events=ev)
        if not AFTER:
            ctx.close()
            continue
        pg.wait_for_selector("#entry")
        pg.locator("[data-testid=edit-btn]").nth(1).dispatch_event("click")
        pg.wait_for_timeout(500)
        check(f"editar {tag}: bloqueia enquanto o Claude trabalha", pg.locator("[data-testid=edit-textarea]").count() == 0)
        shot(pg, f"editar-bloqueado-{tag}")
        ctx.close()

    # ── 6. agrupar abas por projeto ──
    for (w, h, mob, theme) in COMBOS:
        tag = f"{w}-{theme}"
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        if mob:
            open_sidebar_mobile(pg)
        shot(pg, f"agrupar-desligado-sidebar-{tag}")
        if not AFTER:
            ctx.close()
            continue
        check(f"agrupar {tag}: desligado por padrao (sem secao de projeto)", pg.locator("[data-testid=sidebar]:visible [data-testid=pg-section]").count() == 0)
        if mob:
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
        goto_settings(pg, mob, "abas")
        shot(pg, f"agrupar-config-abas-{tag}")
        pg.locator("[data-testid=group-by-project]").click()
        pg.wait_for_timeout(400)
        if mob:
            pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
            pg.wait_for_timeout(300)
            pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
            pg.wait_for_timeout(300)
            open_sidebar_mobile(pg)
        else:
            pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
            pg.wait_for_timeout(400)
        SB = "[data-testid=sidebar]:visible "
        secs = pg.locator(SB + "[data-testid=pg-section]")
        shot(pg, f"agrupar-ligado-sidebar-{tag}")
        heads = [x.replace("\n", " ") for x in pg.locator(SB + "[data-testid=pg-head]").all_inner_texts()]
        check(f"agrupar {tag}: uma secao por projeto, com nome de exibicao (P34)", secs.count() == 2 and any(h.startswith("Alfa") for h in heads) and any("Projeto Beta" in h for h in heads), str(heads))
        alfa = secs.filter(has_text="Alfa").first
        check(f"agrupar {tag}: contagem (3 abas em Alfa)", alfa.locator("[data-testid=pg-count]").inner_text().strip() == "3")
        check(f"agrupar {tag}: indicador de trabalhando e custo somado", alfa.locator("[data-testid=pg-working]").count() == 1 and "$2.1000" in alfa.locator("[data-testid=pg-cost]").inner_text(), alfa.inner_text()[:80].replace("\n", " "))
        check(f"agrupar {tag}: aba do grupo manual fica no grupo manual (nao entra em projeto)",
              pg.locator(SB + "[data-testid=pg-section]", has_text="gama").count() == 0)
        # recolher e lembrar por aparelho
        alfa.locator("[data-testid=pg-head]").click()
        pg.wait_for_timeout(300)
        shot(pg, f"agrupar-recolhido-{tag}")
        n_rows = alfa.locator("[data-tab-key], .tab-row, [data-testid=tab-row]").count()
        pg.reload()
        pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
        pg.wait_for_timeout(1500)
        if mob:
            open_sidebar_mobile(pg)
        exp = pg.locator("[data-testid=sidebar]:visible [data-testid=pg-section]", has_text="Alfa").first.locator("[data-testid=pg-head]").get_attribute("aria-expanded")
        check(f"agrupar {tag}: recolhido lembrado por aparelho apos recarregar", exp == "false", str(exp))
        # atalho no menu (lista) liga/desliga
        if mob:
            pg.keyboard.press("Escape")
            pg.wait_for_timeout(300)
            open_sidebar_mobile(pg)
        click_text(pg, r"^\s*menu\s*$|menu global") if not mob else click_text(pg, r"^\s*menu\s*$|menu global")
        pg.wait_for_timeout(500)
        shot(pg, f"agrupar-menu-atalho-{tag}")
        item = pg.locator("[data-testid=menu-group-by-project]")
        check(f"agrupar {tag}: atalho no menu da sidebar", item.count() == 1 and "ligado" in item.inner_text())
        item.click()
        pg.wait_for_timeout(500)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)
        if mob:
            open_sidebar_mobile(pg)
        check(f"agrupar {tag}: atalho desliga o agrupamento", pg.locator("[data-testid=sidebar]:visible [data-testid=pg-section]").count() == 0)
        # religa e confere a Visao Geral
        click_text(pg, r"^\s*menu\s*$|menu global")
        pg.wait_for_timeout(400)
        pg.locator("[data-testid=menu-group-by-project]").click()
        pg.wait_for_timeout(300)
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(300)
        if mob:
            pg.keyboard.press("Escape")
            open_sidebar_mobile(pg)
            click_text(pg, r"^\s*abas\s*$|todas as abas")
        else:
            for _ in range(8):
                pg.locator("button[title='Todas as abas']").first.dispatch_event("click")
                pg.wait_for_timeout(300)
                if screen(pg) == "overview-scr":
                    break
        pg.wait_for_timeout(500)
        shot(pg, f"agrupar-visao-geral-{tag}")
        check(f"agrupar {tag}: Visao Geral segue a mesma opcao", screen(pg) == "overview-scr" and pg.locator("#overview-scr [data-testid=pg-section]").count() == 2, f"{screen(pg)} {pg.locator('#overview-scr [data-testid=pg-section]').count()}")
        ctx.close()


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        main(b)
    finally:
        b.close()
        vite.terminate()
        subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if AFTER:
    print(f"\n{'FALHAS: ' + str(len(fails)) if fails else 'TUDO OK'}")
    for f in fails:
        print(" -", f)
    sys.exit(1 if fails else 0)
