# -*- coding: utf-8 -*-
"""Órbita P1.1 - estado confiavel de mensagens/execucoes.

Cada mensagem enviada ganha um `msg_id` (gerado pelo navegador, estavel entre tentativas) e cada
execucao um `run_id` (gerado aqui). O backend e' a fonte da verdade: o navegador consulta o estado
real ao reconectar (GET /api/runs) em vez de supor.

Idempotencia: reenviar o MESMO msg_id (retry HTTP do navegador, reconexao) devolve a execucao ja
existente e NAO enfileira outra. Resultado desconhecido nunca e' reexecutado automaticamente.
"""
import secrets
import time
from collections import OrderedDict

STATES = ("received", "queued", "running", "waiting_tool", "compacting",
          "done", "failed", "cancelled", "unknown")
TERMINAL = ("done", "failed", "cancelled", "unknown")


class RunTracker:
    def __init__(self, max_items=800, clock=time.time):
        self._items = OrderedDict()      # msg_id -> record
        self._by_key = {}                # key -> [msg_id,...] (mais novo no fim)
        self._max = max_items
        self._clock = clock

    # -- criacao / idempotencia ------------------------------------------------
    def accept(self, key, msg_id=None):
        """(record, duplicate). msg_id vazio -> gera um (cliente antigo, sem idempotencia)."""
        msg_id = (msg_id or "").strip()[:64] or "srv_" + secrets.token_hex(6)
        rec = self._items.get(msg_id)
        if rec is not None and rec["key"] == key:
            return rec, True
        now = self._clock()
        rec = {"msg_id": msg_id, "run_id": "run_" + secrets.token_hex(6), "key": key,
               "state": "received", "created": now, "updated": now, "error": None,
               "wait": "", "started_at": None}
        self._items[msg_id] = rec
        self._by_key.setdefault(key, []).append(msg_id)
        while len(self._items) > self._max:
            old_id, old = self._items.popitem(last=False)
            lst = self._by_key.get(old["key"], [])
            if old_id in lst:
                lst.remove(old_id)
        return rec, False

    def set_state(self, msg_id, state, error=None, wait=None):
        """`wait` = motivo legivel da espera (so faz sentido em 'received'/'queued'); some em qualquer outra transicao.
        `started_at` marca o instante em que a execucao COMECOU de fato (prova de que nada rodou, se ficou None)."""
        rec = self._items.get(msg_id)
        if rec is None or state not in STATES:
            return None
        if rec["state"] in TERMINAL and state not in TERMINAL:
            return rec                      # nunca "ressuscita" uma execucao terminada
        now = self._clock()
        rec["state"], rec["updated"] = state, now
        if state in ("running", "waiting_tool", "compacting") and not rec.get("started_at"):
            rec["started_at"] = now
        rec["wait"] = (wait or "") if state in ("received", "queued") else ""
        if error is not None:
            rec["error"] = error
        return rec

    def pending_unstarted(self):
        """Execucoes aceitas que ainda NAO comecaram ('received'/'queued'), de todas as abas (copias)."""
        return [dict(r) for r in self._items.values() if r["state"] in ("received", "queued")]

    def get(self, msg_id):
        return self._items.get(msg_id)

    def for_key(self, key, limit=30):
        return [dict(self._items[m]) for m in self._by_key.get(key, [])[-limit:] if m in self._items]

    def active_for_key(self, key):
        return [r for r in self.for_key(key, 200) if r["state"] not in TERMINAL]

    def touch(self, key):
        """Marca atividade (qualquer evento do stream) nas execucoes ativas da aba."""
        now = self._clock()
        for r in self.active_for_key(key):
            self._items[r["msg_id"]]["updated"] = now

    # -- fim de execucao ----------------------------------------------------------
    def finish_key(self, key, state, error=None):
        """Fecha TODAS as execucoes ativas da aba (ex.: processo morreu, cancelamento)."""
        n = 0
        for r in self.active_for_key(key):
            self.set_state(r["msg_id"], state, error)
            n += 1
        return n

    def mark_orphans_unknown(self):
        """Na subida do Orbita: execucoes que estavam ativas nao tem mais dono -> 'unknown'
        (NUNCA reexecutadas sozinhas: podem ter alterado arquivos/bancos)."""
        n = 0
        for rec in self._items.values():
            if rec["state"] not in TERMINAL:
                rec["state"], rec["updated"] = "unknown", self._clock()
                n += 1
        return n


def stuck_reason(busy, last_activity, now, process_alive, stale_s=300):
    """Por que uma aba 'ocupada' parece travada, ou '' se nao ha motivo.
    - 'process_dead': ocupada, mas o processo do CLI ja terminou (nunca vai concluir);
    - 'no_activity' : processo vivo, porem sem nenhum evento ha `stale_s` s (pode ser tool longa:
                      so sugere, nunca encerra sozinho)."""
    if not busy:
        return ""
    if process_alive is False:
        return "process_dead"
    if last_activity and (now - last_activity) > stale_s:
        return "no_activity"
    return ""
