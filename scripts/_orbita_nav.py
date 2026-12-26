"""Navegacao para os E2E antigos apos a barra por modo (P10.1.36 / rc41).

Antes: item `nav-brain` e lista `sb-brain` sempre visiveis na barra unica.
Agora: o alternador de modo (`mode-brain`) abre o ultimo Brain usado e a lista
`sb-brain` so aparece no modo Brain. Este helper so muda o CAMINHO de navegacao;
nenhuma asserção e alterada.
"""


def _drawer_if_needed(pg, sel):
    if pg.locator(sel).count() == 0:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
        pg.wait_for_timeout(500)


def ensure_brain_mode(pg):
    """Garante o modo Brain (lista de Brains visivel na barra/menu)."""
    if pg.locator("[data-testid=sb-brain]:visible").count():
        return
    _drawer_if_needed(pg, "[data-testid=mode-brain]:visible")
    mb = pg.locator("[data-testid=mode-brain]:visible")
    if mb.count():
        mb.first.click()
        pg.wait_for_timeout(600)
    if pg.locator("[data-testid=sb-brain]:visible").count() == 0:
        _drawer_if_needed(pg, "[data-testid=sb-brain]:visible")


def click_brain(pg, text=None, timeout=15000):
    """Clica no Brain `text` da lista (entrando no modo Brain antes, se preciso)."""
    ensure_brain_mode(pg)
    loc = pg.locator("[data-testid=sb-brain]:visible", has_text=text) if text else pg.locator("[data-testid=sb-brain]:visible")
    loc.first.click(timeout=timeout)
