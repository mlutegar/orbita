"""P10.1.12.1 - invólucro do CLI do Brain para a homologação real controlada.
Passa TUDO ao Claude Code REAL (mesma assinatura, sem API paga), exceto quando um arquivo-sinal existe em $P101121_FLAGS:
  limit -> simula "limite de uso atingido" (NÃO chama o motor);  net -> simula queda de transporte (NÃO chama o motor).
Cada chamada real é registrada em $P101121_FLAGS/calls.jsonl (contagem de interações reais)."""
import json
import os
import subprocess
import sys
import time

flags = os.environ.get("P101121_FLAGS", "")
real = os.environ.get("P101121_REAL_CLAUDE", "claude")


def log(kind):
    if flags:
        with open(os.path.join(flags, "calls.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "kind": kind, "argc": len(sys.argv) - 1}) + "\n")


if flags and os.path.exists(os.path.join(flags, "limit")):
    log("simulated_limit")
    sys.stderr.write("Claude AI usage limit reached|1799999999\n")
    sys.exit(1)
if flags and os.path.exists(os.path.join(flags, "net")):
    log("simulated_transport")
    sys.stderr.write("API Error: Unable to connect to API (ECONNRESET)\n")
    sys.exit(1)
log("real")
# creationflags=0: o filho herda o console do invólucro (CREATE_NO_WINDOW aqui travou o CLI real sem console); o invólucro já nasce oculto pelo motor
sys.exit(subprocess.call([real, *sys.argv[1:]], creationflags=0))
