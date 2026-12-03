"""P61 - abas duplicadas, barra de abas legivel e clonar repositorio.

  python e2e/p61/check.py --out ../docs/p61-prints [--phase after]

API simulada (sem Claude): roda so o frontend (vite).
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from harness import *
from playwright.sync_api import sync_playwright

fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def shot(pg, name):
    pg.screenshot(path=os.path.join(A.out, f"{A.phase}-{name}.png"))


def ntabs(pg):
    """Quantidade de abas na sidebar (PC)."""
    return pg.locator("[data-tab-key], .sb-tab, .tab-row").count()


TABS = [tab("/home/orbita/plataforma::a1", "Dashboard"), tab("/home/orbita/plataforma::a2", "plataforma")]
EVENTS = events_for(TABS)


def count(pg):
    """Contador do cabecalho = abas conhecidas (tabOrder)."""
    pg.wait_for_timeout(300)
    loc = pg.locator("[data-testid=tab-jump]")
    return int(loc.inner_text().strip()) if loc.count() else 1


v = start_vite()
try:
    with sync_playwright() as p:
        b = p.chromium.launch()

        # ── A) a contagem de abas nao muda sozinha ───────────────────────────────
        ctx, pg, errs = new_page(b, 1280, 800, False, "dark", EVENTS)
        check("abre com 2 abas", count(pg) == 2)
        # localStorage antigo com abas fantasma + reload
        pg.evaluate("localStorage.setItem('tabOrder', JSON.stringify(['/x::g1','/x::g2','/home/orbita/plataforma::a1','/x::g3','/home/orbita/plataforma::a2','/x::g1']))")
        pg.reload(); pg.wait_for_selector(".scr.on", state="attached"); pg.wait_for_timeout(1500)
        check("recarregar com ordem antiga no localStorage nao cria abas", count(pg) == 2, str(count(pg)))
        # eventos atrasados de chaves que o servidor nao lista
        for i in range(12):
            HUB.q.put({"type": "assistant", "key": f"/home/orbita/plataforma::ghost{i}", "text": "x"})
            HUB.q.put({"type": "bg_task", "key": f"/home/orbita/plataforma::ghost{i}", "action": "start", "task": {"id": "t", "status": "running"}})
        pg.wait_for_timeout(800)
        check("eventos de abas desconhecidas nao criam abas", count(pg) == 2, str(count(pg)))
        # reconexao do SSE (servidor derruba e o front reconecta e recebe o hello de novo)
        for _ in range(3):
            HUB.gen += 1
            HUB.initial = EVENTS
            pg.wait_for_timeout(3500)
        check("reconectar 3x nao cria abas", count(pg) == 2, str(count(pg)))
        # 2o aparelho ao mesmo tempo
        ctx2, pg2, _ = new_page(b, 390, 800, True, "dark", EVENTS)
        check("2o aparelho ve as mesmas 2 abas", count(pg2) == 2)
        ctx2.close()
        ctx.close()

        # ── A) duplo clique em "abrir" = 1 aba ───────────────────────────────────
        opens = []
        def mock_open(body):
            opens.append(body)
            return 200, {"ok": True, "key": f"/home/orbita/plataforma::n{len(opens)}"}
        MOCK["post"]["/api/open"] = mock_open
        ctx, pg, errs = new_page(b, 1280, 800, False, "dark", EVENTS)
        pg.evaluate("localStorage.setItem('picker-ask-name','0')")
        pg.locator("span:text-is('Nova'):visible").first.click()
        pg.wait_for_selector(".pk-row", timeout=8000)
        row = pg.locator(".pk-row").first
        row.dblclick()
        pg.wait_for_timeout(600)
        if pg.locator("[data-testid=tabname-confirm], .tn-confirm").count():
            pg.locator("[data-testid=tabname-confirm], .tn-confirm").first.dblclick()
            pg.wait_for_timeout(600)
        check("duplo clique em abrir envia 1 so /api/open", len(opens) == 1, str(len(opens)))
        check("pedido leva request_id", bool(opens and opens[0].get("request_id")))
        ctx.close()

        # ── Configuracoes > Abas > duplicadas vazias ─────────────────────────────
        dups = [{"key": f"/home/orbita/plataforma::d{i}", "name": "plataforma", "path": "/home/orbita/plataforma",
                 "created_at": 1796317261 + i * 60, "messages": 0, "resume": None, "busy": False, "keeps": "/home/orbita/plataforma::a2"} for i in range(3)]
        state = {"closed": []}
        MOCK["get"]["/api/tabs/duplicates"] = lambda b_: (200, {"tabs": [], "total": 5, "candidates": [d for d in dups if d["key"] not in state["closed"]]})
        def close_dups(body):
            state["closed"] += body["keys"]
            return 200, {"ok": True, "closed": body["keys"], "skipped": []}
        MOCK["post"]["/api/tabs/close-duplicates"] = close_dups
        for (w, h, mob) in ((1280, 800, False), (390, 800, True)):
            for theme in ("light", "dark"):
                state["closed"].clear()
                ctx, pg, errs = new_page(b, w, h, mob, theme, EVENTS)
                if mob:
                    pg.mouse.click(22, 30); pg.wait_for_timeout(500)
                    pg.locator("span:text-is('Settings'):visible").first.click()
                else:
                    pg.locator("[title^=Configurações]").first.click()
                pg.wait_for_timeout(500)
                pg.locator("[data-testid=settings-nav-abas]").click()
                pg.wait_for_timeout(400)
                pg.locator("[data-testid=dup-scan]").click()
                pg.wait_for_selector("[data-testid=dup-list]", timeout=5000)
                if theme == "light" or w == 1280:
                    pg.locator("[data-testid=dup-tabs]").scroll_into_view_if_needed()
                    shot(pg, f"duplicadas-lista-{w}-{theme}")
                check(f"lista antes de fechar ({w},{theme}): 3 itens", pg.locator("[data-testid=dup-item]").count() == 3)
                check(f"nada foi fechado antes da confirmacao ({w},{theme})", state["closed"] == [])
                pg.locator("[data-testid=dup-close]").click()
                pg.wait_for_selector("[data-testid=dup-msg]", timeout=5000)
                check(f"fechou as 3 ({w},{theme})", len(state["closed"]) == 3 and "Fechadas recentemente" in pg.locator("[data-testid=dup-msg]").inner_text())
                ctx.close()

        # ── Nova pasta: vazia / clonar ───────────────────────────────────────────
        clone_state = {"polls": 0, "mode": "ok"}
        def create_folder(body):
            return 200, {"ok": True, "path": "/home/orbita/" + body["name"]}
        def do_clone(body):
            if clone_state["mode"] == "private":
                return 409, {"ok": False, "code": "no_git", "error": "O git não está instalado. Configure o Git no servidor (P60): ele entra pela imagem do Órbita."}
            return 200, {"ok": True, "id": "j1", "path": "/home/orbita/" + body["name"]}
        def clone_status(_b):
            clone_state["polls"] += 1
            if clone_state["mode"] == "fail" and clone_state["polls"] > 2:
                return 200, {"ok": True, "status": "error", "percent": 40, "phase": "Baixando", "code": "auth",
                             "error": "Sem acesso a este repositório (privado ou credencial ausente). Configure o Git no servidor (P60): faça login com `gh auth login` ou coloque uma chave em ~/.ssh do container."}
            if clone_state["polls"] > 3:
                return 200, {"ok": True, "status": "done", "percent": 100, "phase": "Concluído", "path": "/home/orbita/repo"}
            return 200, {"ok": True, "status": "running", "percent": 25 * clone_state["polls"], "phase": "Baixando", "path": "/home/orbita/repo"}
        MOCK["post"]["/api/create_folder"] = create_folder
        MOCK["post"]["/api/clone"] = do_clone
        MOCK["get"]["/api/clone/status"] = clone_status

        for (w, h, mob) in ((1280, 800, False), (390, 800, True)):
            for theme in ("light", "dark"):
                opens.clear(); clone_state.update(polls=0, mode="ok")
                ctx, pg, errs = new_page(b, w, h, mob, theme, EVENTS)
                pg.evaluate("localStorage.setItem('picker-ask-name','0')")
                if mob:
                    pg.mouse.click(22, 30); pg.wait_for_timeout(500)
                pg.locator("span:text-is('Nova'):visible").first.click()
                pg.wait_for_selector("[aria-label='Nova pasta']", timeout=8000)
                pg.locator("[aria-label='Nova pasta']").click()
                pg.wait_for_selector("[data-testid=new-folder]")
                shot(pg, f"nova-pasta-vazia-{w}-{theme}")
                check(f"modal tem as 2 opcoes ({w},{theme})", pg.locator("[data-testid=nf-mode-empty]").count() == 1 and pg.locator("[data-testid=nf-mode-clone]").count() == 1)
                pg.locator("[data-testid=nf-mode-clone]").click()
                pg.locator("[data-testid=nf-url]").fill("https://github.com/dono/meu-repo.git")
                check(f"nome preenchido pela URL ({w},{theme})", pg.locator("[data-testid=nf-name]").input_value() == "meu-repo")
                check(f"checkbox 'abrir aba' ligado ({w},{theme})", pg.locator("[data-testid=nf-open-tab]").is_checked())
                pg.locator("[data-testid=nf-name]").fill("meu-nome")
                pg.locator("[data-testid=nf-url]").fill("https://github.com/dono/outro.git")
                check(f"nome editado nao e sobrescrito ({w},{theme})", pg.locator("[data-testid=nf-name]").input_value() == "meu-nome")
                # credencial embutida
                pg.locator("[data-testid=nf-url]").fill("https://user:ghp_abc@github.com/dono/repo.git")
                check(f"recusa URL com credencial ({w},{theme})", pg.locator("[data-testid=nf-url-problem]").count() == 1 and pg.locator("[data-testid=nf-submit]").is_disabled())
                if theme == "dark":
                    shot(pg, f"nova-pasta-credencial-{w}")
                pg.locator("[data-testid=nf-url]").fill("git@github.com:dono/repo.git")
                pg.locator("[data-testid=nf-name]").fill("repo")
                pg.locator("[data-testid=nf-branch]").fill("main")
                shot(pg, f"nova-pasta-clonar-{w}-{theme}")
                pg.locator("[data-testid=nf-submit]").click()
                pg.wait_for_selector("[data-testid=nf-progress]", timeout=5000)
                pg.wait_for_timeout(600)
                shot(pg, f"nova-pasta-progresso-{w}-{theme}")
                pg.wait_for_selector("[data-testid=new-folder]", state="detached", timeout=10000)
                pg.wait_for_timeout(500)
                cl = [c for c in CALLS if c[0] == "/api/clone"]
                check(f"clone enviou url, branch e pasta ({w},{theme})", cl and cl[-1][1].get("branch") == "main" and cl[-1][1].get("name") == "repo" and cl[-1][1].get("parent_path"))
                check(f"abriu aba na pasta ao terminar ({w},{theme})", len(opens) == 1 and opens[0]["path"] == "/home/orbita/repo", str(opens))
                ctx.close()

        # erro claro: repositorio privado/credencial ausente
        for mode, tag in (("fail", "privado"), ("private", "sem-git")):
            clone_state.update(polls=0, mode=mode); opens.clear()
            ctx, pg, errs = new_page(b, 1280, 800, False, "dark", EVENTS)
            pg.locator("span:text-is('Nova'):visible").first.click()
            pg.wait_for_selector("[aria-label='Nova pasta']", timeout=8000)
            pg.locator("[aria-label='Nova pasta']").click()
            pg.locator("[data-testid=nf-mode-clone]").click()
            pg.locator("[data-testid=nf-url]").fill("https://github.com/dono/privado.git")
            pg.locator("[data-testid=nf-submit]").click()
            pg.wait_for_selector("[data-testid=nf-error]", timeout=10000)
            txt = pg.locator("[data-testid=nf-error]").inner_text()
            check(f"erro em portugues com P60 ({tag})", "P60" in txt, txt[:90])
            check(f"modal continua aberto e sem aba ({tag})", pg.locator("[data-testid=new-folder]").count() == 1 and not opens)
            shot(pg, f"nova-pasta-erro-{tag}")
            ctx.close()

        # pasta vazia (como hoje)
        opens.clear()
        ctx, pg, errs = new_page(b, 1280, 800, False, "dark", EVENTS)
        pg.locator("span:text-is('Nova'):visible").first.click()
        pg.wait_for_selector("[aria-label='Nova pasta']", timeout=8000)
        pg.locator("[aria-label='Nova pasta']").click()
        pg.locator("[data-testid=nf-name]").fill("minha-pasta")
        pg.locator("[data-testid=nf-submit]").click()
        pg.wait_for_timeout(1200)
        check("pasta vazia chama create_folder", any(c[0] == "/api/create_folder" and c[1].get("name") == "minha-pasta" for c in CALLS))
        check("pasta vazia nao chama clone", not any(c[0] == "/api/clone" for c in CALLS))
        check("sem erros de JS", not errs, str(errs[:2]))
        ctx.close()
        b.close()
finally:
    stop_vite(v)

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
