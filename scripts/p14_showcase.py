# -*- coding: utf-8 -*-
"""P1.4 - capturas de demonstracao (so janelas do Orbita; dados simulados).

  python scripts/p14_showcase.py [--port 8795]

Gera em docs/p1-4-prints/: montagens com 2-3 janelas lado a lado (tema claro e escuro), o menu com
"Nova janela"/"Janelas...", o menu da aba com "Abrir/Mover para nova janela" e o painel Janelas.
"""
import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import urllib.request

import psutil
import websockets
from PIL import Image

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from cw.nowindow import NOWIN  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8795)
A = ap.parse_args()
BASE = f"http://127.0.0.1:{A.port}"
TOK = "p14token"
DATA = os.path.join(os.path.expanduser("~"), "p14data_showcase")
OUT = os.path.join(HERE, "docs", "p1-4-prints")
sys.path.insert(0, os.path.join(HERE, "scripts"))
import p14_shots  # noqa: E402


def http(method, path, body=None):
    req = urllib.request.Request(BASE + path + ("&" if "?" in path else "?") + "t=" + TOK,
                                 data=(json.dumps(body).encode() if body is not None else None), method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except Exception:
        return 0, {}


def wait(fn, t=60):
    end = time.time() + t
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(0.4)


def pages():
    try:
        return [t for t in json.load(urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=3))
                if t.get("type") == "page" and f":{A.port}" in t["url"]]
    except Exception:
        return []


async def _ev(p, js):
    async with websockets.connect(p["webSocketDebuggerUrl"], max_size=2**26) as ws:
        await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                                  "params": {"expression": js, "returnByValue": True, "awaitPromise": True}}))
        while True:
            m = json.loads(await ws.recv())
            if m.get("id") == 1:
                return (m.get("result", {}).get("result") or {}).get("value")


def ev(p, js):
    return asyncio.run(_ev(p, js))


def page_of(wid):
    for p in pages():
        if (wid == "main") == ("w=" not in p["url"]):
            return p


def server_pid():
    for p in psutil.process_iter(["cmdline"]):
        c = " ".join(p.info["cmdline"] or [])
        if "p14_server.py" in c and f"--port {A.port}" in c:
            kids = [k for k in p.children() if "p14_server.py" in " ".join(k.cmdline() or [])]
            return (kids[0] if kids else p).pid


def montage(name, wids):
    """captura as janelas dadas e monta lado a lado (altura comum)."""
    pid = server_pid()
    imgs = []
    wins = p14_shots.windows_of(pid)
    for h, x, y, w, hh, t in wins:
        imgs.append((x, p14_shots.grab(h, w, hh)))
    imgs.sort(key=lambda a: a[0])
    imgs = [i for _, i in imgs][: len(wids)]
    H = 620
    rs = [i.resize((int(i.width * H / i.height), H)) for i in imgs]
    sheet = Image.new("RGB", (sum(r.width for r in rs) + 12 * (len(rs) + 1), H + 24), (40, 40, 48))
    x = 12
    for r in rs:
        sheet.paste(r, (x, 12))
        x += r.width + 12
    sheet.save(os.path.join(OUT, name))
    print("salvo", name, len(rs), "janelas")


def main():
    import shutil
    shutil.rmtree(DATA, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    py = os.environ.get("P14_PY", sys.executable)
    subprocess.Popen([py, os.path.join(HERE, "scripts", "p14_server.py"), "--port", str(A.port), "--data", DATA,
                      "--tabs", "4", "--sim", "2", "--parallel"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NOWIN)
    assert wait(lambda: http("GET", "/api/ping")[0] == 200 and pages(), 90)
    time.sleep(6)
    keys = open(os.path.join(DATA, "keys.txt"), encoding="utf-8").read().split("\n")
    ids = []
    for k in keys[:2]:
        s, d = http("POST", "/api/app/windows/new", {"key": k})
        ids.append(d["id"])
        time.sleep(1.3)
    # a janela principal tambem entra numa conversa (para a montagem ficar informativa)
    ev(page_of("main"), "window.dispatchEvent(new KeyboardEvent('keydown',{key:'3',ctrlKey:true,bubbles:true}))")
    time.sleep(12)
    for theme in ("light", "dark"):
        http("POST", "/api/theme", {"theme": theme})
        time.sleep(3)
        montage(f"p14-tres-janelas-{theme}.png", ["main"] + ids)
    # menu principal (☰) com Nova janela / Janelas
    main = page_of("main")
    http("POST", "/api/theme", {"theme": "light"}); time.sleep(2)
    ev(main, "window.dispatchEvent(new KeyboardEvent('keydown',{key:'k',ctrlKey:true,bubbles:true}))")
    time.sleep(1.2)
    ev(main, "(()=>{const s=document.querySelector('.menu-sheet'); const t=[...s.querySelectorAll('.menu-section-title')].find(x=>x.textContent.trim()==='Aplicativo'); if(t) t.scrollIntoView({block:'start'});})()")
    time.sleep(0.8)
    # captura direto pela pagina (DevTools) para garantir que e' a janela com o menu
    async def shot(p, path):
        import base64
        async with websockets.connect(p["webSocketDebuggerUrl"], max_size=2**26) as ws:
            await ws.send(json.dumps({"id": 1, "method": "Page.captureScreenshot", "params": {"format": "png"}}))
            while True:
                m = json.loads(await ws.recv())
                if m.get("id") == 1:
                    open(path, "wb").write(base64.b64decode(m["result"]["data"]))
                    return
    asyncio.run(shot(main, os.path.join(OUT, "p14-menu-nova-janela.png")))
    ev(main, "window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true}))")
    time.sleep(0.8)
    # menu de contexto da aba (barra lateral)
    ev(main, """(()=>{const el=[...document.querySelectorAll('aside *, nav *, [class*=sidebar] *')].filter(e=>e.children.length===0 && (e.textContent||'').trim()==='Site Institucional')[0];
      if(!el) return 'sem aba'; const t=el.closest('[draggable],[role=button],button,div')||el; const r=t.getBoundingClientRect();
      t.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,clientX:r.left+20,clientY:r.top+8,button:2})); return 'ok'})()""")
    time.sleep(1.0)
    asyncio.run(shot(main, os.path.join(OUT, "p14-menu-aba-abrir-mover.png")))
    ev(main, "document.body.click()")
    time.sleep(0.5)
    # painel Janelas
    ev(main, "window.dispatchEvent(new CustomEvent('orbita-open-windows'))")
    time.sleep(2.0)
    asyncio.run(shot(main, os.path.join(OUT, "p14-painel-janelas.png")))


if __name__ == "__main__":
    try:
        main()
    finally:
        pid = server_pid()
        if pid:
            p = psutil.Process(pid)
            for k in p.children(recursive=True):
                try:
                    k.kill()
                except psutil.Error:
                    pass
            p.kill()
        for p in psutil.process_iter(["cmdline"]):
            if "p14data_showcase" in " ".join(p.info["cmdline"] or []):
                try:
                    p.kill()
                except psutil.Error:
                    pass
