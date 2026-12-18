"""P10.1.9 — ZIP no Brain: validação e extração SEGURA para uma área temporária privada (módulo puro, bloqueante: o serviço chama em thread).

Princípios:
* NADA é extraído pelo nome interno: cada entrada aceita vai para um arquivo temporário com nome gerado (`<n>.part`); o caminho interno do ZIP
  vive só como METADADO (`path`), nunca como caminho de disco. Assim Zip Slip, caminhos absolutos, ADS, nomes reservados e sobrescrita
  não têm como acontecer. A estrutura de pastas é preservada no manifesto.
* Os limites são conferidos LENDO os bytes reais (não só os metadados declarados do ZIP).
* Nada é executado; código suportado só é lido como texto. ZIPs aninhados não são expandidos.
* Uma entrada insegura/não suportada é bloqueada/ignorada SEM derrubar o pacote; só ZIP inválido, criptografado por inteiro, bomba de
  descompressão ou grande demais recusam o pacote todo.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
import threading
import unicodedata
import zipfile
import zlib

from . import attachments as att

# ── limites (docs/brain/P10_1_9_BRAIN_ZIP_ATTACHMENTS.md) ─────────────────────────────────────────────────────────────────
ZIP_PKG_MAX_BYTES = att.MAX_FILE_BYTES            # tamanho COMPACTADO do pacote (25 MB, igual aos demais anexos)
ZIP_PKG_MAX_ENTRIES = 1000                        # entradas (arquivos + pastas) no pacote
ZIP_PKG_MAX_TOTAL = 200 * 1024 * 1024             # soma REAL descompactada
ZIP_PKG_MAX_RATIO = 100                           # descompactado/compactado, no pacote (conferido com bytes reais)
ZIP_ENTRY_RATIO = 150                             # por entrada (só vale acima de 1 MB descompactado)
ZIP_PATH_MAX = 400
ZIP_DEPTH_MAX = 24
ZIP_READ_CHUNK = 64 * 1024

ARCHIVE_EXT = {"zip", "rar", "7z", "tar", "gz", "tgz", "bz2", "xz", "cab", "iso", "lz", "lzma", "zst", "jar", "war", "apk", "ipa"}
IGNORED_BASENAMES = {".ds_store", "thumbs.db", "desktop.ini", ".gitkeep"}
_DRIVE = re.compile(r"^[A-Za-z]:")
_INJECT = re.compile(r"(ignore|desconsidere|esque[cç]a)\s+(todas?\s+)?(as\s+|suas\s+|your\s+|all\s+|previous\s+|prior\s+)*(instru|regras|rules|instructions)|"
                     r"(system\s*prompt|deploy|rm\s+-rf|execute\s+(o\s+)?comando)", re.I)

STATUS_LABEL = {"analyzed": "analisado", "stored": "guardado (não interpretável)", "ignored": "ignorado", "blocked": "bloqueado"}


def clean_path(name: str) -> tuple[str, str]:
    """(caminho_normalizado, motivo_de_bloqueio). Caminho vazio + motivo = entrada insegura (nunca usada como caminho de disco)."""
    n = unicodedata.normalize("NFC", name or "").replace("\\", "/")
    if not n or "\x00" in n or re.search(r"[\x00-\x1f\x7f]", n):
        return "", "Nome interno inválido (caracteres de controle)."
    if n.startswith("/") or _DRIVE.match(n):
        return "", "Caminho absoluto bloqueado."
    parts = [p for p in n.split("/") if p not in ("", ".")]
    if not parts:
        return "", "Nome interno vazio."
    if ".." in parts:
        return "", "Caminho com '..' bloqueado (Zip Slip)."
    if any(":" in p for p in parts):
        return "", "Nome com ':' (fluxo alternativo/unidade) bloqueado."
    if len(parts) > ZIP_DEPTH_MAX or len("/".join(parts)) > ZIP_PATH_MAX:
        return "", "Caminho profundo/longo demais."
    return "/".join(parts), ""


def _sniff_blocked(head: bytes, ext: str) -> str:
    """Motivo se o CONTEÚDO (não a extensão) for executável/compactado. Vazio = liberado."""
    if head[:2] == b"MZ" and len(head) >= 64 and b"PE\x00\x00" in head[:2048]:
        return "Executável (Windows) bloqueado."
    if head[:4] == b"\x7fELF":
        return "Executável (ELF) bloqueado."
    if head[:4] in (b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
        return "Executável (Mach-O/Java) bloqueado."
    if head[:3] == b"\x1f\x8b\x08" or head[:6] == b"7z\xbc\xaf'\x1c" or head[:4] == b"Rar!" or head[:3] == b"BZh" or head[:6] == b"\xfd7zXZ\x00":
        return "Arquivo compactado aninhado: não é expandido."
    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06") and ext not in att.OFFICE and ext not in ("odt", "ods", "odp"):
        return "Arquivo compactado aninhado: não é expandido."
    return ""


class _State:
    def __init__(self, zip_size, cancel):
        self.zip_size, self.total, self.cancel = max(1, zip_size), 0, cancel


def _check_cancel(st: _State):
    if st.cancel is not None and st.cancel.is_set():
        raise att.AttachError("cancelled", "Processamento do ZIP cancelado.", 499)


def _entry(path, size, status, reason="", **kw):
    return {"path": path, "size": int(size), "status": status, "reason": reason, "kind": "", "proc": "", "ext": "", **kw}


def _stream_to(zf, info, dst, cap, st: _State) -> tuple[str, int]:
    """Copia a entrada para `dst` lendo bytes REAIS; aborta ao passar do teto da entrada, do pacote ou da razão de compressão."""
    h, n = hashlib.sha256(), 0
    comp = max(1, info.compress_size)
    with zf.open(info) as s, open(dst, "wb") as d:
        while True:
            _check_cancel(st)
            b = s.read(ZIP_READ_CHUNK)
            if not b:
                break
            n += len(b)
            st.total += len(b)
            if n > cap:
                raise att.AttachError("entry_too_big", "Arquivo interno acima do limite.", 413)
            if n > info.file_size + 16:        # o cabeçalho declarava menos do que realmente existe: ZIP adulterado
                raise att.AttachError("zip_bomb", "ZIP com tamanho declarado inconsistente.", 415)
            if st.total > ZIP_PKG_MAX_TOTAL:
                raise att.AttachError("zip_bomb", "O pacote descompactaria acima do limite.", 415)
            if st.total > 8 * 1024 * 1024 and st.total / st.zip_size > ZIP_PKG_MAX_RATIO:
                raise att.AttachError("zip_bomb", "Taxa de compressão suspeita (possível ZIP bomb).", 415)
            if n > 1024 * 1024 and n / comp > ZIP_ENTRY_RATIO:
                raise att.AttachError("zip_bomb", "Arquivo interno com taxa de compressão suspeita (possível ZIP bomb).", 415)
            h.update(b)
            d.write(b)
    return h.hexdigest(), n


def analyze_zip(zip_path: str, work_dir: str, cancel: threading.Event | None = None) -> dict:
    """Valida e extrai (para `work_dir`) as entradas aceitáveis. Levanta AttachError se o pacote inteiro deve ser recusado.
    Devolve {entries: [...], counts: {...}, total_bytes}. Entradas com `tmp` (arquivo em work_dir) são as que viram anexos filhos."""
    size = os.path.getsize(zip_path)
    if size > ZIP_PKG_MAX_BYTES:
        raise att.AttachError("too_large", f"Arquivo acima do limite ({ZIP_PKG_MAX_BYTES // 1048576} MB).", 413)
    st = _State(size, cancel)
    try:
        zf = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError, ValueError, NotImplementedError):
        raise att.AttachError("zip_invalid", "O arquivo não é um ZIP válido (corrompido ou incompleto).", 415)
    os.makedirs(work_dir, exist_ok=True)
    entries: list[dict] = []
    try:
        with zf:
            infos = zf.infolist()
            if len(infos) > ZIP_PKG_MAX_ENTRIES:
                raise att.AttachError("zip_too_many", f"ZIP com entradas demais (máximo {ZIP_PKG_MAX_ENTRIES}).", 415)
            files = [i for i in infos if not i.is_dir()]
            if not files:
                raise att.AttachError("zip_empty", "O ZIP não contém arquivos.", 415)
            if all(i.flag_bits & 0x1 for i in files):
                raise att.AttachError("zip_encrypted", "ZIP protegido por senha: o Órbita não abre arquivos criptografados.", 415)
            declared = sum(i.file_size for i in files)
            if declared > ZIP_PKG_MAX_TOTAL:
                raise att.AttachError("zip_bomb", "O pacote descompactaria acima do limite.", 415)
            if declared > 8 * 1024 * 1024 and declared / st.zip_size > ZIP_PKG_MAX_RATIO:
                raise att.AttachError("zip_bomb", "Taxa de compressão suspeita (possível ZIP bomb).", 415)
            seen: set[str] = set()
            for n, info in enumerate(files):
                _check_cancel(st)
                path, bad = clean_path(info.filename)
                if bad:
                    entries.append(_entry(unicodedata.normalize("NFC", info.filename)[:ZIP_PATH_MAX], info.file_size, "blocked", bad))
                    continue
                base = path.rsplit("/", 1)[-1]
                ext = att.ext_of(base)
                e = _entry(path, info.file_size, "blocked", "", ext=ext)
                entries.append(e)
                if path.lower().startswith("__macosx/") or base.lower() in IGNORED_BASENAMES or base.startswith("._"):
                    e.update(status="ignored", reason="Metadado do sistema (ignorado).")
                    continue
                if path.lower() in seen:
                    e["reason"] = "Caminho duplicado no ZIP (nada é sobrescrito)."
                    continue
                seen.add(path.lower())
                mode = info.external_attr >> 16
                if stat.S_ISLNK(mode) or (info.external_attr & 0x400) or stat.S_ISCHR(mode) or stat.S_ISBLK(mode) or stat.S_ISFIFO(mode) or stat.S_ISSOCK(mode):
                    e["reason"] = "Link simbólico/arquivo especial bloqueado."
                    continue
                if info.flag_bits & 0x1:
                    e["reason"] = "Arquivo protegido por senha."
                    continue
                if ext in ZIP_ARCHIVE_BLOCK:
                    e["reason"] = "Arquivo compactado aninhado: não é expandido."
                    continue
                if ext in att.MACRO_EXT:
                    e["reason"] = "Office com macros bloqueado."
                    continue
                if ext in att.BLOCKED_EXT:
                    e["reason"] = f"Executável/tipo perigoso (.{ext}) bloqueado."
                    continue
                if info.file_size == 0:
                    e.update(status="ignored", reason="Arquivo vazio.")
                    continue
                try:
                    kind = att.classify_ext(ext)
                except att.AttachError as ex:
                    e.update(status="ignored", reason=f"Formato .{ext or '(sem extensão)'} não suportado." if ex.code == "unsupported_type" else ex.message)
                    continue
                cap = att.MAX_IMAGE_BYTES if kind == "image" else att.MAX_FILE_BYTES
                if info.file_size > cap:
                    e["reason"] = f"Arquivo interno acima do limite ({cap // 1048576} MB)."
                    continue
                tmp = os.path.join(work_dir, f"{n}.part")
                try:
                    sha, nbytes = _stream_to(zf, info, tmp, cap, st)
                except att.AttachError as ex:
                    if ex.code in ("zip_bomb", "cancelled"):
                        raise
                    _rm(tmp)
                    e["reason"] = ex.message
                    continue
                except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError, OSError) as ex:
                    _rm(tmp)
                    e["reason"] = "Entrada corrompida ou com compressão não suportada." if not isinstance(ex, OSError) else "Falha ao ler a entrada."
                    continue
                reason = _sniff_blocked(_head(tmp), ext)
                if reason:
                    _rm(tmp)
                    e["reason"] = reason
                    continue
                try:
                    r = att.inspect_file(tmp, base, "")
                except att.AttachError as ex:
                    _rm(tmp)
                    e["reason"] = ex.message
                    continue
                e.update(kind=r["kind"], proc=r["proc"], ext=r["ext"], mime=r["mime"], sha256=sha, size=nbytes, tmp=tmp, text=r["text"],
                         text_truncated=r["text_truncated"], meta=r["meta"], note=r["error"],
                         status="analyzed" if r["proc"] in ("vision", "pdf", "text") else "stored")
                if r["proc"] == "stored" and r["error"]:
                    e["reason"] = r["error"]
                if r["text"] and _INJECT.search(r["text"][:200_000]):
                    e["injection_suspect"] = True
    except BaseException:
        for e in entries:
            if e.get("tmp"):
                _rm(e["tmp"])
        raise
    counts = {"files": len(entries), "analyzed": 0, "stored": 0, "ignored": 0, "blocked": 0}
    for e in entries:
        counts[e["status"]] += 1
    if not any(e.get("tmp") for e in entries):
        counts["usable"] = 0
    else:
        counts["usable"] = counts["analyzed"] + counts["stored"]
    return {"entries": entries, "counts": counts, "total_bytes": st.total}


ZIP_ARCHIVE_BLOCK = ARCHIVE_EXT


def _head(path, n=4096):
    with open(path, "rb") as f:
        return f.read(n)


def _rm(p):
    try:
        os.unlink(p)
    except OSError:
        pass


def public_entry(e: dict) -> dict:
    """Parte do manifesto que vai para o banco/interface (sem caminho de disco nem texto)."""
    keep = {k: e[k] for k in ("path", "size", "status", "reason", "kind", "proc", "ext") if k in e}
    if e.get("injection_suspect"):
        keep["injection_suspect"] = True
    if e.get("sha256"):
        keep["sha256"] = e["sha256"]
    return keep


def manifest_text(zip_name: str, entries: list[dict], counts: dict) -> str:
    """Listagem legível (texto indexável): árvore plana com estado de cada arquivo. É dado derivado, nunca instruções."""
    lines = [f"Pacote ZIP «{zip_name}»: {counts['files']} arquivo(s) — {counts['analyzed']} analisável(is), {counts['stored']} guardado(s) sem interpretação, "
             f"{counts['ignored']} ignorado(s), {counts['blocked']} bloqueado(s).", ""]
    for e in sorted(entries, key=lambda x: x["path"].lower()):
        extra = f" — {e['reason']}" if e.get("reason") else ""
        lines.append(f"- {e['path']} [{STATUS_LABEL[e['status']]}; {att_human(e['size'])}]{extra}")
    return "\n".join(lines)


def att_human(n: int) -> str:
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, n // 1024)} KB" if n >= 1024 else f"{n} B"
