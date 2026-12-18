"""P10.1.7 - micro-benchmark sequencial ANTES/DEPOIS (mesma máquina, sem concorrência): latência por operação.
  python scripts/p1017_bench.py --port 18820 --label antes  --out antes.json   (servidor p1011_server do P10.1.6)
  python scripts/p1017_bench.py --port 18821 --label depois --out depois.json  (servidor p1017_server)
"""
import argparse
import http.client
import json
import statistics
import time
import urllib.parse

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, required=True)
ap.add_argument("--label", default="")
ap.add_argument("--out", required=True)
ap.add_argument("--n", type=int, default=120)
A = ap.parse_args()
TOK = "p1011token"


def call(method, path, body=None, raw=None, timeout=60):
    t0 = time.perf_counter()
    c = http.client.HTTPConnection("127.0.0.1", A.port, timeout=timeout)
    c.request(method, f"{path}{'&' if '?' in path else '?'}t={TOK}", raw if raw is not None else (json.dumps(body) if body is not None else None),
              {"Content-Type": "application/json"} if raw is None else {})
    r = c.getresponse()
    d = r.read()
    c.close()
    try:
        j = json.loads(d)
    except Exception:  # noqa: BLE001
        j = {}
    return time.perf_counter() - t0, r.status, j


def stat(v):
    v = sorted(v)
    return {"n": len(v), "p50_ms": round(statistics.median(v) * 1000, 1), "p95_ms": round(v[min(len(v) - 1, int(len(v) * .95))] * 1000, 1), "max_ms": round(v[-1] * 1000, 1)}


cfg = call("GET", "/api/obrain/config")[2]
projs = [p["path"] for p in cfg["projects"]]
q = lambda p: urllib.parse.quote(p, safe="")  # noqa: E731
res = {"label": A.label, "projects_listed": len(projs)}
cv = {p: call("GET", "/api/obrain/conversation?project=" + q(p))[2]["conversation"]["id"] for p in projs[:3]}
res["config_list_projects"] = stat([call("GET", "/api/obrain/config")[0] for _ in range(A.n)])
res["open_brain_conversation"] = stat([call("GET", "/api/obrain/conversation?project=" + q(projs[i % 3]))[0] for i in range(A.n)])
res["switch_project_messages"] = stat([call("GET", "/api/obrain/messages?conv=%s&limit=50" % cv[projs[i % 3]])[0] for i in range(A.n)])
turn = []
for i in range(12):                                    # turno completo com o CLI falso (envio → fim)
    t0 = time.perf_counter()
    c = cv[projs[i % 3]]
    _, st, r = call("POST", "/api/obrain/send", {"conv_id": c, "text": "bench %d" % i, "client_msg_id": "bench%d-%s" % (i, int(time.time() * 1000))})
    while True:
        if not call("GET", "/api/obrain/run?conv=" + c)[2].get("run"):
            break
        time.sleep(0.05)
    turn.append(time.perf_counter() - t0)
res["send_turn_fake_cli"] = stat(turn)
up = []
for i in range(30):
    t0 = time.perf_counter()
    call("POST", "/api/obrain/attachments/upload?conv=%s&name=b%d.txt" % (cv[projs[0]], i), raw=("linha %d\n" % i).encode() * 40000, timeout=60)
    up.append(time.perf_counter() - t0)
res["upload_480kb"] = stat(up)
if "prompts/exec" in json.dumps(call("GET", "/api/obrain/instr/template")[2]) or call("GET", "/api/obrain/instr/template")[1] == 200:
    ex = []
    for i in range(10):
        p = call("POST", "/api/obrain/prompts", {"project": projs[0], "objective": "bench %d" % i, "body": "corpo " * 500})[2]
        if not p.get("ok"):
            break
        t0 = time.perf_counter()
        e = call("POST", "/api/obrain/prompts/exec", {"project": projs[0], "code": p["prompt"]["code"]})[2]
        o = call("POST", "/api/open", {"path": e["path"], "label": p["prompt"]["code"], "request_id": e["run"]["id"]})[2]
        for _ in range(40):
            ok = call("POST", "/api/obrain/prompts/exec/opened", {"run_id": e["run"]["id"], "tab_key": o["key"]})[2]
            if ok.get("ok"):
                break
            time.sleep(0.1)
        call("POST", "/api/send", {"key": o["key"], "text": e["run"]["text"], "msg_id": e["run"]["id"]})
        call("POST", "/api/obrain/prompts/exec/sent", {"run_id": e["run"]["id"], "msg_id": e["run"]["id"]})
        ex.append(time.perf_counter() - t0)
    res["exec_prompt_flow_prepare_to_sent"] = stat(ex) if ex else None
json.dump(res, open(A.out, "w"), indent=2)
print(json.dumps(res, indent=2))
