"""P10.1.33 — FONTE ÚNICA do estado real de uma execução de prompt + leitura SOMENTE LEITURA das transcrições do Claude Code.

Tudo aqui é puro (sem rede, sem modelo, sem escrita): o cartão do prompt, o painel de execução, o inventário e a consulta do Brain
chamam `derive()` com os mesmos dados e por isso nunca divergem.

Estados (o conjunto pedido + 3 honestos que o Órbita já distinguia):
  running      Executando                  processo ativo com atividade
  waiting      Aguardando resposta         autorização nativa ou pergunta pendente
  stopped      Parado                      sessão existe, sem processo ativo, sem evento terminal, sem indício de falha (ex.: suspensa)
  interrupted  Interrompido · recuperável  encerramento abrupto/perda de conexão, com sessão existente e retomável
  completed    Concluído com relatório     evento terminal de conclusão + relatório final capturado (variante: sessão encerrada)
  deleted      Excluído                    prompt ou sessão removidos pelo usuário
  unknown      Desconhecido                sem evidência suficiente
  failed / cancelled / prepared            falha confirmada, cancelamento pelo usuário, ainda não enviado (nada rodou)
"Concluído" exige EVIDÊNCIA: desfecho `done` + relatório. Nunca é o padrão.
"""
from __future__ import annotations

import json
import os
import re
import time

STATES = ("waiting_bg", "running", "waiting", "stopped", "interrupted", "completed", "deleted", "unknown", "failed", "cancelled", "prepared")
LABEL = {
    "running": "Executando", "waiting": "Aguardando resposta", "stopped": "Parado", "interrupted": "Interrompido · recuperável",
    "completed": "Concluído com relatório", "deleted": "Excluído", "unknown": "Desconhecido", "failed": "Falhou", "cancelled": "Cancelado",
    "prepared": "Preparado · não enviado", "waiting_bg": "Aguardando tarefa em segundo plano",
}
STOP_TEXT = {
    "orbita_restart": "O Órbita foi encerrado (ou o computador desligou) durante a execução.",
    "process_died": "O processo do Claude terminou sem avisar.",
    "connection_lost": "A conexão com a sessão foi perdida.",
    "forced": "A execução foi encerrada à força.",
    "closed_pending": "A aba foi fechada com trabalho ainda em andamento.",
    "recovered_from_transcript": "O desfecho foi reconstruído da transcrição local do Claude Code.",
}
EXTERNAL_ACTIVE_S = 90          # transcrição mexida há menos que isto, sem aba no Órbita = sessão ativa fora do Órbita
TAIL_BYTES = 512 * 1024         # só o fim da transcrição é lido (limite de custo; o arquivo pode ter dezenas de MB)
HEAD_BYTES = 96 * 1024
MAX_SCAN_FILES = 30             # varredura de transcrições candidatas (por pasta de projeto)
REPORT_MAX = 60_000


def _has_report(run: dict) -> bool:
    return bool(run.get("_has_report") or (run.get("report_text") or "").strip())


