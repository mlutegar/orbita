"""P10.1.13 - E2E do ditado no Brain (Playwright) contra o backend REAL com motor de voz FALSO e microfone SIMULADO do Chromium.

  1) .venv-orbita\\Scripts\\python.exe scripts/p101113_server.py --port 8841 --data C:\\tmp\\p101113data
  2) python scripts/p101113_e2e.py --out C:\\tmp\\p101113out --port 8841 --data C:\\tmp\\p101113data
Dados sintéticos; nenhuma IA; nenhum áudio real. Prints só para conferência técnica.
"""
import argparse
import os
import struct
import sys
import math
import wave

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8841)
ap.add_argument("--data", required=True)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p101token"
fails = []
WAVF = os.path.join(A.out, "ditado.wav")
with wave.open(WAVF, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(i / 15.0))) for i in range(16000 * 2)))
FAKE_FLAGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def setflag(name, on, val="1"):
    p = os.path.join(A.data, name)
    if on:
        open(p, "w").write(val)
    elif os.path.exists(p):
        os.remove(p)


def open_brain(pg):
    pg.evaluate("localStorage.setItem('obrain_ui_v1', JSON.stringify({project: 'Charlote', tab: 'chat', sbOpen: true, chosen: false}))")
    pg.reload()
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1000)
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
    pg.wait_for_timeout(400)


def boot(b, w, h, mobile=False, init=None):
    ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=mobile, has_touch=mobile, permissions=["microphone"])
    if init:
        ctx.add_init_script(init)
    pg = ctx.new_page()
    pg.errs = []
    pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(URL)
    open_brain(pg)
    return ctx, pg


def msgs(pg):
    return pg.locator("[data-testid=ob-msg-user]").count()


def tracks_live(pg):
    return pg.evaluate("window.__tracks ? window.__tracks.filter(t => t.readyState === 'live').length : -1")


TRACK_SPY = """(() => { const o = navigator.mediaDevices && navigator.mediaDevices.getUserMedia && navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
 if (!o) return; window.__tracks = []; navigator.mediaDevices.getUserMedia = async (c) => { const s = await o(c); window.__tracks.push(...s.getTracks()); return s } })()"""


def record_flow(pg, tag, w):
    ta = "[data-testid=ob-input]"
    h_idle = pg.evaluate("document.querySelector('[data-testid=ob-composer]').getBoundingClientRect().height")
    pg.fill(ta, "Rascunho anterior")
    pg.evaluate("document.querySelector('[data-testid=ob-input]').setSelectionRange(9, 9)")
    n0 = msgs(pg)
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible", timeout=8000)
    check(f"{tag}: indicador de gravação e duração", pg.locator("[data-testid=ob-voice-time]:visible").count() == 1)
    check(f"{tag}: microfone aberto durante a gravação", tracks_live(pg) >= 1)
    pg.wait_for_timeout(1500)
    pg.click("[data-testid=ob-voice-stop]:visible") if pg.locator("[data-testid=ob-voice-stop]:visible").count() else None
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=transcribing]:visible", timeout=8000)
    check(f"{tag}: estado transcrevendo com cancelar", pg.locator("[data-testid=ob-voice-cancel]:visible").count() == 1)
    pg.screenshot(path=os.path.join(A.out, f"{tag}-transcrevendo.png"))
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent)?.dataset.phase === 'idle'", timeout=20000)
    val = pg.input_value(ta)
    check(f"{tag}: texto entra no rascunho preservando o anterior", val.startswith("Rascunho") and "P10.1.13" in val and "C:\\dev\\app_x" in val and "ERP" in val, val)
    check(f"{tag}: ajuste removeu hesitação", "hum" not in val.lower() and "é..." not in val.lower(), val)
    check(f"{tag}: NÃO enviou automaticamente", msgs(pg) == n0 and pg.locator("[data-testid=ob-cancel]:visible").count() == 0)
    check(f"{tag}: tracks liberadas após transcrever", tracks_live(pg) == 0)
    pg.screenshot(path=os.path.join(A.out, f"{tag}-inserido.png"))
    check(f"{tag}: opção de usar original", pg.locator("[data-testid=ob-voice-original]:visible").count() == 1)
    pg.click("[data-testid=ob-voice-original]:visible")
    val2 = pg.input_value(ta)
    check(f"{tag}: texto original restaurado ('hum' volta)", "hum" in val2 and val2.startswith("Rascunho"), val2)
    pg.click("[data-testid=ob-voice-close]:visible") if pg.locator("[data-testid=ob-voice-close]:visible").count() else None
    pg.fill(ta, "")                                  # o texto longo cresce o textarea; compara ocioso com ocioso
    pg.wait_for_timeout(200)
    h_after = pg.evaluate("document.querySelector('[data-testid=ob-composer]').getBoundingClientRect().height")
    check(f"{tag}: altura ociosa do composer preservada (sem faixa permanente)", pg.locator("[data-testid=ob-voice]:visible").count() == 0 and abs(h_after - h_idle) < 2, f"{h_idle}->{h_after}")
    vh = pg.evaluate("window.visualViewport ? window.visualViewport.height : window.innerHeight")
    r = pg.evaluate("(() => { const r = document.querySelector('[data-testid=ob-composer]').getBoundingClientRect(); return [r.bottom, r.left, r.right] })()")
    check(f"{tag}: composer continua visível/fixo", r[0] <= vh + 1 and r[1] >= 0 and r[2] <= w + 1)
    check(f"{tag}: sem rolagem horizontal", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))


