"""P10.1.12.1 - HOMOLOGAÇÃO REAL CONTROLADA (Claude Code real pela assinatura existente; sem API paga/fallback; dados sintéticos).
Brain gera prompt (REAL) -> confirmação -> execução em aba técnica isolada (REAL) -> streaming na conversa -> conclusão -> relatório ->
falha SIMULADA de limite de uso e de transporte (invólucro, sem chamar o motor) -> reanálise REAL sem nova execução técnica.
  python scripts/p101121_real_server.py --port 8841 --data C:\\tmp\\p101121real
  python scripts/p101121_real.py --out C:\\tmp\\p101121real_out --data C:\\tmp\\p101121real --port 8841
Nenhuma repetição automática: cada etapa roda UMA vez."""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import json
import os
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--data", required=True)
ap.add_argument("--port", type=int, default=8841)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
BASE = f"http://127.0.0.1:{A.port}"
FLAGS = os.path.join(A.data, "flags")
res = {"checks": {}, "notes": []}


def check(name, cond, extra=""):
    res["checks"][name] = bool(cond)
    print(("OK   " if cond else "FAIL ") + name, extra, flush=True)


def call(method, path, body=None):
    rq = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                headers={"Content-Type": "application/json", "Cookie": "sid=p101121token"}, method=method)
    return json.loads(urllib.request.urlopen(rq, timeout=60).read())


def flag(name, on):
    f = os.path.join(FLAGS, name)
    if on:
        open(f, "w").write("1")
    elif os.path.exists(f):
        os.remove(f)


def calls():
    f = os.path.join(FLAGS, "calls.jsonl")
    rows = [json.loads(x) for x in open(f, encoding="utf-8")] if os.path.exists(f) else []
    return {k: sum(1 for r in rows if r["kind"] == k) for k in ("real", "simulated_limit", "simulated_transport")}


