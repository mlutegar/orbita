"""Órbita P10.1.32 - sugestão de encerramento de sessões concluídas (UI). Componentes REAIS num harness; a API é MOCKADA (nenhum Claude, nenhum servidor).

  python e2e/p10-1-32/check.py --out <pasta> [--port 5332]
"""
import argparse, json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5332)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/e2e/p10-1-32/index.html"
vite = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    try:
        urllib.request.urlopen(URL, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def item(rid, code, tab, **kw):
    return dict({"run_id": rid, "code": code, "attempt": 1, "tab_key": tab, "project": "c:\\proj\\alfa", "eligible": True, "suggest": True, "dismissed": False,
                 "blockers": [], "warn": "", "git": {"state": "clean", "count": 0}}, **kw)


ST = {}


def reset(**kw):
    ST.clear()
    ST.update(calls=[], mode="suggest", items=[item("run_1", "P1", "k1"), item("run_2", "P2", "k2", warn="alterações não verificáveis"), item("run_3", "P3", "k3")], **kw)


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    body = json.loads(route.request.post_data or "{}") if route.request.method == "POST" else {}

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/obrain/session-wrap":
        return J({"ok": True, "mode": ST["mode"], "items": ST["items"]})
    if path == "/api/obrain/session-wrap/dismiss":
        ST["calls"].append(("dismiss", body))
        for i in ST["items"]:
            if i["run_id"] == body["run_id"]: i.update(dismissed=True, suggest=False)
        return J({"ok": True, "dismissed": True})
    if path == "/api/obrain/session-wrap/close":
        ST["calls"].append(("close", body))
        res = []
        for rid in body["run_ids"]:
            it = next(i for i in ST["items"] if i["run_id"] == rid)
            res.append({"run_id": rid, "result": "closed"}); ST["items"].remove(it)
        return J({"ok": True, "results": res, "closed": len(res)})
    if path == "/api/obrain/session-wrap/pref":
        if body: ST["calls"].append(("pref", body)); ST["mode"] = body["mode"]
        return J({"ok": True, "pref": {"mode": ST["mode"]}})
    if path == "/api/closed/reopen":
        ST["calls"].append(("reopen", body)); return J({"ok": True, "key": body.get("key")})
    if path == "/api/obrain/prompts/runs": return J({"ok": True, "runs": [], "pref": {"mode": "manual", "auto_analyze": False}})
    if path.startswith("/api/obrain/") and path.endswith("report-pref"): return J({"ok": True, "pref": {"mode": "manual", "auto_analyze": False}})
    if path == "/api/obrain/cfg": return J({"ok": True, "projects": [], "bases": [], "engines": [], "associations": {}})
    if path.startswith("/api/runs"): return J({"runs": [], "pending": []})
    return J({"ok": False}, 404)


def open_(ctx, scene, theme):
    reset()
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: ERR.append(str(e)))
    pg.route("**/api/**", handler)
    pg.goto(f"{URL}?scene={scene}&theme={theme}")
    pg.wait_for_timeout(900)
    return pg


