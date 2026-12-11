# -*- coding: utf-8 -*-
"""Órbita P1.2.1 — diário persistente do CICLO DE VIDA das execuções (sobrevive ao reinício do Órbita e do computador).

Resolve a limitação do incidente de execução presa: o estado de uma execução vivia só em memória; depois do reinício nada permitia
dizer o que tinha acontecido.

Garantias:
  * Lista FECHADA de campos; todo texto passa por sanitize() e é truncado. NUNCA grava prompts, conversas, saídas de
    comandos, variáveis de ambiente, tokens, senhas ou dados de clientes. O caminho da pasta nunca é gravado: só o nome
    curto da pasta (apenas para a lista LOCAL) e um hash do identificador da aba.
  * Escrita segura: uma linha JSON por evento, `O_APPEND` + flush + fsync (exceto batimentos), linha parcial de uma queda
    é isolada na próxima escrita, leitura tolera linhas corrompidas e arquivo ilegível é posto em quarentena.
  * Retenção limitada: rotação por tamanho (3 arquivos) e por idade (RETENTION_DAYS); a lista de incidentes é limitada.
  * Depois de um reinício NADA é presumido como sucesso: execuções sem fim viram `unknown_after_restart` e nada é reexecutado.
"""
import hashlib
import json
import os
import threading
import time

from cw import claude_runtime as _rt

FILE = "orbita_exec_journal.jsonl"
MAX_BYTES = 256 * 1024
KEEP_FILES = 3                      # atual + .1 + .2
RETENTION_DAYS = 30
MAX_INCIDENTS = 200
HEARTBEAT_EVERY = 60.0

EVENTS = ("run_start", "hb", "run_end", "cancel_request", "cancel_state", "force", "force_kill_orphan", "unexpected_exit",
          "reconnect", "bg_lost", "queue_hold", "queue_release", "recovered", "restart_unknown", "stuck")
OUTCOMES = ("done", "failed", "cancelled", "unknown", "unknown_after_restart", "forced")
_FIELDS = {"ts": float, "ev": str, "run": str, "sess": str, "kh": str, "proj": str, "prov": str, "model": str,
           "last_event": str, "tool": str, "children": int, "orphans": int, "bg_running": int, "bg_lost": int,
           "queue": int, "state": str, "attempts": int, "outcome": str, "reason": str, "alive": str,
           "duration": float, "idle": float, "killed": int, "survivors": int, "reconnects": int}
_INCIDENT_KINDS = {"cancel_unanswered": "Cancelamento sem resposta", "stuck": "Possível travamento",
                   "force": "Encerramento forçado", "recovered": "Sessão recuperada", "unknown": "Resultado desconhecido",
                   "failed": "Execução com falha", "unexpected_exit": "Encerramento inesperado do processo",
                   "unknown_after_restart": "Interrompida por reinício do Órbita"}


def key_hash(key):
    return hashlib.sha256(str(key or "").encode("utf-8", "replace")).hexdigest()[:10]


def _clean(name, val):
    t = _FIELDS[name]
    try:
        if t is str:
            return _rt.sanitize(str(val))[:120]
        if t is int:
            return int(val)
        return round(float(val), 3)
    except (TypeError, ValueError):
        return None


