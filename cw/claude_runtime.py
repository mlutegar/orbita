# -*- coding: utf-8 -*-
"""Órbita P1.1 - motor Claude: compatibilidade CLI x modelo, classificacao de erros, diagnostico.

Funcoes PURAS (sem rede, sem estado global alem do cache de minimos aprendidos, que e injetavel):
testaveis sem Claude Code instalado.

Evidencias dos requisitos de versao (ver docs/brain/P1_1_CLAUDE_RUNTIME_RECOVERY.md):
  * A documentacao oficial dos modelos (platform.claude.com/docs/en/models/opus-5-5/*) NAO declara
    versao minima do Claude Code. A unica fonte autoritativa e' a PROPRIA API, que recusa com
    HTTP 400 "Claude Code X does not support this model; version Y or newer is required".
  * Opus 5.5 -> 2.1.280: confirmado pelo erro real da API (relato da Marina) e pelo changelog.
  * Sonnet 5.5 (2.1.284) e Haiku 5.5 (2.1.293): so em fonte secundaria -> "reportado", NAO bloqueia.
  * Por isso o minimo e' APRENDIDO tambem do texto do erro da API (`learn_from_error`): vale para
    qualquer modelo, sem chutar uma versao unica.
"""
import json
import re

# modelo (prefixo normalizado) -> {min, level}; level: "confirmado" bloqueia; "reportado" so avisa.
MODEL_REQUIREMENTS = {
    "claude-opus-5-5": {"min": "2.1.280", "level": "confirmado",
                        "evidence": "erro 400 da API + changelog do Claude Code 2.1.280"},
    "claude-fable-5-1": {"min": "2.1.280", "level": "reportado",
                         "evidence": "changelog do Claude Code 2.1.280 (fonte secundaria)"},
    "claude-fable-5-2": {"min": "2.1.321", "level": "reportado",
                         "evidence": "fonte secundaria (nao confirmada pela documentacao oficial)"},
    "claude-sonnet-5-5": {"min": "2.1.284", "level": "reportado",
                          "evidence": "fonte secundaria (nao confirmada pela documentacao oficial)"},
    "claude-haiku-5-5": {"min": "2.1.293", "level": "reportado",
                         "evidence": "fonte secundaria (nao confirmada pela documentacao oficial)"},
    # P10.1.30: texto literal da documentacao oficial (code.claude.com/docs/en/model-config):
    # "Use Claude Code v2.1.354 or later with Opus 5.6 and Sonnet 5.6." Nao bloqueia (so avisa):
    # quem recusa de verdade e' o CLI/API, e o Orbita aprende o minimo real de qualquer 400.
    "claude-opus-5-6": {"min": "2.1.354", "level": "reportado",
                        "evidence": "documentacao oficial do Claude Code (model-config)"},
    "claude-sonnet-5-6": {"min": "2.1.354", "level": "reportado",
                          "evidence": "documentacao oficial do Claude Code (model-config)"},
}

_VER_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")
_ERR_VER_RE = re.compile(
    r"claude code\s+(\d+\.\d+\.\d+)\s+does not support this model.{0,40}?version\s+(\d+\.\d+\.\d+)\s+or newer",
    re.I | re.S)


def parse_version(text):
    """'2.1.251 (Claude Code)' -> (2,1,251); None se nao der."""
    m = _VER_RE.search(str(text or ""))
    return tuple(int(x) for x in m.groups()) if m else None


def version_str(t):
    return ".".join(str(x) for x in t) if t else ""


def normalize_model(model):
    """Aliases/IDs da UI -> chave de MODEL_REQUIREMENTS ('opus' nao e' resolvido: versao desconhecida)."""
    m = str(model or "").strip().lower()
    m = re.sub(r"\[.*?\]$", "", m)                       # sufixos tipo [1m]
    m = re.sub(r"-\d{8}$", "", m)                        # data no fim
    m = m.replace(".", "-").replace("_", "-")
    for k in MODEL_REQUIREMENTS:
        if m == k or m.startswith(k + "-"):
            return k
    return m


