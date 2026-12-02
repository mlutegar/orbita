"""P44 - Quick Prompts em cards: modelo, validacao e migracao dos prompts antigos (lista de textos).

Card:
  id, name (nome curto do chip), icon (nome lucide em kebab-case), text (markdown, varias linhas),
  action: insert | send | queue,
  scope: all | projects  (+ projects: [caminhos]),
  enabled: bool,
  devices: both | mobile | desktop
"""
import re
import secrets

ACTIONS = ("insert", "send", "queue")
DEVICES = ("both", "mobile", "desktop")
SCOPES = ("all", "projects")
NAME_MAX = 34
ICON_DEFAULT = "message-square"

# emoji do inicio do texto -> icone lucide (kebab)
_EMOJI_ICON = {"📱": "smartphone", "📲": "smartphone", "💻": "laptop", "🖥": "monitor", "🚀": "rocket",
               "🐛": "bug", "🔧": "wrench", "🧪": "flask-conical", "📝": "file-pen", "🔍": "search"}
_LEAD = re.compile(r"^[\s‍️←-⯿\U0001F000-\U0001FAFF]+")
_CUT = re.compile(r"\s+[—–]\s+|:\s|\.\s|\n")


def _lead_emoji(text):
    m = _LEAD.match(text or "")
    if not m:
        return ""
    for ch in m.group(0):
        if ch in _EMOJI_ICON:
            return ch
    return ""


def strip_leading_emoji(text):
    return _LEAD.sub("", text or "", count=1)


def derive_name(text, max_len=NAME_MAX):
    """Nome curto tirado do comeco do texto, sem o emoji."""
    s = strip_leading_emoji(text).strip()
    m = _CUT.search(s)
    if m and m.start() >= 10:
        s = s[:m.start()]
    s = s.strip(" \t-—–:.*#")
    if len(s) > max_len:
        cut = s[:max_len].rsplit(" ", 1)[0] if " " in s[:max_len] else s[:max_len]
        s = cut.rstrip(" ,;:.-") + "…"
    return s or "Prompt"


def guess_icon(text):
    e = _lead_emoji(text)
    if e:
        return _EMOJI_ICON[e]
    t = (text or "").lower()
    if "git " in t or "git pull" in t or "commit" in t:
        return "git-branch"
    if "deploy" in t:
        return "rocket"
    if t.strip() in ("continue", "continua", "continuar"):
        return "play"
    if "melhoria" in t or "sugere" in t:
        return "lightbulb"
    if "implemente" in t:
        return "hammer"
    if "testo" in t or "teste" in t:
        return "flask-conical"
    return ICON_DEFAULT


def _fix_literal_newlines(text):
    """Prompts antigos gravados com '\\n' literal (duas barras) viram quebras de linha reais."""
    if "\n" not in text and text.count("\\n") >= 2:
        return text.replace("\\n", "\n")
    return text


def new_id():
    return "qp_" + secrets.token_hex(4)


def migrate(prompts, project_prompts=None):
    """Converte a lista antiga de textos (e os prompts por projeto) em cards, sem perder conteudo."""
    cards, used = [], set()

    def add(text, scope="all", projects=None):
        text = _fix_literal_newlines(str(text)).strip("\n")
        if not text.strip():
            return
        name = derive_name(text)
        base, n = name, 2
        while name.lower() in used:
            name = f"{base} {n}"
            n += 1
        used.add(name.lower())
        cards.append({"id": new_id(), "name": name, "icon": guess_icon(text), "text": text, "action": "send",
                      "scope": scope, "projects": projects or [], "enabled": True, "devices": "both"})

    for p in prompts or []:
        add(p)
    for path, lst in (project_prompts or {}).items():
        for p in lst or []:
            add(p, "projects", [path])
    return cards


def normalize_card(c):
    """Valida/normaliza um card vindo da API. Retorna None se invalido."""
    if not isinstance(c, dict):
        return None
    text = str(c.get("text") or "")
    name = str(c.get("name") or "").strip()[:80] or derive_name(text)
    if not text.strip() and not name:
        return None
    projects = [str(p) for p in (c.get("projects") or []) if isinstance(p, str) and p.strip()]
    scope = c.get("scope") if c.get("scope") in SCOPES else "all"
    return {
        "id": str(c.get("id") or new_id())[:40],
        "name": name,
        "icon": (str(c.get("icon") or ICON_DEFAULT)[:40]),
        "text": text,
        "action": c.get("action") if c.get("action") in ACTIONS else "insert",
        "scope": scope,
        "projects": projects if scope == "projects" else [],
        "enabled": bool(c.get("enabled", True)),
        "devices": c.get("devices") if c.get("devices") in DEVICES else "both",
    }


def normalize_cards(lst):
    out, seen = [], set()
    for c in lst if isinstance(lst, list) else []:
        n = normalize_card(c)
        if not n:
            continue
        while n["id"] in seen:
            n["id"] = new_id()
        seen.add(n["id"])
        out.append(n)
    return out
