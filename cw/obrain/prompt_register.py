"""P10.1.15.1 — registro de prompts na base: `<código>.prompt.md` (texto integral) + 1 linha por prompt no PROMPTS.md do projeto.
Funções puras (sem IO): a gravação segura é feita por kb.write_doc (safe_join, escrita atômica, limite de tamanho)."""
from __future__ import annotations

import os

from . import prompt_ids

SUFFIX = ".prompt.md"
HEADER = ("| Código | Objetivo | Status | Commit | Pendência |", "|---|---|---|---|---|")


def code_from_name(name: str) -> str | None:
    """'P3.prompt.md' ou 'P3.md' (legado) -> 'P3'; None se não for prompt."""
    base = os.path.basename(name)
    for suf in (SUFFIX, ".md"):
        if base.endswith(suf):
            code = base[:-len(suf)]
            return code if prompt_ids.parse(code) else None
    return None


def _cell(v, n=160) -> str:
    return " ".join(str(v or "").replace("|", "/").split())[:n] or "—"


def row(p: dict) -> str:
    commit = (p.get("commits") or "").strip().splitlines()[:1]
    return f"| {p['code']} | {_cell(p.get('title') or p.get('objective'))} | {_cell(p.get('status'), 30)} | {_cell(commit[0] if commit else '', 60)} | {_cell(p.get('pending'))} |"


def upsert_row(text: str, p: dict) -> str:
    """Troca a linha do código (se houver) ou acrescenta ao fim; preserva todo o resto do arquivo (conteúdo do usuário)."""
    lines = (text or "").splitlines()
    mine, key = row(p), f"| {p['code']} |"
    for i, ln in enumerate(lines):
        if ln.startswith(key):
            lines[i] = mine
            return "\n".join(lines) + "\n"
    if not any(ln.strip() == HEADER[0] for ln in lines):
        lines += ([""] if lines and lines[-1].strip() else []) + list(HEADER)
    lines.append(mine)
    return "\n".join(lines) + "\n"
