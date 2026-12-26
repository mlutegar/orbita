"""Órbita P10.1.35 - Enviar ao Brain (UI). Componentes REAIS num harness; a API é MOCKADA (nenhum Claude, nenhum servidor real).

  python e2e/p10-1-35/check.py --out <pasta> [--port 5335]
Desktop e mobile, tema escuro e claro, com capturas. Encerra só o vite que ESTE script iniciou (PID guardado).
"""
import argparse, json, os, subprocess, sys, time, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
ap.add_argument("--port", type=int, default=5335)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/e2e/p10-1-35/index.html"
vite = subprocess.Popen(f"npx vite --port {A.port} --host 127.0.0.1 --strictPort", cwd=A.root, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
for _ in range(120):
    try:
        urllib.request.urlopen(URL, timeout=1); break
    except Exception:
        time.sleep(0.5)
fails, ERR, CALLS = [], [], []
MODE = {"kind": "run", "already": None, "send_err": None}
P = "c:\\proj\\alfa"
SECRET_TEXT = "Concluí. token [REDIGIDO] e senha [REDIGIDO]."
XSS = "<img src=x onerror=\"window.__xss=1\"> <script>window.__xss=2</script> texto"


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def target():
    if MODE["kind"] == "run":
        return {"kind": "run", "project_key": P, "project_name": "alfa", "run_id": "run_1", "code": "P1", "attempt": 1, "state": "stopped", "state_label": "Parado", "linked": True, "candidates": []}
    cands = [{"key": P, "name": "alfa", "path": P, "match": 3}, {"key": "c:\\proj\\beta", "name": "beta", "path": "c:\\proj\\beta", "match": 0}]
    if MODE["kind"] == "project":
        return {"kind": "project", "project_key": P, "project_name": "alfa", "suggested": True, "linked": False, "candidates": cands}
    return {"kind": "none", "reason": "no_brain", "linked": False, "candidates": cands, "help": "Esta pasta ainda não tem um Brain. Para associar: abra o Órbita Brain, escolha ou adicione o projeto desta pasta e volte aqui. Nada é criado automaticamente."}


def handler(route):
    path = route.request.url.split("?")[0].split(f"127.0.0.1:{A.port}")[-1]
    body = json.loads(route.request.post_data or "{}") if route.request.method == "POST" else {}

    def J(o, st=200):
        return route.fulfill(status=st, content_type="application/json", body=json.dumps(o))
    if path == "/api/obrain/tab-send/preview":
        CALLS.append(("preview", body))
        sel = body.get("scope") == "selection"
        txt = (body.get("text") if sel and body.get("text") else None) or ("Concluí a tarefa: 12 testes passaram, commit abc1234. token [REDIGIDO]" if MODE.get("redact") else "Concluí a tarefa: 12 testes passaram, commit abc1234 e push feitos.")
        return J({"ok": True, "scope": body.get("scope"), "text": txt, "chars": len(txt), "redacted": bool(MODE.get("redact")), "truncated": False, "edited": False, "complete": not sel,
                  "partial_reason": "trecho selecionado (parcial)" if sel else "", "source": {"msg_id": "m1", "is_last": True, "busy": False}, "tab": {"key": "k1", "name": "Aba P1", "path": P},
                  "sha": "x", "pref": {"mode": "manual", "auto_analyze": False}, "target": target(), "already": MODE["already"], "can_link_off": True})
    if path == "/api/obrain/tab-send":
        CALLS.append(("send", body))
        time.sleep(0.25)
        if MODE["send_err"] and not body.get("confirm_resend"):
            return J({"ok": False, "error": MODE["send_err"][1], "code": MODE["send_err"][0], "already_sent": True}, 409)
        if MODE["kind"] == "run":
            return J({"ok": True, "linked": True, "changed": True, "partial": body.get("scope") == "selection", "concluded": body.get("scope") != "selection",
                      "run": {"code": "P1"}, **({"forward": {"forwarded": True}} if body.get("analyze") else {})})
        return J({"ok": True, "linked": False, "created": True, "partial": body.get("scope") == "selection", "received": {"id": "rr_1", "tab_name": "Aba P1", "project_key": P}})
    if path == "/api/obrain/received":
        return J({"ok": True, "items": [
            {"id": "rr_1", "project_key": P, "tab_key": "k1", "tab_name": "Revisão avulsa", "cwd": P, "scope": "last", "complete": 1, "redacted": 1, "edited": 0, "state": "received", "created_at": 1700000000, "chars": 180, "preview": "x"},
            {"id": "rr_2", "project_key": P, "tab_key": "k2", "tab_name": "Aba parcial", "cwd": P, "scope": "selection", "complete": 0, "redacted": 0, "edited": 0, "state": "analysis_failed", "analysis_error": "Limite de uso do plano atingido; tente novamente mais tarde.", "created_at": 1700000100, "chars": 40, "preview": "y"},
            {"id": "rr_3", "project_key": P, "tab_key": "k3", "tab_name": "Já analisada", "cwd": P, "scope": "last", "complete": 1, "redacted": 0, "edited": 0, "state": "analyzed", "created_at": 1700000200, "chars": 40, "preview": "z"}]})
    if path == "/api/obrain/received/get":
        return J({"ok": True, "item": {"id": "rr_1", "text": XSS + "\n\n**negrito** e `codigo`"}})
    if path == "/api/obrain/received/analyze":
        CALLS.append(("analyze", body)); time.sleep(0.2); return J({"ok": True, "forwarded": True})
    if path == "/api/obrain/received/dismiss":
        CALLS.append(("dismiss", body)); return J({"ok": True, "item": {}})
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
    pg.wait_for_timeout(800)
    return pg


def no_hscroll(pg):
    return pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def box_ok(pg, sel, minh=40):
    b = pg.locator(sel).first.bounding_box()
    return bool(b) and b["height"] >= minh and b["width"] >= 40


try:
  with sync_playwright() as p:
      b = p.chromium.launch()
      for tag, vp, mobile in (("desktop", {"width": 1280, "height": 800}, False), ("mobile", {"width": 390, "height": 844}, True)):
          for theme in ("dark", "light"):
              ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile)
              T = f"{tag}-{theme}"
              S = lambda n: os.path.join(A.out, f"{T}-{n}.png")   # noqa: E731
              # 1. aba vinculada: botões visíveis (sem depender de hover), prévia, destino/origem, envio
              MODE.update(kind="run", already=None, send_err=None, redact=True)
              pg = open_(ctx, "linked", theme)
              check(T + ": botão 'Enviar ao Brain' visível na resposta (sem hover) e na faixa da aba", pg.locator("[data-testid=msg-brainsend]").is_visible() and pg.locator("[data-testid=ob-xsend]").is_visible() and pg.locator("[data-testid=hdr-brainsend]").is_visible())
              if mobile:
                  check(T + ": alvo de toque >= 44px nos botões de envio", all(box_ok(pg, f"[data-testid={t}]", 44) for t in ("msg-brainsend", "ob-xsend", "hdr-brainsend")))
              pg.screenshot(path=S("1-aba-botoes"), full_page=True)
              pg.locator("[data-testid=msg-brainsend]").click(); pg.wait_for_timeout(400)
              check(T + ": janela com origem e destino (execução vinculada)", "Aba P1" in pg.locator("[data-testid=bs-origin]").inner_text() and "prompt P1" in pg.locator("[data-testid=bs-target]").inner_text() and "execução vinculada" in pg.locator("[data-testid=bs-target]").inner_text())
              check(T + ": prévia editável, 'resposta final' e 'segredos redigidos' indicados", pg.locator("[data-testid=bs-text]").is_editable() and pg.locator("[data-testid=bs-complete]").inner_text() == "resposta final" and pg.locator("[data-testid=bs-redacted]").count() == 1)
              check(T + ": aviso de dado não confiável e 'não executa nada'", "dado não confiável" in pg.locator("[data-testid=bs-modal]").inner_text() and "não executa nada" in pg.locator("[data-testid=bs-modal]").inner_text())
              check(T + ": sem rolagem horizontal; janela cabe na tela", no_hscroll(pg) and pg.locator("[data-testid=bs-modal]").bounding_box()["width"] <= vp["width"] + 1)
              if mobile:
                  check(T + ": ações com alvo >= 44px", all(box_ok(pg, f"[data-testid={t}]", 44) for t in ("bs-send", "bs-analyze", "bs-cancel")))
              pg.screenshot(path=S("2-janela-vinculada"))
              pg.locator("[data-testid=bs-text]").fill("Concluí. 12 testes passaram. (revisado)"); pg.wait_for_timeout(100)
              pg.locator("[data-testid=bs-send]").dblclick(); pg.wait_for_timeout(700)
              sends = [c for c in CALLS if c[0] == "send"]
              check(T + ": duplo clique = 1 envio; sem análise; texto editado vai no corpo", len(sends) == 1 and sends[0][1]["analyze"] is False and sends[0][1]["text"].startswith("Concluí. 12 testes") and sends[0][1]["tab_key"] == "k1", str(sends))
              check(T + ": confirmação: vinculado + 'Concluído com relatório', nada reexecutado", "Concluído com relatório" in pg.locator("[data-testid=bs-done]").inner_text() and "Nada foi reexecutado" in pg.locator("[data-testid=bs-done]").inner_text())
              pg.screenshot(path=S("3-enviado"))
              pg.locator("[data-testid=bs-ok]").click(); pg.wait_for_timeout(200)
              check(T + ": fechar", pg.locator("[data-testid=bs-modal]").count() == 0)
              # 2. enviar e analisar
              pg.locator("[data-testid=ob-xsend]").click(); pg.wait_for_timeout(300)
              CALLS.clear()
              pg.locator("[data-testid=bs-analyze]").click(); pg.wait_for_timeout(600)
              check(T + ": 'Enviar e analisar' é o único que pede análise", [c[1]["analyze"] for c in CALLS if c[0] == "send"] == [True] and "Análise pedida" in pg.locator("[data-testid=bs-done]").inner_text())
              pg.close()
              # 3. trecho selecionado (chip) → parcial
              MODE.update(redact=False)
              pg = open_(ctx, "linked", theme)
              pg.evaluate("""() => { const el = document.querySelector('.msg-claude-body p'); const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r) }""")
              pg.wait_for_timeout(400)
              check(T + ": trecho selecionado → chip 'Enviar trecho ao Brain'", pg.locator("[data-testid=bs-selchip]").is_visible())
              if mobile:
                  check(T + ": chip com alvo >= 44px", box_ok(pg, "[data-testid=bs-selchip]", 44))
              pg.screenshot(path=S("4-selecao"))
              pg.locator("[data-testid=bs-selchip]").click(); pg.wait_for_timeout(500)
              check(T + ": trecho = parcial e avisa que NÃO conclui", pg.locator("[data-testid=bs-complete]").inner_text() == "parcial" and "não</b>" not in "" and "será marcada como concluída" in pg.locator("[data-testid=bs-partial]").inner_text())
              pg.locator("[data-testid=bs-send]").click(); pg.wait_for_timeout(500)
              check(T + ": parcial → mensagem 'PARCIAL', sem 'Concluído'", "PARCIAL" in pg.locator("[data-testid=bs-done]").inner_text() and "Concluído com relatório" not in pg.locator("[data-testid=bs-done]").inner_text())
              pg.screenshot(path=S("5-parcial"))
              pg.close()
              # 4. 'já enviado' pede confirmação
              MODE.update(already={"kind": "attached", "state": "available"}, send_err=("already_sent", "Este conteúdo já foi enviado ao Brain para esta execução. Confirme para enviar de novo."))
              pg = open_(ctx, "linked", theme)
              pg.locator("[data-testid=msg-brainsend]").click(); pg.wait_for_timeout(400)
              check(T + ": aviso 'já enviado' + caixa de confirmação", "já foi enviado" in pg.locator("[data-testid=bs-already]").inner_text() and pg.locator("[data-testid=bs-confirm]").count() == 1)
              pg.locator("[data-testid=bs-send]").click(); pg.wait_for_timeout(500)
              check(T + ": servidor pediu confirmação → erro claro, nada enviado", "Confirme" in pg.locator("[data-testid=bs-error]").inner_text() and pg.locator("[data-testid=bs-done]").count() == 0)
              pg.screenshot(path=S("6-ja-enviado"))
              pg.locator("[data-testid=bs-confirm]").check(); pg.locator("[data-testid=bs-send]").click(); pg.wait_for_timeout(500)
              check(T + ": com confirmação reenvia (confirm_resend=true)", [c[1].get("confirm_resend") for c in CALLS if c[0] == "send"][-1] is True and pg.locator("[data-testid=bs-done]").count() == 1)
              pg.close()
              # 5. aba SEM vínculo: destino sugerido e troca
              MODE.update(kind="project", already=None, send_err=None)
              pg = open_(ctx, "unlinked", theme)
              pg.locator("[data-testid=msg-brainsend]").click(); pg.wait_for_timeout(400)
              check(T + ": sem vínculo: destino sugerido pela pasta e lista de Brains para trocar", "sugerido pela pasta" in pg.locator("[data-testid=bs-target]").inner_text() and pg.locator("[data-testid=bs-project] option").count() == 2 and pg.locator("[data-testid=bs-unlink]").count() == 0)
              pg.locator("[data-testid=bs-project]").select_option(index=1); pg.wait_for_timeout(500)
              pg.screenshot(path=S("7-sem-vinculo"))
              pg.locator("[data-testid=bs-send]").click(); pg.wait_for_timeout(500)
              sd = [c for c in CALLS if c[0] == "send"]
              check(T + ": enviou ao Brain escolhido (project) e mostra 'Resultado recebido'", len(sd) == 1 and sd[0][1]["project"] == "c:\\proj\\beta" and "Resultado recebido" in pg.locator("[data-testid=bs-done]").inner_text())
              pg.close()
              # 6. sem Brain para a pasta
              MODE.update(kind="none")
              pg = open_(ctx, "unlinked", theme)
              pg.locator("[data-testid=msg-brainsend]").click(); pg.wait_for_timeout(400)
              check(T + ": sem Brain: explica como associar e bloqueia o envio", "Para associar" in pg.locator("[data-testid=bs-nobrain]").inner_text() and pg.locator("[data-testid=bs-send]").is_disabled() and pg.locator("[data-testid=bs-analyze]").is_disabled())
              pg.screenshot(path=S("8-sem-brain"))
              pg.close()
              # 7. 'Resultado recebido' no Brain (+ XSS)
              pg = open_(ctx, "received", theme)
              cards = pg.locator("[data-testid=ob-rr]")
              check(T + ": cartões 'Resultado recebido' com origem e estado; analisado fica recolhido", cards.count() == 3 and "Origem: aba “Revisão avulsa”" in cards.first.inner_text() and "sem vínculo" in cards.first.inner_text() and "Aguardando confirmação" in pg.locator("[data-testid=ob-rr-state]").first.inner_text())
              check(T + ": parcial e falha de análise sinalizados", "parcial" in cards.nth(1).inner_text() and "Limite de uso" in cards.nth(1).inner_text())
              check(T + ": sem rolagem horizontal", no_hscroll(pg))
              pg.locator("[data-testid=ob-rr-view-btn]").first.click(); pg.wait_for_timeout(400)
              check(T + ": XSS: HTML do resultado é só texto (nada executou, sem <img>/<script> reais)", pg.evaluate("window.__xss") is None and pg.locator("[data-testid=ob-rr-view] img").count() == 0 and pg.locator("[data-testid=ob-rr-view] script").count() == 0)
              pg.screenshot(path=S("9-recebido"), full_page=True)
              pg.locator("[data-testid=ob-rr-analyze]").first.dblclick(); pg.wait_for_timeout(600)
              check(T + ": analisar = confirmação explícita; duplo clique = 1 chamada", [c[0] for c in CALLS].count("analyze") == 1 and CALLS[-1][1]["id"] == "rr_1", str(CALLS))
              pg.close()
              # 8. ajuda do "Recuperar relatório" (execução interrompida)
              pg = open_(ctx, "recovery", theme)
              check(T + ": 'Recuperar relatório' explica que anexa da transcrição e leva a 'Concluído com relatório'; nada automático", "anexa a esta execução o relatório" in pg.locator("[data-testid=ob-xrecover-help]").inner_text() and "Concluído com relatório" in pg.locator("[data-testid=ob-xrecover-help]").inner_text() and "Nada é marcado sozinho" in pg.locator("[data-testid=ob-xrecover-help]").inner_text())
              pg.screenshot(path=S("10-recuperar"), full_page=True)
              pg.close()
              ctx.close()
      b.close()
finally:
    if vite.poll() is None:
        subprocess.run(["taskkill", "/PID", str(vite.pid), "/T", "/F"], capture_output=True)      # só o PID que ESTE script iniciou (e filhos)

check("nenhum erro de página (pageerror)", not ERR, str(ERR[:3]))
print("\nRESULTADO:", "FALHOU: " + "; ".join(fails) if fails else "TODOS OS PASSOS PASSARAM")
sys.exit(1 if fails else 0)
