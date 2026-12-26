"""P10.1.34 — diagnóstico seguro de erros internos do Brain.

Um erro inesperado (ex.: `ValueError`) antes virava só "Erro interno (ValueError)" e NADA no log. Agora:
- o traceback completo (REDIGIDO) vai para o log local;
- o usuário vê mensagem em português com um código curto (ex.: BRN-ValueError-3FA2);
- "Copiar diagnóstico" entrega texto SEM segredos: tipo, etapa, quadros do código do Órbita (arquivo:linha função), código e hora.
  Nunca inclui o texto de conversas, relatórios, anexos, caminhos de usuário, e-mails nem tokens.
"""
from __future__ import annotations

import hashlib
import os
import re
import time
import traceback

_RULES = [
    (re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", re.I), r"<usuario>"),              # C:\Users\fulano
    (re.compile(r"/(?:home|Users)/[^/\s\"']+"), "<usuario>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "<email>"),
    (re.compile(r"\b(?:sk|pk|ghp|gho|xox[abp]|AKIA)[-_A-Za-z0-9]{12,}"), "<token>"),
    (re.compile(r"(?i)\b(bearer|token|authorization|api[_-]?key|senha|password|secret)\b\s*[:=]?\s*[^\s\"',;]{6,}"), r"\1=<redigido>"),
    (re.compile(r"\b[A-Za-z0-9+/_-]{32,}={0,2}"), "<seq-longa>"),
]
_QUOTED = re.compile(r"(['\"])(?:(?!\1).){1,}?\1", re.S)


def redact(text: str, limit: int = 4000) -> str:
    s = str(text or "")
    for rx, sub in _RULES:
        s = rx.sub(sub, s)
    return s[:limit]


def _safe_message(ex: BaseException) -> str:
    """Mensagem da exceção sem trechos entre aspas (podem carregar conteúdo de conversa) e sem segredos."""
    m = _QUOTED.sub("'…'", str(ex) or "")
    return redact(" ".join(m.split()), 160)


def _frames(tb) -> list[dict]:
    out = []
    for f in traceback.extract_tb(tb):
        name = f.filename.replace("\\", "/")
        mine = "/cw/" in name or name.endswith(("claude_web.py", "claude_web_db.py"))
        out.append({"file": ("cw/" + name.split("/cw/")[-1]) if "/cw/" in name else os.path.basename(name), "line": f.lineno, "func": f.name, "own": mine})
    return out


def diagnose_exception(ex: BaseException, *, stage: str = "turno", run_id: str = "") -> dict:
    fr = _frames(ex.__traceback__)
    own = [f for f in fr if f["own"]] or fr
    where = f"{own[-1]['file']}:{own[-1]['line']} {own[-1]['func']}" if own else "?"
    kind = type(ex).__name__
    code = f"BRN-{kind[:14]}-{hashlib.sha1((kind + where).encode()).hexdigest()[:4].upper()}"      # estável: mesmo defeito → mesmo código
    # a última linha do traceback padrão repete a mensagem da exceção (pode conter texto da conversa): trocada pela versão segura
    tb = redact("Traceback (most recent call last):\n" + "".join(traceback.format_tb(ex.__traceback__)) + f"{kind}: {_safe_message(ex)}\n", 8000)
    return {"code": code, "type": kind, "stage": stage, "where": where, "message": _safe_message(ex), "run_id": run_id,
            "frames": [f"{f['file']}:{f['line']} {f['func']}" for f in fr[-8:]], "traceback": tb, "at": time.strftime("%Y-%m-%d %H:%M:%S")}


def friendly_internal_error(diag: dict) -> str:
    return (f"O Brain não conseguiu concluir esta etapa por um erro interno do Órbita (código {diag['code']}). "
            "Nada foi perdido: mensagens, relatórios, anexos e memórias continuam guardados. "
            "Tente de novo; se repetir, use \"Reiniciar sessão do Brain\" (sem perder o histórico) ou \"Copiar diagnóstico\" para pedir ajuda.")


def diagnostic_text(diag: dict) -> str:
    """Texto para a área de transferência: curto, sem conteúdo de conversa."""
    lines = [f"Órbita Brain — diagnóstico {diag['code']}", f"Tipo: {diag['type']}", f"Etapa: {diag['stage']}", f"Onde: {diag['where']}",
             f"Detalhe: {diag['message'] or '—'}", f"Execução: {diag.get('run_id') or '—'}", f"Quando: {diag.get('at', '')}", "Pilha (código do Órbita):"]
    lines += [f"  {f}" for f in diag.get("frames", [])]
    lines.append("(Sem conteúdo de conversa, relatórios, anexos, caminhos pessoais ou segredos.)")
    return "\n".join(lines)