class Journal:
    def __init__(self, directory, clock=time.time, max_bytes=MAX_BYTES, retention_days=RETENTION_DAYS):
        self.dir = directory
        self.path = os.path.join(directory, FILE)
        self._clock = clock
        self.max_bytes = max_bytes
        self.retention = retention_days * 86400
        self._lock = threading.Lock()
        self._last_hb = {}
        self.corrupt_lines = 0

    # ── escrita ──────────────────────────────────────────────────────────────
    def record(self, ev, **fields):
        """Grava um evento (campos fora da lista são DESCARTADOS). Nunca levanta exceção para quem chama."""
        if ev not in EVENTS:
            return False
        rec = {"ts": round(self._clock(), 3), "ev": ev}
        for k, v in fields.items():
            if k in _FIELDS and v is not None and k not in ("ts", "ev"):
                c = _clean(k, v)
                if c is not None:
                    rec[k] = c
        if rec.get("outcome") not in (None, *OUTCOMES):
            rec["outcome"] = "unknown"
        try:
            line = json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n"
            with self._lock:
                os.makedirs(self.dir, exist_ok=True)
                self._rotate_locked()
                self._fix_partial_tail_locked()
                fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
                try:
                    os.write(fd, line.encode("utf-8"))
                    if ev != "hb":
                        os.fsync(fd)
                finally:
                    os.close(fd)
            return True
        except Exception:  # noqa: BLE001  o diário nunca pode derrubar uma execução
            return False

    def heartbeat(self, key, force=False, **fields):
        now = self._clock()
        if not force and now - self._last_hb.get(key, 0) < HEARTBEAT_EVERY:
            return False
        self._last_hb[key] = now
        fields.setdefault("kh", key_hash(key))
        return self.record("hb", **fields)

    def _fix_partial_tail_locked(self):
        try:
            if os.path.getsize(self.path) == 0:
                return
            with open(self.path, "rb") as f:
                f.seek(-1, os.SEEK_END)
                if f.read(1) != b"\n":
                    with open(self.path, "ab") as g:           # queda no meio de uma linha: isola a linha parcial
                        g.write(b"\n")
        except OSError:
            pass

    def _rotate_locked(self):
        try:
            if os.path.getsize(self.path) < self.max_bytes:
                return
        except OSError:
            return
        for i in range(KEEP_FILES - 1, 0, -1):
            src = self.path if i == 1 else "%s.%d" % (self.path, i - 1)
            dst = "%s.%d" % (self.path, i)
            try:
                if os.path.exists(src):
                    os.replace(src, dst)
            except OSError:
                pass

    # ── leitura ──────────────────────────────────────────────────────────────
    def _files(self):
        return ["%s.%d" % (self.path, i) for i in range(KEEP_FILES - 1, 0, -1)] + [self.path]

    def read_all(self):
        """Eventos em ordem, dentro da retenção. Linhas corrompidas são ignoradas e contadas; arquivo ilegível vai para
        quarentena (`.corrupt`) sem apagar nada."""
        out, bad = [], 0
        limit = self._clock() - self.retention
        for fp in self._files():
            if not os.path.exists(fp):
                continue
            try:
                with open(fp, "rb") as f:
                    raw = f.read()
            except OSError:
                continue
            lines = raw.split(b"\n")
            good, fbad = 0, 0
            for ln in lines:
                if not ln.strip():
                    continue
                try:
                    r = json.loads(ln.decode("utf-8"))
                    if isinstance(r, dict) and r.get("ev") in EVENTS and isinstance(r.get("ts"), (int, float)):
                        good += 1
                        if r["ts"] >= limit:
                            out.append(r)
                        continue
                except (ValueError, UnicodeDecodeError):
                    pass
                bad += 1
                fbad += 1
            if fbad and good == 0 and len(raw) > 0:
                try:
                    os.replace(fp, fp + ".corrupt")            # preserva para análise; recomeça limpo
                except OSError:
                    pass
        self.corrupt_lines = bad
        out.sort(key=lambda r: r["ts"])
        return out

    # ── derivados ────────────────────────────────────────────────────────────
    @staticmethod
    def _runs(events):
        runs = {}
        for e in events:
            rid = e.get("run")
            if not rid:
                continue
            r = runs.setdefault(rid, {"run": rid, "events": []})
            r["events"].append(e)
        return runs

    def open_runs(self, events=None):
        """Execuções com início e SEM fim registrado (processo caiu, reinício, desligamento)."""
        runs = self._runs(self.read_all() if events is None else events)
        out = []
        for r in runs.values():
            evs = r["events"]
            if any(e["ev"] == "run_start" for e in evs) and not any(e["ev"] in ("run_end", "restart_unknown") for e in evs):
                out.append(evs[-1] | {"run": r["run"], "start": next(e for e in evs if e["ev"] == "run_start")})
        return out

    def held_keys(self, events=None):
        """kh -> motivo das filas ainda RETIDAS (retenção sobrevive ao reinício)."""
        held = {}
        for e in (self.read_all() if events is None else events):
            if e["ev"] == "queue_hold":
                held[e.get("kh", "")] = e.get("reason", "")
            elif e["ev"] == "queue_release":
                held.pop(e.get("kh", ""), None)
        return held

    def recover_after_restart(self):
        """Na subida: fecha execuções sem fim como `unknown_after_restart` (NUNCA como sucesso). Devolve a lista (run, kh)."""
        found = []
        for r in self.open_runs():
            st = r["start"]
            self.record("restart_unknown", run=r["run"], sess=st.get("sess"), kh=st.get("kh"), proj=st.get("proj"),
                        prov=st.get("prov"), model=st.get("model"), outcome="unknown_after_restart",
                        reason="o Órbita reiniciou ou foi encerrado durante a execução; resultado desconhecido",
                        last_event=r.get("last_event"), tool=r.get("tool"))
            found.append({"run": r["run"], "kh": st.get("kh"), "sess": st.get("sess")})
        return found

    def incidents(self, limit=MAX_INCIDENTS, events=None):
        """Execuções com algo a relatar, mais novas primeiro. Sem conteúdo de conversas."""
        evs = self.read_all() if events is None else events
        out = []
        for r in self._runs(evs).values():
            e = r["events"]
            start = next((x for x in e if x["ev"] == "run_start"), None)
            end = next((x for x in reversed(e) if x["ev"] in ("run_end", "restart_unknown")), None)
            kinds = []

            def add(k):
                if k not in kinds:
                    kinds.append(k)
            for x in e:
                if x["ev"] == "cancel_state" and x.get("state") in ("unanswered", "force_available"):
                    add("cancel_unanswered")
                elif x["ev"] == "stuck":
                    add("stuck")
                elif x["ev"] == "force":
                    add("force")
                elif x["ev"] == "recovered":
                    add("recovered")
                elif x["ev"] == "unexpected_exit":
                    add("unexpected_exit")
            outcome = (end or {}).get("outcome")
            if outcome in ("unknown", "unknown_after_restart", "forced"):
                add("unknown_after_restart" if outcome == "unknown_after_restart" else "unknown")
            elif outcome == "failed":
                add("failed")
            if not kinds:
                continue
            t0 = (start or e[0])["ts"]
            t1 = (end or e[-1])["ts"]
            hb = [x for x in e if x["ev"] == "hb"]
            last = hb[-1] if hb else e[-1]
            ref = start or e[0]
            out.append({"run": r["run"], "sess": ref.get("sess", ""), "kh": ref.get("kh", ""), "proj": ref.get("proj", ""),
                        "prov": ref.get("prov", ""), "model": ref.get("model", ""), "started": t0, "ended": (end or {}).get("ts"),
                        "duration_s": round(t1 - t0, 1), "outcome": outcome or "sem fim registrado", "kinds": kinds,
                        "labels": [_INCIDENT_KINDS.get(k, k) for k in kinds], "last_event": last.get("last_event", ""),
                        "tool": last.get("tool", ""), "reason": (end or {}).get("reason", "")})
        out.sort(key=lambda x: -x["started"])
        return out[:limit]

    def diagnostic_text(self, limit=30, include_project=False):
        """Texto sanitizado para suporte (padrão: sem nome de pasta/projeto)."""
        inc = self.incidents(limit)
        lines = ["# Histórico de execuções e incidentes (Órbita)", "incidentes: %d (retenção %d dias, máx. %d)" % (
            len(inc), RETENTION_DAYS, MAX_INCIDENTS), "linhas_corrompidas_ignoradas: %d" % self.corrupt_lines]
        for i in inc:
            lines.append("- %s | %s | sessão %s | %s/%s | duração %ss | resultado: %s | %s%s" % (
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(i["started"])), i["run"], i["kh"], i["prov"] or "?",
                i["model"] or "?", int(i["duration_s"]), i["outcome"], ", ".join(i["labels"]),
                (" | pasta: " + i["proj"]) if include_project and i["proj"] else ""))
            if i["last_event"] or i["tool"]:
                lines.append("    último evento: %s · ferramenta: %s" % (i["last_event"] or "—", i["tool"] or "—"))
            if i["reason"]:
                lines.append("    motivo: %s" % _rt.sanitize(i["reason"]))
        lines.append("(sem prompts, conversas, saídas de comandos, variáveis de ambiente, tokens ou dados de clientes)")
        return "\n".join(lines)
