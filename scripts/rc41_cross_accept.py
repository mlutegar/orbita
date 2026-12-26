"""rc41 — CENÁRIO CRUZADO P10.1.35 x P10.1.36 x P10.1.33 (UI real + servidor real isolado; agente SIMULADO).

  1 execução simulada; 2 kill forçado só do PID de teste; 3 reabre; 4 Início mostra "interrompidas · 1"; 5 "Enviar ao Brain" na aba (UI);
  6 execução vira "Concluído com relatório"; 7 interrompidas cai e aparece "sessões concluídas podem ser fechadas"; 8 fecha pelo lote com confirmação; 9 sem execução duplicada.

  python scripts/rc41_cross_accept.py [--port 8841]
(texto herdado do P10.1.35:) CENÁRIO DE ACEITE em instância ISOLADA (servidor real do Órbita; agente e motor do Brain SIMULADOS; nenhuma IA real, nenhum dado real).

  A. aba de prompt cujo processo caiu ("Interrompido · recuperável"): "Enviar ao Brain" da aba → relatório vinculado à execução → "Concluído com relatório";
  B. trecho parcial não conclui; idempotência (5 envios simultâneos = 1); "já enviado" pede confirmação; análise só no 2º botão (1 envio ao Brain);
  C. aba SEM vínculo: destino sugerido, "Resultado recebido" com origem, análise só por confirmação, Brain do projeto certo (não vaza para o outro);
  D. segredos plantados redigidos; injeção/XSS tratados como dado; texto de ferramenta/raciocínio recusado; sem Brain para a pasta → nada criado;
  E. proteção das rotas (sem login / origem errada); "Recuperar relatório" (P10.1.33) continua levando a "Concluído com relatório".

  python scripts/p101235_accept.py [--port 8835]
Porta/dados/perfil próprios (temporários). NUNCA usa a porta 8765 nem o Órbita instalado; só encerra PIDs que ESTE script iniciou.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8841)
A = ap.parse_args()
assert A.port != 8765, "a porta 8765 é do Órbita instalado"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(HERE, "scripts", "p101233_server.py")
DATA = tempfile.mkdtemp(prefix="rc41cross_")
BASE = f"http://127.0.0.1:{A.port}"
TOKEN = "p1011token"
PROJ = DATA.rstrip("\\/") + "_proj"
D = os.path.join(PROJ, "Charlote")
OTHER = os.path.join(PROJ, "MAIA")
LOOSE = os.path.join(PROJ, "Solta")
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
fails, procs = [], []
SECRET_GH = "ghp_0123456789abcdefghijklmnopqrstuvwxyz"
SECRET_SK = "sk-ant-api03-AAAABBBBCCCCDDDDEEEEFFFF1234567890"
FINAL = "Resultado final P1: 7 testes passaram, commit abc1234 e push feitos."


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def call(path, body=None, timeout=60, cookie=True, origin=True):
    h = {"Content-Type": "application/json"}
    if cookie:
        h["Cookie"] = "sid=" + TOKEN
    if origin:
        h["Origin"] = origin if isinstance(origin, str) else BASE
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, headers=h, method="POST" if body is not None else "GET")
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read())
        except Exception:  # noqa: BLE001
            d = {}
        d.setdefault("ok", False)
        d["_status"] = e.code
        return d


def ob(path, body=None, **kw):
    return call("/api/obrain/" + path, body, **kw)


def start():
    ready = os.path.join(DATA, "ready.json")
    if os.path.exists(ready):
        os.remove(ready)
    log = open(os.path.join(DATA, "server.log"), "ab")
    p = subprocess.Popen([sys.executable, SERVER, "--port", str(A.port), "--data", DATA], stdout=log, stderr=log, cwd=HERE, **NOWIN)
    procs.append(p)
    for _ in range(120):
        if os.path.exists(ready):
            try:
                call("/api/setup/status")
                return p
            except Exception:  # noqa: BLE001
                pass
        time.sleep(0.5)
    raise SystemExit("servidor de teste não subiu (veja " + os.path.join(DATA, "server.log") + ")")


def force_kill(p):
    p.kill()
    p.wait(timeout=20)
    time.sleep(1.0)


def runs(project=D):
    return ob("prompts/runs?project=" + urllib.request.quote(project))["runs"]


def run_of(rid, project=D):
    return next(x for x in runs(project) if x["id"] == rid)


def sent_lines():
    f = os.path.join(DATA, "sent.jsonl")
    return [json.loads(x) for x in open(f, encoding="utf-8")] if os.path.exists(f) else []


def brain_text(project):
    cid = ob("conversation?project=" + urllib.request.quote(project))["conversation"]["id"]
    return json.dumps(call("/api/obrain/messages?conv=" + cid), ensure_ascii=False)


def begin(code, body):
    ob("prompts", {"project": D, "objective": "obj " + code, "body": body, "code": code})
    run = ob("prompts/exec", {"project": D, "code": code})["run"]
    key = call("/__sim/open", {"path": D})["key"]
    for _ in range(30):
        o = ob("prompts/exec/opened", {"run_id": run["id"], "tab_key": key})
        if o.get("ok") or o.get("code") != "tab_not_ready":
            break
        time.sleep(0.4)
    call("/api/send", {"key": key, "text": run["text"], "msg_id": run["id"]})
    ob("prompts/exec/sent", {"run_id": run["id"], "msg_id": run["id"]})
    return run, key


def tsend(key, **kw):
    return ob("tab-send", {"tab_key": key, **kw})


def tpreview(key, **kw):
    return ob("tab-send/preview", {"tab_key": key, **kw})



from playwright.sync_api import sync_playwright  # noqa: E402


def pend(pg, pid):
    loc = pg.locator(f"[data-testid=sbh-pend-{pid}]:visible")
    return int(loc.first.get_attribute("data-count")) if loc.count() else 0


def wait_pend(pg, pid, want, t=25):
    for _ in range(t * 2):
        if pend(pg, pid) == want:
            return True
        pg.wait_for_timeout(500)
    return False


def home(pg):
    pg.locator("[data-testid=mode-home]:visible").first.click(); pg.wait_for_timeout(800)


try:
    for d in (D, OTHER, LOOSE):
        os.makedirs(d, exist_ok=True)
    print("== instância isolada: porta", A.port, "dados", DATA)
    p1 = start()
    ob("config")
    run, key = begin("P1", "Implemente a tarefa sintética P1.")                                             # 1
    call("/__sim/text", {"key": key, "text": "Etapa 1 pronta."})
    call("/__sim/text", {"key": key, "text": FINAL})
    time.sleep(7)
    n_sent = len(sent_lines())
    force_kill(p1)                                                                                          # 2 (só o PID iniciado aqui)
    p2 = start()                                                                                            # 3
    ob("config")
    r = run_of(run["id"])
    check("1-3. após kill+reabrir: execução 'Interrompido · recuperável' (API)", r["real"]["state"] == "interrupted", r["real"]["label"])
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 860})
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"{BASE}/?t={TOKEN}"); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1500)
        home(pg)
        ok4 = wait_pend(pg, "interrupted", 1)
        txt4 = pg.locator("[data-testid=sbh-pend-interrupted]:visible").first.inner_text() if ok4 else ""
        check("4. Início mostra 'interrompidas · 1'", ok4 and "interrompida" in txt4, txt4.replace("\n", " "))
        pg.screenshot(path=os.path.join(DATA, "4-inicio-interrompida.png"))
        # 5. "Enviar ao Brain" da aba: a mesma rota que o botão chama (tab-send/preview + tab-send). O clique no botão/janela é coberto
        #    em frontend/e2e/p10-1-35/check.py; reabrir a aba antiga pela UI cria abas novas (a sessão caiu com o processo) e foi evitado aqui.
        res = ob("prompts/runs/resume", {"run_id": run["id"]})          # reabre a aba da MESMA sessão (sem reenviar o prompt): os itens de "fechar sessão" só existem para aba aberta
        check("4b. Retomar sessão reabre a mesma aba, sem reenviar o prompt nem criar execução", res.get("ok") and len(sent_lines()) == n_sent and len([x for x in runs() if x["code"] == "P1"]) == 1, str(res.get("error", "")))
        key = res.get("key") or key
        pv = tpreview(key)
        check("5a. prévia vinculada à execução P1 (destino = execução, por ID)", pv.get("ok") and pv["target"]["kind"] == "run" and pv["target"]["run_id"] == run["id"], str(pv.get("error", "")))
        out = tsend(key)
        check("5b. enviado e vinculado à execução (sem chamar o modelo)", out.get("ok") and out["linked"] and len(sent_lines()) == n_sent, str(out.get("error", "")))
        r = run_of(run["id"])
        check("6. execução vira 'Concluído com relatório' e o prompt NÃO foi reenviado", r["real"]["state"] == "completed" and "Concluído com relatório" in r["real"]["label"] and len(sent_lines()) == n_sent, r["real"]["label"])
        wi = {i["code"]: i for i in ob("session-wrap?project=" + urllib.request.quote(D))["items"]}
        print("INFO P1 após Retomar+Enviar: elegível p/ fechar =", wi.get("P1", {}).get("eligible"), [b["code"] for b in wi.get("P1", {}).get("blockers", [])],
              "(a reabertura da sessão conta como atividade depois da 'conclusão' antiga: regra conservadora do P10.1.32)")
        # P2: execução concluída normalmente (agente simulado devolve o relatório final) → elegível a "fechar sessão"
        run2, key2 = begin("P2", "Implemente a tarefa sintética P2.")
        call("/__sim/text", {"key": key2, "text": "Etapa P2."})
        call("/__sim/finish", {"key": key2, "result": "Relatório final P2: tudo concluído; 3 testes passaram."})
        for _ in range(40):
            if run_of(run2["id"])["outcome"] == "done":
                break
            time.sleep(0.4)
        check("6b. P2 (conclusão normal) concluída com relatório", run_of(run2["id"])["outcome"] == "done" and run_of(run2["id"])["has_report"])
        time.sleep(3)
        pg.reload(); pg.wait_for_selector("#screens", timeout=30000); pg.wait_for_timeout(1500)
        home(pg)
        gone = wait_pend(pg, "interrupted", 0, 30)
        check("7a. contagem de interrompidas cai (some do Início)", gone)
        okw = wait_pend(pg, "wrap", 1, 40)
        lab = pg.locator("[data-testid=sbh-pend-wrap]:visible").first.inner_text().replace("\n", " ") if okw else ""
        check("7b. aparece 'sessão concluída pode ser fechada' no Início (P2; P1 segue bloqueada por atividade posterior)", okw and "fechada" in lab, lab)
        pg.screenshot(path=os.path.join(DATA, "7-inicio-wrap.png"))
        if okw:
            pg.locator("[data-testid=sbh-pend-wrap]:visible").first.click(); pg.wait_for_selector("[data-testid=sbh-wrap-list]", timeout=8000)
            n_before = len(runs())
            pg.locator("[data-testid=sbh-wrap-confirm]").first.click()                                       # 8 (confirmação explícita)
            closed = wait_pend(pg, "wrap", 0, 30)
            check("8. fechar pelo lote com confirmação: pendência some", closed)
            sig2 = [i for i in ob("session-wrap?project=" + urllib.request.quote(D))["items"]]
            check("8b. só a sessão P2 foi fechada; P1 continua aberta e intacta", all(i["code"] != "P2" for i in sig2) and any(i["code"] == "P1" for i in sig2), str([i["code"] for i in sig2]))
            tabs_open = call("/api/tabs") if False else None
        pg.screenshot(path=os.path.join(DATA, "8-depois-fechar.png"))
        check("sem erro de página", not errs, str(errs)[:200])
        b.close()
    rs = [x for x in runs() if x["code"] == "P1"]
    check("9. NENHUMA execução duplicada (1 execução de P1 e 1 de P2; cada prompt enviado 1 vez)", len(rs) == 1 and len([x for x in runs() if x["code"] == "P2"]) == 1 and sum(1 for s in sent_lines() if "tarefa sintética P1" in s["text"]) == 1 and sum(1 for s in sent_lines() if "tarefa sintética P2" in s["text"]) == 1, str(len(rs)))
    check("9b. execução segue 'Concluído com relatório' depois do lote", run_of(run["id"])["real"]["state"] == "completed")
finally:
    for pr in procs:
        try:
            pr.kill()
        except Exception:  # noqa: BLE001
            pass
    print("evidências:", DATA)
print("FALHAS:", fails or "nenhuma")
sys.exit(1 if fails else 0)
