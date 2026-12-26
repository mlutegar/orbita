"""Órbita P10.1.33 - estado real e recuperação (UI). Componentes REAIS num harness; a API é MOCKADA (nenhum Claude, nenhum servidor real).

  python e2e/p10-1-33/check.py --out <pasta> [--port 5333]
"""
import argparse, json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5333)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/e2e/p10-1-33/index.html"
vite = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    try:
        urllib.request.urlopen(URL, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails, ERR, CALLS = [], [], []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    body = json.loads(route.request.post_data or "{}") if route.request.method == "POST" else {}

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/obrain/prompts/runs/resume":
        CALLS.append(("resume", body)); return J({"ok": True, "key": "k_new", "already_open": False, "run": None})
    if path == "/api/obrain/prompts/runs/recover-report":
        CALLS.append(("recover", body)); return J({"ok": True, "changed": True, "run": None})
    if path == "/api/obrain/prompts/delete-preview":
        return J({"ok": True, "code": "P1", "has_sessions": True, "active": False, "default": "keep",
                  "sessions": [{"run_id": "run_1", "attempt": 1, "tab_key": "k1", "claude_session_id": "abcdef12345", "state": "interrupted", "label": "Interrompido · recuperável", "tab": "missing"}]})
    if path == "/api/obrain/prompts/delete":
        CALLS.append(("delete", body)); return J({"ok": True})
    if path == "/api/obrain/prompts/runs": return J({"ok": True, "runs": [], "pref": {"mode": "manual", "auto_analyze": False}})
    if path.endswith("report-pref"): return J({"ok": True, "pref": {"mode": "manual", "auto_analyze": False}})
    if path.startswith("/api/runs"): return J({"runs": [], "pending": []})
    if path.startswith("/api/obrain/session-wrap"): return J({"ok": True, "mode": "suggest", "items": []})
    return J({"ok": False}, 404)


def open_(ctx, scene, theme):
    CALLS.clear()
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: ERR.append(str(e)))
    pg.route("**/api/**", handler)
    pg.goto(f"{URL}?scene={scene}&theme={theme}")
    pg.wait_for_timeout(900)
    return pg


try:
  with sync_playwright() as p:
      b = p.chromium.launch()
      for tag, vp, mobile in (("desktop", {"width": 1280, "height": 800}, False), ("mobile", {"width": 390, "height": 844}, True)):
          for theme in ("dark", "light"):
              ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
              T = f"{tag}-{theme}"
              pg = open_(ctx, "states", theme)
              labels = [x.inner_text() for x in pg.locator("[data-testid=ob-xstate]").all()]
              check(T + ": rótulos reais (fonte única)", labels == ["Executando", "Parado", "Desconhecido", "Concluído com relatório",
                                                                      "Concluído com relatório · recuperado (pode estar incompleto)", "Excluído"], str(labels))
              whole = pg.locator("body").inner_text()
              check(T + ": nunca aparece 'aba missing' nem 'Interrompido / desconhecido'", "missing" not in whole.lower() and "Interrompido / desconhecido" not in whole)
              check(T + ": só interrompido/parado/desconhecido mostram o motivo + 'Nada foi reexecutado'", pg.locator("[data-testid=ob-xrecovery]").count() == 2 and "Nada foi reexecutado" in pg.locator("[data-testid=ob-xrecovery]").first.inner_text())
              pg.screenshot(path=os.path.join(A.out, f"{T}-1-estados.png"), full_page=True)
              pg.close()
              pg = open_(ctx, "interrupted", theme)
              check(T + ": 'Interrompido · recuperável' com Retomar sessão e Recuperar relatório", pg.locator("[data-testid=ob-xstate]").inner_text() == "Interrompido · recuperável"
                    and pg.locator("[data-testid=ob-xresume]").count() == 1 and pg.locator("[data-testid=ob-xrecover]").count() == 1)
              pg.screenshot(path=os.path.join(A.out, f"{T}-2-interrompido.png"))
              pg.locator("[data-testid=ob-xresume]").dblclick(); pg.wait_for_timeout(500)
              check(T + ": duplo clique em Retomar = 1 chamada (botão travado)", [c[0] for c in CALLS].count("resume") == 1 and CALLS[0][1] == {"run_id": "run_1"}, str(CALLS))
              check(T + ": aviso 'prompt NÃO foi reenviado'", "NÃO foi reenviado" in pg.locator("[data-testid=ob-xrecovery-note]").inner_text())
              pg.screenshot(path=os.path.join(A.out, f"{T}-3-retomada.png"))
              pg.locator("[data-testid=ob-xrecover]").click(); pg.wait_for_timeout(500)
              check(T + ": Recuperar relatório chama o servidor uma vez", [c[0] for c in CALLS].count("recover") == 1)
              pg.close()
              pg = open_(ctx, "delete", theme)
              pg.locator("[data-testid=ob-pcard-delete]").click(); pg.wait_for_selector("[data-testid=ob-delete-dialog]")
              check(T + ": exclusão avisa da sessão e o padrão é manter", pg.locator("[data-testid=ob-delete-keep]").is_checked() and pg.locator("[data-testid=ob-delete-sessions]").count() == 1)
              pg.screenshot(path=os.path.join(A.out, f"{T}-4-excluir-aviso.png"))
              pg.locator("[data-testid=ob-delete-close]").check()
              check(T + ": 'Encerrar também' exige confirmação (botão desabilitado)", pg.locator("[data-testid=ob-delete-go]").is_disabled())
              pg.screenshot(path=os.path.join(A.out, f"{T}-5-excluir-encerrar.png"))
              pg.locator("[data-testid=ob-delete-confirm]").check(); pg.locator("[data-testid=ob-delete-go]").click(); pg.wait_for_timeout(500)
              check(T + ": exclusão envia session=close + confirm", CALLS and CALLS[-1][1].get("session") == "close" and CALLS[-1][1].get("confirm") is True, str(CALLS))
              pg.close()
              ctx.close()
      b.close()
finally:
    vite.kill()
check("sem erros de página", not ERR, str(ERR[:3]))
print("\nRESULTADO:", "FALHOU: " + "; ".join(fails) if fails else "OK")
sys.exit(1 if fails else 0)
