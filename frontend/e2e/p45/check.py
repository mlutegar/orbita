"""P45 - aba Arquivos: visualizadores (png, md, pdf, py, csv grande, log grande, svg, html, audio), arquivo bloqueado,
miniatura que falha, "Arquivos gerados", atualizacao automatica, celular (arvore -> visualizador -> voltar).

  python e2e/p45/check.py --out <pasta> [--root <frontend>] [--port 5199]

A API e mockada (sem Claude, sem servidor); so o frontend roda (vite). Os endpoints /api/pf/* usam o MESMO
modulo Python do servidor (cw/projectfiles.py) sobre uma pasta temporaria, entao tipos, limites e bloqueios sao reais.
"""
import argparse, json, os, re, shutil, struct, subprocess, sys, tempfile, time, urllib.parse, urllib.request, wave, zlib
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))
from playwright.sync_api import sync_playwright
from cw import projectfiles as pf

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5199)
ap.add_argument("--before", action="store_true", help="so os prints do estado ANTERIOR (use --root apontando para o frontend antigo)")
ap.add_argument("--only", default="", help="so estas combinacoes, ex.: 390-dark,1280-light")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
VITE_CMD = f"npx vite preview --outDir {os.environ['ORBITA_PREVIEW_DIR']} --port" if os.environ.get("ORBITA_PREVIEW_DIR") else "npx vite --port"   # P64: build real (producao)
vite = subprocess.Popen(f"{VITE_CMD} {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True,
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
    pg.screenshot(path=os.path.join(A.out, f"{name}.png"))


# ───────────────────────────── projeto de teste (arquivos de verdade) ─────────────────────────────
WORK = tempfile.mkdtemp(prefix="orbita-p45-")
PROJ = os.path.join(WORK, "projeto-alfa")
OTHER = os.path.join(WORK, "projeto-beta")
SECRET = os.path.join(WORK, "segredo.txt")


def png(path, w, h, fn):
    raw = b"".join(b"\x00" + b"".join(bytes(fn(x, y, w, h)) for x in range(w)) for y in range(h))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def circle(color):
    def f(x, y, w, h):
        d = ((x - w / 2) ** 2 + (y - h / 2) ** 2) ** 0.5
        return (*color, 255) if d < min(w, h) / 2.4 else (0, 0, 0, 0)      # fora do circulo: transparente
    return f


def build_pdf(path):
    pages = ["Pagina um do relatorio Orbita", "Segunda pagina com a palavra alvoZ unica"]
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>"]
    objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 7 0 R >> >> >>")
    t1 = f"BT /F1 24 Tf 60 760 Td ({pages[0]}) Tj ET".encode()
    objs.append(b"<< /Length %d >>\nstream\n" % len(t1) + t1 + b"\nendstream")
    objs.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 6 0 R /Resources << /Font << /F1 7 0 R >> >> >>")
    t2 = f"BT /F1 24 Tf 60 760 Td ({pages[1]}) Tj ET".encode()
    objs.append(b"<< /Length %d >>\nstream\n" % len(t2) + t2 + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    x = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offs)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)
    open(path, "wb").write(out)


