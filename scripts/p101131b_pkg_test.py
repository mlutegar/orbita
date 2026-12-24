"""P10.1.13.1b - teste HTTP do Orbita.exe EMPACOTADO (porta/dados isolados) com Whisper externo real.
  python scripts/p101131b_pkg_test.py --port 8851 --token pkgtesttoken1 --wav <16k mono wav> --python <python.exe> --out <pasta>
Dados sinteticos; nenhum envio a servico externo; nao toca a instalacao em uso."""
import argparse, json, os, sys, time, urllib.request, urllib.error, subprocess
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8851); ap.add_argument("--token", required=True)
ap.add_argument("--wav", required=True); ap.add_argument("--project", required=True); ap.add_argument("--python", required=True); ap.add_argument("--out", required=True)
A = ap.parse_args(); os.makedirs(A.out, exist_ok=True)
B = f"http://127.0.0.1:{A.port}"; H = {"Cookie": f"sid={A.token}"}
res = []

def call(method, path, body=None, ctype=None, timeout=180):
    import http.client
    h = dict(H)
    if ctype: h["Content-Type"] = ctype
    c = http.client.HTTPConnection("127.0.0.1", A.port, timeout=timeout)
    c.request(method, path, body=body, headers=h)
    r = c.getresponse(); raw = r.read().decode("utf-8", "replace")
    try: return r.status, json.loads(raw or "{}")
    except Exception: return r.status, {"raw": raw[:200]}

def check(n, c, extra=""):
    print(("OK   " if c else "FAIL ") + n, str(extra)[:300]); res.append({"check": n, "ok": bool(c), "detail": str(extra)[:600]})

NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
UID = "a2x" + str(int(time.time()))
wav = open(A.wav, "rb").read()
st, j = call("GET", "/api/ping"); check("servidor responde", st == 200, j)
# processo que escuta a porta
out = subprocess.run(["powershell", "-NoProfile", "-Command",
    f"$c=Get-NetTCPConnection -LocalPort {A.port} -State Listen|Select -First 1; (Get-CimInstance Win32_Process -Filter \"ProcessId=$($c.OwningProcess)\").ExecutablePath"],
    capture_output=True, text=True, **NOWIN).stdout.strip()
check("processo e o executavel empacotado (Orbita.exe), nao o servidor de dev", out.lower().endswith("orbita.exe") and "dist" in out.lower(), out)
st, j = call("GET", "/api/obrain/voice/status"); 
eng = {e["id"]: e for e in j.get("engines", [])}
check("sem Python configurado: motor local indisponivel com mensagem acionavel", st == 200 and not eng["local_whisper"]["available"] and "whisper_python" in eng["local_whisper"]["reason"], eng.get("local_whisper"))
import urllib.parse
st, cv = call("GET", "/api/obrain/conversation?project=" + urllib.parse.quote(A.project)); conv = (cv.get("conversation") or {}).get("id"); check("conversa global do Brain", bool(conv), (st, str(cv)[:200]))
st, j = call("POST", f"/api/obrain/voice/transcribe?conv={conv}&uid=a1", wav, "audio/wav")
check("ausencia do motor: erro claro 503, sem fallback pago", st == 503 and j.get("code") == "engine_unavailable" and "whisper" in j.get("error", "").lower() + str(j), (st, j))
st, j = call("POST", "/api/obrain/voice/config", json.dumps({"whisper_python": "relativo\\python.exe"}).encode(), "application/json")
check("caminho relativo recusado", st == 400, (st, j))
st, j = call("POST", "/api/obrain/voice/config", json.dumps({"whisper_python": "C:\\Windows\\System32\\cmd.exe"}).encode(), "application/json")
check("executavel que nao e python recusado", st == 400, (st, j))
st, j = call("POST", "/api/obrain/voice/config", json.dumps({"whisper_python": A.python}).encode(), "application/json")
check("Python explicito aceito", st == 200 and j.get("config", {}).get("whisper_python"), (st, j))
st, j = call("GET", "/api/obrain/voice/status"); eng = {e["id"]: e for e in j.get("engines", [])}
check("com Python configurado: motor local disponivel e atual", eng["local_whisper"]["available"] and j.get("current") == "local_whisper", eng.get("local_whisper"))
n0 = len(call("GET", f"/api/obrain/messages?conv={conv}")[1].get("messages", []))
t0 = time.time(); st, j = call("POST", f"/api/obrain/voice/transcribe?conv={conv}&uid={UID}", wav, "audio/wav"); dt = time.time() - t0
check(f"transcricao real no executavel (Whisper base, {dt:.1f}s)", st == 200 and j.get("ok") and len(j.get("text", "")) > 20 and j.get("engine") == "local_whisper" and j.get("external") is False, (st, j))
print("TEXTO:", j.get("text")); res.append({"texto": j.get("text"), "segundos": round(dt, 1), "duracao_audio": j.get("duration")})
check("termos tecnicos corretos (Brain/SQLite)", "Brain" in j.get("text", "") and "SQLite" in j.get("text", ""), j.get("text"))
n1 = len(call("GET", f"/api/obrain/messages?conv={conv}")[1].get("messages", []))
check("nenhuma mensagem enviada automaticamente", n0 == n1, (n0, n1))
st, j2 = call("POST", f"/api/obrain/voice/transcribe?conv={conv}&uid={UID}", wav, "audio/wav")
check("idempotencia pelo uid (mesmo resultado, sem rodar de novo)", st == 200 and j2.get("original") == j.get("original"))
st, j = call("POST", f"/api/obrain/voice/transcribe?conv={conv}&uid=a3", b"naoeumaudio" * 20, "audio/wav")
check("audio invalido recusado", st in (415, 400), (st, j))
tmp = os.path.join(os.environ.get("CLAUDE_WEB_DATA_DIR", ""), "orbita_brain", "voice_tmp")
left = os.listdir(tmp) if os.path.isdir(tmp) else None
check("sem audio temporario restante", left == [] , left)
# aba normal (mesmo servico de voz, escopo tab:<chave>)
st, o = call("POST", "/api/open", json.dumps({"path": A.project}).encode(), "application/json")
key = o.get("key") or (o.get("tab") or {}).get("key") if isinstance(o, dict) else None
check("aba normal aberta (sem enviar nada ao Claude)", st == 200 and bool(key), (st, str(o)[:200]))
if key:
    time.sleep(2)
    t0 = time.time(); st, j = call("POST", "/api/voice/transcribe?tab=" + urllib.parse.quote(key) + "&uid=t1x" + str(int(time.time())), wav, "audio/wav"); dt = time.time() - t0
    check(f"aba normal: transcricao real no executavel ({dt:.1f}s)", st == 200 and j.get("ok") and "Brain" in j.get("text", ""), (st, j))
    res.append({"aba_texto": j.get("text"), "aba_segundos": round(dt, 1)})
json.dump(res, open(os.path.join(A.out, "resultado-executavel-empacotado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
fails = [r for r in res if r.get("ok") is False]; print("FALHAS:", len(fails)); sys.exit(1 if fails else 0)
