"""Helpers de navegação compartilhados (extraídos de p101127_e2e.py)."""


def open_brain(pg, project, tab="chat"):
    pg.evaluate("p => localStorage.setItem('obrain_ui_v1', JSON.stringify({project: p, tab: 'chat', sbOpen: false, chosen: true}))", project)
    pg.reload()
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(800)
    NB = "[data-testid=mode-brain]:visible"
    if pg.locator(NB).count() == 0:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
        pg.wait_for_timeout(600)
    pg.locator(NB).first.click()
    try:
        pg.wait_for_selector("[data-testid=ob-picker]", timeout=3000)
        pg.locator("[data-testid=ob-picker-item]", has_text=project).click()
    except Exception:
        pass
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=15000)
    go_tab(pg, tab)


def go_tab(pg, tab):
    if tab == "chat":
        return
    t = pg.locator(f"[data-testid=ob-tab-{tab}]:visible")
    if t.count():
        t.first.click()
    else:
        pg.select_option("[data-testid=ob-tabs-select]:visible", tab)
    pg.wait_for_timeout(600)
