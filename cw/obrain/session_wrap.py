"""P10.1.32 — sugestão de encerramento de sessões de execução que cumpriram a função.

O Órbita NUNCA fecha sozinho: aqui só se decide se UMA sugestão é cabível (critérios + bloqueios, só com sinais locais do executor e
do estado do Órbita, sem chamar modelo) e se executa o fechamento quando o usuário clica. O fechamento reaproveita o mecanismo existente
de fechar aba (`_close_tab_state`): encerra só o processo daquela aba, mantém a aba no histórico de fechadas (reabrível com resume) e não
toca em conversa, relatório, anexos nem no vínculo com o prompt (o estado do prompt não muda).

Critérios (todos): conclusão terminal `done` do executor · relatório final completo e disponível no Brain · sem tarefa em segundo plano ·
sem autorização/pergunta pendente · sem atividade nova na aba depois da conclusão.
Bloqueios: falha/cancelamento/interrupção · relatório incompleto · alterações não commitadas (git status --porcelain, UMA vez por execução).
Git ausente/falha/timeout → sugere com o aviso "alterações não verificáveis".
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
import json

MODES = ("suggest", "manual")
DEFAULT_MODE = "suggest"
ACTIVITY_GRACE_S = 2.0          # atividade só conta se vier DEPOIS da conclusão (margem p/ relógio/escrita)
GIT_TIMEOUT_S = 6
DISMISS_MAX = 500
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
WRAP_SCOPE = "wrap"

BLOCK_TEXT = {
    "running": "a execução ainda não terminou",
    "failed": "a execução falhou",
    "cancelled": "a execução foi cancelada",
    "interrupted": "a execução foi interrompida ou terminou sem desfecho conhecido",
    "no_report": "o relatório final não foi capturado",
    "report_incomplete": "o relatório está incompleto",
    "report_in_transit": "o relatório ainda está sendo devolvido ao Brain",
    "bg_task": "há trabalho em andamento na aba (tarefa em segundo plano ou notificação pendente)",
    "pending_auth": "há autorização ou pergunta aguardando resposta na aba",
    "busy": "a aba está ocupada",
    "activity_after": "houve atividade nova na aba depois da conclusão",
    "agent_question": "o agente fez uma pergunta ainda sem resposta",
    "uncommitted": "há alterações não commitadas no diretório de trabalho",
}


def git_dirty(path: str, timeout: float = GIT_TIMEOUT_S) -> dict:
    """Somente leitura: `git status --porcelain` com timeout. {"state": clean|dirty|unverifiable, "count": n, "why": str}.
    Pasta que não é repositório, git ausente, erro ou timeout → unverifiable (nunca bloqueia, só avisa)."""
    import shutil
    exe = shutil.which("git")
    if not exe or not path or not os.path.isdir(path):
        return {"state": "unverifiable", "count": 0, "why": "git ou pasta indisponível"}
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C"}
    try:
        p = subprocess.run([exe, "-C", path, "status", "--porcelain"], capture_output=True, timeout=timeout, env=env,
                           stdin=subprocess.DEVNULL, **NOWIN)
    except (subprocess.TimeoutExpired, OSError):
        return {"state": "unverifiable", "count": 0, "why": "tempo esgotado ou erro ao executar o git"}
    if p.returncode != 0:
        return {"state": "unverifiable", "count": 0, "why": "não é um repositório Git ou o git falhou"}
    n = len([ln for ln in p.stdout.decode("utf-8", "replace").splitlines() if ln.strip()])
    return {"state": "dirty" if n else "clean", "count": n, "why": ""}


def block_list(codes) -> list[dict]:
    return [{"code": c, "text": BLOCK_TEXT.get(c, c)} for c in codes]


def evaluate(run: dict, sig: dict, *, life: str | None = None) -> list[str]:
    """Códigos de bloqueio de uma execução (lista vazia = critérios 1-5 cumpridos; o git é avaliado à parte, depois).
    `run`: linha leve de prompt_runs. `sig`: sinais locais da aba {busy, bg, pending, last_activity}."""
    out: list[str] = []
    oc = run.get("outcome")
    if oc is None:
        out.append("running")
    elif oc == "failed" or run.get("state") == "failed":
        out.append("failed")
    elif oc == "cancelled" or run.get("state") == "cancelled":
        out.append("cancelled")
    elif oc != "done":
        out.append("interrupted")
    if oc == "done":
        if not run.get("_has_report"):
            out.append("no_report")
        elif not run.get("report_complete"):
            out.append("report_incomplete")
        elif run.get("report_state") in ("queued", "forwarding"):
            out.append("report_in_transit")
    if sig.get("bg"):
        out.append("bg_task")
    if sig.get("pending"):
        out.append("pending_auth")
    if sig.get("busy"):
        out.append("busy")
    fin = run.get("finished_at") or run.get("updated_at") or 0
    if oc == "done" and fin and (sig.get("last_activity") or 0) > fin + ACTIVITY_GRACE_S:
        out.append("activity_after")
    if life == "question":
        out.append("agent_question")
    return out


class SessionWrapMixin:
    """Mixin de BrainService."""
    _wrap_lock = threading.RLock()

    @property
    def _wrap_git(self) -> dict:
        return self.__dict__.setdefault("_wrap_git_d", {})          # run_id -> resultado do git (uma verificação por execução)

    @property
    def _wrap_closing(self) -> set:
        return self.__dict__.setdefault("_wrap_closing_s", set())   # abas com fechamento em andamento (idempotência entre janelas)
    # `signals(tab_key)` (sinais reais da aba) e `tab_state` chegam por parâmetro: build_routes os recebe do servidor do Órbita.

    # ── preferência (por instalação/usuário do Órbita, persistida junto com as demais do Brain) ──
    def wrap_pref_get(self) -> dict:
        m = (self.load_cfg().get("session_wrap") or {}).get("mode")
        return {"mode": m if m in MODES else DEFAULT_MODE}

    def wrap_pref_set(self, mode) -> dict:
        from .service import ServiceError
        if mode not in MODES:
            raise ServiceError("bad_mode", "Modo inválido (sugerir ou manual).")

        def go(c):
            c["session_wrap"] = {"mode": mode}
        self._mutate(go)
        return {"mode": mode}

    # ── estado por projeto: sugestões dispensadas ("Manter aberta") e fechadas ──
    def _wrap_state(self, key) -> dict:
        r = self.store.get_user_instruction(WRAP_SCOPE, key)
        try:
            st = json.loads(r["text"]) if r and r.get("text") else {}
        except ValueError:
            st = {}
        st.setdefault("dismissed", {})
        st.setdefault("closed", {})
        return st

    def _wrap_save(self, key, st):
        for k in ("dismissed", "closed"):
            d = st[k]
            if len(d) > DISMISS_MAX:
                for rid in sorted(d, key=lambda x: d[x])[:len(d) - DISMISS_MAX]:
                    d.pop(rid, None)
        self.store.set_user_instruction(WRAP_SCOPE, key, json.dumps(st, ensure_ascii=False, separators=(",", ":")))

    def wrap_dismiss(self, key, run_id) -> dict:
        from .service import ServiceError
        r = self.store.get_prompt_run(run_id) if hasattr(self.store, "get_prompt_run") else None
        if not r or r.get("project_key") != key:
            raise ServiceError("bad_run", "Execução não encontrada neste projeto.", 404)
        with self._wrap_lock:
            st = self._wrap_state(key)
            st["dismissed"][run_id] = time.time()
            self._wrap_save(key, st)
        return {"run_id": run_id, "dismissed": True}

    # ── avaliação ──
    def _wrap_items(self, key, signals, tab_state, *, run_git=True, only_run=None) -> dict:
        """Lista (somente leitura) as execuções com aba aberta e o que impede/permite sugerir o fechamento."""
        self._orch_guard(key)
        pref = self.wrap_pref_get()
        out = {"mode": pref["mode"], "items": []}
        runs = self.store.list_prompt_runs_light(key)
        latest: dict[str, dict] = {}
        for r in runs:
            tk = r.get("tab_key")
            if not tk or r.get("closed_at"):
                continue
            if tk not in latest or (r.get("created_at") or 0, r["id"]) > (latest[tk].get("created_at") or 0, latest[tk]["id"]):
                latest[tk] = r
        if pref["mode"] == "manual" and not only_run:
            return out
        st = self._wrap_state(key)
        lifes: dict = {}
        try:
            lifes = {i["code"]: i["life"] for i in self.orch_inventory(key, tab_state)["items"]}
        except Exception:
            lifes = {}
        for tk, r in latest.items():
            if only_run and r["id"] != only_run:
                continue
            sig = signals(tk)
            if not sig.get("open"):
                continue                       # aba já fechada: nada a sugerir
            is_latest_exec = r.get("kind", "exec") == "exec"
            life = lifes.get(r["code"]) if is_latest_exec else None
            codes = evaluate(r, sig, life=life if life == "question" else None)
            git = None
            warn = ""
            if not codes and run_git:
                git = self._wrap_git_once(r["id"], sig.get("path") or r.get("cwd") or "")
                if git["state"] == "dirty":
                    codes.append("uncommitted")
                elif git["state"] == "unverifiable":
                    warn = "alterações não verificáveis"
            elif r["id"] in self._wrap_git:
                git = self._wrap_git[r["id"]]
            dismissed = r["id"] in st["dismissed"]
            eligible = not codes
            out["items"].append({"run_id": r["id"], "code": r["code"], "attempt": r.get("attempt"), "tab_key": tk, "project": key,
                                 "eligible": eligible, "suggest": eligible and not dismissed and pref["mode"] == "suggest",
                                 "dismissed": dismissed, "blockers": block_list(codes), "warn": warn,
                                 "git": ({"state": git["state"], "count": git["count"]} if git else None)})
        out["items"].sort(key=lambda i: (not i["suggest"], i["code"]))
        return out

    def _wrap_git_once(self, run_id, path) -> dict:
        g = self._wrap_git.get(run_id)
        if g is None:
            g = git_dirty(path)
            if len(self._wrap_git) > 400:
                self._wrap_git.clear()
            self._wrap_git[run_id] = g
        return g

    def wrap_list(self, key, signals, tab_state) -> dict:
        return self._wrap_items(key, signals, tab_state)

    def wrap_recheck(self, key, run_id, signals, tab_state) -> dict:
        """Ação explícita do usuário (não é polling): refaz a verificação do Git daquela execução."""
        self._wrap_git.pop(run_id, None)
        return self._wrap_items(key, signals, tab_state, only_run=run_id)

    async def wrap_close(self, key, run_ids, close_tab, signals, tab_state) -> dict:
        """Fecha as sessões que o USUÁRIO escolheu. Cada uma é reavaliada agora (nunca confia no cliente). Idempotente."""
        import asyncio
        from .service import ServiceError
        if not isinstance(run_ids, list) or not run_ids:
            raise ServiceError("bad_request", "Informe as execuções (run_ids).", 400)
        results = []
        for rid in [x for x in run_ids if isinstance(x, str)][:50]:
            run = self.store.get_prompt_run(rid)
            if not run or run.get("project_key") != key or not run.get("tab_key"):
                results.append({"run_id": rid, "result": "not_found"})
                continue
            tk = run["tab_key"]
            sig = signals(tk)
            if not sig.get("open"):
                results.append({"run_id": rid, "result": "already_closed", "tab_key": tk})   # outra janela já fechou
                continue
            cur = await asyncio.to_thread(lambda: self._wrap_items(key, signals, tab_state, run_git=True, only_run=rid))
            it = next((i for i in cur["items"] if i["run_id"] == rid), None)
            if not it or not it["eligible"]:
                results.append({"run_id": rid, "result": "not_eligible", "tab_key": tk, "blockers": (it or {}).get("blockers", [])})
                continue
            with self._wrap_lock:
                if tk in self._wrap_closing:
                    results.append({"run_id": rid, "result": "already_closed", "tab_key": tk})
                    continue
                self._wrap_closing.add(tk)
            try:
                if signals(tk).get("open"):
                    await close_tab(tk)
                    with self._wrap_lock:
                        st = self._wrap_state(key)
                        st["closed"][rid] = time.time()
                        self._wrap_save(key, st)
                    results.append({"run_id": rid, "result": "closed", "tab_key": tk})
                else:
                    results.append({"run_id": rid, "result": "already_closed", "tab_key": tk})
            finally:
                with self._wrap_lock:
                    self._wrap_closing.discard(tk)
        return {"results": results, "closed": sum(1 for r in results if r["result"] == "closed")}
