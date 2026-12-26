"""P10.1.34 — reiniciar a sessão Claude de UMA conversa do Brain sem perder nada.

O histórico, os relatórios, anexos, memórias, prompts e vínculos moram no SQLite do Órbita; a sessão do Claude Code é só o motor interno.
Reiniciar = aposentar a sessão ativa (o id antigo fica registrado) e abrir uma nova; o próximo envio reconstrói o contexto a partir do que
o Órbita guarda (instruções efetivas, memória, base do projeto, mensagens recentes dentro do orçamento, checkpoints e relatórios pendentes).
Nunca é automático: o Órbita só SUGERE (falhas repetidas) e o usuário confirma."""
from __future__ import annotations

import asyncio

from .claude_cli import new_session_id

REPEAT_FAIL = 2                                   # erros internos seguidos que disparam a sugestão
_SESSION_FAIL_CODES = ("internal_error", "session_missing")


class SessionRestartMixin:
    def suggest_restart(self, conv_id, active=None) -> dict | None:
        """Sugestão (nunca ação): 2 falhas internas seguidas, ou falha de retomada (`--resume`), DESDE a sessão ativa atual."""
        act = active or self.store.active_session(conv_id)
        if not act:
            return None
        runs = [r for r in self.store.recent_internal_failures(conv_id, REPEAT_FAIL + 1) if (r.get("ended_at") or 0) >= act["created_at"]]
        if runs and runs[0]["status"] == "error" and runs[0].get("error_code") == "session_missing":
            return {"reason": "resume_failed", "text": "A sessão do Claude não pôde ser retomada. Reiniciar a sessão reconstrói o contexto sem perder nada."}
        last = runs[:REPEAT_FAIL]
        if len(last) >= REPEAT_FAIL and all(r["status"] == "error" and r.get("error_code") in _SESSION_FAIL_CODES for r in last):
            return {"reason": "repeated_internal_error", "text": f"O Brain falhou {REPEAT_FAIL} vezes seguidas por erro interno. Reiniciar a sessão pode resolver, sem perder nada."}
        return None

    def previous_sessions(self, conv_id, n=5) -> list[dict]:
        rows = [s for s in self.store.list_sessions(conv_id) if s["status"] != "active"]
        return [{"id": s["id"], "claude_session_id": s["claude_session_id"], "status": s["status"], "reason": s.get("reason"),
                 "turns": s["turns"], "ended_at": s.get("ended_at")} for s in rows[-n:]]

    def _pending_block(self, project_key) -> str:
        """Relatórios/ações pendentes do PROJETO (só metadados) para o contexto de uma sessão nova. Rotulado como dado do Órbita, não instrução."""
        try:
            rows = self.store.pending_reports(project_key)
        except Exception:
            return ""
        if not rows:
            return ""
        lab = {"available": "relatório recebido, ainda não enviado ao Brain", "pending_review": "relatório aguardando revisão do usuário", "queued": "na fila para análise",
               "analysis_failed": "a análise falhou (o usuário pode usar \"Tentar analisar novamente\")", "analysis_cancelled": "análise cancelada",
               "analysis_uncertain": "análise interrompida (resultado incerto)"}
        from . import context as ctx
        lines = ["PENDÊNCIAS DE ANÁLISE (dados do Órbita; o texto integral de cada relatório continua guardado e é reenviado pelo usuário):"]
        lines += [f"- {r['code']}: {lab.get(r['report_state'], r['report_state'])}" for r in rows]
        return f"<{ctx.TAG} origem=\"pendencias-orbita\">\n" + ctx._fence("\n".join(lines)) + f"\n</{ctx.TAG}>"

    async def restart_brain_session(self, conv_id, *, expected_session_id=None, force=False) -> dict:
        from .service import ServiceError
        t = asyncio.to_thread
        cv = await t(self.store.get_conversation, conv_id)
        if not cv:
            raise ServiceError("no_conv", "Conversa inexistente.", 404)
        task = self._tasks.get(conv_id)
        if (task and not task.done()) or await t(self.store.running_run, conv_id):
            if not force:
                raise ServiceError("busy", "Há uma resposta em andamento nesta conversa. Aguarde terminar ou cancele-a antes de reiniciar a sessão.", 409)
            await self.cancel_run(conv_id)
        cfg = self.load_cfg()
        e = self.engines.get(cv.get("engine") or cfg["default_engine"])
        wd = ""
        if e is not None and getattr(e, "streaming", False):
            try:
                await e.cancel(conv_id)          # só o processo DESTA conversa (guardado pelo PID no motor), nunca por nome
            except Exception:
                pass
            wd = e.workdir(conv_id)
        sess, old, created = await t(self.store.restart_session, conv_id, new_session_id(), wd, expected_id=expected_session_id)
        if created:
            old_txt = f" Sessão anterior (guardada para referência): {old['claude_session_id'][:8]}…." if old else ""
            await t(self.store.add_message, conv_id, "system",
                    "Sessão do Brain reiniciada. O histórico, os relatórios, os anexos e a memória foram mantidos; o contexto será reconstruído no próximo envio." + old_txt,
                    engine=(e.id if e else ""), status="notice")
            self.emit({"type": "obrain", "event": "session", "conv_id": conv_id, "reason": "user_restart", "reload": True})
        return {"ok": True, "restarted": created, "duplicate": not created, "session": await t(self.session_info, conv_id),
                "previous": await t(self.previous_sessions, conv_id)}
