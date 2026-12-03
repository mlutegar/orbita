"""P59 - operacoes e tarefas em segundo plano recolhidas numa linha por grupo no chat.

  python e2e/p59/check.py --out <pasta> [--phase before|after] [--root <frontend>] [--port 5255]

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
ap.add_argument("--port", type=int, default=5259)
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


HEREDOC = "cat > /tmp/relatorio.py <<'EOF'" + chr(10) + chr(10).join(f"print('linha {i} do relatorio com texto longo para forcar rolagem horizontal e vertical')" for i in range(40)) + chr(10) + "EOF" + chr(10) + "python /tmp/relatorio.py"
LONGCMD = HEREDOC
def Tl(i, name, summary, seq, **kw):
    return dict({"type": "tool", "id": i, "seq": seq, "name": name, "summary": summary, "ts": 1764600000 + seq}, **kw)
def Ro(i, text, seq, **kw):
    return dict({"type": "result_out", "id": i, "seq": seq, "text": text, "ts": 1764600000 + seq}, **kw)
def Sy(i, text, seq):
    return {"type": "sys", "id": i, "seq": seq, "text": text, "ts": 1764600000 + seq}
CONV = [U("u1", "Rode o build e os testes", 1),
        Tl("t1", "Bash", LONGCMD, 2), Ro("r1", "relatorio gerado" + chr(10) + "ok", 3),
        Tl("t2", "Read", "file_path: C:/proj/alfa/README.md", 4), Ro("r2", "# Alfa", 5),
        Tl("t3", "Edit", "C:/proj/alfa/src/a.js", 6, file_path="C:/proj/alfa/src/a.js", diff=["@@ -1 +1 @@", "-const a = 1", "+const a = 2"]),
        Sy("s1", "⏳ Tarefa em segundo plano iniciada: npm run build", 7),
        Sy("s2", "⏳ Tarefa em segundo plano iniciada: servidor de desenvolvimento (vite)", 8),
        Sy("s3", "✅ Tarefa em segundo plano concluída: npm run build (código 0)", 9),
        As("a1", "Feito: o build passou e o servidor ja esta rodando." + chr(10) + chr(10) + MD, 10),
        U("u2", "Agora rode os testes", 11),
        Tl("t4", "Bash", "pytest -q", 12), Ro("r4", "FAILED test_x.py::test_a - assert 1 == 2", 13, is_error=True),
        Sy("s4", "⏳ Tarefa em segundo plano iniciada: pytest -q", 14),
        Sy("s5", "❌ Tarefa em segundo plano falhou: pytest -q (código 2)", 15),
        As("a2", "Um teste falhou: `test_a`.", 16)]
BGTASKS = {"type": "bg_tasks", "key": "k1", "waiting": None, "tasks": [
    {"id": "b1", "kind": "local_bash", "description": "npm run build", "command": "npm run build", "status": "completed", "started": 1764600007, "ended": 1764600009, "exit_code": 0},
    {"id": "b2", "kind": "local_bash", "description": "servidor de desenvolvimento (vite)", "command": "npx vite --port 5173", "status": "running", "started": time.time() - 42, "ended": None, "exit_code": None},
    {"id": "b3", "kind": "local_bash", "description": "pytest -q", "command": "pytest -q", "status": "failed", "started": 1764600014, "ended": 1764600015, "exit_code": 2}]}
OLD_HISTORY = [U("u1", "Suba o servidor", 1), Sy("s1", "⏳ Tarefa em segundo plano iniciada: npm run build", 2),
               Sy("s2", "✅ Tarefa em segundo plano concluída: npm run build (código 0)", 3),
               Sy("s3", "⏳ Tarefa em segundo plano iniciada: servidor antigo", 4), Sy("s4", "⚠️ Sessão caiu — reconectando...", 5),
               As("a1", "Pronto.", 6)]
CALLS = []
NOW = time.time()
SESSIONS = [
    {"key": "c:/proj/alfa::s1", "msg_count": 6, "first_msg": "Crie um endpoint /saude que devolve ok", "last_active": NOW - 600, "is_open": False},
    {"key": "c:/proj/alfa::s2", "msg_count": 3, "first_msg": "Refatore o modulo de login para usar cookies HttpOnly", "last_active": NOW - 86400 - 3600, "is_open": False},
    {"key": "c:/proj/alfa::s3", "msg_count": 9, "first_msg": "Por que o build do vite falha no CI?", "last_active": NOW - 5 * 86400, "is_open": False},
    {"key": "c:/proj/alfa::s4", "msg_count": 2, "first_msg": "quarta sessao (nao deve aparecer)", "last_active": NOW - 40 * 86400, "is_open": False},
    {"key": "c:/proj/alfa::open", "msg_count": 2, "first_msg": "sessao ja aberta (nao aparece)", "last_active": NOW, "is_open": True},
]
EVENTS = [HELLO, {"type": "usage", "session_usd": 2.6, "total_usd": 2.6, "by_project": {}, "by_day": {}, "tab_usd": HELLO["tab_usd"]}, load("k1", CONV, []), BGTASKS] + [load(k, [As("x" + k, MD, 1)]) for k in ("k2", "k3", "k4", "k5")]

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
            return J({"tasks": BGTASKS["tasks"], "waiting": None})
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
    return [dict(HELLO, tabs=tabs)] + [dict(t, type="load") for t in tabs] + (extra or [])


def box(pg, sel):
    return pg.evaluate("(s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.right, r.width]; }", sel)


def overflow_x(pg):
    return pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1 || document.body.scrollWidth > window.innerWidth + 1")


def set_mode(pg, mobile, value):
    """Configuracoes > Aparencia > Detalhes das operacoes no chat."""
    if mobile:
        pg.mouse.click(22, 30)
        pg.wait_for_timeout(500)
        pg.locator("span:text-is('Settings'):visible").first.click()
    else:
        pg.locator("[title^=Configurações]").first.click()
    pg.wait_for_timeout(500)
    pg.locator("[data-testid=settings-nav-aparencia]").click()
    pg.wait_for_timeout(400)
    sel = pg.locator("[data-testid=ops-detail]")
    if value is None:
        return sel
    sel.select_option(value)
    pg.wait_for_timeout(200)
    return sel


def back_to_chat(pg, mobile):
    pg.locator("[data-testid=settings-back]").click()
    pg.wait_for_timeout(300)
    if pg.locator("#chat.on").count() == 0:
        pg.locator("[data-testid=settings-back]").click()
        pg.wait_for_timeout(300)


def shot_log(pg, name):
    shot(pg, name)


def run(b):
    for mobile, w, h, tag in ((True, 390, 844, "390"), (False, 1280, 800, "1280")):
        for theme in ("dark", "light"):
            sfx = f"{tag}-{theme}"
            ctx, pg, errs = new_page(b, w, h, mobile, theme)
            pg.wait_for_selector(".msg.claude, .msg-claude-body", timeout=15000)
            pg.evaluate("document.querySelector('#log').scrollTop = 0")
            pg.wait_for_timeout(300)
            shot(pg, f"01-conversa-{sfx}")
            if AFTER:
                g = pg.locator("[data-testid=ops-group]")
                check(f"uma linha por grupo: 2 grupos ({sfx})", g.count() == 2, g.count())
                check(f"nenhum bloco de comando solto ({sfx})", pg.locator(".msg.tool").count() == 0 and pg.locator(".msg.out").count() == 0)
                check(f"nenhuma linha 'Tarefa em segundo plano' solta ({sfx})", pg.locator(".msg.sys", has_text="Tarefa em segundo plano").count() == 0)
                check(f"recolhido por padrao ({sfx})", pg.locator("[data-testid=ops-body]").count() == 0)
                t0 = g.nth(0).inner_text().strip()
                t1 = g.nth(1).inner_text().strip()
                check(f"rotulo do grupo 1 ({sfx})", t0 == "3 operações · Bash, Read, Edit · 2 tarefas em segundo plano (1 rodando)", t0)
                check(f"rotulo do grupo 2, erro sinalizado ({sfx})", t1 == "1 operação · Bash · 1 tarefa em segundo plano · 2 falhou", t1)
                check(f"grupo 2 mostra alerta e nao abriu sozinho ({sfx})",
                      g.nth(1).get_attribute("data-failed") == "2" and g.nth(1).locator(".ic-warn, svg.lucide-triangle-alert").count() >= 1 and g.nth(1).locator("[data-testid=ops-body]").count() == 0)
                check(f"grupo 1 tem spinner (1 rodando) ({sfx})", g.nth(0).locator(".bg-process-spinner").count() == 1)
                gb, ab = box(pg, "[data-testid=ops-group]"), box(pg, ".msg-claude-body")
                check(f"alinhado a esquerda como o chat ({sfx})", gb and ab and gb[0] <= ab[0] + 30 and gb[2] < (w - 20), (gb, ab))
                check(f"sem rolagem horizontal ({sfx})", not overflow_x(pg))
                # expande o grupo 1
                g.nth(0).locator("[data-testid=ops-toggle]").click()
                pg.wait_for_timeout(250)
                ents = g.nth(0).locator("[data-testid=ops-entry]")
                check(f"grupo 1 lista 5 itens: 3 ferramentas + 2 tarefas ({sfx})", ents.count() == 5, ents.count())
                bgs = g.nth(0).locator("[data-testid=ops-entry][data-kind=bg]")
                check(f"inicio e fim viram UMA linha (2 tarefas, nao 3) ({sfx})", bgs.count() == 2, bgs.count())
                st = [bgs.nth(i).get_attribute("data-status") for i in range(bgs.count())]
                check(f"estados: concluida e rodando ({sfx})", st == ["completed", "running"], st)
                check(f"rodando tem spinner e tempo ({sfx})", bgs.nth(1).locator("[data-testid=op-spinner]").count() == 1 and re.search(r"rodando · \d+(s|min)", bgs.nth(1).inner_text()), bgs.nth(1).inner_text())
                check(f"concluida tem check e tempo ({sfx})", "concluída · 2s" in bgs.nth(0).inner_text(), bgs.nth(0).inner_text())
                # resumo do comando longo (heredoc) e comando completo ao expandir
                first = ents.nth(0)
                txt = first.locator(".ops-entry-text").inner_text()
                check(f"comando resumido: 1 linha, ate 80 ({sfx})", "\n" not in txt and len(txt) <= 80 and "relatorio.py" in txt, txt)
                check(f"comando completo so ao expandir ({sfx})", "linha 39" not in first.inner_text() or first.locator(".ops-code").count() == 0)
                first.locator(".ops-entry-head").click()
                pg.wait_for_timeout(250)
                pre = first.locator(".ops-code pre").first
                full = pre.inner_text()
                check(f"comando completo no bloco de codigo ({sfx})", "linha 39" in full and "EOF" in full and "python /tmp/relatorio.py" in full)
                check(f"bloco rolavel ({sfx})", pg.evaluate("(e) => e.scrollHeight > e.clientHeight && getComputedStyle(e).overflowY !== 'visible'", pre.element_handle()))
                check(f"botao copiar ({sfx})", first.locator(".ops-copy").count() >= 1)
                check(f"saida aparece no detalhe ({sfx})", "relatorio gerado" in first.inner_text())
                shot(pg, f"02-grupo-expandido-{sfx}")
                # diff do Edit
                ents.nth(2).locator(".ops-entry-head").click()
                pg.wait_for_timeout(200)
                check(f"detalhe do Edit mostra o diff ({sfx})", "+const a = 2" in ents.nth(2).inner_text())
                # estado lembrado ao sair e voltar (remonta o chat)
                set_mode(pg, mobile, None)
                back_to_chat(pg, mobile)
                pg.wait_for_selector("[data-testid=ops-group]", timeout=5000)
                check(f"expandido lembrado apos sair e voltar ({sfx})", pg.locator("[data-testid=ops-group]").nth(0).locator("[data-testid=ops-body]").count() == 1)
                check(f"grupo nao tocado continua recolhido ({sfx})", pg.locator("[data-testid=ops-group]").nth(1).locator("[data-testid=ops-body]").count() == 0)
                check(f"sem erros JS ({sfx})", not errs, errs)
            ctx.close()

            # configuracao: as 3 opcoes
            ctx, pg, errs = new_page(b, w, h, mobile, theme)
            if AFTER:
                sel = set_mode(pg, mobile, None)
                shot(pg, f"03-config-aparencia-{sfx}")
                opts = pg.evaluate("[...document.querySelectorAll('[data-testid=ops-detail] option')].map(o => o.textContent + '=' + o.value)")
                check(f"3 opcoes na configuracao ({sfx})", opts == ["Recolhido=collapsed", "Expandido=expanded", "Oculto=hidden"], opts)
                check(f"padrao Recolhido ({sfx})", sel.input_value() == "collapsed")
                # Expandido
                sel.select_option("expanded")
                back_to_chat(pg, mobile)
                pg.wait_for_selector("[data-testid=ops-group]", timeout=5000)
                g = pg.locator("[data-testid=ops-group]")
                check(f"Expandido: grupos e itens abertos ({sfx})", g.count() == 2 and g.nth(0).locator("[data-testid=ops-body]").count() == 1 and g.nth(0).locator(".ops-code").count() >= 1)
                pg.evaluate("document.querySelector('#log').scrollTop = 0")
                shot(pg, f"04-modo-expandido-{sfx}")
                # Oculto
                set_mode(pg, mobile, "hidden")
                back_to_chat(pg, mobile)
                pg.wait_for_timeout(300)
                check(f"Oculto: nada de operacoes no chat ({sfx})", pg.locator("[data-testid=ops-group]").count() == 0 and pg.locator(".msg.tool").count() == 0 and pg.locator(".msg.sys", has_text="Tarefa em segundo plano").count() == 0)
                check(f"Oculto: respostas do Claude continuam ({sfx})", pg.locator(".msg-claude-body").count() >= 2)
                shot(pg, f"05-modo-oculto-{sfx}")
                set_mode(pg, mobile, "collapsed")
                back_to_chat(pg, mobile)
                check(f"voltar a Recolhido ({sfx})", pg.locator("[data-testid=ops-group]").count() == 2)
                check(f"sem erros JS config ({sfx})", not errs, errs)
            else:
                pg.evaluate("document.querySelector('#log').scrollTop = 0")
                shot(pg, f"04-conversa-rolada-{sfx}")
            ctx.close()

            # historico antigo (so texto, sem ids de tarefa)
            ctx, pg, errs = new_page(b, w, h, mobile, theme, events=mk([dict(TABS[0], items=OLD_HISTORY)]))
            pg.wait_for_timeout(500)
            shot(pg, f"06-historico-antigo-{sfx}")
            if AFTER:
                g = pg.locator("[data-testid=ops-group]")
                check(f"historico antigo: 1 linha para as tarefas ({sfx})", g.count() == 1, g.count())
                check(f"historico antigo: rotulo ({sfx})", g.nth(0).inner_text().strip() == "2 tarefas em segundo plano", g.nth(0).inner_text())
                g.nth(0).locator("[data-testid=ops-toggle]").click()
                pg.wait_for_timeout(200)
                sts = [e.get_attribute("data-status") for e in g.nth(0).locator("[data-testid=ops-entry]").all()]
                check(f"historico antigo: concluida + sem resultado (sem spinner eterno) ({sfx})", sts == ["completed", "lost"] and pg.locator("[data-testid=op-spinner]").count() == 0, sts)
                check(f"historico antigo: aviso de sessao continua ({sfx})", pg.locator(".msg.sys", has_text="Sessão caiu").count() == 1)
                check(f"sem erros JS historico ({sfx})", not errs, errs)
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
