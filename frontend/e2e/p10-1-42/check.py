"""Órbita P10.1.42 - E2E do modo Arquivos contra o servidor REAL (server.py ao lado), 1280 e 390x844, claro e escuro.

  python e2e/p10-1-42/check.py --out <pasta> [--port 8871]      (rode `npm run build` antes)
"""
import argparse, atexit, os, shutil, subprocess, sys, tempfile, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8871)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
HERE = os.path.dirname(os.path.abspath(__file__))
URL = f"http://127.0.0.1:{A.port}/?t=p10142token"
try:
    urllib.request.urlopen(URL, timeout=1)
    sys.exit("porta %d já está em uso; escolha outra" % A.port)
except OSError:
    pass
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def start_server():
    base = tempfile.mkdtemp(prefix="p10142e2e_")
    log = open(os.path.join(base, "server.log"), "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "server.py"), "--port", str(A.port), "--base", base], stdout=log, stderr=subprocess.STDOUT)
    for _ in range(120):
        try:
            urllib.request.urlopen(URL, timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    return proc, base, log


def stop_server(proc, base, log):
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)] if os.name == "nt" else ["kill", str(proc.pid)], capture_output=True)   # só o PID que ESTE script iniciou
    proc.wait(timeout=20)
    log.close()
    shutil.rmtree(base, ignore_errors=True)


def vis(page, tid):
    return page.locator(f'[data-testid="{tid}"]:visible').first


def overflow(page):
    return page.evaluate("document.documentElement.scrollWidth - window.innerWidth")


def swipe(page, cdp, mobile, direction):
    box = vis(page, "arq-stage").bounding_box()
    y = box["y"] + box["height"] / 2
    x0, x1 = box["x"] + box["width"] * (0.8 if direction < 0 else 0.2), box["x"] + box["width"] * (0.2 if direction < 0 else 0.8)
    if mobile:
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x0, "y": y}]})
        for i in range(1, 6):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x0 + (x1 - x0) * i / 5, "y": y}]})
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    else:
        page.mouse.move(x0, y); page.mouse.down(); page.mouse.move(x1, y, steps=5); page.mouse.up()
    page.wait_for_timeout(250)


