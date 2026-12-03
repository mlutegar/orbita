"""P47 - Configurações > Telegram > Memória: lista/editar/apagar/adicionar, resumo e tamanho do histórico, limpar/apagar tudo,
exportar/importar JSON, guardar histórico + retenção, e a pergunta "apagar a memória junto?" ao desvincular/remover.

  python e2e/p47/check.py --out <pasta> [--root <frontend>] [--port 5199]

A API é mockada (sem servidor); só o frontend roda (vite). Os endpoints /api/telegram/memory* usam o MESMO módulo Python do
servidor (cw/telegram_memory.py via TelegramService) sobre uma pasta temporária, então recusas, limites e importação são reais.
"""
import argparse, json, os, subprocess, sys, tempfile, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
from playwright.sync_api import sync_playwright
from cw import telegram_bot as tg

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
    pg.screenshot(path=os.path.join(A.out, f"{name}.png"), full_page=False)


CID = 4242
WORK = tempfile.mkdtemp(prefix="orbita-p47-")
SVC = tg.TelegramService(WORK, None, None)
SVC.store.d.update(token="123456789:AAH-segredo-aaaaaaaaaaaaaaaaaaaa", enabled=True, chat_id=CID, bot_username="orbita_bot", linked_at=1764600000)
CALLS = []


def seed():
    SVC.memory.delete_all()
    SVC.store.d["chat_id"] = CID
    for t in ("maia é a PLATAFORMA-MAIA", "o 126 é a aba PLATAFORMA-MAIA - 126", "sempre crie abas novas com Opus",
              "não me avise de tarefas em segundo plano", "estou trabalhando no P46 do Órbita"):
        SVC.memory.add_fact(str(CID), t, "manual")
    f = SVC.memory.list_facts(str(CID))
    SVC.memory.touch_fact(str(CID), f[0]["id"])
    for i in range(20):
        SVC.memory.add_exchange(str(CID), f"pedido {i}", f"resposta {i}")
    SVC.memory.apply_fold(str(CID), [e["id"] for e in SVC.memory.unfolded_old(str(CID))],
                          "O usuário gerencia as abas da PLATAFORMA-MAIA e pediu para fechar as finalizadas. " * 4)
    SVC.memory.set_settings(keep_history=True, retention_days=30)


PROJECTS = {"folders": [], "quick": [], "default_parent": "C:/proj", "scan_roots": ["C:/proj"], "roots_setup": {"needed": False, "suggestions": []}}
MODELS = {"claude": {"models": [{"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "description": "x", "input_mtok": 2.0, "output_mtok": 10.0, "context": "1M"}]}}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True, "idle_suspend_minutes": 30,
       "project_folders": "", "quick_prompts": "", "max_attachment_mb": 50}
ME = {"db_enabled": True, "id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True}
TABS = [{"key": "k1", "path": "C:/proj/alfa", "name": "alfa", "items": [], "busy": False, "ports": [], "plan": False,
         "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude"}]
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"},
         "contexts": {}, "session_contexts": {}, "closed_tabs": []}
UPD = {"supported": True, "local": True, "version": "0.2.0-rc12", "state": "idle", "available": None, "check_result": None, "last_check": 0,
       "settings": {"auto": True, "channel": "rc"}, "progress": 0}
SSE_N = [0]


def tg_status():
    st = SVC.status()
    st.update(connected=True, last_contact=1764600500, audit=[])
    return st


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events":
        SSE_N[0] += 1
        return route.fulfill(status=200, headers={"content-type": "text/event-stream", "cache-control": "no-cache"},
                             body=("data: " + json.dumps(HELLO) + "\n\n") if SSE_N[0] == 1 else "")
    if path == "/api/auth/me":
        return J(ME)
    if path == "/api/projects":
        return J(PROJECTS)
    if path == "/api/models":
        return J(MODELS)
    if path == "/api/config":
        return J(CFG)
    if path == "/api/default_model":
        return J({"model": "claude-sonnet-5-5"})
    if path in ("/api/devices", "/api/users"):
        return J({"devices": [], "users": []})
    if path == "/api/bg_tasks/all":
        return J({"tabs": []})
    if path == "/api/bg_tasks":
        return J({"tasks": [], "waiting": None})
    if path == "/api/update/status":
        return J(UPD)
    if path == "/api/claude-login/check":
        return J({"logged_in": True, "detail": "ok", "found": True})
    if path.startswith("/api/codex-login"):
        return J({"logged_in": False, "detail": "", "found": True})
    if path == "/api/telegram/status":
        return J(tg_status())
    if path.startswith("/api/telegram/"):
        body = {}
        try:
            body = json.loads(route.request.post_data or "{}")
        except Exception:
            pass
        sub = path[len("/api/telegram/"):]
        try:
            if sub == "memory":
                return J(SVC.memory_view())
            if sub == "memory/export":
                return route.fulfill(status=200, content_type="application/json", body=json.dumps(SVC.memory_export()),
                                     headers={"content-disposition": 'attachment; filename="orbita-memoria.json"'})
            if sub == "memory/add":
                res = SVC.memory_add(str(body.get("text", "")))
            elif sub == "memory/update":
                res = SVC.memory_update(body.get("id"), str(body.get("text", "")))
            elif sub == "memory/delete":
                res = SVC.memory_delete(body.get("id"))
            elif sub == "memory/clear-history":
                res = SVC.memory_clear_history()
            elif sub == "memory/clear-all":
                res = SVC.memory_clear_all()
            elif sub == "memory/settings":
                res = SVC.memory_settings(body)
            elif sub == "memory/import":
                res = SVC.memory_import(body.get("data"), body.get("mode") == "replace")
            elif sub in ("unlink", "disconnect"):
                CALLS.append((sub, body))
                return J({"ok": True, "status": tg_status()})
            else:
                return J({}, 404)
            return J({"ok": True, **res, "status": tg_status()})
        except tg.TgError as e:
            return J({"error": str(e)}, 400)
    return J({}, 404)


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button, [role=menuitem], a')].find(x => x.offsetParent !== null && re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on')||{}).id")


def overflow_x(pg, sel):
    return pg.evaluate("""(sel) => { const w = window.innerWidth;
        return [...document.querySelectorAll(sel)].filter(e => e.offsetParent !== null).some(e => { const r = e.getBoundingClientRect(); return r.left < -1 || r.right > w + 1; }); }""", sel)


def open_telegram(b, w, h, mob, theme):
    seed()
    CALLS.clear()
    SSE_N[0] = 0
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mob, is_mobile=mob, device_scale_factor=1, accept_downloads=True)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}')}}catch(e){{}}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1200)
    if mob:
        click_text(pg, "Abrir barra lateral"); pg.wait_for_timeout(300)
    click_text(pg, r"settings|configura")
    pg.wait_for_timeout(500)
    if screen(pg) != "settings":
        pg.keyboard.press("Control+,"); pg.wait_for_timeout(400)
    pg.locator("[data-testid=settings-nav-telegram]").first.dispatch_event("click")
    pg.wait_for_selector("[data-testid=tg-memory]", timeout=8000)
    pg.wait_for_timeout(400)
    return ctx, pg, errs