with sync_playwright() as p:
    b = p.chromium.launch(args=FAKE_FLAGS)
    setflag("voice_delay", True, "0.8")
    for (w, h, mob) in ((1280, 800, False), (430, 900, True), (390, 800, True), (320, 640, True)):
        for theme in ("light", "dark"):
            ctx, pg = boot(b, w, h, mob, TRACK_SPY)
            pg.emulate_media(color_scheme=theme)
            pg.wait_for_timeout(300)
            record_flow(pg, f"{w}-{theme}", w)
            check(f"{w}-{theme}: sem erros de página", not pg.errs, str(pg.errs))
            ctx.close()

    # cancelar durante a gravação (descarta, libera microfone, não chama o servidor)
    ctx, pg = boot(b, 1280, 800, False, TRACK_SPY)
    calls = []
    pg.on("request", lambda r: calls.append(r.url) if "voice/transcribe" in r.url else None)
    pg.fill("[data-testid=ob-input]", "meu rascunho")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible")
    pg.click("[data-testid=ob-mic]:visible", force=True) if False else None
    pg.click("[data-testid=ob-voice-cancel]:visible")
    pg.wait_for_timeout(500)
    check("cancelar gravação: sem requisição, rascunho intacto, mic liberado", not calls and pg.input_value("[data-testid=ob-input]") == "meu rascunho" and tracks_live(pg) == 0)

    # duplo clique no microfone: uma gravação só
    pg.dblclick("[data-testid=ob-mic]:visible")
    pg.wait_for_timeout(600)
    n_tracks = pg.evaluate("window.__tracks.length")
    pg.click("[data-testid=ob-voice-cancel]:visible") if pg.locator("[data-testid=ob-voice-cancel]:visible").count() else None
    check("duplo clique: no máximo uma captura aberta/uma por clique válido", n_tracks <= 2 and tracks_live(pg) == 0, str(n_tracks))

    # cancelar durante a transcrição
    setflag("voice_delay", True, "3")
    calls.clear()
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible")
    pg.wait_for_timeout(1000)
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=transcribing]:visible")
    pg.click("[data-testid=ob-voice-cancel]:visible")
    pg.wait_for_timeout(4500)
    check("cancelar transcrição: nada inserido, voltou ao ocioso", pg.input_value("[data-testid=ob-input]") == "meu rascunho" and pg.locator("[data-testid=ob-voice]:visible").count() == 0)
    setflag("voice_delay", True, "0.5")

    # falha do motor -> erro + tentar novamente (mesmo áudio, sem regravar)
    setflag("voice_fail", True)
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible")
    pg.wait_for_timeout(1200)
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=error]:visible", timeout=15000)
    check("erro de motor: mensagem clara + tentar novamente + descartar", pg.locator("[data-testid=ob-voice-retry]:visible").count() == 1 and pg.locator("[data-testid=ob-voice-dismiss]:visible").count() == 1)
    check("erro de motor: rascunho preservado", pg.input_value("[data-testid=ob-input]") == "meu rascunho")
    pg.screenshot(path=os.path.join(A.out, "erro-motor.png"))
    setflag("voice_fail", False)
    pg.click("[data-testid=ob-voice-retry]:visible")
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent)?.dataset.phase === 'idle'", timeout=15000)
    check("tentar novamente: transcreve e insere", "P10.1.13" in pg.input_value("[data-testid=ob-input]") and pg.input_value("[data-testid=ob-input]").startswith("meu rascunho"))

    # troca de projeto durante a gravação: libera microfone e não vaza texto
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible")
    pg.evaluate("document.querySelector('[data-testid=sb-brain]') && [...document.querySelectorAll('[data-testid=sb-brain]')].find(e => /MAIA/.test(e.innerText))?.click()")
    pg.wait_for_timeout(1500)
    check("troca de projeto: gravação encerrada e mic liberado", tracks_live(pg) == 0 and pg.locator("[data-testid=ob-voice-time]:visible").count() == 0)
    ctx.close()

    # upload de arquivo de áudio
    ctx, pg = boot(b, 390, 800, True, TRACK_SPY)
    pg.fill("[data-testid=ob-input]", "antes")
    pg.set_input_files("[data-testid=ob-composer] [data-testid=ob-voice-file]", WAVF)
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent)?.dataset.phase === 'idle' && document.querySelector('[data-testid=ob-input]').value.includes('ERP')", timeout=20000)
    v = pg.input_value("[data-testid=ob-input]")
    check("upload de .wav: transcreve para o rascunho sem enviar", v.startswith("antes") and "P10.1.13" in v and msgs(pg) == 0)
    pg.set_input_files("[data-testid=ob-composer] [data-testid=ob-voice-file]", {"name": "x.txt", "mimeType": "text/plain", "buffer": b"nao e audio"})
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=error]:visible", timeout=5000)
    check("upload de arquivo não-áudio recusado", "áudio" in pg.inner_text("[data-testid=ob-voice-err]:visible"))
    ctx.close()

    # permissão negada
    ctx, pg = boot(b, 390, 800, True, "navigator.mediaDevices.getUserMedia = () => Promise.reject(Object.assign(new Error('x'), {name: 'NotAllowedError'}))")
    pg.fill("[data-testid=ob-input]", "texto")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=error]:visible", timeout=5000)
    check("permissão negada: mensagem orientando e rascunho intacto", "Permissão" in pg.inner_text("[data-testid=ob-voice-err]:visible") and pg.input_value("[data-testid=ob-input]") == "texto")
    pg.screenshot(path=os.path.join(A.out, "permissao-negada.png"))
    ctx.close()

    # contexto inseguro (HTTP/Tailscale): explica e oferece upload; não pede permissão
    ctx, pg = boot(b, 390, 800, True, "Object.defineProperty(window, 'isSecureContext', {value: false}); window.__asked = 0; if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = () => { window.__asked++; return Promise.reject(new Error('n')) }")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=unsupported]:visible", timeout=5000)
    t = pg.inner_text("[data-testid=ob-voice]:visible")
    check("HTTP inseguro: explica HTTPS e oferece arquivo de áudio, sem pedir permissão", "HTTPS" in t and pg.locator("[data-testid=ob-voice-upload]:visible").count() == 1 and pg.evaluate("window.__asked") == 0)
    pg.screenshot(path=os.path.join(A.out, "http-inseguro.png"))
    ctx.close()

    # duas janelas: gravação numa janela não toca a outra; ambas isoladas
    ctx, pg1 = boot(b, 1280, 800, False, TRACK_SPY)
    pg2 = ctx.new_page()
    pg2.goto(URL)
    open_brain(pg2)
    pg1.click("[data-testid=ob-mic]:visible")
    pg1.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible")
    check("duas janelas: a outra continua ociosa", pg2.locator("[data-testid=ob-voice]:visible").count() == 0)
    pg1.click("[data-testid=ob-voice-cancel]:visible")
    ctx.close()

    # rede interrompida na transcrição -> erro com retry
    ctx, pg = boot(b, 390, 800, True, TRACK_SPY)
    pg.route("**/voice/transcribe*", lambda r: r.abort())
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible")
    pg.wait_for_timeout(1200)
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=error]:visible", timeout=10000)
    check("rede interrompida: erro com tentar novamente", pg.locator("[data-testid=ob-voice-retry]:visible").count() == 1)
    pg.unroute("**/voice/transcribe*")
    pg.click("[data-testid=ob-voice-retry]:visible")
    pg.wait_for_function("[...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent)?.dataset.phase === 'idle'", timeout=15000)
    check("rede volta: retry usa o mesmo áudio e insere", "P10.1.13" in pg.input_value("[data-testid=ob-input]"))
    ctx.close()
    b.close()

print("\nFALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
