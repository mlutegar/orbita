# -*- coding: utf-8 -*-
"""Brain-P1b: gateway de AGENTES com ferramentas (POST /api/v1/agents/run).

Modelo escolhido ("ferramentas executadas pelo consumidor", client-side tool use):
  * o consumidor (ex.: ERP) cadastra ANTES, por integração, o catálogo de ferramentas (nome, descrição,
    JSON Schema). O Órbita nunca recebe URL de MCP do consumidor, então não há SSRF, DNS rebinding nem
    exposição do MCP privado do ERP;
  * o Órbita roda o agente com o Claude Agent SDK, expondo ao modelo SÓ essas ferramentas, por um
    servidor MCP *em processo* (create_sdk_mcp_server). Ferramentas nativas (Bash, Read, Write...)
    ficam desligadas (`tools=[]`), sem settings/hooks/plugins do host (`setting_sources=[]`);
  * quando o modelo chama uma ferramenta, a execução PAUSA e a API devolve `status:"requires_action"`
    com as chamadas pendentes. O consumidor executa (com as próprias permissões e confirmações de
    escrita) e devolve os resultados em `/runs/{id}/tool-results`; o Órbita retoma o agente.

Este módulo não importa claude_web (testável isolado) e não conhece nenhum ERP.
"""
import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import tempfile
import time

from cw import gateway_errors as _gwe

log = logging.getLogger("orbita.agents")

TOOL_SERVER = "tools"                      # nome do servidor MCP em processo (mcp__tools__<nome>)
_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_ID_RE = re.compile(r"^[A-Za-z0-9._:\-]{1,128}$")
KEY_PREFIX = "orb_agt_"

# Limites padrão (cada integração pode reduzir/ajustar dentro do TETO).
DEFAULT_LIMITS = {
    "max_turns": 8,               # voltas modelo<->ferramentas
    "max_tool_calls": 12,         # chamadas de ferramenta por execução
    "concurrency": 2,             # execuções simultâneas por integração
    "timeout_s": 180,             # tempo total de uma execução (modelo + espera das ferramentas)
    "tool_wait_s": 120,           # quanto o Órbita espera o consumidor devolver resultados
    "message_chars": 20000,
    "tool_result_chars": 20000,
    "max_sessions": 200,          # conversas (sessões) guardadas por integração
    "session_ttl_s": 86400,       # inatividade antes da conversa expirar
    "wait_s": 100,                # quanto cada requisição HTTP fica aberta esperando
}
CEILING = {"max_turns": 25, "max_tool_calls": 50, "concurrency": 8, "timeout_s": 600, "tool_wait_s": 300,
           "message_chars": 50000, "tool_result_chars": 100000, "max_sessions": 2000,
           "session_ttl_s": 7 * 86400, "wait_s": 280}

# código -> (HTTP, retryable, mensagem). Os de provedor vêm de gateway_errors (limite, auth, rede...).
AGENT_ERRORS = {
    "bad_request":          (400, False, "Requisição inválida."),
    "unauthorized":         (401, False, "Credencial da integração ausente ou inválida."),
    "integration_inactive": (403, False, "Integração desativada."),
    "model_not_allowed":    (403, False, "Modelo não autorizado para esta integração."),
    "tool_not_allowed":     (403, False, "Ferramenta não autorizada para esta integração."),
    "run_not_found":        (404, True,  "Execução inexistente ou expirada. Inicie uma nova execução."),
    "run_conflict":         (409, False, "A execução não está aguardando este resultado."),
    "too_large":            (413, False, "Mensagem ou resultado acima do limite da integração."),
    "limit_exceeded":       (422, False, "Limite de turnos ou de chamadas de ferramenta atingido."),
    "busy":                 (429, True,  "Limite de execuções simultâneas da integração atingido."),
    "cancelled":            (499, False, "Execução cancelada."),
    "tool_timeout":         (504, False, "O consumidor não devolveu o resultado da ferramenta a tempo."),
    "tool_failed":          (502, False, "Uma ferramenta falhou e o agente não conseguiu concluir."),
    "integration_unavailable": (503, True, "Integração indisponível agora."),
}


