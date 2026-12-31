"""Tarefas em segundo plano do Claude (Bash com run_in_background, Monitor, subagentes) — P33.

O Claude Agent SDK expõe (mensagens SystemMessage, campo `subtype` + `data`):
  task_started       task_id, description, tool_use_id, task_type ("local_bash", ...)
  task_progress      task_id, description, usage{total_tokens,tool_uses,duration_ms}, last_tool_name
  task_updated       task_id, patch{status, end_time}
  task_notification  task_id, status (completed|failed|stopped), output_file, summary
                     ("Background command "X" completed (exit code 0)"), tool_use_id
e o resultado da ferramenta Bash traz o arquivo de saída ao vivo:
  "Command running in background with ID: <id>. Output is being written to: <caminho>. ..."
Parar uma tarefa: ClaudeSDKClient.stop_task(task_id) (depois chega task_notification "stopped").

Este módulo não depende do SDK nem do servidor: recebe mensagens (ou objetos com .subtype/.data)
e devolve eventos prontos para o SSE, o que permite testar com um SDK simulado.
"""
import os
import re
import time

WAIT_TOOLS = {"BashOutput", "TaskOutput", "Monitor", "Sleep"}
_OUT_RE = re.compile(r"Output is being written to:\s*(.+?\.output)\b", re.I)
_EXIT_RE = re.compile(r"exit code\s+(-?\d+)", re.I)
OUTPUT_TAIL_BYTES = 24_000
KEEP_FINISHED = 20

STATUS_LABEL = {"running": "Rodando", "completed": "Concluída", "failed": "Falhou", "stopped": "Parada",
                "lost": "Órfã (processo encerrado)"}


def summarize_command(cmd, limit=70):
    s = " ".join((cmd or "").split())
    return s if len(s) <= limit else s[: limit - 1] + "…"


def command_label(cmd, limit=70):
    """Rótulo de uma linha para um comando: 1ª linha, cortada antes de um heredoc (`cat <<EOF`)."""
    lines = [l.strip() for l in (cmd or "").splitlines() if l.strip()]
    first = lines[0] if lines else ""
    first = re.split(r"\s*<<-?\s*['\"]?\w", first, maxsplit=1)[0] or first
    return summarize_command(first, limit)


def parse_output_path(text):
    m = _OUT_RE.search(text or "")
    return m.group(1).strip() if m else None


def parse_exit_code(summary):
    m = _EXIT_RE.search(summary or "")
    return int(m.group(1)) if m else None


def tail_file(path, offset=None, max_bytes=OUTPUT_TAIL_BYTES):
    """Lê a saída de uma tarefa. offset=None -> últimos max_bytes; offset=N -> o que foi acrescentado.

    Devolve {"text", "size", "reset"}; `reset` indica que o cliente deve substituir o texto
    (arquivo recomeçou/encolheu ou é a primeira leitura truncada). Nunca levanta exceção.
    """
    try:
        size = os.path.getsize(path)
    except OSError:
        return {"text": "", "size": 0, "reset": offset is not None}
    reset = False
    if offset is None or offset > size:
        start = max(0, size - max_bytes)
        reset = True
    else:
        start = max(offset, size - max_bytes)
        if start > offset:
            reset = True
    try:
        with open(path, "rb") as f:
            f.seek(start)
            data = f.read(size - start)
    except OSError:
        return {"text": "", "size": size, "reset": reset}
    return {"text": data.decode("utf-8", errors="replace"), "size": size, "reset": reset}


