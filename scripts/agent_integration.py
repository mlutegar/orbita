# -*- coding: utf-8 -*-
"""Brain-P1b: administra integrações do gateway de agentes (cw/agent_gateway.py).

Uso (no servidor, dentro do container ou com CLAUDE_WEB_DATA_DIR apontando para o volume de dados):
  python scripts/agent_integration.py create  <id> --name "IAZAN ERP" --models claude-sonnet-5-5 --tools tools.json
  python scripts/agent_integration.py set-tools <id> tools.json
  python scripts/agent_integration.py list
  python scripts/agent_integration.py disable|enable <id>
  python scripts/agent_integration.py rotate-key <id>

A chave (orb_agt_...) é mostrada UMA vez, na criação/rotação; o cadastro guarda só o hash.
tools.json = lista de {"name","description","input_schema","write"?}  (o catálogo do consumidor).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from cw import agent_gateway as AG  # noqa: E402


def _data_dir():
    d = os.environ.get("CLAUDE_WEB_DATA_DIR", "").strip()
    if not d:
        sys.exit("defina CLAUDE_WEB_DATA_DIR (ex.: /app/data no container)")
    return d


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create"); c.add_argument("id"); c.add_argument("--name", default="")
    c.add_argument("--models", nargs="+", required=True); c.add_argument("--tools", required=True)
    c.add_argument("--limits", default="{}")
    st = sub.add_parser("set-tools"); st.add_argument("id"); st.add_argument("tools")
    sub.add_parser("list")
    for n in ("enable", "disable", "rotate-key"):
        sub.add_parser(n).add_argument("id")
    a = ap.parse_args(argv)
    reg = AG.Registry(os.path.join(_data_dir(), "agent_integrations.json"))
    if a.cmd == "create":
        with open(a.tools, encoding="utf-8") as f:
            it, key = reg.create(a.id, a.name, a.models, json.load(f), json.loads(a.limits))
        print(f"integração {it['id']} criada. CHAVE (guarde agora, não será mostrada de novo):\n{key}")
    elif a.cmd == "set-tools":
        with open(a.tools, encoding="utf-8") as f:
            reg.set_tools(a.id, json.load(f))
        print("catálogo atualizado")
    elif a.cmd == "list":
        for iid, it in reg.all().items():
            print(iid, "ativa" if it["active"] else "INATIVA", it["models"], sorted(it["tools"]))
    elif a.cmd in ("enable", "disable"):
        reg.set_active(a.id, a.cmd == "enable"); print("ok")
    elif a.cmd == "rotate-key":
        print("nova chave (a anterior deixou de valer):\n" + reg.rotate_key(a.id))


if __name__ == "__main__":
    main()
