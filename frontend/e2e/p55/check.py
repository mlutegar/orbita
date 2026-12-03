"""P55 - sem "Modo Normal / Linha de Producao" / "Claude Chat"; estado vazio da aba nova.

  python e2e/p44/check.py --out <pasta> [--phase before|after] [--root <frontend>] [--port 5255]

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
ap.add_argument("--port", type=int, default=5255)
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
NOW = time.time()
SESSIONS = [
    {"key": "c:/proj/alfa::s1", "msg_count": 6, "first_msg": "Crie um endpoint /saude que devolve ok", "last_active": NOW - 600, "is_open": False},
    {"key": "c:/proj/alfa::s2", "msg_count": 3, "first_msg": "Refatore o modulo de login para usar cookies HttpOnly", "last_active": NOW - 86400 - 3600, "is_open": False},
    {"key": "c:/proj/alfa::s3", "msg_count": 9, "first_msg": "Por que o build do vite falha no CI?", "last_active": NOW - 5 * 86400, "is_open": False},
    {"key": "c:/proj/alfa::s4", "msg_count": 2, "first_msg": "quarta sessao (nao deve aparecer)", "last_active": NOW - 40 * 86400, "is_open": False},
    {"key": "c:/proj/alfa::open", "msg_count": 2, "first_msg": "sessao ja aberta (nao aparece)", "last_active": NOW, "is_open": True},
]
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
        if path == "/api/sessions":
            return J({"sessions": SESSIONS})
        if path == "/api/sessions/open":
            CALLS.append(("open", json.loads(body)))
            return J({"ok": True})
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


def mk(tabs, extra=None):
    h = dict(HELLO, tabs=tabs)
    ev = [h] + [dict(t, type="load") for t in tabs]
    return ev


EMPTY_TAB = tab("k1", "alfa", "C:/proj/alfa", project_name="Alfa", folder_name="alfa")
PIPE_TAB = dict(tab("k1", "alfa", "C:/proj/alfa", project_name="Alfa", folder_name="alfa"),
                items=[As("a1", "Plano pronto.", 1)],
                pipeline={"active": True, "stage": "implementando", "suggestions": [], "awaitingAdvance": False,
                          "kickoffDone": True, "startedAt": 1764600000000, "task": "tarefa antiga"})
BAD = ["Linha de Produção", "Linha de Producao", "Claude Chat", "Modo Normal", "linha de produção", "Escolha como deseja trabalhar"]


def body_text(pg):
    return pg.evaluate("document.body.innerText")


def no_bad(pg, name):
    t = body_text(pg)
    found = [b for b in BAD if b in t]
    check(f"sem textos antigos: {name}", not found, found)


def run(b):
    for mobile, w, h, tag in ((True, 390, 844, "390"), (False, 1280, 800, "1280")):
        for theme in ("dark", "light"):
            sfx = f"{tag}-{theme}"
            # 1) sem abas: abre direto no seletor de projetos (nada de tela de escolha de modo)
            ctx, pg, errs = new_page(b, w, h, mobile, theme, events=mk([]))
            shot(pg, f"01-sem-abas-{sfx}")
            check(f"sem abas abre o seletor de projetos ({sfx})", pg.locator("#picker.on").count() == 1 and pg.locator("#home").count() == 0)
            no_bad(pg, f"sem abas {sfx}")
            check(f"sem erros JS ({sfx} sem abas)", not errs, errs)
            ctx.close()

            # 2) aba nova vazia: chat direto + estado vazio
            ctx, pg, errs = new_page(b, w, h, mobile, theme, events=mk([EMPTY_TAB]))
            pg.wait_for_timeout(800)
            shot(pg, f"02-aba-nova-{sfx}")
            if AFTER:
                check(f"aba nova vai direto para o chat ({sfx})", pg.locator("#chat.on").count() == 1)
                check(f"estado vazio presente ({sfx})", pg.locator("[data-testid=empty-chat]").count() == 1)
                check(f"nome do projeto (nome de exibicao) ({sfx})", pg.locator("[data-testid=empty-project]").inner_text().strip() == "Alfa")
                check(f"caminho em cinza ({sfx})", "C:/proj/alfa" in pg.locator(".empty-chat-path").inner_text())
                check(f"icone do Orbita ({sfx})", pg.locator("[data-testid=empty-chat] [data-testid=orbita-icon]").count() == 1)
                check(f"modelo atual ({sfx})", "Sonnet 5.5" in pg.locator("[data-testid=empty-model]").inner_text(), pg.locator("[data-testid=empty-model]").inner_text())
                n_cards = pg.locator(".empty-chat-card").count()
                check(f"ate 4 quick prompts ({sfx})", 1 <= n_cards <= 4, n_cards)
                rows = pg.locator(".empty-chat-session")
                check(f"3 sessoes recentes, sem a aberta ({sfx})", rows.count() == 3, rows.count())
                check(f"ordem por data ({sfx})", "endpoint /saude" in rows.nth(0).inner_text() and "vite" in rows.nth(2).inner_text())
                check(f"sem 4a sessao ({sfx})", "quarta" not in pg.locator("[data-testid=empty-sessions]").inner_text())
                focused = pg.evaluate("document.activeElement && document.activeElement.tagName")
                if mobile:
                    check(f"celular: teclado nao abre sozinho ({sfx})", focused != "TEXTAREA", focused)
                else:
                    check(f"PC: caixa de texto ja focada ({sfx})", focused == "TEXTAREA", focused)
                no_bad(pg, f"aba nova {sfx}")
                check(f"sem erros JS ({sfx} aba nova)", not errs, errs)
                no_overflow = pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
                check(f"sem rolagem horizontal ({sfx})", no_overflow)
                if sfx == "390-dark":
                    # acoes dos cards
                    CALLS.clear()
                    cards = pg.locator(".empty-chat-card")
                    names = [cards.nth(i).locator(".empty-chat-card-name").inner_text() for i in range(cards.count())]
                    cards.nth(1).click()  # tem action=insert desabilitado? usa os dados reais abaixo
                    pg.wait_for_timeout(300)
                    # resume de sessao
                    pg.locator(".empty-chat-session").nth(0).click()
                    pg.wait_for_timeout(500)
                    check("sessao recente abre o resume (POST /api/sessions/open)", any(c[0] == "open" and c[1]["key"] == "c:/proj/alfa::s1" for c in CALLS), CALLS)
                    shot(pg, "03-resume-390-dark")
                    # ver todas
                    pg.goto(BASE); pg.wait_for_selector(".scr.on", state="attached", timeout=30000); pg.wait_for_timeout(1200)
                    pg.locator(".empty-chat-all").click(); pg.wait_for_timeout(500)
                    check("ver todas abre o historico de sessoes", pg.locator("#session_history.on").count() == 1)
            ctx.close()

    # 3) cards: acao insert / send
    ctx, pg, errs = new_page(b, 1280, 800, False, "dark", events=mk([EMPTY_TAB]))
    if AFTER:
        CALLS.clear()
        cards = pg.locator(".empty-chat-card")
        k = cards.count()
        by_name = {cards.nth(i).locator(".empty-chat-card-name").inner_text(): i for i in range(k)}
        shot(pg, "04-cards-1280-dark")
        for c in STATE["cards"]:
            if c.get("enabled", True) and c["name"] in by_name and c["action"] == "send" and c.get("devices", "both") != "mobile" and c.get("scope", "all") == "all":
                cards.nth(by_name[c["name"]]).click(); pg.wait_for_timeout(300)
                check("card com acao enviar chama /api/send", any(x[0] == "send" for x in CALLS), CALLS)
                break
        else:
            check("existe card de envio", False)
    ctx.close()

    # 4) aba antiga em pipeline abre normal no chat
    for mobile, w, h, tag in ((True, 390, 844, "390"), (False, 1280, 800, "1280")):
        ctx, pg, errs = new_page(b, w, h, mobile, "dark", events=mk([PIPE_TAB]))
        pg.wait_for_timeout(600)
        shot(pg, f"05-aba-pipeline-{tag}")
        if AFTER:
            check(f"aba antiga em pipeline abre no chat ({tag})", pg.locator("#chat.on").count() == 1)
            t = body_text(pg)
            check(f"sem barra/etapas de pipeline ({tag})", "Pipeline" not in t and "pipeline" not in t.lower().replace("pipeline-", ""), [x for x in ("Pipeline",) if x in t])
            no_bad(pg, f"aba pipeline {tag}")
            check(f"conversa renderizada ({tag})", "Plano pronto" in t)
            check(f"sem erros JS ({tag} pipeline)", not errs, errs)
            inp = pg.locator("#chat textarea").first
            check(f"caixa de texto normal ({tag})", "Descreva o que" not in (inp.get_attribute("placeholder") or ""))
        ctx.close()

    # 5) menus/sidebar/atalhos/nova aba: nenhum texto antigo
    ctx, pg, errs = new_page(b, 1280, 800, False, "dark", events=mk([EMPTY_TAB]))
    shot(pg, "06-desktop-sidebar-1280")
    no_bad(pg, "sidebar 1280")
    if AFTER:
        check("sem botao Producao na sidebar", "Produção" not in body_text(pg))
        plus = pg.locator("button[title='Nova aba']").first
        if plus.count():
            plus.click(); pg.wait_for_timeout(500)
            check("Nova aba vai direto para o seletor de projetos (sem escolha de modo)", pg.locator("#picker.on").count() == 1)
            no_bad(pg, "apos nova aba")
        for key in ("settings", "overview", "tab_history", "session_history", "prompt_history"):
            pg.evaluate("1")
        # menu de contexto de projeto
        pg.wait_for_timeout(300)
        shot(pg, "07-nova-aba-1280")
    ctx.close()

    ctx, pg, errs = new_page(b, 390, 844, True, "dark", events=mk([EMPTY_TAB]))
    if AFTER:
        btn = pg.locator("button[title^='Abrir barra lateral']").first
        if btn.count():
            btn.click(); pg.wait_for_timeout(500)
        check("sidebar no celular sem Producao", "Produção" not in body_text(pg))
        shot(pg, "08-menu-390")
        no_bad(pg, "menu 390")
    ctx.close()


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        run(b)
    finally:
        b.close()
        vite.terminate()
        subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if AFTER:
    print("\nFALHAS:" if fails else "\nTudo OK", fails or "")
    sys.exit(1 if fails else 0)