def requirement_for(model, learned=None):
    """{'min','level','evidence'} do modelo, ou None. Minimo aprendido (erro real da API) prevalece."""
    key = normalize_model(model)
    req = dict(MODEL_REQUIREMENTS.get(key) or {})
    l = (learned or {}).get(key)
    if l and (not req or parse_version(l) > parse_version(req.get("min"))):
        req = {"min": l, "level": "confirmado", "evidence": "erro 400 recebido da API"}
    return req or None


def check_compat(cli_version, model, learned=None):
    """Compatibilidade de UM modelo com a versao do CLI.
    status: ok | incompativel | aviso | desconhecido.
      incompativel = requisito CONFIRMADO nao atendido (bloqueia);
      aviso        = requisito so reportado nao atendido (nao bloqueia);
      desconhecido = versao do CLI ilegivel ou modelo sem requisito conhecido (nao bloqueia)."""
    cur = parse_version(cli_version)
    req = requirement_for(model, learned)
    out = {"model": model, "cli_version": version_str(cur), "required": (req or {}).get("min", ""),
           "level": (req or {}).get("level", ""), "evidence": (req or {}).get("evidence", "")}
    if not req:
        return dict(out, status="desconhecido" if cur else "desconhecido", ok=True)
    if not cur:
        return dict(out, status="desconhecido", ok=True)
    if cur >= parse_version(req["min"]):
        return dict(out, status="ok", ok=True)
    if req["level"] == "confirmado":
        return dict(out, status="incompativel", ok=False)
    return dict(out, status="aviso", ok=True)


def compat_matrix(cli_version, models, learned=None):
    return [check_compat(cli_version, m, learned) for m in models]


def learn_from_error(text, model, learned):
    """Se `text` e' o 400 de versao da API, grava o minimo exigido para `model` em `learned`
    (dict mutavel) e devolve {'current','required'}; senao None."""
    m = _ERR_VER_RE.search(str(text or ""))
    if not m:
        return None
    cur, req = m.group(1), m.group(2)
    key = normalize_model(model)
    if key and (parse_version(req) or (0,)) > (parse_version((learned or {}).get(key)) or (0,)):
        learned[key] = req
    return {"current": cur, "required": req}


# ── classificacao de erros ────────────────────────────────────────────────────

ERROR_KINDS = ("version_incompatible", "context_exhausted", "compaction_failed", "auth", "usage_limit",
               "network", "timeout", "subprocess", "queue", "model_unavailable", "unknown")


def _has(low, *needles):
    return any(n in low for n in needles)


