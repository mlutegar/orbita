"""P10.1.55 - E2E da aba Mensagens (descartar e marcar enviada) em 390x844 e 1280 px, conferindo o MENSAGENS.md. Motor FALSO, dados descartáveis.
Uso: python scripts/p10155_e2e.py [--port 8773]   (sobe o próprio servidor e o encerra pelo PID)
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright  # noqa: E402
import p101127_e2e_helpers as H  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8773)
ap.add_argument("--out", default="")
A = ap.parse_args()
assert A.port != 8765, "a 8765 é do Órbita em uso"
fails = []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, str(extra)[:200])
    if not cond:
        fails.append(name)


def listening():
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", A.port)) == 0


def flow(pg, tag, data):
    md = os.path.join(data, "base", "projects", "charlote", "MENSAGENS.md")
    H.open_brain(pg, "Charlote")
    pg.fill("[data-testid=ob-input]", "Sugira uma mensagem")
    pg.click("[data-testid=ob-send]")
    pg.wait_for_selector("[data-testid=ob-mcard][data-phase=ok]", timeout=20000)
    H.go_tab(pg, "mensagens")
    pg.wait_for_selector("[data-testid=ob-msg]", timeout=10000)
    # segunda sugestão com o mesmo Para/Assunto: a primeira passa a aparecer como superada
    pg.click("[data-testid=ob-msg-new]")
    pg.fill("[data-testid=ob-mform-to]", "Ana Silva")
    pg.fill("[data-testid=ob-mform-subject]", "Prazo da entrega")
    pg.fill("[data-testid=ob-mform-body]", "Versão mais nova.")
    pg.click("[data-testid=ob-mform-save]")
    old, new = pg.locator("[data-testid=ob-msg][data-id=M-0001]"), pg.locator("[data-testid=ob-msg][data-id=M-0002]")
    pg.wait_for_selector("[data-testid=ob-msg][data-superseded=M-0002]", timeout=10000)
    check(f"{tag}: superada aparece como tal, não como pendente", old.locator("[data-testid=ob-msg-status]").inner_text().strip().lower() == "superada por m-0002")
    if A.out:
        pg.screenshot(path=os.path.join(A.out, f"{tag}-1-superada.png"))
    old.locator("[data-testid=ob-msg-cancel]").click()
    pg.wait_for_function("document.querySelector('[data-id=M-0001]')?.dataset.status === 'cancelada'", timeout=10000)
    check(f"{tag}: descartada", "descartada" in old.locator("[data-testid=ob-msg-status]").inner_text().lower())
    new.locator("[data-testid=ob-msg-sent]").click()
    pg.click("[data-testid=ob-msent-ok]")
    pg.wait_for_function("document.querySelector('[data-id=M-0002]')?.dataset.status === 'enviada'", timeout=10000)
    text = open(md, encoding="utf-8").read()
    a, b = text.split("## M-0002")
    check(f"{tag}: MENSAGENS.md reflete descarte e envio", "- Status: cancelada" in a and "- Status: enviada" in b and "- Enviada em: " in b)
    check(f"{tag}: sem rolagem horizontal", pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
    if A.out:
        pg.screenshot(path=os.path.join(A.out, f"{tag}-2-enviada.png"))


if A.out:
    os.makedirs(A.out, exist_ok=True)
for tag, vp, mobile in (("390x844", {"width": 390, "height": 844}, True), ("1280", {"width": 1280, "height": 800}, False)):
    assert not listening(), f"porta {A.port} ocupada; escolha outra com --port"
    data = tempfile.mkdtemp(prefix="p10155_")
    log = open(os.path.join(data, "server.log"), "w", encoding="utf-8")
    srv = subprocess.Popen([sys.executable, os.path.join(HERE, "p1012703_server.py"), "--port", str(A.port), "--data", data], stdout=log, stderr=log)
    try:
        for _ in range(120):
            if listening() or srv.poll() is not None:
                break
            time.sleep(0.5)
        assert listening(), open(os.path.join(data, "server.log"), encoding="utf-8").read()[-2000:]
        with sync_playwright() as p:
            br = p.chromium.launch()
            pg = br.new_page(viewport=vp, is_mobile=mobile, has_touch=mobile)
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(f"http://127.0.0.1:{A.port}/?t=p101token")
            try:
                flow(pg, tag, data)
                check(f"{tag}: sem erros de página", not errors, errors)
            except Exception as e:
                check(f"{tag}: fluxo", False, e)
            br.close()
    finally:
        srv.terminate()
        srv.wait(20)
        log.close()
        shutil.rmtree(data, ignore_errors=True)
print("FALHAS:", fails if fails else "nenhuma")
sys.exit(1 if fails else 0)
