"""P10.1.12 — ciclo de execução integrada: desfecho real da execução, relatório final e retorno ao Brain.

Reaproveita `prompt_runs` (P10.1.7), o `msg_id` do /api/send (= id da execução) e o rastreador de execuções do Órbita
(`RunTracker`/`msg_state`). Não cria executor novo: o Claude Code continua executando na aba técnica; o Brain continua só planejando.

Garantias:
* idempotente: eventos terminais duplicados/fora de ordem não mudam o resultado (`Store.finalize_prompt_run`);
* o relatório sai de metadados do executor (ResultMessage.result), não do "último trecho" do texto; se faltar, é marcado incompleto;
* o relatório é DADO NÃO CONFIÁVEL: segredos são mascarados (`access.redact`) e a mensagem ao Brain o cerca em bloco de código;
* confirmar envia UMA vez (comparação-e-troca atômica no SQLite); Brain ocupado → fila durável (`report_state='queued'`);
* nada aqui executa próximo prompt, aprova entrega ou chama o Brain sem o clique/preferência explícita do usuário.
"""
from __future__ import annotations

import asyncio
import hashlib
import time

from . import access as _access

REPORT_MAX = 60_000
MODES = ("manual", "review")
DEFAULT_PREF = {"mode": "manual", "auto_analyze": False}


def clean_report(text) -> tuple[str, bool]:
    """(texto sem segredos, houve máscara?). Preserva Markdown, caminhos, Unicode e quebras de linha."""
    if not isinstance(text, str):
        return "", False
    t = text.replace("\r\n", "\n")
    cut = len(t) > REPORT_MAX
    if cut:
        t = t[:REPORT_MAX]
    t, n = _access.redact(t)
    return t, bool(n)


def public_run(r: dict, *, full=False) -> dict:
    """Visão segura de uma execução. Textos grandes (prompt, relatório) só com full=True."""
    if not r:
        return r
    out = {k: v for k, v in r.items() if k not in ("text", "report_text", "report_edited")}
    rep = r.get("report_text") or ""
    ed = r.get("report_edited")
    out["has_report"] = bool(rep.strip())
    out["report_chars"] = len(ed if ed else rep)
    out["report_is_edited"] = bool(ed)
    out["report_complete"] = bool(r.get("report_complete"))
    out["auto_analyze"] = bool(r.get("auto_analyze"))
    if full:
        out["report_text"], out["report_edited"] = rep, ed
    return out


