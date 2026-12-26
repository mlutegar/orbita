"""P10.1.33 — CENÁRIO DE ACEITE em instância ISOLADA com motor/executor SIMULADO (nenhuma IA real, nenhum dado real).

  1. inicia uma execução de teste;           2. mata À FORÇA o processo do Órbita de teste (só o PID que ESTE script iniciou);
  3. reabre;  4. vê "Interrompido · recuperável";  5. "Retomar sessão" (sem reenviar o prompt);  6. conclusão;
  7. relatório no Brain CORRETO;             8. uma única execução registrada.
  + 2º cenário: o agente terminou mas o Órbita caiu antes de registrar o relatório → "Recuperar relatório" da transcrição.

  python scripts/p101233_accept.py [--port 8831]
Porta/dados/perfil próprios (temporários). NUNCA usa a porta 8765 nem o Órbita instalado. Sai com código 1 se algum passo falhar.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8831)
A = ap.parse_args()
assert A.port != 8765, "a porta 8765 é do Órbita instalado"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(HERE, "scripts", "p101233_server.py")
DATA = tempfile.mkdtemp(prefix="p101233acc_")
BASE = f"http://127.0.0.1:{A.port}"
TOKEN = "p1011token"
PROJ = DATA.rstrip("\\/") + "_proj"
D = os.path.join(PROJ, "Charlote")          # projeto do prompt
OTHER = os.path.join(PROJ, "MAIA")          # OUTRO projeto (o relatório nunca pode ir para o Brain dele)
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
fails, procs = [], []


def check(name, cond, extra=""):
    print(("OK   " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def call(path, body=None, timeout=30):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "Cookie": "sid=" + TOKEN, "Origin": BASE}, method="POST" if body is not None else "GET")
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read())
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": str(e)}


def ob(path, body=None):
    return call("/api/obrain/" + path, body)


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
    """Encerramento ABRUPTO: só o PID iniciado por este script (nunca por nome ou porta)."""
    p.kill()
    p.wait(timeout=20)
    time.sleep(1.0)


def runs(project=D):
    return ob("prompts/runs?project=" + urllib.request.quote(project))["runs"]


def sent_lines():
    f = os.path.join(DATA, "sent.jsonl")
    return [json.loads(x) for x in open(f, encoding="utf-8")] if os.path.exists(f) else []


def begin(code, body):
    pc = ob("prompts", {"project": D, "objective": "obj " + code, "body": body, "code": code})
    px = ob("prompts/exec", {"project": D, "code": code})
    if "run" not in px:
        raise SystemExit("prompts/exec falhou: %s | criar: %s" % (px, pc))
    run = px["run"]
    key = call("/__sim/open", {"path": D})["key"]
    for _ in range(30):
        o = ob("prompts/exec/opened", {"run_id": run["id"], "tab_key": key})
        if o.get("ok") or o.get("code") != "tab_not_ready":
            break
        time.sleep(0.4)
    check(f"{code}: vínculo gravado ANTES do envio (aba ligada, estado 'opened')", o.get("ok") and o["run"]["tab_key"] == key and o["run"]["state"] == "opened")
    s = call("/api/send", {"key": key, "text": run["text"], "msg_id": run["id"]})
    check(f"{code}: envio aceito", s.get("ok"))
    ob("prompts/exec/sent", {"run_id": run["id"], "msg_id": run["id"]})
    return run, key


try:
    os.makedirs(D, exist_ok=True)
    os.makedirs(OTHER, exist_ok=True)
    print("== instância isolada: porta", A.port, "dados", DATA)
    p1 = start()
    ob("config")                              # o Brain sincroniza o registro de projetos (como ao abrir o Brain)
    # ── cenário 1: queda durante a execução → retomar ─────────────────────────────────────────────────────────────
    run, key = begin("P1", "Implemente a tarefa sintética P1.")
    call("/__sim/text", {"key": key, "text": "Comecei a trabalhar na tarefa P1."})
    time.sleep(0.5)
    r = next(x for x in runs() if x["id"] == run["id"])
    check("1. durante a execução: estado real 'Executando' e ID da sessão já gravado em disco", r["real"]["state"] == "running" and r["claude_session_id"], f"{r['real']['label']} sid={r['claude_session_id']}")
    sid = r["claude_session_id"]
    n_sent = len(sent_lines())
    force_kill(p1)
    print("-- 2. processo do Órbita de teste morto à força (PID %d)" % p1.pid)
    p2 = start()
    ob("config")
    print("-- 3. reaberto (PID %d)" % p2.pid)
    r = next(x for x in runs() if x["id"] == run["id"])
    check("4. 'Interrompido · recuperável' (nunca 'concluído')", r["real"]["state"] == "interrupted" and r["real"]["label"] == "Interrompido · recuperável" and r["real"]["can_resume"],
          f"{r['real']['label']} · {r['real']['reason']}")
    check("4b. desfecho 'desconhecido', sessão preservada", r["outcome"] == "unknown" and r["claude_session_id"] == sid)
    inv = ob("orchestration?project=" + urllib.request.quote(D))
    it = next(i for i in inv["items"] if i["code"] == "P1")
    check("4c. inventário usa a MESMA fonte (sem 'concluído' e sem 'aba missing')", it["life"] != "done" and it["real"]["state"] == "interrupted" and "missing" not in json.dumps(it["real"]["label"] + it["real"]["reason"]).lower(),
          f"life={it['life']} real={it['real']['label']}")
    res = ob("prompts/runs/resume", {"run_id": run["id"]})
    check("5. Retomar sessão ok (mesma sessão)", res.get("ok") and res.get("key"), str(res.get("error", "")))
    res2 = ob("prompts/runs/resume", {"run_id": run["id"]})
    check("5b. duplo clique idempotente (aba já aberta, sem nova retomada)", res2.get("ok") and res2.get("already_open"))
    check("5c. o prompt NÃO foi reenviado", len(sent_lines()) == n_sent, f"{len(sent_lines())} envios")
    r = next(x for x in runs() if x["id"] == run["id"])
    check("5d. após retomar: 'Parado' (aguardando você), mesma execução", r["real"]["state"] == "stopped" and r["resume_count"] == 1 and r["tab_key"] == res["key"])
    # 6. conclusão da sessão retomada
    nkey = res["key"]
    call("/api/send", {"key": nkey, "text": "Continue de onde parou.", "msg_id": "m_cont_1"})
    call("/__sim/text", {"key": nkey, "text": "Concluindo..."})
    call("/__sim/finish", {"key": nkey, "result": "Relatório final P1: tudo concluído; 4 testes passaram."})
    for _ in range(30):
        r = next(x for x in runs() if x["id"] == run["id"])
        if r["outcome"] == "done":
            break
        time.sleep(0.4)
    check("6. conclusão registrada NA MESMA execução, com relatório", r["outcome"] == "done" and r["has_report"] and r["real"]["state"] == "completed", f"{r['real']['label']}")
    rep = ob("prompts/runs/report?run_id=" + run["id"])["report"]
    check("6b. relatório capturado", "4 testes passaram" in (rep.get("report_text") or ""))
    # 7. relatório no Brain correto
    fw = ob("prompts/runs/report/forward", {"run_id": run["id"]})
    check("7. relatório enviado ao Brain", fw.get("ok") and (fw.get("forwarded") or fw.get("queued")), str(fw.get("error", fw.get("code", ""))))
    conv_a = ob("conversation?project=" + urllib.request.quote(D))["conversation"]["id"]
    conv_b = ob("conversation?project=" + urllib.request.quote(OTHER))["conversation"]["id"]
    time.sleep(1.0)
    ma = json.dumps(call("/api/obrain/messages?conv=" + conv_a), ensure_ascii=False)
    mb = json.dumps(call("/api/obrain/messages?conv=" + conv_b), ensure_ascii=False)
    check("7b. relatório chegou ao Brain do PRÓPRIO projeto", "RELATÓRIO DE EXECUÇÃO" in ma and "4 testes passaram" in ma)
    check("7c. nada vazou para o Brain de OUTRO projeto", "4 testes passaram" not in mb and "P1" not in mb)
    # 8. uma única execução
    mine = [x for x in runs() if x["code"] == "P1"]
    check("8. UMA única execução registrada para P1", len(mine) == 1, f"{len(mine)}")
    check("8b. o prompt original foi enviado UMA vez (nenhuma reexecução)", sum(1 for s in sent_lines() if "Implemente a tarefa sintética P1." in s["text"]) == 1)

    # ── cenário 2: o agente terminou, o Órbita caiu antes de registrar o relatório → recuperar da transcrição ──────
    run2, key2 = begin("P2", "Implemente a tarefa sintética P2.")
    call("/__sim/text", {"key": key2, "text": "Trabalhando em P2."})
    call("/__sim/transcript_final", {"key": key2, "text": "Resposta final P2: concluí e validei 7 itens."})
    force_kill(p2)
    print("-- 2º cenário: Órbita morto à força antes do relatório (PID %d)" % p2.pid)
    p3 = start()
    ob("config")
    r2 = next(x for x in runs() if x["id"] == run2["id"])
    check("9. P2 'Interrompido · recuperável' com relatório recuperável", r2["real"]["state"] == "interrupted" and r2["real"]["can_recover"], r2["real"]["label"])
    rc = ob("prompts/runs/recover-report", {"run_id": run2["id"]})
    r2 = next(x for x in runs() if x["id"] == run2["id"])
    check("9b. relatório recuperado, marcado 'recuperado (pode estar incompleto)'", rc.get("ok") and r2["real"]["recovered"] and "recuperado (pode estar incompleto)" in r2["real"]["label"], r2["real"]["label"])
    rc2 = ob("prompts/runs/recover-report", {"run_id": run2["id"]})
    check("9c. recuperar de novo é idempotente (nada muda)", rc2.get("ok") and rc2.get("changed") is False)
    check("9d. UMA execução de P2 e prompt não reenviado", len([x for x in runs() if x["code"] == "P2"]) == 1 and sum(1 for s in sent_lines() if "tarefa sintética P2" in s["text"]) == 1)
    force_kill(p3)
finally:
    for p in procs:
        if p.poll() is None:
            p.kill()                       # só os PIDs que ESTE script iniciou
            try:
                p.wait(timeout=20)
            except Exception:  # noqa: BLE001
                pass
    time.sleep(1.0)
    shutil.rmtree(DATA, ignore_errors=True)
    shutil.rmtree(PROJ, ignore_errors=True)
print("\nRESULTADO:", "FALHOU: " + "; ".join(fails) if fails else "TODOS OS PASSOS DO CENÁRIO DE ACEITE PASSARAM")
sys.exit(1 if fails else 0)
