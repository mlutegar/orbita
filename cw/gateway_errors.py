# -*- coding: utf-8 -*-
"""Brain-P1a: classificacao estavel dos erros do gateway de IA (/api/ask*).

Por que existe: o gateway antigo (a) ignorava o codigo de saida do `claude --print` e devolvia o
texto de uma FALHA como `ok:true,response`, e (b) quando a saida vinha vazia devolvia o stderr cru
num 500 sem categoria. Quem consome (WhatsApp, Mnemo...) acabava inferindo "limite de uso" de
qualquer texto (ex.: regex /usage/ casa com muita coisa que nao e' limite).

Aqui: um unico lugar que transforma (codigo de saida, stdout, stderr, timeout) numa categoria
ESTAVEL, com mensagem fixa em portugues (nunca o texto cru do CLI), HTTP, `retryable` e, so quando o
provedor informa explicitamente, `retry_after_s`. O texto cru nunca sai: so um trecho REDIGIDO vai
para o log do servidor (sem prompt/resposta do usuario, sem chaves/tokens/e-mails).
"""
import re
import secrets

# categoria -> (HTTP, retryable, mensagem ao cliente). O campo `error` continua sendo string (compat).
CATEGORIES = {
    "usage_limit":      (429, True,  "O limite de uso do plano do Claude foi atingido. Tente de novo mais tarde."),
    "rate_limited":     (429, True,  "O provedor limitou a taxa de chamadas agora. Tente de novo em instantes."),
    "auth_invalid":     (503, False, "A autenticação do Claude neste servidor falhou. Avise quem administra o Órbita."),
    "session_expired":  (503, False, "A sessão do Claude neste servidor expirou. Avise quem administra o Órbita."),
    "provider_overloaded": (503, True, "O provedor está sobrecarregado agora. Tente de novo em instantes."),
    "model_unavailable": (400, False, "O modelo pedido não está disponível."),
    "network_error":    (502, True,  "Falha de conexão com o provedor. Tente de novo em instantes."),
    "timeout":          (504, True,  "A resposta demorou mais que o tempo limite."),
    "config_error":     (500, False, "Configuração do Claude neste servidor está incorreta (executável não encontrado)."),
    "empty_response":   (500, True,  "O Claude não devolveu resposta."),
    "internal_error":   (500, False, "Erro interno ao falar com o Claude."),
}

# Ordem importa: o mais especifico primeiro. Frases (nao palavras soltas): "usage" sozinho NAO e' limite.
_PATTERNS = [
    ("usage_limit", ("usage limit", "hit your limit", "limit reached", "weekly limit", "5-hour limit",
                     "five-hour limit", "out of extra usage", "reached your", "plan limit", "limite de uso")),
    ("session_expired", ("token has expired", "oauth token expired", "session expired", "login expired",
                         "token expired", "refresh token")),
    ("auth_invalid", ("invalid api key", "not logged in", "please run /login", "/login", "authentication_error",
                      "unauthorized", "invalid bearer", "oauth token", "credit balance is too low",
                      "invalid x-api-key", "permission_error", "revoked", "http 401", "status 401", "api error: 401",
                      "error 401")),
    ("rate_limited", ("rate limit", "rate_limit_error", "too many requests", "http 429", "status 429",
                      "api error: 429", "error 429")),
    ("provider_overloaded", ("overloaded", "overloaded_error", "http 529", "api error: 529", "error 529",
                             "http 503", "service unavailable")),
    ("model_unavailable", ("model not found", "invalid model", "does not exist", "model is not available",
                           "not_found_error", "unknown model", "model_not_found")),
    ("network_error", ("enotfound", "econnreset", "econnrefused", "etimedout", "getaddrinfo", "fetch failed",
                       "connection error", "network error", "socket hang up", "unable to connect", "timed out")),
    ("config_error", ("executable not found", "no such file or directory", "command not found",
                      "claude code not found")),
]

