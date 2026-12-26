"""P10.1.13.1 - evidências REAIS do ditado (Brain + abas normais, desktop + mobile): Chromium com microfone simulado alimentado por
fala sintética (SAPI pt-BR) -> navegador converte p/ WAV 16 kHz -> Whisper local real (modelo base) -> rascunho.
  python scripts/p101131_evidence.py --out <pasta> --port 8851 --wav C:\\tmp\\p13audio\\frase3.wav
Dados sintéticos; nenhuma IA em nuvem; nada enviado a serviço externo."""
import argparse, json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=8851); ap.add_argument("--wav", required=True); ap.add_argument("--token", default="p101token")
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t={A.token}"
fails, log = [], []


def check(n, c, extra=""):
    print(("OK   " if c else "FAIL ") + n, extra); log.append({"check": n, "ok": bool(c), "detail": str(extra)})
    if not c: fails.append(n)


def shot(pg, name): pg.screenshot(path=os.path.join(A.out, name + ".png"))


def open_brain(pg):
    pg.evaluate("localStorage.setItem('obrain_ui_v1', JSON.stringify({project: 'Charlote', tab: 'chat', sbOpen: true, chosen: false}))")
    pg.reload(); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1000)
    NB = "[data-testid=mode-brain]:visible"
    if pg.locator(NB).count() == 0:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()"); pg.wait_for_timeout(600)
    pg.locator(NB).first.click()
    try:
        pg.wait_for_selector("[data-testid=ob-picker]", timeout=4000); pg.locator("[data-testid=ob-picker-item]", has_text="Charlote").click()
    except Exception: pass
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=15000); pg.wait_for_timeout(400)


def open_tab(pg, mobile):
    pg.evaluate("localStorage.removeItem('obrain_ui_v1')"); pg.reload(); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1200)
    if mobile:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()"); pg.wait_for_timeout(500)
    pg.locator("[data-testid=sidebar]").get_by_text("Charlote", exact=True).last.click(); pg.wait_for_timeout(1500)
    pg.wait_for_selector("textarea[placeholder*=Pergunte]:visible", timeout=15000)


def flow(pg, tag, ta_sel, brain):
    pg.fill(ta_sel, "Rascunho que deve ser preservado.")
    pg.locator(ta_sel).first.evaluate("t => t.setSelectionRange(t.value.length, t.value.length)")
    shot(pg, f"{tag}-1-antes")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible", timeout=8000); pg.wait_for_timeout(1500); shot(pg, f"{tag}-2-gravando"); pg.wait_for_timeout(8000)
    shot(pg, f"{tag}-2-gravando")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=transcribing]:visible", timeout=8000); pg.wait_for_timeout(400)
    shot(pg, f"{tag}-3-transcrevendo")
    t0 = time.time()
    pg.wait_for_function("(() => { const e = [...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent); return !e || e.dataset.phase !== 'transcribing' })()", timeout=120000)
    el = time.time() - t0
    pg.wait_for_timeout(500)
    v = pg.input_value(ta_sel)
    phase = pg.evaluate("([...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent))?.dataset.phase || 'idle'")
    check(f"{tag}: transcrição real inserida no rascunho (levou {el:.1f}s)", v.startswith("Rascunho que deve ser preservado.") and len(v) > 40 and phase == "idle", v)
    check(f"{tag}: termos técnicos (Brain/SQLite)", "Brain" in v and "SQLite" in v, v)
    shot(pg, f"{tag}-4-inserido")
    if brain:
        check(f"{tag}: nada foi enviado (0 mensagens do usuário novas)", pg.locator("[data-testid=ob-msg-user]").count() == 0)
    return v


with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={A.wav}%noloop"])
    for (w, h, mob, nm) in ((1280, 800, False, "desktop"), (390, 844, True, "mobile")):
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mob, has_touch=mob, permissions=["microphone"])
        pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.goto(URL)
        open_brain(pg); flow(pg, f"brain-{nm}", "[data-testid=ob-input]", True)
        open_tab(pg, mob); flow(pg, f"aba-{nm}", "textarea[placeholder*=Pergunte]:visible", False)
        check(f"{nm}: sem erros de página", not pg.errs, str(pg.errs))
        ctx.close()
    b.close()
json.dump(log, open(os.path.join(A.out, "resultado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("FALHAS:", fails or "nenhuma"); sys.exit(1 if fails else 0)
