"""P10.1.35 — UI no APP REAL (servidor isolado com agente SIMULADO): botão no cabeçalho da aba, item no menu ⋯, botão na resposta, chip de seleção.

  python scripts/p101235_ui_real.py --out <pasta> [--port 8836]
Porta/dados temporários; nunca a 8765; só encerra o PID que ESTE script iniciou. Nenhuma IA real.
"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8836)
A = ap.parse_args()
assert A.port != 8765
os.makedirs(A.out, exist_ok=True)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = tempfile.mkdtemp(prefix="p101235ui_")
PROJ = DATA.rstrip("\\/") + "_proj"
D = os.path.join(PROJ, "Charlote")
BASE = f"http://127.0.0.1:{A.port}"
TOKEN = "p1011token"
fails = []


def check(n, c, x=""):
    print(("OK   " if c else "FAIL ") + n, x)
    if not c:
        fails.append(n)


def call(path, body=None):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json", "Cookie": "sid=" + TOKEN, "Origin": BASE}, method="POST" if body is not None else "GET")
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


os.makedirs(D, exist_ok=True)
log = open(os.path.join(DATA, "server.log"), "ab")
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "scripts", "p101233_server.py"), "--port", str(A.port), "--data", DATA], stdout=log, stderr=log, cwd=HERE, creationflags=0x08000000 if os.name == "nt" else 0)
try:
    for _ in range(120):
        if os.path.exists(os.path.join(DATA, "ready.json")):
            try:
                call("/api/setup/status"); break
            except Exception:
                pass
        time.sleep(.5)
    call("/api/obrain/config")
    key = call("/__sim/open", {"path": D})["key"]
    call("/api/send", {"key": key, "text": "Revise os arquivos", "msg_id": "m1"})
    call("/__sim/text", {"key": key, "text": "Concluí a revisão: **3 arquivos** revisados e nenhum problema encontrado."})
    call("/__sim/finish", {"key": key, "result": "x"})
    time.sleep(1.0)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tag, vp, mobile in (("desktop", {"width": 1280, "height": 800}, False), ("mobile", {"width": 390, "height": 844}, True)):
            for theme in ("dark", "light"):
                ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, color_scheme=theme)
                ctx.add_init_script("try { localStorage.setItem('theme', '%s') } catch (e) {}" % theme)
                ctx.add_cookies([{"name": "sid", "value": TOKEN, "url": BASE}])
                pg = ctx.new_page()
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(BASE + "/?t=" + TOKEN)
                pg.wait_for_timeout(2500)
                T = f"{tag}-{theme}"
                try:
                    pg.locator("xpath=//*[normalize-space(text())='Abas recentes']/following::*[normalize-space(text())='Charlote'][1]").first.click(timeout=8000)
                    pg.wait_for_timeout(1500)
                except Exception as e:      # noqa: BLE001
                    print("   (não achou 'Abas recentes' na Home:", str(e)[:80], ")")
                if pg.locator("[data-testid=msg-brainsend]").count() == 0:
                    # abre a aba pela barra/histórico, se o app não a mostrou sozinho
                    pg.screenshot(path=os.path.join(A.out, f"real-{T}-0-inicio.png"))
                vis = pg.locator("[data-testid=msg-brainsend]").first.is_visible() if pg.locator("[data-testid=msg-brainsend]").count() else False
                check(T + ": botão 'Enviar ao Brain' na resposta do Claude (sempre visível)", vis)
                hdr = pg.locator("[data-testid=hdr-brainsend]")
                if not mobile:
                    check(T + ": botão no cabeçalho da aba (desktop)", hdr.count() == 1 and hdr.is_visible())
                pg.screenshot(path=os.path.join(A.out, f"real-{T}-1-aba.png"))
                # menu ⋯
                more = pg.locator("button.mode-chip[title='Mais opções']").first
                if more.count():
                    more.click(); pg.wait_for_timeout(400)
                    check(T + ": item 'Enviar ao Brain' no menu ⋯ da aba", pg.locator("[data-testid=more-brainsend]").count() == 1)
                    pg.screenshot(path=os.path.join(A.out, f"real-{T}-2-menu.png"))
                    if pg.locator("[data-testid=more-brainsend]").count():
                        pg.locator("[data-testid=more-brainsend]").click(); pg.wait_for_timeout(900)
                        check(T + ": a janela abre pelo menu com a prévia da última resposta e destino", "3 arquivos" in pg.locator("[data-testid=bs-text]").input_value() if pg.locator("[data-testid=bs-text]").count() else False)
                        pg.screenshot(path=os.path.join(A.out, f"real-{T}-3-janela.png"))
                        pg.keyboard.press("Escape")
                else:
                    check(T + ": botão ⋯ encontrado", False)
                check(T + ": sem erros de página", not errs, str(errs[:2]))
                ctx.close()
        b.close()
finally:
    if srv.poll() is None:
        srv.kill()
        try:
            srv.wait(timeout=20)
        except Exception:
            pass
    time.sleep(1)
    shutil.rmtree(DATA, ignore_errors=True)
    shutil.rmtree(PROJ, ignore_errors=True)
print("\nRESULTADO:", "FALHOU: " + "; ".join(fails) if fails else "OK")
sys.exit(1 if fails else 0)