_REDACT = [
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{6,}"), "sk-ant-<redigido>"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{8,}"), "Bearer <redigido>"),
    (re.compile(r"(?i)(token|code|key|secret|authorization)([\"'\s:=]+)[A-Za-z0-9._\-+/]{12,}"), r"\1\2<redigido>"),
    (re.compile(r"[A-Za-z0-9_.+\-]+@[A-Za-z0-9\-]+\.[A-Za-z0-9.\-]+"), "<email>"),
    (re.compile(r"\d{8,}"), "<num>"),
    (re.compile(r"https?://\S+"), "<url>"),
]
_RETRY_RE = re.compile(r"(?:try again|retry|resets?)\s+(?:in|after)\s+(\d{1,5})\s*(second|sec|minute|min|hour|hr)s?", re.I)
_UNIT = {"second": 1, "sec": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600}


def redact(text, limit: int = 200) -> str:
    """Trecho curto SEM chaves, tokens, e-mails, URLs ou numeros longos (telefones). So p/ log."""
    s = " ".join(str(text or "").split())
    for rx, rep in _REDACT:
        s = rx.sub(rep, s)
    return s[:limit]


def log_detail(cls: dict, stderr="") -> str:
    """O que vai ao LOG sobre a causa. Categoria reconhecida: so a frase que casou + tamanho do stderr
    (nada de texto livre). Desconhecida (internal_error/empty_response): 1a linha redigida, 120 chars,
    porque nao ha outro jeito de diagnosticar. Nunca prompt/resposta."""
    n = len(stderr or "")
    if cls.get("code") in ("internal_error", "empty_response"):
        first = (stderr or "").strip().splitlines()[0] if (stderr or "").strip() else ""
        return "exit=%s stderr_len=%d trecho=%r" % (cls.get("exit"), n, redact(first, 120))
    return "exit=%s casou=%r stderr_len=%d" % (cls.get("exit"), cls.get("matched", ""), n)


def new_request_id() -> str:
    return secrets.token_hex(4)


def classify(returncode, stdout="", stderr="", timed_out=False, spawn_error=None):
    """None se foi sucesso; senao dict {code, status, retryable, message, retry_after_s, matched, exit}.

    Sucesso = codigo 0 com resposta nao vazia. Codigo != 0 e' SEMPRE falha (o texto do stdout nao vira
    resposta). Sem categoria reconhecida => internal_error (nunca 'limite de uso' por chute)."""
    if timed_out:
        return _mk("timeout", returncode, "")
    if spawn_error is not None:
        code = "config_error" if isinstance(spawn_error, (FileNotFoundError, PermissionError)) else "internal_error"
        return _mk(code, None, type(spawn_error).__name__)
    out = (stdout or "").strip()
    if returncode == 0 and out:
        return None
    blob = ((stderr or "") + "\n" + (stdout or "")).lower()
    # stdout so entra na analise se o processo FALHOU (e' onde o claude --print escreve "Invalid API key").
    for code, phrases in _PATTERNS:
        for ph in phrases:
            if ph in blob:
                return _mk(code, returncode, ph, blob)
    if returncode == 0:
        return _mk("empty_response", 0, "", blob)
    return _mk("internal_error", returncode, "", blob)


def _mk(code, returncode, matched, blob=""):
    status, retryable, message = CATEGORIES[code]
    retry = None
    m = _RETRY_RE.search(blob or "")
    if m and code in ("usage_limit", "rate_limited", "provider_overloaded"):
        retry = min(int(m.group(1)) * _UNIT[m.group(2).lower()], 86400)
    return {"code": code, "status": status, "retryable": retryable, "message": message,
            "retry_after_s": retry, "matched": matched, "exit": returncode}


def error_body(cls: dict, elapsed_ms=None, request_id=None) -> dict:
    """Corpo JSON ao cliente: `ok:false` + `error` (string, compat) + campos estaveis novos."""
    body = {"ok": False, "error": cls["message"], "code": cls["code"], "retryable": cls["retryable"]}
    if cls.get("retry_after_s"):
        body["retry_after_s"] = cls["retry_after_s"]
    if elapsed_ms is not None:
        body["elapsed_ms"] = elapsed_ms
    if request_id:
        body["request_id"] = request_id
    return body
