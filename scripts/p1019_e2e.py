"""P10.1.9 - E2E (Playwright) de ZIP no Brain, backend REAL + CLI FALSO (nenhuma IA real), arquivos sintéticos.

  python scripts/p1011_server.py --port 8819 --data C:\\tmp\\p1019data
  python scripts/p1019_e2e.py --out docs/brain/p10-1-9-prints --port 8819
"""
import argparse
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from _orbita_nav import click_brain, ensure_brain_mode
import io
import json
import os
import sys
import zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from playwright.sync_api import sync_playwright  # noqa: E402
from PIL import Image  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--port", type=int, default=8819)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
URL = f"http://127.0.0.1:{A.port}/?t=p1011token"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def png(color=(220, 40, 40), size=(320, 200)):
    b = io.BytesIO(); Image.new("RGB", size, color).save(b, "PNG"); return b.getvalue()


def pdf():
    body = b"BT /F1 12 Tf 72 720 Td (Proposta E2E) Tj ET"
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(body) + body + b"\nendstream", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out = b"%PDF-1.4\n"
    for i, o in enumerate(objs, 1):
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    return out + b"trailer << /Root 1 0 R /Size 6 >>\n%%EOF\n"


def xlsx():
    m = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="x"/>')
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{m}"><sheets><sheet name="Plan1" sheetId="1"/></sheets></workbook>')
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{m}"><sheetData><row r="1"><c r="A1"><v>42</v></c></row></sheetData></worksheet>')
    return b.getvalue()


def file(name, data, mime="application/octet-stream"):
    return {"name": name, "mimeType": mime, "buffer": data}


def shot(page, name):
    page.screenshot(path=os.path.join(A.out, name + ".png"))


def goto_app(pg):
    pg.goto(URL)
    pg.wait_for_selector("#screens", timeout=30000)
    pg.wait_for_timeout(1200)


def open_brain(pg, label):
    pg.evaluate("document.querySelector('[data-testid=settings-back]')?.click()")
    pg.wait_for_timeout(300)
    if not pg.locator("[data-testid=obrain-screen].on").count():
        pg.evaluate("[...document.querySelectorAll('button')].find(b => b.getAttribute('aria-label') === 'Mais opções')?.click()")
        pg.wait_for_selector("[data-testid=menu-obrain]", timeout=8000)
        pg.click("[data-testid=menu-obrain]")
        pg.wait_for_selector("[data-testid=obrain-screen].on", timeout=10000)
    for sel in ("[data-testid=ob-sbtoggle]:visible", "[data-testid=pk-drawer]:visible", "[data-testid=ov-drawer]:visible", "button[title*='barra lateral']:visible"):     # celular: abre o menu lateral
        if not pg.locator("[data-testid=sb-brain]:visible").count() and pg.locator(sel).count():
            pg.locator(sel).first.click(timeout=3000)
            pg.wait_for_timeout(600)
    click_brain(pg, label + " Brain")
    pg.wait_for_selector("[data-testid=ob-input]:not([disabled])", timeout=10000)


def wait_reply(pg, n_assistant, timeout=40000):
    pg.wait_for_function("n => document.querySelectorAll('[data-testid=ob-msg-assistant]').length >= n && !document.querySelector('[data-testid=ob-thinking]') "
                         "&& ![...document.querySelectorAll('[data-testid=ob-msg-assistant] .ob-cursor')].length", arg=n_assistant, timeout=timeout)
    pg.wait_for_timeout(500)


def mkzip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in files.items():
            z.writestr(n, d)
    return b.getvalue()


