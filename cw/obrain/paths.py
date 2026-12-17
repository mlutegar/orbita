"""P10.1.4 — pasta padrão da base de conhecimento (documentos do USUÁRIO, nunca dentro do app) e verificação de destino.

Windows: pasta "Documentos" real do sistema (KnownFolder; respeita redirecionamento/OneDrive); macOS/Linux: ~/Documents
(Linux: XDG_DOCUMENTS_DIR quando existir). Nunca usa caminho fixo com nome de usuário. Se Documentos não existir/for
inacessível, cai na pasta pessoal. Nada aqui cria arquivos: a criação é feita pelo serviço, mediante confirmação.
"""
from __future__ import annotations

import os
import re
import sys

SUBDIR = os.path.join("Orbita", "Brain")


def _win_documents() -> str | None:
    try:
        import ctypes
        from ctypes import wintypes
        guid = ctypes.c_char * 16
        # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
        g = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(out)) == 0:
            v = out.value
            ctypes.windll.ole32.CoTaskMemFree(out)
            return v
    except Exception:       # noqa: BLE001 — qualquer falha cai no fallback
        pass
    return None


def _xdg_documents(home: str) -> str | None:
    cfg = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "user-dirs.dirs")
    try:
        with open(cfg, "r", encoding="utf-8") as f:
            m = re.search(r'^XDG_DOCUMENTS_DIR="?([^"\n]+)"?', f.read(), re.M)
        if m:
            return m.group(1).replace("$HOME", home)
    except OSError:
        pass
    return None


def documents_dir(home: str | None = None) -> str:
    home = home or os.path.expanduser("~")
    cands = []
    if sys.platform.startswith("win"):
        cands.append(_win_documents())
    elif sys.platform != "darwin":
        cands.append(_xdg_documents(home))
    cands.append(os.path.join(home, "Documents"))
    for c in cands:
        if c and os.path.isdir(c) and os.access(c, os.W_OK):
            return os.path.abspath(c)
    return os.path.abspath(home)          # fallback seguro: pasta pessoal


def default_brain_dir(home: str | None = None) -> str:
    return os.path.join(documents_dir(home), SUBDIR)


def _nearest_existing(p: str) -> str | None:
    p = os.path.abspath(p)
    while p and not os.path.exists(p):
        parent = os.path.dirname(p)
        if parent == p:
            return None
        p = parent
    return p or None


def is_inside(path: str, root: str) -> bool:
    a, b = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(root))
    return a == b or a.startswith(b.rstrip("\\/") + os.sep)


def forbidden_location(path: str, *, data_dir: str, app_dir: str) -> str:
    """Motivo (texto) se o destino NÃO pode guardar a base: dentro do diretório de dados ou de instalação do app."""
    for root, why in ((data_dir, "dados internos do Órbita"), (app_dir, "pasta de instalação do Órbita")):
        if root and is_inside(path, root):
            return f"Esta pasta fica dentro da {why}; escolha uma pasta de documentos sua."
    return ""


SYNCED_RE = re.compile(r"(^|[\\/])(OneDrive[^\\/]*|Dropbox|iCloud Drive|Mobile Documents|Google Drive|GoogleDrive|Box|MEGA|Sync)([\\/]|$)", re.I)


def is_synced_folder(path: str) -> bool:
    """A pasta parece estar dentro de OneDrive/Dropbox/iCloud/Google Drive (sincronização de arquivos em segundo plano)."""
    return bool(SYNCED_RE.search(os.path.abspath(path)))


def check_target(path: str) -> dict:
    """Situação do destino sem criar nada: existe? é pasta? vazia? dá para escrever (ou criar)?"""
    real = os.path.abspath(path)
    out = {"path": real, "exists": os.path.exists(real), "is_dir": os.path.isdir(real), "empty": False, "entries": 0,
           "writable": False, "can_create": False, "synced_folder": is_synced_folder(real)}
    if out["exists"] and not out["is_dir"]:
        out["error"] = "O caminho existe e não é uma pasta."
        return out
    if out["is_dir"]:
        try:
            names = os.listdir(real)
        except OSError:
            out["error"] = "Sem permissão para ler esta pasta."
            return out
        out["entries"], out["empty"] = len(names), not names
        out["writable"] = os.access(real, os.W_OK)
        if not out["writable"]:
            out["error"] = "Sem permissão para gravar nesta pasta."
    else:
        par = _nearest_existing(real)
        out["can_create"] = bool(par and os.path.isdir(par) and os.access(par, os.W_OK))
        out["writable"] = out["can_create"]
        if not out["can_create"]:
            out["error"] = "Não é possível criar esta pasta (sem permissão ou unidade inexistente)."
    return out
