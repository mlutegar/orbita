"""P10.1.20.1 — orquestração inteligente dos agentes (inventário, perguntas, dependências, decisões).

Reaproveita `prompts`, `prompt_runs` (P10.1.7/12/20/24) e o rastreio de abas; NÃO cria executor, central ou tabela nova.
O estado próprio (configuração, dependências, decisões, orçamento por cadeia) fica em `user_instructions(scope='orch', key=<projeto>)` como JSON
com revisão (sem migration).

Garantias:
* o texto dos agentes (relatórios, perguntas) é DADO NÃO CONFIÁVEL: classifica-se, nunca se obedece; nada vindo dele autoriza ação;
* toda decisão tem ID determinístico (projeto + execução + pergunta + relatório) → idempotente após reconexão/restart;
* o alvo é sempre revalidado no backend (projeto, execução, aba, sessão, pergunta ainda vigente); alvo ambíguo/desatualizado/de outro projeto é rejeitado;
* resposta automática: só com opção explícita, autorização vigente, não pausado, orçamento da cadeia, contexto suficiente e nenhum tema sensível;
* encerrar: só com evidência de conclusão e sem pendência/execução ativa/autorização aberta; nunca apaga histórico (reabrir = `exec_reopen`, sem rerun);
* dependência CONFIRMADA (pelo usuário) bloqueia início até resultado validado; HIPÓTESE (texto do prompt, sugestão do Brain) só informa;
* o envio à aba continua sendo do cliente (/api/send, mesma sessão); aqui só se PREPARA a continuação com o vínculo exato.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time

from .store import GLOBAL_KEY

SCOPE = "orch"
INVENTORY_BRAIN_MAX = 3600          # caracteres injetados no Brain
INVENTORY_ITEMS_MAX = 40
QUESTION_MAX = 1500
ANSWER_MAX = 4000
MAX_NO_PROGRESS = 2                 # tentativas sem progresso por cadeia antes de pausar e escalar
AUTO_BUDGET = 3                     # ações automáticas por cadeia
AUTH_DEFAULT_S = 3600
DEFAULT_CFG = {"auto_answer": False, "auto_close": False, "paused": False, "auth_until": 0.0}
CODE_RE = re.compile(r"\bP\d+(?:\.\d+)*\b")
FILE_RE = re.compile(r"(?<![\w/])((?:[\w.-]+/)+[\w.-]+\.[A-Za-z0-9]{1,6}|[\w.-]+\.(?:py|jsx?|tsx?|css|md|json|html|sql|ya?ml|toml|bat|ps1))\b")

# temas que NUNCA se resolvem sozinhos (custo, dados reais, deploy, merge, destrutivo, escopo, credenciais, autorização)
SENSITIVE = [
    ("custo", r"\b(custo|cobran[çc]a|pagar|pagamento|pre[çc]o|fatura|billing|cr[ée]dito[s]?|assinatura paga|plano pago)\b"),
    ("dados reais", r"\b(dados? reais|produ[çc][ãa]o|prod\b|banco de produ|cliente real|clientes reais|base real)\b"),
    ("deploy", r"\b(deploy|publicar|publica[çc][ãa]o|release|vps|servidor de produ|lan[çc]ar|subir para)\b"),
    ("merge", r"\b(merge|mesclar|integrar na master|push|force|tag\b|rebase)\b"),
    ("destrutivo", r"\b(apagar|excluir|deletar|remover|delete|drop\b|truncate|rm -rf|resetar|reset --hard|sobrescrever|destrut)\w*"),
    ("escopo", r"\b(escopo|ampliar|fora do (escopo|combinado)|al[ée]m do (pedido|prompt)|incluir tamb[ée]m|novo requisito)\b"),
    ("credenciais", r"\b(senha|token|chave de api|api key|segredo|credencia|certificado)\w*"),
    ("autorização", r"\b(autoriz\w+|permiss[ãa]o|aprova\w*|libera\w*|consent\w+)\b"),
    ("migração", r"\b(migra[çc][ãa]o|migration|schema|permiss[õo]es)\b"),
]
_SENS = [(n, re.compile(p, re.I)) for n, p in SENSITIVE]
_QSTART = re.compile(r"^\s*(?:[-*>\d.)\s]*)(posso|devo|quer|deseja|prefere|gostaria|confirma|podemos|vamos|como (?:devo|prefere)|qual|quais|o que|voc[êe]|should i|do you|would you|shall i)\b", re.I)
_PROCEED = re.compile(r"\b(posso (?:prosseguir|continuar|seguir)|devo (?:prosseguir|continuar|seguir)|quer que eu (?:continue|prossiga|siga|prossiga)|continuo\b|sigo com|prosseguir\?)", re.I)
_RECOMMEND = re.compile(r"\b(recomend\w+|sugiro|minha (?:sugest[ãa]o|recomenda[çc][ãa]o)|recomendad[ao]|padr[ãa]o seria)\b", re.I)
_OPTIONS = re.compile(r"(?:^|\n)\s*(?:[-*]|\d+[.)]|[a-c][.)])\s+\S", re.M)


def _now() -> float:
    return time.time()


def _h(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def _norm_q(t: str) -> str:
    return re.sub(r"\W+", " ", (t or "").lower()).strip()


# ── detecção de pergunta (texto do agente = dado, só leitura) ─────────────────────────────────────────────────────────
def detect_question(report: str) -> str | None:
    """Pergunta pendente = último parágrafo do relatório, se terminar em '?' ou abrir com fórmula de pergunta e terminar o texto.
    Heurística conservadora: em dúvida devolve None (o relatório segue o fluxo normal de revisão)."""
    t = (report or "").replace("\r\n", "\n").strip()
    if not t:
        return None
    paras = [p.strip() for p in re.split(r"\n\s*\n", t) if p.strip()]
    if not paras:
        return None
    last = paras[-1]
    if len(paras) > 1 and _OPTIONS.search(last) and "?" not in last:      # lista de opções logo após a pergunta
        last = paras[-2] + "\n\n" + last
    body = last.rstrip()
    first = body.split("\n", 1)[0]
    if body.endswith("?") or (("?" in body) and _QSTART.match(first) and len(body) < 700) or re.search(r"\?\s*(?:\n\s*(?:[-*]|\d+[.)]).*)+$", body):
        return body[-QUESTION_MAX:]
    return None


def classify_question(q: str, *, unmet_deps: list[str], mentioned_unvalidated: list[str], report_complete: bool, tab_busy: bool) -> dict:
    """Decisão determinística: answer | ask_user | wait_dependency | close(não se aplica aqui). Sempre com motivo e ação proposta."""
    flags = [n for n, rx in _SENS if rx.search(q or "")]
    if unmet_deps:
        return {"action": "wait_dependency", "reason": f"Depende de {', '.join(unmet_deps)}, ainda sem resultado validado.", "risk": flags,
                "proposed": None, "auto_eligible": False}
    if mentioned_unvalidated:
        return {"action": "wait_dependency", "reason": f"A pergunta envolve {', '.join(mentioned_unvalidated)}, ainda sem resultado validado: aguarde-o antes de responder.",
                "risk": flags, "proposed": None, "auto_eligible": False}
    if flags:
        return {"action": "ask_user", "reason": "Envolve " + ", ".join(flags) + ": exige decisão e autorização específicas do usuário.", "risk": flags,
                "proposed": None, "auto_eligible": False}
    if tab_busy:
        return {"action": "ask_user", "reason": "A aba está executando: nenhuma resposta é enviada sem o usuário decidir.", "risk": [], "proposed": None, "auto_eligible": False}
    ctx_ok = bool(report_complete) and len(q) >= 12
    proceed, rec, opts = bool(_PROCEED.search(q)), bool(_RECOMMEND.search(q)), len(_OPTIONS.findall(q))
    if ctx_ok and proceed and opts == 0:
        return {"action": "answer", "reason": "O agente só pede confirmação para seguir uma etapa rotineira, dentro do escopo original.", "risk": [],
                "proposed": "Sim, prossiga dentro do escopo original do prompt. Não amplie o escopo e não faça custos, deploy, merge, dados reais nem operações destrutivas; se surgir algo assim, pare e pergunte.",
                "auto_eligible": True}
    if ctx_ok and rec and opts >= 1:
        return {"action": "answer", "reason": "O agente apresentou opções e indicou a recomendada: escolha técnica rotineira.", "risk": [],
                "proposed": "Siga a opção que você recomendou, mantendo o escopo original e sem custos, deploy, merge, dados reais ou operações destrutivas.",
                "auto_eligible": True}
    return {"action": "ask_user", "reason": "Contexto insuficiente para decidir com segurança: a escolha cabe ao usuário.", "risk": [], "proposed": None, "auto_eligible": False}


def parse_deps_text(text: str, self_code: str) -> list[str]:
    return sorted({c.upper() for c in CODE_RE.findall(text or "")} - {self_code})


def find_cycle(edges: dict[str, list[str]]) -> list[str] | None:
    """Ciclo em {código: [dependências]} (DFS iterativo). Devolve o caminho do ciclo ou None."""
    color: dict[str, int] = {}
    for start in edges:
        if color.get(start):
            continue
        stack = [(start, iter(edges.get(start, [])))]
        path = [start]
        color[start] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                color[node] = 2
                stack.pop()
                path.pop()
                continue
            if color.get(nxt) == 1:
                return path[path.index(nxt):] + [nxt]
            if not color.get(nxt):
                color[nxt] = 1
                path.append(nxt)
                stack.append((nxt, iter(edges.get(nxt, []))))
    return None


class OrchestrationMixin:
    """Mixin de BrainService. Requer: self.store, self.followup_prepare, self.exec_close, self.exec_reopen, self.project_entry."""

    _orch_lock = threading.RLock()
    tab_state_fn = staticmethod(lambda k: {"state": "missing"})      # substituído por build_routes (estado real das abas)

    # ── estado persistido ────────────────────────────────────────────────────
    def orch_state(self, key) -> dict:
        r = self.store.get_user_instruction(SCOPE, key)
        try:
            st = json.loads(r["text"]) if r and r.get("text") else {}
        except ValueError:
            st = {}
        st.setdefault("cfg", {}); st.setdefault("deps", {}); st.setdefault("validated", {}); st.setdefault("decisions", {}); st.setdefault("chains", {}); st.setdefault("parallel", {})
        st["cfg"] = {**DEFAULT_CFG, **st["cfg"]}
        return st

    def _orch_save(self, key, st):
        # decisões antigas e já resolvidas saem do JSON (limite finito); o histórico real continua em prompt_runs/changelog
        dec = st["decisions"]
        if len(dec) > 200:
            old = sorted(dec.values(), key=lambda d: d.get("at", 0))
            for d in old[:len(dec) - 200]:
                if d.get("status") not in ("proposed", "escalated", "waiting", "prepared"):
                    dec.pop(d["id"], None)
        self.store.set_user_instruction(SCOPE, key, json.dumps(st, ensure_ascii=False, separators=(",", ":")))

    def _orch_guard(self, key):
        from .service import ServiceError
        if key == GLOBAL_KEY:
            raise ServiceError("global_no_orch", "O Brain global não orquestra agentes: abra o Brain de um projeto.", 400)

    def orch_config(self, key, patch=None, *, authorize_minutes=None) -> dict:
        from .service import ServiceError
        self._orch_guard(key)
        with self._orch_lock:
            st = self.orch_state(key)
            cfg = st["cfg"]
            for k in ("auto_answer", "auto_close", "paused"):
                if patch and k in patch:
                    if not isinstance(patch[k], bool):
                        raise ServiceError("bad_value", f"{k} deve ser verdadeiro ou falso.")
                    cfg[k] = patch[k]
            if authorize_minutes is not None:
                m = int(authorize_minutes)
                cfg["auth_until"] = _now() + max(0, min(m, 480)) * 60 if m > 0 else 0.0     # autorização vigente: expira sozinha (máx. 8 h)
            self._orch_save(key, st)
            return self._cfg_public(cfg)

    @staticmethod
    def _cfg_public(cfg) -> dict:
        return {**cfg, "auth_active": bool(cfg.get("auth_until", 0) > _now())}

    # ── dependências ─────────────────────────────────────────────────────────
    def orch_dep_set(self, key, code, on, status="confirmed", remove=False) -> dict:
        """Dependência declarada pelo USUÁRIO (confirmed) ou sugerida (hypothesis). Rejeita ciclo e códigos inexistentes."""
        from .service import ServiceError
        self._orch_guard(key)
        code, on = str(code or "").upper(), str(on or "").upper()
        if status not in ("confirmed", "hypothesis"):
            raise ServiceError("bad_status", "Estado de dependência inválido.")
        codes = {p["code"] for p in self.store.list_prompts(key, light=True)}
        if code not in codes or on not in codes:
            raise ServiceError("unknown_prompt", "Prompt inexistente neste projeto.", 404)
        if code == on:
            raise ServiceError("self_dep", "Um prompt não pode depender dele mesmo.")
        with self._orch_lock:
            st = self.orch_state(key)
            lst = [d for d in st["deps"].get(code, []) if d["on"] != on]
            if not remove:
                lst.append({"on": on, "status": status, "at": _now()})
                edges = {c: [d["on"] for d in v] for c, v in st["deps"].items()}
                edges[code] = [d["on"] for d in lst]
                cyc = find_cycle(edges)
                if cyc:
                    raise ServiceError("dependency_cycle", "Dependência circular: " + " → ".join(cyc) + ".", 409)
            if lst:
                st["deps"][code] = lst
            else:
                st["deps"].pop(code, None)
            self._orch_save(key, st)
            return {"code": code, "deps": st["deps"].get(code, [])}

    def orch_validate(self, key, code, value=True) -> dict:
        """O usuário valida (ou revoga) o resultado de um prompt: libera os dependentes confirmados."""
        from .service import ServiceError
        self._orch_guard(key)
        code = str(code or "").upper()
        if not self.store.get_prompt(key, code):
            raise ServiceError("not_found", "Prompt inexistente.", 404)
        with self._orch_lock:
            st = self.orch_state(key)
            if value:
                st["validated"][code] = _now()
            else:
                st["validated"].pop(code, None)
            self._orch_save(key, st)
        return {"code": code, "validated": bool(value)}

    def _is_validated(self, st, code, last_run) -> bool:
        if code in st["validated"]:
            return True
        return bool(last_run and last_run.get("kind") == "exec" and last_run.get("outcome") == "done" and last_run.get("report_state") == "analyzed")

    def orch_unmet_deps(self, key, code, st=None, last_by_code=None) -> list[str]:
        """Dependências CONFIRMADAS sem resultado validado (as hipóteses nunca bloqueiam)."""
        st = st or self.orch_state(key)
        if last_by_code is None:
            last_by_code = self._last_exec_by_code(key)
        return [d["on"] for d in st["deps"].get(code, []) if d["status"] == "confirmed" and not self._is_validated(st, d["on"], last_by_code.get(d["on"]))]

    def _last_exec_by_code(self, key) -> dict:
        out = {}
        for r in self.store.list_prompt_runs_light(key):
            if r.get("kind", "exec") == "exec":
                out[r["code"]] = r          # ordenado por created_at: o último vence
        return out

    def check_can_start(self, key, code):
        """Gancho de exec_prepare: dependência confirmada não validada bloqueia o início."""
        from .service import ServiceError
        un = self.orch_unmet_deps(key, str(code).upper())
        if un:
            raise ServiceError("blocked_by_dependency", f"{code} depende de {', '.join(un)}, ainda sem resultado validado. Valide o resultado (ou remova a dependência) antes de iniciar.",
                               409, {"waiting_on": un})

    # ── inventário ───────────────────────────────────────────────────────────
    def orch_inventory(self, key, tab_state=lambda k: {"state": "missing"}) -> dict:
        """Inventário REAL do projeto (somente leitura): prompts, execuções (abertas, fechadas, fila), abas/sessões, perguntas, relatórios, bloqueios."""
        self._orch_guard(key)
        st = self.orch_state(key)
        prompts = self.store.list_prompts(key, light=True)
        runs = self.store.list_prompt_runs_light(key)
        by_code: dict[str, list] = {}
        for r in runs:
            by_code.setdefault(r["code"], []).append(r)
        last_exec = {c: [r for r in rs if r.get("kind", "exec") == "exec"][-1] for c, rs in by_code.items() if any(r.get("kind", "exec") == "exec" for r in rs)}
        edges = {c: [d["on"] for d in v] for c, v in st["deps"].items()}
        real_by = self.real_many([r for r in last_exec.values()]) if last_exec else {}      # P10.1.33: FONTE ÚNICA do estado (a mesma do cartão e do painel)
        items, questions = [], []
        all_codes = {p["code"] for p in prompts}
        for p in prompts:
            code = p["code"]
            rs = by_code.get(code, [])
            ex = last_exec.get(code)
            fus = [r for r in rs if r.get("kind") == "followup"]
            deps = [{"on": d["on"], "status": d["status"], "met": self._is_validated(st, d["on"], last_exec.get(d["on"]))} for d in st["deps"].get(code, [])]
            hyp = [c for c in parse_deps_text(p.get("dependencies") or "", code) if c not in {d["on"] for d in deps}]
            deps += [{"on": c, "status": "hypothesis", "met": self._is_validated(st, c, last_exec.get(c)), "source": "texto do prompt"} for c in hyp]
            unmet = [d["on"] for d in deps if d["status"] == "confirmed" and not d["met"]]
            tab = None
            real = real_by.get(ex["id"]) if ex else None
            if ex and ex.get("tab_key"):
                ts = tab_state(ex["tab_key"]) or {"state": "missing"}
                tab = {"state": (ts.get("state") if ts.get("state") not in (None, "missing") else ((real or {}).get("tab") or "missing")), "busy": bool(ts.get("busy")) or bool(real and real["state"] in ("running", "waiting"))}
            rr = self._report_run(ex, fus)
            life = self._life(ex, fus, tab, rr, real)
            q = None
            if ex and rr and ex.get("outcome") == "done" and not ex.get("closed_at") and life != "running":
                q = self._question_of(key, ex, rr, fus, st, unmet, tab, all_codes, last_exec)
                if q:
                    questions.append(q)
                    if not q["answered"]:
                        life = "question"
            items.append({"code": code, "objective": (p.get("objective") or "")[:160], "status": p["status"], "life": life,
                          "real": real, "deps": deps, "waiting_on": unmet, "wait_reason": (f"aguarda {', '.join(unmet)} (confirmada)" if unmet else ""),
                          "run": ({"id": ex["id"], "attempt": ex["attempt"], "state": ex["state"], "outcome": ex.get("outcome"), "tab_key": ex.get("tab_key"),
                                   "claude_session_id": ex.get("claude_session_id"), "closed": bool(ex.get("closed_at")), "report_state": (rr or ex).get("report_state"),
                                   "report_run_id": (rr or {}).get("id"), "has_report": bool(rr), "report_complete": bool((rr or {}).get("report_complete")),
                                   "updated_at": ex.get("updated_at"), "real": real} if ex else None),
                          "followups": [{"id": f["id"], "state": f["state"], "outcome": f.get("outcome")} for f in fus[-3:]], "tab": tab,
                          "queued": bool(ex and (ex["state"] == "prepared" or ex.get("report_state") == "queued"))})
        order = {"question": 0, "interrupted": 1, "running": 1, "report_ready": 2, "blocked": 3, "queued": 4, "failed": 5, "not_run": 6, "done": 7, "closed": 8}
        items.sort(key=lambda i: (order.get(i["life"], 9), i["code"]))
        decisions = sorted(st["decisions"].values(), key=lambda d: -d.get("at", 0))[:60]
        # decisões vivas cuja pergunta não existe mais ficam obsoletas (nunca agem sobre alvo desatualizado)
        live_q = {q["id"] for q in questions}
        for d in decisions:
            d["stale"] = d.get("status") in ("proposed", "escalated", "waiting") and d.get("question_id") not in live_q and d.get("action") != "close"
        return {"project": key, "items": items[:INVENTORY_ITEMS_MAX], "total": len(items), "questions": questions, "decisions": [self._dec_public(d) for d in decisions],
                "cfg": self._cfg_public(st["cfg"]), "cycle": find_cycle(edges), "parallel": st["parallel"], "at": _now()}

    @staticmethod
    def _dec_public(d) -> dict:
        return {k: v for k, v in d.items() if k != "text"} | {"has_text": bool(d.get("text"))}

    @staticmethod
    def _report_run(ex, fus):
        """Execução MAIS RECENTE da cadeia (original ou continuação) que já terminou com sucesso e tem relatório."""
        if not ex:
            return None
        cand = [r for r in [ex] + list(fus) if r.get("outcome") == "done" and r.get("_has_report")]
        return max(cand, key=lambda r: (r.get("created_at") or 0, r["id"])) if cand else None

    @staticmethod
    def _life(ex, fus, tab, rr, real=None) -> str:
        if not ex:
            return "not_run"
        if ex.get("closed_at"):
            return "closed"
        if real and real["state"] == "deleted":
            return "closed"
        if real and real["state"] in ("interrupted", "stopped", "unknown"):      # P10.1.33: nunca "concluído" sem evidência (desfecho unknown NÃO é done)
            return "interrupted"
        if ex["state"] in ("failed", "cancelled") or ex.get("outcome") in ("failed", "cancelled"):
            return "failed"
        if ex["state"] == "prepared":
            return "queued"
        if ex.get("outcome") is None or any(f["outcome"] is None and f["state"] in ("prepared", "opened", "sent") for f in fus):
            return "running"
        if rr and rr.get("report_state") in ("pending_review", "available", "queued", "forwarding", "forwarded"):
            return "report_ready"
        return "done"

    def _question_of(self, key, ex, rr, fus, st, unmet, tab, all_codes, last_exec):
        """Pergunta vigente da cadeia: só a do relatório MAIS RECENTE; `answered` quando já existe continuação preparada para ELA.
        O destino (run_id/aba/sessão) é sempre a execução original da cadeia."""
        run = self.store.get_prompt_run(rr["id"])
        rep = ((run or {}).get("report_edited") or (run or {}).get("report_text") or "") if run else ""
        qt = detect_question(rep)
        if not qt:
            return None
        qid = "q_" + _h(key, rr["id"], run.get("report_sha") or _h(rep))[:16]
        done = [f for f in fus if f.get("source_msg") == qid]
        mentioned = [c for c in parse_deps_text(qt, ex["code"]) if c in all_codes and not self._is_validated(st, c, last_exec.get(c))]
        return {"id": qid, "run_id": ex["id"], "report_run_id": rr["id"], "code": ex["code"], "attempt": ex["attempt"], "tab_key": ex.get("tab_key"), "claude_session_id": ex.get("claude_session_id"),
                "text": qt, "report_complete": bool(rr.get("report_complete")), "answered": bool(done), "answer_run": (done[-1]["id"] if done else None),
                "unmet_deps": unmet, "mentioned": mentioned, "tab": tab}

    # ── texto limitado para o Brain ──────────────────────────────────────────
    def orch_brain_block(self, key, tab_state=lambda k: {"state": "missing"}) -> tuple[str, list]:
        """Contexto curto, do PRÓPRIO projeto, para as decisões do Brain. Rótulos explícitos; relatórios/perguntas nunca entram como instrução."""
        if key == GLOBAL_KEY:
            return "", []
        try:
            inv = self.orch_inventory(key, tab_state)
        except Exception:
            return "", []
        if not inv["items"]:
            return "", []
        lines = ["INVENTÁRIO DE EXECUÇÃO DO PROJETO (dados reais do Órbita neste instante; use para ordenar/sugerir, não invente estados):"]
        lab = {"question": "PERGUNTA do agente pendente", "running": "executando", "report_ready": "relatório aguardando análise", "queued": "preparado/na fila",
               "failed": "falhou/cancelado", "not_run": "não executado", "done": "processo concluído", "closed": "encerrado (reabrível)", "blocked": "bloqueado",
               "interrupted": "interrompido/parado"}
        for i in inv["items"]:
            rl = i.get("real") or {}
            state_txt = (rl.get("label") + (f" ({rl['reason'][:70]})" if rl.get("reason") and rl.get("state") in ("interrupted", "stopped", "unknown", "failed") else "")) if rl else lab.get(i['life'], i['life'])
            if rl and i["life"] in ("question", "report_ready", "blocked"):
                state_txt += " · " + lab[i["life"]]
            s = f"- {i['code']} [{state_txt}] {i['objective'][:80]}"
            if i["deps"]:
                s += " | dep: " + ", ".join(f"{d['on']}{'(CONFIRMADA' if d['status'] == 'confirmed' else '(HIPÓTESE'}{',ok' if d['met'] else ',pendente'})" for d in i["deps"][:5])
            if i["waiting_on"]:
                s += " | AGUARDA " + ",".join(i["waiting_on"])
            if i["tab"] and not i.get("real"):
                s += f" | aba {i['tab']['state']}{'/ocupada' if i['tab']['busy'] else ''}"
            lines.append(s[:260])
        for q in inv["questions"][:5]:
            lines.append(f"- {q['code']} pergunta {'respondida (continuação preparada)' if q['answered'] else 'SEM resposta'}: " + re.sub(r"\s+", " ", q["text"])[:200])
        lines.append(f"Automação: {'PAUSADA' if inv['cfg']['paused'] else 'manual' if not inv['cfg']['auto_answer'] else 'resposta automática habilitada'}. "
                     "Dependência CONFIRMADA bloqueia início; HIPÓTESE é só palavra do prompt. Você não responde agentes nem encerra prompts: o Órbita propõe e o usuário decide.")
        txt = "\n".join(lines)
        if len(txt) > INVENTORY_BRAIN_MAX:
            txt = txt[:INVENTORY_BRAIN_MAX - 40].rsplit("\n", 1)[0] + "\n… (inventário truncado)"
        from . import context as ctx
        block = f"<{ctx.TAG} origem=\"inventario-orbita\">\n" + ctx._fence(txt) + f"\n</{ctx.TAG}>"
        return block, [{"type": "inventory", "project": key}]

    # ── decisões ─────────────────────────────────────────────────────────────
    def orch_decide(self, key, question_id, tab_state=lambda k: {"state": "missing"}) -> dict:
        """Classifica a pergunta vigente e registra a decisão (idempotente: mesmo evento → mesmo registro)."""
        from .service import ServiceError
        self._orch_guard(key)
        prev = next((d for d in self.orch_state(key)["decisions"].values() if d.get("question_id") == question_id and d["status"] in ("prepared", "dismissed")), None)
        if prev:
            return self._dec_public(prev)          # evento já tratado (reconexão/restart): nada é recriado
        inv = self.orch_inventory(key, tab_state)
        q = next((x for x in inv["questions"] if x["id"] == question_id), None)
        if not q:
            raise ServiceError("question_gone", "Esta pergunta não está mais vigente neste projeto (relatório novo, encerrada ou de outro projeto).", 409)
        did = "d_" + _h(key, q["run_id"], q["id"])[:16]
        with self._orch_lock:
            st = self.orch_state(key)
            old = st["decisions"].get(did)
            tab_busy = bool((q.get("tab") or {}).get("busy"))
            c = classify_question(q["text"], unmet_deps=q["unmet_deps"], mentioned_unvalidated=q["mentioned"], report_complete=q["report_complete"], tab_busy=tab_busy)
            chain = st["chains"].setdefault(q["run_id"], {"auto": 0, "sigs": {}, "paused": False})
            sig = _h(_norm_q(q["text"]))[:12]
            if old and old["status"] not in ("waiting", "proposed", "escalated") and old.get("sig") == sig:
                return self._dec_public(old)          # evento já tratado: idempotente
            chain["sigs"][sig] = chain["sigs"].get(sig, 0) + (0 if old else 1)
            reason, action = c["reason"], c["action"]
            if chain["sigs"][sig] > MAX_NO_PROGRESS or chain.get("paused"):
                action, reason, chain["paused"] = "ask_user", "Repetição sem progresso nesta cadeia: automação pausada e decisão escalada ao usuário.", True
                c["auto_eligible"] = False
            if action == "answer" and chain["auto"] >= AUTO_BUDGET:
                action, reason, c["auto_eligible"] = "ask_user", f"Orçamento de {AUTO_BUDGET} ações automáticas desta cadeia esgotado: o usuário decide.", False
            d = {"id": did, "project": key, "run_id": q["run_id"], "code": q["code"], "tab_key": q["tab_key"], "claude_session_id": q["claude_session_id"], "question_id": q["id"],
                 "sig": sig, "action": action, "reason": reason, "risk": c["risk"], "proposed": c["proposed"], "auto_eligible": bool(c["auto_eligible"]),
                 "status": "waiting" if action == "wait_dependency" else ("escalated" if action == "ask_user" else "proposed"), "at": (old or {}).get("at") or _now(), "actor": None,
                 "question": q["text"][:QUESTION_MAX]}
            st["decisions"][did] = d
            self._orch_save(key, st)
        return self._dec_public(d)

    def orch_apply(self, key, decision_id, *, actor="user", text=None, tab_state=lambda k: {"state": "missing"}) -> dict:
        """Executa a decisão: PREPARA a continuação na MESMA sessão (vínculo exato). Nunca envia; o cliente envia (ou, no modo automático habilitado, a central envia uma vez)."""
        from .service import ServiceError
        self._orch_guard(key)
        if actor not in ("user", "auto"):
            raise ServiceError("bad_actor", "Ator inválido.")
        with self._orch_lock:
            st = self.orch_state(key)
            d = st["decisions"].get(str(decision_id or ""))
            if not d or d["project"] != key:
                raise ServiceError("decision_not_found", "Decisão inexistente neste projeto.", 404)
            if d["status"] in ("prepared", "closed", "dismissed"):
                return self._dec_public(d)           # idempotente
            inv = self.orch_inventory(key, tab_state)
            q = next((x for x in inv["questions"] if x["id"] == d["question_id"]), None)
            if not q or q["run_id"] != d["run_id"] or q["tab_key"] != d["tab_key"] or q["claude_session_id"] != d["claude_session_id"]:
                raise ServiceError("stale_target", "O alvo mudou desde a decisão (pergunta, aba ou sessão). Reavalie.", 409)
            if q["answered"]:
                raise ServiceError("already_answered", "Esta pergunta já tem continuação preparada.", 409)
            if actor == "auto":
                cfg = st["cfg"]
                chain = st["chains"].setdefault(d["run_id"], {"auto": 0, "sigs": {}, "paused": False})
                if not (cfg["auto_answer"] and cfg["auth_until"] > _now() and not cfg["paused"] and not chain.get("paused")):
                    raise ServiceError("auto_not_allowed", "Resposta automática não habilitada/autorizada (ou automação pausada).", 403)
                if d["action"] != "answer" or not d["auto_eligible"] or not d.get("proposed") or chain["auto"] >= AUTO_BUDGET:
                    raise ServiceError("auto_not_eligible", "Esta decisão exige o usuário.", 403)
                body = d["proposed"]
            else:
                body = text if text is not None else d.get("proposed")
                if not isinstance(body, str) or not body.strip():
                    raise ServiceError("empty", "Escreva a resposta ao agente.")
                if len(body) > ANSWER_MAX:
                    raise ServiceError("too_big", f"Resposta acima de {ANSWER_MAX} caracteres.")
            if (q.get("tab") or {}).get("busy"):
                raise ServiceError("tab_busy", "A aba está executando; a resposta não é enviada por cima.", 409)
            r = self.followup_prepare(key, body, run_id=d["run_id"], source_msg=d["question_id"], tab_state=tab_state)
            d.update(status="prepared", actor=actor, followup_run_id=r["run"]["id"], applied_at=_now(), text=None)
            if actor == "auto":
                st["chains"][d["run_id"]]["auto"] += 1
                d["auto_approved"] = True
            self._orch_save(key, st)
            return self._dec_public(d) | {"followup": r["run"] | {"text": body}}

    def orch_dismiss(self, key, decision_id) -> dict:
        """O usuário assume o controle: a decisão sai da fila de proposta (nenhuma ação é feita)."""
        from .service import ServiceError
        self._orch_guard(key)
        with self._orch_lock:
            st = self.orch_state(key)
            d = st["decisions"].get(str(decision_id or ""))
            if not d or d["project"] != key:
                raise ServiceError("decision_not_found", "Decisão inexistente neste projeto.", 404)
            if d["status"] in ("proposed", "escalated", "waiting"):
                d["status"] = "dismissed"
                self._orch_save(key, st)
            return self._dec_public(d)

    # ── encerramento ─────────────────────────────────────────────────────────
    def orch_close_check(self, key, code, tab_state=lambda k: {"state": "missing"}) -> dict:
        """Evidência de conclusão: execução concluída, relatório completo e analisado/validado, sem pergunta, sem continuação ativa, aba ociosa, nada pendente."""
        self._orch_guard(key)
        inv = self.orch_inventory(key, tab_state)
        it = next((i for i in inv["items"] if i["code"] == str(code).upper()), None)
        miss = []
        if not it or not it["run"]:
            return {"ok": False, "code": code, "missing": ["sem execução registrada"], "run_id": None}
        r = it["run"]
        if r["closed"]:
            miss.append("já encerrado")
        if r["outcome"] != "done":
            miss.append("execução não concluída com sucesso")
        if it["life"] == "running" or (it["tab"] or {}).get("busy"):
            miss.append("há execução ativa")
        if any(q["code"] == it["code"] and not q["answered"] for q in inv["questions"]):
            miss.append("há pergunta do agente sem resposta")
        if not r["report_complete"]:
            miss.append("relatório ausente ou incompleto")
        if r["report_state"] not in ("analyzed", "dismissed"):
            miss.append("relatório ainda não analisado/aceito")
        if any(f["state"] in ("prepared", "opened", "sent") and f["outcome"] is None for f in it["followups"]):
            miss.append("há continuação em andamento")
        if any(d["code"] == it["code"] and d["status"] in ("proposed", "escalated", "waiting", "prepared") for d in inv["decisions"]):
            miss.append("há decisão/autorização em aberto")
        return {"ok": not miss, "code": it["code"], "run_id": r["id"], "missing": miss}

    def orch_close(self, key, code, *, actor="user", tab_state=lambda k: {"state": "missing"}) -> dict:
        from .service import ServiceError
        self._orch_guard(key)
        chk = self.orch_close_check(key, code, tab_state)
        if actor == "auto":
            cfg = self.orch_state(key)["cfg"]
            if not (cfg["auto_close"] and cfg["auth_until"] > _now() and not cfg["paused"]):
                raise ServiceError("auto_not_allowed", "Encerramento automático não habilitado/autorizado.", 403)
        elif actor != "user":
            raise ServiceError("bad_actor", "Ator inválido.")
        if not chk["ok"]:
            raise ServiceError("close_not_proven", "Sem evidência suficiente para encerrar: " + "; ".join(chk["missing"]) + ".", 409, {"missing": chk["missing"]})
        run = self.store.get_prompt_run(chk["run_id"])
        if not run or run["project_key"] != key:
            raise ServiceError("target_not_found", "Execução inexistente neste projeto.", 404)
        self.exec_close(run["id"], force=False)
        with self._orch_lock:
            st = self.orch_state(key)
            did = "d_" + _h(key, run["id"], "close")[:16]
            st["decisions"][did] = {"id": did, "project": key, "run_id": run["id"], "code": run["code"], "tab_key": run.get("tab_key"), "claude_session_id": run.get("claude_session_id"),
                                    "question_id": None, "action": "close", "reason": "Concluído, relatório analisado, sem pendências (reabrível sem rerun).", "risk": [],
                                    "proposed": None, "auto_eligible": False, "status": "closed", "at": _now(), "actor": actor}
            self._orch_save(key, st)
        return {"closed": True, "run_id": run["id"], "reopenable": True, "decision_id": did}

    # ── paralelo (apenas sugestão) ───────────────────────────────────────────
    def orch_parallel_suggest(self, key) -> dict:
        """Pares de prompts NÃO executados, sem dependência entre si e com arquivos declarados disjuntos. Nunca inicia nada."""
        self._orch_guard(key)
        st = self.orch_state(key)
        runs = self._last_exec_by_code(key)
        cand = []
        for p in self.store.list_prompts(key):
            if p["code"] in runs or p["status"] not in ("draft", "ready"):
                continue
            files = {f.lower() for f in FILE_RE.findall(p["body"] or "")}
            hyp = set(parse_deps_text(p.get("dependencies") or "", p["code"])) | {d["on"] for d in st["deps"].get(p["code"], [])}
            cand.append((p["code"], files, hyp))
        pairs = []
        for i in range(len(cand)):
            for j in range(i + 1, len(cand)):
                (a, fa, da), (b, fb, db) = cand[i], cand[j]
                if not fa or not fb or b in da or a in db or (fa & fb):
                    continue          # sem arquivos declarados = desconhecido → não sugere; conflito/dependência → não sugere
                pairs.append({"codes": [a, b], "branches": {a: f"feat/{a.lower()}", b: f"feat/{b.lower()}"},
                              "note": "Independentes e sem arquivos em comum (conforme os caminhos citados nos prompts). Cada um em branch/worktree própria. Nada inicia sem sua autorização."})
        return {"pairs": pairs[:10], "authorized": st["parallel"].get("authorized", [])}

    def orch_parallel_authorize(self, key, codes) -> dict:
        """Registra a autorização do usuário para um par sugerido. NÃO inicia nada: cada prompt é iniciado pelo fluxo normal."""
        from .service import ServiceError
        self._orch_guard(key)
        codes = sorted({str(c).upper() for c in (codes or [])})
        sug = self.orch_parallel_suggest(key)
        if not any(sorted(p["codes"]) == codes for p in sug["pairs"]):
            raise ServiceError("not_suggested", "Este par não é uma sugestão vigente (dependência ou arquivos em comum).", 409)
        with self._orch_lock:
            st = self.orch_state(key)
            lst = st["parallel"].setdefault("authorized", [])
            if codes not in lst:
                lst.append(codes)
            self._orch_save(key, st)
        return {"authorized": codes, "started": False}
