"""P10.1.13.3 - E2E real em Chromium (Brain + aba normal): parâmetros reais, arquivos de áudio, arrastar, cancelar, rascunho.
Servidor: scripts/p1011133_server.py (Groq FALSA: nenhuma chamada paga; chave fictícia). Uso:
  python scripts/p1011133_e2e.py --out DIR --port 8871 --data DATA --audio DIR_COM_a.wav,a.mp3,a.ogg,a.flac,a.m4a,a.webm"""
import argparse, base64, json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--port", type=int, default=8871)
ap.add_argument("--data", required=True); ap.add_argument("--audio", required=True)
A = ap.parse_args()
URL = f"http://127.0.0.1:{A.port}/?t=p101token"
fails = []


def check(n, c, extra=""):
    print(("OK   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)


def delay(v):
    open(os.path.join(A.data, "voice_delay"), "w").write(str(v))


def last():
    return json.load(open(os.path.join(A.data, "last_groq.json"), encoding="utf-8"))


def tmp_empty():
    d = os.path.join(A.data, "orbita_brain", "voice_tmp")
    return not os.path.isdir(d) or os.listdir(d) == []


def open_brain(pg):
    pg.evaluate("localStorage.setItem('obrain_ui_v1', JSON.stringify({project: 'Charlote', tab: 'chat', sbOpen: true, chosen: false}))")
    pg.reload(); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1000)
    NB = "[data-testid=mode-brain]:visible"
    if pg.locator(NB).count() == 0:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
        pg.wait_for_timeout(600)
    pg.locator(NB).first.click()
    try:
        pg.wait_for_selector("[data-testid=ob-picker]", timeout=4000)
        pg.locator("[data-testid=ob-picker-item]", has_text="Charlote").click()
    except Exception:
        pass
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=15000)


def wait_idle(pg, timeout=30000):
    pg.wait_for_function("(() => { const e=[...document.querySelectorAll('[data-testid=ob-voice]')].find(x=>x.offsetParent); return !e || e.dataset.phase==='idle' })()", timeout=timeout)


def drop_file(pg, sel, path, mime):
    b64 = base64.b64encode(open(path, "rb").read()).decode()
    pg.evaluate("""([sel, b64, name, mime]) => { const bin = atob(b64); const u = new Uint8Array(bin.length); for (let i=0;i<bin.length;i++) u[i]=bin.charCodeAt(i);
      const dt = new DataTransfer(); dt.items.add(new File([u], name, {type: mime}));
      const el = document.querySelector(sel); for (const t of ['dragenter','dragover','drop']) el.dispatchEvent(new DragEvent(t, {bubbles:true, cancelable:true, dataTransfer: dt})) }""",
                [sel, b64, os.path.basename(path), mime])


def params(pg):
    pg.locator("[data-testid=ob-voice-params]:visible summary").first.click()
    return {k: pg.locator(f"[data-testid='ob-vp-{k}']:visible").first.inner_text() for k in ("Modelo", "Idioma", "Temperatura", "Contexto (prompt)", "Arquivo")}


