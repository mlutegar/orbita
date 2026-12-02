# -*- coding: utf-8 -*-
"""P46 - avaliação das frases reais do Telegram (mesmos cenários do test_p46.py).

  python scripts/p46_eval.py --mode mock            agente + modelo simulado (rápido, sem rede)
  python scripts/p46_eval.py --mode before          fluxo antigo (P42: 1 ferramenta por mensagem, sem memória) com o Claude real (haiku)
  python scripts/p46_eval.py --mode after-local     agente novo com o Claude Code local real (claude -p, sonnet)
  python scripts/p46_eval.py --mode after-gateway   agente novo com o gateway real (precisa de ORBITA_GATEWAY_TOKEN)
Backend e Telegram são sempre simulados; só o modelo muda. Imprime uma linha por frase e o total.
"""
import argparse
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import test_p46 as T   # noqa: E402
from cw import orbita_gateway as og   # noqa: E402
from cw import telegram_agent as ag   # noqa: E402
from cw import telegram_bot as tg   # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="mock", choices=["mock", "before", "after-local", "after-gateway"])
    a = ap.parse_args()
    dirs = []

    def tmp():
        d = tempfile.mkdtemp(prefix="p46-eval-")
        dirs.append(d)
        return d
    claude = os.environ.get("CLAUDE_EXE") or shutil.which("claude")
    interp = tg.ClaudeInterpreter(lambda: claude)
    if a.mode == "mock":
        res = T.run_eval(T.MockModel, tmp)
    elif a.mode == "before":
        res = T.run_eval(T.MockModel, tmp, with_agent=False, interpreter=interp)
    elif a.mode == "after-local":
        cfg = {"provider": "local", "url": "", "token": "", "model": ""}
        res = T.run_eval(lambda: ag.AgentLLM(lambda: cfg, interp.raw), tmp)
    else:
        tok = os.environ.get("ORBITA_GATEWAY_TOKEN", "")
        if not tok:
            sys.exit("sem ORBITA_GATEWAY_TOKEN")
        c = og.resolve_config({})
        cfg = {"provider": "gateway", **c}
        res = T.run_eval(lambda: ag.AgentLLM(lambda: cfg, interp.raw), tmp)
    for r in res:
        print(f"{r['n']:>2} {'OK ' if r['ok'] else 'ERR'} [{r['scenario']}] {r['phrase']!r} -> {r['reply'][:110]!r}".replace("\n", " | "))
    ok = sum(r["ok"] for r in res)
    core = res[:T.CORE]
    print(f"\nmodo={a.mode}: {ok}/{len(res)} corretas; primeiras {T.CORE} frases: {sum(r['ok'] for r in core)}/{len(core)}")
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
