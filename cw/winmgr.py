# -*- coding: utf-8 -*-
"""Registro de janelas nativas do Orbita (P1.4 - multiplas janelas).

So logica pura e testavel (sem GUI): ids, limite, anti-duplo-clique, validacao do
que o cliente pode pedir, persistencia/restauracao com sanitizacao de geometria.
Quem toca no pywebview e' o `AppController` (cw/appwindow.py).

Principios (ver docs/brain/P1_4_MULTI_WINDOW.md):
  - Uma instancia do backend; as janelas sao so views do MESMO servidor HTTP.
  - O cliente nunca fornece URL, caminho ou comando: so um id de janela e/ou a
    chave de uma aba que JA existe no servidor. A URL e' montada aqui.
  - Abrir/mover/restaurar nunca cria sessao do Claude nem reenvia prompt.
"""
import json
import os
import re
import threading
import time
import uuid

PRIMARY_ID = "main"
# Teto de janelas (principal + secundarias). Cada janela mantem 1 conexao SSE aberta e o Chromium
# (WebView2/WKWebView) limita a 6 conexoes HTTP/1.1 simultaneas por host, compartilhadas por TODAS as
# janelas do mesmo perfil: com 6 SSE as chamadas de API ficariam na fila (carregamento infinito).
# 5 janelas = 5 SSE + 1 conexao livre. Medido em docs/brain/P1_4_MULTI_WINDOW.md.
MAX_WINDOWS = 5
OPEN_COOLDOWN = 1.0                 # s: cliques repetidos no mesmo pedido viram um so
STATE_FILE = "orbita_windows.json"
SETTINGS_KEY = "restore_windows"

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
# chave de aba: "<caminho>::<uuid>" - sem controle/quebra de linha, tamanho limitado
_KEY_BAD = re.compile(r"[\x00-\x1f\x7f]")
MAX_KEY_LEN = 1024


def valid_window_id(wid) -> bool:
    return isinstance(wid, str) and bool(_ID_RE.match(wid))


def valid_tab_key(key) -> bool:
    """Forma aceitavel de chave de aba (a existencia e' conferida pelo servidor)."""
    return (isinstance(key, str) and 0 < len(key) <= MAX_KEY_LEN
            and not _KEY_BAD.search(key))


def new_window_id() -> str:
    return "w" + uuid.uuid4().hex[:8]


def build_url(base_url: str, wid: str, key: str = None) -> str:
    """URL da janela = origem do proprio Orbita (127.0.0.1:porta) + ?t= do app
    + ?w=<id> (+ &key=<aba>). `base_url` e' a URL local ja usada pela janela
    principal; nada vem do cliente alem de `wid`/`key` validados."""
    from urllib.parse import quote, urlparse, parse_qs
    u = urlparse(base_url)
    tok = (parse_qs(u.query).get("t") or [""])[0]
    q = []
    if tok:
        q.append("t=" + quote(tok, safe=""))
    if wid != PRIMARY_ID:
        if not valid_window_id(wid):
            raise ValueError("id de janela invalido")
        q.append("w=" + wid)
    if key:
        if not valid_tab_key(key):
            raise ValueError("chave de aba invalida")
        q.append("key=" + quote(key, safe=""))
    return f"{u.scheme}://{u.netloc}/" + ("?" + "&".join(q) if q else "")


class Registry:
    """Estado das janelas (thread-safe). Guarda dados, nao objetos de GUI."""

    def __init__(self, max_windows: int = MAX_WINDOWS, clock=time.monotonic):
        self._lock = threading.RLock()
        self._w = {}                 # id -> dict(id, key, primary, hidden, created)
        self._recent = {}            # chave de dedupe -> (instante, id)
        self.max = max_windows
        self._clock = clock

    # ---- consulta ----
    def snapshot(self) -> list:
        with self._lock:
            return [dict(v) for v in sorted(self._w.values(), key=lambda r: r["created"])]

    def get(self, wid):
        with self._lock:
            r = self._w.get(wid)
            return dict(r) if r else None

    def ids(self) -> list:
        with self._lock:
            return list(self._w)

    def visible_count(self) -> int:
        with self._lock:
            return sum(1 for r in self._w.values() if not r["hidden"])

    def __len__(self):
        with self._lock:
            return len(self._w)

    # ---- mutacao ----
    def reserve(self, key: str = None, dedupe: str = None):
        """Reserva uma vaga para uma janela nova. Devolve (id, None) ou
        (None, motivo): 'limit' | 'duplicate:<id>'. `dedupe` identifica o pedido
        (ex.: 'open:<chave>'); o mesmo pedido dentro de OPEN_COOLDOWN devolve a
        janela que ja foi aberta em vez de abrir outra."""
        with self._lock:
            now = self._clock()
            for k in [k for k, (t, _i) in self._recent.items() if now - t > 30]:
                self._recent.pop(k, None)
            if dedupe:
                hit = self._recent.get(dedupe)
                if hit and now - hit[0] < OPEN_COOLDOWN:
                    return None, "duplicate:" + hit[1]
            if len(self._w) >= self.max:
                return None, "limit"
            wid = new_window_id()
            while wid in self._w:
                wid = new_window_id()
            self._w[wid] = {"id": wid, "key": key, "primary": False,
                            "hidden": False, "created": now}
            if dedupe:
                self._recent[dedupe] = (now, wid)
            return wid, None

    def add_primary(self, key: str = None):
        with self._lock:
            self._w[PRIMARY_ID] = {"id": PRIMARY_ID, "key": key, "primary": True,
                                   "hidden": False, "created": self._clock() - 1e6}
            return PRIMARY_ID

    def set_key(self, wid, key) -> bool:
        with self._lock:
            r = self._w.get(wid)
            if r is None:
                return False
            r["key"] = key if (key is None or valid_tab_key(key)) else r["key"]
            return True

    def set_hidden(self, wid, hidden: bool) -> bool:
        with self._lock:
            r = self._w.get(wid)
            if r is None:
                return False
            r["hidden"] = bool(hidden)
            return True

    def remove(self, wid) -> bool:
        with self._lock:
            return self._w.pop(wid, None) is not None


# ── persistencia / restauracao ───────────────────────────────────────────────

def load_saved(data_dir: str) -> dict:
    try:
        with open(os.path.join(data_dir, STATE_FILE), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_saved(data_dir: str, d: dict) -> None:
    path = os.path.join(data_dir, STATE_FILE)
    tmp = path + f".{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass


def restore_plan(saved: dict, screens=None, known_keys=None, max_windows: int = MAX_WINDOWS) -> list:
    """Janelas SECUNDARIAS a recriar a partir do que foi salvo. Cada item:
    {key, width, height, x, y} com geometria sanitizada (monitor desconectado ->
    x/y None e o sistema posiciona). `key` so e' mantida se a aba ainda existe
    (`known_keys`); senao a janela abre sem conversa selecionada. Nunca inclui
    prompt, texto ou execucao: restaurar so reabre a visualizacao."""
    from cw.appwindow import sanitize_geometry
    if not saved.get(SETTINGS_KEY):
        return []
    out = []
    for r in (saved.get("windows") or [])[: max(0, max_windows - 1)]:
        if not isinstance(r, dict) or r.get("primary"):
            continue
        g = sanitize_geometry(r, screens)
        k = r.get("key")
        if not valid_tab_key(k) or (known_keys is not None and k not in known_keys):
            k = None
        out.append({"key": k, **g})
    return out