def derive(run: dict, sig: dict | None = None, now: float | None = None) -> dict:
    """Estado REAL de uma execução. `sig` (todos opcionais): tab ('open'|'closed'|'missing'), busy, pending, bg, transcript (resumo de
    `inspect_transcript`), prompt_deleted. Devolve {state,label,reason,reason_code,variant,can_resume,can_recover,last_activity,...}."""
    sig = sig or {}
    now = now or time.time()
    tab = sig.get("tab") or "missing"
    tr = sig.get("transcript") or {}
    out = {"state": "unknown", "label": LABEL["unknown"], "reason": "", "reason_code": "", "variant": "", "can_resume": False,
           "can_recover": False, "recovered": run.get("report_source") == "transcript_recovered", "tab": tab,
           "last_activity": max([x for x in (run.get("last_activity_at"), tr.get("mtime"), sig.get("last_activity"), run.get("updated_at")) if x] or [0]) or None}

    def fin(state, reason="", code="", variant="", resume=False, recover=False):
        out.update(state=state, label=LABEL[state], reason=reason, reason_code=code, variant=variant, can_resume=bool(resume), can_recover=bool(recover))
        if variant == "session_closed":
            out["label"] = LABEL[state] + " · sessão encerrada"
        elif variant == "recovered":
            out["label"] = LABEL[state] + " · recuperado (pode estar incompleto)"
        elif variant == "before_start":
            out["label"] = "Falhou antes de começar"
        elif variant == "incomplete":
            out["label"] = "Interrompido · incompleto"
        return out

    oc, st = run.get("outcome"), run.get("state")
    sid = run.get("claude_session_id")
    session_known = bool(sid) and (tab in ("open", "closed") or tr.get("exists"))
    if sig.get("prompt_deleted") or run.get("closed_reason") in ("prompt_deleted", "session_deleted"):
        return fin("deleted", "O prompt ou a sessão foram removidos pelo usuário (a transcrição do Claude Code é preservada).", "deleted")
    can_rec = bool(tr.get("exists") and tr.get("final_text"))

    if oc == "done":
        if _has_report(run) and run.get("report_source") == "tab_send_partial" and not run.get("report_complete"):
            # P10.1.35: só um TRECHO foi enviado da aba; o relatório final continua faltando (nunca "concluído" sem evidência)
            return fin("stopped", "Um trecho foi enviado da aba como relatório parcial; a resposta final ainda não foi capturada — não conta como concluído.", "partial_report",
                       resume=session_known, recover=can_rec)
        if _has_report(run):
            variant = "recovered" if out["recovered"] else ("session_closed" if tab == "closed" else "")
            return fin("completed", "Evento terminal de conclusão e relatório final capturados.", "done_with_report", variant, recover=bool(sid))
        return fin("stopped", "O processo terminou, mas o relatório final não foi capturado — ainda não conta como concluído.", "no_report",
                   resume=session_known, recover=can_rec)
    if oc == "failed":
        return fin("failed", "A execução terminou com falha" + (f" ({run.get('error')})" if run.get("error") else "") + ".", "failed", resume=session_known, recover=can_rec)
    if oc == "cancelled":
        return fin("cancelled", "Cancelada pelo usuário.", "cancelled", resume=session_known, recover=can_rec)
    if oc is None and st in ("failed", "cancelled"):
        if st == "failed":
            return fin(st, f"Falhou antes de começar: {run.get('error') or 'causa desconhecida'}. Nada foi executado.", st, "before_start")
        return fin(st, "Cancelada antes de iniciar; nada foi executado.", st)
    if oc is None and st in ("prepared", "opened") and not (sid or tr.get("exists") or sig.get("busy")):
        # (a janela entre o envio e a confirmação `exec/sent` conta como enviada assim que há sessão, transcrição ou processo ativo)
        return fin("prepared", "O prompt foi preparado e a aba aberta, mas ainda não foi enviado; nada rodou.", "not_sent")

    # sem desfecho concreto: oc is None (ao vivo) ou 'unknown' (marcado na recuperação)
    stop = run.get("stop_reason") or ("orbita_restart" if oc == "unknown" else "")
    incomplete = "incomplete" if run.get("pending_task") else ""
    if oc is None and tab == "open":
        if sig.get("pending"):
            return fin("waiting", "Há autorização nativa ou pergunta aguardando sua resposta na aba.", "pending")
        if sig.get("busy"):
            return fin("running", "O processo está ativo.", "active")
        if sig.get("bg"):
            task = run.get("pending_task") or sig.get("bg_label") or ""
            return fin("waiting_bg", f"O turno terminou, mas há trabalho pendente{': ' + task if task else ''}.", "bg_pending")
        return fin("stopped", "A aba está aberta, sem processo ativo (ex.: suspensa por ociosidade) e sem conclusão registrada.", "idle",
                   resume=bool(sid), recover=can_rec)
    if tr.get("exists") and tab != "open" and tr.get("mtime") and now - tr["mtime"] < EXTERNAL_ACTIVE_S and oc is None:
        return fin("running", "A sessão está ativa fora do Órbita (retomada manualmente).", "external", resume=False)
    if tab == "open" and oc == "unknown":
        # aba restaurada após reinício: sessão presente, processo não
        if sig.get("pending"):
            return fin("waiting", "Há autorização nativa ou pergunta aguardando sua resposta na aba.", "pending")
        if sig.get("busy"):
            return fin("running", "O processo foi retomado e está ativo.", "active")
        if run.get("resumed_at"):
            return fin("stopped", "A sessão foi retomada e está aberta, aguardando você; nada foi reenviado.", "resumed", resume=True, recover=can_rec)
        return fin("interrupted", STOP_TEXT.get(stop, "A execução foi interrompida; a sessão existe e pode ser retomada."), stop or "interrupted",
                   incomplete, resume=True, recover=can_rec)
    if session_known:
        return fin("interrupted", STOP_TEXT.get(stop, "A execução foi interrompida; a sessão existe e pode ser retomada."), stop or "interrupted",
                   incomplete, resume=True, recover=can_rec)
    why = ("A execução não tem sessão do Claude vinculada (registro anterior ao P10.1.33, ou a queda ocorreu antes de o ID da sessão existir) "
           "e nenhuma transcrição correspondente foi encontrada." if not sid else
           "O ID da sessão está registrado, mas a aba e a transcrição local não foram encontradas neste computador.")
    return fin("unknown", why, "no_evidence", recover=can_rec)


