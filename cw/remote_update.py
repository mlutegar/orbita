# -*- coding: utf-8 -*-
"""Órbita P3.3 — atualização remota do Órbita pelo celular (sem segundo atualizador).

Este módulo NÃO baixa nem instala nada: quem faz isso continua sendo `cw/updater.py` (manifesto assinado ed25519, SHA256,
plataforma/arquitetura/canal, script auxiliar que fecha, instala e reabre). Aqui ficam só as peças de AUTORIZAÇÃO e COORDENAÇÃO
que tornam seguro disparar esse atualizador a partir de um navegador remoto:

  * permissão local ("Permitir atualização remota…"): habilitada UMA vez no computador, revogável, com `epoch` que invalida
    tickets e solicitações pendentes a cada nova habilitação/revogação;
  * CSRF (HMAC da sessão), ticket de reautenticação (senha digitada agora, uso único, preso à sessão/versão/SHA256/computador),
    nonce anti-replay e chave de idempotência;
  * `UpdateGate`: porta atômica entre "fila ociosa" e "instalação iniciada" (nenhuma execução nasce depois do congelamento);
  * operação persistida em disco ANTES de reiniciar e reconciliada na subida (sucesso só se a versão em execução é a do alvo);
  * auditoria (JSONL, sem segredos).

Tudo que não depende de rede/GUI é função pura e tem teste (test_p3_3_remote_update.py).
"""
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time

log = logging.getLogger("orbita.remote_update")

STATE_FILE = "orbita_remote_update.json"
AUDIT_FILE = "orbita_remote_update_audit.jsonl"
AUDIT_MAX_BYTES = 512 * 1024
TICKET_TTL = 120.0              # segundos para usar a senha digitada
NONCE_TTL = 15 * 60.0
IDEM_TTL = 24 * 3600.0
IDEM_MAX = 50
NONCE_MAX = 500
WAIT_MAX_AGE = 24 * 3600.0      # solicitação "quando terminar" expira (não instala dias depois sem ninguém ver)
STARTUP_GRACE = 45.0            # após subir, estado das execuções é "desconhecido" por este tempo

# Estados da operação (os que o celular mostra). `reconnecting` é do lado do celular (servidor fora do ar).
CHECKING, AVAILABLE, WAITING = "checking", "available", "waiting_runs"
VERIFYING_SIG, DOWNLOADING, VERIFYING_HASH = "verifying_signature", "downloading", "verifying_integrity"
INSTALLING, RESTARTING = "installing", "restarting"
DONE, FAILED, IDLE = "done", "failed", "idle"
ACTIVE_STATES = (WAITING, VERIFYING_SIG, DOWNLOADING, VERIFYING_HASH, INSTALLING, RESTARTING)
STATE_LABEL = {
    IDLE: "Sem atualização em andamento",
    CHECKING: "Buscando atualização",
    AVAILABLE: "Atualização disponível",
    WAITING: "Aguardando término das execuções",
    VERIFYING_SIG: "Verificando assinatura",
    DOWNLOADING: "Baixando",
    VERIFYING_HASH: "Verificando integridade",
    INSTALLING: "Instalando",
    RESTARTING: "Reiniciando",
    "reconnecting": "Reconectando",
    DONE: "Atualização concluída",
    FAILED: "Falha na atualização",
}


# ── persistência atômica ────────────────────────────────────────────────────────

def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path, data):
    tmp = path + ".tmp"
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