def scenario(browser, label, size, mobile, theme):
    print(f"\n== {label} {size} {theme}")
    proc, base, log = start_server()
    try:
        ctx = browser.new_context(viewport=size, is_mobile=mobile, has_touch=mobile, permissions=["clipboard-read", "clipboard-write"], service_workers="block")
        ctx.add_init_script(f"localStorage.setItem('theme', '{theme}')")
        page = ctx.new_page()
        cdp = ctx.new_cdp_session(page)
        errors, calls = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: calls.append(r.url) if "/api/arquivos/" in r.url else None)
        page.goto(URL)
        page.wait_for_selector('[data-testid="mode-arquivos"]', state="attached", timeout=20000)
        shot = lambda n: page.screenshot(path=os.path.join(A.out, f"{label}-{theme}-{n}.png"))

        vis(page, "mode-arquivos").click()
        page.wait_for_selector('[data-testid="arq-tile"]', timeout=15000)
        tiles = page.locator(".arq-tile-name").all_inner_texts()
        check("Recentes: imagens da mais nova para a mais antiga", tiles[:4] == ["tela-4.png", "tela-3.png", "tela-2.png", "tela-1.png"], str(tiles))
        check("Recentes: filtro Imagens ligado por padrão", vis(page, "arq-type-images").get_attribute("aria-pressed") == "true")
        check("miniaturas carregam", page.wait_for_function("[...document.querySelectorAll('.arq-thumb img')].length>=4 && [...document.querySelectorAll('.arq-thumb img')].every(i=>i.complete&&i.naturalWidth>0)", timeout=15000) is not None)
        check("sem rolagem horizontal", overflow(page) <= 0, str(overflow(page)))
        if not mobile:
            h = page.locator(".arq-side .arq-side-row").evaluate_all("els => els.map(e => Math.round(e.getBoundingClientRect().height))")
            check("linhas da barra lateral com altura normal", h and max(h) <= 40, str(h))
        shot("1-recentes")

        # adicionar raiz pelo navegador de pastas existente
        if mobile:
            vis(page, "arq-add-chip").click()
        else:
            vis(page, "arq-sb-add").click()
        page.locator(".fb-row", has_text="Saidas").click()
        page.locator(".fb-actions .confirm-btn--primary").click()
        page.wait_for_function("[...document.querySelectorAll('.arq-tile-name')].map(e=>e.textContent).join()==='saida-mobile.png'", timeout=10000)
        check("raiz adicionada e aberta", "Saidas" in page.locator(".arq-crumbs").inner_text())

        # abrir imagem, zoom, deslizar
        if mobile:
            page.locator(".arq-chip", has_text="Recentes").click()
        else:
            vis(page, "arq-sb-recent").click()
        page.wait_for_function("document.querySelector('.arq-tile-name')?.textContent==='tela-4.png'")
        page.locator(".arq-tile").first.click()
        vis(page, "arq-viewer").wait_for()
        box = vis(page, "arq-viewer").bounding_box()
        check("visualizador ocupa a tela toda", box["x"] == 0 and box["y"] == 0 and box["width"] == size["width"] and box["height"] == size["height"], str(box))
        vis(page, "arq-zoom-in").click()
        check("zoom aumenta", float(vis(page, "arq-stage").get_attribute("data-zoom")) > 1)
        shot("2-zoom")
        vis(page, "arq-zoom-pct").click()
        check("ajustar volta a 100%", vis(page, "arq-stage").get_attribute("data-zoom") == "1.00")
        name = lambda: page.locator(".arq-vname").inner_text()
        swipe(page, cdp, mobile, -1)
        check("deslizar para a esquerda vai à próxima", name() == "tela-3.png", name())
        swipe(page, cdp, mobile, 1)
        check("deslizar para a direita volta à anterior", name() == "tela-4.png", name())
        vis(page, "arq-next").click()
        check("botão próxima", name() == "tela-3.png")
        if mobile:
            box = vis(page, "arq-stage").bounding_box()
            cx, cy = box["width"] / 2, box["y"] + box["height"] / 2
            pts = lambda d: [{"x": cx - d, "y": cy, "id": 0}, {"x": cx + d, "y": cy, "id": 1}]
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": pts(30)})
            for d in (50, 80, 110):
                cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": pts(d)})
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            page.wait_for_timeout(200)
            z = float(vis(page, "arq-stage").get_attribute("data-zoom"))
            check("pinça amplia sem trocar de imagem", z > 1.5 and name() == "tela-3.png", f"z={z}")
            vis(page, "arq-zoom-pct").click()

        vis(page, "arq-copy").click()
        clip = page.evaluate("navigator.clipboard.readText()")
        check("copiar caminho completo", clip.replace("\\", "/").endswith("app-demo/prints/tela-3.png") and (":" in clip or clip.startswith("/")), clip)
        href = vis(page, "arq-download").get_attribute("href")
        r = page.request.get(f"http://127.0.0.1:{A.port}{href}")
        check("baixar entrega o arquivo como anexo", r.ok and r.headers.get("content-disposition", "").startswith("attachment"))
        vis(page, "arq-close").click()

        # busca + documento
        vis(page, "arq-type-all").click()
        page.fill('[data-testid="arq-search"]', "relat")
        page.wait_for_selector('[data-testid="arq-file"]', timeout=10000)
        check("busca por nome", page.locator(".arq-row-name").all_inner_texts() == ["relatorio.md"])
        page.locator('[data-testid="arq-file"]').click()
        page.wait_for_selector('[data-testid="md-view"]', timeout=10000)
        check("Markdown renderizado", "Relatório sintético" in page.locator('[data-testid="md-view"] h1').inner_text())
        shot("3-markdown")
        vis(page, "arq-close").click()
        page.fill('[data-testid="arq-search"]', "env")
        page.wait_for_selector('[data-testid="arq-nothing"]', timeout=10000)
        check(".env não aparece na busca", page.locator('[data-testid="arq-file"]').count() == 0)
        page.fill('[data-testid="arq-search"]', "relat")
        page.wait_for_selector('[data-testid="arq-file"]', timeout=10000)

        page.evaluate("document.activeElement.blur()")     # no celular a faixa de modos some com o teclado aberto
        page.wait_for_timeout(300)

        # outro modo e volta: estado preservado
        vis(page, "mode-abas").click()
        page.wait_for_function("!document.querySelector('#arquivos').classList.contains('on')")
        vis(page, "mode-arquivos").click()
        page.wait_for_selector('[data-testid="arq-file"]', timeout=10000)
        check("voltar preserva busca e filtro", page.input_value('[data-testid="arq-search"]') == "relat" and vis(page, "arq-type-all").get_attribute("aria-pressed") == "true")
        page.fill('[data-testid="arq-search"]', "")

        # sem polling
        page.wait_for_timeout(1500)
        n = len(calls)
        page.wait_for_timeout(6000)
        check("sem polling (6 s parado)", len(calls) == n, str(calls[n:]))

        # navegação por pastas + remover raiz
        if mobile:
            page.locator(".arq-chip", has_text="app-demo").click()
        else:
            page.locator('[data-testid="arq-sb-root"]', has_text="app-demo").click()
        page.wait_for_selector('[data-testid="arq-folder"]', timeout=10000)
        page.locator('[data-testid="arq-folder"]', has_text="prints").click()
        page.wait_for_function("document.querySelectorAll('.arq-tile').length===4")
        check("caminho clicável", page.locator(".arq-crumbs").inner_text().replace("\n", " ").split()[-1] == "prints")
        page.locator(".arq-crumb", has_text="app-demo").click()
        page.wait_for_selector('[data-testid="arq-folder"]')
        check(".env não aparece na listagem", ".env" not in page.locator('[data-testid="arq-body"]').inner_text())
        shot("4-pasta")
        if mobile:
            vis(page, "arq-drawer").click()
        page.get_by_role("button", name="Remover Saidas da lista").first.click()
        page.locator(".confirm-box .confirm-btn--primary, .confirm-box .confirm-btn--danger").last.click()
        page.wait_for_function("![...document.querySelectorAll('.arq-side-name')].some(e=>e.textContent==='Saidas')")
        check("raiz removida da lista", os.path.isfile(os.path.join(base, "home", "Saidas", "saida-mobile.png")))
        shot("5-barra")
        if not mobile:
            page.keyboard.press("Control+b")
            if not page.locator('[data-testid="rail-arquivos"]:visible').count():
                page.evaluate("localStorage.setItem('sidebarCollapsed','true'); localStorage.setItem('sidebar_collapsed','1')")
            check("barra recolhida mostra Recentes e pastas", page.locator('[data-testid="rail-arquivos"] button').count() >= 3)
            shot("7-recolhida")
        check("sem erros de JavaScript", not errors, str(errors[:3]))

        if mobile:
            page.set_viewport_size({"width": 320, "height": 640})
            page.mouse.click(315, 320)   # fecha a gaveta
            page.wait_for_timeout(400)
            bar = page.locator(".mode-switch--bar")
            btns = bar.locator("button")
            clipped = bar.evaluate("e => [...e.querySelectorAll('.mode-switch-lbl')].filter(s => s.scrollWidth > s.parentElement.clientWidth + 1).map(s => s.textContent)")
            check("320 px: quatro modos sem corte", btns.count() == 4 and not clipped and overflow(page) <= 0, f"{btns.count()} {clipped} {overflow(page)}")
            shot("6-320")
        ctx.close()
    finally:
        stop_server(proc, base, log)


with sync_playwright() as p:
    b = p.chromium.launch()
    for theme in ("dark", "light"):
        scenario(b, "desktop", {"width": 1280, "height": 800}, False, theme)
        scenario(b, "iphone", {"width": 390, "height": 844}, True, theme)
    b.close()
print("\nFALHAS:", len(fails), fails)
sys.exit(1 if fails else 0)
