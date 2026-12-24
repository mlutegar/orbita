"""CLI de Claude FALSO, só para testes do Órbita Brain (P10.1.1): imita as flags e o stream-json do Claude Code.

Sessões em $FAKE_CLAUDE_HOME/sessions/<id>.jsonl. `--resume` de sessão inexistente falha como o CLI real.
Comandos no texto do usuário: [[LIMIT]] limite de uso · [[SLOW n]] n trechos lentos (0,15 s) · [[COMPACT]] compact_boundary ·
[[CRASH]] sai com erro depois de saída parcial · [[HANG]] trava sem responder. FAKE_CLAUDE_LEAK_TOOLS=1 anuncia a ferramenta Bash.
"""
import json
import os
import sys
import time

args = sys.argv[1:]


def opt(name):
    return args[args.index(name) + 1] if name in args else None


home = os.environ.get("FAKE_CLAUDE_HOME") or os.path.join(os.path.expanduser("~"), ".fake_claude")
os.makedirs(os.path.join(home, "sessions"), exist_ok=True)
resume, sid_new = opt("--resume"), opt("--session-id")
sid = resume or sid_new
sysfile = opt("--append-system-prompt-file")
prompt = sys.stdin.buffer.read().decode('utf-8', 'replace')
BLOCKS = []      # P10.1.6: entrada oficial --input-format stream-json (mensagem com blocos de imagem/documento em base64)
if opt("--input-format") == "stream-json":
    import base64
    import hashlib
    _m = json.loads(prompt.strip().splitlines()[0])
    _txt = []
    for _b in _m["message"]["content"]:
        if _b.get("type") == "text":
            _txt.append(_b["text"])
        elif _b.get("type") in ("image", "document"):
            _raw = base64.b64decode(_b["source"]["data"])
            BLOCKS.append({"type": _b["type"], "media_type": _b["source"]["media_type"], "bytes": len(_raw), "sha": hashlib.sha256(_raw).hexdigest()[:12]})
    prompt = "\n".join(_txt)
    with open(os.path.join(home, "blocks.jsonl"), "a", encoding="utf-8") as _f:
        _f.write(json.dumps({"sid": sid, "blocks": BLOCKS, "has_tools_flag": "--tools" in args}) + "\n")
CMD = (prompt.strip().splitlines() or [''])[-1]
if prompt.startswith('Gere um CHECKPOINT') and '\n\nConversa:\n' in prompt:
    CMD = ''      # checkpoint com historico anexado: comandos [[...]] das mensagens antigas nao sao comandos (artefato do fake)
path = os.path.join(home, "sessions", f"{sid}.jsonl")
if resume and not os.path.exists(path):
    sys.stderr.write(f"No conversation found with session ID: {resume}\n")
    sys.exit(1)
turns = []
if os.path.exists(path):
    turns = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]


MD_REPLY = ("## Plano\n\n**Planejar** e *revisar* com `codigo inline`.\n\n1. primeiro\n2. segundo\n\n- [x] feito\n- [ ] pendente\n\n"
            "> citacao\n\n---\n\n| coluna A | coluna B |\n|---|---|\n| a1 | b1 |\n\n```python\nprint('oi')\n```\n\n"
            "[seguro](https://example.com) e [perigoso](javascript:alert(1))\n\n<script>window.__xss=1</script><img src=x onerror=\"window.__xss=2\">\n\n![img](https://example.com/x.png)")


def out(o):
    sys.stdout.buffer.write((json.dumps(o, ensure_ascii=False) + "\n").encode('utf-8'))
    sys.stdout.flush()


out({"type": "system", "subtype": "init", "cwd": os.getcwd(), "session_id": sid, "tools": ["Bash"] if os.environ.get("FAKE_CLAUDE_LEAK_TOOLS") else [],
     "mcp_servers": [], "slash_commands": [], "model": "fake-claude-1", "permissionMode": "default"})
if "[[LIMIT]]" in CMD or os.path.exists(os.path.join(home, "force_limit")):   # P10.1.12.1: arquivo-chave liga/desliga o limite de uso entre tentativas
    sys.stderr.write("Claude AI usage limit reached|1799999999\n")
    sys.exit(1)
if "[[HANG]]" in CMD:
    time.sleep(600)
user = prompt.strip().splitlines()[-1] if prompt.strip() else ""
codename = next((t["user"].split("codinome é", 1)[1].split()[0].strip(".,") for t in turns if "codinome é" in t["user"]), None)
if codename is None and "codinome é" in prompt:
    codename = prompt.split("codinome é", 1)[1].split()[0].strip(".,")
if "codinome é" in user:
    codename = user.split("codinome é", 1)[1].split()[0].strip(".,")
reply = f"[fake] sessão {sid[:8]} turno {len(turns) + 1}. Você disse: {user[:80]}"
if "qual é meu codinome" in user.lower():
    reply += f" | codinome: {codename or 'desconhecido'}"
if "FATO-SINTETICO" in prompt:
    reply += " | usei o contexto recuperado"