def classify_error(text, exc=None, model=""):
    """Texto/excecao -> {kind, title, message, next_step, details(sanitizado), recoverable}.
    A CAUSA RAIZ vence a consequencia: 'Prompt is too long - compaction failed ... does not support this
    model' e' versao incompativel, nao contexto esgotado. Nunca rotula tudo como limite da assinatura."""
    raw = " ".join(str(text if text else (exc or "")).split())
    low = raw.lower()
    name = type(exc).__name__ if exc is not None else ""
    ver = _ERR_VER_RE.search(raw)
    if ver or ("does not support this model" in low and "version" in low and "newer" in low):
        cur, req = (ver.group(1), ver.group(2)) if ver else ("", "")
        return _mk("version_incompatible", "Claude Code desatualizado",
                   "O Claude Code utilizado pelo Órbita%s está desatualizado e não é compatível com o modelo "
                   "selecionado%s. Seu histórico foi preservado." % (" (%s)" % cur if cur else "",
                                                                      " (exige %s ou mais novo)" % req if req else ""),
                   "Atualize o Claude Code (Configurações > Motor Claude > Atualizar Claude Code, ou "
                   "`claude update` no terminal) e use “Recuperar sessão” para retomar.", raw, True)
    if _has(low, "compaction failed", "compact failed", "failed to compact"):
        return _mk("compaction_failed", "Falha ao compactar o contexto",
                   "A conversa ficou grande demais e a compactação automática falhou. O histórico foi preservado.",
                   "Use “Recuperar sessão”: tente compactar de novo, retome a sessão ou crie uma sessão de "
                   "recuperação com um resumo revisado por você.", raw, True)
    if _has(low, "prompt is too long", "context length", "context window", "maximum context", "context_length_exceeded"):
        return _mk("context_exhausted", "Contexto esgotado",
                   "A conversa atingiu o limite de contexto do modelo.",
                   "Use /compact, ou “Recuperar sessão” para criar uma sessão de recuperação. O histórico não é apagado.",
                   raw, True)
    if _has(low, "not logged in", "please run /login", "invalid api key", "invalid x-api-key", "oauth token",
            "authentication_error", "unauthorized", "401", "token has expired"):
        return _mk("auth", "Sem autenticação",
                   "O Claude Code não está autenticado (ou a sessão de login expirou).",
                   "Entre novamente em Configurações > Autenticação Anthropic.", raw, True)
    if _has(low, "usage limit", "rate limit", "rate_limit", "429", "limit reached", "overloaded", "credit balance",
            "quota"):
        return _mk("usage_limit", "Limite de uso",
                   "A Anthropic informou limite de uso ou sobrecarga neste momento.",
                   "Aguarde o reinício do limite (ou o fim da sobrecarga) e tente de novo. Não é falha do Órbita.",
                   raw, True)
    if _has(low, "model not found", "model_not_found", "model is not available", "not_found_error",
            "issue with the selected model", "may not exist"):
        return _mk("model_unavailable", "Modelo indisponível",
                   "O modelo selecionado não está disponível para esta conta ou foi aposentado.",
                   "Escolha outro modelo no seletor da aba. O Órbita não troca o modelo sozinho.", raw, True)
    if name == "TimeoutError" or _has(low, "timed out", "timeout", "não respondeu"):
        return _mk("timeout", "Tempo esgotado",
                   "O Claude não respondeu a tempo.",
                   "Use “Recuperar sessão” para ver se a execução ainda está ativa antes de tentar de novo.", raw, True)
    if _has(low, "connection", "network", "dns", "getaddrinfo", "econnreset", "unreachable", "ssl"):
        if name not in ("CLIConnectionError",):
            return _mk("network", "Falha de rede",
                       "Não foi possível falar com a Anthropic (rede indisponível ou instável).",
                       "Confira a internet/VPN e tente de novo.", raw, True)
    if name in ("CLIConnectionError", "ProcessError", "CLIJSONDecodeError", "CLINotFoundError") \
            or _has(low, "terminated process", "exit code", "cannot write to", "process exited"):
        return _mk("subprocess", "O Claude Code encerrou inesperadamente",
                   "O processo do Claude Code terminou antes de concluir. O histórico foi preservado.",
                   "Use “Recuperar sessão”. Se uma ferramenta estava rodando, confira o projeto antes de repetir.",
                   raw, True)
    if _has(low, "queue", "fila"):
        return _mk("queue", "Mensagem na fila", "A mensagem não saiu da fila.",
                   "Use “Recuperar sessão” para ver as pendentes.", raw, True)
    return _mk("unknown", "Erro inesperado", "Ocorreu um erro ao falar com o Claude.",
               "Veja os detalhes técnicos e use “Copiar diagnóstico da sessão”.", raw, True)


def _mk(kind, title, message, next_step, raw, recoverable):
    return {"kind": kind, "title": title, "message": message, "next_step": next_step,
            "details": sanitize(raw)[:600], "recoverable": recoverable}


# ── sanitizacao ───────────────────────────────────────────────────────────────