def flow(pg, tag, ta, plus, trans, settings_btn, w):
    pg.once("dialog", lambda d: d.accept()) if False else None
    FI = "[data-testid=ob-composer] [data-testid=ob-voice-file]" if tag.startswith("brain") else "[data-testid=ob-voice-file]"
    pg.on("dialog", lambda d: d.accept())            # consentimento da Groq (1ª vez)
    pg.fill(ta, "Rascunho anterior")
    n_msgs = pg.locator("[data-testid=ob-msg-user]").count()
    # menu "+" e ajustes
    pg.click(plus); check(f"{tag}: menu + tem 'Transcrever áudio'", pg.locator(trans).count() == 1)
    check(f"{tag}: menu + tem 'Ajustes de transcrição'", pg.locator(settings_btn).count() == 1)
    pg.click(settings_btn); pg.wait_for_selector("[data-testid=ob-vs-model]")
    pg.select_option("[data-testid=ob-vs-model]", "whisper-large-v3-turbo"); pg.select_option("[data-testid=ob-vs-lang]", "en")
    pg.fill("[data-testid=ob-vs-temp]", "0.4"); pg.fill("[data-testid=ob-vs-ctx]", "Termo Z, Órbita")
    pg.click("[data-testid=ob-vs-save]"); pg.wait_for_selector("text=Ajustes salvos.")
    pg.screenshot(path=os.path.join(A.out, f"{tag}-ajustes.png"))
    pg.reload(); pg.wait_for_timeout(1500)
    reopen(pg, tag)
    pg.fill(ta, "Rascunho anterior")
    pg.click(plus); pg.click(settings_btn); pg.wait_for_selector("[data-testid=ob-vs-model]")
    check(f"{tag}: ajustes persistem após recarregar", pg.input_value("[data-testid=ob-vs-model]") == "whisper-large-v3-turbo" and pg.input_value("[data-testid=ob-vs-temp]") == "0.4" and pg.input_value("[data-testid=ob-vs-ctx]") == "Termo Z, Órbita")
    pg.click("[data-testid=ob-voice-settings] >> text=Fechar")
    # transcrição por arquivo, via menu "+" (seletor de arquivo real)
    delay(4)
    pg.click(plus)
    with pg.expect_file_chooser() as fc:
        pg.click(trans)
    fc.value.set_files(os.path.join(A.audio, "a.mp3"))
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=transcribing]:visible", timeout=10000)
    pg.wait_for_selector("[data-testid=ob-voice-engine]:visible:has-text('api.groq.com')", timeout=8000)
    eng = pg.locator("[data-testid=ob-voice-engine]:visible").inner_text()
    check(f"{tag}: mostra motor efetivo (Groq) e destino durante a transcrição", "Groq" in eng and "api.groq.com" in eng, eng)
    pg.wait_for_timeout(1300)
    check(f"{tag}: tempo decorrido avança", pg.locator("[data-testid=ob-voice-time]:visible").inner_text() not in ("0:00", ""), pg.locator("[data-testid=ob-voice-time]:visible").inner_text())
    check(f"{tag}: cancelar disponível", pg.locator("[data-testid=ob-voice-cancel]:visible").count() == 1)
    pg.screenshot(path=os.path.join(A.out, f"{tag}-transcrevendo.png"))
    pg.locator("[data-testid=ob-voice-params]:visible summary").first.click()
    check(f"{tag}: parâmetros previstos mostram modelo/idioma", "turbo" in pg.locator("[data-testid='ob-vp-Modelo']:visible").first.inner_text() and pg.locator("[data-testid='ob-vp-Idioma']:visible").first.inner_text() == "en")
    wait_idle(pg)
    val = pg.input_value(ta)
    check(f"{tag}: texto no rascunho, anterior preservado", val.startswith("Rascunho anterior") and "P10.1.13.3" in val, val)
    check(f"{tag}: não enviou ao Claude", pg.locator("[data-testid=ob-msg-user]").count() == n_msgs)
    pr = params(pg)
    f = last()
    check(f"{tag}: parâmetros exibidos = enviados à Groq", f["model"] == "whisper-large-v3-turbo" and f["language"] == "en" and f["temperature"] == "0.4" and f["prompt"] == "Termo Z, Órbita"
          and pr["Modelo"] == f["model"] and pr["Idioma"] == "en" and pr["Temperatura"] == "0.4" and pr["Contexto (prompt)"] == "Termo Z, Órbita", f"{pr} {f}")
    check(f"{tag}: arquivo/duração/tempo exibidos", "mp3" in pr["Arquivo"] and pg.locator("dt:has-text('Duração do áudio') >> visible=true").count() >= 1 and pg.locator("dt:has-text('Tempo de processamento') >> visible=true").count() >= 1, pr["Arquivo"])
    pg.screenshot(path=os.path.join(A.out, f"{tag}-resultado.png"))
    check(f"{tag}: nenhuma chave na página", "gsk_" not in pg.content())
    check(f"{tag}: temporários apagados", tmp_empty())
    # demais formatos pelo input
    delay(0.2)
    for ext in ("wav", "ogg", "flac", "webm", "m4a"):
        pg.fill(ta, f"base {ext}")
        pg.set_input_files(FI, os.path.join(A.audio, f"a.{ext}"))
        try:
            pg.wait_for_function("(() => { const e=[...document.querySelectorAll('[data-testid=ob-voice]')].find(x=>x.offsetParent); return e && (e.dataset.phase==='transcribing'||e.dataset.phase==='error') || false })()", timeout=4000)
        except Exception:
            pass
        pg.wait_for_function("(() => { const e=[...document.querySelectorAll('[data-testid=ob-voice]')].find(x=>x.offsetParent); return !e || e.dataset.phase!=='transcribing' })()", timeout=30000)
        v = pg.input_value(ta)
        check(f"{tag}: formato {ext} transcrito", v.startswith(f"base {ext}") and "P10.1.13.3" in v, v + " | " + (pg.locator("[data-testid=ob-voice-err]").inner_text() if pg.locator("[data-testid=ob-voice-err]").count() else ""))
        if pg.locator("[data-testid=ob-voice-dismiss]:visible").count():
            pg.click("[data-testid=ob-voice-dismiss]:visible")
    # arrastar e soltar
    pg.fill(ta, "base drop")
    drop_file(pg, drop_sel(tag), os.path.join(A.audio, "a.ogg"), "audio/ogg")
    pg.wait_for_function("(() => { const e=[...document.querySelectorAll('[data-testid=ob-voice]')].find(x=>x.offsetParent); return !e || e.dataset.phase!=='transcribing' })()", timeout=30000)
    pg.wait_for_timeout(500)
    v = pg.input_value(ta)
    check(f"{tag}: arrastar áudio transcreve para o rascunho", v.startswith("base drop") and "P10.1.13.3" in v, v)
    # cancelamento
    delay(8)
    pg.fill(ta, "rascunho cancelar")
    pg.set_input_files(FI, os.path.join(A.audio, "a.wav"))
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=transcribing]:visible", timeout=8000)
    pg.wait_for_timeout(500)
    pg.click("[data-testid=ob-voice-cancel]:visible")
    pg.wait_for_timeout(1500)
    check(f"{tag}: cancelar volta ao estado ocioso e preserva rascunho", pg.input_value(ta) == "rascunho cancelar" and pg.locator("[data-testid=ob-voice][data-phase=transcribing]:visible").count() == 0)
    check(f"{tag}: temporários apagados após cancelar", tmp_empty())
    pg.wait_for_timeout(8500)      # a thread do motor (atraso simulado de 8 s) ainda ocupa o único slot; espera liberar
    delay(0.2)
    # erro: arquivo que não é áudio
    pg.set_input_files(FI, {"name": "x.mp3", "mimeType": "audio/mpeg", "buffer": b"nao e audio" * 30})
    pg.wait_for_selector("[data-testid=ob-voice-err]:visible", timeout=15000)
    check(f"{tag}: erro claro e rascunho intacto", pg.input_value(ta) == "rascunho cancelar", pg.locator("[data-testid=ob-voice-err]").inner_text())
    pg.click("[data-testid=ob-voice-dismiss]:visible")
    check(f"{tag}: sem rolagem horizontal", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))


