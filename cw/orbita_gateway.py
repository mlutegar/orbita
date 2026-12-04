# -*- coding: utf-8 -*-
"""P46 - cliente do gateway Orbita (docs/ORBITA_GATEWAY.md).

Só usa o que o guia descreve: POST {base}/api/ask?t=<token> com JSON {message, model?, system?} e
resposta {ok, response, elapsed_ms}. Sem histórico nativo, sem max_tokens, limite de ~20.000
caracteres em `message`.

Segurança: o token vai na URL (?t=). Por isso este módulo NUNCA loga a URL completa nem `str()` de
exceção do cliente HTTP. O log só tem endpoint, status, tipo do erro, duração, modelo e tokens
estimados (len // 4). `install_log_masking()` ainda mascara `t=...` em qualquer log da aplicação.
"""
import json
import logging
import os
import re
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import quote

log = logging.getLogger("orbita.gateway")

DEFAULT_URL = "https://orbita.mlutegar.com"
# P63: apelidos do gateway (cw/gateway_models.py aponta cada um para a versão atual).
DEFAULT_MODEL = "haiku"             # interpretar comandos: mais barato e rápido
DEFAULT_FALLBACK_MODEL = "sonnet"   # só se a interpretação falhar duas vezes
ENDPOINT = "/api/ask"
TIMEOUT = 120
MAX_ATTEMPTS = 3
BACKOFF_MIN, BACKOFF_MAX = 2.0, 10.0
MESSAGE_LIMIT = 19000
CUT_MARKER = "[…conteúdo cortado por limite de tamanho…]"
RETRY_STATUS = (502, 503, 504)


# ── erros tipados (mensagens amigáveis; nunca com URL nem token) ─────────────────────────
class OrbitaError(Exception):
    """Qualquer falha do gateway que não tem classe própria (inclui ok=false e demais 4xx/5xx)."""
    def __init__(self, message="O serviço de IA não conseguiu responder.", status=None):
        super().__init__(message)
        self.status = status


class OrbitaTimeout(OrbitaError):
    def __init__(self, message="O serviço de IA demorou a responder (tempo esgotado).", status=None):
        super().__init__(message, status)


class OrbitaTooLarge(OrbitaError):
    def __init__(self, message="A mensagem ficou grande demais para o serviço de IA.", status=400):
        super().__init__(message, status)


class OrbitaAuthError(OrbitaError):
    def __init__(self, message="O serviço de IA recusou o token (verifique o token do gateway).", status=403):
        super().__init__(message, status)


# ── mascaramento de token em logs ────────────────────────────────────────────────────────
_T_RE = re.compile(r"([?&;]t=)[^&\s\"'<>]+", re.I)


def mask_token(text):
    """Troca o valor do parâmetro `t` por *** em qualquer texto (URLs de logs HTTP)."""
    return _T_RE.sub(r"\1***", str(text))


_masking_installed = False


def install_log_masking():
    """Envolve a fábrica de LogRecord para que `?t=...` nunca chegue a um handler (urllib3, httpx...)."""
    global _masking_installed
    if _masking_installed:
        return
    _masking_installed = True
    old = logging.getLogRecordFactory()

    def factory(*a, **kw):
        rec = old(*a, **kw)
        try:
            raw = rec.msg if isinstance(rec.msg, str) else ""
            if "t=" in raw or any(isinstance(x, str) and "t=" in x for x in (rec.args if isinstance(rec.args, tuple) else ())):
                rec.msg = mask_token(rec.getMessage())
                rec.args = ()
        except Exception:
            pass
        return rec
    logging.setLogRecordFactory(factory)


install_log_masking()


# ── texto ────────────────────────────────────────────────────────────────────────────────
def est_tokens(text):
    return len(text or "") // 4


def truncate_message(text, limit=MESSAGE_LIMIT):
    """70% do início + marcador + o final (onde costuma estar a pergunta). Resultado <= limit."""
    text = str(text or "")
    if len(text) <= limit:
        return text
    mid = f"\n{CUT_MARKER}\n"
    head = int(limit * 0.7)
    tail = max(0, limit - head - len(mid))
    return text[:head] + mid + (text[-tail:] if tail else "")


def _role_label(role):
    return "Assistente" if str(role).lower() in ("assistente", "assistant", "bot") else "Usuário"


def format_chat(history, new_message, limit=MESSAGE_LIMIT):
    """Histórico como texto ("Usuário: … / Assistente: …") + a mensagem nova. Corta as MAIS ANTIGAS.

    `history`: lista de (papel, texto) ou {"role"|"papel", "text"|"texto"}."""
    lines = []
    for h in history or []:
        if isinstance(h, dict):
            role, txt = h.get("role") or h.get("papel"), h.get("text") or h.get("texto")
        else:
            role, txt = h
        txt = str(txt or "").strip()
        if txt:
            lines.append(f"{_role_label(role)}: {txt}")
    tail = f"\n\nMensagem nova do usuário:\n{new_message}"
    head = "Histórico da conversa (do mais antigo ao mais novo):\n"
    budget = limit - len(tail) - len(head)
    kept = []
    for ln in reversed(lines):                 # mantém as mais recentes
        if len(ln) + 1 > budget:
            break
        kept.append(ln)
        budget -= len(ln) + 1
    kept.reverse()
    if not kept:
        return str(new_message)
    return head + "\n".join(kept) + tail


