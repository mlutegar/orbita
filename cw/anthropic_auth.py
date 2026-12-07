# -*- coding: utf-8 -*-
"""Brain-P1: UNICA fonte de verdade da autenticacao Anthropic do Orbita.

Antes do P1 a regra de "qual credencial vale" estava espalhada: o painel rodava
`claude auth status` com o ambiente do servidor, o SDK herdava `os.environ` (onde o lifespan
despejava a API key salva), o Telegram lia `ANTHROPIC_API_KEY` por conta propria e o login do
painel chamava `claude auth login --console` (login do CONSOLE, cobranca por API). Aqui ficam:

  * metodo configurado (explicito): `claude_ai` (assinatura) ou `api_key` (faturada por uso);
  * armazenamento da API key (DPAPI no Windows, arquivo 0600 nos demais; nada em texto puro
    onde houver alternativa) e validacao SEM falhar em aberto;
  * politica de ambiente: a assinatura NUNCA herda ANTHROPIC_API_KEY/ANTHROPIC_AUTH_TOKEN
    (precedencia confirmada no CLI 2.1.337: essas variaveis vencem o login da assinatura);
  * resolucao do estado (configurado x disponivel x autenticado x divergente);
  * gerenciador do login oficial (`claude auth login --claudeai`), de UMA sessao por vez.

Sem dependencias novas (so stdlib). Tudo que toca processo/rede/relogio e' injetavel p/ teste.
Nunca devolve nem registra chave, token, codigo OAuth ou URL de autorizacao em log/erro.
"""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

CONFIG_FILE = "anthropic_auth.json"
LEGACY_KEY_FILE = ".anthropic_api_key"
DPAPI_KEY_FILE = ".anthropic_api_key.dpapi"
METHOD_CLAUDE_AI = "claude_ai"
METHOD_API_KEY = "api_key"
METHODS = (METHOD_CLAUDE_AI, METHOD_API_KEY)
# Variaveis que, se herdadas, VENCEM o login da assinatura (confirmado no CLI 2.1.337).
CREDENTIAL_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
# Mudam o provedor/endpoint: nao sao credenciais do Orbita, mas tornam o status enganoso.
PROVIDER_VARS = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
                 "ANTHROPIC_BASE_URL")
_KEY_RE = re.compile(r"^sk-ant-[A-Za-z0-9_\-]{16,400}$")
_CODE_RE = re.compile(r"^[A-Za-z0-9_\-#.~+/=]{8,512}$")
_URL_RE = re.compile(r"https://[^\s\"'<>]+")
_OFFICIAL_HOSTS = ("claude.ai", "claude.com", "anthropic.com")
LOGIN_TIMEOUT = 600.0


# ── helpers puros ───────────────────────────────────────────────────────────────────────

def valid_key_format(key: str) -> bool:
    return bool(key) and bool(_KEY_RE.match(key))


def valid_code_format(code: str) -> bool:
    return bool(code) and bool(_CODE_RE.match(code))


def official_url(text: str):
    """Primeira URL https de host oficial (claude.ai/claude.com/anthropic.com) em `text`, ou None.
    O Orbita so mostra ao usuario um link de autorizacao se vier do dominio da Anthropic."""
    for m in _URL_RE.finditer(text or ""):
        url = m.group(0).rstrip(".,)")
        host = re.sub(r"^https://([^/:?#]+).*$", r"\1", url).lower()
        if any(host == h or host.endswith("." + h) for h in _OFFICIAL_HOSTS):
            return url
    return None


def mask_email(email) -> str:
    """m***@dominio.com: identifica a conta sem expor o e-mail inteiro."""
    if not isinstance(email, str) or "@" not in email:
        return ""
    user, _, dom = email.partition("@")
    return (user[:1] + "***@" + dom) if user else ""


def build_env(base, method, api_key=None) -> dict:
    """Ambiente do subprocesso Claude conforme o metodo. NUNCA mistura os dois.
    claude_ai: remove ANTHROPIC_API_KEY e ANTHROPIC_AUTH_TOKEN (sem fallback faturado).
    api_key:   so ANTHROPIC_API_KEY (a salva), sem AUTH_TOKEN."""
    env = {k: v for k, v in dict(base).items() if k not in CREDENTIAL_VARS}
    if method == METHOD_API_KEY and api_key:
        env["ANTHROPIC_API_KEY"] = api_key
    return env


