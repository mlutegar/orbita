"""Motor do Brain sobre o Claude Code CLI com SESSÃO PERSISTENTE (P10.1.1).

Persistência da CONVERSA, não do processo: cada turno é um `claude --print --resume <id>` (ou `--session-id <id>` no primeiro),
com `--output-format stream-json --include-partial-messages` (streaming). O Claude Code guarda a conversa em
~/.claude/projects/<cwd>/<id>.jsonl; por isso o cwd do Brain é ESTÁVEL (workdir/<conversa>). O histórico "oficial" continua no SQLite
do Órbita: se a sessão sumir, o Órbita recria outra e reconstrói o contexto (ver service.py).

Restrições EFETIVAS (não só texto): `--tools ""`, `--strict-mcp-config` (sem MCP), `--setting-sources ""` (sem hooks/CLAUDE.md do usuário),
`--disable-slash-commands`. E o evento `init` do CLI é CONFERIDO a cada turno: se vier alguma ferramenta/MCP, o processo é morto.
"""
from __future__ import annotations

import asyncio
import logging
import json
import os
import re
import uuid
from dataclasses import dataclass, field

from .diagnostics import diagnose_exception

NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
SESSION_MISSING_RE = re.compile(r"no conversation found|session.{0,30}(not found|does not exist)|could not find session", re.I)
RESTRICTION_FAILED = "restriction_failed"


@dataclass
class TurnResult:
    ok: bool
    text: str = ""
    code: str = ""
    message: str = ""
    retryable: bool = False
    session_missing: bool = False
    session_id: str = ""
    model: str = ""
    ctx_tokens: int = 0
    compacted: bool = False
    cancelled: bool = False
    got_output: bool = False
    init: dict = field(default_factory=dict)


def new_session_id() -> str:
    return str(uuid.uuid4())


