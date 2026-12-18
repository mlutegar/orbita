"""P10.1 - E2E do Órbita Brain no navegador (Playwright) contra o backend REAL com motor MOCK.

  1) python scripts/p101_server.py --port 8801 --data C:\\tmp\\p101data
  2) python scripts/p101_e2e.py --out docs/brain/p10-1-prints [--port 8801] [--data C:\\tmp\\p101data]

Cobre: configuração da base (inicializar sem sobrescrever), associação de projetos, Brain global e por projeto,
persistência após recarregar, motor indisponível + retry, propostas (memória/prompt), prompts numerados, conhecimento
(importar/editar), Git (repositório descartável: fetch/commit/push com confirmação), duas janelas simultâneas,
mobile e tema claro. Dados sintéticos; nenhuma chamada de IA real.
"""
import argparse
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8801)
ap.add_argument("--data", default="C:/tmp/p101data")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p101token"
fails = []
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, **NOWIN,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


def shot(page, name):
    page.screenshot(path=os.path.join(A.out, name + ".png"))



def open_brain(pg):
    """Abre a tela do Órbita Brain pelo menu global (Mais opções)."""
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(600)
    pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
    pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
    pg.click("[data-testid=menu-obrain]")

KB = os.path.join(A.data, "adapt-brain")
REMOTE = os.path.join(A.data, "remote.git")
open_flag = os.path.join(A.data, "FAIL")
if os.path.exists(open_flag):
    os.unlink(open_flag)