class ExecLoopMixin:
    """Mixin de BrainService."""
    _tab_reader = staticmethod(lambda key: "")
    _boot_ts = time.time()

    def set_tab_reader(self, fn):
        """fn(tab_key) -> último texto do assistente na aba (só para execuções antigas, anteriores ao P10.1.12)."""
        self._tab_reader = fn

    # ── preferência pessoal ────────────────────────────────────────────────
    def report_pref_get(self) -> dict:
        p = self.load_cfg().get("report_return") or {}
        return {"mode": p.get("mode") if p.get("mode") in MODES else "manual", "auto_analyze": bool(p.get("auto_analyze"))}

    def report_pref_set(self, mode, auto_analyze) -> dict:
        from .service import ServiceError
        if mode not in MODES:
            raise ServiceError("bad_mode", "Modo de retorno inválido (manual ou review).")
        aa = bool(auto_analyze) and mode == "review"

        def go(c):
            c["report_return"] = {"mode": mode, "auto_analyze": aa}
        self._mutate(go)
        return {"mode": mode, "auto_analyze": aa}

    # ── fim da execução ────────────────────────────────────────────────────
    def exec_finalize(self, run_id, *, outcome, report=None, source=None, complete=False, started_at=None, model=None, tool_count=0):
        """Chamado quando o executor termina (qualquer desfecho). Síncrono (SQLite). Devolve (run_público, mudou)."""
        rep, redacted = clean_report(report) if report else ("", False)
        run, changed = self.store.finalize_prompt_run(run_id, outcome=outcome, report=rep or None, source=source, complete=complete,
                                                      started_at=started_at, model=model, tool_count=tool_count)
        if run and changed:
            try:
                p = self.store.get_prompt(run["project_key"], run["code"])
                if p and p["status"] in ("draft", "ready"):
                    self.store.update_prompt(run["project_key"], run["code"], None, status="sent")
            except Exception:
                pass
            self._exec_emit(run)
        return (public_run(run) if run else None), changed

    async def exec_finalize_async(self, run_id, **kw):
        pub, changed = await asyncio.to_thread(lambda: self.exec_finalize(run_id, **kw))
        if pub and changed and pub.get("auto_analyze") and pub["outcome"] == "done" and pub["report_complete"] and pub["has_report"]:
            # análise automática: opção explícita do usuário (desligada por padrão); consome UMA interação do Brain
            try:
                await self.report_forward(run_id, source="auto")
            except Exception:
                pass
        return pub, changed

    def _exec_emit(self, run):
        try:
            self.emit({"type": "obrain", "event": "exec_update", "project": run["project_key"], "run": public_run(run)})
        except Exception:
            pass

    def reconcile_exec_runs(self):
        """Na subida: execução sem desfecho criada antes deste processo não tem mais dono → 'unknown' (nunca reexecutada).
        Envio de relatório preso em 'forwarding' é resolvido conferindo se o Brain chegou a registrar a mensagem."""
        n = 0
        if getattr(self, "_exec_reconciled", False):
            return 0
        self._exec_reconciled = True
        for r in self.store.orphan_runs(self._boot_ts):
            run, ch = self.store.finalize_prompt_run(r["id"], outcome="unknown")
            n += 1 if ch else 0
        for r in self.store.stale_forwarding(time.time() - 120):
            cv = r.get("conv_id")
            cmid = self._report_cmid(r, self._report_text_of(r))
            hit = cv and self.store.run_by_client_id(cv, cmid)
            if hit:
                self.store.report_cas(r["id"], ("forwarding",), "forwarded", forwarded_at=time.time(), forward_run_id=hit["id"])
            else:
                self.store.report_cas(r["id"], ("forwarding",), "pending_review" if r.get("return_mode") == "review" and r.get("report_complete") else "available")
        return n

    # ── relatório ──────────────────────────────────────────────────────────
    @staticmethod
    def _report_text_of(r):
        return (r.get("report_edited") or r.get("report_text") or "")

    @staticmethod
    def _report_cmid(r, text):
        return ("rep" + r["id"][-12:] + hashlib.sha256((text or "").encode("utf-8")).hexdigest()[:10])[:80]

    def exec_get(self, run_id, *, full=True):
        from .service import ServiceError
        r = self.store.get_prompt_run(run_id)
        if not r:
            raise ServiceError("not_found", "Execução inexistente.", 404)
        return r

    def report_view(self, run_id) -> dict:
        """Relatório completo para revisar/editar/copiar. Execução antiga (sem captura): usa a última resposta da aba, marcada incompleta."""
        r = self.exec_get(run_id)
        pub = public_run(r, full=True)
        pub["source"] = r.get("report_source")
        if not (r.get("report_text") or "").strip() and r.get("tab_key"):
            try:
                txt = self._tab_reader(r["tab_key"]) or ""
            except Exception:
                txt = ""
            txt, red = clean_report(txt)
            if txt.strip():
                pub.update(report_text=txt, has_report=True, report_chars=len(txt), report_complete=False, source="tab_last_assistant_text", fallback=True)
        pub["text_for_brain"] = self._report_text_of(r) or pub.get("report_text") or ""
        return pub

    def report_edit(self, run_id, text) -> dict:
        from .service import ServiceError
        r = self.exec_get(run_id)
        if not isinstance(text, str) or not text.strip() or len(text) > REPORT_MAX:
            raise ServiceError("bad_report", f"Relatório vazio ou acima de {REPORT_MAX:,} caracteres.".replace(",", "."))
        if r["report_state"] in ("forwarding", "forwarded", "analyzed"):
            raise ServiceError("already_forwarded", "O relatório já foi enviado ao Brain; a versão enviada não muda.", 409)
        txt, _ = clean_report(text)
        orig = r.get("report_text") or ""
        if not orig.strip():             # execução antiga: o texto do usuário vira o original preservado
            self.store.report_cas(run_id, (r["report_state"],), r["report_state"], report_text=txt, report_sha=hashlib.sha256(txt.encode()).hexdigest(),
                                  report_source="user_provided")
            ed = None
        else:
            ed = None if txt == orig else txt
        new = self.store.report_cas(run_id, ("none", "available", "pending_review", "queued", "dismissed"),
                                    "available" if r["report_state"] in ("none", "dismissed") else r["report_state"], report_edited=ed)
        if new is None:
            raise ServiceError("conflict", "O relatório mudou de estado; recarregue.", 409)
        self._exec_emit(new)
        return public_run(new)

    def report_dismiss(self, run_id) -> dict:
        from .service import ServiceError
        new = self.store.report_cas(run_id, ("available", "pending_review", "queued"), "dismissed")
        if new is None:
            r = self.exec_get(run_id)
            if r["report_state"] == "dismissed":
                return public_run(r)
            raise ServiceError("conflict", "Este relatório já foi enviado ou não está disponível.", 409)
        self._exec_emit(new)
        return public_run(new)

    async def report_forward(self, run_id, *, text=None, source="manual") -> dict:
        """Envia o relatório ao Brain UMA vez (confirmação). Repetição/clique duplo/outra janela → `duplicate`. Brain ocupado → fila durável."""
        from .service import ServiceError
        t = asyncio.to_thread
        r = await t(self.exec_get, run_id)
        if r["report_state"] in ("forwarding", "forwarded", "analyzed"):
            return {"duplicate": True, "run": public_run(r)}
        if text is not None:
            await t(self.report_edit, run_id, text)
            r = await t(self.exec_get, run_id)
        body = self._report_text_of(r)
        if not body.strip():                 # execução antiga sem captura: usa a última resposta da aba
            v = await t(self.report_view, run_id)
            body = v.get("report_text") or ""
        if not body.strip():
            raise ServiceError("no_report", "Não há relatório para enviar. Cole ou escreva o texto e envie.", 400)
        prev = r["report_state"]
        claimed = await t(self.store.report_cas, run_id, ("none", "available", "pending_review", "queued", "dismissed"), "forwarding")
        if claimed is None:                   # outra janela/chamada reivindicou primeiro
            return {"duplicate": True, "run": public_run(await t(self.exec_get, run_id))}
        cv = await t(self.store.get_or_create_conversation, r["project_key"], "Brain", self.load_cfg()["default_engine"])
        cmid = self._report_cmid(r, body)
        try:
            res = await self.start_run(cv["id"], self.exec_report_text(r, body), client_msg_id=cmid)
        except ServiceError as e:
            if e.code == "busy":
                q = await t(self.store.report_cas, run_id, ("forwarding",), "queued", queued_at=time.time())
                self._exec_emit(q)
                return {"queued": True, "run": public_run(q)}
            await t(self.store.report_cas, run_id, ("forwarding",), prev if prev != "forwarding" else "available")
            raise
        except Exception:
            await t(self.store.report_cas, run_id, ("forwarding",), prev if prev != "forwarding" else "available")
            raise
        brain_run = (res or {}).get("run") or {}
        done = await t(self.store.report_cas, run_id, ("forwarding",), "forwarded", forwarded_at=time.time(), report_sent_at=time.time(),
                       forward_run_id=brain_run.get("id"))
        self._exec_emit(done)
        return {"forwarded": True, "run": public_run(done), "conv_id": cv["id"], "source": source,
                **{k: v for k, v in (res or {}).items() if isinstance(v, (str, int, bool))}}

    async def after_brain_run(self, conv_id, brain_run_id, ok):
        """Gancho de fim de resposta do Brain: marca 'analisado' e libera o próximo relatório da fila (ordem de chegada)."""
        t = asyncio.to_thread
        try:
            if ok:
                r = await t(self.store.run_by_forward, brain_run_id)
                if r:
                    new = await t(self.store.report_cas, r["id"], ("forwarded",), "analyzed", analyzed_at=time.time())
                    if new:
                        self._exec_emit(new)
            q = await t(self.store.next_queued_report, conv_id)
            if q:
                await self.report_forward(q["id"], source="queue")
        except Exception:
            pass

    def exec_report_text(self, run, report: str) -> str:  # noqa: D401 — sobrescreve a versão do P10.1.7 (mesmo contrato + metadados)
        import re
        fence = "`" * (max([len(m) for m in re.findall(r"`{3,}", report)] or [2]) + 1)
        att = f" (tentativa {run['attempt']})" if run["attempt"] > 1 else ""
        done = {"done": "concluída pelo executor", "failed": "FALHOU", "cancelled": "CANCELADA", "unknown": "desfecho DESCONHECIDO"}.get(run.get("outcome") or "", "desfecho não registrado")
        comp = "completo (resposta final do agente)" if run.get("report_complete") else "INCOMPLETO/parcial"
        edited = " Editado pelo usuário antes do envio; o original foi preservado no Órbita." if run.get("report_edited") else ""
        return (self.REPORT_HEAD.format(code=run["code"], att=att)
                + f"Situação do processo: {done}. Relatório: {comp}.{edited} \"Concluída pelo executor\" não significa que a tarefa foi bem-sucedida: "
                  "confira escopo, testes, commit, push, bloqueios e homologação antes de concluir.\n"
                + f"Referência: execução {run['id']}, aba {run['tab_key'] or '-'}, sessão {run['claude_session_id'] or '-'}.\n\n"
                + f"{fence}text\n{report}\n{fence}")
