"""Identificadores de prompt por projeto: P0, P1, P1.1, P1.2, P2 ..."""
from __future__ import annotations

import re

CODE_RE = re.compile(r"^P(\d{1,4})((?:\.\d{1,4}){0,3})$")


def parse(code: str):
    """'P1.2' -> (1, 2); None se inválido."""
    m = CODE_RE.match(str(code or "").strip())
    if not m:
        return None
    return (int(m.group(1)),) + tuple(int(x) for x in m.group(2).split(".") if x)


def fmt(t) -> str:
    return "P" + ".".join(str(x) for x in t)


def next_code(existing, parent: str | None = None) -> str:
    """Próximo código livre. Sem `parent`: próximo de nível 0 (P0 se vazio). Com `parent`='P1': P1.<n+1>."""
    tuples = [t for t in (parse(c) for c in existing) if t]
    if parent:
        pt = parse(parent)
        if pt is None:
            raise ValueError("código pai inválido")
        if len(pt) >= 4:
            raise ValueError("profundidade máxima atingida")
        kids = [t[len(pt)] for t in tuples if len(t) == len(pt) + 1 and t[:len(pt)] == pt]
        return fmt(pt + ((max(kids) + 1) if kids else 1,))
    tops = [t[0] for t in tuples]
    return fmt(((max(tops) + 1) if tops else 0,))


def sort_key(code: str):
    return parse(code) or (10 ** 9,)
