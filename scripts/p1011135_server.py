"""P10.1.13.5 - servidor de teste (HTTPS privado/microfone): igual ao do P10.1.13, mais Tailscale FALSO (somente leitura): dados descartáveis, porta própria, SEM Claude e SEM motor de voz real.

  python scripts/p101113_server.py --port 8871 --data C:\\tmp\\p1011135data
O motor de voz é FALSO (texto fixo, atraso configurável por <data>/voice_delay, falha se existir <data>/voice_fail).
"""
import argparse
import json
import os
import sys
import tempfile
import time

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8871)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
data = a.data or tempfile.mkdtemp(prefix="p1011135data_")
os.makedirs(data, exist_ok=True)
for _k in ("GROQ_API_KEY", "OPENAI_API_KEY"):      # garantia: nenhum áudio, nem sintético, sai desta máquina
    os.environ.pop(_k, None)
os.environ["CLAUDE_WEB_DATA_DIR"] = data
os.environ["CLAUDE_WEB_TOKEN"] = os.environ.get("CLAUDE_WEB_TOKEN") or "p101token"
os.environ["CLAUDE_WEB_PORT"] = str(a.port)
os.environ.setdefault("CLAUDE_WEB_HIDE_TOKEN", "")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]

import claude_web as cw  # noqa: E402
from cw.obrain import engine as eng  # noqa: E402
from cw.obrain import voice as V  # noqa: E402

cw.ROOTS_PROMPTED = True

# Tailscale FALSO: nenhum comando real; o modo vem de <data>/serve_mode (ready | needs | funnel | certs | off). Só leituras.
PROXY_PORT = int(os.environ.get("P1011135_PROXY_PORT", "8872"))
DNSN = "orbita-test.example"


def _fake_run(argv, timeout):
    mode = (open(os.path.join(data, "serve_mode")).read().strip() if os.path.exists(os.path.join(data, "serve_mode")) else "ready")
    open(os.path.join(data, "ts_calls.log"), "a").write(" ".join(argv[1:]) + "\n")
    if argv[1] == "status":
        return 0, json.dumps({"BackendState": "Running" if mode != "off" else "Stopped", "Self": {"DNSName": DNSN + "."},
                              "CertDomains": [] if mode == "certs" else [DNSN]}), ""
    if argv[1:3] == ["serve", "status"]:
        if mode in ("ready", "funnel"):
            d = {"TCP": {str(PROXY_PORT): {"HTTPS": True}}, "Web": {f"{DNSN}:{PROXY_PORT}": {"Handlers": {"/": {"Proxy": f"http://127.0.0.1:{a.port}"}}}}}
            if mode == "funnel":
                d["AllowFunnel"] = {f"{DNSN}:{PROXY_PORT}": True}
            return 0, json.dumps(d), ""
        return 0, json.dumps({"TCP": {"443": {"HTTPS": True}}, "Web": {f"{DNSN}:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8080"}}}}}), ""
    return 1, "", "comando não permitido no teste"


cw._ts.locate = lambda *a, **k: ("tailscale-fake", "test")
cw._ts._real_run = _fake_run
cw._HTTPS_TTL = 0.0
cw.is_server_instance = lambda: False


class Mock(eng.Engine):
    id, label = "claude", "Claude (MOCK de teste)"
    calls = []

    def available(self):
        return True, ""

    async def complete(self, system, prompt, *, timeout=120):
        Mock.calls.append(prompt)
        return eng.EngineResult(True, model="mock", text="Entendido.")


class FakeVoice(V.FakeEngine):
    def run(self, samples, wav_path, language):
        self.calls += 1
        try:
            d = float(open(os.path.join(data, "voice_delay")).read() or 0)
        except (OSError, ValueError):
            d = 1.0
        time.sleep(d)
        if os.path.exists(os.path.join(data, "voice_fail")):
            raise RuntimeError("falha simulada")
        return "é... hum, então abre o P10.1.13 em C:\\dev\\app_x e roda o ERP"


V.LocalWhisperEngine = lambda: FakeVoice()
reg = eng.Registry()
reg.register(Mock())
cw._OB_ENGINES = reg
cw._OB_SVC = None

for name in ("Charlote", "MAIA"):
    d = os.path.join(data, "projetos", name)
    os.makedirs(d, exist_ok=True)
    key = f"{d}::s1"
    cw.S.paths[key] = d
    cw.S.labels[cw.norm(d)] = name
    cw.S.busy[key] = False
    cw.emit(key, {"type": "user", "text": f"Resuma {name}."})
    cw.emit(key, {"type": "assistant", "text": f"Resumo simulado de {name}."})
json.dump({"token": cw.TOKEN, "data": data, "port": a.port}, open(os.path.join(data, "ready.json"), "w"))
cw._main_guarded()