def error_info(code):
    """(http, retryable, mensagem) para qualquer código (agente ou provedor)."""
    if code in AGENT_ERRORS:
        return AGENT_ERRORS[code]
    if code in _gwe.CATEGORIES:
        return _gwe.CATEGORIES[code]
    return _gwe.CATEGORIES["internal_error"]


def err(code, retry_after_s=None):
    http, retryable, msg = error_info(code)
    e = {"code": code, "message": msg, "retryable": bool(retryable), "http": http}
    if retry_after_s:
        e["retry_after_s"] = int(retry_after_s)
    return e


def _clamp(limits):
    out = dict(DEFAULT_LIMITS)
    for k, v in (limits or {}).items():
        if k in out and isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            out[k] = int(min(v, CEILING[k]))
    return out


def hash_key(key: str) -> str:
    return hashlib.sha256((key or "").encode("utf-8")).hexdigest()


# ── cadastro de integrações ──────────────────────────────────────────────────────────────
class Registry:
    """Integrações em JSON (DATA_DIR/agent_integrations.json). Guarda só o HASH da chave."""

    def __init__(self, path):
        self.path = path
        self._data = {"integrations": {}}
        self._mtime = None
        self._load()

    def _load(self):
        try:
            st = os.stat(self.path)
        except OSError:
            self._data, self._mtime = {"integrations": {}}, None
            return
        if self._mtime == st.st_mtime:
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and isinstance(d.get("integrations"), dict):
                self._data, self._mtime = d, st.st_mtime
        except Exception:
            log.warning("cadastro de integracoes ilegivel; mantendo o anterior")

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, self.path)
        self._mtime = os.stat(self.path).st_mtime

    def reload(self):
        self._load()

    def get(self, iid):
        self._load()
        return self._data["integrations"].get(iid)

    def all(self):
        self._load()
        return dict(self._data["integrations"])

    def authenticate(self, presented: str):
        """Integração dona da chave (comparação em tempo constante) ou None. NUNCA usa o token legado."""
        if not presented or not presented.startswith(KEY_PREFIX):
            return None
        self._load()
        h = hash_key(presented)
        found = None
        for iid, it in self._data["integrations"].items():       # percorre tudo: tempo não revela a posição
            if hmac.compare_digest(h, it.get("key_hash", "")):
                found = it
        return found

    def create(self, iid, name, models, tools, limits=None, active=True):
        """Cria a integração e devolve (integração, chave_em_claro). A chave só existe agora."""
        if not _ID_RE.match(iid or ""):
            raise ValueError("id inválido")
        self._load()
        if iid in self._data["integrations"]:
            raise ValueError("integração já existe")
        key = KEY_PREFIX + secrets.token_urlsafe(32)
        it = {"id": iid, "name": name or iid, "active": bool(active), "key_hash": hash_key(key),
              "models": list(models or []), "tools": validate_catalog(tools), "limits": _clamp(limits),
              "created": int(time.time())}
        self._data["integrations"][iid] = it
        self._save()
        return it, key

    def set_active(self, iid, active):
        it = self.get(iid)
        if not it:
            raise KeyError(iid)
        it["active"] = bool(active)
        self._save()

    def rotate_key(self, iid):
        it = self.get(iid)
        if not it:
            raise KeyError(iid)
        key = KEY_PREFIX + secrets.token_urlsafe(32)
        it["key_hash"] = hash_key(key)
        self._save()
        return key

    def set_tools(self, iid, tools):
        it = self.get(iid)
        if not it:
            raise KeyError(iid)
        it["tools"] = validate_catalog(tools)
        self._save()