ERR = []
try:
  with sync_playwright() as p:
      b = p.chromium.launch()
      for tag, vp, mobile in (("desktop", {"width": 1280, "height": 800}, False), ("mobile", {"width": 390, "height": 844}, True)):
          for theme in ("dark", "light"):
              ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
              T = f"{tag}-{theme}"
              # 1) faixa na aba técnica
              pg = open_(ctx, "tab", theme)
              check(T + ": faixa na aba mostra 'Função concluída — fechar sessão?'", "Função concluída — fechar sessão?" in pg.locator("[data-testid=ob-wrap-strip]").inner_text())
              check(T + ": botões Fechar e Manter aberta", pg.locator("[data-testid=ob-wrap-close]").count() == 1 and pg.locator("[data-testid=ob-wrap-keep]").count() == 1)
              pg.screenshot(path=os.path.join(A.out, f"{T}-1-faixa-na-aba.png"))
              pg.locator("[data-testid=ob-wrap-keep]").click(); pg.wait_for_timeout(500)
              check(T + ": 'Manter aberta' dispensa sem fechar", pg.locator("[data-testid=ob-wrap-strip]").count() == 0 and [c[0] for c in ST["calls"]] == ["dismiss"])
              pg.close()
              # 2) bloco do prompt: sugestão + aviso, Fechar
              pg = open_(ctx, "block", theme)
              strips = pg.locator("[data-testid=ob-wrap-strip]")
              check(T + ": bloco do prompt mostra a sugestão", strips.count() >= 1)
              check(T + ": aviso 'alterações não verificáveis' quando o git não verifica", "alterações não verificáveis" in pg.locator("[data-testid=ob-xrun]").nth(1).inner_text())
              pg.screenshot(path=os.path.join(A.out, f"{T}-2-bloco-do-prompt.png"))
              pg.locator("[data-testid=ob-wrap-close]").first.click(); pg.wait_for_timeout(600)
              check(T + ": Fechar chama o servidor com a execução certa", ST["calls"] and ST["calls"][0][0] == "close" and ST["calls"][0][1]["run_ids"] == ["run_1"], str(ST["calls"]))
              check(T + ": nada fecha sozinho (só 1 chamada de fechamento, por clique)", len([c for c in ST["calls"] if c[0] == "close"]) == 1)
              pg.close()
              # 3) lote com confirmação
              pg = open_(ctx, "batch", theme)
              check(T + ": lote discreto 'N sessões concluídas podem ser fechadas'", "3 sessões concluídas podem ser fechadas" in pg.locator("[data-testid=ob-wrap-batch-open]").inner_text())
              pg.locator("[data-testid=ob-wrap-batch-open]").click()
              check(T + ": lista as sessões antes de confirmar", pg.locator(".ob-wrap-row").count() == 3 and not ST["calls"])
              pg.screenshot(path=os.path.join(A.out, f"{T}-3-lote-confirmacao.png"))
              pg.locator(".ob-wrap-row input").nth(2).uncheck()
              pg.locator("[data-testid=ob-wrap-batch-confirm]").click(); pg.wait_for_timeout(600)
              check(T + ": lote fecha só as selecionadas", ST["calls"] and ST["calls"][0][1]["run_ids"] == ["run_1", "run_2"], str(ST["calls"]))
              pg.close()
              # 4) sessão encerrada · Reabrir
              pg = open_(ctx, "closed", theme)
              check(T + ": 'Sessão encerrada · Reabrir' no bloco do prompt", "Sessão encerrada" in pg.locator("[data-testid=ob-closed-session]").inner_text())
              pg.screenshot(path=os.path.join(A.out, f"{T}-4-sessao-encerrada.png"))
              pg.locator("[data-testid=ob-closed-reopen]").click(); pg.wait_for_timeout(500)
              check(T + ": Reabrir usa /api/closed/reopen com a aba vinculada (sem nova execução)", ST["calls"] == [("reopen", {"key": "k1"})], str(ST["calls"]))
              pg.close()
              # 5) inventário: nunca mais "aba missing"
              pg = open_(ctx, "inventory", theme)
              txt = pg.locator(".ob-orch-inv").inner_text()
              check(T + ": inventário mostra 'Sessão encerrada · Reabrir' e não 'aba missing'", "Sessão encerrada" in txt and "Reabrir" in txt and "missing" not in txt, txt.replace("\n", " | "))
              pg.screenshot(path=os.path.join(A.out, f"{T}-5-inventario.png"))
              pg.close()
              # 6) configuração
              pg = open_(ctx, "settings", theme)
              pg.wait_for_selector("[data-testid=ob-pref-wrap]", timeout=8000)
              check(T + ": padrão = Sugerir fechamento", pg.locator("[data-testid=ob-pref-wrap-suggest]").is_checked())
              pg.locator("[data-testid=ob-pref-wrap]").scroll_into_view_if_needed()
              pg.locator("[data-testid=ob-pref-wrap-manual]").click(); pg.wait_for_timeout(400)
              check(T + ": escolher Manual persiste via API", ("pref", {"mode": "manual"}) in ST["calls"])
              pg.locator("[data-testid=ob-pref-wrap]").screenshot(path=os.path.join(A.out, f"{T}-6-configuracao.png"))
              pg.close()
              ctx.close()
      check("sem erros de página", not ERR, str(ERR[:2]))
      b.close()

finally:
  subprocess.run("taskkill /F /T /PID %d" % vite.pid, shell=True, capture_output=True)   # só o PID que ESTE script iniciou (árvore inteira, antes de terminate)
  vite.terminate()
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
