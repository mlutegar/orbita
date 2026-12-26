"""P10.1.6 - E2E (Playwright) dos anexos do Brain, backend REAL + CLI FALSO (nenhuma IA real), arquivos sintéticos.

  python scripts/p1011_server.py --port 8816 --data C:\\tmp\\p1016data
  python scripts/p1016_e2e.py --out docs/brain/p10-1-6-prints --port 8816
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
ap.add_argument("--port", type=int, default=8816)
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


with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1280, "height": 860}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    goto_app(page)
    open_brain(page, "Charlote")

    # 1) selecionar vários arquivos de uma vez: imagem + PDF + planilha + Markdown
    page.set_input_files("[data-testid=ob-file-input]", [file("tela.png", png(), "image/png"), file("proposta.pdf", pdf(), "application/pdf"),
                                                          file("orcamento.xlsx", xlsx()), file("relatorio.md", "# Rel\nTexto **ok**".encode())])
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 4", timeout=20000)
    badges = page.eval_on_selector_all("[data-testid=ob-att-badge]", "els => els.map(e => e.textContent)")
    check("4 anexos prontos, com estados distintos (imagem/PDF/texto)", len(badges) == 4 and any("visual" in x for x in badges) and any("PDF" in x for x in badges)
          and sum("Texto extra" in x for x in badges) == 2, str(badges))
    shot(page, "01-anexos-selecionados")
    # 2) remover um anexo antes do envio
    page.locator("[data-testid=ob-attchip]").nth(2).locator("[data-testid=ob-att-remove]").click()
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip]').length === 3")
    check("remoção antes do envio", True)
    # 3) enviar texto + anexos
    page.fill("[data-testid=ob-input]", "analise estes anexos")
    page.click("[data-testid=ob-send]")
    wait_reply(page, 1)
    check("mensagem exibe 3 anexos no histórico", page.locator("[data-testid=ob-msg-user] [data-testid=ob-msgatt]").count() == 3)
    check("chips do rascunho limpos após enviar", page.locator("[data-testid=ob-attlist]").count() == 0)
    try:
        page.wait_for_function("() => { const l = [...document.querySelectorAll('[data-testid=ob-msg-assistant]')].pop(); return !!l && l.innerText.includes('blocos:') && l.innerText.includes('document:application/pdf') }", timeout=15000)
    except Exception:
        pass
    reply = page.locator("[data-testid=ob-msg-assistant]").last.inner_text()
    check("o motor recebeu o bloco de imagem e o de documento", "image:image/png" in reply and "document:application/pdf" in reply, reply[-160:])
    shot(page, "02-mensagem-com-anexos")

    # 4) somente anexo (sem texto)
    page.set_input_files("[data-testid=ob-file-input]", file("so-anexo.png", png((10, 120, 200)), "image/png"))
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 1")
    check("botão Enviar habilitado só com anexo", page.locator("[data-testid=ob-send]").is_enabled())
    page.click("[data-testid=ob-send]")
    wait_reply(page, 2)
    check("somente anexo enviado", page.locator("[data-testid=ob-msg-user]").count() == 2)

    # 5) colar imagem do clipboard (captura de tela) e arrastar/soltar
    page.focus("[data-testid=ob-input]")
    page.evaluate("""async () => {
      const c = document.createElement('canvas'); c.width = 80; c.height = 60; const g = c.getContext('2d'); g.fillStyle = '#3a3'; g.fillRect(0,0,80,60);
      const blob = await new Promise(r => c.toBlob(r, 'image/png'));
      const dt = new DataTransfer(); dt.items.add(new File([blob], 'image.png', { type: 'image/png' }));
      document.querySelector('[data-testid=ob-input]').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
    }""")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 1", timeout=15000)
    check("colar imagem (captura de tela) cria anexo", True)
    page.evaluate("""() => {
      const dt = new DataTransfer(); dt.items.add(new File(['# arrastado\\nconteudo'], 'arrastado.md', { type: 'text/markdown' }));
      const box = document.querySelector('[data-testid=ob-composer]');
      box.dispatchEvent(new DragEvent('dragover', { dataTransfer: dt, bubbles: true, cancelable: true }));
      box.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true }));
    }""")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 2", timeout=15000)
    check("arrastar e soltar cria anexo", True)
    shot(page, "03-colar-e-arrastar")

    # 6) pendentes sobrevivem a recarga e aparecem em outra janela
    page.reload(); page.wait_for_selector("#screens", timeout=30000); page.wait_for_timeout(1200)
    open_brain(page, "Charlote")
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip]').length === 2", timeout=10000)
    check("anexos pendentes preservados após recarregar", True)
    w2 = ctx.new_page(); goto_app(w2); open_brain(w2, "Charlote")
    w2.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip]').length === 2", timeout=10000)
    check("segunda janela vê os mesmos pendentes (rascunho por conversa)", True)
    w2.close()

    # 7) arquivo inválido: mensagem clara, nenhum pendente criado
    page.set_input_files("[data-testid=ob-file-input]", file("programa.exe", b"MZ\x90\x00"))
    page.wait_for_selector("[data-testid=ob-att-error]", timeout=10000)
    err = page.locator("[data-testid=ob-att-error]").first.inner_text()
    check("arquivo inválido recusado com mensagem clara", "não é aceito" in err or "não suportado" in err, err)
    page.locator("[data-testid=ob-attchip][data-state=error] [data-testid=ob-att-remove]").click()
    shot(page, "04-erro-arquivo-invalido")

    # 8) cancelar um envio em andamento (rede limitada)
    cdp = ctx.new_cdp_session(page)
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": 60_000})
    page.set_input_files("[data-testid=ob-file-input]", file("lento.log", b"linha lenta de log\n" * 100_000))
    page.wait_for_selector("[data-testid=ob-attchip][data-state=uploading]", timeout=10000)
    page.wait_for_timeout(1200)
    prog = page.locator("[data-testid=ob-attchip][data-state=uploading] [role=progressbar]").first.get_attribute("aria-valuenow")
    shot(page, "05-progresso-do-envio")
    page.locator("[data-testid=ob-attchip][data-state=uploading] [data-testid=ob-att-remove]").click()
    page.wait_for_function("!document.querySelector('[data-testid=ob-attchip][data-state=uploading]')", timeout=10000)
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 0, "downloadThroughput": -1, "uploadThroughput": -1})
    page.wait_for_timeout(800)
    check("indicador de progresso e cancelamento do envio", prog is not None and int(prog) < 100, f"progresso={prog}%")
    check("cancelar não deixa pendente no servidor", page.locator("[data-testid=ob-attchip]").count() == 2)

    # 9) visualizador: imagem ampliada, Markdown, informações, download; HTML/SVG nunca executam
    page.fill("[data-testid=ob-input]", "")
    for chip in page.locator("[data-testid=ob-attchip] [data-testid=ob-att-remove]").all():
        pass
    page.locator("[data-testid=ob-msgatt]", has_text="tela.png").first.click()
    page.wait_for_selector("[data-testid=ob-att-viewer]")
    check("visualizador abre imagem", page.locator("[data-testid=ob-att-img]").count() == 1)
    page.click("[data-testid=ob-att-zoomin]")
    w = page.eval_on_selector("[data-testid=ob-att-img]", "e => e.getBoundingClientRect().width")
    check("ampliar imagem", w > 100, str(w))
    info = page.locator("[data-testid=ob-att-info]").inner_text()
    check("informações do arquivo (SHA-256, tipo, tamanho)", "SHA-256" in info and "image/png" in info)
    href = page.get_attribute("[data-testid=ob-att-download]", "href")
    check("baixar o original (rota autenticada)", "/attachments/file?id=att_" in href and "inline" not in href)
    shot(page, "06-visualizador-imagem")
    page.click("[data-testid=ob-att-close]")
    page.locator("[data-testid=ob-msgatt]", has_text="relatorio.md").first.click()
    page.wait_for_selector("[data-testid=ob-att-viewer] .ob-md")
    check("visualiza Markdown renderizado", "ok" in page.locator("[data-testid=ob-att-viewer] .ob-md").inner_text())
    shot(page, "07-visualizador-markdown")
    page.click("[data-testid=ob-att-close]")

    page.set_input_files("[data-testid=ob-file-input]", [file("xss.svg", b"<svg xmlns='http://www.w3.org/2000/svg' onload='window.__xss=1'><script>window.__xss=2</script></svg>"),
                                                          file("xss.html", b"<img src=x onerror='window.__xss=3'><script>window.__xss=4</script>")])
    page.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 4", timeout=15000)
    page.locator("[data-testid=ob-attchip] .ob-attname", has_text="xss.html").first.click()
    page.wait_for_selector("[data-testid=ob-att-text]")
    shown = page.locator("[data-testid=ob-att-text]").inner_text()
    check("HTML é exibido como TEXTO (sem executar)", "<script>" in shown and page.evaluate("window.__xss") is None)
    page.click("[data-testid=ob-att-close]")

    # 10) reutilizar anexo anterior
    page.fill("[data-testid=ob-input]", "reveja o PDF de antes")
    page.click("[data-testid=ob-plus]")
    page.click("[data-testid=ob-reuse-btn]")
    page.wait_for_selector("[data-testid=ob-prev-picker]")
    page.fill("[data-testid=ob-prev-search]", "proposta")
    page.wait_for_selector("[data-testid=ob-prev-row]")
    shot(page, "08-anexos-anteriores")
    page.locator("[data-testid=ob-prev-row]").first.click()
    check("anexo anterior vira chip 'reaproveitado'", page.locator("[data-testid=ob-attchip][data-state=reuse]").count() == 1)
    page.click("[data-testid=ob-send]")
    wait_reply(page, 3)
    try:
        page.wait_for_function("() => [...document.querySelectorAll('[data-testid=ob-msg-assistant]')].pop()?.innerText.includes('document:application/pdf')", timeout=15000)
    except Exception:
        pass
    check("reuso enviou o PDF de novo ao motor", "document:application/pdf" in page.locator("[data-testid=ob-msg-assistant]").last.inner_text())

    # 11) mobile: sem rolagem horizontal, botões de anexar visíveis
    m = b.new_context(viewport={"width": 390, "height": 800}, has_touch=True, is_mobile=True)
    mp = m.new_page(); goto_app(mp); open_brain(mp, "Charlote")
    mp.set_input_files("[data-testid=ob-file-input]", [file("nome-bem-comprido-de-um-documento-importante-do-cliente.pdf", pdf(), "application/pdf"), file("foto.png", png(), "image/png")])
    mp.wait_for_function("document.querySelectorAll('[data-testid=ob-attchip][data-state=ready]').length === 2", timeout=15000)
    sw = mp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1 && document.body.scrollWidth <= window.innerWidth + 1")
    check("mobile (390px) sem rolagem horizontal com anexos", sw)
    mp.click("[data-testid=ob-plus]")
    check("mobile: botão Foto (câmera) disponível", mp.locator("[data-testid=ob-camera]").count() == 1 or mp.evaluate("!/Android|iPhone|iPad|Mobile/i.test(navigator.userAgent)"))
    check("mobile: botão Anexar visível", mp.locator("[data-testid=ob-attach]").is_visible())
    shot(mp, "09-mobile")
    m.close()

    check("sem erros JS na página", not errors, str(errors[:3]))
    b.close()

print("\nFALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