def validate_catalog(tools):
    """Catálogo: lista de {name, description, input_schema, write?}. Rejeita nomes/esquemas inválidos."""
    out = {}
    items = tools.values() if isinstance(tools, dict) else (tools or [])
    for t in items:
        n = (t or {}).get("name", "")
        if not _NAME_RE.match(n or ""):
            raise ValueError(f"nome de ferramenta inválido: {n!r}")
        sch = t.get("input_schema") or {"type": "object", "properties": {}}
        if not isinstance(sch, dict) or sch.get("type") != "object":
            raise ValueError(f"input_schema de {n} precisa ser um objeto JSON Schema (type=object)")
        if len(json.dumps(sch)) > 20000:
            raise ValueError(f"input_schema de {n} grande demais")
        out[n] = {"name": n, "description": str(t.get("description") or n)[:1000], "input_schema": sch,
                  "write": bool(t.get("write", False))}
    return out


# ── execução ─────────────────────────────────────────────────────────────────────────────
class Run:
    def __init__(self, rid, integ, user_ref, conv_id, model, limits, request_id):
        self.id = rid
        self.integ_id = integ["id"]
        self.user_ref = user_ref
        self.conv_id = conv_id
        self.model = model
        self.limits = limits
        self.request_id = request_id
        self.status = "running"           # running | requires_action | completed | failed | cancelled
        self.response = None
        self.error = None
        self.session_id = None
        self.turns = 0
        self.tools_used = []              # [{name, ok, ms}] (sem argumentos nem resultados)
        self.pending = {}                 # call_id -> {name, input, fut}
        self.seen_calls = set()
        self.t0 = time.monotonic()
        self.deadline = self.t0 + limits["timeout_s"]
        self.changed = asyncio.Event()
        self.task = None
        self.handlers = {}
        self.touched = time.monotonic()
        self.system = ""
        self.resume = None

    def _set(self, status):
        self.status = status
        self.touched = time.monotonic()
        self.changed.set()

    def snapshot(self):
        d = {"run_id": self.id, "status": self.status, "request_id": self.request_id,
             "conversation_id": self.conv_id, "duration_ms": round((time.monotonic() - self.t0) * 1000),
             "turns": self.turns, "tools_used": list(self.tools_used)}
        if self.status == "requires_action":
            d["pending_tool_calls"] = [{"call_id": cid, "name": p["name"], "input": p["input"]}
                                       for cid, p in self.pending.items() if not p["fut"].done()]
        if self.status == "completed":
            d["response"] = self.response
        if self.error:
            d["error"] = {k: v for k, v in self.error.items() if k != "http"}
        return d


def _text_of(msg):
    parts = []
    for b in getattr(msg, "content", None) or []:
        t = getattr(b, "text", None)
        if isinstance(t, str):
            parts.append(t)
    return "".join(parts)


class SessionStore:
    """(integração, user_ref, conversation_id) -> session_id do SDK. Isolamento: a chave inclui o dono."""

    def __init__(self, path):
        self.path = path
        self._d = {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                self._d = json.load(f)
        except Exception:
            self._d = {}

    @staticmethod
    def key(integ_id, user_ref, conv_id):
        return hashlib.sha256(f"{integ_id}\x00{user_ref}\x00{conv_id}".encode()).hexdigest()

    def get(self, integ_id, user_ref, conv_id, ttl):
        e = self._d.get(self.key(integ_id, user_ref, conv_id))
        if not e or time.time() - e["t"] > ttl:
            return None
        return e["sid"]

    def put(self, integ_id, user_ref, conv_id, sid, max_n):
        self._d[self.key(integ_id, user_ref, conv_id)] = {"sid": sid, "t": time.time(), "i": integ_id}
        mine = sorted((k for k, v in self._d.items() if v.get("i") == integ_id), key=lambda k: self._d[k]["t"])
        for k in mine[:-max_n] if len(mine) > max_n else []:
            self._d.pop(k, None)
        self._save()

    def drop(self, integ_id, user_ref, conv_id):
        self._d.pop(self.key(integ_id, user_ref, conv_id), None)
        self._save()

    def _save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._d, f)
            os.replace(tmp, self.path)
        except OSError:
            log.warning("nao consegui gravar sessoes de agentes")