if sysfile and os.path.exists(sysfile):
    reply += " | sistema ok"
    _sys = open(sysfile, encoding="utf-8").read()
    for _m in __import__("re").findall(r"MARCADOR-[A-Z0-9]+", _sys):      # P10.1.7: prova que as instruções editáveis chegaram ao motor
        reply += f" | instrucao: {_m}"
if BLOCKS:
    reply += " | blocos: " + ", ".join(f"{b['type']}:{b['media_type']}:{b['bytes']}:{b['sha']}" for b in BLOCKS)
if "[[COMPACT]]" in CMD:
    out({"type": "system", "subtype": "compact_boundary", "session_id": sid})
n = 3
if "[[SLOW" in CMD:
    n = int(CMD.split("[[SLOW", 1)[1].split("]]")[0].strip() or 20)
PROMPT_REPLY = ("Segue o prompt proposto:\n\n```orbita-prompt\nObjetivo: P98 — Auditoria dos robôs\n\nDiretório: <repo>\nBranch: p98-auditoria\n"
                "    Passo 1 (indentado): investigar o código existente " + "e registrar tudo com muito detalhe; " * 12 + "\n\n  - item A\n  - item B\n"
                "Linha final com uma sequência longa: " + "x" * 220 + "\n```\n\nRevise antes de executar.")
if "[[PROMPT]]" in CMD:  # P10.1.7: bloco orbita-prompt longo (renderização/execução)
    reply = PROMPT_REPLY
    n = 3
if "[[AUTO" in CMD:      # P10.1.10: memória + prompt automáticos; k pequeno => muitas repetições entre agentes (dedup/colisão)
    _k = int(CMD.split("[[AUTO", 1)[1].split("]]")[0].strip() or 0)
    reply = ("Registrado.\n\n```orbita-memory\n[{\"kind\":\"decision\",\"text\":\"Decisão sintética %d\"},{\"kind\":\"hypothesis\",\"text\":\"Hipótese sintética %d\"},"
             "{\"kind\":\"context\",\"text\":\"Contrato sintético %d no valor de R$ 100\"}]\n```\n\n```orbita-prompt\nObjetivo: Prompt sintético %d\nCorpo do prompt %d.\n```" % (_k, _k, _k, _k, _k))
    n = 3
if "[[CONSULTA" in CMD:  # P10.1.11: o modelo pede ao Órbita para ler arquivos (bloco orbita-consulta); o texto depois de "[[CONSULTA" é o JSON dos pedidos
    reply = "Vou conferir nos arquivos.\n\n```orbita-consulta\n" + CMD.split("[[CONSULTA", 1)[1].rsplit("]]", 1)[0].strip() + "\n```"
    n = 3
if "RESULTADO DAS CONSULTAS" in prompt:      # P10.1.11: devolução do Órbita; o fake ecoa os cabeçalhos para o teste conferir o que realmente chegou
    reply = "[fake] resultado das consultas recebido | " + " | ".join(__import__("re").findall(r"\[(?:READ|FIND|GREP|PROJECT|KB|LIST)\] [^\n]*", prompt))[:700]
    n = 3
if "[[CONT" in CMD:      # P10.1.20: bloco orbita-continuacao para uma aba que já executou o prompt (código depois de "[[CONT")
    _c = CMD.split("[[CONT", 1)[1].split("]]")[0].strip() or "P0"
    reply = "Segue a continuidade:\n\n```orbita-continuacao\nPrompt: " + _c + "\n---\nConfirme o resultado e liste as pendências reais.\n```\n\nRevise antes de enviar."
    n = 3
if "[[MD]]" in CMD:      # resposta fixa em Markdown (renderizacao/XSS nos E2E)
    reply = MD_REPLY
    n = 3
words = (reply + " " + " ".join(f"p{i}" for i in range(max(0, n - 3)))).split(" ") if ("[[MD]]" not in CMD and "[[PROMPT]]" not in CMD and "[[AUTO" not in CMD and "[[CONSULTA" not in CMD and "[[CONT" not in CMD and "RESULTADO DAS CONSULTAS" not in prompt) else reply.split(" ")
step = 0.15 if ("[[SLOW" in CMD or os.path.exists(os.path.join(home, "force_slow"))) else 0.01
sofar = ""
for i, w in enumerate(words):
    chunk = (" " if i else "") + w
    sofar += chunk
    out({"type": "stream_event", "event": {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": chunk}}, "session_id": sid})
    time.sleep(step)
    if "[[CRASH]]" in CMD and i == 2:
        sys.stderr.write("boom\n")
        sys.exit(2)
out({"type": "assistant", "message": {"content": [{"type": "text", "text": sofar}]}})
turns.append({"user": user})
with open(path, "w", encoding="utf-8") as f:
    for t in turns:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")
out({"type": "result", "subtype": "success", "is_error": False, "result": sofar, "session_id": sid,
     "usage": {"input_tokens": 10, "cache_read_input_tokens": 100 * len(turns), "cache_creation_input_tokens": 5, "output_tokens": len(words)}})
