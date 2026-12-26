"""P10.1.13.5 - E2E do HTTPS privado e do microfone remoto: Chromium REAL, backend REAL (motor de voz FALSO, Tailscale FALSO somente-leitura),
proxy TLS que imita o Tailscale Serve. Hosts de teste mapeados para 127.0.0.1 (--host-resolver-rules): a página HTTP em
http://orbita-ip.example:<porta> é um contexto INSEGURO de verdade (nada de isSecureContext forçado).
  1) python scripts/p1011135_server.py --port 8871 --data <dados>
  2) python scripts/p1011135_tls_proxy.py --listen 8872 --target 8871 --certdir <certs>
  3) python scripts/p1011135_e2e.py --out <pasta> --port 8871 --proxy 8872 --data <dados>
Dados sintéticos; áudio sintético (tom); nenhuma IA; nada sai da máquina."""
import argparse
import math
import os
import struct
import sys
import wave

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8871)
ap.add_argument("--proxy", type=int, default=8872)
ap.add_argument("--data", required=True)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
HTTP = f"http://orbita-ip.example:{A.port}"
HTTPS = f"https://orbita-test.example:{A.proxy}"
TOK = "?t=p101token"
fails = []
WAVF = os.path.join(A.out, "ditado.wav")
with wave.open(WAVF, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
    w.writeframes(b"".join(struct.pack("<h", int(6000 * math.sin(i / 15.0))) for i in range(16000 * 2)))
FLAGS = ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", f"--use-file-for-fake-audio-capture={WAVF}%noloop",
         "--host-resolver-rules=MAP orbita-ip.example 127.0.0.1, MAP orbita-test.example 127.0.0.1"]


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, str(extra)[:200])
    if not cond:
        fails.append(name)


def mode(m):
    open(os.path.join(A.data, "serve_mode"), "w").write(m)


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


def open_tab(pg):
    pg.evaluate("localStorage.removeItem('obrain_ui_v1')")
    pg.reload()
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)
    pg.evaluate("[...document.querySelectorAll('button')].find(b => /Abrir menu/i.test(b.getAttribute('aria-label') || ''))?.click()")
    pg.wait_for_timeout(500)
    pg.locator("[data-testid=sidebar]").get_by_text("Charlote", exact=True).last.click()
    pg.wait_for_timeout(1500)
    pg.wait_for_selector("textarea[placeholder*=Pergunte]:visible", timeout=15000)


def dictate(pg, sel, tag):
    pg.fill(sel, "Rascunho preservado.")
    pg.locator(sel).first.evaluate("t => t.setSelectionRange(t.value.length, t.value.length)")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=recording]:visible", timeout=8000)
    pg.wait_for_timeout(1500)
    pg.click("[data-testid=ob-mic]:visible")
    try:
        pg.wait_for_function("(() => { const e = [...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent); return !e || e.dataset.phase === 'idle' })()", timeout=60000)
    except Exception:
        print("DEBUG fase:", pg.evaluate("([...document.querySelectorAll('[data-testid=ob-voice]')].find(x => x.offsetParent))?.outerText"))
        raise
    pg.wait_for_timeout(400)
    v = pg.input_value(sel)
    check(f"{tag}: ditado via HTTPS insere no rascunho sem perder o texto prévio", v.startswith("Rascunho preservado.") and "ERP" in v, v)