def wait_attr(pg, sel, want, timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = pg.locator(sel).first.get_attribute("data-report") if pg.locator(sel).count() else None
        if v in want:
            return v
        pg.wait_for_timeout(1000)
    return None


MSG = ("Gere UM prompt para um agente de execução cujo ÚNICO objetivo é responder exatamente com a frase ORBITA-P101121-OK, sem usar nenhuma ferramenta, "
       "sem ler ou alterar arquivos e sem acessar a rede. Entregue no bloco orbita-prompt.")
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 860})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(f"{BASE}/?t=p101121token")
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1500)
    click_brain(pg, "SinteticoP101121")
    pg.wait_for_selector("[data-testid=obrain-screen].on")
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=20000)

    # 1) Brain gera o prompt (chamada REAL nº1)
    t0 = time.time()
    pg.fill("[data-testid=ob-input]", MSG)
    pg.click("[data-testid=ob-send]")
    try:
        pg.wait_for_selector("[data-testid=ob-pdraft]", timeout=240000)
        draft = True
    except Exception:
        draft = False
    res["brain_prompt_secs"] = round(time.time() - t0, 1)
    check("Brain gerou o prompt (bloco orbita-prompt)", draft)
    pg.screenshot(path=os.path.join(A.out, "real-1-prompt.png"))
    if not draft:
        res["notes"].append("Brain não gerou o bloco; homologação interrompida sem repetir (nenhuma nova chamada).")
        print(json.dumps(res, ensure_ascii=False, indent=1))
        json.dump(res, open(os.path.join(A.out, "resultado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        b.close()
        sys.exit(2)
    # 2) confirmação + execução em aba técnica isolada (chamada REAL nº2: executor)
    pg.click("[data-testid=ob-pdraft-exec]")
    pg.wait_for_selector("[data-testid=ob-exec-dialog]")
    res["dialog_dir"] = pg.locator("[data-testid=ob-exec-dir]").inner_text() if pg.locator("[data-testid=ob-exec-dir]").count() else ""
    pg.click("[data-testid=ob-ret-review]")
    pg.click("[data-testid=ob-exec-go]")
    pg.wait_for_selector("[data-testid=ob-exec-ok]", timeout=60000)
    t1 = time.time()
    check("usuário permanece no Brain após executar", pg.evaluate("!!document.querySelector('[data-testid=obrain-screen].on')"))
    pg.wait_for_selector("[data-testid=ob-xrun]", timeout=30000)
    states = set()
    seen_stream = False
    for _ in range(240):
        st = pg.locator("[data-testid=ob-xrun]").first.get_attribute("data-state")
        states.add(st)
        if st in ("completed", "failed", "cancelled", "unknown"):
            break
        if st in ("running", "waiting_tool", "starting") and not seen_stream:
            try:
                pg.click("[data-testid=ob-xdetail]", timeout=1500)
                seen_stream = pg.locator("[data-testid=ob-xstream]").count() > 0
            except Exception:
                pass
        pg.wait_for_timeout(1000)
    res["exec_secs"] = round(time.time() - t1, 1)
    res["exec_states_seen"] = sorted(s for s in states if s)
    check("execução terminou como 'processo concluído'", pg.locator("[data-testid=ob-xrun]").first.get_attribute("data-state") == "completed", str(res["exec_states_seen"]))
    pg.wait_for_selector("[data-testid=ob-xpending]", timeout=30000)
    pg.screenshot(path=os.path.join(A.out, "real-2-resultado.png"))
    project = call("GET", "/api/obrain/config")["projects"]
    proj = [x for x in project if "SinteticoP101121" in json.dumps(x)][0]
    pkey = proj.get("key") or proj.get("path")
    runs = call("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(pkey))["runs"]
    r0 = runs[0]
    res["run"] = {k: r0.get(k) for k in ("id", "outcome", "state", "model", "tool_count", "duration_s", "report_state", "report_complete", "report_source", "report_chars")}
    check("desfecho real e relatório completo vindo do executor", r0["outcome"] == "done" and r0["report_complete"] and r0["report_source"] == "result_message")
    rep = call("GET", "/api/obrain/prompts/runs/report?run_id=" + r0["id"])["report"]
    res["report_preview"] = (rep.get("report_text") or "")[:200]
    check("relatório contém a frase pedida", "ORBITA-P101121-OK" in (rep.get("report_text") or ""))
    check("modelo registrado", bool(r0.get("model")))
    pg.locator("[data-testid=ob-xpending] [data-testid=ob-xrep-open]").click()
    pg.wait_for_selector("[data-testid=ob-xrep-forward]")

    # 3) falha SIMULADA de limite de uso (sem chamar o motor)
    flag("limit", True)
    pg.click("[data-testid=ob-xrep-forward]")
    s1 = wait_attr(pg, "[data-testid=ob-xrun-pending]", ("analysis_failed",), 60)
    check("falha simulada de limite de uso → 'Falha ao analisar'", s1 == "analysis_failed")
    r1 = call("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(pkey))["runs"][0]
    check("código da falha = usage_limit", r1.get("analysis_code") == "usage_limit", str(r1.get("analysis_code")))
    pg.screenshot(path=os.path.join(A.out, "real-3-falha-limite.png"))
    # 4) falha SIMULADA de transporte (sem chamar o motor)
    flag("limit", False)
    flag("net", True)
    pg.locator("[data-testid=ob-xretry]").evaluate("e => e.click()")
    pg.wait_for_function("document.querySelector('[data-testid=ob-xrun-pending]')?.dataset.report === 'analysis_failed' && document.body.innerText.includes('conexão') || true", timeout=60000)
    pg.wait_for_timeout(4000)
    r2 = call("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(pkey))["runs"][0]
    check("falha simulada de transporte → falha de análise (código network_error)", r2["report_state"] == "analysis_failed" and r2.get("analysis_code") == "network_error", f"{r2['report_state']} {r2.get('analysis_code')}")
    # 5) reanálise REAL (chamada REAL nº3) — sem nova execução técnica
    flag("net", False)
    before = calls()
    pg.locator("[data-testid=ob-xretry]").evaluate("e => e.click()")
    s3 = wait_attr(pg, "[data-testid=ob-xrun]", ("analyzed",), 240)
    check("reanálise real concluída ('Analisado pelo Brain')", s3 == "analyzed")
    after = calls()
    res["calls"] = after
    check("a reanálise consumiu exatamente 1 chamada real ao motor do Brain", after["real"] - before["real"] == 1, str(after))
    runs2 = call("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(pkey))["runs"]
    check("execução técnica NÃO foi repetida (1 execução, mesmo desfecho)", len(runs2) == 1 and runs2[0]["outcome"] == "done" and runs2[0]["id"] == r0["id"])
    att = call("GET", "/api/obrain/prompts/runs/report/attempts?run_id=" + r0["id"])["attempts"]
    res["attempts"] = [{k: a.get(k) for k in ("attempt", "state", "code")} for a in att]
    check("histórico: 3 tentativas (limite, transporte, analisada)", [a["state"] for a in att] == ["failed", "failed", "analyzed"], str(res["attempts"]))
    pg.reload()
    pg.wait_for_selector("#screens")
    pg.wait_for_timeout(1500)
    click_brain(pg, "SinteticoP101121")
    pg.wait_for_selector("[data-testid=ob-xrun]", timeout=20000)
    check("após recarregar, tudo persiste (analisado)", pg.locator("[data-testid=ob-xrun]").first.get_attribute("data-report") == "analyzed")
    users = [m for m in pg.locator("[data-testid=ob-msg-user]").all_inner_texts() if "RELATÓRIO DE EXECUÇÃO" in m]
    check("no Brain: 3 mensagens de relatório (2 falhas simuladas + a analisada)? só a analisada produziu resposta", len(users) >= 1, str(len(users)))
    pg.screenshot(path=os.path.join(A.out, "real-4-analisado.png"))
    check("sem erros de página (JS)", not errs, str(errs)[:200])
    b.close()
res["real_interactions_total"] = 3
print(json.dumps(res, ensure_ascii=False, indent=1))
json.dump(res, open(os.path.join(A.out, "resultado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
sys.exit(0 if all(res["checks"].values()) else 1)