class ClaudeCliSessionEngine:
    id = "claude"
    label = "Claude Code (sessão persistente)"
    streaming = True

    def __init__(self, cmd_fn, env_fn, workdir_root, *, gate=None, classify=None, avail=None):
        self._cmd_fn, self._env_fn, self.root, self._gate, self._classify, self._avail = cmd_fn, env_fn, workdir_root, gate, classify, avail
        self.last_init = None
        self.tool_use_seen = 0
        self.active = 0                       # processos em execução (métrica)
        self._procs: dict[str, asyncio.subprocess.Process] = {}

    def available(self):
        return self._avail() if self._avail else (True, "")

    def workdir(self, brain_id: str) -> str:
        d = os.path.join(self.root, re.sub(r"[^A-Za-z0-9_-]", "_", brain_id))
        os.makedirs(d, exist_ok=True)
        return d

    def _safe_env(self) -> dict:
        """Ambiente do motor + endurecimento: sem auto-memory, sem telemetria/updates (a restricao
        real e' por argv; isto e' camada extra). Nao toca na autenticacao."""
        env = dict(self._env_fn())
        env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        env.setdefault("DISABLE_AUTOUPDATER", "1")
        env.setdefault("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC", "1")
        return env

    def argv(self, brain_id, claude_sid, resume, system, model=None, *, blocks=False):
        wd = self.workdir(brain_id)
        sysf = os.path.join(wd, "system-prompt.txt")
        with open(sysf, "w", encoding="utf-8", newline="\n") as f:
            f.write(system)
        a = [*self._cmd_fn(), "--print", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
             "--tools", "", "--permission-mode", "dontAsk", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands",
             "--append-system-prompt-file", sysf]
        if blocks:      # P10.1.6: entrada oficial por mensagens com blocos (imagem/documento em base64); continua SEM ferramentas
            a += ["--input-format", "stream-json"]
        a += ["--resume", claude_sid] if resume else ["--session-id", claude_sid]
        if model:
            a += ["--model", model]
        return a, wd

    async def cancel(self, brain_id: str) -> bool:
        p = self._procs.get(brain_id)
        if p and p.returncode is None:
            await _kill(p)
            return True
        return False

    async def stream_turn(self, *, brain_id, claude_sid, resume, system, prompt, on_delta=None, model=None, timeout=240,
                          idle_timeout=150, blocks=None) -> TurnResult:
        ok, why = self.available()
        if not ok:
            return TurnResult(False, code="unavailable", message=why or "Motor indisponível.", retryable=True)
        argv, wd = self.argv(brain_id, claude_sid, resume, system, model, blocks=bool(blocks))
        res = TurnResult(False, session_id=claude_sid)
        text_parts: list[str] = []
        final_text = None
        stderr_task = None
        proc = None
        try:
            gate = self._gate() if self._gate else _NullGate()
            async with gate:
                proc = await asyncio.create_subprocess_exec(*argv, cwd=wd, env=self._safe_env(), stdin=asyncio.subprocess.PIPE,
                                                            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                            limit=16 * 1024 * 1024, **NOWIN)
                self._procs[brain_id] = proc
                self.active += 1
                try:
                    if blocks:
                        msg = {"type": "user", "message": {"role": "user", "content": [*blocks, {"type": "text", "text": prompt}]}}
                        proc.stdin.write(await asyncio.to_thread(lambda: (json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8")))   # arquivos grandes: fora do loop
                    else:
                        proc.stdin.write(prompt.encode("utf-8"))
                    await proc.stdin.drain()
                    proc.stdin.close()
                except (BrokenPipeError, ConnectionResetError):
                    pass
                stderr_task = asyncio.create_task(proc.stderr.read())
                deadline = asyncio.get_event_loop().time() + timeout
                while True:
                    left = deadline - asyncio.get_event_loop().time()
                    if left <= 0:
                        raise asyncio.TimeoutError()
                    try:
                        line = await asyncio.wait_for(proc.stdout.readline(), min(idle_timeout, left))
                    except asyncio.TimeoutError:
                        raise
                    if not line:
                        break
                    ev = _parse(line)
                    if ev is None:
                        continue
                    t = ev.get("type")
                    if t == "system" and ev.get("subtype") == "init":
                        res.init = ev
                        self.last_init = {k: ev.get(k) for k in ("tools", "mcp_servers", "slash_commands", "model", "apiKeySource", "permissionMode")}
                        if ev.get("tools") or ev.get("mcp_servers") or ev.get("slash_commands"):
                            await _kill(proc)
                            res.code, res.message = RESTRICTION_FAILED, "Restrição de ferramentas não aplicada pelo CLI; execução abortada por segurança."
                            return res
                    elif t == "system" and ev.get("subtype") == "compact_boundary":
                        res.compacted = True
                    elif t == "stream_event":
                        d = (ev.get("event") or {})
                        if d.get("type") == "content_block_delta" and (d.get("delta") or {}).get("type") == "text_delta":
                            chunk = d["delta"].get("text") or ""
                            if chunk:
                                res.got_output = True
                                text_parts.append(chunk)
                                if on_delta:
                                    await on_delta(chunk)
                    elif t == "assistant":
                        if any(b.get("type") == "tool_use" for b in (ev.get("message") or {}).get("content") or []):
                            self.tool_use_seen += 1
                            await _kill(proc)
                            res.code, res.message = RESTRICTION_FAILED, "O motor tentou usar uma ferramenta; execução abortada por segurança."
                            return res
                    if t == "assistant" and not text_parts:
                        for b in (ev.get("message") or {}).get("content") or []:
                            if b.get("type") == "text" and b.get("text"):
                                text_parts.append(b["text"])
                                res.got_output = True
                    elif t == "result":
                        final_text = ev.get("result") if isinstance(ev.get("result"), str) else None
                        res.model = res.model or ev.get("model", "")
                        u = ev.get("usage") or {}
                        res.ctx_tokens = int(u.get("input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0))
                        res.session_id = ev.get("session_id") or claude_sid
                        if ev.get("is_error"):
                            res.message = (final_text or "")[:300]
                await asyncio.wait_for(proc.wait(), 10)
            err = (await stderr_task).decode("utf-8", "replace") if stderr_task else ""
            out_text = (final_text if final_text is not None else "".join(text_parts)).strip()
            res.text = out_text
            res.model = res.model or res.init.get("model", "")
            blob = err + "\n" + (res.message or "")
            if SESSION_MISSING_RE.search(blob) and not res.got_output:
                res.session_missing, res.code, res.message = True, "session_missing", "Sessão interna do Claude indisponível."
                return res
            if self._classify:
                cls = self._classify(proc.returncode, out_text if proc.returncode else "", err)
                if cls and not (proc.returncode == 0 and out_text):
                    res.code, res.message, res.retryable = cls["code"], cls["message"], cls["retryable"]
                    return res
            if proc.returncode != 0 or not out_text:
                res.code, res.message = "internal_error", res.message or "O motor terminou sem resposta."
                return res
            res.ok = True
            return res
        except asyncio.CancelledError:
            if proc is not None:
                await _kill(proc)
            res.cancelled, res.code = True, "cancelled"
            res.text = "".join(text_parts)
            raise
        except asyncio.TimeoutError:
            if proc is not None:
                await _kill(proc)
            res.code, res.message, res.retryable = "timeout", "O motor demorou demais para responder.", True
            res.text = "".join(text_parts)
            return res
        except Exception as e:
            res.code = "config_error" if isinstance(e, (FileNotFoundError, PermissionError)) else "internal_error"
            d = diagnose_exception(e, stage="processo do Claude", run_id="")      # P10.1.34: antes só o nome do tipo, sem rastro no log
            logging.getLogger("orbita.brain").error("Brain: falha ao conversar com o CLI (%s)\n%s", d["code"], d["traceback"])
            res.message = f"erro interno {d['code']}"
            return res
        finally:
            if proc is not None:
                self.active = max(0, self.active - 1)
                if self._procs.get(brain_id) is proc:
                    self._procs.pop(brain_id, None)
                if proc.returncode is None:
                    await _kill(proc)
            if stderr_task and not stderr_task.done():
                stderr_task.cancel()


class _NullGate:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


def _parse(line: bytes):
    try:
        ev = json.loads(line)
        return ev if isinstance(ev, dict) else None
    except ValueError:
        return None


async def _kill(proc):
    """Encerra o processo (e a árvore, no Windows) sem bloquear o loop."""
    if proc.returncode is not None:
        return
    try:
        if os.name == "nt":
            k = await asyncio.create_subprocess_exec("taskkill", "/PID", str(proc.pid), "/T", "/F", stdout=asyncio.subprocess.DEVNULL,
                                                     stderr=asyncio.subprocess.DEVNULL, **NOWIN)
            await asyncio.wait_for(k.wait(), 10)
        else:
            proc.kill()
    except Exception:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
    try:
        await asyncio.wait_for(proc.wait(), 5)
    except Exception:
        pass
