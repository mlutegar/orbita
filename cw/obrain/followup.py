"""P10.1.20 (complemento) — instruções de continuidade para abas técnicas EXISTENTES.

O Brain pode gerar um bloco ```orbita-continuacao``` (linha `Prompt: P3`, opcional `Execução: run_...`, depois `---` e o texto). O Órbita mostra um
cartão com o texto e o destino; o usuário decide: "Enviar para aba", "Editar e enviar" ou "Copiar".

Garantias:
* o destino é identificado pelo ID REAL (projeto + execução/prompt + aba + sessão Claude), nunca pela numeração exibida;
* a mensagem vai para a sessão EXISTENTE (mesmo `tab_key`/sessão): nenhuma aba nova, o prompt original NÃO é reexecutado;
* aba fechada → o cliente pode reabri-la na MESMA sessão (`/api/closed/reopen`); aba executando → informa e deixa o usuário decidir
  (o Órbita enfileira na própria aba, nunca interrompe a execução);
* cada continuação é um registro de `prompt_runs` (kind='followup', parent_run_id): reaproveita estados reais (preparada/aberta/enviada, desfecho,
  relatório) e o retorno ao Brain do P10.1.12; a central de prompts (P10.1.24) lê os mesmos registros;
* idempotente: o mesmo texto para o mesmo destino/origem ainda vivo devolve o mesmo registro (sem envio duplicado);
* NADA aqui envia sozinho: o envio só ocorre pelo clique do usuário, no cliente (/api/send com msg_id = id do registro).
"""
from __future__ import annotations

import re

from .store import GLOBAL_KEY

FOLLOWUP_MAX = 100_000
RUN_ID_RE = re.compile(r"^run_[0-9a-f]{16}$")
FENCE_RE = re.compile(r"```orbita-continuacao[ \t]*\n(.*?)```", re.S)
_HEAD_RE = re.compile(r"^\s*(prompt|execu[cç][aã]o|run)\s*:\s*(.+?)\s*$", re.I)


def parse_block(block: str) -> dict:
    """Interpreta o corpo de um bloco orbita-continuacao → {code, run_id, text}. Cabeçalho (até a linha `---`) e texto preservado byte a byte."""
    code = run_id = None
    lines = (block or "").replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip() == "---":
            i += 1
            break
        m = _HEAD_RE.match(ln)
        if not m:
            break
        if m.group(1).lower() == "prompt":
            code = m.group(2).strip().upper()
        else:
            run_id = m.group(2).strip()
        i += 1
    return {"code": code, "run_id": run_id if run_id and RUN_ID_RE.match(run_id) else None, "text": "\n".join(lines[i:]).strip("\n")}


class FollowupMixin:
    """Mixin de BrainService."""

    def followup_target(self, key, code=None, run_id=None, tab_state=lambda k: {"state": "missing"}) -> dict:
        """Resolve o destino pelo ID real. `run_id` (se vier) prevalece e tem de pertencer ao projeto; senão usa a última execução do prompt `code`."""
        from .service import ServiceError
        if key == GLOBAL_KEY:
            raise ServiceError("global_no_exec", "O Brain global não tem abas técnicas.", 400)
        run = None
        if run_id:
            run = self.store.get_prompt_run(run_id)
            if not run or run["project_key"] != key or run["kind"] != "exec":
                raise ServiceError("target_not_found", "A execução de destino não existe neste projeto.", 404)
            if code and run["code"] != str(code).upper():
                raise ServiceError("target_mismatch", "O prompt informado não corresponde à execução de destino.", 409)
        else:
            if not code:
                raise ServiceError("target_missing", "A instrução não indica o prompt de destino.", 400)
            run = self.store.latest_exec_run(key, str(code).upper())
        if not run or not run.get("tab_key"):
            raise ServiceError("no_target", f"O prompt {code or ''} ainda não foi executado numa aba técnica: não há sessão para continuar.", 404)
        ts = tab_state(run["tab_key"]) or {"state": "missing"}
        return {"run_id": run["id"], "code": run["code"], "attempt": run["attempt"], "project_key": run["project_key"], "tab_key": run["tab_key"],
                "claude_session_id": run.get("claude_session_id"), "run_state": run["state"], "run_outcome": run.get("outcome"),
                "tab": {"state": ts.get("state", "missing"), "busy": bool(ts.get("busy"))}}

    def followup_lookup(self, key, *, code=None, run_id=None, source_msg=None, tab_state=lambda k: {"state": "missing"}) -> dict:
        """Destino + continuação já registrada para este cartão (origem = mensagem do Brain + bloco), se houver. Somente leitura: não cria nada."""
        from .exec_loop import public_run
        tgt = self.followup_target(key, code, run_id, tab_state)
        f = self.store.find_followup(tgt["run_id"], source_msg)
        return {"target": tgt, "followup": public_run(f) if f else None}

    def followup_prepare(self, key, text, *, code=None, run_id=None, source_msg=None, tab_state=lambda k: {"state": "missing"}) -> dict:
        """Registra a continuação (estado `prepared`). NÃO envia nada."""
        from .service import ServiceError, _wrap
        if not isinstance(text, str) or not text.strip():
            raise ServiceError("empty", "Instrução vazia.")
        if len(text) > FOLLOWUP_MAX:
            raise ServiceError("too_big", f"Instrução acima de {FOLLOWUP_MAX:,} caracteres.".replace(",", "."))
        tgt = self.followup_target(key, code, run_id, tab_state)
        e = self.project_entry(key)
        cv = self.store.get_or_create_conversation(key, f"{(e or {}).get('name') or 'Projeto'} Brain", self.load_cfg()["default_engine"])
        pref = self.report_pref_get()
        # A resposta do agente VOLTA ao Brain por conta própria: no mínimo como resultado "aguardando confirmação" na conversa (modo review, mesmo que a
        # preferência geral seja manual); a análise automática (que consome uma interação do Brain) segue só a preferência explícita do usuário.
        mode = "review"
        aa = bool(pref["auto_analyze"])
        run = _wrap(self.store.create_followup, tgt["run_id"], text=text, source_msg=source_msg, conv_id=cv["id"], return_mode=mode, auto_analyze=aa)
        from .exec_loop import public_run
        return {"run": {**public_run(run), "text": run["text"], "existing": run.get("existing", False)}, "target": tgt, "pref": pref}

    def followup_opened(self, run, tab_key, tab):
        """Confirma que a aba/sessão encontrada é EXATAMENTE o destino gravado (aba + sessão Claude + pasta). Qualquer divergência → nada é enviado."""
        from .service import ServiceError, _wrap
        if not tab:
            raise ServiceError("tab_not_ready", "A aba ainda está sendo preparada; aguarde.", 409)
        if run["tab_key"] != tab_key:
            raise ServiceError("wrong_tab", "Esta continuação pertence a outra aba; nada foi enviado.", 409)
        if self.norm(tab.get("path") or "") != self.norm(run["cwd"]):
            raise ServiceError("wrong_project", "A aba não pertence ao projeto deste prompt; nada foi enviado.", 409)
        sid, cur = run.get("claude_session_id"), tab.get("claude_session_id")
        if sid and cur and sid != cur:
            raise ServiceError("session_mismatch", "A aba aberta não é mais a mesma sessão do Claude Code deste prompt; nada foi enviado. Use \"Copiar\".", 409)
        if run["state"] == "prepared":
            run = _wrap(self.store.update_prompt_run, run["id"], state="opened", claude_session_id=sid or cur)
            self._exec_emit(run)
        return run