PACOTE = {"CONTEXT.md": "# Contexto\nProjeto sintetico Charlote.\n", "STATUS.md": "# Status\nFase 2.\n", "docs/ARCHITECTURE.md": "# Arq\nFastAPI.\n",
          "docs/relatorio.pdf": pdf(), "img/tela.png": png(), "tools/instalador.exe": b"MZ\x90\x00" + b"\x00" * 80, "dados.bin": b"\x00\x01" * 20}

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 860}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    goto_app(page)
    open_brain(page, "Charlote")

    # 1) botão Anexar aceita .zip e mostra nome, tamanho, contagem e estado
    check("seletor de arquivos aceita .zip", ".zip" in (page.get_attribute("[data-testid=ob-file-input]", "accept") or ""))
    zdata = mkzip(PACOTE)
    page.set_input_files("[data-testid=ob-file-input]", file("Charlote_Rio_Contexto_Brain.zip", zdata, "application/zip"))
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 1", timeout=20000)
    chip = page.locator("[data-testid=ob-attchip]").first.inner_text()
    check("chip do ZIP: nome, quantidade de arquivos e bloqueados", "Charlote_Rio_Contexto_Brain.zip" in chip and "7 arquivos" in chip and "1 bloqueado" in chip, chip)
    check("estado 'Pacote ZIP'", "Pacote ZIP" in page.locator("[data-testid=ob-att-badge]").first.inner_text())
    shot(page, "01-zip-anexado")

    # 2) expandir e ver conteudo, estados e motivos
    page.click("[data-testid=ob-zip-expand]")
    try:
        page.wait_for_selector("[data-testid=ob-zip-contents]", timeout=10000)
    except Exception:
        print("DEBUG viewer:", (page.locator("[data-testid=ob-att-viewer]").first.inner_text() if page.locator("[data-testid=ob-att-viewer]").count() else "sem viewer")[:600], errors)
        raise
    page.wait_for_selector("[data-testid=ob-zip-entry]")
    st = page.eval_on_selector_all("[data-testid=ob-zip-entry]", "els => els.map(e => e.dataset.status)")
    check("conteudo: 5 analisaveis, 1 bloqueado, 1 ignorado", st.count("analyzed") == 5 and st.count("blocked") == 1 and st.count("ignored") == 1, str(st))
    reasons = page.eval_on_selector_all("[data-testid=ob-zip-reason]", "els => els.map(e => e.textContent)")
    check("motivos exibidos (executavel bloqueado)", any("xecut" in r for r in reasons), str(reasons))
    shot(page, "02-zip-conteudo")
    page.locator("[data-testid=ob-zip-entry] button", has_text="CONTEXT.md").click()
    page.wait_for_selector("[data-testid=ob-att-viewer] >> nth=1", timeout=10000)
    check("arquivo interno abre no visualizador", page.locator("text=Projeto sintetico Charlote").count() >= 1)
    shot(page, "03-zip-arquivo-interno")
    page.keyboard.press("Escape")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-att-viewer]').length === 1")
    check("download do original disponivel", page.locator("[data-testid=ob-att-download]").first.get_attribute("href").startswith("/api/obrain/attachments/file"))
    page.keyboard.press("Escape")
    page.click("[data-testid=ob-att-close]") if page.locator("[data-testid=ob-att-viewer]").count() else None

    # 3) enviar com texto; mensagem exibe o ZIP; motor recebe blocos nativos (imagem e PDF)
    page.fill("[data-testid=ob-input]", "analise o pacote")
    page.click("[data-testid=ob-send]")
    wait_reply(page, 1)
    check("historico mostra o ZIP com resumo", "Charlote_Rio_Contexto_Brain.zip" in page.locator("[data-testid=ob-msg-user] [data-testid=ob-msgatt]").first.inner_text())
    try:
        page.wait_for_function("() => [...document.querySelectorAll('[data-testid=ob-msg-assistant]')].pop()?.innerText.includes('blocos:')", timeout=15000)
    except Exception:
        pass
    reply = page.locator("[data-testid=ob-msg-assistant]").last.inner_text()
    check("motor recebeu imagem e PDF do pacote (sem enviar tudo)", "image:image/png" in reply and "document:application/pdf" in reply, reply[-160:])
    shot(page, "04-zip-enviado")

    # 4) acoes: propor (so texto) e incorporar (confirmacao)
    page.locator("[data-testid=ob-msg-user] [data-testid=ob-msgatt]").first.click()
    page.wait_for_selector("[data-testid=ob-att-viewer]")
    page.locator("[data-testid=ob-attactions], details.ob-attactions summary").first.click()
    check("acoes do pacote presentes", page.locator("[data-testid=ob-act-zip_import]").count() == 1 and page.locator("[data-testid=ob-act-save_zip_kb]").count() == 1)
    page.once("dialog", lambda d: d.dismiss())
    page.click("[data-testid=ob-act-save_zip_kb]")
    page.wait_for_timeout(500)
    check("cancelar a confirmacao nao grava nada", page.locator("[data-testid=ob-att-msg]").count() == 0)
    shot(page, "05-zip-acoes")
    page.click("[data-testid=ob-att-close]")

    # 5) ZIP invalido e protegido: erro claro
    page.set_input_files("[data-testid=ob-file-input]", file("quebrado.zip", b"nao sou zip", "application/zip"))
    page.wait_for_selector("[data-testid=ob-att-error]", timeout=10000)
    err = page.locator("[data-testid=ob-att-error]").first.inner_text()
    check("ZIP invalido: mensagem clara", "ZIP" in err, err)
    page.locator("[data-testid=ob-attchip][data-state=error] [data-testid=ob-att-remove]").click()

    # 6) cancelar envio de ZIP em andamento (rede lenta) e remover pendente
    cdp = ctx.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 50, "downloadThroughput": 50000, "uploadThroughput": 30000})
    big = mkzip({"grande.md": os.urandom(400000).hex()})
    page.set_input_files("[data-testid=ob-file-input]", file("lento.zip", big, "application/zip"))
    page.wait_for_selector("[data-testid=ob-attchip][data-state=uploading]", timeout=10000)
    page.locator("[data-testid=ob-attchip][data-state=uploading] [data-testid=ob-att-remove]").click()
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip]').length === 0", timeout=10000)
    check("cancelamento do envio do ZIP remove o chip", True)
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
    page.set_input_files("[data-testid=ob-file-input]", file("remover.zip", mkzip({"a.md": "# a"}), "application/zip"))
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 1", timeout=15000)
    page.locator("[data-testid=ob-attchip] [data-testid=ob-att-remove]").click()
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip]').length === 0")
    check("remocao do ZIP pendente", True)

    # 7) arrastar e soltar
    page.evaluate("""() => {
      const bytes = Uint8Array.from(atob(%s), c => c.charCodeAt(0));
      const dt = new DataTransfer(); dt.items.add(new File([bytes], 'arrastado.zip', { type: 'application/zip' }));
      const box = document.querySelector('[data-testid=ob-composer]');
      box.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true }));
      box.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true }));
    }""" % json.dumps(__import__("base64").b64encode(mkzip({"d.md": "# d\nconteudo"})).decode()))
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 1", timeout=15000)
    check("arrastar e soltar ZIP", "arrastado.zip" in page.locator("[data-testid=ob-attchip]").first.inner_text())

    # 8) persistencia: recarregar a pagina e ver o ZIP pendente e o do historico
    page.reload(); page.wait_for_selector("#screens", timeout=30000); page.wait_for_timeout(1200)
    open_brain(page, "Charlote")
    page.wait_for_timeout(2500)
    names = page.eval_on_selector_all("[data-testid=ob-attchip]", "els => els.map(e => e.innerText.split('\\n')[0])")
    check("ZIP pendente preservado apos recarregar (sem sobras do cancelamento)", names == ["arrastado.zip"], str(names))

    # 9) mobile
    m = b.new_context(viewport={"width": 390, "height": 800}, has_touch=True, is_mobile=True)
    mp = m.new_page(); goto_app(mp); open_brain(mp, "Charlote")
    mp.set_input_files("[data-testid=ob-file-input]", file("nome-bem-comprido-de-um-pacote-importante-do-cliente-charlote-rio.zip", zdata, "application/zip"))
    mp.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length >= 1", timeout=20000)
    mp.click("[data-testid=ob-zip-expand]")
    mp.wait_for_selector("[data-testid=ob-zip-contents]")
    sw = mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1 && document.body.scrollWidth <= window.innerWidth + 1")
    check("mobile (390px) sem rolagem horizontal com o conteudo do ZIP", sw)
    shot(mp, "06-mobile-zip")
    m.close()

    check("sem erros JS na pagina", not errors, str(errors[:3]))
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
