"""P10.1.1 - E2E do Brain persistente no navegador (Playwright) contra o backend REAL e o CLI FALSO.

  1) python scripts/p1011_server.py --port 8811 --data C:\\tmp\\p1011data
  2) python scripts/p1011_e2e.py --out docs/brain/p10-1-1-prints [--port 8811] [--data C:\\tmp\\p1011data]

Cobre: assistente "Qual é a pasta da sua base de conhecimento?" (verificar/Obsidian/inicializar), streaming ao vivo, cancelar,
sessão retomada (aba Sessão), sessão perdida -> aviso + contexto restaurado, checkpoints (propor/validar/publicar), duas janelas
(mesma execução, sem duplicar), recarregar no meio da execução, edição externa da base, Brain Connect removido. Dados sintéticos.
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import json
import os
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8811)
ap.add_argument("--data", default="C:/tmp/p1011data")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
TOKEN = "p1011token"
URL = f"http://127.0.0.1:{A.port}/?t={TOKEN}"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def api(path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{A.port}{path}{'&' if '?' in path else '?'}t={TOKEN}",
                                 data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def shot(page, name):
    page.screenshot(path=os.path.join(A.out, name + ".png"))


def open_brain(pg, label):
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(500)
    pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
    pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
    pg.click("[data-testid=menu-obrain]")
    pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    btn = pg.locator("[data-testid=sb-brain]", has_text=label + " Brain").first
    try:
        btn.wait_for(state="visible", timeout=4000)
        btn.click()
    except Exception:                                   # mobile: seletor no topo
        _mobile_brain(pg, label)
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)


def _mobile_brain(pg, label):
    """Celular: a barra principal é uma gaveta; abre e escolhe o Brain na seção BRAINS (P10.1.7 removeu o seletor do topo)."""
    for sel in ("[data-testid=pk-drawer]", "[data-testid=ov-drawer]", "button[title*='barra lateral']", "[data-testid=ob-sbtoggle]", "[data-testid=tabbar] button"):
        if pg.locator("[data-testid=sb-brain]:visible").count():
            break
        if pg.locator(sel).count():
            try:
                pg.locator(sel).first.click(timeout=3000); pg.wait_for_timeout(600)
            except Exception:  # noqa: BLE001
                pass
    click_brain(pg, label)


def goto_app(pg):
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)


KB = os.path.join(A.data, "vault")
# base pré-existente "do usuário": cofre do Obsidian com config própria
os.makedirs(os.path.join(KB, ".obsidian"), exist_ok=True)
open(os.path.join(KB, ".obsidian", "app.json"), "w").write('{"userSetting": true}')

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 820})
    page = ctx.new_page()
    goto_app(page)
    page.evaluate("localStorage.setItem('group-by-project','1')")

    # ── assistente da pasta da base ──
    page.evaluate("() => { window.location.hash = '#updates' }")
    page.wait_for_timeout(600)
    page.evaluate("() => window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'obrain' }))")
    page.wait_for_selector("[data-testid=ob-path]", timeout=10000)
    check("wizard: pergunta a pasta da base", "Qual é a pasta da sua base de conhecimento?" in page.inner_text("body"))
    check("wizard: botão de escolher pasta (seletor do sistema/navegador)", page.is_visible("[data-testid=ob-pick]"))
    page.fill("[data-testid=ob-path]", KB)
    page.click("[data-testid=ob-inspect]")
    page.wait_for_selector("[data-testid=ob-inspect-result]", timeout=10000)
    txt = page.inner_text("[data-testid=ob-inspect-result]")
    check("wizard: detecta cofre do Obsidian", "Obsidian" in txt, txt[:200])
    check("wizard: informa que não é Git/ainda sem estrutura", "sem estrutura" in txt and "Git" in txt, txt[:200])
    shot(page, "01-assistente-pasta")
    page.fill("[data-testid=ob-name]", "Adapt Brain (teste)")
    page.click("[data-testid=ob-add]")
    page.wait_for_selector("[data-testid=ob-base]", timeout=10000)
    check("wizard: estrutura criada após confirmação", os.path.exists(os.path.join(KB, "registry.json")) and os.path.exists(os.path.join(KB, "global", "integrations", ".gitkeep")))
    check("obsidian: configuração do usuário intacta", open(os.path.join(KB, ".obsidian", "app.json")).read() == '{"userSetting": true}')
    check("kb: frontmatter nos arquivos gerados", open(os.path.join(KB, "global", "CONTEXT.md"), encoding="utf-8").read().startswith("---"))
    cfg = api("/api/obrain/config")
    bid = cfg["bases"][0]["id"]
    for path, pid in [(x["path"], n) for x, n in zip(cfg["projects"], ["charlote", "lowtax", "maia"])]:
        api("/api/obrain/associate", {"project_path": path, "base_id": bid, "project_id": pid, "title": pid})
    shot(page, "02-base-criada")

    # ── Brain da Charlote: streaming ao vivo ──
    goto_app(page)
    page.evaluate("localStorage.setItem('group-by-project','1')")
    page.reload(); page.wait_for_selector("#screens", timeout=30000); page.wait_for_timeout(1000)
    open_brain(page, "Charlote")
    page.fill("[data-testid=ob-input]", "meu codinome é Zebu [[SLOW 150]]")
    page.click("[data-testid=ob-send]")
    page.wait_for_selector("[data-testid=ob-cancel]", timeout=8000)
    check("streaming: botão cancelar visível durante a execução", True)
    page.wait_for_timeout(1500)
    part1 = page.locator("[data-testid=ob-msg-assistant] .ob-body").last.inner_text()
    page.wait_for_timeout(1500)
    part2 = page.locator("[data-testid=ob-msg-assistant] .ob-body").last.inner_text()
    check("streaming: texto cresce ao vivo", len(part2) > len(part1) > 0, f"{len(part1)}->{len(part2)}")
    shot(page, "03-streaming-ao-vivo")

    # ── segunda janela vê a MESMA execução ──
    pg2 = ctx.new_page()
    goto_app(pg2)
    pg2.evaluate("localStorage.setItem('group-by-project','1')")
    pg2.reload(); pg2.wait_for_selector("#screens", timeout=30000); pg2.wait_for_timeout(1000)
    open_brain(pg2, "Charlote")
    pg2.wait_for_selector("[data-testid=ob-cancel]", timeout=8000)
    check("2 janelas: a segunda vê a execução em andamento", pg2.is_visible("[data-testid=ob-cancel]"))
    check("2 janelas: botão enviar bloqueado na segunda", pg2.is_disabled("[data-testid=ob-send]"))
    shot(pg2, "04-segunda-janela-mesma-execucao")
    # recarregar no meio da execução não duplica nem trava
    pg2.reload(); pg2.wait_for_selector("#screens", timeout=30000); pg2.wait_for_timeout(1000)
    open_brain(pg2, "Charlote")
    check("reconexão: ainda vê a execução depois de recarregar", pg2.is_visible("[data-testid=ob-cancel]"))
    page.click("[data-testid=ob-cancel]")
    page.wait_for_selector("[data-testid=ob-cancel]", state="detached", timeout=15000)
    pg2.wait_for_selector("[data-testid=ob-cancel]", state="detached", timeout=15000)
    check("cancelar: ambas as janelas liberam", True)
    users = page.locator("[data-testid=ob-msg-user]").count()
    check("sem mensagem duplicada", users == 1 and pg2.locator("[data-testid=ob-msg-user]").count() == 1, f"{users}")
    note = page.locator("[data-testid=ob-status-note]").all_inner_texts()
    check("cancelar: resposta parcial preservada e rotulada", any("cancelada" in t or "parcial" in t for t in note), str(note))
    shot(page, "05-cancelado-parcial")

    # ── continuidade (sessão retomada) e janela 2 envia ──
    pg2.fill("[data-testid=ob-input]", "qual é meu codinome?")
    pg2.click("[data-testid=ob-send]")
    pg2.wait_for_function("document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= 2 && !document.querySelector('[data-testid=ob-cancel]') && !document.querySelector('.ob-caret')", timeout=30000)
    last = pg2.locator("[data-testid=ob-msg-assistant] .ob-body").last.inner_text()
    check("sessão: resposta lembra o codinome (continuidade)", "Zebu" in last, last[:120])
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= 2", timeout=15000)
    check("2 janelas: a primeira recebeu a resposta sem recarregar", "Zebu" in page.locator("[data-testid=ob-msg-assistant] .ob-body").last.inner_text())

    # ── aba Sessão / checkpoints ──
    page.click("[data-testid=ob-tab-session]")
    page.wait_for_selector("[data-testid=ob-session-info]")
    check("sessão: mostra sessão ativa e contagem", "turno" in page.inner_text("[data-testid=ob-session-info]"))
    page.click("[data-testid=ob-ck-create]")
    page.wait_for_selector("[data-testid=ob-ck]", timeout=30000)
    check("checkpoint: nasce como proposta (não validado)", "não validado" in page.inner_text("[data-testid=ob-ck]"))
    page.click("[data-testid=ob-ck-validate]")
    page.wait_for_selector("[data-testid=ob-ck-publish]", timeout=8000)
    page.once("dialog", lambda d: d.accept())
    page.click("[data-testid=ob-ck-publish]")
    page.wait_for_timeout(1000)
    ck_dir = os.path.join(KB, "projects", "charlote", "checkpoints")
    check("checkpoint: publicado como Markdown na base (sem commit)", any(f.endswith(".md") for f in os.listdir(ck_dir)), str(os.listdir(ck_dir)))
    page.fill("[data-testid=ob-ins-global]", "Numere os prompts de forma independente por projeto.")
    page.click("[data-testid=ob-ins-global-save]")
    page.wait_for_timeout(600)
    check("diretrizes: salvas", "Numere" in api("/api/obrain/instructions")["personal"])      # P10.1.10+: a diretriz "global" local é gravada como PESSOAL (vale para todos os Brains do usuário)
    shot(page, "06-aba-sessao-checkpoints")

    # ── sessão perdida: aviso e contexto restaurado ──
    sess_dir = os.path.join(A.data, "fakehome", "sessions")
    for f in os.listdir(sess_dir):
        os.unlink(os.path.join(sess_dir, f))
    page.click("[data-testid=ob-tab-chat]")
    page.fill("[data-testid=ob-input]", "qual é meu codinome?")
    page.click("[data-testid=ob-send]")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= 3 && !document.querySelector('[data-testid=ob-cancel]') && !document.querySelector('.ob-caret')", timeout=30000)
    try:
        page.wait_for_function("document.querySelector('[data-testid=ob-chat]').innerText.includes('sessão interna')", timeout=8000)
    except Exception:  # noqa: BLE001
        pass
    body = page.inner_text("[data-testid=ob-chat]")
    check("recuperação: usuário é avisado da sessão recriada", "sessão interna" in body)
    check("recuperação: contexto restaurado do histórico local", "Zebu" in page.locator("[data-testid=ob-msg-assistant] .ob-body").last.inner_text())
    shot(page, "07-sessao-perdida-recuperada")

    # ── edição externa (Obsidian) com o app aberto ──
    with open(os.path.join(KB, "projects", "charlote", "CONTEXT.md"), "a", encoding="utf-8") as f:
        f.write("\nFATO-SINTETICO editado no Obsidian com o Órbita aberto. Veja [[ARCHITECTURE]].\n")
    page.fill("[data-testid=ob-input]", "o que sabemos? FATO-SINTETICO")
    page.click("[data-testid=ob-send]")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= 4 && !document.querySelector('[data-testid=ob-cancel]') && !document.querySelector('.ob-caret')", timeout=30000)
    check("obsidian: edição externa entra no contexto sem reiniciar", "contexto recuperado" in page.locator("[data-testid=ob-msg-assistant] .ob-body").last.inner_text())

    # ── Brain Connect removido ──
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{A.port}/api/brain-connect?t={TOKEN}", timeout=10)
        gone = False
    except Exception as e:  # noqa: BLE001
        gone = getattr(e, "code", 0) in (404, 405)
    check("brain-connect: /api/brain-connect não existe mais", gone)
    check("brain-connect: sem painel/atalho antigo", not page.locator("[data-testid=brain-panel], [data-testid=more-brain-connect]").count())

    # ── mobile + tema claro ──
    m = b.new_context(viewport={"width": 390, "height": 800})
    mp = m.new_page()
    goto_app(mp)
    mp.evaluate("localStorage.setItem('group-by-project','1')")
    mp.reload(); mp.wait_for_selector("#screens", timeout=30000); mp.wait_for_timeout(1000)
    try:
        open_brain(mp, "Charlote")
        shot(mp, "08-mobile")
        check("mobile: Brain abre", mp.is_visible("[data-testid=ob-input]"))
    except Exception as e:  # noqa: BLE001
        check("mobile: Brain abre", False, str(e)[:100])
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
