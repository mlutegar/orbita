"""P40 - painel de segundo plano compacto, aviso (toast) de tarefa concluída, copiar com o painel aberto,
Configurações em seções, Conta/Dispositivos/Usuários e Visão Geral. App REAL (Vite) com backend simulado.

  python e2e/p40/check.py --out <pasta de prints> [--phase after|before] [--root <pasta frontend>] [--port 5199]

`--phase before` só tira os prints (rode contra o código antigo, com --root apontando para ele);
`--phase after` também confere tudo (390 px e 1280 px, escuro e claro).
"""
import argparse, json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--phase", default="after")
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5199)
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


def shot(pg, name):
    pg.screenshot(path=os.path.join(A.out, f"{A.phase}-{name}.png"))


PROJECTS = {"folders": [], "quick": [], "default_parent": "C:/proj", "scan_roots": ["C:/proj"],
            "roots_setup": {"needed": False, "suggestions": []}}
MODELS = {"claude": {"models": [
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "description": "x", "input_mtok": 2.0, "output_mtok": 10.0, "context": "1M"}]}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True,
       "idle_suspend_minutes": 30, "project_folders": "", "quick_prompts": "", "max_attachment_mb": 50}
ME = {"db_enabled": True, "id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True}
DEVICES = {"devices": [
    {"id": "d1", "name": "iPhone do Michel", "current": True, "paired_at": "2026-11-20T10:00:00", "last_seen_at": "2026-12-01T17:00:00"},
    {"id": "d2", "name": "iPad", "current": False, "paired_at": "2026-11-10T10:00:00", "last_seen_at": "2026-11-28T09:00:00"}]}
USERS = {"users": [
    {"id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True, "last_login_at": "2026-12-01T17:00:00", "active_sessions": 2},
    {"id": 2, "email": "ana@exemplo.com", "name": "Ana", "is_admin": False, "last_login_at": None, "active_sessions": 0}]}
STATE = {"admin": True}


def tab(key, name, path=None):
    return {"key": key, "path": path or "C:/proj/" + name, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
            "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude"}


TABS = [tab("k1", "alfa"), tab("k2", "beta-com-nome-bem-comprido-demais", "C:/proj/Projeto Beta"), tab("k3", "curto"), tab("k4", "quarta"), tab("k5", "quinta")]
TABS[1]["busy"] = True
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {"k1": 1.23, "k2": 0.5}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"},
         "contexts": {}, "session_contexts": {}, "closed_tabs": []}

HEREDOC = ("cd /tmp && cat > check_dns.py <<'EOF'\nimport socket\nfor h in ['a.exemplo.com','b.exemplo.com']:\n"
           "    print(h, socket.gethostbyname(h))\nEOF\npython check_dns.py")
MD = ("**Pronto!** Atualizei o `README.md` e rodei os testes.\n\n## Resumo\n- item **um** com `código`\n- item *dois*\n"
      "Veja [a documentação](http://x.y) para mais detalhes sobre o que mudou nesta versão do projeto.")


def load(key, items):
    t = dict(next(x for x in TABS if x["key"] == key))
    t.update({"type": "load", "items": items})
    return t


def bgt(tid, cmd, desc=None, status="running", code=None, secs=125):
    return {"id": tid, "kind": "local_bash", "description": desc or cmd, "command": cmd, "status": status,
            "started": time.time() - secs, "ended": None if status == "running" else time.time(),
            "exit_code": code, "tokens": None, "summary": "", "has_output": False}


RUNNING_K1 = [
    bgt("a1", HEREDOC, "Check public DNS for the new subdomain"),
    bgt("a2", "npm run build -- --mode production --verbose --no-cache"),
    bgt("a3", "pytest -q tests/test_api.py"),
    bgt("a4", "docker compose up --build web worker"),
    bgt("a5", "rsync -av ./dist/ user@host:/var/www/site/"),
]
DONE_K1 = [dict(t, status="completed", exit_code=0, ended=time.time()) for t in RUNNING_K1]
DONE_K1[2]["status"] = "failed"; DONE_K1[2]["exit_code"] = 2
RESP = {"k1": {"tasks": RUNNING_K1, "waiting": None}}

EVENTS = [
    HELLO,
    load("k1", [{"type": "user", "text": "Verifique o DNS do novo subdomínio e rode os testes.", "ts": 1764600000},
                {"type": "assistant", "text": MD, "ts": 1764600100}]),
    load("k2", [{"type": "assistant", "text": MD, "ts": 1764600500}]),
    load("k3", [{"type": "assistant", "text": "Tudo certo, nada a fazer.", "ts": 1764500000}]),
    load("k4", [{"type": "error", "text": "**Erro:** falha ao conectar no servidor.", "ts": 1764400000}]),
    load("k5", [{"type": "assistant", "text": "Feito.", "ts": 1764300000}]),
] + [{"type": "bg_task", "action": "start", "key": "k1", "task": t} for t in RUNNING_K1] + [
    {"type": "bg_task", "action": "start", "key": "k2", "task": bgt("b1", "npm run dev", secs=10)},
]


def new_page(b, w, h, mobile, theme="dark", admin=True):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    STATE["admin"] = admin
    SSE_N[0] = 0
    RESP["k1"] = {"tasks": RUNNING_K1, "waiting": None}

    def handler(route):
        path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
        url = route.request.url

        def J(o, st=200):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
        if path == "/api/events":
            SSE_N[0] += 1
            evs = EVENTS if SSE_N[0] == 1 else []
            return route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-cache"},
                                 body="".join("data: " + json.dumps(e) + "\n\n" for e in evs))
        if path == "/api/auth/me":
            return J(dict(ME, is_admin=STATE["admin"]))
        if path == "/api/projects":
            return J(PROJECTS)
        if path == "/api/models":
            return J(MODELS)
        if path == "/api/config":
            return J(CFG)
        if path == "/api/default_model":
            return J({"model": "claude-sonnet-5-5"})
        if path == "/api/devices":
            return J(DEVICES)
        if path == "/api/users":
            return J(USERS)
        if path == "/api/bg_tasks/all":
            return J({"tabs": []})
        if path == "/api/bg_tasks":
            k = url.split("key=")[-1].split("&")[0]
            r = RESP.get(k)
            return J({"tasks": r["tasks"], "waiting": r["waiting"]} if r else {"tasks": [], "waiting": None})
        if path == "/api/bg_tasks/stop":
            CALLS.append("stop " + (route.request.post_data or ""))
            return J({"ok": True})
        return J({}, 404)
    CALLS.clear()
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