def confirm_dialog(pg, label):
    pg.get_by_role("button", name=label, exact=True).last.click()
    pg.wait_for_timeout(500)


def main(b):
    for (w, h, mob, theme) in ((1280, 900, False, "dark"), (390, 844, True, "light"), (1280, 900, False, "light")):
        tag = f"{w}-{theme}"
        ctx, pg, errs = open_telegram(b, w, h, mob, theme)
        mem = pg.locator("[data-testid=tg-memory]")
        mem.scroll_into_view_if_needed()
        check(f"{tag}: lista os 5 itens com data e origem", pg.locator("[data-testid=tg-mem-item]").count() == 5
              and "adicionada à mão" in mem.inner_text())
        check(f"{tag}: mostra tamanho do histórico e resumo", "20" in pg.locator("[data-testid=tg-mem-size]").inner_text()
              and "resumo" in pg.locator("[data-testid=tg-mem-size]").inner_text())
        pg.locator("[data-testid=tg-mem-summary-toggle]").click()
        check(f"{tag}: resumo da conversa visível", "PLATAFORMA-MAIA" in pg.locator("[data-testid=tg-mem-summary]").inner_text())
        shot(pg, f"memoria-{tag}")
        check(f"{tag}: sem corte lateral", not overflow_x(pg, "#settings .st-card, #settings .st-content, [data-testid=tg-mem-item]"))
        # adicionar à mão
        pg.locator("[data-testid=tg-mem-new]").fill("prefiro respostas curtas")
        pg.locator("[data-testid=tg-mem-add]").click(); pg.wait_for_timeout(600)
        check(f"{tag}: adicionar à mão", pg.locator("[data-testid=tg-mem-item]").count() == 6 and "prefiro respostas curtas" in mem.inner_text())
        # recusa de senha pela interface
        pg.locator("[data-testid=tg-mem-new]").fill("a senha do banco é 1234")
        pg.locator("[data-testid=tg-mem-add]").click(); pg.wait_for_timeout(600)
        check(f"{tag}: recusa senha e explica", "Não guardo tokens, senhas nem chaves" in mem.inner_text()
              and pg.locator("[data-testid=tg-mem-item]").count() == 6)
        shot(pg, f"memoria-recusa-{tag}")
        pg.locator("[data-testid=tg-mem-new]").fill("")
        # editar
        pg.locator("[data-testid=tg-mem-edit]").nth(2).click()
        pg.locator("[data-testid=tg-mem-edit-input]").fill("sempre crie abas novas com Sonnet")
        pg.locator("[data-testid=tg-mem-save]").click(); pg.wait_for_timeout(600)
        check(f"{tag}: editar", "com Sonnet" in mem.inner_text() and "com Opus" not in mem.inner_text())
        # apagar (com confirmação)
        pg.locator("[data-testid=tg-mem-delete]").nth(0).click(); pg.wait_for_timeout(400)
        shot(pg, f"memoria-apagar-confirma-{tag}")
        check(f"{tag}: apagar pede confirmação", pg.locator("[data-testid=tg-mem-item]").count() == 6)
        confirm_dialog(pg, "Apagar")
        check(f"{tag}: apagar item", pg.locator("[data-testid=tg-mem-item]").count() == 5 and "maia é a PLATAFORMA-MAIA" not in mem.inner_text())
        # opções
        keep = pg.locator("[data-testid=tg-mem-keep]")
        check(f"{tag}: guardar histórico ligado por padrão", keep.is_checked())
        check(f"{tag}: retenção padrão 30", pg.locator("[data-testid=tg-mem-days]").input_value() == "30")
        pg.locator("[data-testid=tg-mem-days]").fill("14"); pg.locator("[data-testid=tg-mem-days]").blur(); pg.wait_for_timeout(600)
        check(f"{tag}: retenção salva", SVC.memory.settings["retention_days"] == 14)
        keep.dispatch_event("click"); pg.wait_for_timeout(600)
        check(f"{tag}: desligar guardar histórico", SVC.memory.settings["keep_history"] is False)
        keep.dispatch_event("click"); pg.wait_for_timeout(600)
        # exportar
        with pg.expect_download() as dl:
            pg.locator("[data-testid=tg-mem-export]").click()
        path = os.path.join(WORK, "exp.json")
        dl.value.save_as(path)
        data = json.load(open(path, encoding="utf-8"))
        check(f"{tag}: exporta JSON", data["orbita_memoria"] == 1 and len(data["itens"]) == 5, str(len(data["itens"])))
        # importar (juntar) com item sensível que deve ser ignorado
        imp = os.path.join(WORK, "imp.json")
        json.dump({"orbita_memoria": 1, "itens": [{"texto": "blog é o projeto blog"}, {"texto": "a senha é 1234"},
                                                  {"texto": "prefiro respostas curtas"}]}, open(imp, "w", encoding="utf-8"))
        pg.locator("[data-testid=tg-mem-file]").set_input_files(imp); pg.wait_for_timeout(800)
        check(f"{tag}: importa juntando e ignora sensível", "Importados 1, repetidos 1, ignorados 1" in mem.inner_text()
              and pg.locator("[data-testid=tg-mem-item]").count() == 6, mem.inner_text()[:200].replace("\n", " "))
        # limpar histórico
        pg.locator("[data-testid=tg-mem-clear-history]").click(); pg.wait_for_timeout(400)
        shot(pg, f"memoria-limpar-historico-{tag}")
        confirm_dialog(pg, "Limpar")
        check(f"{tag}: limpar histórico mantém os itens", SVC.memory.stats(str(CID))["history"] == 0
              and pg.locator("[data-testid=tg-mem-item]").count() == 6 and SVC.memory.summary(str(CID)) == "")
        # apagar tudo
        pg.locator("[data-testid=tg-mem-clear-all]").click(); pg.wait_for_timeout(400)
        confirm_dialog(pg, "Apagar tudo")
        check(f"{tag}: apagar tudo", pg.locator("[data-testid=tg-mem-item]").count() == 0 and pg.locator("[data-testid=tg-mem-empty]").count() == 1)
        shot(pg, f"memoria-vazia-{tag}")
        # desvincular: pergunta se apaga a memória junto (padrão: apagar)
        seed()
        pg.wait_for_timeout(5600)
        pg.locator("[data-testid=tg-unlink]").scroll_into_view_if_needed()
        pg.locator("[data-testid=tg-unlink]").click(); pg.wait_for_timeout(300)
        check(f"{tag}: desvincular pergunta e vem marcado apagar", pg.locator("[data-testid=tg-ask]").count() == 1
              and pg.locator("[data-testid=tg-ask-delmem]").is_checked())
        shot(pg, f"memoria-desvincular-{tag}")
        pg.locator("[data-testid=tg-ask-ok]").click(); pg.wait_for_timeout(500)
        check(f"{tag}: desvincular envia delete_memory=true", CALLS and CALLS[-1] == ("unlink", {"delete_memory": True}), str(CALLS))
        pg.locator("[data-testid=tg-disconnect]").scroll_into_view_if_needed()
        pg.locator("[data-testid=tg-disconnect]").click(); pg.wait_for_timeout(300)
        pg.locator("[data-testid=tg-ask-delmem]").dispatch_event("click")
        pg.locator("[data-testid=tg-ask-ok]").click(); pg.wait_for_timeout(500)
        check(f"{tag}: remover bot respeita manter a memória", CALLS[-1] == ("disconnect", {"delete_memory": False}), str(CALLS))
        check(f"{tag}: sem erros de JS", not errs, "; ".join(errs[:3]))
        ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        main(b)
        b.close()
finally:
    vite.terminate()
    subprocess.run("taskkill /F /IM node.exe /T", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if os.name == "nt" else None
print("FALHAS:" if fails else "TUDO OK", fails or "")
sys.exit(1 if fails else 0)
