# -*- coding: utf-8 -*-
"""Controla a janela REAL do Orbita de teste (WebView2) via DevTools: clicar, ler, fotografar (P48).
Uso: p48_cdp.py shot <png> | eval <js> | click <texto-do-botao> | screen <png>"""
import asyncio
import base64
import json
import sys
import urllib.request

import websockets

PORT = 9333


def target():
    tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=5))
    return [t for t in tabs if t.get("type") == "page"][0]["webSocketDebuggerUrl"]


async def call(method, params=None):
    async with websockets.connect(target(), max_size=64 * 1024 * 1024) as ws:
        await ws.send(json.dumps({"id": 1, "method": method, "params": params or {}}))
        while True:
            m = json.loads(await ws.recv())
            if m.get("id") == 1:
                return m.get("result", m)


def evaluate(js):
    r = asyncio.run(call("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True}))
    return r.get("result", {}).get("value", r)


def page_shot(path):
    r = asyncio.run(call("Page.captureScreenshot", {"format": "png"}))
    open(path, "wb").write(base64.b64decode(r["data"]))


def screen_shot(path):
    from PIL import ImageGrab
    ImageGrab.grab(all_screens=True).save(path)


CLICK_JS = """(t) => { const els=[...document.querySelectorAll('button,a,[role=button]')];
 const e = els.find(x => (x.textContent||'').trim().includes(t) && !x.disabled);
 if (!e) return 'nao achei: ' + t; e.click(); return 'clicou: ' + (e.textContent||'').trim(); }"""

if __name__ == "__main__":
    cmd, arg = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
    if cmd == "shot":
        page_shot(arg)
    elif cmd == "screen":
        screen_shot(arg)
    elif cmd == "eval":
        print(evaluate(arg))
    elif cmd == "click":
        print(evaluate("(" + CLICK_JS + ")(" + json.dumps(arg) + ")"))
