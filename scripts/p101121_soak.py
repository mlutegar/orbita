"""P10.1.12.1 - SOAK (estende o do P10.1.12 com falhas de análise, reanálise concorrente e consultas de leitura concorrentes): execuções simuladas CONCORRENTES (run_send real + executor simulado), streaming, cancelamentos, falhas, reconexões SSE,
retorno de relatório (confirmação com clique duplo, fila com o Brain ocupado) e navegação. Nenhuma IA real; só números na saída.

  python scripts/p101121_soak.py --minutes 60 --port 18821 --out C:\\tmp\\soak10112 [--agents 6] [--baseline]

--baseline: roda só o fluxo que já existia antes do P10.1.12 (abrir aba + enviar + streaming + cancelar) para comparação de latência/memória.
Ao fim verifica invariantes: nenhuma execução presa, 1 envio por execução, 1 mensagem ao Brain por relatório confirmado, sem cruzar projetos.
"""
import argparse
import http.client
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import threading
import time
import urllib.parse

TOKEN = "soak-10112-descartavel"
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
ap = argparse.ArgumentParser()
ap.add_argument("--minutes", type=float, default=60)
ap.add_argument("--port", type=int, default=18821)
ap.add_argument("--out", required=True)
ap.add_argument("--agents", type=int, default=6)
ap.add_argument("--baseline", action="store_true")
ap.add_argument("--legacy", action="store_true", help="código rc29: sem rota de reanálise; mesmas cargas para comparar latências")
ap.add_argument("--readers", type=int, default=3)
ap.add_argument("--paged", action="store_true", help="P10.1.12.2: leitores pedem a lista PAGINADA (50 por página + próxima página), como a interface nova")
ap.add_argument("--preseed", type=int, default=0, help="P10.1.12.2: prompts sintéticos por projeto criados antes da carga (dataset representativo)")
ap.add_argument("--think", type=float, default=0.0, help="pausa extra (s) entre execuções de cada agente: perfil cotidiano")
ap.add_argument("--root", default=os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
ap.add_argument("--python", default=sys.executable)
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
DATA = os.path.join(A.out, "data")
shutil.rmtree(DATA, ignore_errors=True)
shutil.rmtree(DATA + "_proj", ignore_errors=True)


def pct(a, q):
    a = sorted(a)
    return a[min(len(a) - 1, int(len(a) * q))] if a else 0.0


class C:
    lat = {}
    errs = {}
    lock = threading.Lock()

    @classmethod
    def req(cls, method, path, body=None, timeout=60, op=None):
        t0 = time.perf_counter()
        try:
            h = http.client.HTTPConnection("127.0.0.1", A.port, timeout=timeout)
            data = json.dumps(body).encode() if body is not None else None
            h.request(method, path, data, {"Content-Type": "application/json", "Cookie": "sid=" + TOKEN, "Origin": f"http://127.0.0.1:{A.port}"})
            r = h.getresponse()
            raw = r.read()
            h.close()
            try:
                j = json.loads(raw)
            except Exception:
                j = {}
            st = r.status
        except Exception as e:  # noqa: BLE001
            j, st = {"error": str(e)}, 0
        dt = time.perf_counter() - t0
        k = op or path.split("?")[0]
        with cls.lock:
            cls.lat.setdefault(k, []).append(dt)
            if st == 0 or st >= 500:
                cls.errs[k] = cls.errs.get(k, 0) + 1
        return st, j


env = dict(os.environ, PYTHONIOENCODING="utf-8", CLAUDE_WEB_TOKEN=TOKEN)
srv = subprocess.Popen([A.python, os.path.join(A.root, "scripts", "p10112_server.py"), "--port", str(A.port), "--data", DATA],
                       cwd=A.root, env=env, stdout=open(os.path.join(A.out, "server.log"), "w"), stderr=subprocess.STDOUT, **NOWIN)
for _ in range(90):
    time.sleep(1)
    if C.req("GET", "/api/obrain/config")[0] == 200:
        break
else:
    print("servidor não subiu")
    sys.exit(2)
import psutil  # noqa: E402

proc = psutil.Process(srv.pid)
PROJ = [os.path.join(DATA + "_proj", n) for n in ("Ginasio", "Lowtax")]
stop = time.time() + A.minutes * 60
STATS = dict(retries=0, retry_dups=0, analysis_failed_seen=0, analyzed=0, reads=0, runs=0, done=0, failed=0, cancelled=0, forwarded=0, dismissed=0, queued=0, dup_clicks=0, reconnects=0, sse_events=0, sse_dups=0, nav=0)
PROMPTS = {}        # run_id -> dict(project, code, outcome_expected, forwarded)
LOCK = threading.Lock()
SEQ = [0]
samples = []
lag_samples = []


def next_code():
    with LOCK:
        SEQ[0] += 1
        return f"P{SEQ[0]}"


def sampler():
    while time.time() < stop:
        try:
            ch = proc.children(recursive=True)
            rss = proc.memory_info().rss + sum(c.memory_info().rss for c in ch if c.is_running())
            samples.append(dict(t=time.time(), rss=rss / 1e6, threads=proc.num_threads(), children=len(ch), cpu=proc.cpu_percent(interval=None)))
        except Exception:
            pass
        st, j = C.req("GET", "/api/health/loop", op="health/loop")
        if st == 200:
            lag_samples.append(j)
        time.sleep(15)


def sse_window(i):
    """Janela SSE que conecta, lê por um tempo e cai (reconexão); conta eventos msg_state duplicados por (msg_id,state)."""
    while time.time() < stop:
        seen = {}
        try:
            h = http.client.HTTPConnection("127.0.0.1", A.port, timeout=20)
            h.request("GET", "/api/events?t=" + TOKEN, headers={"Cookie": "sid=" + TOKEN})
            r = h.getresponse()
            end = time.time() + random.uniform(20, 70)
            buf = b""
            while time.time() < end and time.time() < stop:
                chunk = r.fp.readline()
                if not chunk:
                    break
                buf += chunk
                if chunk.startswith(b"data:"):
                    try:
                        m = json.loads(chunk[5:].decode("utf-8"))
                    except Exception:
                        continue
                    STATS["sse_events"] += 1
                    if m.get("type") == "msg_state":
                        k = (m.get("msg_id"), m.get("state"))
                        seen[k] = seen.get(k, 0) + 1
            STATS["sse_dups"] += sum(v - 1 for v in seen.values() if v > 1)
            h.close()
        except Exception:
            pass
        STATS["reconnects"] += 1
        time.sleep(random.uniform(0.5, 3))


def limit_toggler():
    """Janelas de 'limite de uso' no CLI do Brain (arquivo-sinal): 15 s ligado a cada 60 s. Não esgota nada: é o CLI FALSO."""
    f = os.path.join(DATA, "fakehome", "force_limit")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    while time.time() < stop:
        open(f, "w").write("1")
        time.sleep(15)
        if os.path.exists(f):
            os.remove(f)
        time.sleep(45)
    if os.path.exists(f):
        os.remove(f)


def reader(i):
    """Consultas concorrentes de interface (várias janelas): lista de prompts (leve), execuções do projeto e de um prompt."""
    random.seed(5000 + i)
    while time.time() < stop:
        pj = random.choice(PROJ)
        if A.paged:
            st_, pg = C.req("GET", "/api/obrain/prompts?limit=50&project=" + urllib.parse.quote(pj), op="R prompts_list")
            if st_ == 200 and pg.get("next_cursor") and random.random() < 0.4:
                C.req("GET", "/api/obrain/prompts?limit=50&cursor=" + urllib.parse.quote(pg["next_cursor"]) + "&project=" + urllib.parse.quote(pj), op="R prompts_page2")
        else:
            C.req("GET", "/api/obrain/prompts?light=1&project=" + urllib.parse.quote(pj), op="R prompts_list")
        C.req("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(pj), op="R runs_list_project")
        STATS["reads"] += 2
        time.sleep(random.uniform(0.3, 1.5))


def retry_all(rid, tries=3):
    res = []
    ths = [threading.Thread(target=lambda: res.append(C.req("POST", "/api/obrain/prompts/runs/report/retry", {"run_id": rid, "confirm_uncertain": True}, op="report_retry")[1])) for _ in range(tries)]
    [t.start() for t in ths]
    [t.join() for t in ths]
    return res


def one_run(agent, project, baseline):
    code = next_code()
    st, j = C.req("POST", "/api/obrain/prompts", {"project": project, "objective": f"soak {code}", "body": f"corpo do {code} " + "x" * random.randint(50, 3000), "code": code}, op="prompt_create")
    if st != 200:
        return
    mode = random.choice(["manual", "review", "review"])
    st, ex = C.req("POST", "/api/obrain/prompts/exec", {"project": project, "code": code, "return_mode": mode}, op="exec_prepare")
    if st != 200 or not ex.get("ok"):
        return
    run = ex["run"]
    rid = run["id"]
    if random.random() < 0.3:                                    # clique duplo: nada de segunda tentativa
        st, dup = C.req("POST", "/api/obrain/prompts/exec", {"project": project, "code": code}, op="exec_prepare_dup")
        STATS["dup_clicks"] += 1
        if not dup.get("run", {}).get("existing"):
            with LOCK:
                PROMPTS.setdefault("_errors", []).append("duplo clique criou 2a tentativa")
    st, op_ = C.req("POST", "/api/open", {"path": ex["path"], "label": code, "request_id": rid}, op="open")
    key = op_.get("key")
    if not key:
        return
    for _ in range(30):
        st, o = C.req("POST", "/api/obrain/prompts/exec/opened", {"run_id": rid, "tab_key": key}, op="exec_opened")
        if st == 200:
            break
        time.sleep(0.3)
    sendj = {}
    for _ in range(20):
        st, sendj = C.req("POST", "/api/send", {"key": key, "text": run["text"], "msg_id": rid}, op="send")
        if st == 200:
            break
        time.sleep(0.4)
    C.req("POST", "/api/obrain/prompts/exec/sent", {"run_id": rid, "msg_id": rid}, op="exec_sent")
    STATS["runs"] += 1
    with LOCK:
        PROMPTS[rid] = dict(project=project, code=code, mode=mode, key=key)
    # streaming
    for i in range(random.randint(2, 6)):
        C.req("POST", "/__sim/text", {"key": key, "text": f"trecho {i} do {code}"}, op="sim_text")
        if random.random() < 0.5:
            C.req("POST", "/__sim/tool", {"key": key, "id": f"t{i}", "name": random.choice(["Bash", "Edit", "Read"]), "input": {"command": "echo x", "file_path": "a/b.py"}}, op="sim_tool")
            C.req("POST", "/__sim/toolend", {"key": key, "id": f"t{i}"}, op="sim_toolend")
        time.sleep(random.uniform(0.05, 0.4))
    r = random.random()
    if r < 0.12:
        C.req("POST", "/api/exec/cancel", {"key": key}, op="cancel")
        exp = "cancelled"
    elif r < 0.2:
        C.req("POST", "/__sim/finish", {"key": key, "error": True}, op="sim_finish")
        exp = "failed"
    else:
        C.req("POST", "/__sim/finish", {"key": key, "result": f"## Relatório {code}\n- ok\n- texto unicode: ação ç ñ\n" + "linha\n" * random.randint(1, 200)}, op="sim_finish")
        exp = "done"
    t0 = time.perf_counter()
    got = None
    if baseline:                                  # código anterior ao P10.1.12 não tem desfecho: só espera o fim do turno e fecha
        time.sleep(0.6)
        C.req("POST", "/api/close", {"key": key}, op="close")
        return
    for _ in range(100):
        st, lst = C.req("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(project) + "&code=" + code, op="runs_list")
        runs = [x for x in lst.get("runs", []) if x["id"] == rid]
        if runs and runs[0].get("outcome"):
            got = runs[0]
            break
        time.sleep(0.2)
    with LOCK:
        PROMPTS[rid].update(expected=exp, outcome=(got or {}).get("outcome"), finalize_s=time.perf_counter() - t0)
    if got is None:
        return
    STATS[{"done": "done", "failed": "failed", "cancelled": "cancelled"}.get(got["outcome"], "failed")] += 1
    if baseline:
        C.req("POST", "/api/close", {"key": key}, op="close")
        return
    if got.get("has_report") and random.random() < 0.7:
        # confirmação com cliques duplos concorrentes (outra janela)
        res = []
        ths = [threading.Thread(target=lambda: res.append(C.req("POST", "/api/obrain/prompts/runs/report/forward", {"run_id": rid}, op="report_forward")[1])) for _ in range(3)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        fw = sum(1 for x in res if x.get("forwarded"))
        qd = sum(1 for x in res if x.get("queued"))
        with LOCK:
            PROMPTS[rid].update(fw=fw, qd=qd)
        if fw or qd:
            STATS["forwarded"] += 1
            STATS["queued"] += 1 if qd else 0
            if not A.legacy:
                # a análise termina (ok ou falha por limite de uso simulado); falhou → reanálise com cliques concorrentes
                for _ in range(120):
                    st2, l2 = C.req("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(project) + "&code=" + code, op="runs_list")
                    rr = [x for x in l2.get("runs", []) if x["id"] == rid]
                    rs = rr[0]["report_state"] if rr else ""
                    if rs in ("analyzed", "analysis_failed", "analysis_cancelled", "analysis_uncertain", "dismissed"):
                        break
                    time.sleep(0.5)
                if rs == "analyzed":
                    STATS["analyzed"] += 1
                if rs.startswith("analysis_"):
                    STATS["analysis_failed_seen"] += 1
                    time.sleep(random.uniform(0, 20))      # espera a janela de "limite" passar (às vezes ainda falha de novo: legítimo)
                    out = retry_all(rid)
                    ok1 = sum(1 for x in out if x.get("forwarded"))
                    STATS["retries"] += 1
                    if ok1 > 1:
                        STATS["retry_dups"] += 1
                        with LOCK:
                            PROMPTS.setdefault("_errors", []).append(f"reanálise duplicada em {rid}: {ok1} enviadas")
    elif got.get("has_report"):
        C.req("POST", "/api/obrain/prompts/runs/report/dismiss", {"run_id": rid}, op="report_dismiss")
        STATS["dismissed"] += 1
    C.req("GET", "/api/obrain/prompts/runs/report?run_id=" + rid, op="report_get")
    C.req("POST", "/api/close", {"key": key}, op="close")


def agent(i):
    random.seed(1000 + i)
    while time.time() < stop:
        try:
            one_run(i, random.choice(PROJ), A.baseline)
        except Exception as e:  # noqa: BLE001
            with LOCK:
                PROMPTS.setdefault("_errors", []).append(f"agente {i}: {type(e).__name__}")
        STATS["nav"] += 1
        C.req("GET", "/api/obrain/config", op="config")
        time.sleep(random.uniform(0.2, 2.0) + (random.uniform(0.5, 1.5) * A.think if A.think else 0))


ths = [threading.Thread(target=sampler, daemon=True)]
if not A.baseline:
    ths.append(threading.Thread(target=limit_toggler, daemon=True))
    ths += [threading.Thread(target=reader, args=(i,), daemon=True) for i in range(A.readers)]
ths += [threading.Thread(target=agent, args=(i,), daemon=True) for i in range(A.agents)]
ths += [threading.Thread(target=sse_window, args=(i,), daemon=True) for i in range(2)]
if A.preseed:
    t_seed = time.time()
    body_seed = "Corpo sintético de prompt antigo. " * 40
    def _seed(pj, rng_):
        for i in rng_:
            C.req("POST", "/api/obrain/prompts", {"project": pj, "objective": f"prompt antigo {i}", "body": body_seed + str(i), "code": f"P{5000 + i}"}, op="seed_prompt")
    sts = [threading.Thread(target=_seed, args=(pj, range(k, A.preseed, 4))) for pj in PROJ for k in range(4)]
    [t.start() for t in sts]
    [t.join() for t in sts]
    print(f"[seed] {A.preseed} prompts x {len(PROJ)} projetos em {time.time() - t_seed:.0f}s", flush=True)
    C.lat.pop("seed_prompt", None)
    C.errs.pop("seed_prompt", None)
stop = time.time() + A.minutes * 60
t_start = time.time()
[t.start() for t in ths]
while time.time() < stop:
    time.sleep(30)
    print(f"[{int((time.time() - t_start) / 60)} min] runs={STATS['runs']} done={STATS['done']} fail={STATS['failed']} canc={STATS['cancelled']} fwd={STATS['forwarded']} "
          f"rss={samples[-1]['rss']:.0f}MB thr={samples[-1]['threads']}" if samples else "...", flush=True)
for t in ths:
    t.join(timeout=120)
time.sleep(5)

# ───────── invariantes ─────────
inv = {}
sent = [json.loads(l) for l in open(os.path.join(DATA, "sent.jsonl"), encoding="utf-8")] if os.path.exists(os.path.join(DATA, "sent.jsonl")) else []
inv["envios_por_execucao_duplicados"] = len(sent) - len({s["key"] for s in sent})
st, cfg = C.req("GET", "/api/obrain/config", op="config")
stuck, wrong, state_counts = 0, [], {}
for pj in PROJ:
    st, lst = C.req("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(pj), op="runs_list")
    for r in lst.get("runs", []):
        rs = r.get("report_state", "n/a"); state_counts[rs] = state_counts.get(rs, 0) + 1
        if r["id"] in PROMPTS and not r.get("outcome"):
            stuck += 1
        meta = PROMPTS.get(r["id"])
        if meta and meta.get("expected") and r.get("outcome") != meta["expected"]:
            wrong.append((meta["expected"], r.get("outcome")))
inv["execucoes_presas_sem_desfecho"] = stuck
inv["desfecho_diferente_do_esperado"] = len(wrong)
inv["falhas_marcadas_como_sucesso"] = sum(1 for e, o in wrong if e in ("failed", "cancelled") and o == "done")
# mensagens ao Brain por relatório
dup_msgs, cross = 0, 0
for pj in PROJ:
    st, cv = C.req("GET", "/api/obrain/conversation?project=" + urllib.parse.quote(pj), op="conv")
    cid = (cv.get("conversation") or {}).get("id")
    if not cid:
        continue
    st, ms = C.req("GET", f"/api/obrain/messages?conv_id={cid}&limit=2000", op="messages")
    seen = {}
    for m in ms.get("messages", []):
        if m["role"] == "user" and "RELATÓRIO DE EXECUÇÃO" in m["content"]:
            import re
            ref = re.search(r"execução (run_[0-9a-f]{16})", m["content"])
            if ref:
                seen[ref.group(1)] = seen.get(ref.group(1), 0) + 1
                if PROMPTS.get(ref.group(1), {}).get("project") not in (None, pj):
                    cross += 1
    dup_msgs += sum(v - 1 for v in seen.values() if v > 1)
inv["relatorios_duplicados_no_brain"] = dup_msgs
inv["relatorios_no_brain_errado"] = cross
inv["erros_internos_do_agente"] = len(PROMPTS.get("_errors", []))
inv["erros_do_agente_detalhe"] = PROMPTS.get("_errors", [])[:5]
inv["duplo_clique_criou_segunda_tentativa"] = sum(1 for e in PROMPTS.get("_errors", []) if "duplo clique" in e)
inv["eventos_sse_duplicados"] = STATS["sse_dups"]
inv["reanalises_duplicadas"] = STATS["retry_dups"]
# tentativas x mensagens ao Brain: nenhuma execução tem mais mensagens de relatório do que tentativas iniciadas, e nenhuma "análise nº N" repetida
over, dup_nth, stuck_fw = 0, 0, 0
if not A.legacy:
    for pj in PROJ:
        st, lst = C.req("GET", "/api/obrain/prompts/runs?project=" + urllib.parse.quote(pj), op="runs_list")
        stuck_fw += sum(1 for r in lst.get("runs", []) if r.get("report_state") in ("forwarding", "queued") )
        st, cv = C.req("GET", "/api/obrain/conversation?project=" + urllib.parse.quote(pj), op="conv")
        cid = (cv.get("conversation") or {}).get("id")
        st, ms = C.req("GET", f"/api/obrain/messages?conv_id={cid}&limit=5000", op="messages")
        import re as _re
        per = {}
        for m in ms.get("messages", []):
            if m["role"] == "user" and "RELATÓRIO DE EXECUÇÃO" in m["content"]:
                ref = _re.search(r"execução (run_[0-9a-f]{16})", m["content"])
                nth = _re.search(r"análise nº (\d+)", m["content"])
                if ref:
                    per.setdefault(ref.group(1), []).append(int(nth.group(1)) if nth else 1)
        att = {r["id"]: r.get("analysis_attempts", 0) for r in lst.get("runs", [])}
        for rid_, lst_n in per.items():
            if len(lst_n) > max(1, att.get(rid_, 0)):
                over += 1
            if len(set(lst_n)) != len(lst_n):
                dup_nth += 1
inv["execucoes_com_mais_mensagens_que_tentativas"] = over
inv["analise_n_repetida"] = dup_nth
inv["relatorios_presos_em_forwarding_ou_fila"] = stuck_fw
rss = [s["rss"] for s in samples]
out = dict(minutes=A.minutes, baseline=A.baseline, agents=A.agents, stats=STATS, report_states=state_counts, invariantes=inv,
           latencia_s={k: dict(n=len(v), p50=round(pct(v, .5), 4), p95=round(pct(v, .95), 4), max=round(max(v), 4)) for k, v in sorted(C.lat.items())},
           erros_http={k: v for k, v in C.errs.items()},
           finalize_s=dict(p50=round(pct([p["finalize_s"] for p in PROMPTS.values() if isinstance(p, dict) and "finalize_s" in p], .5), 3),
                           p95=round(pct([p["finalize_s"] for p in PROMPTS.values() if isinstance(p, dict) and "finalize_s" in p], .95), 3),
                           max=round(max([p["finalize_s"] for p in PROMPTS.values() if isinstance(p, dict) and "finalize_s" in p] or [0]), 3)),
           rss_mb=dict(inicio=round(rss[0], 1) if rss else 0, p50=round(statistics.median(rss), 1) if rss else 0, max=round(max(rss), 1) if rss else 0, fim=round(rss[-1], 1) if rss else 0),
           threads=dict(max=max([s["threads"] for s in samples] or [0]), fim=(samples[-1]["threads"] if samples else 0)),
           processos_filhos_max=max([s["children"] for s in samples] or [0]),
           loop_lag=[{k: v for k, v in (lag_samples[-1] if lag_samples else {}).items() if isinstance(v, (int, float))}],
           loop_stalls=(lag_samples[-1].get("stalls") if lag_samples else None))
json.dump(out, open(os.path.join(A.out, "resultado.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
try:
    srv.terminate()
    srv.wait(15)
except Exception:
    srv.kill()
bad = inv["reanalises_duplicadas"] or inv["execucoes_com_mais_mensagens_que_tentativas"] or inv["analise_n_repetida"] or inv["envios_por_execucao_duplicados"] or stuck or inv["falhas_marcadas_como_sucesso"] or dup_msgs or cross or inv["erros_internos_do_agente"]
sys.exit(1 if bad else 0)
