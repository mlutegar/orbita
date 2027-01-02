"""Órbita P10.1.46 - continuacoes nao enviadas na faixa Pendentes. P10.1.52: sessão encerrada reabre e envia num toque; dispensar vale em outro aparelho. A API é MOCKADA (só o frontend roda, via vite); dados 100% sintéticos.

  python e2e/p10-1-46/check.py --out <pasta> [--port 5337]
"""
import argparse, json, os, subprocess, sys, time, urllib.request, http.server, socketserver, threading
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5346)
ap.add_argument("--theme", default="dark")
ap.add_argument("--small", action="store_true", help="inclui o viewport 320x640")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}/?t=tok"
vite = subprocess.Popen(["node", os.path.join(A.root, "node_modules", "vite", "bin", "vite.js"), "--port", str(A.port), "--host", "127.0.0.1", "--strictPort"], cwd=A.root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)   # node direto: o PID é o do vite
for _ in range(120):
    try:
        urllib.request.urlopen(BASE, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails = []
BODY = "Objetivo: exportar relatorio\nPasso unico."
def CONV():
    msgs = [{"id": f"m{i}", "seq": i, "role": "user" if i % 2 else "assistant", "content": f"mensagem {i} " + "texto longo " * 40, "status": "done", "created_at": "2026-12-25T10:00:00"} for i in range(1, 41)]
    msgs[3]["content"] = "Segue o prompt.\n\n```orbita-prompt\n" + BODY + "\n```\n"
    msgs[3]["prompt_refs"] = [{"idx": 0, "code": "P8", "title": "Exportar relatorio", "status": "draft", "rev": 1}]
    for i, code in ((5, "P10"), (7, "P11"), (9, "P12")):
        msgs[i]["content"] = f"Continuidade.\n\n```orbita-continuacao\nPrompt: {code}\n---\nContinue o {code}.\n```\n"
    return {"ok": True, "conversation": {"id": "c1", "engine": ""}, "messages": msgs, "linked": True, "link": None, "suggestion": None, "session": None, "run": None}


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def mk(key, name, busy=False):
    return {"key": key, "path": f"C:/proj/{name}", "name": name, "items": [{"type": "user", "id": "u" + key, "text": "continue", "seq": 1}], "busy": busy, "ports": [],
            "plan": False, "model": "claude-sonnet-5-5", "backend": "claude", "provider": "claude", "project_name": name, "folder_name": name, "queue": [], "queue_version": 1}


TABS = [mk("k1", "projeto-alfa", True), mk("k2", "projeto-beta"), mk("k3", "projeto-gama")]
HELLO = {"type": "hello", "tabs": TABS, "auto": True, "auto_level": "tudo", "backend": "claude", "claude_model": "claude-sonnet-5-5", "session_usd": 0, "total_usd": 0,
         "by_project": {}, "by_day": {}, "tab_usd": {}, "tags": {}, "ts_ip": "", "lan_ip": "", "contexts": {}, "session_contexts": {}, "closed_tabs": [],
         "groups": {"groups": {}, "assign": {}, "order": [], "collapsed": [], "active_key": "k1"}}
BRAIN_CFG = {"ok": True, "global_active": True, "global_base_id": None, "projects": [
    {"path": "C:/proj/projeto-alfa", "name": "projeto-alfa", "available": True, "active": True}, {"path": "C:/proj/projeto-beta", "name": "projeto-beta", "available": True, "active": True}]}
CFG = {"backend": "claude", "auto_aprovar": "perguntar", "ntfy_topic": "", "ntfy_server": "", "lazy_start": True, "idle_suspend_minutes": 30, "project_folders": "",
       "max_attachment_mb": 50, "quick_prompts": "", "quick_prompt_cards": []}
UPDATE = {"on": False}


class SSE(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        self.send_response(200)
        for k, v in (("Content-Type", "text/event-stream"), ("Cache-Control", "no-cache"), ("Access-Control-Allow-Origin", "*")):
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(("data: " + json.dumps(HELLO) + "\n\n").encode())
            for t in TABS:
                self.wfile.write(("data: " + json.dumps(dict(t, type="load")) + "\n\n").encode())
            self.wfile.write(("data: " + json.dumps({"type": "permission", "key": "k2", "id": "perm1", "name": "Bash", "summary": "ls"}) + "\n\n").encode())
            self.wfile.flush()
            while True:
                time.sleep(0.5); self.wfile.write(b": ping\n\n"); self.wfile.flush()
        except Exception:
            pass


class _Srv(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


HUB = A.port + 1000
threading.Thread(target=_Srv(("127.0.0.1", HUB), SSE).serve_forever, daemon=True).start()


STATE = {"archived": set(), "deleted": set(), "calls": [], "empty": False, "dismissed": [], "reopen_fail": True, "n": 0}
TITLES = {"P8": "Exportar relatorio", "P9": "Um titulo bem longo para conferir o truncamento do chip na faixa", "P10": "Concluido", "P11": "Interrompido", "P18": "Corrigir login"}
STATUS = {"P10": "sent", "P11": "sent"}
RUNS = [{"id": f"r{c}", "project_key": "C:/proj/projeto-alfa", "code": c, "attempt": 1, "kind": "exec", "state": st, "tab_key": tk, "outcome": o, "report_state": "none", "created_at": 1, "updated_at": 1, "error": "a aba não abriu"}
        for c, st, tk, o in (("P10", "completed", "k9", "completed"), ("P11", "sent", "k8", None), ("P18", "failed", None, None))]


def prompts_api(route, path, J):
    req = route.request
    q = dict(x.split("=", 1) for x in (req.url.split("?") + [""])[1].split("&") if "=" in x)
    if req.method == "POST":
        STATE["calls"].append(path)
        b = req.post_data_json
        if path.endswith("/prompts/archive"):
            STATE["archived"].add(b["code"]) if b["archived"] else STATE["archived"].discard(b["code"])
            return J({"ok": True, "prompt": {}})
        if path.endswith("/prompts/delete"):
            STATE["sent"] = b
            STATE["deleted"].add(b["code"])
            return J({"ok": True, "code": b["code"]})
        return J({"ok": False, "error": "nao deveria chamar"}, 400)
    if path.endswith("/prompts/delete-preview"):
        return J({"ok": True, "sessions": []})
    if path.endswith("/prompts/runs"):
        return J({"ok": True, "runs": [] if STATE["empty"] else [r for r in RUNS if q.get("code") in (None, r["code"])]})
    items = [] if STATE["empty"] else [{"code": c, "title": t, "objective": t, "status": STATUS.get(c, "draft"), "rev": 1, "created_at": 1, "archived": int(c in STATE["archived"])} for c, t in TITLES.items() if c not in STATE["deleted"]]
    if q.get("code"):
        return J({"ok": True, "prompts": [dict(p, body="Corpo do " + p["code"]) for p in items if p["code"] == q["code"]]})
    return J({"ok": True, "prompts": items, "items": items, "next_cursor": None, "total": len(items), "total_all": len(items), "conflicts": [], "next": "P19"})


TAB = {"P10": "k2", "P11": "fechada", "P12": "k3"}
FU = {}


def fu_run(code, state, n=0):
    return {"id": f"run_fu_{code}_{n or STATE['n']}", "project_key": "C:/proj/projeto-alfa", "code": code, "attempt": 2, "kind": "followup", "state": state,
            "tab_key": TAB[code], "outcome": None, "report_state": "none", "created_at": 2, "updated_at": {"prepared": 2, "opened": 3, "sent": 4, "failed": 5}[state],
            "source_msg": FU.get(code, "")}


def followups_api(route, path, J):
    if path.endswith("/dismissed"):      # estado do "servidor", comum a todos os contextos (aparelhos)
        if route.request.method == "POST":
            b = route.request.post_data_json
            STATE["dismissed"] = [k for k in STATE["dismissed"] if k != b["key"]] + ([b["key"]] if b["dismissed"] else [])
        return J({"ok": True, "keys": STATE["dismissed"]})
    b = route.request.post_data_json
    code = b.get("code")
    if path.endswith("/lookup"):
        target = {"run_id": "run_00000000000000" + code[1:], "code": code, "attempt": 1, "project_key": "C:/proj/projeto-alfa", "tab_key": TAB[code],
                  "claude_session_id": None, "tab": {"state": "closed" if code == "P11" else "open", "busy": False}}
        sent = dict(fu_run(code, "sent"), source_msg=b["source_msg"]) if code == "P12" else None      # P12 ja foi enviada
        return J({"ok": True, "target": target, "followup": sent})
    STATE["calls"].append("followup")
    STATE["n"] += 1
    FU[code] = b["source_msg"]
    return J({"ok": True, "run": dict(fu_run(code, "prepared"), text=b["text"]), "target": {"run_id": "run_0000000000000010", "code": code, "attempt": 1, "tab_key": TAB[code], "tab": {"state": "closed" if code == "P11" else "open"}}})


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/events": return route.continue_(url=f"http://127.0.0.1:{HUB}/events")
    if path == "/api/auth/me": return J({"db_enabled": True, "id": 1, "email": "usuario@exemplo.com", "name": "M", "is_admin": True})
    if path == "/api/config": return J(CFG)
    if path == "/api/models": return J({"claude": {"models": []}})
    if path == "/api/projects": return J({"folders": [], "quick": [], "default_parent": "", "scan_roots": [], "roots_setup": {"needed": False, "suggestions": []}})
    if path == "/api/obrain/config": return J(BRAIN_CFG)
    if path == "/api/obrain/conversation": return J(CONV())
    if path.startswith("/api/obrain/followups"): return followups_api(route, path, J)
    for step, state in (("opened", "opened"), ("sent", "sent"), ("fail", "failed")):
        if path == "/api/obrain/prompts/exec/" + step:
            code = route.request.post_data_json["run_id"].split("_")[2]
            return J({"ok": True, "run": fu_run(code, state)})
    if path == "/api/closed/reopen":
        STATE["calls"].append("reopen")
        return J({"error": "nao foi possivel reabrir a sessao"}, 500) if STATE["reopen_fail"] else J({"ok": True, "key": "fechada"})
    if path == "/api/send":
        STATE["calls"].append("send"); STATE["sent"] = route.request.post_data_json
        return J({"ok": True, "msg_id": STATE["sent"].get("msg_id")})
    if path.startswith("/api/obrain/prompts"): return prompts_api(route, path, J)
    if path == "/api/obrain/run": return J({"ok": True, "run": None, "messages": []})
    if path.startswith("/api/obrain/"): return J({"ok": True, "items": [], "runs": [], "messages": []})
    if path == "/api/update/status":
        if UPDATE["on"]:
            return J({"supported": True, "local": True, "state": "idle", "available": {"version": "0.2.0-rc99", "notes": "Notas sintéticas"}, "dismissed": True})
        return J({"supported": False})
    if path == "/api/bg_tasks": return J({"tasks": [], "waiting": None})
    if path in ("/api/bg_tasks/all",): return J({"tabs": []})
    if path in ("/api/claude-login/check",): return J({"state": "authenticated", "logged_in": True, "is_admin": True})
    if path.startswith("/api/claude-login/"): return J({"active": False, "state": "idle"})
    if path.startswith("/api/codex-login"): return J({"logged_in": False, "detail": "", "found": True})
    if path == "/api/telegram/status": return J({"enabled": False})
    if path == "/api/devices": return J({"devices": []})
    if path.startswith("/api/draft"): return J({"ok": True})
    if path == "/api/runs": return J({"runs": [], "pending": []})
    return J({}, 404)


def vis(pg, sel):
    return pg.locator(sel).first.is_visible()


def open_brain(ctx):
    pg = ctx.new_page(); pg.route("**/api/**", handler); errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.goto(BASE)
    pg.wait_for_selector(".scr.on", timeout=30000); pg.wait_for_timeout(900)
    pg.locator("[data-testid=mode-brain]:visible").first.click() if pg.locator("[data-testid=mode-brain]:visible").count() else pg.locator("[data-testid=home-brain]").click()
    pg.wait_for_selector("[data-testid=ob-picker-item]", timeout=10000); pg.locator("[data-testid=ob-picker-item]", has_text="projeto-alfa").first.click()
    pg.wait_for_selector("[data-testid=ob-scroll]", timeout=10000); pg.wait_for_timeout(1500)
    return pg, errs


def geom(pg):
    return pg.evaluate("""(() => { const s = document.querySelector('[data-testid=ob-scroll]'); const r = document.querySelector('.ob-composer').getBoundingClientRect();
      return {left: s.scrollHeight - s.clientHeight - s.scrollTop, top: s.scrollTop, cb: r.bottom, ct: r.top, vh: innerHeight, doc: document.scrollingElement.scrollTop, wide: document.scrollingElement.scrollWidth > innerWidth} })()""")


def chips(pg):
    return [e.get_attribute("data-code") for e in pg.locator("[data-testid=ob-pend-chip]").all()]


def tid(pg, t):
    return pg.locator(f"[data-testid={t}]")


def chip(pg, code):
    pg.locator(f"[data-testid=ob-pend-chip][data-code={code}]").click()


with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mobile in (("desktop", {"width": 1280, "height": 900}, False), ("mobile", {"width": 390, "height": 844}, True)):
        STATE.update(archived=set(), deleted=set(), calls=[], empty=False, dismissed=[], reopen_fail=True, n=0); FU.clear()
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
        pg, errs = open_brain(ctx)
        fus = lambda: [e.get_attribute("data-code") for e in pg.locator("[data-testid=ob-pend-fu]").all()]
        title = lambda: tid(pg, "ob-pend-toggle").inner_text()
        card = lambda c: pg.locator(f"[data-testid=ob-fu][data-code={c}]")
        check(tag + ": nao enviadas entram, inclusive com sessao encerrada", fus() == ["P10", "P11"], str(fus()))
        check(tag + ": contagem soma prompts e continuacoes", "Pendentes (5)" in title() and chips(pg) == ["P8", "P9", "P18"], title())
        btn = card("P11").locator("[data-testid=ob-fu-send]")
        check(tag + ": sessao encerrada oferece reabrir e enviar", "Reabrir aba e enviar" in btn.inner_text() and btn.is_enabled(), btn.inner_text())
        pg.screenshot(path=os.path.join(A.out, tag + "-1-faixa.png"))
        p10 = pg.locator("[data-testid=ob-pend-fu][data-code=P10]")
        p10.click(); tid(pg, "ob-pend-fu-goto").click()
        off = pg.evaluate("document.querySelector('[data-testid=ob-fu][data-code=P10]').getBoundingClientRect().top - document.querySelector('[data-testid=ob-scroll]').getBoundingClientRect().top")
        check(tag + ": ir ao cartao rola e destaca", -2 <= off < 40 and "ob-flash" in card("P10").get_attribute("class"), str(off))
        p10.click(); tid(pg, "ob-pend-fu-dismiss").click(); pg.wait_for_timeout(600)
        check(tag + ": dispensar tira da faixa", fus() == ["P11"] and "Pendentes (4)" in title() and "Arquivados (1)" in tid(pg, "ob-pend-archived").inner_text())
        other = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
        pg2, errs2 = open_brain(other)
        check(tag + ": dispensada some no outro aparelho", [e.get_attribute("data-code") for e in pg2.locator("[data-testid=ob-pend-fu]").all()] == ["P11"] and not errs2)
        other.close()
        tid(pg, "ob-pend-archived").click(); tid(pg, "ob-pend-fu-restore").click(); pg.wait_for_timeout(600)
        check(tag + ": restaurar devolve", fus() == ["P10", "P11"] and tid(pg, "ob-pend-archived").count() == 0 and STATE["dismissed"] == [])
        p10.click(); tid(pg, "ob-pend-fu-send").click()
        check(tag + ": enviar abre a confirmacao sem enviar", tid(pg, "ob-pend-fu-confirm").is_visible() and "Continue o P10." in tid(pg, "ob-pend-fu-sheet").inner_text() and STATE["calls"] == [], str(STATE["calls"]))
        pg.screenshot(path=os.path.join(A.out, tag + "-2-confirmar.png"))
        tid(pg, "ob-pend-fu-confirm").click(); pg.wait_for_timeout(1200)
        check(tag + ": confirmada envia uma vez e sai da faixa", STATE["calls"] == ["followup", "send"] and fus() == ["P11"] and "Pendentes (4)" in title(), str(STATE["calls"]) + str(fus()))
        STATE["calls"].clear()
        tid(pg, "ob-pend-fu").click(); tid(pg, "ob-pend-fu-send").click()
        check(tag + ": chip oferece reabrir e enviar", "Reabrir aba e enviar" in tid(pg, "ob-pend-fu-confirm").inner_text() and STATE["calls"] == [])
        pg.screenshot(path=os.path.join(A.out, tag + "-3-reabrir.png"))
        tid(pg, "ob-pend-fu-confirm").click(); pg.wait_for_timeout(1200)
        err = card("P11").locator("[data-testid=ob-fu-err]")
        check(tag + ": falha na reabertura mostra o motivo e nao envia", STATE["calls"] == ["followup", "reopen"] and "nao foi possivel reabrir" in err.inner_text(), str(STATE["calls"]))
        check(tag + ": falha mantem nao enviada e reenviavel", fus() == ["P11"] and "falhou" in tid(pg, "ob-pend-fu").inner_text() and btn.is_enabled() and "Reabrir aba e enviar" in btn.inner_text())
        pg.screenshot(path=os.path.join(A.out, tag + "-4-falha.png"))
        STATE["calls"].clear(); STATE["reopen_fail"] = False
        btn.dblclick(); pg.wait_for_timeout(1500)
        check(tag + ": um toque (ate duplo) reabre e envia uma vez", STATE["calls"] == ["followup", "reopen", "send"], str(STATE["calls"]))
        check(tag + ": enviada sai da faixa", fus() == [] and "Pendentes (3)" in title() and card("P11").get_attribute("data-view") == "sent", str(fus()))
        check(tag + ": sem rolagem lateral e sem erro de pagina", not geom(pg)["wide"] and not errs, str(errs))
        ctx.close()
    b.close()
vite.terminate()
subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