def env_overrides(method, api_key=None) -> dict:
    """Overrides PASSADOS ao SDK (`ClaudeAgentOptions.env`, mesclado sobre os.environ). Variavel
    vazia vale como ausente no CLI (confirmado no 2.1.337). Assim os.environ do Orbita (terminais,
    projetos do usuario) nao e' tocado, mas a sessao Claude nunca herda credencial de outro metodo."""
    return {"ANTHROPIC_API_KEY": api_key if (method == METHOD_API_KEY and api_key) else "",
            "ANTHROPIC_AUTH_TOKEN": ""}


def decide_method(configured, has_key: bool, session_logged_in):
    """(metodo efetivo, origem). Explicito vence. Sem metodo salvo e com chave disponivel, so
    cai em api_key quando o CLI DISSE que nao ha login da assinatura (continuidade p/ quem ja
    usava so a chave); login ativo ou resposta inconclusiva => assinatura (nunca cobra calado)."""
    if configured in METHODS:
        return configured, "configurado"
    if has_key and session_logged_in is False:
        return METHOD_API_KEY, "inferido"
    return METHOD_CLAUDE_AI, "padrao"


def classify_http(status) -> str:
    """Resultado da validacao da API key a partir do HTTP. Nunca 'valid' sem 200."""
    if status == 200:
        return "valid"
    if status in (401, 403):
        return "invalid"
    if status == 429:
        return "rate_limited"
    if isinstance(status, int) and (status >= 500 or status == 529):
        return "provider_error"
    return "inconclusive"