def open_tab(pg):
    pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1000)
    if pg.get_by_text("Charlote", exact=True).locator("visible=true").count() == 0:
        pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
        pg.wait_for_timeout(600)
    pg.get_by_text("Charlote", exact=True).locator("visible=true").last.click()
    pg.wait_for_selector("#entry", state="visible", timeout=20000); pg.wait_for_timeout(500)


def reopen(pg, tag):
    open_brain(pg) if tag.startswith("brain") else open_tab(pg)


def drop_sel(tag):
    return "[data-testid=ob-composer]" if tag.startswith("brain") else ".send-wrap"


with sync_playwright() as p:
    b = p.chromium.launch()
    for (w, h, mob) in ((1280, 800, False), (390, 800, True)):
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mob, has_touch=mob)
        pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
        pg.goto(URL); pg.wait_for_selector("#screens", timeout=30000)
        # abas normais
        open_tab(pg)
        flow(pg, f"tab-{w}", "#entry", "[data-testid=tab-audio-menu]", "[data-testid=tab-transcribe]", "[role=menu] >> text=Ajustes de transcrição", w)
        check(f"tab-{w}: sem erros de página", not pg.errs, str(pg.errs))
        # Brain
        open_brain(pg)
        flow(pg, f"brain-{w}", "[data-testid=ob-input]", "[data-testid=ob-plus]", "[data-testid=ob-transcribe]", "[data-testid=ob-voice-settings-btn]", w)
        check(f"brain-{w}: sem erros de página", not pg.errs, str(pg.errs))
        ctx.close()
    b.close()
print("FALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
