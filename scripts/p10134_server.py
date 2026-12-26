"""P10.1.34 - servidor de teste: Órbita REAL + CLI do Claude FALSO no Brain (scripts/fake_claude.py). Dados descartáveis, porta própria (>=8770),
SEM Claude real e SEM API paga.   python scripts/p10134_server.py --port 8874 --data <pasta temporária>
Injeção de falha (só aqui): se existir <data>/force_valueerror, a montagem do contexto levanta ValueError (reproduz "Erro interno" no Brain)."""
import argparse
import json
import os
import sys
import tempfile

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8874)
ap.add_argument("--data", default="")
a, _ = ap.parse_known_args()
if a.port == 8765:
    raise SystemExit("a porta 8765 pertence ao Órbita instalado")
data = a.data or tempfile.mkdtemp(prefix="p10134data_")
os.makedirs(data, exist_ok=True)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY"):
    os.environ.pop(v, None)
os.environ.update(CLAUDE_WEB_DATA_DIR=data, CLAUDE_WEB_TOKEN="p10134token", CLAUDE_WEB_PORT=str(a.port), CLAUDE_WEB_HIDE_TOKEN="", PYTHONIOENCODING="utf-8",
                  FAKE_CLAUDE_HOME=os.path.join(data, "fakehome"),
                  ORBITA_BRAIN_CLAUDE_CMD=json.dumps([sys.executable, os.path.join(HERE, "scripts", "fake_claude.py")]))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], "--port", str(a.port), "--no-window"]
import claude_web as cw  # noqa: E402
from cw.obrain import context as ctx  # noqa: E402

cw.ROOTS_PROMPTED = True
FLAG = os.path.join(data, "force_valueerror")
_real_turn, _real_boot = ctx.assemble_turn, ctx.assemble_bootstrap


def _turn(*x, **k):
    if os.path.exists(FLAG):
        raise ValueError("falha injetada pelo teste (conteudo 'PRIVADO' token=sk-ABCDEF1234567890SEGREDO)")
    return _real_turn(*x, **k)


def _boot(*x, **k):
    if os.path.exists(FLAG):
        raise ValueError("falha injetada pelo teste (conteudo 'PRIVADO' token=sk-ABCDEF1234567890SEGREDO)")
    return _real_boot(*x, **k)


ctx.assemble_turn, ctx.assemble_bootstrap = _turn, _boot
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