class AgentGateway:
    """Orquestra execuções. `client_factory(options, run)` devolve o cliente do SDK (injetável nos testes);
    `env_fn()` entrega o ambiente de autenticação Anthropic (cw/anthropic_auth, P1)."""

    def __init__(self, data_dir, env_fn=None, cli_kwargs_fn=None, client_factory=None, model_resolver=None):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.registry = Registry(os.path.join(data_dir, "agent_integrations.json"))
        self.sessions = SessionStore(os.path.join(data_dir, "agent_sessions.json"))
        self.env_fn = env_fn or (lambda: {})
        self.cli_kwargs_fn = cli_kwargs_fn or (lambda: {})
        self.client_factory = client_factory
        self.model_resolver = model_resolver or (lambda m: (m, None))   # (modelo, erro)
        self.runs = {}
        self._active = {}

    # ---- utilidades ----
    def _cwd_for(self, integ_id):
        """Diretório VAZIO e próprio da integração: o agente não enxerga repositórios nem arquivos do host."""
        p = os.path.join(self.data_dir, "agent_cwd", hashlib.sha256(integ_id.encode()).hexdigest()[:16])
        os.makedirs(p, exist_ok=True)
        return p

    def _gc(self):
        now = time.monotonic()
        for rid, r in list(self.runs.items()):
            if r.status in ("completed", "failed", "cancelled") and now - r.touched > 600:
                self.runs.pop(rid, None)

    def _owned(self, integ, rid):
        r = self.runs.get(rid)
        return r if r and r.integ_id == integ["id"] else None      # run de outro projeto = "não existe"

    # ---- opções do SDK (superfície de segurança) ----
    def build_options(self, run, integ, tool_names):
        from claude_agent_sdk import ClaudeAgentOptions, PermissionResultAllow, PermissionResultDeny, create_sdk_mcp_server, tool
        catalog = integ["tools"]
        sdk_tools, handlers = [], {}
        for n in tool_names:
            spec = catalog[n]

            def make(name):
                async def handler(args):
                    return await self._call_tool(run, name, args)
                return handler
            h = make(n)
            handlers[n] = h
            sdk_tools.append(tool(n, spec["description"], spec["input_schema"])(h))
        run.handlers = handlers
        allowed = [f"mcp__{TOOL_SERVER}__{n}" for n in tool_names]

        async def can_use_tool(name, tool_input, ctx=None):          # defesa em profundidade
            if name in allowed:
                return PermissionResultAllow()
            return PermissionResultDeny(message="Ferramenta não autorizada.")

        server = create_sdk_mcp_server(TOOL_SERVER, tools=sdk_tools)
        kw = dict(self.cli_kwargs_fn())
        env = dict(kw.pop("env", None) or self.env_fn() or {})
        env.setdefault("CLAUDE_CODE_DISABLE_AUTO_MEMORY", "1")
        opts = ClaudeAgentOptions(
            tools=[],                                  # nenhuma ferramenta nativa (Bash, Read, Edit, Web...)
            allowed_tools=allowed,
            disallowed_tools=["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch", "WebSearch",
                              "Task", "NotebookEdit", "KillShell", "BashOutput"],
            mcp_servers={TOOL_SERVER: server},
            strict_mcp_config=True,                    # ignora qualquer outro MCP do host
            setting_sources=[],                        # sem settings/hooks/plugins/CLAUDE.md do host
            permission_mode="default",
            can_use_tool=can_use_tool,
            max_turns=run.limits["max_turns"],
            model=run.model,
            system_prompt=run.system or "",
            cwd=self._cwd_for(run.integ_id),
            env=env,
            extra_args={"disable-slash-commands": None},
            **kw)
        if run.resume:
            opts.resume = run.resume
        return opts

    # ---- ferramenta chamada pelo modelo ----
    async def _call_tool(self, run, name, args):
        if run.status == "cancelled":
            return {"content": [{"type": "text", "text": "Execução cancelada."}], "is_error": True}
        if len(run.tools_used) + len(run.pending) >= run.limits["max_tool_calls"]:
            run.error = err("limit_exceeded")
            return {"content": [{"type": "text", "text": "Limite de chamadas de ferramenta atingido."}], "is_error": True}
        cid = "call_" + secrets.token_hex(8)
        fut = asyncio.get_running_loop().create_future()
        run.pending[cid] = {"name": name, "input": args if isinstance(args, dict) else {}, "fut": fut, "t": time.monotonic()}
        run._set("requires_action")
        try:
            remaining = max(1.0, min(run.limits["tool_wait_s"], run.deadline - time.monotonic()))
            res = await asyncio.wait_for(fut, timeout=remaining)
        except asyncio.TimeoutError:
            run.error = err("tool_timeout")
            run.tools_used.append({"name": name, "ok": False, "ms": round((time.monotonic() - run.pending[cid]["t"]) * 1000)})
            run.pending.pop(cid, None)
            raise
        p = run.pending.pop(cid, None)
        run.tools_used.append({"name": name, "ok": not res["is_error"],
                               "ms": round((time.monotonic() - (p or {"t": time.monotonic()})["t"]) * 1000)})
        run._set("running")
        return {"content": [{"type": "text", "text": res["text"]}], "is_error": res["is_error"]}

    # ---- laço do agente ----
    async def _drive(self, run, integ, tool_names, message):
        try:
            opts = self.build_options(run, integ, tool_names)
            factory = self.client_factory or _default_client
            text_parts = []
            async def consume():
                async with factory(opts, run) as client:
                    await client.query(message)
                    async for msg in client.receive_response():
                        if run.status == "cancelled":
                            break
                        sid = getattr(msg, "session_id", None)
                        if sid:
                            run.session_id = sid
                        kind = type(msg).__name__
                        if kind == "AssistantMessage":
                            run.turns += 1
                            t = _text_of(msg)
                            if t:
                                text_parts.append(t)
                        elif kind == "ResultMessage":
                            run.turns = getattr(msg, "num_turns", None) or run.turns
                            if getattr(msg, "is_error", False):
                                c = _gwe.classify(1, getattr(msg, "result", "") or "", "")
                                if (getattr(msg, "subtype", "") or "") == "error_max_turns":
                                    run.error = run.error or err("limit_exceeded")
                                elif not run.error:
                                    run.error = err(c["code"] if c else "internal_error", (c or {}).get("retry_after_s"))
                            else:
                                final = (getattr(msg, "result", None) or "".join(text_parts)).strip()
                                if final:
                                    run.response = final
                            break

            await asyncio.wait_for(consume(), timeout=max(0.5, run.deadline - time.monotonic()))
            if run.status == "cancelled":
                return
            if run.error:
                run._set("failed")
            elif not run.response:
                run.error = err("empty_response")
                run._set("failed")
            else:
                if run.session_id and run.conv_id:
                    self.sessions.put(run.integ_id, run.user_ref, run.conv_id, run.session_id,
                                      integ["limits"]["max_sessions"])
                run._set("completed")
        except asyncio.TimeoutError:
            run.error = run.error if (run.error and run.error["code"] == "tool_timeout") else err("timeout")
            run._set("failed")
        except asyncio.CancelledError:
            if run.status != "cancelled":
                run.error = err("cancelled")
                run._set("cancelled")
            raise
        except Exception as e:                                           # classificação segura, sem texto cru
            stderr = getattr(e, "stderr", "") or ""
            c = _gwe.classify(getattr(e, "exit_code", 1) or 1, "", str(stderr) + " " + type(e).__name__ + " " + str(e)[:300])
            run.error = run.error or err(c["code"] if c else "internal_error", (c or {}).get("retry_after_s"))
            log.warning("agent run=%s falhou code=%s tipo=%s detalhe=%s", run.request_id, run.error["code"],
                        type(e).__name__, _gwe.log_detail(c, str(stderr)) if c else "-")
            if run.conv_id and run.resume:
                self.sessions.drop(run.integ_id, run.user_ref, run.conv_id)
            run._set("failed")
        finally:
            for p in run.pending.values():
                if not p["fut"].done():
                    p["fut"].cancel()
            run.pending.clear()
            self._active[integ["id"]] = max(0, self._active.get(integ["id"], 1) - 1)

    # ---- API (retornam (http, corpo)) ----
    def _fail(self, code, request_id, **extra):
        e = err(code)
        body = {"ok": False, "request_id": request_id, "error": {k: v for k, v in e.items() if k != "http"}}
        body.update(extra)
        return e["http"], body

    def _result(self, run):
        snap = run.snapshot()
        if run.status == "failed" or run.status == "cancelled":
            http = (run.error or err("internal_error"))["http"]
            snap["ok"] = False
            return http, snap
        snap["ok"] = True
        return 200, snap

    async def _wait(self, run, wait_s):
        end = time.monotonic() + wait_s
        while True:
            if run.status in ("completed", "failed", "cancelled"):
                return
            if run.status == "requires_action" and any(not p["fut"].done() for p in run.pending.values()):
                return
            left = end - time.monotonic()
            if left <= 0:
                return
            run.changed.clear()
            if run.status in ("completed", "failed", "cancelled") or (
                    run.status == "requires_action" and any(not p["fut"].done() for p in run.pending.values())):
                return
            try:
                await asyncio.wait_for(run.changed.wait(), timeout=min(left, 1.0))
            except asyncio.TimeoutError:
                pass

    async def start(self, integ, body):
        rid_req = _gwe.new_request_id()
        self._gc()
        if not isinstance(body, dict):
            return self._fail("bad_request", rid_req)
        if not integ.get("active"):
            return self._fail("integration_inactive", rid_req)
        lim = _clamp(integ.get("limits"))
        msg = body.get("message")
        user_ref = body.get("user_ref")
        conv = body.get("conversation_id")
        if not isinstance(msg, str) or not msg.strip() or not isinstance(user_ref, str) or not _ID_RE.match(user_ref):
            return self._fail("bad_request", rid_req)
        if conv is not None and (not isinstance(conv, str) or not _ID_RE.match(conv)):
            return self._fail("bad_request", rid_req)
        system = body.get("system") or ""
        if not isinstance(system, str) or len(system) > 50000:
            return self._fail("bad_request", rid_req)
        if len(msg) > lim["message_chars"]:
            return self._fail("too_large", rid_req)
        # modelo: só os autorizados da integração
        raw_model = body.get("model") or (integ.get("models") or [""])[0]
        allowed_models = integ.get("models") or []
        if allowed_models and raw_model not in allowed_models:
            return self._fail("model_not_allowed", rid_req)
        model, bad = self.model_resolver(raw_model)
        if bad:
            return self._fail("model_unavailable", rid_req)
        # ferramentas: subconjunto do catálogo
        catalog = integ.get("tools") or {}
        want = body.get("tools")
        allow_write = body.get("allow_write", True)
        if want is None:
            names = [n for n, t in catalog.items() if allow_write or not t.get("write")]
        else:
            if not isinstance(want, list) or any(not isinstance(n, str) for n in want):
                return self._fail("bad_request", rid_req)
            bad_t = [n for n in want if n not in catalog]
            if bad_t:
                return self._fail("tool_not_allowed", rid_req, rejected=sorted(set(bad_t))[:10])
            names = [n for n in dict.fromkeys(want) if allow_write or not catalog[n].get("write")]
        # limites por requisição só podem REDUZIR
        for k in ("max_turns", "max_tool_calls"):
            v = body.get(k)
            if isinstance(v, int) and not isinstance(v, bool) and v > 0:
                lim[k] = min(lim[k], v)
        if isinstance(body.get("timeout"), (int, float)) and body["timeout"] > 0:
            lim["timeout_s"] = int(min(lim["timeout_s"], body["timeout"]))
        if self._active.get(integ["id"], 0) >= lim["concurrency"]:
            return self._fail("busy", rid_req)
        run = Run("run_" + secrets.token_hex(12), integ, user_ref, conv, model, lim, rid_req)
        run.system = system
        run.resume = self.sessions.get(integ["id"], user_ref, conv, lim["session_ttl_s"]) if conv else None
        self.runs[run.id] = run
        self._active[integ["id"]] = self._active.get(integ["id"], 0) + 1
        run.task = asyncio.create_task(self._drive(run, integ, names, msg))
        log.info("agent start req=%s integ=%s model=%s tools=%d resume=%s", rid_req, integ["id"], model, len(names), bool(run.resume))
        await self._wait(run, min(lim["wait_s"], lim["timeout_s"] + 1))
        return self._result(run)

    async def tool_results(self, integ, run_id, body):
        rid_req = _gwe.new_request_id()
        run = self._owned(integ, run_id)
        if not run:
            return self._fail("run_not_found", rid_req)
        res = (body or {}).get("results") if isinstance(body, dict) else None
        if not isinstance(res, list) or not res:
            return self._fail("bad_request", rid_req)
        lim = run.limits
        parsed = []
        for r in res:
            cid = (r or {}).get("call_id") if isinstance(r, dict) else None
            content = r.get("content") if isinstance(r, dict) else None
            if not isinstance(cid, str) or not isinstance(content, str):
                return self._fail("bad_request", rid_req)
            if len(content) > lim["tool_result_chars"]:
                return self._fail("too_large", rid_req)
            p = run.pending.get(cid)
            if not p or p["fut"].done() or cid in run.seen_calls:      # replay / duplicata / chamada alheia
                return self._fail("run_conflict", rid_req)
            parsed.append((cid, p, content, bool(r.get("is_error", False))))
        if len({c for c, *_ in parsed}) != len(parsed):
            return self._fail("run_conflict", rid_req)
        for cid, p, content, is_err in parsed:
            run.seen_calls.add(cid)
            p["fut"].set_result({"text": content, "is_error": is_err})
        run.touched = time.monotonic()
        await asyncio.sleep(0)
        await self._wait(run, lim["wait_s"])
        return self._result(run)

    def get(self, integ, run_id):
        rid_req = _gwe.new_request_id()
        run = self._owned(integ, run_id)
        if not run:
            return self._fail("run_not_found", rid_req)
        return self._result(run)

    async def cancel(self, integ, run_id):
        rid_req = _gwe.new_request_id()
        run = self._owned(integ, run_id)
        if not run:
            return self._fail("run_not_found", rid_req)
        if run.status in ("completed", "failed", "cancelled"):
            return self._result(run)
        run.error = err("cancelled")
        run._set("cancelled")
        for p in run.pending.values():
            if not p["fut"].done():
                p["fut"].cancel()
        if run.task and not run.task.done():
            run.task.cancel()
            try:
                await run.task
            except BaseException:
                pass
        return self._result(run)

    async def shutdown(self):
        for r in list(self.runs.values()):
            if r.task and not r.task.done():
                r.task.cancel()


def _default_client(opts, run):
    from claude_agent_sdk import ClaudeSDKClient
    return ClaudeSDKClient(options=opts)


def bearer(request_headers) -> str:
    """Credencial SÓ pelo cabeçalho Authorization: Bearer (nunca na URL, para não vazar em logs)."""
    h = request_headers.get("authorization", "") if request_headers else ""
    return h[7:].strip() if h.lower().startswith("bearer ") else ""