def public(real: dict) -> dict:
    """Campos de `derive` seguros para a interface/Brain (sem nada interno)."""
    return {k: real.get(k) for k in ("state", "label", "reason", "reason_code", "variant", "can_resume", "can_recover", "recovered", "tab", "last_activity")}


# ── transcrições do Claude Code (SOMENTE LEITURA) ───────────────────────────────────────────────────────────────────────────────
def encode_cwd(cwd: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "-", cwd or "")


def find_transcript(sid, cwd, pdir) -> str | None:
    """Caminho da transcrição `<pdir>/<pasta-do-projeto>/<sid>.jsonl` (palpite pela pasta, depois varredura rasa). Só stat/listagem."""
    if not sid or not re.fullmatch(r"[0-9A-Za-z-]{8,64}", sid) or not pdir or not os.path.isdir(pdir):
        return None
    if cwd:
        p = os.path.join(pdir, encode_cwd(cwd), sid + ".jsonl")
        if os.path.isfile(p):
            return p
    try:
        for d in os.scandir(pdir):
            p = os.path.join(d.path, sid + ".jsonl")
            if d.is_dir() and os.path.isfile(p):
                return p
    except OSError:
        pass
    return None


def _read_tail(path, nbytes=TAIL_BYTES) -> list[dict]:
    try:
        with open(path, "rb") as fh:            # leitura somente: nunca abre para escrita
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            fh.seek(max(0, size - nbytes))
            raw = fh.read()
    except OSError:
        return []
    lines = raw.split(b"\n")
    if size > nbytes:
        lines = lines[1:]                       # primeira linha pode estar cortada
    out = []
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        try:
            d = json.loads(ln.decode("utf-8", "replace"))
        except ValueError:
            continue
        if isinstance(d, dict):
            out.append(d)
    return out


def _blocks(msg):
    c = (msg or {}).get("content")
    if isinstance(c, str):
        return [{"type": "text", "text": c}]
    return [b for b in (c or []) if isinstance(b, dict)]


def _text_of(msg) -> str:
    return "\n".join((b.get("text") or "") for b in _blocks(msg) if b.get("type") == "text").strip()


def _is_human(e) -> bool:
    """Entrada 'user' que é fala humana (não resultado de ferramenta, nem meta)."""
    if e.get("type") != "user" or e.get("isMeta") or e.get("isSidechain"):
        return False
    bl = _blocks(e.get("message"))
    return bool(bl) and not any(b.get("type") == "tool_result" for b in bl) and bool(_text_of(e.get("message")))