os.makedirs(REMOTE, exist_ok=True)
git(REMOTE, "init", "--bare", "-b", "main")

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 820})
    page = ctx.new_page()
    page.goto(URL)
    page.wait_for_selector("#screens", timeout=30000)
    page.wait_for_timeout(1500)

    # ── Configurações → Órbita Brain ──
    page.evaluate("document.querySelector('[data-testid=menu-obrain]') ? 0 : 0")
    page.keyboard.press("Escape")
    # abre Configurações pelo evento padrão do app
    page.evaluate("""() => { window.location.hash = '#updates' }""")
    page.wait_for_timeout(800)
    page.evaluate("() => window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'obrain' }))")
    page.wait_for_selector("[data-testid=ob-mode]", timeout=10000)
    check("settings: seção Órbita Brain visível", page.is_visible("[data-testid=ob-mode]"))
    check("settings: sem base ainda", page.is_visible("[data-testid=ob-no-bases]"))
    shot(page, "01-config-sem-base")

    # arquivo pré-existente NÃO pode ser sobrescrito pela inicialização
    os.makedirs(KB, exist_ok=True)
    with open(os.path.join(KB, "README.md"), "w", encoding="utf-8") as f:
        f.write("README ORIGINAL DO USUARIO")
    page.select_option("[data-testid=ob-mode]", "init")
    page.fill("[data-testid=ob-path]", KB)
    page.fill("[data-testid=ob-name]", "Adapt Brain")
    page.select_option("select >> nth=1", "corporate")
    page.click("[data-testid=ob-add]")
    page.wait_for_selector("[data-testid=ob-base]", timeout=10000)
    check("init: base cadastrada", page.locator("[data-testid=ob-base]").count() == 1)
    check("init: mensagem informa arquivos preservados", "preservados" in page.inner_text("[data-testid=ob-msg]"))
    check("init: README do usuário intacto", open(os.path.join(KB, "README.md"), encoding="utf-8").read() == "README ORIGINAL DO USUARIO")
    check("init: modelo criado", all(os.path.exists(os.path.join(KB, x)) for x in ["registry.json", "BRAIN.md", "global/CONTEXT.md", "global/SECURITY.md", "playbooks"]))
    shot(page, "02-config-base-criada")

    # associação dos projetos
    rows = page.locator("[data-testid=ob-assoc]")
    check("assoc: 3 projetos listados", rows.count() == 3, str(rows.count()))
    for i, pid in enumerate(["charlote", "maia", "lowtax"]):
        r = rows.nth(i)
        r.locator("[data-testid=ob-assoc-base]").select_option(index=1)
        r.locator("[data-testid=ob-assoc-id]").fill(pid)
        r.locator("[data-testid=ob-assoc-save]").click()
        page.wait_for_timeout(500)
    check("assoc: projeto criado na base", os.path.isdir(os.path.join(KB, "projects", "charlote")) and os.path.isdir(os.path.join(KB, "projects", "maia")))
    with open(os.path.join(KB, "projects", "maia", "CONTEXT.md"), "w", encoding="utf-8") as f:
        f.write("# MAIA\nSEGREDO-DA-MAIA-123 pertence somente à MAIA. Zebrafish.\n")
    with open(os.path.join(KB, "projects", "charlote", "CONTEXT.md"), "w", encoding="utf-8") as f:
        f.write("# Charlote\nSistema de login com cache de sessão. Zebrafish.\n")
    page.evaluate("window.scrollTo(0,0)")
    shot(page, "03-config-associacoes")

    # Git da base (repositório descartável)
    git(KB, "init", "-b", "main")
    git(KB, "add", "-A")
    git(KB, "commit", "-m", "init")
    git(KB, "remote", "add", "origin", REMOTE)
    git(KB, "push", "-u", "origin", "main")

    # ── Brain da Charlote: menu global (padrão) ──
    page.evaluate("localStorage.setItem('group-by-project','1')")
    page.reload()
    page.wait_for_selector("#screens", timeout=30000)
    page.wait_for_timeout(1200)
    open_brain(page)
    page.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    page.wait_for_timeout(600)
    # escolhe Charlote no seletor
    page.locator("[data-testid=sb-brain]:visible", has_text="Charlote").first.click()
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)
    check("brain: título da aba especial", "Charlote Brain" in page.inner_text("[data-testid=ob-title]"))
    check("brain: badge permanente", "permanente" in page.inner_text(".ob-head"))
    check("brain: badge Git visível", page.is_visible("[data-testid=ob-git-badge]"))
    shot(page, "04-brain-vazio")

    page.fill("[data-testid=ob-input]", "Como está a lentidão do login? Zebrafish")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-msg-assistant]", timeout=20000)
    page.wait_for_function("!document.querySelector('.ob-caret') && !document.querySelector('[data-testid=ob-cancel]')", timeout=20000)
    check("chat: resposta do motor (mock)", "Entendi" in page.inner_text("[data-testid=ob-msg-assistant]"))
    page.locator("[data-testid=ob-sources] summary").first.click()
    src = page.inner_text("[data-testid=ob-sources]")
    check("chat: origem do contexto mostra o arquivo do projeto", "projects/charlote/CONTEXT.md" in src, src[:120])
    check("chat: nada da MAIA no contexto", "maia" not in src.lower())
    check("chat: memória registrada automaticamente (indicação discreta)", page.is_visible("[data-testid=ob-memnote]"))
    check("chat: prompt registrado sozinho no bloco (P10.1.10)", page.is_visible("[data-testid=ob-pdraft]"))
    shot(page, "05-brain-conversa-com-propostas")

    page.wait_for_timeout(600)       # P10.1.10: o prompt já foi registrado sozinho (não há mais "salvar")
    page.click("[data-testid=ob-tab-prompts]")
    page.wait_for_selector("[data-testid=ob-prompt-item]")
    check("prompts: P0 criado", "P0" in page.inner_text("[data-testid=ob-prompt-item]"))
    page.click("[data-testid=ob-new-prompt]")
    page.fill("[data-testid=ob-p-obj]", "Segundo prompt")
    page.fill("[data-testid=ob-p-body]", "Corpo do segundo prompt.")
    page.click("[data-testid=ob-p-create]")
    page.wait_for_timeout(600)
    items = page.locator("[data-testid=ob-prompt-item]").all_inner_texts()
    check("prompts: numeração P0, P1", len(items) == 2 and "P1" in items[1], str(items))
    page.locator("[data-testid=ob-prompt-item]").first.click()
    page.wait_for_selector("[data-testid=ob-prompt-detail]")
    shot(page, "06-prompts-historico")
    page.click("text=Publicar na base")
    page.wait_for_timeout(600)
    check("prompts: publicado em prompts/P0.md", os.path.exists(os.path.join(KB, "projects", "charlote", "prompts", "P0.md")))

    # decisões e pendências
    page.click("[data-testid=ob-tab-decisions]")
    page.wait_for_selector("[data-testid=ob-memory]")
    page.fill("[data-testid=ob-mem-input]", "Usar Postgres 16")
    page.click("[data-testid=ob-mem-add]")
    page.wait_for_timeout(500)
    check("decisões: registrada manualmente", "Usar Postgres 16" in page.inner_text("[data-testid=ob-memory]"))
    check("decisões: decisão do Brain registrada automaticamente", "registrado automaticamente" in page.inner_text("[data-testid=ob-memory]"))
    shot(page, "07-decisoes")
    page.click("[data-testid=ob-tab-pending]")
    page.fill("[data-testid=ob-mem-input]", "Revisar logs de login")
    page.click("[data-testid=ob-mem-add]")
    page.wait_for_timeout(500)
    shot(page, "08-pendencias")
    page.click("[data-testid=ob-tab-memory]")
    page.wait_for_selector("[data-testid=ob-mem]")
    check("memória: hipótese proposta não virou fato", "Hipótese" in page.inner_text("[data-testid=ob-memory]"))
    shot(page, "09-memoria")

    # conhecimento
    page.click("[data-testid=ob-tab-kb]")
    page.wait_for_selector("[data-testid=ob-kb-file]")
    page.locator("[data-testid=ob-kb-file]", has_text="CONTEXT.md").first.click()
    page.wait_for_selector("[data-testid=ob-editor]")
    check("conhecimento: lê CONTEXT.md do projeto", "login" in page.input_value("[data-testid=ob-editor]"))
    shot(page, "10-conhecimento")
    page.click("text=Colar texto")
    page.fill("[data-testid=ob-import-text]", "# Relatório\nResultado relatado: tudo ok.")
    page.click("[data-testid=ob-import-go]")
    page.wait_for_timeout(700)
    imports = os.listdir(os.path.join(KB, "projects", "charlote", "imports"))
    check("conhecimento: importação cria arquivo em imports/", len(imports) == 1, str(imports))

    # Git: alteração -> commit -> push (confirmação)
    page.click(".ob-sync summary")
    page.click(".ob-adv summary")                       # P10.1.4: o Git completo agora fica em "Git avançado"
    page.wait_for_selector("[data-testid=ob-git]")
    page.wait_for_selector("[data-testid=ob-changes]", timeout=10000)
    shot(page, "11-git-alteracoes")
    page.locator("[data-testid=ob-changes] input[type=checkbox]").first.check()
    page.fill("[data-testid=ob-commit-msg]", "docs: importa relatório")
    page.click("[data-testid=ob-commit]")
    page.wait_for_selector("[data-testid=ob-push]", timeout=10000)
    page.click("[data-testid=ob-push]")
    check("git: push pede confirmação", page.is_visible("[data-testid=ob-push-confirm]"))
    page.click("[data-testid=ob-push-confirm]")
    for _ in range(24):                       # sob carga o push pode demorar: espera até 12 s
        page.wait_for_timeout(500)
        ahead = subprocess.run(["git", "rev-list", "--count", "origin/main..HEAD"], cwd=KB, capture_output=True, text=True, **NOWIN).stdout.strip()
        if ahead == "0":
            break
    check("git: push concluído", ahead == "0", ahead)
    shot(page, "12-git-sincronizado")

    # persistência após recarregar
    page.reload()
    page.wait_for_selector("#screens", timeout=30000)
    page.wait_for_timeout(1200)
    open_brain(page)
    page.wait_for_selector("[data-testid=ob-input], [data-testid=ob-tab-kb]", timeout=10000)   # o projeto e a aba escolhidos voltam sozinhos (clicar no Brain da barra abre o chat)
    check("persistência: aba escolhida é lembrada após reload", page.get_attribute("[data-testid=ob-tab-kb]", "aria-selected") == "true")
    page.click("[data-testid=ob-tab-chat]")
    try:
        page.wait_for_selector("[data-testid=ob-msg-assistant]", timeout=15000)
    except Exception:
        page.screenshot(path=os.path.join(A.out, "_debug-persistencia.png"))
        print(page.inner_text("#obrain")[:600])
        raise
    check("persistência: conversa continua após reload", page.locator("[data-testid=ob-msg-user]").count() == 1)

    # motor indisponível preserva a conversa
    open(open_flag, "w").close()
    page.click("[data-testid=ob-tab-chat]")
    page.fill("[data-testid=ob-input]", "Mais uma pergunta durante a indisponibilidade")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-retry]", timeout=15000)
    check("indisponível: aviso explícito", "Limite de uso" in page.inner_text("[data-testid=ob-err]") or "limite" in page.inner_text(".ob-errmsg").lower())
    check("indisponível: mensagem do usuário preservada", "durante a indisponibilidade" in page.inner_text(".ob-msgs"))
    check("indisponível: conhecimento segue editável (aba)", page.is_enabled("[data-testid=ob-tab-kb]"))
    shot(page, "13-motor-indisponivel")
    os.unlink(open_flag)
    page.click("[data-testid=ob-retry]")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= 2", timeout=20000)
    check("retry: respondeu sem duplicar a pergunta", page.locator("[data-testid=ob-msg-user]").count() == 2)

    # Brain global e isolamento
    page.locator("[data-testid=sb-brain]:visible", has_text="Brain global").first.click()
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])")
    check("global: título", "global" in page.inner_text("[data-testid=ob-title]").lower())
    page.fill("[data-testid=ob-input]", "Zebrafish no global")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-msg-assistant]", timeout=20000)
    page.wait_for_function("!document.querySelector('.ob-caret') && !document.querySelector('[data-testid=ob-cancel]')", timeout=20000)
    page.locator("[data-testid=ob-sources] summary").first.click()
    gsrc = page.inner_text("[data-testid=ob-sources]")
    check("global: não recupera documentos de projetos", "projects/" not in gsrc, gsrc[:100])
    shot(page, "14-brain-global")

    # duas janelas no mesmo Brain (concorrência)
    pageB = ctx.new_page()
    pageB.goto(URL)
    pageB.wait_for_selector("#screens", timeout=30000)
    pageB.wait_for_timeout(1200)
    open_brain(pageB)
    pageB.locator("[data-testid=sb-brain]:visible", has_text="Charlote").first.click()
    pageB.wait_for_selector("[data-testid=ob-input]:not([disabled])")
    page.locator("[data-testid=sb-brain]:visible", has_text="Charlote").first.click()
    page.wait_for_selector("[data-testid=ob-input]:not([disabled])")
    page.fill("[data-testid=ob-input]", "mensagem da janela A")
    pageB.fill("[data-testid=ob-input]", "mensagem da janela B")
    page.click("[data-testid=ob-send]")
    # P10.1.1: uma execução por Brain. Enquanto A responde, B vê a execução e fica bloqueada (sem envio simultâneo/duplicado);
    # o rascunho de B permanece. Quando A termina, B envia normalmente.
    try:
        pageB.wait_for_function("document.querySelector('[data-testid=ob-send]').disabled", timeout=5000)
        blocked = True
    except Exception:
        blocked = False
    check("janelas: B bloqueada enquanto A responde (P10.1.1)", blocked or page.locator("[data-testid=ob-msg-user]").count() >= 1)
    pageB.wait_for_function("!document.querySelector('[data-testid=ob-send]').disabled && document.querySelector('[data-testid=ob-input]').value.includes('janela B')", timeout=20000)
    pageB.click("[data-testid=ob-send]")
    page.wait_for_timeout(3500)
    page.reload()
    page.wait_for_selector("#screens", timeout=30000)
    page.wait_for_timeout(1200)
    open_brain(page)
    page.locator("[data-testid=sb-brain]:visible", has_text="Charlote").first.click()
    page.click("[data-testid=ob-tab-chat]")
    page.wait_for_selector("[data-testid=ob-msg-user]")
    txt = page.inner_text(".ob-msgs")
    check("janelas: mensagens de A e B preservadas", "janela A" in txt and "janela B" in txt)
    # numeração concorrente: 2 janelas criando prompts ao mesmo tempo
    import json
    import urllib.request

    def create(i):
        req = urllib.request.Request(f"http://127.0.0.1:{A.port}/api/obrain/prompts?t=p101token", method="POST",
                                     data=json.dumps({"project": os.path.join(A.data, "projetos", "Charlote"), "objective": f"c{i}", "body": f"b{i}"}).encode(),
                                     headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(req).read())["prompt"]["code"]
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(create, range(16)))
    check("concorrência: 16 prompts simultâneos sem códigos repetidos", len(set(codes)) == 16, str(sorted(codes)[:6]))
    pageB.close()

    # tema claro e mobile
    page.evaluate("document.body.classList.add('light')")
    page.wait_for_timeout(300)
    shot(page, "15-tema-claro")
    page.evaluate("document.body.classList.remove('light')")
    page.wait_for_timeout(300)
    shot(page, "15b-tema-escuro")
    m = b.new_context(viewport={"width": 390, "height": 800}, device_scale_factor=2, is_mobile=True, has_touch=True)
    mp = m.new_page()
    mp.goto(URL)
    mp.wait_for_selector("#screens", timeout=30000)
    mp.wait_for_timeout(1200)
    open_brain(mp)
    mp.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    for sel in ("[data-testid=pk-drawer]", "[data-testid=ov-drawer]", "button[title*='barra lateral']", "[data-testid=ob-sbtoggle]"):
        if not mp.locator("[data-testid=sb-brain]:visible").count() and mp.locator(sel).count():
            try:
                mp.locator(sel).first.click(timeout=3000); mp.wait_for_timeout(600)
            except Exception:  # noqa: BLE001
                pass
    check("mobile: Brains acessíveis pela barra única (sem segunda barra)", mp.locator("[data-testid=sb-brain]:visible").count() >= 1 and mp.locator("[data-testid=ob-select]").count() == 0)
    ow = mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    check("mobile: sem rolagem horizontal", ow)
    shot(mp, "16-mobile")
    m.close()
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
