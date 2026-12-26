"""P10.1.8 - UMA validação real sintética: Brain -> aba Claude Code (REAL) -> resposta -> relatório ao Brain (REAL).
Servidor: scripts/p1018_real_server.py (porta 8818). Prompt inofensivo, só texto. Não repete nada automaticamente."""
import json, os, sys, time
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
URL = "http://127.0.0.1:8818/?t=p1018token"
BODY = ("Responda SOMENTE com a frase exata: ORBITA-P1018-OK. Não use nenhuma ferramenta, não leia nem altere arquivos e não acesse a rede.")
res = {}
with sync_playwright() as pw:
    b = pw.chromium.launch(); ctx = b.new_context(viewport={"width": 1400, "height": 850}); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1500)
    cfg = pg.evaluate("fetch('/api/obrain/config').then(r=>r.json())")
    proj = [p for p in cfg["projects"] if "SinteticoP1018" in (p.get("name") or "")][0]
    key = proj["key"]; res["project"] = {"key": key, "path": proj.get("path")}
    r = pg.evaluate("([k,b])=>fetch('/api/obrain/prompts',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({project:k,objective:'Teste sintético P10.1.8',body:b,status:'ready'})}).then(r=>r.json())", [key, BODY])
    code = r["prompt"]["code"]; res["code"] = code
    click_brain(pg, "SinteticoP1018")
    pg.wait_for_selector("[data-testid=obrain-screen].on"); pg.click("[data-testid=ob-tab-prompts]")
    pg.wait_for_selector("[data-testid=ob-prompt-item]"); pg.locator("[data-testid=ob-prompt-item]").first.click()
    pg.click("[data-testid=ob-pcard-exec]"); pg.wait_for_selector("[data-testid=ob-exec-dialog]")
    res["dialog_dir"] = pg.locator("[data-testid=ob-exec-dir]").inner_text()
    pg.screenshot(path=os.path.join(OUT, "real-01-dialogo.png"))
    t0 = time.time(); pg.click("[data-testid=ob-exec-go]")          # ÚNICO clique de execução
    ok = False
    for _ in range(240):
        if "ORBITA-P1018-OK" in pg.evaluate("document.body.innerText").replace("Responda SOMENTE com a frase exata: ORBITA-P1018-OK", ""):
            ok = True; break
        pg.wait_for_timeout(1000)
    res["tab_reply_seen"] = ok; res["tab_secs"] = round(time.time() - t0, 1)
    pg.wait_for_timeout(2500); pg.screenshot(path=os.path.join(OUT, "real-02-aba.png"))
    res["tab_title_has_code"] = code in pg.evaluate("document.body.innerText")
    runs = pg.evaluate("([k,c])=>fetch('/api/obrain/prompts/runs?project='+encodeURIComponent(k)+'&code='+c).then(r=>r.json())", [key, code])
    res["runs"] = [{k: v for k, v in x.items() if k not in ("text",)} for x in runs.get("runs", [])]
    # retorno ao Brain
    click_brain(pg, "SinteticoP1018")
    pg.wait_for_selector("[data-testid=obrain-screen].on"); pg.click("[data-testid=ob-tab-prompts]")
    pg.locator("[data-testid=ob-prompt-item]").first.click(); pg.wait_for_selector("[data-testid=ob-run]")
    pg.click("[data-testid=ob-run-report]"); pg.wait_for_selector("[data-testid=ob-report-text]"); pg.wait_for_timeout(2500)
    res["report_prefill"] = pg.locator("[data-testid=ob-report-text]").input_value()[:300]
    pg.screenshot(path=os.path.join(OUT, "real-03-relatorio.png"))
    pg.click("[data-testid=ob-report-send]"); pg.wait_for_selector("[data-testid=ob-report-msg]")
    pg.click("[data-testid=ob-tab-chat]")
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=ob-msg-user]')].some(e => e.innerText.includes('RELATÓRIO DE EXECUÇÃO'))", timeout=60000)
    pg.wait_for_function("document.querySelectorAll('[data-testid=ob-msg-assistant]').length>=1 && !document.querySelector('[data-testid=ob-thinking]') && !document.querySelector('[data-testid=ob-msg-assistant] .ob-caret')", timeout=240000)
    pg.wait_for_timeout(800)
    res["brain_reply"] = pg.locator("[data-testid=ob-msg-assistant]").last.inner_text()[:600]
    pg.screenshot(path=os.path.join(OUT, "real-04-brain.png"))
    runs = pg.evaluate("([k,c])=>fetch('/api/obrain/prompts/runs?project='+encodeURIComponent(k)+'&code='+c).then(r=>r.json())", [key, code])
    res["runs_final"] = [{k: v for k, v in x.items() if k != "text"} for x in runs.get("runs", [])]
    res["js_errors"] = errs
    b.close()
print(json.dumps(res, ensure_ascii=False, indent=1))
json.dump(res, open(os.path.join(OUT, "real_result.json"), "w"), ensure_ascii=False, indent=1)