def inspect_transcript(path, *, prompt_prefix="", recent=0, stop_prefixes=()) -> dict:
    """Resumo SEM modelo: existe, mtime, tamanho, se o agente terminou (end_turn), texto da última resposta final e, se pedido, as `recent` últimas mensagens.
    Conteúdo devolvido ainda NÃO é redigido: quem o envia ao modelo/Brain deve chamar `redact_text`."""
    res = {"exists": False, "mtime": None, "size": 0, "ended": False, "final_text": "", "stop_reason": None, "recent": [], "tools": 0, "bound": False}
    try:
        stt = os.stat(path)
    except (OSError, TypeError):
        return res
    res.update(exists=True, mtime=stt.st_mtime, size=stt.st_size)
    ents = [e for e in _read_tail(path) if e.get("type") in ("user", "assistant") and not e.get("isSidechain")]
    start = 0
    pp = (prompt_prefix or "").strip()[:160]
    if pp:                                       # limita à execução: a partir da fala humana que traz o texto do prompt
        for i, e in enumerate(ents):
            if _is_human(e) and pp[:80] in _text_of(e.get("message")):
                start, res["bound"] = i, True
                break
    ents = ents[start:]
    stops = [s.strip()[:80] for s in stop_prefixes if s and s.strip()[:80] != pp[:80]]
    if stops:                                    # P10.1.45: para antes da PRÓXIMA execução/continuação na mesma sessão
        for i, e in enumerate(ents):
            if i and _is_human(e) and any(s in _text_of(e.get("message")) for s in stops):
                ents = ents[:i]
                break
    # resposta final = texto das últimas entradas 'assistant' DEPOIS da última entrada 'user' (qualquer tipo)
    tail_assist = []
    for e in reversed(ents):
        if e.get("type") == "user":
            break
        tail_assist.append(e)
    tail_assist.reverse()
    last_a = tail_assist[-1] if tail_assist else None
    # resposta final = a ÚLTIMA mensagem do agente (o Claude Code grava cada bloco como uma entrada; blocos da mesma mensagem partilham o id)
    grp = [last_a] if last_a else []
    mid = ((last_a or {}).get("message") or {}).get("id")
    if mid:
        for e in reversed(tail_assist[:-1]):
            if ((e.get("message") or {}).get("id")) != mid:
                break
            grp.insert(0, e)
    texts = [t for t in (_text_of(e.get("message")) for e in grp) if t]
    res["final_text"] = "\n\n".join(texts)[:REPORT_MAX]
    res["stop_reason"] = ((last_a or {}).get("message") or {}).get("stop_reason")
    res["ended"] = bool(last_a and res["stop_reason"] == "end_turn" and res["final_text"])
    res["tools"] = sum(1 for e in ents if e.get("type") == "assistant" for b in _blocks(e.get("message")) if b.get("type") == "tool_use")
    if recent:
        items = []
        for e in ents[-recent * 4:]:
            if e.get("type") == "assistant":
                for b in _blocks(e.get("message")):
                    if b.get("type") == "text" and (b.get("text") or "").strip():
                        items.append({"role": "agent", "text": b["text"].strip()})
                    elif b.get("type") == "tool_use":
                        items.append({"role": "tool", "text": "ferramenta: " + str(b.get("name") or "?")})
            elif _is_human(e):
                items.append({"role": "user", "text": _text_of(e.get("message"))})
        res["recent"] = items[-recent:]
    return res


def locate_by_prompt(pdir, cwd, prompt_text, since, *, max_files=MAX_SCAN_FILES) -> str | None:
    """Queda ANTES de o ID da sessão ser gravado: acha a transcrição da pasta do projeto cuja primeira fala humana é este prompt (e que
    nasceu depois de `since`). Só olha as `max_files` mais recentes e só o início de cada uma. None se ambíguo ou ausente."""
    pp = (prompt_text or "").strip()[:80]
    d = os.path.join(pdir or "", encode_cwd(cwd))
    if not pp or not os.path.isdir(d):
        return None
    try:
        files = sorted(((f.stat().st_mtime, f.path) for f in os.scandir(d) if f.name.endswith(".jsonl") and not f.name.startswith("agent-")), reverse=True)[:max_files]
    except OSError:
        return None
    hits = []
    for mt, p in files:
        if since and mt < since - 5:
            continue
        try:
            with open(p, "rb") as fh:
                head = fh.read(HEAD_BYTES).decode("utf-8", "replace")
        except OSError:
            continue
        for ln in head.split("\n")[:60]:
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if isinstance(e, dict) and _is_human(e):
                if pp in _text_of(e.get("message")):
                    hits.append(p)
                break
    return hits[0] if len(hits) == 1 else None


# ── redação para o que vai ao modelo/Brain ──────────────────────────────────────────────────────────────────────────────────────
_ENVLINE = re.compile(r"(?m)^(\s*(?:export\s+)?[A-Z][A-Z0-9_]{2,}\s*=\s*)(?!\[REDIGIDO\])(\S{6,})$")


def redact_text(text: str) -> str:
    """Segredos (tokens, chaves, senhas, Authorization, linhas de .env) → [REDIGIDO]. Conservador: prefere esconder a vazar."""
    from . import access as _access
    t, _ = _access.redact(text or "")
    t = re.sub(r"(?i)\b(authorization|proxy-authorization|x-api-key|cookie|set-cookie)\s*:\s*[^\r\n]+", lambda m: m.group(1) + ": [REDIGIDO]", t)
    return _ENVLINE.sub(lambda m: m.group(1) + "[REDIGIDO]", t)
