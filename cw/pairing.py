# -*- coding: utf-8 -*-
"""Pareamento do celular por QR Code (funcoes puras, sem estado global do servidor).

O PC gera um codigo aleatorio (32 bytes), de uso unico, que expira em 10 minutos e e'
guardado SO como hash. O link `/pair?code=...` vai no QR. Ao abrir no celular o servidor
troca o codigo por uma sessao de dispositivo (cookie HttpOnly de 30 dias) ou, se ainda nao
ha administrador, libera a criacao do administrador no proprio celular.
"""
import hashlib
import re
import secrets
import threading
import time
from collections import deque
from urllib.parse import quote

CODE_TTL_SECONDS = 600            # 10 minutos
PAIR_MAX_ATTEMPTS = 10            # por IP ...
PAIR_WINDOW_SECONDS = 600         # ... a cada 10 minutos
PAIR_COOKIE = "pair_code"         # libera "Criar administrador" no celular (sem admin ainda)

# Host que um navegador DO PROPRIO PC usa. Gerar codigo sem login exige conexao loopback E
# este Host: isso so FECHA a porta (DNS rebinding); nunca concede acesso a ninguem.
_LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})


def new_code() -> str:
    """32 bytes aleatorios em base64url (43 caracteres)."""
    return secrets.token_urlsafe(32)


def hash_code(code: str) -> str:
    return hashlib.sha256(str(code or "").encode("utf-8")).hexdigest()


def plausible_code(code) -> bool:
    """Formato do que new_code() gera; barra lixo antes de ir ao banco."""
    return isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_-]{43}", code) is not None


def host_is_local(host_header: str) -> bool:
    h = (host_header or "").strip().lower()
    if h.startswith("["):
        h = h.split("]")[0] + "]"
    else:
        h = h.split(":")[0]
    return h in _LOCAL_HOSTS


def pair_url(base: str, code: str) -> str:
    return f"{base.rstrip('/')}/pair?code={quote(code, safe='')}"


def build_pair_links(*, port, code, ts_ip, lan, public_url="", server_mode=False, https_url="") -> dict:
    """Links de pareamento (mesma logica de build_mobile_links, mas /pair?code=...).

    `warn_http`: o link da rede de casa e' HTTP puro (so para rede confiavel); o do
    Tailscale e' criptografado pelo proprio Tailscale; o publico depende do https dele.
    """
    out = {"tailscale": None, "lan": None, "public": None,
           "available": bool(public_url) or not server_mode}
    if server_mode and not public_url:
        return out
    if public_url:
        out["public"] = pair_url(public_url, code)
        return out
    if https_url:                                   # Tailscale Serve: único em que o microfone funciona
        out["https"] = pair_url(https_url, code)
    if ts_ip:
        out["tailscale"] = pair_url(f"http://{ts_ip}:{port}", code)
    if lan and lan != "127.0.0.1":
        out["lan"] = pair_url(f"http://{lan}:{port}", code)
    return out


def device_name(user_agent: str) -> str:
    """Nome amigavel deduzido do user agent: "iPhone · Safari", "Android · Chrome"..."""
    ua = user_agent or ""
    if not ua:
        return "Dispositivo"
    if "iPhone" in ua:
        dev = "iPhone"
    elif "iPad" in ua:
        dev = "iPad"
    elif "Android" in ua:
        dev = "Android"
    elif "Windows" in ua:
        dev = "Windows"
    elif "Macintosh" in ua or "Mac OS X" in ua:
        dev = "Mac"
    elif "Linux" in ua or "X11" in ua:
        dev = "Linux"
    else:
        dev = "Dispositivo"
    if re.search(r"EdgiOS|EdgA?/|Edg/", ua):
        br = "Edge"
    elif re.search(r"OPR/|Opera", ua):
        br = "Opera"
    elif re.search(r"SamsungBrowser", ua):
        br = "Samsung Internet"
    elif re.search(r"FxiOS|Firefox", ua):
        br = "Firefox"
    elif re.search(r"CriOS|Chrome/", ua):
        br = "Chrome"
    elif "Safari/" in ua or "Version/" in ua:
        br = "Safari"
    else:
        br = ""
    return f"{dev} · {br}" if br else dev


class AttemptLimiter:
    """Janela deslizante por chave (IP): no maximo `max_attempts` por `window` segundos."""

    def __init__(self, max_attempts=PAIR_MAX_ATTEMPTS, window=PAIR_WINDOW_SECONDS, clock=time.monotonic):
        self.max, self.window, self.clock = max_attempts, window, clock
        self._hits = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> bool:
        """Registra uma tentativa. True = permitida; False = passou do limite."""
        now = self.clock()
        with self._lock:
            q = self._hits.setdefault(key, deque())
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.max:
                return False
            q.append(now)
            if len(self._hits) > 5000:           # nao deixa a tabela crescer sem fim
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                    self._hits.pop(k, None)
            return True