class BgTasks:
    """Registro por aba (key) das tarefas em segundo plano."""

    def __init__(self, clock=time.time):
        self._clock = clock
        self.tasks = {}          # key -> {task_id: dict}
        self._cmds = {}          # (key, tool_use_id) -> comando/descrição vinda do ToolUseBlock
        self._outs = {}          # (key, tool_use_id) -> caminho do .output (do ToolResultBlock)

    # -- entrada vinda do stream de mensagens ---------------------------------
    def note_tool_use(self, key, block):
        """Registra Bash(run_in_background)/Monitor para casar com task_started depois."""
        name = getattr(block, "name", "")
        inp = dict(getattr(block, "input", None) or {})
        if name == "Bash" and inp.get("run_in_background"):
            self._cmds[(key, block.id)] = inp.get("command") or inp.get("description") or ""
        elif name == "Monitor":
            self._cmds[(key, block.id)] = inp.get("command") or inp.get("description") or "Monitor"

    def note_tool_result(self, key, tool_use_id, text):
        path = parse_output_path(text)
        if not path:
            return []
        self._outs[(key, tool_use_id)] = path
        for t in self.tasks.get(key, {}).values():
            if t.get("tool_use_id") == tool_use_id and not t.get("output_file"):
                t["output_file"] = path
                return [self._event("update", t)]
        return []

    def handle_system(self, key, msg):
        """Processa uma SystemMessage. Devolve lista de eventos {"type":"bg_task",...} (+ "notify")."""
        sub = getattr(msg, "subtype", None)
        data = dict(getattr(msg, "data", None) or {})
        tid = data.get("task_id")
        if not tid or sub not in ("task_started", "task_progress", "task_updated", "task_notification"):
            return []
        bucket = self.tasks.setdefault(key, {})
        t = bucket.get(tid)
        if sub == "task_started":
            tu = data.get("tool_use_id")
            cmd = self._cmds.pop((key, tu), "") if tu else ""
            t = {
                "id": tid, "tool_use_id": tu, "kind": data.get("task_type") or "task",
                "description": data.get("description") or command_label(cmd) or tid,
                "command": summarize_command(cmd, 160), "status": "running",
                "started": self._clock(), "ended": None, "exit_code": None, "updated": self._clock(),
                "output_file": self._outs.get((key, tu)), "tokens": None,
            }
            bucket[tid] = t
            return [self._event("start", t)]
        if t is None:      # evento de tarefa que não vimos começar (ex.: servidor reiniciou)
            t = bucket[tid] = {
                "id": tid, "tool_use_id": data.get("tool_use_id"), "kind": "task",
                "description": data.get("description") or data.get("summary") or tid,
                "command": "", "status": "running", "started": self._clock(), "ended": None,
                "exit_code": None, "output_file": data.get("output_file"), "tokens": None,
            }
        t["updated"] = self._clock()
        if sub == "task_progress":
            usage = data.get("usage") or {}
            t["tokens"] = usage.get("total_tokens", t.get("tokens"))
            if data.get("description"):
                t["description"] = data["description"]
            t["last_tool"] = data.get("last_tool_name")
            return [self._event("update", t)]
        if sub == "task_updated":
            st = (data.get("patch") or {}).get("status")
            if st and st != "running" and t["status"] == "running":
                self._finish(t, st)      # a notificação (com o código de saída) vem em seguida
            return []
        # task_notification
        was_running = t["status"] == "running"
        status = data.get("status") or "completed"
        if was_running or t["status"] != status:
            self._finish(t, status)
        t["exit_code"] = parse_exit_code(data.get("summary"))
        t["summary"] = data.get("summary") or ""
        if data.get("output_file"):
            t["output_file"] = data["output_file"]
        self._prune(key)
        ev = self._event("end", t)
        ev["notify"] = {
            "title": "Tarefa em segundo plano terminou" if status == "completed"
                     else f"Tarefa em segundo plano: {STATUS_LABEL.get(status, status).lower()}",
            "text": f"{t['description']}" + (f" (código {t['exit_code']})" if t["exit_code"] is not None else ""),
        }
        return [ev]

    # -- consulta -------------------------------------------------------------
    def get(self, key, task_id):
        return self.tasks.get(key, {}).get(task_id)

    def active(self, key):
        return [t for t in self.tasks.get(key, {}).values() if t["status"] == "running"]

    def public_list(self, key):
        return [self.public(t) for t in self.tasks.get(key, {}).values()]

    def public(self, t):
        return {k: t.get(k) for k in ("id", "kind", "description", "command", "status", "started",
                                      "ended", "exit_code", "tokens", "summary", "updated", "last_tool")} | {
            "has_output": bool(t.get("output_file")), "ignored": bool(t.get("ignored")), "orphan": t.get("status") == "lost"}

    def blocking(self, key):
        """P10.1.48: rodando E ainda esperada pela execução (o usuário não escolheu "Não esperar esta tarefa")."""
        return [t for t in self.active(key) if not t.get("ignored")]

    def ignore(self, key, task_id):
        """Deixa de esperar a tarefa (idempotente). O processo NÃO é tocado."""
        t = self.get(key, task_id)
        if t is None:
            return False
        t["ignored"] = True
        return True

    def waiting_label(self, key, busy, current_tool=None):
        """'Aguardando: <tarefa>' quando o Claude só espera uma tarefa; senão None.

        Vale quando há tarefa rodando e (a aba está ociosa, ou o Claude está numa ferramenta de espera).
        """
        act = self.blocking(key)
        if not act:
            return None
        if busy and current_tool not in WAIT_TOOLS:
            return None
        t = act[0]
        extra = f" (+{len(act) - 1})" if len(act) > 1 else ""
        return f"{summarize_command(t['description'], 60)}{extra}"

    def reconcile(self, key, process_alive):
        """Sincroniza com o estado REAL: se o processo do Claude desta aba não existe mais, nenhuma tarefa pode
        continuar 'rodando' (ninguém vai enviar o término) -> 'lost' (órfã). Devolve os eventos. Com `process_alive`
        None (não dá para saber) NÃO altera nada."""
        if process_alive is not False:
            return []
        out = []
        for t in self.tasks.get(key, {}).values():
            if t["status"] == "running":
                self._finish(t, "lost")
                t["summary"] = t.get("summary") or "O processo do Claude terminou sem avisar o fim desta tarefa."
                out.append(self._event("end", t))
        return out

    def dismiss(self, key, task_id):
        """Remove da lista uma tarefa que NÃO está rodando (concluída/falha/órfã)."""
        t = self.tasks.get(key, {}).get(task_id)
        if t is None or t["status"] == "running":
            return False
        self.tasks[key].pop(task_id, None)
        return True

    def clear(self, key):
        self.tasks.pop(key, None)
        for d in (self._cmds, self._outs):
            for k in [k for k in d if k[0] == key]:
                d.pop(k, None)

    # -- internos -------------------------------------------------------------
    def _finish(self, t, status):
        t["status"] = status if status in ("completed", "failed", "stopped", "lost") else "completed"
        t["ended"] = self._clock()

    def _prune(self, key):
        bucket = self.tasks.get(key, {})
        done = sorted((t for t in bucket.values() if t["status"] != "running"), key=lambda t: t["ended"] or 0)
        for t in done[:-KEEP_FINISHED]:
            bucket.pop(t["id"], None)

    def _event(self, action, t):
        return {"type": "bg_task", "action": action, "task": self.public(t)}