CALLS = []
SSE_N = [0]


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button, [role=menuitem], a')].find(x => x.offsetParent !== null && re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on')||{}).id")


def overflow_x(pg, sel):
    """True se algum elemento do seletor passa da lateral da tela."""
    return pg.evaluate("""(sel) => { const w = window.innerWidth;
        return [...document.querySelectorAll(sel)].filter(e => e.offsetParent !== null).some(e => { const r = e.getBoundingClientRect(); return r.left < -1 || r.right > w + 1; }); }""", sel)


def long_press(pg, selector):
    pg.evaluate("""(sel) => { const el = [...document.querySelectorAll(sel)].pop(); el.scrollIntoView({block:'center'});
        const r = el.getBoundingClientRect();
        const t = new Touch({identifier: 1, target: el, clientX: r.left + 40, clientY: r.top + 20});
        el.dispatchEvent(new TouchEvent('touchstart', {touches: [t], targetTouches: [t], changedTouches: [t], bubbles: true, cancelable: true})); }""", selector)
    pg.wait_for_timeout(1000)


def open_overview(pg):
    click_text(pg, "Abrir barra lateral")
    pg.wait_for_timeout(300)
    click_text(pg, r"^\s*abas\s*$|todas as abas")
    pg.wait_for_selector("#overview-scr.on", timeout=5000)
    pg.wait_for_timeout(300)