def validate_api_key(key: str, http=None, timeout: float = 8.0) -> dict:
    """Valida a chave em GET /v1/models (nao gasta tokens). {'status': valid|invalid|rate_limited|
    provider_error|network_error|inconclusive|bad_format}. So 'valid' autoriza salvar."""
    if not valid_key_format(key):
        return {"status": "bad_format"}
    if http is None:
        def http(k):
            req = urllib.request.Request("https://api.anthropic.com/v1/models?limit=1",
                                         headers={"x-api-key": k, "anthropic-version": "2023-06-01"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.status
            except urllib.error.HTTPError as e:
                return e.code
    try:
        status = http(key)
    except (urllib.error.URLError, OSError, TimeoutError):
        return {"status": "network_error"}
    except Exception:                       # noqa: BLE001 - nunca propaga a chave em mensagem
        return {"status": "inconclusive"}
    return {"status": classify_http(status), "http": status if isinstance(status, int) else None}


# ── armazenamento da API key ────────────────────────────────────────────────────────────

def _dpapi(data: bytes, protect: bool) -> bytes:
    """CryptProtectData/CryptUnprotectData (escopo do usuario do Windows) via ctypes."""
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(data, len(data))
    inb = Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    outb = Blob()
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(inb), None, None, None, None, 0, ctypes.byref(outb)):
        raise OSError("DPAPI falhou")
    try:
        return ctypes.string_at(outb.pbData, outb.cbData)
    finally:
        kernel32.LocalFree(outb.pbData)


class SecretStore:
    """Guarda a API key. Windows: DPAPI (so o mesmo usuario do Windows decifra; a "chave de
    decifracao" e' a do proprio Windows, nao fica junto do segredo). Mac/Linux/Docker: arquivo
    0600 (sem alternativa portavel sem dependencia nova; risco residual documentado).
    O arquivo legado `.anthropic_api_key` (texto puro) continua LIDO, nunca apagado sozinho."""

    def __init__(self, state_dir, platform=None, protect=None, unprotect=None, legacy_dir=None):
        self.dir = state_dir
        self.legacy_dir = legacy_dir or state_dir     # onde o Orbita antigo gravava (Docker: /app, nao o volume)
        self.win = (platform or sys.platform) == "win32"
        self._protect = protect or (lambda b: _dpapi(b, True))
        self._unprotect = unprotect or (lambda b: _dpapi(b, False))

    @property
    def backend(self) -> str:
        return "dpapi" if self.win else "arquivo-0600"

    def _p(self, name):
        return os.path.join(self.dir, name)

    def load(self):
        """(chave|'', origem) — origem: dpapi | arquivo-0600 | arquivo-legado-texto-puro | ''."""
        if self.win and os.path.isfile(self._p(DPAPI_KEY_FILE)):
            try:
                blob = base64.b64decode(open(self._p(DPAPI_KEY_FILE), "rb").read())
                k = self._unprotect(blob).decode("utf-8").strip()
                if k:
                    return k, "dpapi"
            except Exception:                      # noqa: BLE001 - ilegivel: cai no legado
                pass
        for d in dict.fromkeys((self.dir, self.legacy_dir)):
            legacy = os.path.join(d, LEGACY_KEY_FILE)
            if os.path.isfile(legacy):
                try:
                    k = open(legacy, encoding="utf-8").read().strip()
                except OSError:
                    k = ""
                if k:
                    return k, ("arquivo-legado-texto-puro" if self.win else "arquivo-0600")
        return "", ""

    def save(self, key: str) -> str:
        """Grava a nova chave SO depois de validada pelo chamador. Escrita atomica; a anterior
        so e' substituida quando a nova ficou legivel (round-trip). Devolve a origem."""
        os.makedirs(self.dir, exist_ok=True)
        if self.win:
            target = self._p(DPAPI_KEY_FILE)
            tmp = target + ".tmp"
            with open(tmp, "wb") as f:
                f.write(base64.b64encode(self._protect(key.encode("utf-8"))))
            if self._unprotect(base64.b64decode(open(tmp, "rb").read())).decode("utf-8") != key:
                os.remove(tmp)
                raise OSError("round-trip do armazenamento seguro falhou")
            os.replace(tmp, target)
            for d in dict.fromkeys((self.dir, self.legacy_dir)):
                legacy = os.path.join(d, LEGACY_KEY_FILE)
                if os.path.isfile(legacy):           # substituicao explicita pelo usuario
                    os.remove(legacy)
            return "dpapi"
        target = self._p(LEGACY_KEY_FILE)
        tmp = target + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(key)
        os.replace(tmp, target)
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
        return "arquivo-0600"

    def remove(self) -> bool:
        """Remocao pedida pelo usuario (todas as copias da chave do Orbita)."""
        gone = False
        paths = [self._p(DPAPI_KEY_FILE)] + [os.path.join(d, LEGACY_KEY_FILE)
                                             for d in dict.fromkeys((self.dir, self.legacy_dir))]
        for path in paths:
            try:
                os.remove(path)
                gone = True
            except (FileNotFoundError, PermissionError):
                pass
        return gone


# ── contexto de autenticacao ────────────────────────────────────────────────────────────

class AnthropicAuth:
    """Estado + politica. Uma instancia por processo (claude_web.ANTH)."""

    def __init__(self, state_dir, environ=None, store=None, platform=None, home=None, now=time.time,
                 legacy_dir=None):
        self.state_dir = state_dir
        self.environ = os.environ if environ is None else environ
        self.store = store or SecretStore(state_dir, platform, legacy_dir=legacy_dir)
        self.home = home or os.path.expanduser("~")
        self.now = now
        self.lock = threading.RLock()
        self._effective = (METHOD_CLAUDE_AI, "padrao")
        self.last_probe = None              # resultado da ultima chamada real autorizada

    # -- config (metodo escolhido pelo usuario) ---------------------------------------------
    def _cfg_path(self):
        return os.path.join(self.state_dir, CONFIG_FILE)

    def load_config(self) -> dict:
        try:
            d = json.load(open(self._cfg_path(), encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_config(self, **upd) -> dict:
        with self.lock:
            cfg = self.load_config()
            cfg.update(upd)
            os.makedirs(self.state_dir, exist_ok=True)
            tmp = self._cfg_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self._cfg_path())
            return cfg

    def configured_method(self):
        m = self.load_config().get("method")
        return m if m in METHODS else None

    # -- chave disponivel e ambiente --------------------------------------------------------
    def external_credentials(self) -> list:
        """Nomes (sem valores) das credenciais Anthropic que o AMBIENTE do servidor ja traz."""
        return sorted(k for k in CREDENTIAL_VARS if (self.environ.get(k) or "").strip())

    def api_key(self):
        """(chave, origem). A salva pelo painel vence a variavel de ambiente externa."""
        k, src = self.store.load()
        if k:
            return k, src
        ext = (self.environ.get("ANTHROPIC_API_KEY") or "").strip()
        return (ext, "variavel-de-ambiente") if ext else ("", "")

    def env_for(self, method=None, base=None) -> dict:
        """Ambiente COMPLETO de um subprocesso Claude (login, status, Telegram) conforme o metodo."""
        method = method or self._effective[0]
        base = dict(self.environ if base is None else base)
        return build_env(base, method, self.api_key()[0] if method == METHOD_API_KEY else None)

    def sdk_env(self) -> dict:
        """Overrides p/ ClaudeAgentOptions.env (ver env_overrides)."""
        method = self._effective[0]
        return env_overrides(method, self.api_key()[0] if method == METHOD_API_KEY else None)

    def apply(self, status_fn=None):
        """Recalcula o metodo efetivo (NAO altera os.environ). `status_fn(env)` so e' usado quando
        nao ha metodo salvo e existe chave: nesse caso so cai em api_key se o CLI disser que nao
        ha login da assinatura."""
        with self.lock:
            cfg = self.configured_method()
            key, _src = self.api_key()
            logged = None
            if cfg is None and key and status_fn:
                try:
                    logged = status_fn(build_env(self.environ, METHOD_CLAUDE_AI)).get("logged_in")
                except Exception:                  # noqa: BLE001
                    logged = None
            self._effective = decide_method(cfg, bool(key), logged)
            return self._effective

    @property
    def effective(self):
        return self._effective

    # -- mutacoes explicitas ----------------------------------------------------------------
    def set_method(self, method: str, status_fn=None):
        if method not in METHODS:
            raise ValueError("metodo invalido")
        self.save_config(method=method, method_changed_at=int(self.now()))
        return self.apply(status_fn)

    def set_api_key(self, key: str, http=None, status_fn=None) -> dict:
        """Valida -> so entao grava e ativa. Qualquer resultado != valid preserva a anterior."""
        v = validate_api_key(key, http=http)
        if v["status"] != "valid":
            return {"saved": False, **v}
        try:
            backend = self.store.save(key)
        except OSError:
            return {"saved": False, "status": "store_error"}
        self.save_config(method=METHOD_API_KEY, method_changed_at=int(self.now()))
        self.apply(status_fn)
        return {"saved": True, "status": "valid", "backend": backend}

    def remove_api_key(self, status_fn=None) -> dict:
        had = self.store.remove()
        with self.lock:
            if self.configured_method() == METHOD_API_KEY:
                self.save_config(method=None)
        self.apply(status_fn)
        return {"removed": had}

    def mark_authenticated(self):
        self.save_config(last_authenticated_at=int(self.now()))

    # -- resolucao do estado ----------------------------------------------------------------
    def resolve(self, status_fn, cli_path="", include_private=True) -> dict:
        """Estado completo e honesto. `status_fn(env)` -> dict de claude_locator.auth_status(detail=True)
        (rodado com o ambiente EXATO que as sessoes recebem). Credencial em disco NAO vira 'operacional'."""
        with self.lock:
            cfg = self.configured_method()
            key, key_src = self.api_key()
            method, source = self._effective
            env = self.env_for(method)
            st = status_fn(env) if cli_path else {"logged_in": None, "method": "", "error": "Claude Code não encontrado"}
            info = st.get("info") or {}
            logged = st.get("logged_in")
            cli_method = st.get("method") or ""
            diverg = []
            if not cli_path:
                state = "error"
            elif logged is None:
                state = "inconclusive"
            elif logged is False:
                last_ok = self.load_config().get("last_authenticated_at")
                state = "session_expired" if (method == METHOD_CLAUDE_AI and last_ok) else \
                    ("not_configured" if (cfg is None and not key) else "disconnected")
            else:
                state = "authenticated"
            if logged:
                want = "claude.ai" if method == METHOD_CLAUDE_AI else "api_key"
                if cli_method != want:
                    diverg.append({"code": "method_mismatch",
                                   "message": "O método escolhido é %s, mas o Claude Code está usando %s."
                                              % (method, cli_method or "outro método")})
            ext = self.external_credentials()
            if method == METHOD_CLAUDE_AI and ext:
                diverg.append({"code": "env_credential_ignored",
                               "message": "Há %s no ambiente do servidor; o Órbita o IGNORA para não cobrar "
                                          "pela API enquanto você usa a assinatura." % " e ".join(ext)})
            if method == METHOD_CLAUDE_AI and key and cfg is None:
                diverg.append({"code": "stored_key_unused",
                               "message": "Existe uma API key salva, mas ela não é usada (método: assinatura)."})
            if source == "inferido":
                diverg.append({"code": "method_inferred",
                               "message": "Método inferido (só há API key). Confirme em “Usar API key” para fixá-lo."})
            if any(self.environ.get(v) for v in PROVIDER_VARS):
                diverg.append({"code": "provider_override",
                               "message": "Variáveis de provedor alternativo (Bedrock/Vertex/BASE_URL) estão ativas."})
            if diverg and state == "authenticated":
                state = "divergent"
            cfgdir = info.get("configDirectory") or ""
            default_dir = os.path.join(self.home, ".claude")
            shared = bool(cfgdir) and os.path.normcase(os.path.normpath(cfgdir)) == \
                os.path.normcase(os.path.normpath(default_dir)) and not self.environ.get("CLAUDE_CONFIG_DIR")
            out = {
                "provider": "anthropic",
                "configured_method": cfg, "effective_method": method, "method_source": source,
                "state": state,
                "logged_in": logged, "cli_auth_method": cli_method,
                "api_key_available": bool(key), "billing_warning": method == METHOD_API_KEY,
                "divergences": diverg,
                "operational": self.last_probe or {"known": False},
                "checked_at": int(self.now()), "error": st.get("error") or "",
            }
            if include_private:
                out.update({
                    "account": mask_email(info.get("email")), "plan": info.get("subscriptionType") or "",
                    "expires_at": info.get("loginExpiresAt"), "config_dir": cfgdir,
                    "shared_profile": shared, "api_key_source": key_src,
                    "api_key_storage": self.store.backend, "cli_path": cli_path,
                    "affects": ["abas Claude (SDK)", "gateway /api/ask*", "bot do Telegram"],
                })
            return out


# ── chamada real (consome limite) — so com autorizacao explicita ────────────────────────

def probe_model(cli_path, env, run=None, timeout=60.0) -> dict:
    """UMA chamada minima ao modelo. Chamador deve ter exigido confirmacao explicita do usuario.
    Resultado sem texto bruto: {'known':True,'ok':bool,'kind':ok|limit|auth|network|error}."""
    run = run or subprocess.run
    kw = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    try:
        r = run([cli_path, "-p", "Responda apenas: ok", "--model", "haiku", "--output-format", "json"],
                capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, env=env,
                encoding="utf-8", errors="replace", **kw)
    except subprocess.TimeoutExpired:
        return {"known": True, "ok": False, "kind": "network", "at": int(time.time())}
    except OSError:
        return {"known": True, "ok": False, "kind": "error", "at": int(time.time())}
    blob = ((r.stdout or "") + " " + (r.stderr or "")).lower()
    kind = "ok"
    if r.returncode != 0 or '"is_error":true' in blob.replace(" ", ""):
        if any(w in blob for w in ("rate limit", "usage limit", "limit reached", "429", "overloaded")):
            kind = "limit"
        elif any(w in blob for w in ("login", "401", "unauthorized", "invalid api key", "authentication")):
            kind = "auth"
        elif any(w in blob for w in ("enotfound", "econn", "network", "timed out", "getaddrinfo")):
            kind = "network"
        else:
            kind = "error"
    return {"known": True, "ok": kind == "ok", "kind": kind, "at": int(time.time())}


# ── login oficial (claude auth login --claudeai) ────────────────────────────────────────

class Busy(Exception):
    """Ja existe uma autenticacao em andamento (de qualquer usuario)."""


class LoginManager:
    """UMA sessao de login por vez, dona = quem iniciou. A URL/estado so saem para o dono.
    O sucesso NAO vem de palavras-chave: vem do exit 0 do CLI + `auth status` confirmando."""

    ACTIVE = ("starting", "awaiting_browser", "authenticating", "verifying")

    def __init__(self, popen=subprocess.Popen, verify=None, on_success=None, timeout=LOGIN_TIMEOUT,
                 clock=time.monotonic, popen_kwargs=None):
        self._popen, self._verify, self._on_success = popen, verify, on_success
        self.timeout, self._clock = timeout, clock
        self._kw = popen_kwargs or {}
        self._lock = threading.Lock()
        self._s = None

    def start(self, owner, cmd, env, kind="login") -> dict:
        with self._lock:
            s = self._s
            if s and s["state"] in self.ACTIVE:
                if s["owner"] == owner:
                    return self._view(s, True)
                raise Busy()
            proc = self._popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace", bufsize=1, env=env, **self._kw)
            s = {"id": secrets.token_urlsafe(12), "owner": owner, "state": "starting", "url": None,
                 "error": "", "kind": kind, "started": self._clock(), "code_sent": False,
                 "proc": proc, "done": threading.Event()}
            self._s = s
        threading.Thread(target=self._reader, args=(s,), daemon=True).start()
        threading.Thread(target=self._watchdog, args=(s,), daemon=True).start()
        return self._view(s, True)

    def _set(self, s, state, error=""):
        with self._lock:
            if s["state"] in self.ACTIVE:
                s["state"], s["error"] = state, error
                if state not in self.ACTIVE:
                    s["done"].set()

    def _reader(self, s):
        proc = s["proc"]
        try:
            for line in proc.stdout:               # a linha NUNCA e' registrada em log
                if not s["url"]:
                    u = official_url(line)
                    if u:
                        with self._lock:
                            s["url"] = u
                            if s["state"] == "starting":
                                s["state"] = "awaiting_browser"
            rc = proc.wait()
        except Exception:                          # noqa: BLE001
            self._set(s, "failed", "O processo de login falhou de forma inesperada.")
            return
        with self._lock:
            if s["state"] not in self.ACTIVE:      # cancelado/expirado enquanto lia
                return
            s["state"] = "verifying"
        if rc != 0:
            self._set(s, "failed", "O Claude Code encerrou o login com erro (código %s). Tente de novo." % rc)
            return
        try:
            st = self._verify() if self._verify else {"logged_in": True}
        except Exception:                          # noqa: BLE001
            st = {"logged_in": None}
        if st.get("logged_in") is True:
            if self._on_success:
                try:
                    self._on_success()
                except Exception:                  # noqa: BLE001
                    pass
            self._set(s, "success")
        elif st.get("logged_in") is False:
            self._set(s, "failed", "O login terminou, mas o Claude Code não mostra uma conta autenticada.")
        else:
            self._set(s, "failed", "O login terminou, mas não foi possível confirmar a conta. Use “Verificar status”.")

    def _watchdog(self, s):
        if s["done"].wait(self.timeout):
            return
        self._set(s, "timeout", "Tempo esgotado aguardando a autenticação.")
        self._kill(s)

    @staticmethod
    def _kill(s):
        p = s["proc"]
        try:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(3)
                except Exception:                  # noqa: BLE001
                    p.kill()
        except Exception:                          # noqa: BLE001
            pass

    def submit_code(self, owner, sid, code) -> str:
        """'ok' | 'forbidden' | 'no_session' | 'bad_code' | 'already_sent' | 'not_ready'."""
        with self._lock:
            s = self._s
            if not s or s["id"] != sid or s["state"] not in self.ACTIVE:
                return "no_session"
            if s["owner"] != owner:
                return "forbidden"
            if not valid_code_format(code):
                return "bad_code"
            if s["code_sent"]:
                return "already_sent"
            if not s["url"]:
                return "not_ready"
            s["code_sent"], s["state"] = True, "authenticating"
            proc = s["proc"]
        try:
            proc.stdin.write(code + "\n")
            proc.stdin.flush()
        except Exception:                          # noqa: BLE001
            self._set(s, "failed", "Não foi possível enviar o código ao Claude Code.")
        return "ok"

    def cancel(self, owner, sid) -> str:
        with self._lock:
            s = self._s
            if not s or s["id"] != sid or s["state"] not in self.ACTIVE:
                return "no_session"
            if s["owner"] != owner:
                return "forbidden"
        self._set(s, "cancelled")
        self._kill(s)
        return "ok"

    def shutdown(self):
        s = self._s
        if s and s["state"] in self.ACTIVE:
            self._set(s, "cancelled")
            self._kill(s)

    def _view(self, s, mine):
        v = {"active": s["state"] in self.ACTIVE, "state": s["state"], "kind": s["kind"],
             "session_id": s["id"] if mine else None, "error": s["error"] if mine else "",
             "url": s["url"] if mine else None, "code_sent": s["code_sent"] if mine else False,
             "elapsed": int(self._clock() - s["started"]), "timeout": int(self.timeout)}
        if not mine:
            v.update(state="busy_other", url=None)
        return v

    def view(self, owner):
        """Estado para `owner`. Para os outros so 'busy_other' (sem URL, sem id)."""
        with self._lock:
            s = self._s
            if not s:
                return {"active": False, "state": "idle"}
            return self._view(s, s["owner"] == owner)