with sync_playwright() as p:
    b = p.chromium.launch(args=FLAGS)

    # 1) HTTP real (inseguro), Brain, Serve já configurado -> botão com destino validado
    mode("ready")
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, permissions=["microphone"], ignore_https_errors=True)
    pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(HTTP + "/" + TOK)
    open_brain(pg)
    check("HTTP real: contexto é inseguro (sem simulação)", pg.evaluate("window.isSecureContext") is False)
    pg.fill("[data-testid=ob-input]", "rascunho do celular")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=unsupported]:visible", timeout=8000)
    pg.wait_for_selector("[data-testid=ob-voice-https]:visible", timeout=8000)
    a = pg.locator("[data-testid=ob-voice-https]:visible").first
    href = a.get_attribute("href")
    check("HTTP real: código 'insecure' e botão com destino HTTPS validado (host da máquina, porta do Serve)",
          pg.get_attribute("[data-testid=ob-voice-err]:visible", "data-code") == "insecure" and href.startswith(HTTPS + "/"), href)
    check("botão abre em nova aba, sem opener", a.get_attribute("target") == "_blank" and "noopener" in (a.get_attribute("rel") or ""))
    check("href não leva token/query", "t=" not in href and "?" not in href)
    pg.screenshot(path=os.path.join(A.out, "http-botao.png"))
    with ctx.expect_page() as popup:
        a.click()
    ps = popup.value
    ps.wait_for_load_state()
    check("clique não redireciona a página original e preserva o rascunho", pg.url.startswith(HTTP) and pg.input_value("[data-testid=ob-input]") == "rascunho do celular")
    ps.wait_for_url(HTTPS + "/**", timeout=15000)
    check("nova aba está no HTTPS validado", ps.url.startswith(HTTPS), ps.url)
    ps.close()
    ctx.close()

    # 2) HTTPS (proxy tipo Serve): login por token, Brain e aba normal, SSE, upload, CSRF
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, permissions=["microphone"], ignore_https_errors=True)
    pg = ctx.new_page(); pg.errs = []; pg.on("pageerror", lambda e: pg.errs.append(str(e)))
    pg.goto(HTTPS + "/" + TOK)
    open_brain(pg)
    check("HTTPS: contexto seguro e cookie de sessão Secure", pg.evaluate("window.isSecureContext") is True
          and any(c["name"] == "sid" and c["secure"] for c in ctx.cookies()))
    dictate(pg, "[data-testid=ob-input]", "Brain")
    check("Brain: nada enviado ao ditar", pg.locator("[data-testid=ob-msg-user]").count() == 0)
    pg.screenshot(path=os.path.join(A.out, "https-brain.png"))
    sse = pg.evaluate("""() => new Promise(res => { const es = new EventSource('/api/events?t=p101token'); const t = setTimeout(() => { es.close(); res('timeout') }, 15000);
        es.onopen = () => { clearTimeout(t); es.close(); res('open') }; es.onerror = () => { }; })""")
    check("HTTPS: SSE conecta através do proxy", sse == "open", sse)
    up = pg.evaluate("""async () => { const f = new FormData(); f.append('file', new Blob(['hello'], {type: 'text/plain'}), 'a.txt'); const r = await fetch('/api/upload', {method: 'POST', body: f}); return r.status }""")
    check("HTTPS: upload de anexo (multipart) funciona e passa na checagem de origem", up == 200, up)
    csrf = ctx.request.post(f"https://127.0.0.1:{A.proxy}/api/voice/cancel", headers={"Origin": "https://evil.example", "Content-Type": "application/json", "Cookie": "sid=p101token"}, data="{}").status
    check("HTTPS: Origin alheio continua barrado (403)", csrf == 403, csrf)
    # arquivo de áudio (fallback por upload) também funciona no HTTPS
    pg.fill("[data-testid=ob-input]", "")
    pg.set_input_files("[data-testid=ob-composer] [data-testid=ob-voice-file]", WAVF)
    try:
        pg.wait_for_function("document.querySelector('[data-testid=ob-input]').value.includes('ERP')", timeout=30000)
    except Exception:
        print("DEBUG upload:", repr(pg.input_value("[data-testid=ob-input]")), pg.evaluate("([...document.querySelectorAll('[data-testid=ob-voice]')]).map(x => x.outerText)"))
        raise
    check("HTTPS: upload de arquivo de áudio continua como fallback", True)
    # aba normal
    open_tab(pg)
    dictate(pg, "textarea[placeholder*=Pergunte]:visible", "Aba normal")
    # reconexão: offline -> online no mesmo contexto, sessão preservada
    ctx.set_offline(True); pg.wait_for_timeout(800); ctx.set_offline(False); pg.wait_for_timeout(2500)
    me = pg.evaluate("async () => (await fetch('/api/events/ping').catch(() => ({status: 0}))).status || 0")
    check("HTTPS: sessão sobrevive a queda/retorno de rede", pg.evaluate("async () => (await fetch('/api/voice/status')).status") == 200)
    check("HTTPS: sem erros de página", not pg.errs, pg.errs)
    ctx.close()

    # 3) permissão negada no HTTPS (sem conceder) -> 'denied', distinto de inseguro
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, ignore_https_errors=True)
    ctx.add_init_script("navigator.mediaDevices.getUserMedia = () => Promise.reject(Object.assign(new Error('x'), {name: 'NotAllowedError'}))")
    pg = ctx.new_page()
    pg.goto(HTTPS + "/" + TOK)
    open_brain(pg)
    pg.fill("[data-testid=ob-input]", "texto")
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=error]:visible", timeout=8000)
    check("HTTPS + permissão negada: código 'denied' e rascunho intacto",
          pg.get_attribute("[data-testid=ob-voice-err]:visible", "data-code") == "denied" and pg.input_value("[data-testid=ob-input]") == "texto")
    pg.screenshot(path=os.path.join(A.out, "https-negada.png"))
    ctx.close()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, ignore_https_errors=True)
    ctx.add_init_script("navigator.mediaDevices.getUserMedia = () => Promise.reject(Object.assign(new Error('x'), {name: 'NotReadableError'}))")
    pg = ctx.new_page()
    pg.goto(HTTPS + "/" + TOK)
    open_brain(pg)
    pg.click("[data-testid=ob-mic]:visible")
    pg.wait_for_selector("[data-testid=ob-voice][data-phase=error]:visible", timeout=8000)
    check("HTTPS + falha de captura: código 'capture' (não 'denied' nem 'insecure')", pg.get_attribute("[data-testid=ob-voice-err]:visible", "data-code") == "capture")
    ctx.close()

    # 4) estados sem rota válida: nada de botão; orientação; Funnel nunca vira destino
    for m, expect_help in (("needs", "needs_serve"), ("certs", "needs_certs"), ("funnel", "funnel_blocked"), ("off", "unavailable")):
        mode(m)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        pg.goto(HTTP + "/" + TOK)
        open_brain(pg)
        pg.click("[data-testid=ob-mic]:visible")
        pg.wait_for_selector("[data-testid=ob-voice][data-phase=unsupported]:visible", timeout=8000)
        pg.wait_for_selector("[data-testid=ob-voice-https-help]", timeout=8000)
        check(f"modo {m}: sem botão HTTPS, com orientação ({expect_help}) e upload de áudio disponível",
              pg.locator("[data-testid=ob-voice-https]").count() == 0 and pg.get_attribute("[data-testid=ob-voice-https-help]", "data-state") == expect_help
              and pg.locator("[data-testid=ob-voice-upload]:visible").count() == 1)
        ctx.close()
    mode("ready")

    # 5) API: comandos só para admin e nunca perigosos; retorno ao HTTP intacto
    ctx = b.new_context(ignore_https_errors=True)
    pg = ctx.new_page()
    pg.goto(HTTP + "/" + TOK)
    pg.wait_for_selector("#screens", timeout=30000)
    mode("needs")
    j = pg.evaluate("async () => (await fetch('/api/https-access')).json()")
    cmds = str(j.get("commands"))
    check("API: configuração assistida usa porta livre, não toca na 443 e não usa funnel", "--https=" in cmds and "funnel" not in cmds.lower() and "off" in cmds, cmds)
    log = open(os.path.join(A.data, "ts_calls.log")).read()
    check("backend só executou leituras do Tailscale (status / serve status)", all(l.strip() in ("status --json", "serve status --json") for l in log.splitlines() if l.strip()), log.splitlines()[-4:])
    check("retorno ao HTTP: app segue autenticado e funcional", pg.evaluate("async () => (await fetch('/api/voice/status')).status") == 200)
    ctx.close()
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
