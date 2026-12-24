"""P10.1.26.1 - Chromium REAL + servidor REAL (executor simulado): quantas abas do navegador até o envio parar?

  python scripts/p101261_e2e.py pool --port 8870 [--static <dist/static>] [--max 7]
  python scripts/p101261_e2e.py flow --port 8871 [--mobile] [--shots <pasta>]   # interface: pausa/retomada, envio, servidor congelado, queda, abrir aba
Cada aba do navegador mantém 1 SSE; o Chromium só abre 6 conexões HTTP/1.1 por host. Uma sonda Python (fora do navegador) mede o servidor ao mesmo tempo.
Encerra só o servidor que ele mesmo iniciou (pelo PID guardado).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from cw.nowindow import NOWIN  # noqa: E402

JS = """async ([path, body, ms]) => { const t0 = performance.now(); const ac = new AbortController(); const id = setTimeout(() => ac.abort(), ms);
 try { const r = await fetch(path, {signal: ac.signal, method: body ? 'POST' : 'GET', headers: {'Content-Type': 'application/json'}, body: body ? JSON.stringify(body) : undefined});
  const d = await r.json().catch(() => ({})); return {ok: r.ok, status: r.status, ms: Math.round(performance.now() - t0), d} }
 catch (e) { return {ok: false, status: 0, ms: Math.round(performance.now() - t0), err: e.name} } finally { clearTimeout(id) } }"""


class Server:
    def __init__(self, port, *extra, data=""):
        self.data = data or tempfile.mkdtemp(prefix="p101261_")
        self.port = port
        self.base = f"http://127.0.0.1:{port}"
        self.log = open(os.path.join(self.data, "srv.log"), "w")
        self.p = subprocess.Popen([sys.executable, os.path.join(HERE, "scripts", "p101261_server.py"), "--port", str(port), "--data", self.data, *extra],
                                  stdout=self.log, stderr=subprocess.STDOUT, cwd=HERE, **NOWIN)
        for _ in range(150):
            try:
                self.get("/api/ping")
                return
            except Exception:
                if self.p.poll() is not None:
                    break
                time.sleep(0.2)
        self.stop()
        raise SystemExit("servidor de teste não subiu: " + open(os.path.join(self.data, "srv.log"), errors="replace").read()[-1500:])

    def get(self, path, timeout=10):
        t = time.perf_counter()
        with urllib.request.urlopen(self.base + path + ("&" if "?" in path else "?") + "t=p101261token", timeout=timeout) as r:
            d = json.loads(r.read())
        return d, (time.perf_counter() - t) * 1000

    def stop(self):
        if self.p.poll() is None:
            self.p.terminate()
            self.p.wait(10)


def pool(a):
    s = Server(a.port, *(["--static", a.static] if a.static else []))
    try:
        info = s.get("/__p101261/info")[0]
        key = info["keys"]["Livre"]
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context()
            pages = []
            print("abas | SSE no servidor | envio (ms) | diagnóstico leve (ms) | abrir aba (ms) | servidor direto (ms)")
            for n in range(1, a.max + 1):
                pg = ctx.new_page()
                try:
                    pg.goto(s.base + "/?t=p101261token", wait_until="commit", timeout=8000)
                except Exception as e:  # noqa: BLE001
                    print(f"{n:4} | a página nem carregou em 8 s ({type(e).__name__}); servidor direto {s.get('/api/ping')[1]:.0f} ms")
                    pages.append(pg)
                    continue
                pages.append(pg)
                time.sleep(3.0)
                q = "?t=p101261token"
                r = [pg.evaluate(JS, ["/api/send" + q, {"key": key, "text": "oi", "msg_id": f"m{n}-{time.time()}"}, 8000]),
                     pg.evaluate(JS, ["/api/send/state" + q + "&key=" + urllib.request.quote(key), None, 8000]),
                     pg.evaluate(JS, ["/api/open" + q, {"path": info["nova"], "request_id": f"r{n}"}, 8000])]
                f = lambda x: str(x["ms"]) if x["ok"] else f"FALHOU {x['ms']} ({x.get('err') or x['status']})"  # noqa: E731
                print(f"{n:4} | {s.get('/__p101261/info')[0]['sse']} | {f(r[0])} | {f(r[1])} | {f(r[2])} | {s.get('/api/ping')[1]:.0f}", flush=True)
            b.close()
    finally:
        s.stop()


def flow(a):
    """`visibilityState` é simulado (o Chromium headless mantém toda página "visível"); conexões, servidor e interface são reais."""
    import psutil
    s = Server(a.port)
    fails, errs = [], []

    def check(name, ok, info=""):
        print(("ok   " if ok else "FALHA ") + name + (f" [{info}]" if info != "" else ""), flush=True)
        if not ok:
            fails.append(name)

    ES = "(() => { const O = window.EventSource; window.__es = []; window.EventSource = class extends O { constructor(...a) { super(...a); window.__es.push(this) } } })()"

    def live(pages):                     # EventSource realmente abertos em cada janela
        return [pg.evaluate("window.__es.filter(e => e.readyState !== 2).length") for pg in pages]

    def vis(pg, v):
        pg.evaluate("v => { Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => v}); document.dispatchEvent(new Event('visibilitychange')) }", v)

    def shot(pg, n):
        if a.shots:
            os.makedirs(a.shots, exist_ok=True)
            pg.screenshot(path=os.path.join(a.shots, ("mobile" if a.mobile else "desktop") + "-" + n + ".png"))
    vp = {"width": 390, "height": 844} if a.mobile else {"width": 1280, "height": 900}
    try:
        info = s.get("/__p101261/info")[0]
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport=vp, is_mobile=a.mobile, has_touch=a.mobile)
            ctx.add_init_script(ES)
            url = s.base + "/?t=p101261token"

            def new():
                pg = ctx.new_page()
                pg.set_default_timeout(8000)
                pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(url)
                return pg

            def go(pg, name):
                if a.mobile:
                    pg.locator("[data-testid=pk-drawer]").click()
                    pg.wait_for_timeout(500)
                pg.locator("[data-testid=pg-section]", has_text=name).locator(f"text='{name}'").locator("visible=true").last.click()
                pg.wait_for_selector("#entry", timeout=8000)
            A = new()
            A.wait_for_timeout(1500)
            go(A, "Livre")
            A.locator("#entry").fill("rascunho que nao pode sumir")
            others = []
            for _ in range(5):
                vis((others or [A])[-1], "hidden")
                others.append(new())
                others[-1].wait_for_timeout(700)
            n = live([A] + others)
            check("6 janelas: no máximo 4 conexões permanentes, a visível ao vivo", sum(n) <= 4 and n[-1] == 1 and max(n) == 1, n)
            others[-1].evaluate(JS, ["/api/runs?t=p101261token&key=" + urllib.request.quote(info["keys"]["Livre"]), None, 5000])
            vis(others[-1], "hidden")
            vis(A, "visible")
            A.wait_for_timeout(1200)
            n = live([A] + others)
            check("janela que volta religa sem passar do limite", n[0] == 1 and sum(n) <= 4, n)
            check("janela retomada mantém o texto digitado", A.locator("#entry").input_value() == "rascunho que nao pode sumir", A.locator("#entry").input_value())
            # outra aba do Órbita ocupada com execução longa; a livre inicia na hora
            s_busy = A.evaluate(JS, ["/api/send?t=p101261token", {"key": info["keys"]["Ocupada"], "text": "[[LONGO 25]]", "msg_id": "longo1"}, 5000])
            check("envio longo aceito em outra aba", s_busy["ok"], s_busy["ms"])
            t0 = time.perf_counter()
            A.locator("#entry").press("Control+Enter")
            A.wait_for_selector("text=resposta simulada", timeout=8000)
            check("envio pela interface em aba livre: clique até a resposta", True, f"{(time.perf_counter() - t0) * 1000:.0f} ms")
            big = "linha de prompt longo sintetico\n" * 4000
            t0 = time.perf_counter()
            r = A.evaluate(JS, ["/api/send?t=p101261token", {"key": info["keys"]["Livre"], "text": big, "msg_id": "grande"}, 5000])
            check("prompt longo (128 KB) recebe ACK", r["ok"], f"{r['ms']} ms")
            q = [A.evaluate(JS, ["/api/send?t=p101261token", {"key": info["keys"]["Ocupada"], "text": "depois", "msg_id": "fila1"}, 5000]) for _ in range(2)]
            check("aba ocupada: fila legítima com motivo; repetição não duplica", q[0]["d"].get("state") == "queued" and bool(q[0]["d"].get("wait")) and q[1]["d"].get("duplicate") is True)
            # servidor CONGELADO (suspende só o PID deste teste): recuperação diz o que se sabe e volta sem recarregar
            pr = psutil.Process(s.p.pid)
            A.locator("#entry").fill("mensagem durante o congelamento")
            pr.suspend()
            try:
                A.locator("#entry").press("Control+Enter")
                A.wait_for_selector("[data-testid=run-recover]", timeout=45000)
                A.locator("[data-testid=run-recover]").first.click()
                A.wait_for_selector("[data-testid=recover-unreachable]", timeout=25000)
                v = A.locator("[data-testid=recover-unreachable]").get_attribute("data-verdict")
                check("servidor congelado: diagnóstico conclui e não afirma que caiu", v in ("no_answer", "browser_blocked"), v)
                shot(A, "1-servidor-congelado")
            finally:
                pr.resume()
            A.wait_for_timeout(1500)
            try:                               # pode já ter se recuperado sozinho
                A.locator("[data-testid=recover-retry]").click(timeout=1500)
            except Exception:  # noqa: BLE001
                pass
            A.wait_for_selector("[data-testid=recover-send-state]", timeout=25000)
            check("servidor de volta: modal mostra o estado real, sem aviso velho", A.locator("[data-testid=recover-unreachable]").count() == 0)
            shot(A, "2-recuperado")
            A.locator("[data-testid=recover-modal] button:text-is('Fechar')").click()
            A.wait_for_timeout(1500)
            n = A.evaluate("() => document.body.innerText.split('mensagem durante o congelamento').length - 1")
            hist = s.get("/api/runs?key=" + urllib.request.quote(info["keys"]["Livre"]))[0]["runs"]
            check("mensagem do congelamento executada no máximo uma vez", len(hist) == len({x["msg_id"] for x in hist}) and len(hist) == 3, f"{len(hist)} execuções; {n} na tela")
            # abrir aba: o servidor CRIA, a resposta se perde, o usuário tenta de novo
            drop = {"on": True}

            def lose(route):
                if drop["on"]:
                    route.fetch()
                    route.abort()
                else:
                    route.continue_()
            ctx.route("**/api/open?*", lose)
            before = len(s.get("/__p101261/info")[0]["opens"])

            def open_nova():
                if not A.locator(".pk-dock-btn").last.is_visible():   # a tela Projetos fica montada, porém oculta
                    A.evaluate("() => { document.activeElement?.blur(); (document.querySelector(\"button.bn-btn[title='Nova aba']\") || document.querySelector(\"button[title^='Nova aba']\")).click() }")
                try:
                    A.wait_for_selector(".pk-dock-btn")
                except Exception:
                    shot(A, "erro-abrir")
                    raise
                A.locator("input[placeholder*='caminho/da/pasta']").fill(info["nova"])
                A.locator(".pk-dock-btn").last.click()
                A.wait_for_timeout(600)
                if A.locator(".tnm-btn.tnm-primary").count():
                    A.locator(".tnm-btn.tnm-primary").first.click()
            open_nova()
            A.wait_for_selector("[role=alertdialog]", timeout=10000)
            txt = A.locator("[role=alertdialog]").inner_text()
            check("abrir aba sem resposta: motivo distingue servidor ativo", "está respondendo agora" in txt and "não será duplicada" in txt)
            shot(A, "3-abrir-aba-sem-resposta")
            A.locator("[role=alertdialog] button:text-is('Fechar')").click()
            drop["on"] = False
            open_nova()
            A.wait_for_timeout(1500)
            after = len(s.get("/__p101261/info")[0]["opens"])
            check("tentar de novo não cria segunda aba", after - before == 1, after - before)
            # queda e retorno do servidor na mesma porta e nos mesmos dados
            s.stop()
            A.wait_for_timeout(1500)
            v = A.evaluate(JS, ["/api/ping", None, 4000])
            check("servidor encerrado: conexão recusada na hora (não espera timeout)", not v["ok"] and v["err"] == "TypeError", f"{v['ms']} ms")
            s2 = Server(a.port, data=s.data)
            s.p = s2.p
            t0 = time.perf_counter()
            A.wait_for_function("() => !document.body.innerText.includes('Conexão perdida')", timeout=40000)
            A.wait_for_timeout(500)
            check("reconecta sozinho após reinício isolado", True, f"{time.perf_counter() - t0:.1f} s")
            r = s.get("/api/runs?key=" + urllib.request.quote(info["keys"]["Livre"]))[0]["runs"]
            check("reinício não reexecuta mensagens", r == [], len(r))
            check("sem erros de JavaScript", not errs, errs[:2])
            b.close()
    finally:
        s.stop()
    print("FALHAS:", fails)
    return 1 if fails else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["pool", "flow"])
    ap.add_argument("--port", type=int, default=8870)
    ap.add_argument("--static", default="")
    ap.add_argument("--max", type=int, default=7)
    ap.add_argument("--mobile", action="store_true")
    ap.add_argument("--shots", default="")
    a = ap.parse_args()
    sys.exit({"pool": pool, "flow": flow}[a.cmd](a) or 0)