def build_project():
    for d in ("imgs/sub", "docs", "data", "src", "logs", "media", "node_modules/x", ".git", "venv", "__pycache__"):
        os.makedirs(os.path.join(PROJ, d), exist_ok=True)
    os.makedirs(OTHER, exist_ok=True)
    W = lambda rel, txt: open(os.path.join(PROJ, rel), "w", encoding="utf-8", newline="\n").write(txt)
    png(os.path.join(PROJ, "imgs/n1.png"), 320, 200, circle((124, 58, 237)))
    png(os.path.join(PROJ, "imgs/n2.png"), 200, 320, circle((34, 197, 94)))
    png(os.path.join(PROJ, "imgs/sub/n5.png"), 120, 120, circle((239, 68, 68)))
    open(os.path.join(PROJ, "imgs/quebrada.png"), "wb").write(b"\x89PNG\r\n\x1a\nnao e uma imagem de verdade")
    W("imgs/logo.svg", "<svg xmlns='http://www.w3.org/2000/svg' width='120' height='80'><script>window.__SVG_XSS=1;parent.__SVG_XSS=1;alert('xss')</script><rect width='120' height='80' fill='#f59e0b'/></svg>")
    W("docs/README.md", "# Projeto Alfa\n\nTexto **forte** com `codigo inline` e link para [guia](GUIA.md).\n\n| Coluna | Valor |\n|---|---|\n| a | 1 |\n| b | 2 |\n\n```python\ndef ola():\n    return 'mundo'\n```\n\n![logo](../imgs/n1.png)\n")
    W("docs/GUIA.md", "# Guia\n\nOutro arquivo markdown.\n")
    build_pdf(os.path.join(PROJ, "docs/relatorio.pdf"))
    W("src/app.py", "".join(f"def funcao_{i}(x):\n    return x * {i}  # linha comprida " + "z" * 90 + "\n\n" for i in range(40)))
    W("data/vendas.csv", "id,produto,valor\n" + "".join(f"{i},produto {i},{i * 1.5:.2f}\n" for i in range(1, 30001)))
    W("data/pequeno.csv", "nome,idade\nAna,30\nBeto,41\n")
    W("logs/enorme.log", "".join(f"2026-12-02 10:00:{i % 60:02d} INFO linha de log numero {i:08d} " + "x" * 40 + "\n" for i in range(75000)))
    W("page.html", "<html><body><h1 id='t'>Pagina</h1><script>parent.__HTML_XSS=1;document.title='x'</script></body></html>")
    W("live.txt", "versao 1\n")
    W("node_modules/x/i.js", "1")
    W(".git/config", "[core]")
    with wave.open(os.path.join(PROJ, "media/tom.wav"), "wb") as wv:
        wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(8000)
        wv.writeframes(b"".join(struct.pack("<h", int(8000 * ((i // 20) % 2 - .5))) for i in range(8000)))
    shutil.make_archive(os.path.join(PROJ, "docs/pacote"), "zip", os.path.join(PROJ, "docs"))
    open(os.path.join(PROJ, "docs/planilha.xlsx"), "wb").write(b"PK\x03\x04" + b"\x00" * 200)
    open(SECRET, "w").write("TOP SECRET")
    W("docs/lixo.bin", "")
    open(os.path.join(PROJ, "docs/lixo.bin"), "wb").write(b"\x00\x01\x02" * 50)


build_project()
OLD_CHUNK = pf.TEXT_FULL_MAX


# ───────────────────────────── dados simulados ─────────────────────────────
def tab(key, name, path, **kw):
    t = {"key": key, "path": path, "name": name, "items": [], "busy": False, "ports": [], "plan": False,
         "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": kw.pop("project_name", ""), "folder_name": kw.pop("folder_name", "")}
    t.update(kw)
    return t


TABS = [tab("k1", "alfa", PROJ, project_name="Alfa", folder_name="projeto-alfa"), tab("k2", "beta", OTHER, project_name="Beta")]
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5",
         "session_usd": 0, "total_usd": 0, "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "",
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"}, "contexts": {}, "session_contexts": {}, "closed_tabs": []}
GEN = ("Gerei os arquivos do projeto.\n\nEm imgs/:\n- n1.png\n- n2.png\n- n3.png\n- n5.png\n- quebrada.png\n\n"
       "Também: docs/relatorio.pdf, docs/README.md e data/vendas.csv.\n\nVeja `docs/README.md` e `src/app.py` para detalhes, mas `nao/existe.py` é só exemplo.")
ITEMS = [{"type": "user", "id": "u1", "seq": 1, "text": "gere os arquivos", "ts": 1764600001},
         {"type": "assistant", "id": "a1", "seq": 2, "text": GEN, "ts": 1764600002}]
LOAD = dict(TABS[0], type="load", items=ITEMS, edits=[])
EVENTS = [HELLO, LOAD, dict(TABS[1], type="load", items=[], edits=[])]
CALLS = []

import http.server, queue, socketserver, threading


class Hub:
    def __init__(self):
        self.q = queue.Queue(); self.initial = []; self.gen = 0


HUB = Hub()


class SSEHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _w(self, txt):
        self.wfile.write(txt.encode("utf-8")); self.wfile.flush()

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
                        self._w(": ka" + chr(10) + chr(10)); last = time.time()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB_PORT = A.port + 1000
_srv = _Srv(("127.0.0.1", HUB_PORT), SSEHandler)
threading.Thread(target=_srv.serve_forever, daemon=True).start()
ME = {"db_enabled": True, "id": 1, "email": "michel@exemplo.com", "name": "Michel", "is_admin": True}


def pf_api(route, path, q, desktop):
    """Mesma regra do servidor: valida o projeto, normaliza o caminho, bloqueia saida da pasta."""
    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o), headers={"Cache-Control": "no-store"})
    g = lambda k, d="": (q.get(k) or [d])[0]
    try:
        if path == "/api/pf/locate":
            hit = pf.locate(g("path"), [PROJ, OTHER], [])
            return J({"project": hit[0], "rel": hit[1], "name": os.path.basename(hit[1])}) if hit else J({"error": "fora das pastas permitidas"}, 403)
        root = pf.validate_project(g("project"), [PROJ, OTHER], [])
        what = path.rsplit("/", 1)[-1]
        if what == "tree":
            return J(dict(pf.list_dir(root, g("dir"), g("hidden") == "1"), project=root))
        if what == "search":
            return J(pf.search(root, g("q"), g("hidden") == "1"))
        if what == "info":
            return J(dict(pf.file_info(root, g("path")), desktop=desktop))
        if what == "text":
            return J(pf.read_text(root, g("path"), g("offset", "0"), g("length") or None))
        if what == "raw":
            real = pf.safe_join(root, g("path"))
            if not os.path.isfile(real):
                return J({"error": "arquivo nao encontrado"}, 404)
            h = pf.raw_headers(real, download=g("dl") == "1")
            h["Content-Type"] = pf.mime_of(real)
            return route.fulfill(status=200, body=open(real, "rb").read(), headers=h)
        if what == "desktop":
            CALLS.append(("desktop", json.loads(route.request.post_data or "{}")))
            return J({"ok": True})
    except pf.PathDenied as e:
        return J({"error": str(e)}, e.status)
    return J({}, 404)


def new_page(b, w, h, mobile, theme="dark", init=""):
    ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=mobile, is_mobile=mobile, device_scale_factor=1, accept_downloads=True)
    if os.environ.get("ORBITA_BREAK_WORKER"):   # P64: simula o pdf.worker .mjs falhando (MIME errado / cache antigo)
        ctx.route(re.compile(r"pdf\.worker\.min(-[\w-]+)?\.mjs(\?(?!url).*)?$"), lambda r: r.abort())
    # P10.1.43: preferencia de teste "Abrir Abas" (o padrao do app e' a tela inicial)
    ctx.add_init_script(f"try{{localStorage.setItem('theme','{theme}');localStorage.setItem('orbita_start_pref:{ME['id']}','abas')}}catch(e){{}};{init}")
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("dialog", lambda d: (errs.append("DIALOG:" + d.message), d.dismiss()))
    CALLS.clear()
    HUB.gen += 1
    while not HUB.q.empty():
        HUB.q.get_nowait()
    HUB.initial = EVENTS
    desktop = not mobile

    def handler(route):
        url = route.request.url
        path = url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)

        def J(o, st=200):
            return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
        if path == "/api/events":
            return route.continue_(url=f"http://127.0.0.1:{HUB_PORT}/events")
        if path.startswith("/api/pf/"):
            return pf_api(route, path, q, desktop)
        if path == "/api/download":     # rota antiga (usada no estado "antes")
            real = os.path.join(PROJ, (q.get("path") or [""])[0])
            if os.path.isfile(real):
                return route.fulfill(status=200, body=open(real, "rb").read(), content_type="image/png")
            return J({"error": "arquivo nao encontrado"}, 404)
        if path == "/api/file_exists":
            return J({"exists": os.path.isfile(os.path.join(PROJ, (q.get("path") or [""])[0]))})
        if path == "/api/auth/me":
            return J(ME)
        if path == "/api/projects":
            return J({"folders": [], "quick": [], "default_parent": WORK, "scan_roots": [WORK], "roots_setup": {"needed": False, "suggestions": []}})
        if path == "/api/models":
            return J({"claude": {"models": []}})
        if path == "/api/config":
            return J({"backend": "claude", "auto_aprovar": "perguntar", "quick_prompt_cards": []})
        if path == "/api/quick_prompts":
            return J({"cards": []})
        if path == "/api/default_model":
            return J({"model": "claude-sonnet-5-5"})
        if path in ("/api/bg_tasks/all",):
            return J({"tabs": []})
        if path == "/api/bg_tasks":
            return J({"tasks": [], "waiting": None})
        if path == "/api/update/status":
            return J({"supported": False})
        if path == "/api/telegram/status":
            return J({"enabled": False})
        return J({}, 404)
    pg.route("**/api/**", handler)
    pg.goto(BASE)
    pg.wait_for_selector(".scr.on", state="attached", timeout=30000)
    pg.wait_for_timeout(1500)
    return ctx, pg, errs


def click_text(pg, rx):
    return pg.evaluate("""(rx) => { const re = new RegExp(rx, 'i');
        const b = [...document.querySelectorAll('button, [role=menuitem], a')].find(x => x.offsetParent !== null && re.test((x.getAttribute('aria-label')||'') + ' ' + (x.title||'') + ' ' + (x.textContent||'')));
        if (b) b.click(); return !!b; }""", rx)


def screen(pg):
    return pg.evaluate("(document.querySelector('.scr.on')||{}).id")


def open_file(pg, rel, mob):
    """Abre um arquivo pela arvore (busca pelo nome), como o usuario faria."""
    name = rel.split("/")[-1]
    if mob and pg.locator("[data-testid=project-files][data-view=viewer]").count():
        pg.locator("[data-testid=pf-back]").click()
        pg.wait_for_timeout(250)
    box = pg.locator("[data-testid=tree-search]")
    box.fill(name)
    pg.wait_for_timeout(700)
    pg.locator(f".pf-row[data-rel='{rel}']").first.click()
    pg.wait_for_timeout(900)
    if mob:
        pass


def open_files_tab_via_menu(pg, mob):
    """Sidebar > menu da aba > Abrir arquivos."""
    if mob:
        if not pg.locator("[data-tab-key='k1']:visible").count():
            click_text(pg, "Abrir barra lateral")
            pg.wait_for_timeout(600)
        pg.locator("[data-tab-key='k1']:visible button[title='Opções da aba']").first.click()
        pg.wait_for_timeout(400)
    else:
        pg.locator("[data-tab-key='k1']:visible").first.click(button="right")
        pg.wait_for_timeout(400)
    ok = click_text(pg, "Abrir arquivos")
    pg.wait_for_timeout(1200)
    return ok


COMBOS = ((390, 844, True, "dark"), (390, 844, True, "light"), (1280, 800, False, "dark"), (1280, 800, False, "light"))


def main_before(b):
    for (w, h, mob, theme) in ((390, 844, True, "dark"), (1280, 800, False, "light")):
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        pg.wait_for_selector("#entry", timeout=8000)
        pg.wait_for_timeout(3000)
        pg.evaluate("document.querySelector('.msg-mentioned-files')?.scrollIntoView({block:'center'})")
        pg.wait_for_timeout(600)
        shot(pg, f"ANTES-gerados-{w}-{theme}")
        ctx.close()


def main(b):
    if A.before:
        return main_before(b)
    for (w, h, mob, theme) in COMBOS:
        tag = f"{w}-{theme}"
        if A.only and tag not in A.only.split(","):
            continue
        full = (w == 1280 and theme == "dark") or (w == 390 and theme == "dark")
        ctx, pg, errs = new_page(b, w, h, mob, theme)
        pg.wait_for_selector("#entry", timeout=8000)

        # ── "Arquivos gerados" no chat ──
        pg.wait_for_selector("[data-testid=generated-files]", timeout=8000)
        pg.wait_for_timeout(1500)
        rows = pg.locator("[data-testid=gf-row]")
        check(f"{tag} gerados: 5 linhas e 'ver todos (8)'", rows.count() == 5 and "ver todos (8)" in pg.locator("[data-testid=gf-all]").inner_text(), f"{rows.count()}")
        shot(pg, f"gerados-{tag}")
        thumbs_ok = pg.evaluate("[...document.querySelectorAll('[data-testid=gf-thumb]')].every(i => i.complete && i.naturalWidth > 0)")
        check(f"{tag} gerados: miniaturas que aparecem estao carregadas (nenhuma imagem quebrada)", thumbs_ok)
        n1r = pg.locator("[data-testid=gf-row]", has_text="n1.png")
        check(f"{tag} gerados: 'n1.png' (so o nome, sem '- ') resolvido", n1r.count() == 1 and "- n1.png" not in n1r.inner_text() and "não encontrado" not in n1r.inner_text(), n1r.all_inner_texts().__str__())
        pg.locator("[data-testid=gf-all]").click()
        pg.wait_for_timeout(1800)
        rows = pg.locator("[data-testid=gf-row]")
        n3 = pg.locator("[data-testid=gf-row]", has_text="n3.png")
        check(f"{tag} gerados: arquivo inexistente (n3.png) vira icone + 'nao encontrado', sem quadro quebrado", n3.count() == 1 and "não encontrado" in n3.inner_text() and n3.locator("img").count() == 0)
        bad = pg.locator("[data-testid=gf-row]", has_text="quebrada.png")
        pg.wait_for_function("document.querySelector('[data-testid=gf-thumb-fallback]')", timeout=6000)
        check(f"{tag} gerados: PNG corrompido cai no icone de imagem (miniatura que falha)", bad.locator("[data-testid=gf-thumb-fallback]").count() == 1 and bad.locator("[data-testid=gf-thumb]").count() == 0)
        n5 = pg.locator("[data-testid=gf-row]", has_text="n5.png")
        check(f"{tag} gerados: nome solto achado por busca na pasta certa (imgs/sub)", n5.count() == 1 and "não encontrado" not in n5.inner_text() and "imgs/sub" in n5.inner_text(), n5.inner_text() if n5.count() else "")
        check(f"{tag} gerados: sem emoji", not re.search("[\U0001F000-\U0001FAFF]", pg.locator("[data-testid=generated-files]").inner_text()))
        shot(pg, f"gerados-todos-{tag}")
        # links de caminho no texto do Claude
        check(f"{tag} links: `docs/README.md` (existe) vira link; `nao/existe.py` continua texto", pg.locator("[data-testid=path-link]", has_text="docs/README.md").count() == 1 and pg.locator("code", has_text="nao/existe.py").locator("xpath=self::*[@data-testid='path-link']").count() == 0)

        # clique no nome abre a aba Arquivos ja no arquivo
        pg.locator("[data-testid=gf-row]", has_text="relatorio.pdf").locator(".gf-main").click()
        pg.wait_for_selector("[data-testid=project-files]", timeout=8000)
        pg.wait_for_timeout(1500)
        check(f"{tag} abrir: clique no nome leva para a aba Arquivos", screen(pg) == "files")
        check(f"{tag} abrir: titulo 'Arquivos · Alfa'", "Arquivos · Alfa" in pg.locator("[data-testid=project-files]").inner_text() or mob)
        # ── PDF ──
        pg.wait_for_selector("[data-testid=pdf-page]", timeout=15000)
        pg.wait_for_function("document.querySelectorAll('.pf-pdf-page canvas').length >= 1", timeout=15000)
        pg.wait_for_timeout(1500)
        if os.environ.get("ORBITA_BREAK_WORKER"):
            pg.wait_for_timeout(1000); check(f"{tag} pdf sem worker: abre com aviso discreto", pg.locator("[data-testid=pdf-noworker]").count() == 1)
        check(f"{tag} pdf: 2 paginas", "/ 2" in pg.locator("[data-testid=pdf-page]").inner_text(), pg.locator("[data-testid=pdf-page]").inner_text())
        z0 = pg.locator("[data-testid=pdf-zoom]").inner_text()
        pg.locator("button[aria-label='Aumentar zoom']").click()
        pg.wait_for_timeout(500)
        check(f"{tag} pdf: zoom muda", pg.locator("[data-testid=pdf-zoom]").inner_text() != z0, f"{z0} -> {pg.locator('[data-testid=pdf-zoom]').inner_text()}")
        pg.locator("button[aria-label='Buscar no PDF']").click()
        pg.locator(".pf-pdf-search input").fill("alvoZ")
        pg.wait_for_timeout(1500)
        check(f"{tag} pdf: busca acha a palavra na pagina 2", "1/1" in pg.locator("[data-testid=pdf-matches]").inner_text() and "2 / 2" in pg.locator("[data-testid=pdf-page]").inner_text(), pg.locator("[data-testid=pdf-matches]").inner_text() + "|" + pg.locator("[data-testid=pdf-page]").inner_text())
        shot(pg, f"pdf-{tag}")

        # ── imagens ──
        open_file(pg, "imgs/n1.png", mob)
        pg.wait_for_selector(".pf-img-el", timeout=8000)
        pg.wait_for_timeout(600)
        check(f"{tag} imagem: abre com 'Ajustar' e mostra dimensoes", "320×200" in pg.locator(".pf-img-dim").inner_text())
        bg = pg.evaluate("getComputedStyle(document.querySelector('.pf-img-stage')).backgroundImage")
        check(f"{tag} imagem: fundo xadrez para transparencia", "linear-gradient" in bg)
        pg.locator(".pf-img-bar button", has_text="100%").click()
        pg.wait_for_timeout(300)
        check(f"{tag} imagem: tamanho real = 100%", pg.locator("[data-testid=img-zoom]").inner_text() == "100%")
        pg.locator("button[aria-label='Aumentar zoom']").click()
        pg.wait_for_timeout(300)
        z = pg.locator("[data-testid=img-zoom]").inner_text()
        check(f"{tag} imagem: zoom aumenta ({z})", z != "100%" and int(z[:-1]) > 100)
        pg.locator(".pf-img-bar button", has_text="Ajustar").click()
        pg.wait_for_timeout(300)
        shot(pg, f"imagem-{tag}")
        first = pg.locator(".pf-vname").inner_text()
        pg.locator("button[aria-label='Próxima imagem']").click()
        pg.wait_for_timeout(900)
        check(f"{tag} imagem: setas navegam entre imagens da pasta ({first} -> {pg.locator('.pf-vname').inner_text()})", pg.locator(".pf-vname").inner_text() != first)
        # svg com script: nunca executa
        open_file(pg, "imgs/logo.svg", mob)
        pg.wait_for_selector(".pf-img-el", timeout=8000)
        pg.wait_for_timeout(800)
        xss = pg.evaluate("!!window.__SVG_XSS")
        check(f"{tag} svg: script do SVG NAO executa no contexto do Orbita", not xss and not [e for e in errs if e.startswith("DIALOG")])
        shot(pg, f"svg-{tag}")

        # ── markdown ──
        open_file(pg, "docs/README.md", mob)
        pg.wait_for_selector("[data-testid=md-view]", timeout=8000)
        pg.wait_for_timeout(1000)
        md = pg.locator("[data-testid=md-view]")
        check(f"{tag} markdown: renderiza titulo, tabela e codigo", md.locator("h1").count() == 1 and md.locator("table").count() == 1 and md.locator(".md-codeblock").count() == 1)
        check(f"{tag} markdown: imagem relativa (../imgs/n1.png) carrega", pg.evaluate("[...document.querySelectorAll('[data-testid=md-view] img')].every(i => i.complete && i.naturalWidth > 0)") and md.locator("img").count() == 1)
        shot(pg, f"markdown-{tag}")
        pg.locator(".pf-seg button", has_text="Fonte").click()
        pg.wait_for_timeout(700)
        cv = pg.locator("[data-testid=code-view]")
        check(f"{tag} markdown: alterna para a fonte", cv.count() == 1 and "Coluna" in cv.inner_text(), (cv.inner_text()[:80] if cv.count() else "sem code-view"))
        pg.locator(".pf-seg button", has_text="Renderizado").click()
        md.locator("a", has_text="guia").click()
        pg.wait_for_timeout(1000)
        check(f"{tag} markdown: link relativo abre outro arquivo na mesma aba", pg.locator(".pf-vname").inner_text() == "GUIA.md")

        # ── python (realce + numeros de linha + quebra) ──
        open_file(pg, "src/app.py", mob)
        pg.wait_for_selector("[data-testid=code-view]", timeout=8000)
        pg.wait_for_timeout(1200)
        code = pg.locator("[data-testid=code-view]")
        check(f"{tag} codigo: realce de sintaxe e numeros de linha", code.locator(".token").count() > 10 and code.locator(".linenumber, .react-syntax-highlighter-line-number").count() > 5, f"tokens={code.locator('.token').count()}")
        sw0 = pg.evaluate("document.querySelector('.pf-code').scrollWidth > document.querySelector('.pf-code').clientWidth + 5")
        pg.locator(".pf-btn", has_text="Quebra").click()
        pg.wait_for_timeout(500)
        sw1 = pg.evaluate("document.querySelector('.pf-code').scrollWidth > document.querySelector('.pf-code').clientWidth + 5")
        check(f"{tag} codigo: 'Quebra' elimina a rolagem horizontal ({sw0} -> {sw1})", sw0 and not sw1)
        shot(pg, f"codigo-{tag}")
        # copiar caminho / conteudo / mencionar no chat
        pg.locator("[data-testid=act-copy-path]").click()
        pg.wait_for_timeout(400)
        check(f"{tag} acoes: botoes de copiar, baixar e mencionar existem", pg.locator("[data-testid=act-copy-content]").count() == 1 and pg.locator("[data-testid=act-download]").count() == 1 and pg.locator("[data-testid=act-mention]").count() == 1)
        check(f"{tag} acoes: VS Code so no desktop", pg.locator("[data-testid=act-vscode]").count() == (0 if mob else 1))

        # ── csv grande (tabela em partes + fonte) ──
        open_file(pg, "data/vendas.csv", mob)
        pg.wait_for_selector("[data-testid=csv-table]", timeout=10000)
        pg.wait_for_timeout(800)
        check(f"{tag} csv grande: tabela mostra so as primeiras 500 linhas de 30.000", pg.locator("[data-testid=csv-table] tbody tr").count() == 500 and "30.000" in pg.locator(".pf-more").inner_text(), pg.locator(".pf-more").inner_text())
        shot(pg, f"csv-{tag}")
        pg.locator(".pf-more").click()
        pg.wait_for_timeout(500)
        check(f"{tag} csv grande: 'mostrar mais' acrescenta 500", pg.locator("[data-testid=csv-table] tbody tr").count() == 1000)
        pg.locator(".pf-seg button", has_text="Fonte").click()
        pg.wait_for_timeout(600)
        check(f"{tag} csv: tambem como texto (fonte)", pg.locator("[data-testid=code-view]").count() == 1)

        # ── log > 5 MB: carrega em partes ──
        open_file(pg, "logs/enorme.log", mob)
        pg.wait_for_selector("[data-testid=partial-bar]", timeout=10000)
        txt = pg.locator("[data-testid=partial-bar]").inner_text()
        check(f"{tag} arquivo grande: barra 'carregar em partes' ({txt.strip()[:50]})", "Carregar mais" in txt)
        shot(pg, f"log-grande-{tag}")
        pg.locator("[data-testid=partial-bar] button").click()
        pg.wait_for_timeout(1500)
        t2 = pg.locator("[data-testid=partial-bar]").inner_text() if pg.locator("[data-testid=partial-bar]").count() else ""
        pct = lambda s: int(re.search(r"(\d+)%", s).group(1)) if re.search(r"(\d+)%", s) else 100
        check(f"{tag} arquivo grande: 'Carregar mais' avanca ({pct(txt)}% -> {pct(t2)}%)", pct(t2) > pct(txt))

        # ── html: fonte por padrao? preview em iframe sandboxed ──
        open_file(pg, "page.html", mob)
        pg.wait_for_selector("[data-testid=html-preview]", timeout=8000)
        pg.wait_for_timeout(800)
        sb = pg.locator("[data-testid=html-preview]").get_attribute("sandbox")
        check(f"{tag} html: iframe com sandbox vazio (sem scripts/same-origin)", sb == "")
        check(f"{tag} html: script da pagina NAO executou no Orbita", not pg.evaluate("!!window.__HTML_XSS"))
        pg.locator(".pf-seg button", has_text="Fonte").click()
        pg.wait_for_timeout(600)
        check(f"{tag} html: opcao de ver a fonte", "<h1" in pg.locator("[data-testid=code-view]").inner_text())

        # ── audio, outros ──
        open_file(pg, "media/tom.wav", mob)
        pg.wait_for_selector("[data-testid=audio]", timeout=8000)
        check(f"{tag} audio: player nativo", pg.locator("audio[controls]").count() == 1)
        open_file(pg, "docs/planilha.xlsx", mob)
        pg.wait_for_selector("[data-testid=other-card]", timeout=8000)
        oc = pg.locator("[data-testid=other-card]").inner_text()
        check(f"{tag} outros (xlsx): nome, tamanho, Baixar{'' if mob else ' e Abrir no PC'}", "planilha.xlsx" in oc and "Baixar" in oc and (("Abrir no PC" in oc) == (not mob)), oc.replace("\n", " | "))
        shot(pg, f"outros-{tag}")
        open_file(pg, "docs/pacote.zip", mob)
        pg.wait_for_selector("[data-testid=other-card]", timeout=8000)

        # ── arquivo bloqueado fora da pasta ──
        blocked = pg.evaluate("""async (p) => { const out = {};
            for (const rel of ['../segredo.txt', 'imgs/../../segredo.txt', '..\\\\segredo.txt', p]) {
              const r = await fetch('/api/pf/text?project=' + encodeURIComponent(PROJ_PATH) + '&path=' + encodeURIComponent(rel));
              out[rel] = [r.status, (await r.text()).includes('TOP SECRET')]; }
            return out; }""".replace("PROJ_PATH", json.dumps(PROJ)), SECRET)
        check(f"{tag} bloqueio: ../ e caminho absoluto fora da pasta dao 404 e nao vazam conteudo", all(v[0] == 404 and not v[1] for v in blocked.values()), str(blocked))
        # a UI mostra 'Arquivo não encontrado' para um caminho fora da pasta (aba restaurada com esse arquivo aberto)
        ctx.close()
        seed = json.dumps({"list": ["../segredo.txt"], "cur": "../segredo.txt"})
        ctx, pg, errs = new_page(b, w, h, mob, theme, init=f"try{{localStorage.setItem('pfOpen:'+{json.dumps(PROJ)},{json.dumps(seed)});localStorage.setItem('fileTabs',JSON.stringify({{[{json.dumps(PROJ)}]:{{path:{json.dumps(PROJ)},name:'Alfa'}}}}))}}catch(e){{}}")
        open_files_tab_via_menu(pg, mob)
        pg.wait_for_selector("[data-testid=file-error]", state="attached", timeout=10000)
        if mob:   # arquivos restaurados: o celular abre na arvore; para o print/ação mostramos o visualizador
            pg.evaluate("document.querySelector('[data-testid=project-files]').dataset.view = 'viewer'")
            pg.wait_for_timeout(300)
        check(f"{tag} bloqueio: a tela mostra 'Arquivo não encontrado' e nao o conteudo", "Arquivo não encontrado" in pg.locator("[data-testid=file-error]").inner_text() and "TOP SECRET" not in pg.content())
        shot(pg, f"bloqueado-{tag}")
        if mob:
            pg.evaluate("document.querySelector('[data-testid=project-files]').dataset.view = 'tree'")
        pg.locator(".pf-otab", has_text="segredo.txt").locator(".pf-otab-x").dispatch_event("click")
        pg.wait_for_timeout(500)

        # ── atualizacao automatica (o Claude reescreve o arquivo aberto) ──
        open_file(pg, "live.txt", mob)
        pg.wait_for_selector("[data-testid=code-view]", timeout=8000)
        check(f"{tag} atualiza: conteudo inicial", "versao 1" in pg.locator("[data-testid=code-view]").inner_text())
        time.sleep(1.1)
        open(os.path.join(PROJ, "live.txt"), "w", encoding="utf-8", newline="\n").write("versao 2 reescrita pelo Claude\n")
        pg.wait_for_selector("[data-testid=reloaded]", timeout=9000)
        pg.wait_for_timeout(800)
        check(f"{tag} atualiza: recarrega sozinho e avisa", "versao 2" in pg.locator("[data-testid=code-view]").inner_text())
        shot(pg, f"atualizado-{tag}")
        open(os.path.join(PROJ, "live.txt"), "w", encoding="utf-8", newline="\n").write("versao 1\n")

        # ── arvore: oculta pastas de sistema, busca ──
        if mob:
            pg.locator("[data-testid=pf-back]").click()
            pg.wait_for_timeout(400)
        pg.locator("[data-testid=tree-search]").fill("")
        pg.wait_for_timeout(600)
        names = pg.locator(".pf-row .pf-name").all_inner_texts()
        check(f"{tag} arvore: oculta .git, node_modules, venv, __pycache__", not {".git", "node_modules", "venv", "__pycache__"} & set(names), str(names[:12]))
        pg.locator("button[aria-label='Mostrar ocultos']").click()
        pg.wait_for_timeout(900)
        names2 = pg.locator(".pf-row .pf-name").all_inner_texts()
        check(f"{tag} arvore: 'Mostrar ocultos' revela node_modules, nunca .git", "node_modules" in names2 and ".git" not in names2, str(names2[:12]))   # P10.1.43
        pg.locator("button[aria-label='Mostrar ocultos']").click()
        pg.wait_for_timeout(500)
        pg.locator("[data-testid=tree-search]").fill("zzzinexistente")
        pg.wait_for_timeout(900)
        check(f"{tag} arvore: busca sem resultado avisa", pg.locator("[data-testid=no-results]").count() == 1)
        pg.locator("[data-testid=tree-search]").fill("")
        pg.wait_for_timeout(400)
        shot(pg, f"arvore-{tag}")

        # ── celular: arvore numa tela, visualizador em outra, com voltar ──
        if mob:
            open_file(pg, "docs/README.md", mob)
            check(f"{tag} celular: visualizador em tela cheia (arvore oculta)", pg.locator(".pf-side").is_hidden() and pg.locator(".pf-main").is_visible())
            pg.locator("[data-testid=pf-back]").click()
            pg.wait_for_timeout(400)
            check(f"{tag} celular: voltar mostra a arvore", pg.locator(".pf-side").is_visible() and pg.locator(".pf-main").is_hidden())
        else:
            check(f"{tag} desktop: arvore e visualizador lado a lado", pg.locator(".pf-side").is_visible() and pg.locator(".pf-main").is_visible())

        # ── mencionar no chat ──
        open_file(pg, "src/app.py", mob)
        pg.locator("[data-testid=act-mention]").click()
        pg.wait_for_timeout(1200)
        ta = pg.locator("textarea").first
        check(f"{tag} mencionar: caminho entra na caixa de texto do chat", "src/app.py" in ta.input_value() and screen(pg) == "chat", f"{screen(pg)} {ta.input_value()!r}")
        shot(pg, f"mencionar-{tag}")

        # ── uma aba por projeto + menu da sidebar ──
        ok = open_files_tab_via_menu(pg, mob)
        check(f"{tag} menu: 'Abrir arquivos' na aba/projeto da sidebar", ok and screen(pg) == "files")
        check(f"{tag} aba unica: abrir de novo foca na mesma (1 aba Arquivos)", pg.evaluate("JSON.parse(localStorage.getItem('fileTabs')||'{}')") and len(pg.evaluate("Object.keys(JSON.parse(localStorage.getItem('fileTabs')||'{}'))")) == 1)
        if not mob:
            check(f"{tag} aba: 'Arquivos · Alfa' na sidebar", pg.locator("[data-testid=file-tab]").count() == 1)
            shot(pg, f"sidebar-aba-arquivos-{tag}")
            # barra de abas de cima (quando ligada): chip proprio, uma por projeto
            ctx3, pg3, _e = new_page(b, w, h, False, theme, init="try{localStorage.setItem('tabBarMode','shown');localStorage.setItem('fileTabs',JSON.stringify({[%s]:{path:%s,name:'Alfa'}}))}catch(e){}" % (json.dumps(PROJ), json.dumps(PROJ)))
            pg3.locator("[data-testid=bar-file-tab]").first.click()
            pg3.wait_for_timeout(1200)
            check(f"{tag} aba: chip 'Arquivos · Alfa' na barra de abas, ativo ao abrir", pg3.locator("[data-testid=bar-file-tab].active").count() == 1 and screen(pg3) == "files")
            shot(pg3, f"barra-abas-{tag}")
            ctx3.close()
        # ── sem erros de pagina ──
        real_errs = [e for e in errs if not e.startswith("DIALOG") and "ResizeObserver" not in e]
        check(f"{tag} sem erros de JS na pagina", not real_errs, str(real_errs[:3]))
        ctx.close()

    # modo claro/escuro: vista do desktop com arvore + md ja capturada acima
    # arquivo bloqueado ja coberto; miniatura que falha coberta (quebrada.png / n3.png)


with sync_playwright() as p:
    b = p.chromium.launch()
    try:
        main(b)
    finally:
        b.close()
        if os.name == "nt":
            subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        vite.terminate()
        shutil.rmtree(WORK, ignore_errors=True)

print(f"\n{'FALHAS: ' + str(len(fails)) if fails else 'TUDO OK'}")
for f in fails:
    print(" -", f)
sys.exit(1 if fails else 0)