def main(b):
    # ───────── celular 390: painel de segundo plano ─────────
    ctx, pg, errs = new_page(b, 390, 844, True)
    pg.wait_for_selector("[data-testid=bg-bar]", timeout=8000)
    shot(pg, "painel-390-inicial")
    if AFTER:
        check("painel: recolhido por padrão no celular", pg.locator("[data-testid=bg-row]").count() == 0)
        check("painel: contador no cabeçalho", "5 rodando" in pg.locator("[data-testid=bg-count]").inner_text(), pg.locator("[data-testid=bg-count]").inner_text())
        pg.locator("[data-testid=bg-toggle]").click()
        pg.wait_for_timeout(300)
        rows = pg.locator("[data-testid=bg-row]")
        check("painel: uma linha por tarefa (5)", rows.count() == 5, str(rows.count()))
        hs = [rows.nth(i).bounding_box()["height"] for i in range(rows.count())]
        check("painel: linhas compactas (<= 40px)", max(hs) <= 40, str(hs))
        check("painel: botões Parar todas e (sem concluídas) sem Limpar", pg.locator("[data-testid=bg-stop-all]").count() == 1 and pg.locator("[data-testid=bg-clear]").count() == 0)
        check("painel: heredoc não aparece (usa a descrição)", "cat >" not in pg.locator("[data-testid=bg-bar]").inner_text()
              and "Check public DNS" in pg.locator("[data-testid=bg-bar]").inner_text())
        check("painel: sem corte lateral", not overflow_x(pg, "[data-testid=bg-bar], [data-testid=bg-row]"))
        pg.locator("[data-testid=bg-stop-all]").click()
        pg.wait_for_timeout(300)
        check("Parar todas pede confirmação", pg.locator(".confirm-overlay, [role=dialog]").count() >= 1 or pg.get_by_text("Parar todas as tarefas?").count() == 1)
        shot(pg, "painel-390-confirmar")
        click_text(pg, r"^\s*cancelar\s*$")
        pg.wait_for_timeout(300)
        check("cancelar não para nada", not any(c.startswith("stop") for c in CALLS), str(CALLS))
    else:
        pg.wait_for_timeout(200)
    shot(pg, "painel-390-aberto")

    # ───────── copiar mensagem com o painel aberto ─────────
    pg.evaluate("document.querySelector('[data-msg-index]') && 0")
    long_press(pg, "[data-msg-index]")
    shot(pg, "copiar-390")
    if AFTER:
        info = pg.evaluate("""() => { const b = [...document.querySelectorAll('.lp-item')].find(x => /Copiar/.test(x.textContent));
            if (!b) return null; const r = b.getBoundingClientRect();
            const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
            return { onTop: b === top || b.contains(top), inBody: b.closest('.lp-overlay').parentElement === document.body,
                     bottom: r.bottom <= window.innerHeight }; }""")
        check("copiar: menu existe com o painel aberto", info is not None, str(info))
        check("copiar: 'Copiar' é o elemento do topo (não coberto)", bool(info and info["onTop"]), str(info))
        check("copiar: menu montado direto no body (portal)", bool(info and info["inBody"]), str(info))
        pg.locator(".lp-item", has_text="Copiar").click()
        pg.wait_for_timeout(300)
        check("copiar: menu fecha ao copiar", pg.locator(".lp-overlay").count() == 0)
    ctx.close()

    # ───────── aviso (toast) de tarefa concluída ─────────
    ctx, pg, errs = new_page(b, 390, 844, True)
    pg.wait_for_selector("[data-testid=bg-bar]", timeout=8000)
    RESP["k1"] = {"tasks": DONE_K1, "waiting": None}
    open_overview(pg)
    pg.locator("[data-testid=ov-card]", has_text="curto").first.dispatch_event("click") if AFTER else click_text(pg, "curto")
    pg.wait_for_timeout(400)
    open_overview(pg)
    pg.locator("[data-testid=ov-card]", has_text="alfa").first.dispatch_event("click") if AFTER else click_text(pg, "alfa")
    pg.wait_for_timeout(900)
    shot(pg, "aviso-390")
    if AFTER:
        ts = pg.locator("[data-testid=bg-toast]")
        check("toast: no máximo 3 visíveis", ts.count() == 3, str(ts.count()))
        check("toast: sobra vira '+2'", pg.locator("[data-testid=bg-toast-more]").inner_text().strip() == "+2")
        txts = [ts.nth(i).inner_text() for i in range(ts.count())]
        check("toast: formato 'Concluída · cmd · código 0' (com ícone)", txts[0].startswith("Concluída · Check public DNS for the new subdomain"[:32]) and txts[0].endswith("código 0"), str(txts))
        check("toast: nunca mostra heredoc", not any("<<" in t or "EOF" in t for t in txts), str(txts))
        check("toast: uma linha só", all(ts.nth(i).bounding_box()["height"] <= 44 for i in range(3)), str([ts.nth(i).bounding_box() for i in range(3)]))
        check("toast: comando até 40 caracteres", all(len(t.split(" · ")[1]) <= 40 for t in txts), str(txts))
        bb = ts.nth(0).bounding_box()
        check("toast: no topo e dentro da tela", bb["y"] <= 30 and bb["x"] >= 0 and bb["x"] + bb["width"] <= 390, str(bb))
        pg.wait_for_timeout(5600)
        check("toast: some sozinho em 5 s", pg.locator("[data-testid=bg-toast]").count() <= 2, str(pg.locator("[data-testid=bg-toast]").count()))
        pg.wait_for_timeout(5600)
        check("toast: pilha esvazia", pg.locator("[data-testid=bg-toast]").count() == 0)
    ctx.close()

    if AFTER:
        # falhou fica vermelho; tocar abre a aba; arrastar dispensa
        ctx, pg, errs = new_page(b, 390, 844, True)
        pg.wait_for_selector("[data-testid=bg-bar]", timeout=8000)
        RESP["k1"] = {"tasks": [dict(DONE_K1[2]), dict(DONE_K1[0])], "waiting": None}
        EVENTS_K1 = RESP["k1"]
        open_overview(pg)
        pg.locator("[data-testid=ov-card]", has_text="curto").first.dispatch_event("click")
        pg.wait_for_timeout(400)
        # k1 tinha 5 rodando no estado: agora só 2 (a3 falhou, a1 ok) -> 2 avisos
        open_overview(pg)
        pg.locator("[data-testid=ov-card]", has_text="alfa").first.dispatch_event("click")
        pg.wait_for_timeout(700)
        ts = pg.locator("[data-testid=bg-toast]")
        check("toast: falha é vermelha e mostra o código", ts.count() >= 1 and any("Falhou" in ts.nth(i).inner_text() and "código 2" in ts.nth(i).inner_text() for i in range(ts.count())), str([ts.nth(i).inner_text() for i in range(ts.count())]))
        n0 = ts.count()
        first_txt = ts.nth(0).inner_text()
        box = ts.nth(0).bounding_box()
        pg.mouse.move(box["x"] + 20, box["y"] + 10)
        pg.mouse.down(); pg.mouse.move(box["x"] + 260, box["y"] + 10, steps=6); pg.mouse.up()
        pg.wait_for_timeout(500)
        check("toast: arrastar dispensa", pg.locator("[data-testid=bg-toast]").first.inner_text() != first_txt, first_txt)
        open_overview(pg)  # vai para a Visão Geral e toca no toast restante
        pg.wait_for_timeout(100)
        if pg.locator("[data-testid=bg-toast]").count():
            pg.locator("[data-testid=bg-toast]").first.click()
            pg.wait_for_timeout(500)
            check("toast: tocar abre a aba da tarefa", screen(pg) != "overview-scr", screen(pg))
        check("sem erros de JS (toast)", not errs, str(errs)[:200])
        ctx.close()

    # ───────── Visão Geral 390 e 1280 ─────────
    for (w, h, mob, name) in ((390, 844, True, "390"), (1280, 800, False, "1280")):
        ctx, pg, errs = new_page(b, w, h, mob)
        if mob:
            open_overview(pg)
        else:
            for _ in range(8):
                pg.locator("button[title='Todas as abas']").first.click()
                pg.wait_for_timeout(300)
                if screen(pg) == "overview-scr":
                    break
            pg.wait_for_timeout(400)
        pg.wait_for_timeout(300)
        shot(pg, f"visao-geral-{name}")
        if AFTER:
            check(f"Visão Geral {name}: aberta", screen(pg) == "overview-scr", screen(pg))
            check(f"Visão Geral {name}: cards sem corte lateral", not overflow_x(pg, "[data-testid=ov-card]"))
            lefts = pg.evaluate("[...new Set([...document.querySelectorAll('[data-testid=ov-card]')].map(e => Math.round(e.getBoundingClientRect().left)))]")
            if mob:
                check("Visão Geral 390: 1 coluna", len(lefts) == 1, str(lefts))
            else:
                check("Visão Geral 1280: grade com mais de 1 coluna", len(lefts) > 1, str(lefts))
            prev = " ".join(pg.locator("[data-testid=ov-preview]").all_inner_texts())
            check(f"Visão Geral {name}: preview em texto simples (sem ** nem `)", "**" not in prev and "`" not in prev and "##" not in prev, prev[:120])
            check(f"Visão Geral {name}: botão voltar visível", pg.locator("[data-testid=ov-back]").is_visible())
            sts = " ".join(pg.locator("[data-testid=ov-status]").all_inner_texts())
            check(f"Visão Geral {name}: status (Trabalhando/Finalizado/Erro)", all(x in sts for x in ("Trabalhando", "Finalizado", "Erro")), sts)
            pg.locator("[data-testid=ov-filter-bg]").click()
            pg.wait_for_timeout(200)
            check(f"Visão Geral {name}: filtro 'Com segundo plano' (alfa e beta)", pg.locator("[data-testid=ov-card]").count() == 2, str(pg.locator("[data-testid=ov-card]").count()))
            pg.locator("[data-testid=ov-filter-working]").click()
            pg.wait_for_timeout(200)
            check(f"Visão Geral {name}: filtro 'Trabalhando' (beta)", pg.locator("[data-testid=ov-card]").count() == 1)
            pg.locator("[data-testid=ov-filter-done]").click()
            pg.wait_for_timeout(200)
            check(f"Visão Geral {name}: filtro 'Finalizadas'", pg.locator("[data-testid=ov-card]").count() == 4, str(pg.locator("[data-testid=ov-card]").count()))
            pg.locator("[data-testid=ov-filter-all]").click()
            pg.locator("[data-testid=ov-search]").fill("quar")
            pg.wait_for_timeout(200)
            check(f"Visão Geral {name}: busca por nome", pg.locator("[data-testid=ov-card]").count() == 1)
            pg.locator("[data-testid=ov-search]").fill("")
            pg.locator("[data-testid=ov-sort]").select_option("recent")
            pg.wait_for_timeout(200)
            first = pg.locator("[data-testid=ov-card] .ov-card-name").first.inner_text()
            check(f"Visão Geral {name}: ordenação por atividade recente (beta primeiro)", first.startswith("beta"), first)
            shot(pg, f"visao-geral-{name}-recentes")
            if mob:
                # toque longo abre o menu da aba
                pg.evaluate("""() => { const el = document.querySelector('[data-testid=ov-card]'); const r = el.getBoundingClientRect();
                    const t = new Touch({identifier: 2, target: el, clientX: r.left + 30, clientY: r.top + 20});
                    el.dispatchEvent(new TouchEvent('touchstart', {touches: [t], targetTouches: [t], changedTouches: [t], bubbles: true, cancelable: true})); }""")
                pg.wait_for_timeout(800)
                check("Visão Geral 390: toque longo abre o menu da aba", pg.locator(".menu-sheet").count() == 1)
                shot(pg, "visao-geral-390-menu")
            check(f"sem erros de JS (Visão Geral {name})", not errs, str(errs)[:200])
        ctx.close()

    # ───────── Configurações ─────────
    for (w, h, mob, theme) in ((390, 844, True, "dark"), (390, 844, True, "light"), (1280, 800, False, "dark"), (1280, 800, False, "light")):
        tag = f"{w}-{theme}"
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        if mob:
            click_text(pg, "Abrir barra lateral"); pg.wait_for_timeout(300)
        click_text(pg, r"settings|configura")
        pg.wait_for_timeout(500)
        if screen(pg) != "settings":
            pg.keyboard.press("Control+,"); pg.wait_for_timeout(400)
        shot(pg, f"config-{tag}")
        if AFTER:
            check(f"Configurações {tag}: aberta", screen(pg) == "settings", screen(pg))
            nav = pg.locator("[data-testid=settings-nav] .st-nav-item")
            labels = [nav.nth(i).inner_text().strip().replace("›", "").strip() for i in range(nav.count())]
            want = ["Geral", "Aparência", "Modelos", "Abas", "Projetos", "Atualizações", "Notificações", "Memória e processos", "Diagnóstico", "Conta", "Dispositivos"]
            check(f"Configurações {tag}: seções", [l.split("\n")[-1].strip() for l in labels] == want or all(any(w_ in l for l in labels) for w_ in want), str(labels))
            check(f"Configurações {tag}: sem corte lateral", not overflow_x(pg, "#settings .st-nav, #settings .st-nav-item, #settings .st-card, #settings .st-content"))
            if mob:
                check("Configurações 390: começa na lista (sem conteúdo)", pg.locator("[data-testid=settings-content]").count() == 0)
                pg.locator("[data-testid=settings-nav-aparencia]").click()
                pg.wait_for_timeout(300)
                check("Configurações 390: abrir seção mostra conteúdo", pg.locator("[data-testid=settings-content]").count() == 1)
                shot(pg, f"config-aparencia-{tag}")
                pg.locator("[data-testid=settings-back]").click()
                pg.wait_for_timeout(300)
                check("Configurações 390: Voltar da seção volta para a lista", pg.locator("[data-testid=settings-content]").count() == 0 and screen(pg) == "settings")
            else:
                check("Configurações 1280: menu lateral e conteúdo juntos", pg.locator("[data-testid=settings-nav]").is_visible() and pg.locator("[data-testid=settings-content]").is_visible())
            # Conta
            pg.locator("[data-testid=settings-nav-conta]").click()
            pg.wait_for_timeout(300)
            txt = pg.locator("[data-testid=settings-content]").inner_text()
            check(f"Conta {tag}: só o meu usuário (sem lista de usuários)", "michel@exemplo.com" in txt and "ana@exemplo.com" not in txt and "Criar usuário" not in txt, txt[:200])
            check(f"Conta {tag}: trocar senha, Sair e Sair de todos", "Trocar senha" in txt and "Sair de todos os dispositivos" in txt and pg.locator("[data-testid=account-logout]").count() == 1)
            shot(pg, f"conta-{tag}")
            # Dispositivos
            if mob:
                pg.locator("[data-testid=settings-back]").click(); pg.wait_for_timeout(200)
            pg.locator("[data-testid=settings-nav-dispositivos]").click()
            pg.wait_for_timeout(400)
            check(f"Dispositivos {tag}: lista com o atual marcado", pg.locator("[data-testid=device-row]").count() == 2 and pg.locator("[data-testid=device-current]").count() == 1)
            check(f"Dispositivos {tag}: último acesso e Desconectar", "Último acesso" in pg.locator("[data-testid=settings-content]").inner_text() and pg.get_by_role("button", name="Desconectar", exact=True).count() == 2)
            shot(pg, f"dispositivos-{tag}")
            if mob:
                pg.locator("[data-testid=settings-back]").click(); pg.wait_for_timeout(200)
            pg.locator("[data-testid=settings-nav-geral]").click()
            pg.wait_for_timeout(300)
            shot(pg, f"config-geral-{tag}")
            check(f"Geral {tag}: ação perigosa (Aplicação) em vermelho separada", pg.locator(".st-card--danger").count() >= 1)
            check(f"Geral {tag}: sem corte lateral", not overflow_x(pg, "#settings .st-card, #settings .st-content"))
            check(f"sem erros de JS (Configurações {tag})", not errs, str(errs)[:200])
        ctx.close()

    if AFTER:
        # ───────── Usuários (admin) ─────────
        ctx, pg, errs = new_page(b, 1280, 800, False)
        click_text(pg, "Menu") or pg.evaluate("1")
        pg.evaluate("document.dispatchEvent(new Event('x'))")
        pg.keyboard.press("Escape")
        # abre o menu global pelo botão ⋯/☰ do topo
        opened = pg.evaluate("""() => { const b = [...document.querySelectorAll('button')].find(x => /menu|⋯|☰/i.test((x.getAttribute('aria-label')||'') + (x.title||'') + x.textContent)); if (b) b.click(); return !!b; }""")
        pg.wait_for_timeout(400)
        check("Administração: item no menu ⋯ para admin", pg.locator("[data-testid=menu-admin-users]").count() == 1, f"menu aberto={opened}")
        shot(pg, "menu-admin-1280")
        if pg.locator("[data-testid=menu-admin-users]").count():
            pg.locator("[data-testid=menu-admin-users]").click()
            pg.wait_for_timeout(500)
            check("Usuários: tela própria", screen(pg) == "users-scr", screen(pg))
            check("Usuários: lista (2), criar, remover e tornar admin",
                  pg.locator("[data-testid=user-row]").count() == 2 and pg.get_by_text("Criar usuário").count() >= 1
                  and pg.locator("[data-testid=user-toggle-admin]").count() == 1 and pg.locator("[data-testid=user-remove]").count() == 1)
            shot(pg, "usuarios-1280")
        ctx.close()
        ctx, pg, errs = new_page(b, 1280, 800, False, admin=False)
        pg.evaluate("""() => { const b = [...document.querySelectorAll('button')].find(x => /menu|⋯|☰/i.test((x.getAttribute('aria-label')||'') + (x.title||'') + x.textContent)); if (b) b.click(); }""")
        pg.wait_for_timeout(400)
        check("Administração: quem não é admin não vê o item", pg.locator("[data-testid=menu-admin-users]").count() == 0)
        ctx.close()


with sync_playwright() as p:
    br = p.chromium.launch()
    try:
        main(br)
    finally:
        br.close()
        vite.terminate()
print("FALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
