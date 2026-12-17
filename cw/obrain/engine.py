"""Interface de adaptação de motores de IA do Brain.

O histórico mora no SQLite do Órbita e é independente do id de sessão do provedor: cada chamada é um
`complete(system, prompt)` sem estado. Nada aqui contorna limites de assinatura nem usa API paga: motores só
existem se o usuário os habilitou (config) e se o runner injetado os suporta.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EngineResult:
    ok: bool
    text: str = ""
    code: str = ""            # categoria do erro (timeout, usage_limit, auth, unavailable, ...)
    message: str = ""
    retryable: bool = False
    model: str = ""
    meta: dict = field(default_factory=dict)


class Engine:
    id = "base"
    label = "Motor"
    streaming = False

    def available(self) -> tuple[bool, str]:
        return True, ""

    async def complete(self, system: str, prompt: str, *, timeout: int = 120) -> EngineResult:   # pragma: no cover
        raise NotImplementedError


class RunnerEngine(Engine):
    """Adapta um runner assíncrono `runner(provider, system, prompt, timeout) -> EngineResult` (injetado por claude_web)."""

    def __init__(self, engine_id, label, provider, runner, availability=None):
        self.id, self.label, self.provider, self._runner = engine_id, label, provider, runner
        self._avail = availability

    def available(self):
        return self._avail() if self._avail else (True, "")

    async def complete(self, system, prompt, *, timeout=120):
        ok, why = self.available()
        if not ok:
            return EngineResult(False, code="unavailable", message=why or "Motor indisponível.", retryable=True)
        try:
            return await self._runner(self.provider, system, prompt, timeout)
        except Exception as e:      # o runner não deve levantar, mas a conversa nunca pode se perder
            return EngineResult(False, code="internal_error", message=type(e).__name__)


class Registry:
    def __init__(self):
        self._e: dict[str, Engine] = {}

    def register(self, e: Engine):
        self._e[e.id] = e

    def get(self, eid):
        return self._e.get(eid)

    def describe(self, allowed: list[str]) -> list[dict]:
        out = []
        for e in self._e.values():
            ok, why = e.available()
            out.append({"id": e.id, "label": e.label, "allowed": e.id in allowed, "available": ok, "reason": why})
        return out