class Store:
    """Estado da atualização remota (um arquivo próprio; nunca toca nos dados do usuário)."""

    def __init__(self, data_dir, clock=time.time):
        self.data_dir = data_dir
        self.clock = clock
        self.lock = threading.RLock()
        self.path = os.path.join(data_dir, STATE_FILE)
        self.audit_path = os.path.join(data_dir, AUDIT_FILE)
        self.corrupt = False
        try:
            with open(self.path, encoding="utf-8") as f:
                json.load(f)
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.corrupt = True          # arquivo ilegível: recomeça DESLIGADO (nunca herda permissão de estado quebrado)
        self.d = _read_json(self.path)
        changed = False
        if not isinstance(self.d.get("instance_id"), str) or len(self.d["instance_id"]) < 16:
            self.d["instance_id"] = secrets.token_hex(8)
            changed = True
        if not isinstance(self.d.get("secret"), str) or len(self.d["secret"]) < 32:
            self.d["secret"] = secrets.token_hex(32)
            changed = True
        for k, default in (("enabled", False), ("epoch", ""), ("enabled_at", 0), ("op", None), ("request", None),
                           ("idem", {}), ("nonces", {}), ("devices", {}), ("history", [])):
            if k not in self.d:
                self.d[k] = default
                changed = True
        if changed:
            self.save()

    def save(self):
        with self.lock:
            try:
                _write_json(self.path, self.d)
            except OSError:
                log.exception("remote-update: não gravou o estado")

    # -- identidade/segredos
    @property
    def instance_id(self):
        return self.d["instance_id"]

    def _hmac(self, *parts):
        msg = "\x1f".join(str(p) for p in parts).encode("utf-8")
        return hmac.new(bytes.fromhex(self.d["secret"]), msg, hashlib.sha256).hexdigest()

    # -- permissão local
    @property
    def enabled(self):
        return bool(self.d.get("enabled")) and bool(self.d.get("epoch"))

    @property
    def epoch(self):
        return self.d.get("epoch") or ""

    def enable(self):
        with self.lock:
            self.d.update(enabled=True, epoch=secrets.token_hex(8), enabled_at=self.clock())
            self.d["request"] = None
            self.d["nonces"], self.d["idem"] = {}, {}
            self.save()
        self.audit("permission_enabled", actor="local")

    def disable(self):
        """Revoga: muda o epoch (tickets e pedidos pendentes deixam de valer) e apaga a solicitação agendada."""
        with self.lock:
            self.d.update(enabled=False, epoch="")
            self.d["request"] = None
            self.d["nonces"], self.d["idem"] = {}, {}
            self.save()
        self.audit("permission_revoked", actor="local")

    # -- dispositivos autorizados (reaproveita o pareamento: a identidade é a SESSÃO do dispositivo pareado, um segredo
    #    aleatório no cookie; IP, nome e user-agent são só rótulos de exibição e nunca provam nada)
    @staticmethod
    def _dkey(sid):
        return hashlib.sha256(str(sid).encode("utf-8")).hexdigest()

    def device_authorize(self, sid, uid, name="", paired_at=None):
        with self.lock:
            self.d.setdefault("devices", {})[self._dkey(sid)] = {
                "uid": int(uid), "name": str(name or "")[:80], "authorized_at": self.clock(), "last_used": 0,
                "paired_at": paired_at}
            self.save()
        self.audit("device_authorized", actor="local", device=self._dkey(sid)[:10], name=name)

    def device_authorized(self, sid, uid=None):
        if not sid or not self.enabled:
            return False
        rec = self.d.get("devices", {}).get(self._dkey(sid))
        return bool(rec) and (uid is None or rec.get("uid") == int(uid))

    def device_touch(self, sid):
        with self.lock:
            rec = self.d.get("devices", {}).get(self._dkey(sid))
            if rec:
                rec["last_used"] = self.clock()
                self.save()

    def device_revoke(self, key_or_sid):
        """Revoga um dispositivo (aceita o id público de 10+ caracteres ou a sessão). Cancela esperas dele."""
        with self.lock:
            tab = self.d.setdefault("devices", {})
            k = next((k for k in tab if k == key_or_sid or k == self._dkey(key_or_sid) or
                      (len(str(key_or_sid)) >= 10 and k.startswith(str(key_or_sid)))), None)
            if not k:
                return False
            tab.pop(k)
            req = self.d.get("request")
            if isinstance(req, dict) and self._dkey(req.get("sid", "")) == k:
                self.d["request"] = None
            self.save()
        self.audit("device_revoked", actor="local", device=k[:10])
        return True

    def devices_revoke_all(self):
        with self.lock:
            n = len(self.d.get("devices", {}))
            self.d["devices"], self.d["request"] = {}, None
            self.save()
        self.audit("devices_revoked_all", actor="local", count=n)
        return n

    def devices_list(self):
        with self.lock:
            return [{"id": k[:10], "uid": r.get("uid"), "name": r.get("name", ""), "authorized_at": r.get("authorized_at"),
                     "last_used": r.get("last_used") or None, "paired_at": r.get("paired_at")}
                    for k, r in self.d.get("devices", {}).items()]

    # -- histórico (últimos resultados)
    def history_add(self, op):
        with self.lock:
            h = self.d.setdefault("history", [])
            h[:] = [x for x in h if x.get("id") != op.get("id")]
            h.insert(0, {k: op.get(k) for k in ("id", "state", "version", "from_version", "finished_at", "error",
                                                  "message", "requested_by", "mode", "running_version")})
            del h[20:]
            self.save()

    # -- CSRF e ticket
    def csrf_token(self, sid):
        return self._hmac("csrf", sid, self.epoch)

    def csrf_ok(self, sid, token):
        return bool(sid) and bool(token) and hmac.compare_digest(self.csrf_token(sid), str(token))

    def make_ticket(self, sid, uid, version, sha256, now=None):
        now = self.clock() if now is None else now
        body = {"sid": hashlib.sha256(str(sid).encode()).hexdigest()[:24], "uid": int(uid), "inst": self.instance_id,
                "ep": self.epoch, "ver": str(version), "sha": str(sha256), "exp": int(now + TICKET_TTL),
                "jti": secrets.token_hex(8)}
        raw = json.dumps(body, sort_keys=True, separators=(",", ":"))
        return raw.encode().hex() + "." + self._hmac("ticket", raw), body["exp"]

    def check_ticket(self, ticket, sid, uid, version, sha256, now=None):
        """(ok, motivo). Uso único: o `jti` é consumido aqui (replay → recusado)."""
        now = self.clock() if now is None else now
        try:
            hexraw, mac = str(ticket).split(".", 1)
            raw = bytes.fromhex(hexraw).decode("utf-8")
            body = json.loads(raw)
        except Exception:  # noqa: BLE001
            return False, "ticket_invalid"
        if not hmac.compare_digest(self._hmac("ticket", raw), mac):
            return False, "ticket_invalid"
        if body.get("exp", 0) < now:
            return False, "ticket_expired"
        want = {"sid": hashlib.sha256(str(sid).encode()).hexdigest()[:24], "uid": int(uid), "inst": self.instance_id,
                "ep": self.epoch, "ver": str(version), "sha": str(sha256)}
        if any(body.get(k) != v for k, v in want.items()):
            return False, "ticket_mismatch"
        with self.lock:
            used = self.d.setdefault("nonces", {})
            self._prune(used, now, NONCE_MAX)
            if "t:" + body["jti"] in used:
                return False, "replay"
            used["t:" + body["jti"]] = now + NONCE_TTL
            self.save()
        return True, ""

    def use_nonce(self, nonce, now=None):
        """True se o nonce do cliente é novo (anti-replay)."""
        now = self.clock() if now is None else now
        nonce = str(nonce or "")
        if len(nonce) < 16 or len(nonce) > 128:
            return False
        with self.lock:
            used = self.d.setdefault("nonces", {})
            self._prune(used, now, NONCE_MAX)
            if "n:" + nonce in used:
                return False
            used["n:" + nonce] = now + NONCE_TTL
            self.save()
        return True

    @staticmethod
    def _prune(table, now, cap):
        for k in [k for k, exp in table.items() if not isinstance(exp, (int, float)) or exp < now]:
            table.pop(k, None)
        while len(table) > cap:
            table.pop(next(iter(table)))

    # -- idempotência
    def idem_get(self, key, fingerprint, now=None):
        """('none'|'replay'|'conflict', resposta_guardada)."""
        now = self.clock() if now is None else now
        with self.lock:
            rec = self.d.setdefault("idem", {}).get(str(key))
            if not rec or rec.get("exp", 0) < now:
                return "none", None
            return ("replay", rec["resp"]) if rec.get("fp") == fingerprint else ("conflict", None)

    def idem_put(self, key, fingerprint, resp, now=None):
        now = self.clock() if now is None else now
        with self.lock:
            tab = self.d.setdefault("idem", {})
            for k in [k for k, r in tab.items() if r.get("exp", 0) < now]:
                tab.pop(k, None)
            while len(tab) >= IDEM_MAX:
                tab.pop(next(iter(tab)))
            tab[str(key)] = {"fp": fingerprint, "resp": resp, "exp": now + IDEM_TTL}
            self.save()

    # -- operação / solicitação agendada
    def get_op(self):
        with self.lock:
            op = self.d.get("op")
            return dict(op) if isinstance(op, dict) else None

    def set_op(self, op):
        with self.lock:
            self.d["op"] = dict(op) if op else None
            self.save()

    def get_request(self):
        with self.lock:
            r = self.d.get("request")
            return dict(r) if isinstance(r, dict) else None

    def set_request(self, req):
        with self.lock:
            self.d["request"] = dict(req) if req else None
            self.save()

    # -- auditoria (sem senha, ticket, token nem cookie)
    def audit(self, event, actor="", **fields):
        rec = {"ts": int(self.clock()), "event": event, "actor": actor, "instance": self.instance_id}
        for k, v in fields.items():
            if k in ("password", "ticket", "token", "cookie", "secret"):
                continue
            rec[k] = v if isinstance(v, (int, float, bool, type(None))) else str(v)[:200]
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            try:
                if os.path.getsize(self.audit_path) > AUDIT_MAX_BYTES:
                    os.replace(self.audit_path, self.audit_path + ".1")
            except OSError:
                pass
            with open(self.audit_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError:
            log.exception("remote-update: não gravou a auditoria")
        log.info("remote-update audit: %s %s", event, {k: v for k, v in rec.items() if k not in ("ts", "instance")})

    def audit_tail(self, n=20):
        try:
            with open(self.audit_path, encoding="utf-8") as f:
                lines = f.read().splitlines()[-n:]
        except OSError:
            return []
        out = []
        for ln in lines:
            try:
                out.append(json.loads(ln))
            except ValueError:
                continue
        return out


# ── gate atômico entre fila ociosa e instalação ────────────────────────────────────

class UpdateGate:
    """Impede que uma execução nasça durante a instalação.

    `admit()` é chamado, sem nenhum `await` entre a checagem e o incremento, na entrada de toda execução (run_send*, API de
    gateway). `try_freeze()` roda a consulta de atividade e congela DENTRO do mesmo lock: ou a execução entrou antes (e a
    consulta a vê, via `admitted`) ou chega depois e é recusada. Com atividade desconhecida (exceção, estado ausente) NUNCA congela.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self.admitted = 0
        self.frozen = False
        self.reason = ""

    def admit(self):
        with self._lock:
            if self.frozen:
                return False
            self.admitted += 1
            return True

    def release(self):
        with self._lock:
            self.admitted = max(0, self.admitted - 1)

    def try_freeze(self, snapshot_fn, reason="atualização do Órbita", force=False):
        """(ok, snapshot). `snapshot_fn()` -> dict de `summarize`. Congela só se `known` e `idle`.
        `force` (só o usuário NO computador, depois de confirmar): congela mesmo com atividade, mas NUNCA com estado desconhecido."""
        with self._lock:
            if self.frozen:
                return True, None
            try:
                snap = snapshot_fn()
            except Exception:  # noqa: BLE001
                log.exception("remote-update: consulta de atividade falhou")
                return False, {"known": False, "idle": False, "reasons": ["não foi possível consultar as execuções"]}
            snap = dict(snap)
            if self.admitted:
                snap["idle"] = False
                snap.setdefault("reasons", []).append(f"{self.admitted} execução(ões) iniciando")
            if snap.get("known") and (snap.get("idle") or force):
                self.frozen, self.reason = True, reason
                return True, snap
            return False, snap

    def unfreeze(self):
        with self._lock:
            self.frozen, self.reason = False, ""


def summarize(busy_tabs, queued_blocking, queued_idle, running_tools, pending_ops, known=True, extra_reasons=(), waiting_bg=()):
    """Resumo único do que impede instalar. `known=False` => nunca instalar."""
    reasons = []
    if not known:
        reasons.append("o estado das execuções é desconhecido")
    if busy_tabs:
        reasons.append(f"{busy_tabs} aba(s) com o Claude trabalhando")
    if queued_blocking:
        reasons.append(f"{queued_blocking} prompt(s) na fila de abas em execução")
    if running_tools:
        reasons.append(f"{running_tools} ferramenta(s)/processo(s) em execução")
    if pending_ops:
        reasons.append(f"{pending_ops} operação(ões) pendente(s) (permissões, tarefas ou pipelines)")
    reasons.extend(extra_reasons)
    idle = bool(known) and not (busy_tabs or queued_blocking or running_tools or pending_ops or extra_reasons)
    return {"known": bool(known), "idle": idle, "busy_tabs": busy_tabs, "queued_blocking": queued_blocking,
            "queued_idle": queued_idle, "running_tools": running_tools, "pending_ops": pending_ops, "reasons": reasons,
            "waiting_bg": list(waiting_bg)}


# ── identificação da instância ────────────────────────────────────────────────────

def instance_kind(frozen, server, plat):
    if server:
        return "server"
    if not frozen:
        return "source"
    return "desktop" if plat in ("windows", "macos") else "unsupported_platform"


KIND_MESSAGE = {
    "server": "Esta instância é um servidor/Docker (VPS). O Órbita da VPS é atualizado pelo deploy (git pull + docker compose), "
              "nunca pelos instaladores de desktop.",
    "source": "Este Órbita roda a partir do código-fonte. Atualize pelo git (git pull) e reinicie.",
    "unsupported_platform": "A atualização automática só existe para Windows e macOS. Neste sistema, atualize manualmente.",
}


def fingerprint(*parts):
    return hashlib.sha256("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def reconcile(op, running_version, last_result, now, boot_id):
    """Destino de uma operação persistida por um processo ANTERIOR (`op["boot_id"] != boot_id`), decidido na subida.

    SUCESSO só quando a versão em execução é a do alvo: a conexão cair ou voltar não prova nada. Qualquer operação ativa
    (exceto a espera por execuções, que continua válida) de um processo que não existe mais e cuja versão não é a do alvo
    terminou sem instalar: vira falha com o motivo do auxiliar (se houver)."""
    if not op or op.get("state") not in ACTIVE_STATES or op.get("boot_id") == boot_id:
        return op, False
    target = str(op.get("version") or "")
    if target and running_version == target:
        return dict(op, state=DONE, progress=1.0, finished_at=now, running_version=running_version,
                    message=f"Órbita atualizado para {running_version}."), True
    if op.get("state") == WAITING:
        return op, False
    if isinstance(last_result, dict) and last_result.get("ok") is False and last_result.get("error"):
        err = str(last_result["error"])[:300]
    elif op.get("state") in (INSTALLING, RESTARTING):
        err = "o Órbita reiniciou mas continua na versão anterior (nada foi instalado)"
    else:
        err = "o Órbita foi encerrado durante a atualização (nada foi instalado)"
    return dict(op, state=FAILED, finished_at=now, running_version=running_version, error=err,
                message=f"A atualização para {target or 'a nova versão'} não foi concluída; "
                        f"o Órbita continua na versão {running_version}."), True


def validate_request(req, op, store_epoch, running_version, newer_fn):
    """Estado persistido da espera é coerente? (motivo | ''). Qualquer incoerência ⇒ NÃO prossegue sozinho."""
    if not isinstance(req, dict) or not isinstance(op, dict):
        return "estado persistido ausente ou ilegível"
    for k in ("id", "version", "sha256", "mode", "epoch", "sid", "uid", "at"):
        if k not in req or req[k] in (None, ""):
            return f"solicitação incompleta ({k})"
    if req["mode"] not in ("now", "when_idle") or not isinstance(req["at"], (int, float)):
        return "solicitação com valores inválidos"
    if op.get("id") != req["id"] or op.get("version") != req["version"]:
        return "operação e solicitação divergem"
    if req["epoch"] != store_epoch:
        return "a permissão foi revogada ou refeita depois da solicitação"
    try:
        if not newer_fn(req["version"], running_version):
            return "a versão pedida não é mais nova que a instalada"
    except Exception:  # noqa: BLE001
        return "versão pedida inválida"
    return ""


def _newer(a, b):
    from cw import updater as _u
    return _u.is_newer(a, b)


# ── coordenador ─────────────────────────────────────────────────────────────────────

class Coordinator:
    """Liga Store + UpdateGate + Updater. Toda dependência externa é injetada (testável sem rede/GUI/instalador).

    activity_fn() -> dict de `summarize` (levanta/devolve known=False se não souber);  quit_cb() -> fecha o Órbita;
    identity_valid_fn(req) -> bool: a sessão/admin que pediu ainda é válido (revogação de dispositivo/administrador)."""

    def __init__(self, store, updater, gate, activity_fn, quit_cb, host, kind, running_version,
                 identity_valid_fn=lambda req: True, clock=time.time, poll=2.0, boot_id=None):
        self.store, self.u, self.gate = store, updater, gate
        self.activity_fn, self.quit_cb = activity_fn, quit_cb
        self.host, self.kind, self.version = host, kind, running_version
        self.identity_valid_fn = identity_valid_fn
        self.clock, self.poll = clock, poll
        self.boot_id = boot_id or secrets.token_hex(6)
        self.started = clock()
        self._lock = threading.RLock()
        self._driver = None
        self._stop = threading.Event()

    # -- capacidade
    def supported(self):
        return self.kind == "desktop" and bool(getattr(self.u, "supported", False))

    def unsupported_reason(self):
        return "" if self.supported() else KIND_MESSAGE.get(self.kind, "Atualização automática indisponível nesta instalação.")

    # -- atividade (desconhecida logo após subir: os abas ainda estão sendo restauradas)
    def activity(self):
        if self.clock() - self.started < STARTUP_GRACE:
            return summarize(0, 0, 0, 0, 0, known=False, extra_reasons=())
        try:
            snap = self.activity_fn()
            return snap if isinstance(snap, dict) and "known" in snap else summarize(0, 0, 0, 0, 0, known=False)
        except Exception:  # noqa: BLE001
            log.exception("remote-update: consulta de atividade falhou")
            return summarize(0, 0, 0, 0, 0, known=False)

    # -- operação
    def _set(self, state, **kw):
        with self._lock:
            op = self.store.get_op() or {}
            changed = op.get("state") != state
            op.update(state=state, updated_at=self.clock(), boot_id=self.boot_id, **kw)
            op["label"] = STATE_LABEL.get(state, state)
            self.store.set_op(op)
        if changed:
            self.store.audit("state", actor="system", state=state, version=op.get("version"))
        if state in (DONE, FAILED, IDLE) and op.get("id") and (state != IDLE or op.get("message")):
            self.store.history_add(op)
        return op

    def reconcile_on_boot(self, healthy=True, health_reason=""):
        """Chamado na subida: resolve a operação deixada pelo processo anterior. Sucesso exige a versão esperada **e** um
        backend funcional (`healthy`, medido pelo chamador: banco/estado respondem)."""
        op = self.store.get_op()
        new, changed = reconcile(op, self.version, getattr(self.u, "last_result", None), self.clock(), self.boot_id)
        if changed and new.get("state") == DONE and not healthy:
            new = dict(new, state=FAILED, error=f"versão correta, mas o backend não está funcional ({health_reason or 'sem detalhe'})",
                       message=f"O Órbita está na versão {self.version}, mas não respondeu como esperado.")
        if changed:
            self.store.set_op(new)
            if new.get("state") in (DONE, FAILED):
                self.store.set_request(None)
                self.store.history_add(new)
            self.store.audit("reconciled", actor="system", state=new["state"], version=new.get("version"),
                             running=self.version, error=new.get("error", ""))
        return new

    def resume_waiting(self):
        """Reabre a espera persistida (o celular pode ter fechado; o Órbita pode ter reiniciado). Estado incoerente ⇒ cancela."""
        req, op = self.store.get_request(), self.store.get_op()
        if not req and not (op and op.get("state") == WAITING):
            return False
        if not self.store.enabled:
            why = "a permissão de atualização remota está desligada"
        elif not (op and op.get("state") == WAITING):
            why = "estado persistido incoerente (solicitação sem operação em espera)"
        else:
            why = validate_request(req, op, self.store.epoch, self.version, _newer)
            if not why and self.clock() - float(req["at"]) > WAIT_MAX_AGE:
                why = "a solicitação expirou"
        if why:
            self.store.set_request(None)
            self._set(FAILED, id=(op or {}).get("id") or "upd_x", version=(op or {}).get("version"), error=why,
                      message=f"Solicitação cancelada: {why}. Nada foi instalado.", finished_at=self.clock())
            self.store.audit("wait_dropped", actor="system", reason=why)
            return False
        self._start_driver(req)
        return True

    # -- visão para o celular
    def view(self, sid="", local=False):
        st = self.u.status()
        op = self.store.get_op()
        req = self.store.get_request()
        tgt = self.u.target() if self.supported() else None
        v = {
            "instance": {"id": self.store.instance_id, "host": self.host, "kind": self.kind, "platform": getattr(self.u, "plat", ""),
                         "arch": getattr(self.u, "arch", ""), "version": self.version, "channel": st["settings"]["channel"]},
            "supported": self.supported(), "unsupported_reason": self.unsupported_reason(),
            "enabled": self.store.enabled, "enabled_at": self.store.d.get("enabled_at") or 0,
            "version": self.version, "last_check": st.get("last_check"), "check_result": st.get("check_result"),
            "available": ({k: tgt[k] for k in ("version", "channel", "date", "notes", "size")} if tgt else None),
            "updater_state": st["state"], "updater_error": st.get("error", ""),
            "op": op, "waiting": bool(req and op and op.get("state") == WAITING),
            "request": ({k: req[k] for k in ("version", "at", "by")} if req else None),
            "activity": self.activity(),
            "csrf": self.store.csrf_token(sid) if (sid and self.store.enabled) else "",
            "device_authorized": self.store.device_authorized(sid) if sid else False,
            "devices_count": len(self.store.d.get("devices", {})),
            "history": self.store.d.get("history", [])[:10],
            "server_time": self.clock(),
        }
        if local:
            v["devices"] = self.store.devices_list()
        if op and op.get("state") in (DOWNLOADING, VERIFYING_HASH) and st["state"] in ("downloading", "verifying"):
            v["op"] = dict(op, progress=st.get("progress") if st["state"] == "downloading" else 1.0)
        return v

    # -- ações
    def check(self, actor):
        self.store.audit("check", actor=actor)
        return self.u.check(manual=True)

    def issue_ticket(self, sid, uid, actor):
        tgt = self.u.target()
        if not tgt:
            return None
        ticket, exp = self.store.make_ticket(sid, uid, tgt["version"], tgt["sha256"])
        self.store.audit("ticket_issued", actor=actor, version=tgt["version"])
        return {"ticket": ticket, "expires_at": exp, "version": tgt["version"], "host": self.host,
                "channel": tgt["channel"], "size": tgt["size"]}

    def request_install(self, ident, body):
        """(status_http, payload). `ident` = {uid, sid, email}. Nunca instala sem ticket+confirmação+nonce válidos."""
        actor = f"uid:{ident['uid']}"
        if not self.store.enabled:
            return 403, {"error": "A atualização remota está desativada neste computador.", "code": "remote_disabled"}
        if not self.supported():
            return 409, {"error": self.unsupported_reason(), "code": "unsupported", "kind": self.kind}
        if not self.store.device_authorized(ident["sid"], ident["uid"]):
            self.store.audit("install_denied", actor=actor, reason="device_not_authorized", session=ident["sid_hash"])
            return 403, {"error": "Este dispositivo não foi autorizado a atualizar o Órbita. Autorize-o no computador.",
                         "code": "device_not_authorized"}
        self.store.device_touch(ident["sid"])
        tgt = self.u.target()
        if not tgt:
            return 409, {"error": "Nenhuma atualização disponível. Busque atualizações primeiro.", "code": "no_update"}
        mode = body.get("mode")
        if mode not in ("now", "when_idle"):
            return 400, {"error": "modo inválido", "code": "bad_mode"}
        idem = str(body.get("idempotency_key") or "")
        if len(idem) < 16 or len(idem) > 128:
            return 400, {"error": "chave de idempotência ausente", "code": "idempotency_required"}
        fp = fingerprint(ident["sid_hash"], mode, body.get("confirm_version"), body.get("confirm_host"))
        kind, saved = self.store.idem_get(idem, fp)
        if kind == "replay":
            return saved["status"], dict(saved["payload"], idempotent_replay=True)
        if kind == "conflict":
            return 409, {"error": "a chave de idempotência já foi usada em outro pedido", "code": "idempotency_conflict"}
        # confirmação explícita do computador e da versão (o servidor compara com o que ELE conhece)
        if str(body.get("confirm_host") or "") != self.host or str(body.get("confirm_version") or "") != tgt["version"]:
            self.store.audit("install_denied", actor=actor, reason="confirm_mismatch", version=tgt["version"])
            return 409, {"error": "Confirme o computador e a versão exibidos.", "code": "confirm_mismatch",
                         "host": self.host, "version": tgt["version"]}
        ok, why = self.store.check_ticket(body.get("ticket"), ident["sid"], ident["uid"], tgt["version"], tgt["sha256"])
        if not ok:
            self.store.audit("install_denied", actor=actor, reason=why, version=tgt["version"])
            return (409 if why == "replay" else 403), {"error": "Confirmação de senha inválida ou expirada.", "code": why}
        if not self.store.use_nonce(body.get("nonce")):
            self.store.audit("install_denied", actor=actor, reason="replay", version=tgt["version"])
            return 409, {"error": "Requisição repetida (replay) recusada.", "code": "replay"}
        with self._lock:          # checar-e-gravar é uma operação só: dois pedidos simultâneos não criam duas esperas
            cur = self.store.get_op()
            if cur and cur.get("state") in ACTIVE_STATES:
                resp = {"error": "Já existe uma atualização em andamento.", "code": "already_active", "op": cur}
                return 409, resp
            act = self.activity()
            if mode == "now" and not (act["known"] and act["idle"]):
                self.store.audit("install_denied", actor=actor, reason="busy" if act["known"] else "unknown",
                                 version=tgt["version"])
                return 409, {"error": ("Há atividade em andamento." if act["known"] else "Não foi possível saber se há execuções ativas.")
                             + " Nada foi instalado.", "code": "busy" if act["known"] else "activity_unknown", "activity": act}
            req = {"id": "upd_" + secrets.token_hex(6), "version": tgt["version"], "sha256": tgt["sha256"], "mode": mode,
                   "epoch": self.store.epoch, "at": self.clock(), "by": ident.get("email") or actor,
                   "uid": ident["uid"], "sid": ident["sid"], "sid_hash": ident["sid_hash"]}
            self.store.set_request(req)
            self.store.set_op({"id": req["id"], "version": tgt["version"], "from_version": self.version, "mode": mode,
                               "state": WAITING if mode == "when_idle" else VERIFYING_SIG, "label": "", "progress": 0.0,
                               "started_at": self.clock(), "updated_at": self.clock(), "boot_id": self.boot_id,
                               "host": self.host, "requested_by": req["by"], "error": "", "message": ""})
            self._set(WAITING if mode == "when_idle" else VERIFYING_SIG)
            self.store.audit("install_requested", actor=actor, mode=mode, version=tgt["version"], host=self.host,
                             session=ident["sid_hash"])
            self._start_driver(req)
            payload = {"ok": True, "accepted": True, "op": self.store.get_op()}
            self.store.idem_put(idem, fp, {"status": 202, "payload": payload})
            return 202, payload

    def local_install(self, force=False):
        """Atualização iniciada NO computador (rota local antiga): mesma porta, mesma operação persistida, mesma reconciliação.
        Sem `force`, só instala ocioso. Com `force` (o usuário local confirmou interromper o trabalho) congela mesmo com atividade,
        mas estado desconhecido NUNCA instala."""
        with self._lock:
            cur = self.store.get_op()
            if cur and cur.get("state") in ACTIVE_STATES:
                return 409, {"error": "Já existe uma atualização em andamento.", "code": "already_active"}
            tgt = self.u.target()
            if not tgt:
                return 400, {"error": "nenhuma atualização disponível", "code": "no_update"}
            ok, snap = self.gate.try_freeze(self.activity, force=force)
            if not ok:
                known = bool(snap and snap.get("known"))
                return 409, {"error": "abas ocupadas" if known else "não foi possível saber se há execuções ativas",
                             "code": "busy" if known else "activity_unknown", "busy": (snap or {}).get("busy_tabs", 0),
                             "activity": snap}
            req = {"id": "upd_" + secrets.token_hex(6), "version": tgt["version"], "sha256": tgt["sha256"], "mode": "local",
                   "epoch": self.store.epoch, "at": self.clock(), "by": "local"}
            self.store.set_op({"id": req["id"], "version": tgt["version"], "from_version": self.version, "mode": "local",
                               "state": DOWNLOADING, "label": "", "progress": 0.0, "started_at": self.clock(),
                               "updated_at": self.clock(), "boot_id": self.boot_id, "host": self.host,
                               "requested_by": "local", "error": "", "message": ""})
            self._set(DOWNLOADING, progress=0.0)
            self.store.audit("install_requested", actor="local", mode="local", version=tgt["version"], force=bool(force))
        threading.Thread(target=self._install_phase, args=(req,), name="orbita-local-update", daemon=True).start()
        return 202, {"ok": True, "op": self.store.get_op()}

    def cancel(self, actor):
        """Cancela a espera. Depois que a instalação começou (congelado/baixando) não há cancelamento seguro."""
        with self._lock:
            op = self.store.get_op()
            if not op or op.get("state") != WAITING:
                return 409, {"error": "Não há solicitação aguardando para cancelar.", "code": "not_waiting"}
            self.store.set_request(None)
            self._set(IDLE, message="Solicitação cancelada.", finished_at=self.clock())
        self.store.audit("wait_cancelled", actor=actor)
        return 200, {"ok": True, "op": self.store.get_op()}

    def revoke(self):
        """Revoga a permissão: tickets/pedidos deixam de valer e uma espera em curso é encerrada (nada é instalado)."""
        op = self.store.get_op()
        self.store.disable()
        if op and op.get("state") == WAITING:
            self._set(FAILED, error="a permissão de atualização remota foi revogada", finished_at=self.clock(),
                      message="Solicitação cancelada: a permissão foi revogada. Nada foi instalado.")

    def ack(self):
        op = self.store.get_op()
        if op and op.get("state") in (DONE, FAILED, IDLE):
            self.store.set_op(None)

    # -- motor (thread própria: rede + espera + espelho do estado do atualizador)
    def _start_driver(self, req):
        with self._lock:
            if self._driver and self._driver.is_alive():
                return
            self._driver = threading.Thread(target=self._drive, args=(req,), name="orbita-remote-update", daemon=True)
            self._driver.start()

    def _fail(self, msg, unfreeze=True):
        if unfreeze:
            self.gate.unfreeze()
        self.store.set_request(None)
        self._set(FAILED, error=msg, finished_at=self.clock(),
                  message=f"{msg}. O Órbita continua na versão {self.version}; nada foi instalado.")
        self.store.audit("install_failed", actor="system", error=msg)

    def _still_authorized(self, req):
        cur = self.store.get_request()
        if not cur or cur.get("id") != req["id"]:
            return False, "solicitação cancelada"
        if not self.store.enabled or cur.get("epoch") != self.store.epoch:
            return False, "a permissão de atualização remota foi revogada"
        if cur.get("mode") != "local" and not self.store.device_authorized(cur.get("sid"), cur.get("uid")):
            return False, "o dispositivo que pediu perdeu a autorização"
        if self.clock() - float(cur.get("at", 0)) > WAIT_MAX_AGE:
            return False, "a solicitação expirou"
        try:
            if not self.identity_valid_fn(cur):
                return False, "o dispositivo/administrador que pediu não está mais autorizado"
        except Exception:  # noqa: BLE001
            return False, "não foi possível validar o dispositivo que pediu"
        return True, ""

    def _revalidate(self, req):
        """Verifica a assinatura do manifesto AGORA e confirma que o alvo é exatamente o que foi confirmado."""
        self._set(VERIFYING_SIG)
        self.u.check(manual=False)
        tgt = self.u.target()
        cr = self.u.check_result or {}
        if cr.get("kind") == "error" or not tgt:
            return False, cr.get("message") or "não foi possível verificar o manifesto assinado"
        if tgt["version"] != req["version"] or tgt["sha256"] != req["sha256"]:
            return False, "o instalador oficial mudou desde a confirmação; confirme de novo"
        return True, ""

    def _drive(self, req):
        try:
            self._drive_inner(req)
        except Exception as e:  # noqa: BLE001
            log.exception("remote-update: falha inesperada")
            self._fail(f"falha inesperada ({type(e).__name__})")

    def _drive_inner(self, req):
        # 1. espera (quando pedido) até a fila realmente ficar ociosa, sempre revalidando autorização
        while True:
            if self._stop.is_set():
                return
            ok, why = self._still_authorized(req)
            if not ok:
                if self.store.get_request() is None and why == "solicitação cancelada":
                    return                      # cancelamento já gravou o estado
                self._fail(why, unfreeze=False)
                return
            act = self.activity()
            if act["known"] and act["idle"]:
                good, why = self._revalidate(req)           # rede: assinatura do manifesto + alvo
                if not good:
                    self._fail(why, unfreeze=False)
                    return
                frozen, snap = self.gate.try_freeze(self.activity)
                if frozen:
                    break
                act = snap or act
            if req["mode"] == "now":
                self._fail("uma execução começou antes da instalação" if act.get("known") else
                           "não foi possível saber se há execuções ativas", unfreeze=False)
                return
            if (self.store.get_op() or {}).get("state") != WAITING:
                self._set(WAITING)
            time.sleep(self.poll)
        self._install_phase(req)

    def _install_phase(self, req):
        """Gate JÁ congelado: entrega ao atualizador existente e espelha o estado real."""
        self.store.audit("install_started", actor="system", version=req["version"])
        try:
            self._set(DOWNLOADING, progress=0.0)
            self.u.install(self._quit_persisting, expect_version=req["version"], expect_sha256=req["sha256"])
        except Exception as e:  # noqa: BLE001
            self._fail(str(e) or type(e).__name__)
            return
        # 3. espelha o estado real do atualizador (nada de progresso simulado)
        last = None
        while True:
            st = self.u.status()["state"]
            if st != last:
                last = st
                if st == "downloading":
                    self._set(DOWNLOADING)
                elif st == "verifying":
                    self._set(VERIFYING_HASH, progress=1.0)
                elif st in ("preparing",):
                    self._set(INSTALLING, progress=1.0)
                elif st == "closing":
                    self._set(RESTARTING, progress=1.0)
                elif st == "error":
                    self._fail(self.u.status().get("error") or "falha na atualização")
                    return
                elif st == "idle":
                    self._fail("o atualizador voltou ao repouso sem instalar")
                    return
            time.sleep(0.3)

    def _quit_persisting(self):
        """O estado `restarting` é gravado em disco ANTES de fechar o Órbita (o processo novo o reconcilia)."""
        self._set(RESTARTING, progress=1.0, restart_at=self.clock())
        self.store.audit("restarting", actor="system", version=(self.store.get_op() or {}).get("version"))
        self.quit_cb()

    def stop(self):
        self._stop.set()