# ── transporte ───────────────────────────────────────────────────────────────────────────
def _http_post(url, payload, timeout):
    """(status, corpo_texto). Levanta TimeoutError/ConnectionError já sem a URL."""
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, body
    except (socket.timeout, TimeoutError):
        raise TimeoutError("timeout") from None
    except urllib.error.URLError as e:
        if isinstance(getattr(e, "reason", None), (socket.timeout, TimeoutError)):
            raise TimeoutError("timeout") from None
        raise ConnectionError("rede") from None
    except OSError:
        raise ConnectionError("rede") from None


class OrbitaClient:
    """`transport(url, payload, timeout) -> (status, body_text)` e `sleep` são injetáveis (testes)."""

    def __init__(self, base_url=None, token=None, model=None, transport=None, sleep=time.sleep,
                 timeout=TIMEOUT, attempts=MAX_ATTEMPTS):
        self.base_url = (base_url or DEFAULT_URL).strip().rstrip("/")
        self.token = (token or "").strip()
        self.model = (model or DEFAULT_MODEL).strip()
        self.transport = transport or _http_post
        self.sleep = sleep
        self.timeout = timeout
        self.attempts = attempts

    # -- API pública ---------------------------------------------------------------------
    def generate(self, message, system=None, model=None):
        if not self.token:
            raise OrbitaAuthError("O token do gateway Orbita não está configurado.")
        model = (model or self.model or DEFAULT_MODEL).strip()
        message = truncate_message(message)
        payload = {"message": message, "model": model}
        if system:
            payload["system"] = str(system)
        url = f"{self.base_url}{ENDPOINT}?t={quote(self.token, safe='')}"
        in_tokens = est_tokens(message) + est_tokens(system)
        t0 = time.time()
        status, err = None, None
        try:
            for attempt in range(1, self.attempts + 1):
                try:
                    status, body = self.transport(url, payload, self.timeout)
                    err = None
                except TimeoutError:
                    status, body, err = None, "", OrbitaTimeout()
                except (ConnectionError, OSError):
                    status, body, err = None, "", OrbitaTimeout("Não consegui falar com o serviço de IA (sem conexão).")
                if err is None:
                    if status in RETRY_STATUS:
                        err = OrbitaTimeout(f"O serviço de IA está indisponível agora (HTTP {status}).", status)
                    else:
                        return self._finish(status, body, in_tokens, model, t0)
                if attempt >= self.attempts:
                    raise err
                self.sleep(min(BACKOFF_MAX, max(BACKOFF_MIN, BACKOFF_MIN * (2 ** (attempt - 1)))))
        except OrbitaError as e:
            self._log(status if status is not None else getattr(e, "status", None), e.__class__.__name__, t0, model, in_tokens, 0)
            raise

    def generate_chat(self, history, new_message, system=None, model=None):
        return self.generate(format_chat(history, new_message), system=system, model=model)

    # -- internos --------------------------------------------------------------------------
    def _finish(self, status, body, in_tokens, model, t0):
        if status == 403:
            raise OrbitaAuthError()
        if status == 400:
            raise OrbitaTooLarge()
        if status != 200:
            raise OrbitaError(f"O serviço de IA respondeu com erro (HTTP {status}).", status)
        try:
            data = json.loads(body)
        except Exception:
            raise OrbitaError("O serviço de IA devolveu uma resposta inválida.", status) from None
        if not isinstance(data, dict) or not data.get("ok") or not isinstance(data.get("response"), str):
            raise OrbitaError("O serviço de IA não conseguiu gerar a resposta.", status)
        self._log(status, "", t0, model, in_tokens, est_tokens(data["response"]))
        return data["response"]

    def _log(self, status, etype, t0, model, tin, tout):
        log.info("orbita %s status=%s erro=%s dur_ms=%d modelo=%s tokens_est=%d/%d", ENDPOINT, status,
                 etype or "-", int((time.time() - t0) * 1000), model, tin, tout)


# ── funções de módulo (configuração vem de um provedor: UI ou variáveis de ambiente) ──────
_config_provider = None


def set_config_provider(fn):
    """`fn() -> {"url","token","model"}` (valores vazios caem no ambiente e nos padrões)."""
    global _config_provider
    _config_provider = fn


def resolve_config(stored=None):
    stored = stored or {}
    return {
        "url": (stored.get("url") or os.environ.get("ORBITA_GATEWAY_URL") or DEFAULT_URL).strip().rstrip("/"),
        "token": (stored.get("token") or os.environ.get("ORBITA_GATEWAY_TOKEN") or "").strip(),
        "model": (stored.get("model") or DEFAULT_MODEL).strip(),
        "fallback_model": (stored.get("fallback_model") or DEFAULT_FALLBACK_MODEL).strip(),
    }


def get_client(**kw):
    cfg = resolve_config(_config_provider() if _config_provider else None)
    return OrbitaClient(cfg["url"], cfg["token"], cfg["model"], **kw)


def generate(message, system=None, model=None):
    return get_client().generate(message, system=system, model=model)


def generate_chat(history, new_message, system=None):
    return get_client().generate_chat(history, new_message, system=system)