_SECRET_PATTERNS = [
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{6,}"), "sk-ant-***"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "sk-***"),
    (re.compile(r"(?i)\b(bearer|token|api[_-]?key|authorization|cookie|password|senha|secret)\b(\s*[:=]\s*|\s+)[^\s,;\"']+"),
     r"\1\2***"),
    (re.compile(r"\b[A-Za-z0-9_\-]{24,}\.[A-Za-z0-9_\-]{6,}\.[A-Za-z0-9_\-]{6,}\b"), "***jwt***"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "***@***"),
    (re.compile(r"(?i)([?&](?:t|token|key|sig)=)[^&\s]+"), r"\1***"),
    (re.compile(r"(?i)(C:\\Users\\|/Users/|/home/)[^\\/\s]+"), r"\1<usuario>"),
]


def sanitize(text):
    s = str(text or "")
    for rx, rep in _SECRET_PATTERNS:
        s = rx.sub(rep, s)
    return s


# ── diagnostico (sem conteudo de conversa) ────────────────────────────────────

def build_session_diagnostic(info):
    """Monta o texto de suporte a partir de um dict de CAMPOS PERMITIDOS (lista fechada).
    Qualquer outra chave e' descartada; valores passam por sanitize()."""
    allowed = ("orbita_version", "os", "arch", "sdk_version", "cli_version", "cli_origin", "cli_path_kind",
               "model", "connection", "session_state", "queue", "queue_pending", "run_id", "run_state",
               "last_error_kind", "last_error", "compat", "generated_at")
    lines = ["# Diagnóstico da sessão (Órbita)"]
    for k in allowed:
        if k in info and info[k] not in (None, ""):
            v = info[k]
            if isinstance(v, (dict, list)):
                import json
                v = json.dumps(v, ensure_ascii=False)
            lines.append("%s: %s" % (k, sanitize(v)))
    ex = info.get("execucao")
    if ex:                                   # P1.2: saúde da execução (já sem comandos nem conversa)
        lines.append("## Execução")
        lines.extend(sanitize(x) for x in ex)
    cx = info.get("cancelamentos")
    if cx:
        lines.append("cancelamento_historico: " + sanitize(json.dumps(cx, ensure_ascii=False)))
    lines.append("(sem conteúdo de conversas, tokens ou arquivos)")
    return "\n".join(lines)


def path_kind(path, platform=None):
    """Classifica sem expor o caminho: 'sdk-embutido' | 'externo'."""
    p = str(path or "").replace("\\", "/").lower()
    return "sdk-embutido" if "/claude_agent_sdk/_bundled/" in p else ("externo" if p else "nenhum")


# ── inspecao do pacote distribuido (usado pelo CI) ────────────────────────────

def inspect_package(root, run_version, models=None, learned=None):
    """Procura um executavel `claude`/`claude.exe` DENTRO do pacote em `root` e confere a versao
    contra os modelos oferecidos (requisito confirmado OU reportado nao atendido = problema: um runtime
    EMBUTIDO e distribuido por nos precisa servir a todos os modelos que oferecemos). `run_version(path)` -> string de versao (injetavel).
    Retorna {'bundled': [..], 'status': 'ok'|'incompativel'|'sem-runtime', 'problems': [..]}.
    'sem-runtime' = o pacote nao leva Claude Code: o app depende do CLI externo, que o proprio app
    valida em tempo de execucao (nao e' erro de CI, mas fica registrado)."""
    import os
    models = list(models or MODEL_REQUIREMENTS.keys())
    found = []
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            if f.lower() in ("claude", "claude.exe") and os.path.getsize(os.path.join(dp, f)) > 5_000_000:
                found.append(os.path.join(dp, f))
    problems = []
    for p in found:
        ver = run_version(p)
        for r in compat_matrix(ver, models, learned):
            if r["status"] in ("incompativel", "aviso") or (r["status"] == "desconhecido" and not parse_version(ver)):
                problems.append("%s: %s (%s) %s %s" % (os.path.relpath(p, root), ver or "versão ilegível",
                                                        r["model"], r["status"], "exige " + r["required"] if r["required"] else ""))
    status = "sem-runtime" if not found else ("incompativel" if problems else "ok")
    return {"bundled": [os.path.relpath(p, root) for p in found], "status": status, "problems": problems}
