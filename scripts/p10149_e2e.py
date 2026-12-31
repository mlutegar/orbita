"""P10.1.49 - E2E: modal "Abrir no celular", Configurações > Tailscale e aviso do microfone, em 390x844 e 1280px.
Backend real com o Tailscale FALSO do p1011135_server.py (nada real é lido ou alterado); IPs sintéticos.
  python scripts/p10149_e2e.py --out <pasta>"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="")
ap.add_argument("--port", type=int, default=8871)
ap.add_argument("--serve", action="store_true", help="interno: sobe o servidor de teste")
ap.add_argument("--data", default="")
A = ap.parse_args()
HERE = os.path.dirname(os.path.abspath(__file__))
if A.serve:
    import runpy
    sys.path.insert(0, os.path.dirname(HERE))
    import cw.netutils as n
    n.tailscale_ip, n.lan_ip = (lambda: "100.64.0.1"), (lambda: "192.168.0.10")
    os.environ["P1011135_PROXY_PORT"] = "8443"          # só entra no JSON falso: ninguém escuta nessa porta
    runpy.run_path(os.path.join(HERE, "p1011135_server.py"), run_name="__main__")
    sys.exit(0)

from playwright.sync_api import sync_playwright  # noqa: E402

NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
assert A.port != 8765
out = A.out or tempfile.mkdtemp(prefix="p10149shots_")
data = tempfile.mkdtemp(prefix="p10149data_")
os.makedirs(out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}"
HTTPS = "https://orbita-test.example:8443"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, "" if cond else str(extra)[:300])
    if not cond:
        fails.append(name)


def mode(m):
    open(os.path.join(data, "serve_mode"), "w").write(m)


def go_settings(pg):
    pg.goto(BASE + "/?t=p101token")
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1000)
    pg.evaluate("window.dispatchEvent(new CustomEvent('orbita-settings-section', {detail: 'tailscale'}))")
    btn = pg.locator("[aria-label*='Configura']:visible, [title*='Configura']:visible, button:has-text('Configurações'):visible")
    if btn.count() == 0:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
        pg.wait_for_timeout(600)
    btn.first.click()
    pg.wait_for_selector("[data-testid=ts-https-state]:visible:not([data-state=loading])", timeout=20000)


srv = subprocess.Popen([sys.executable, __file__, "--serve", "--port", str(A.port), "--data", data],
                       stdout=open(os.path.join(out, "server.log"), "w"), stderr=subprocess.STDOUT, **NOWIN)
try:
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE + "/api/ping", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((390, 844), (1280, 800)):
            for m in ("ready", "needs"):
                mode(m)
                tag = f"{w}-{m}"
                ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=w < 500, is_mobile=w < 500)
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                go_settings(pg)
                label = pg.locator("[data-testid=ts-https-state]").inner_text()
                check(f"{tag}: estado", ("HTTPS ativo em :8443" if m == "ready" else "HTTPS não configurado") in label, label)
                off = pg.locator("[data-testid=ts-https-off]").inner_text()
                check(f"{tag}: comando de desfazer", off == "tailscale serve --https=8443 off", off)
                if m == "needs":
                    ap_ = pg.locator("[data-testid=ts-https-apply]").inner_text()
                    check(f"{tag}: comando de criar (porta livre, porta do Órbita)",
                          ap_ == f"tailscale serve --bg --https=8443 http://127.0.0.1:{A.port}", ap_)
                sw = pg.evaluate("document.documentElement.scrollWidth")
                check(f"{tag}: sem rolagem horizontal", sw <= w, sw)
                pg.screenshot(path=os.path.join(out, f"{tag}-config.png"))
                pg.click("[data-testid=ts-https-qr]")
                dlg = pg.locator("[role=dialog][aria-label='Abrir no celular']")
                dlg.get_by_text("Neste computador").wait_for(timeout=20000)
                txt = dlg.inner_text()
                check(f"{tag}: link principal", (HTTPS in txt and "microfone não funciona" in txt) if m == "ready"
                      else ("https://" not in txt and "microfone" not in txt and "http://100.64.0.1" in txt), txt)
                check(f"{tag}: token não aparece junto do https", m != "ready" or "p101token" not in txt, "token visível")
                pg.screenshot(path=os.path.join(out, f"{tag}-modal.png"))
                check(f"{tag}: sem erro de página", not errs, errs)
                ctx.close()

            # modo login (QR de pareamento): respostas simuladas
            mode("ready")
            ctx = b.new_context(viewport={"width": w, "height": h})
            pg = ctx.new_page()
            pg.route("**/api/mobile-link", lambda r: r.fulfill(json={"mode": "login", "available": True}))
            pg.route("**/api/pair/code", lambda r: r.fulfill(json={"expires_in": 600, "needs_admin": False, "links": {
                "https": HTTPS + "/pair?code=sintetico", "tailscale": "http://100.64.0.1:8765/pair?code=sintetico"}}))
            go_settings(pg)
            pg.click("[data-testid=ts-https-qr]")
            dlg = pg.locator("[role=dialog][aria-label='Abrir no celular']")
            dlg.get_by_text("Alternativa em HTTP").wait_for(timeout=20000)
            txt = dlg.inner_text()
            check(f"{w}: pareamento usa https e avisa sobre http", "HTTPS do Tailscale" in txt and txt.index(HTTPS) < txt.index("http://100.64.0.1")
                  and "microfone não funciona" in txt, txt)
            pg.screenshot(path=os.path.join(out, f"{w}-pareamento.png"))
            ctx.close()

            # aviso do microfone em contexto inseguro -> leva à seção
            ctx = b.new_context(viewport={"width": w, "height": h})
            ctx.add_init_script("Object.defineProperty(window, 'isSecureContext', {get: () => false})")
            pg = ctx.new_page()
            pg.goto(BASE + "/?t=p101token")
            pg.wait_for_selector("#screens", timeout=30000)
            pg.wait_for_timeout(1200)
            pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
            pg.wait_for_timeout(500)
            pg.locator("[data-testid=sidebar]").get_by_text("Charlote", exact=True).last.click()
            pg.wait_for_timeout(1200)
            pg.locator("[data-testid=ob-mic]:visible").first.click()
            pg.wait_for_selector("[data-testid=ob-voice-https]:visible", timeout=10000)
            pg.locator("[data-testid=ob-voice-https-steps]:visible").first.click()
            pg.wait_for_selector("[data-testid=ts-https]:visible", timeout=10000)
            check(f"{w}: aviso do microfone abre Configurações > Tailscale", True)
            ctx.close()
        b.close()
finally:
    srv.terminate()          # só o processo que este script iniciou
    srv.wait(timeout=20)
print("screenshots:", out)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
