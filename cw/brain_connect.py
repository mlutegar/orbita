"""Brain-P2 — Órbita Brain Connect.

Associa cada projeto do Órbita a UMA conversa já existente do ChatGPT (o "Brain" do projeto) e apoia a
transferência assistida de prompts (Brain -> Órbita) e de relatórios (Órbita -> Brain).

O que este módulo NÃO faz (por desenho, ver docs/brain/P2_BRAIN_CONNECT.md):
  * não acessa o ChatGPT (nenhuma requisição de rede, nenhuma URL buscada no servidor);
  * não guarda cookies, tokens nem credenciais; não lê conversas;
  * não executa nada: só valida, normaliza, analisa texto e guarda metadados.

Módulo puro: sem dependência de claude_web.py. O arquivo de dados é sempre passado por parâmetro.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import time
from urllib.parse import urlsplit

OPEN_PREFS = ("window", "tab")          # modalidades realmente suportadas (ver doc)
DEFAULT_OPEN_PREF = "window"
MAX_URL_LEN = 400
MAX_NAME_LEN = 60
MAX_LINKS_PER_PROJECT = 200
IMPORT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,80}$")

# O ChatGPT hoje responde com `Content-Security-Policy: frame-ancestors 'self' chrome-extension://...`.
# Logo, um <iframe> do Órbita é bloqueado pelo navegador. Constante exposta à UI (sem rede).
EMBED_SUPPORTED = False
EMBED_REASON = (
    "O ChatGPT bloqueia a exibição dentro de outros sites (CSP frame-ancestors), então a conversa "
    "abre em uma janela própria. O Órbita não contorna essa proteção."
)

_ALLOWED_HOSTS = {"chatgpt.com", "www.chatgpt.com", "chat.openai.com"}
_UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
_CONV_PATHS = (
    re.compile(rf"^/c/{_UUID}$"),                                   # /c/<uuid>
    re.compile(rf"^/g/[A-Za-z0-9_-]+(?:-[A-Za-z0-9_-]+)*/c/{_UUID}$"),  # /g/<gpt-ou-projeto>/c/<uuid>
)
_LOCK = threading.Lock()


# ── Validação de URL ────────────────────────────────────────────────────────────────────────────

def validate_brain_url(raw) -> tuple[bool, str, str]:
    """(ok, url_normalizada, erro). Aceita só conversa do ChatGPT em https; descarta query/fragmento."""
    if not isinstance(raw, str):
        return False, "", "Informe a URL da conversa."
    s = raw.strip()
    if not s:
        return False, "", "Informe a URL da conversa."
    if len(s) > MAX_URL_LEN:
        return False, "", "URL longa demais."
    if any(ord(c) < 32 or c in "\\ <>\"'`" for c in s):
        return False, "", "URL contém caracteres inválidos."
    try:
        u = urlsplit(s)
    except ValueError:
        return False, "", "URL inválida."
    if u.scheme.lower() != "https":
        return False, "", "Use uma URL https:// do ChatGPT."
    if u.username or u.password:
        return False, "", "A URL não pode conter usuário/senha."
    try:
        port = u.port
    except ValueError:
        return False, "", "URL inválida."
    if port not in (None, 443):
        return False, "", "A URL não pode ter porta."
    host = (u.hostname or "").lower()
    if host not in _ALLOWED_HOSTS:
        return False, "", "A URL precisa ser de chatgpt.com."
    path = u.path.rstrip("/")
    if not any(rx.match(path) for rx in _CONV_PATHS):
        return False, "", "Use o link de uma conversa (…/c/<id>) do ChatGPT."
    return True, f"https://{host}{path}", ""


def url_fingerprint(url: str) -> str:
    """Identificação curta para logs/UI sem expor a URL privada."""
    return hashlib.sha256((url or "").encode("utf-8")).hexdigest()[:8]


def mask_url(url: str) -> str:
    """Exibição reduzida (chatgpt.com/…/c/<8 primeiros do id>…) para locais onde a URL inteira não deve aparecer."""
    m = re.search(rf"/c/({_UUID})$", url or "")
    return f"chatgpt.com/…/c/{m.group(1)[:8]}…" if m else ""


# ── Persistência (arquivo JSON privado, fora do Git: claude_web_*.json está no .gitignore) ─────────

def _read(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _write(path: str, data: dict) -> None:
    d = os.path.dirname(path) or "."
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".brain_", suffix=".tmp", dir=d)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        try:
            os.chmod(tmp, 0o600)          # URL privada: só o dono lê (no Windows o chmod é parcial/ignorado)
        except OSError:
            pass
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _empty() -> dict:
    return {"enabled": False, "name": "", "url": "", "open_pref": DEFAULT_OPEN_PREF, "links": []}


def get_config(path: str, npath: str) -> dict:
    """Configuração do projeto `npath` (chave = caminho normalizado). Nunca mistura projetos."""
    with _LOCK:
        rec = _read(path).get(npath)
    cfg = _empty()
    if isinstance(rec, dict):
        for k in ("enabled", "name", "url", "open_pref"):
            if k in rec:
                cfg[k] = rec[k]
        cfg["links"] = rec.get("links") if isinstance(rec.get("links"), list) else []
    if cfg["open_pref"] not in OPEN_PREFS:
        cfg["open_pref"] = DEFAULT_OPEN_PREF
    cfg["configured"] = bool(cfg["url"])
    return cfg


def public_config(cfg: dict) -> dict:
    """Visão enviada ao frontend (sem a lista de vínculos)."""
    return {k: cfg[k] for k in ("enabled", "name", "url", "open_pref", "configured")} | {
        "embed_supported": EMBED_SUPPORTED, "embed_reason": EMBED_REASON,
        "open_prefs": list(OPEN_PREFS),
    }


def set_config(path: str, npath: str, *, enabled, name, url, open_pref) -> tuple[bool, dict, str]:
    """Valida e grava. URL vazia = sem associação (só permitido com enabled=False)."""
    name = (name or "").strip()[:MAX_NAME_LEN] if isinstance(name, str) else ""
    pref = open_pref if open_pref in OPEN_PREFS else DEFAULT_OPEN_PREF
    url = (url or "").strip() if isinstance(url, str) else ""
    if url:
        ok, norm_url, err = validate_brain_url(url)
        if not ok:
            return False, {}, err
        url = norm_url
    elif enabled:
        return False, {}, "Informe a URL da conversa para habilitar o Brain."
    with _LOCK:
        data = _read(path)
        rec = data.get(npath) if isinstance(data.get(npath), dict) else {}
        rec.update({"enabled": bool(enabled) and bool(url), "name": name, "url": url, "open_pref": pref})
        rec.setdefault("links", [])
        data[npath] = rec
        _write(path, data)
    return True, get_config(path, npath), ""


def remove_config(path: str, npath: str) -> bool:
    """Remove a associação (URL, nome, habilitação). Os vínculos de auditoria (metadados) permanecem."""
    with _LOCK:
        data = _read(path)
        rec = data.get(npath)
        if not isinstance(rec, dict):
            return False
        links = rec.get("links") if isinstance(rec.get("links"), list) else []
        if links:
            data[npath] = {"enabled": False, "name": "", "url": "", "open_pref": DEFAULT_OPEN_PREF, "links": links}
        else:
            data.pop(npath, None)
        _write(path, data)
    return True


# ── Análise de prompt importado ─────────────────────────────────────────────────────────────────

# P0, P1, P1a, P1b, P1d, P96, P2.1 — aceita prefixo "Brain-", "Prompt", "#", "—". Procura no cabeçalho.
_PID = r"P\d{1,3}(?:\.\d+)?[a-z]?(?:\.\d+)?"
_PID_RES = (
    re.compile(rf"(?im)^[#>\s*_`-]*(?:Brain[-\s]*)?(?:Prompt\s+)?({_PID})\b(?!\w)"),
    re.compile(rf"(?i)\b(?:Brain[-\s]|Prompt\s+(?:n[º°o.]?\s*)?)({_PID})\b(?!\w)"),
)


def extract_prompt_id(text: str) -> str:
    """Número do prompt ('P1d') no cabeçalho do texto, ou ''. Só olha o começo (primeiros ~800 chars)."""
    head = (text or "")[:800]
    for rx in _PID_RES:
        m = rx.search(head)
        if m:
            pid = m.group(1)
            return "P" + pid[1:].lower() if pid[0] in "pP" else pid
    return ""


def suggest_tab_name(project_name: str, prompt_id: str, existing_names=()) -> str:
    """'Órbita — P1d'. Sem sobrescrever: se já existe aba com o mesmo nome, acrescenta ' (2)', ' (3)'..."""
    base = (project_name or "").strip() or "Projeto"
    name = f"{base} — {prompt_id}" if prompt_id else f"{base} — Brain"
    taken = {str(n).strip().lower() for n in (existing_names or [])}
    if name.lower() not in taken:
        return name
    i = 2
    while f"{name} ({i})".lower() in taken:
        i += 1
    return f"{name} ({i})"


# Padrões de conteúdo que normalmente não deveria sair do Órbita. Só os RÓTULOS são devolvidos (nunca o valor).
_SENSITIVE = (
    ("chave de API (sk-…)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("token GitHub", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("chave AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("chave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("token Bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{24,}")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
    ("variável de ambiente com segredo", re.compile(
        r"(?im)^\s*(?:export\s+)?[A-Z][A-Z0-9_]*(?:SECRET|PASSWORD|PASSWD|TOKEN|API_KEY|PRIVATE_KEY)[A-Z0-9_]*\s*=\s*\S+")),
    ("URL privada do ChatGPT", re.compile(r"https://(?:www\.)?chatgpt\.com/(?:g/[^\s)]+/)?c/" + _UUID)),
)


def scan_sensitive(text: str) -> list[str]:
    """Rótulos dos tipos de conteúdo sensível encontrados (sem valores). Apenas aviso: nada é removido."""
    t = text or ""
    return [label for label, rx in _SENSITIVE if rx.search(t)]


def analyze_text(text: str, project_name: str = "", existing_names=()) -> dict:
    """Resumo do texto antes do envio: tamanho, linhas, id do prompt, nome sugerido, avisos. Não altera o texto."""
    t = text if isinstance(text, str) else ""
    pid = extract_prompt_id(t)
    return {
        "chars": len(t),
        "lines": t.count("\n") + 1 if t else 0,
        "sha256": hashlib.sha256(t.encode("utf-8")).hexdigest(),
        "prompt_id": pid,
        "suggested_name": suggest_tab_name(project_name, pid, existing_names),
        "sensitive": scan_sensitive(t),
        "code_blocks": len(re.findall(r"(?m)^\s*```", t)) // 2,
    }


# ── Vínculos: projeto ↔ prompt importado ↔ sessão ↔ execução ↔ relatório ────────────────────────
# Guarda só metadados (id, hash, tamanho, chave da sessão, horários). O CONTEÚDO não é gravado aqui.

def _links(rec: dict) -> list:
    return rec.setdefault("links", []) if isinstance(rec, dict) else []


def record_import(path: str, npath: str, *, import_id: str, session_key: str, prompt_id: str,
                  sha256: str, chars: int, new_session: bool = False, draft: bool = False) -> tuple[bool, dict, str]:
    """Registra a confirmação de um prompt importado. Idempotente por import_id (anti duplo clique/reenvio).

    Retorna (primeira_vez, vínculo, erro). primeira_vez=False => o chamador NÃO deve enviar de novo."""
    if not IMPORT_ID_RE.match(str(import_id or "")):
        return False, {}, "import_id inválido"
    with _LOCK:
        data = _read(path)
        rec = data.get(npath) if isinstance(data.get(npath), dict) else _empty()
        links = _links(rec)
        for ln in links:
            if ln.get("import_id") == import_id:
                return False, ln, ""
        ln = {
            "import_id": import_id, "prompt_id": str(prompt_id or "")[:20], "session_key": str(session_key or ""),
            "sha256": str(sha256 or "")[:64], "chars": int(chars or 0), "new_session": bool(new_session),
            "draft": bool(draft), "imported_at": time.time(), "report": None,
        }
        links.append(ln)
        del links[:-MAX_LINKS_PER_PROJECT]
        data[npath] = rec
        _write(path, data)
    return True, ln, ""


def record_report(path: str, npath: str, *, session_key: str, mode: str, chars: int, sha256: str,
                  import_id: str = "") -> dict:
    """Registra que um relatório da sessão foi encaminhado ao Brain. Liga ao prompt importado dessa sessão."""
    with _LOCK:
        data = _read(path)
        rec = data.get(npath) if isinstance(data.get(npath), dict) else _empty()
        links = _links(rec)
        target = None
        for ln in reversed(links):
            if (import_id and ln.get("import_id") == import_id) or (not import_id and ln.get("session_key") == session_key):
                target = ln
                break
        report = {"mode": str(mode)[:20], "chars": int(chars or 0), "sha256": str(sha256 or "")[:64], "sent_at": time.time()}
        if target is None:     # relatório de uma sessão sem prompt importado: registro próprio
            target = {"import_id": "", "prompt_id": "", "session_key": str(session_key or ""), "sha256": "",
                      "chars": 0, "new_session": False, "imported_at": None, "report": None}
            links.append(target)
            del links[:-MAX_LINKS_PER_PROJECT]
        target["report"] = report
        data[npath] = rec
        _write(path, data)
    return target


def list_links(path: str, npath: str) -> list:
    return list(get_config(path, npath)["links"])


# ── Relatório: seleção de trechos do transcript (Órbita -> Brain) ───────────────────────────────

def build_report(items: list, mode: str, n: int = 5) -> dict:
    """Monta o texto do relatório a partir do transcript. Devolve conteúdo COMPLETO (sem truncar).

    mode: 'last'    última resposta completa do assistente;
          'final'   todas as respostas desde a última mensagem do usuário (relatório final da execução);
          'history' as últimas `n` respostas do assistente.
    Só entram mensagens do assistente: logs de ferramentas, erros e mensagens de sistema ficam de fora."""
    items = [i for i in (items or []) if isinstance(i, dict)]
    texts = [i for i in items if i.get("type") == "assistant" and str(i.get("text") or "").strip()]
    if mode == "last":
        sel = texts[-1:]
    elif mode == "final":
        last_user = max((idx for idx, i in enumerate(items) if i.get("type") == "user"), default=-1)
        sel = [i for idx, i in enumerate(items) if idx > last_user
               and i.get("type") == "assistant" and str(i.get("text") or "").strip()]
    elif mode == "history":
        sel = texts[-max(1, min(int(n or 5), 50)):]
    else:
        return {"ok": False, "error": "modo inválido", "text": "", "chars": 0, "count": 0}
    body = "\n\n---\n\n".join(str(i["text"]).strip() for i in sel)
    return {"ok": True, "text": body, "chars": len(body), "count": len(sel),
            "sensitive": scan_sensitive(body)}
