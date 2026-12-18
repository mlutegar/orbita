"""P10.1.6 — Anexos do Brain: validação, armazenamento controlado, extração local de texto e blocos para o Claude Code.

Módulo PURO (sem importar claude_web.py). Tudo o que é bloqueante (hash, cópia, ZIP/XML, Pillow) roda em thread (o serviço chama via
`asyncio.to_thread`). Princípios:

* A cópia no Órbita é a fonte de verdade (DATA_DIR/orbita_brain/attachments/<hash-do-projeto>/…); o caminho original nunca é guardado.
* Só o que o motor INTERPRETA é declarado interpretável: imagens (visão nativa), PDF (documento nativo), texto/código e Office (texto extraído
  localmente). O resto é "armazenado, não interpretável" (ou recusado).
* Todo conteúdo de anexo é DADO NÃO CONFIÁVEL: nada aqui executa, renderiza HTML/SVG ou resolve recursos externos.
"""
from __future__ import annotations

import base64
import hashlib
import io
import os
import re
import shutil
import time
import unicodedata
import zipfile

# ── limites (documentados em docs/brain/P10_1_6_BRAIN_ATTACHMENTS.md) ─────────────────────────────────────────────────────
MAX_FILE_BYTES = 25 * 1024 * 1024            # por arquivo
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_MSG_FILES = 8                            # por mensagem
MAX_MSG_BYTES = 60 * 1024 * 1024             # soma por mensagem
MAX_PROJECT_BYTES = 2 * 1024 * 1024 * 1024   # cota por projeto (blobs únicos)
MIN_FREE_BYTES = 300 * 1024 * 1024           # espaço livre mínimo após gravar
MAX_TEXT_STORE = 1_000_000                   # caracteres de texto extraído guardados
MAX_INLINE_CHARS = 24_000                    # texto de anexo desta mensagem inline no prompt (resto: recuperação seletiva)
MODEL_IMAGE_BYTES = 4_500_000                # imagem enviada ao modelo (limite da API: 5 MB em base64 → mantemos folga)
MODEL_IMAGE_SIDE = 2000
MODEL_PDF_BYTES = 20 * 1024 * 1024           # PDF acima disso fica armazenado (limite de requisição do modelo)
MODEL_TURN_BYTES = 22 * 1024 * 1024          # soma de imagens+PDFs nativos por turno (a requisição do modelo aceita ~32 MB já em base64)
ZIP_MAX_ENTRIES = 3000
ZIP_MAX_TOTAL = 150 * 1024 * 1024            # soma descompactada máxima (anti zip-bomb)
ZIP_MAX_RATIO = 250
XML_PART_MAX = 40 * 1024 * 1024
PENDING_TTL_S = 24 * 3600
ZIP_INLINE_CHARS = 12_000                    # P10.1.9: texto de arquivos DE UM ZIP inline por turno (o resto: recuperação seletiva)
ZIP_MANIFEST_CHARS = 5_000                   # listagem do pacote no prompt
ZIP_NATIVE_MAX = 3                           # imagens/PDFs de um ZIP enviados nativamente no turno do envio

IMAGE_NATIVE = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif"}
IMAGE_CONVERT = {"bmp": "image/bmp"}
IMAGE_HEIC = {"heic": "image/heic", "heif": "image/heif"}
OFFICE = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
          "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
          "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation"}
MACRO_EXT = {"docm", "xlsm", "pptm", "dotm", "xlam", "xltm", "potm", "ppam", "ppsm"}
TEXT_EXT = {
    "txt": "text/plain", "md": "text/markdown", "markdown": "text/markdown", "csv": "text/csv", "tsv": "text/tab-separated-values",
    "json": "application/json", "html": "text/html", "htm": "text/html", "xml": "application/xml", "yaml": "application/yaml",
    "yml": "application/yaml", "log": "text/plain", "svg": "image/svg+xml", "toml": "text/plain", "ini": "text/plain", "cfg": "text/plain",
    "env.example": "text/plain", "rst": "text/plain", "tex": "text/plain", "sql": "text/plain", "diff": "text/plain", "patch": "text/plain",
    **{e: "text/plain" for e in ("py", "js", "mjs", "cjs", "ts", "tsx", "jsx", "java", "c", "h", "cpp", "hpp", "cc", "cs", "go", "rs", "rb", "php",
                                 "sh", "bash", "zsh", "bat", "cmd", "ps1", "kt", "swift", "css", "scss", "less", "vue", "svelte", "dart", "lua",
                                 "r", "scala", "pl", "m", "gradle", "dockerfile", "makefile", "vb")},
}
STORED_ONLY = {"doc": "application/msword", "xls": "application/vnd.ms-excel", "ppt": "application/vnd.ms-powerpoint",
               "rtf": "application/rtf", "odt": "application/vnd.oasis.opendocument.text", "ods": "application/vnd.oasis.opendocument.spreadsheet",
               **IMAGE_HEIC}
BLOCKED_EXT = {"exe", "dll", "msi", "com", "scr", "jar", "app", "dmg", "lnk", "vbs", "vbe", "js.map", "apk", "ipa", "so", "dylib", "sys", "drv",
               "zip", "rar", "7z", "tar", "gz", "tgz", "bz2", "xz", "iso", "cab", "reg", "hta", "wsf", "pif", "gadget", "msc", "jse", "wsh"}

# proc: como o motor usa o arquivo; label amigável para a interface
PROC_LABEL = {
    "vision": "Imagem disponível para análise visual",
    "pdf": "Arquivo disponível para análise (PDF nativo: texto e páginas)",
    "text": "Texto extraído",
    "stored": "Armazenado, mas não interpretável",
    "archive": "Pacote ZIP (conteúdo extraído com segurança)",
    "failed": "Falha de processamento",
}


class AttachError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


# ── nomes e caminhos ──────────────────────────────────────────────────────────────────────────────────────────────────────
_WIN_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}


def safe_name(name: str, fallback="anexo") -> str:
    """Nome de exibição: só o último componente, sem controle/separadores/ADS; nunca usado como caminho no disco."""
    n = (name or "").replace("\\", "/").split("/")[-1]
    n = unicodedata.normalize("NFC", n)
    n = re.sub(r"[\x00-\x1f\x7f<>:\"|?*]", "_", n).strip(" .")
    if not n or n.lower().split(".")[0] in _WIN_RESERVED:
        n = fallback + (("_" + n) if n else "")
    return n[:120]


def ext_of(name: str) -> str:
    n = (name or "").lower()
    if n.endswith(".env.example"):
        return "env.example"
    base = n.rsplit("/", 1)[-1]
    if "." not in base:
        return base if base in ("dockerfile", "makefile") else ""
    return base.rsplit(".", 1)[-1]


def project_dirname(project_key: str) -> str:
    return "p_" + hashlib.sha256((project_key or "").encode("utf-8")).hexdigest()[:16]


def abs_path(root: str, rel: str) -> str:
    """Resolve `rel` DENTRO de `root`; recusa absolutos, `..`, NUL, ADS e qualquer symlink/junção no caminho."""
    if not isinstance(rel, str) or not rel or "\x00" in rel or ":" in rel or rel.startswith(("/", "\\")):
        raise AttachError("bad_path", "Caminho interno inválido.", 400)
    parts = rel.replace("\\", "/").split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise AttachError("bad_path", "Caminho interno inválido.", 400)
    cur = os.path.abspath(root)
    for p in parts:
        cur = os.path.join(cur, p)
        if os.path.islink(cur) or _is_junction(cur):
            raise AttachError("bad_path", "Link simbólico não permitido.", 400)
    real, rroot = os.path.normcase(os.path.realpath(cur)), os.path.normcase(os.path.realpath(root))
    if not (real == rroot or real.startswith(rroot.rstrip("\\/") + os.sep)):
        raise AttachError("bad_path", "Caminho fora da área de anexos.", 400)
    return cur


def _is_junction(p: str) -> bool:
    try:
        return bool(getattr(os.path, "isjunction", lambda _p: False)(p))
    except OSError:
        return False


# ── classificação e validação ─────────────────────────────────────────────────────────────────────────────────────────────
def classify_ext(ext: str) -> str:
    """kind: image|pdf|office|text|stored|archive. Levanta AttachError para recusados."""
    if ext == "zip":        # P10.1.9: ZIP é aceito (extração segura em att_zip); os demais compactados continuam recusados
        return "archive"
    if ext in MACRO_EXT:
        raise AttachError("macro_blocked", "Arquivos Office com macros (.docm/.xlsm/.pptm…) não são aceitos.", 415)
    if ext in BLOCKED_EXT:
        raise AttachError("blocked_type", f"Tipo .{ext} não é aceito (executável ou formato compactado não suportado; para pacotes use .zip).", 415)
    if ext in IMAGE_NATIVE or ext in IMAGE_CONVERT:
        return "image"
    if ext == "pdf":
        return "pdf"
    if ext in OFFICE:
        return "office"
    if ext in TEXT_EXT:
        return "text"
    if ext in STORED_ONLY:
        return "stored"
    raise AttachError("unsupported_type", f"Formato .{ext or '(sem extensão)'} não suportado.", 415)


def mime_for(ext: str) -> str:
    if ext == "zip":
        return "application/zip"
    return (IMAGE_NATIVE.get(ext) or IMAGE_CONVERT.get(ext) or OFFICE.get(ext) or TEXT_EXT.get(ext) or STORED_ONLY.get(ext)
            or ("application/pdf" if ext == "pdf" else "application/octet-stream"))


def check_declared_mime(declared: str, kind: str, ext: str):
    d = (declared or "").split(";")[0].strip().lower()
    if not d or d in ("application/octet-stream", "binary/octet-stream"):
        return
    if kind == "archive":
        if d not in ("application/zip", "application/x-zip-compressed", "application/x-zip", "multipart/x-zip"):
            raise AttachError("mime_mismatch", "O tipo declarado não confere com a extensão do arquivo.", 415)
        return
    fam = d.split("/")[0]
    if kind == "image" and fam != "image":
        raise AttachError("mime_mismatch", "O tipo declarado não confere com a extensão do arquivo.", 415)
    if kind == "pdf" and d != "application/pdf":
        raise AttachError("mime_mismatch", "O tipo declarado não confere com a extensão do arquivo.", 415)
    if kind == "office" and not (d.startswith("application/") and ("officedocument" in d or d == "application/zip" or "zip" in d)):
        raise AttachError("mime_mismatch", "O tipo declarado não confere com a extensão do arquivo.", 415)
    if kind == "text" and fam in ("image", "audio", "video") and ext != "svg":
        raise AttachError("mime_mismatch", "O tipo declarado não confere com a extensão do arquivo.", 415)


def _head(path: str, n=4096) -> bytes:
    with open(path, "rb") as f:
        return f.read(n)


def check_signature(path: str, ext: str, kind: str, size: int):
    """Assinatura real do arquivo (não confia na extensão)."""
    if size <= 0:
        raise AttachError("empty_file", "Arquivo vazio.", 400)
    h = _head(path)
    bad = AttachError("bad_signature", "O conteúdo do arquivo não corresponde ao formato informado.", 415)
    if kind == "image":
        ok = {"png": h.startswith(b"\x89PNG\r\n\x1a\n"), "jpg": h.startswith(b"\xff\xd8\xff"), "jpeg": h.startswith(b"\xff\xd8\xff"),
              "gif": h[:6] in (b"GIF87a", b"GIF89a"), "webp": h[:4] == b"RIFF" and h[8:12] == b"WEBP", "bmp": h[:2] == b"BM"}.get(ext, False)
        if not ok:
            raise bad
    elif kind == "pdf":
        if b"%PDF-" not in h[:1024]:
            raise bad
    elif kind == "archive":
        if not h.startswith((b"PK\x03\x04", b"PK\x05\x06")):
            raise AttachError("zip_invalid", "O arquivo não é um ZIP válido.", 415)
    elif kind == "office":
        if not h.startswith(b"PK\x03\x04"):
            raise bad
    elif kind == "text":
        if b"\x00" in h and not (h.startswith((b"\xff\xfe", b"\xfe\xff"))):
            raise AttachError("binary_as_text", "O arquivo parece binário, não texto.", 415)
    elif kind == "stored" and ext in IMAGE_HEIC:
        if h[4:8] != b"ftyp":
            raise bad
    elif kind == "stored" and ext in ("doc", "xls", "ppt"):
        if not h.startswith(b"\xd0\xcf\x11\xe0"):
            raise bad
    elif kind == "stored" and ext == "rtf":
        if not h.startswith(b"{\\rtf"):
            raise bad
    elif kind == "stored" and ext in ("odt", "ods"):
        if not h.startswith(b"PK\x03\x04"):
            raise bad


# ── extração de texto (local, segura) ─────────────────────────────────────────────────────────────────────────────────────
def decode_text(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", "replace")
    for enc in ("utf-8-sig",):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("cp1252", "replace")


def read_text_file(path: str) -> tuple[str, bool]:
    with open(path, "rb") as f:
        raw = f.read(MAX_TEXT_STORE * 4 + 4)
    trunc = len(raw) > MAX_TEXT_STORE * 4
    txt = decode_text(raw[:MAX_TEXT_STORE * 4])
    if len(txt) > MAX_TEXT_STORE:
        txt, trunc = txt[:MAX_TEXT_STORE], True
    return txt.replace("\r\n", "\n").replace("\x00", ""), trunc


def _zip_check(zf: zipfile.ZipFile):
    infos = zf.infolist()
    if len(infos) > ZIP_MAX_ENTRIES:
        raise AttachError("zip_too_many", "Documento Office com entradas demais.", 415)
    total = 0
    for i in infos:
        n = i.filename
        if n.startswith(("/", "\\")) or ".." in n.replace("\\", "/").split("/") or ":" in n:
            raise AttachError("zip_bad_name", "Documento Office com caminho interno inválido.", 415)
        if i.flag_bits & 0x1:
            raise AttachError("zip_encrypted", "Documento Office protegido por senha não é suportado.", 415)
        total += i.file_size
        if i.file_size > 0 and i.compress_size > 0 and i.file_size / i.compress_size > ZIP_MAX_RATIO and i.file_size > 1_000_000:
            raise AttachError("zip_bomb", "Documento Office com taxa de compressão suspeita.", 415)
    if total > ZIP_MAX_TOTAL:
        raise AttachError("zip_bomb", "Documento Office descompactaria acima do limite.", 415)
    if any(i.filename.lower().endswith("vbaproject.bin") for i in infos):
        raise AttachError("macro_blocked", "O documento contém macros e não é aceito.", 415)


def _xml_root(zf: zipfile.ZipFile, name: str):
    import xml.etree.ElementTree as ET
    try:
        info = zf.getinfo(name)
    except KeyError:
        return None
    if info.file_size > XML_PART_MAX:
        raise AttachError("xml_too_big", "Parte XML do documento grande demais.", 415)
    with zf.open(info) as f:
        raw = f.read(XML_PART_MAX + 1)
    head = raw[:4096].lower()
    if b"<!doctype" in head or b"<!entity" in raw[:65536].lower():     # sem DTD/entidades externas (XXE, billion laughs)
        raise AttachError("xml_dtd", "Documento com DTD/entidades XML não é aceito.", 415)
    try:
        return ET.fromstring(raw)
    except ET.ParseError:
        raise AttachError("xml_invalid", "XML do documento inválido.", 415)


def _t(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _docx_text(zf) -> str:
    root = _xml_root(zf, "word/document.xml")
    if root is None:
        raise AttachError("bad_office", "DOCX sem word/document.xml.", 415)
    out = []
    for p in root.iter():
        if _t(p.tag) != "p":
            continue
        buf = []
        for e in p.iter():
            tg = _t(e.tag)
            if tg == "t" and e.text:
                buf.append(e.text)
            elif tg == "tab":
                buf.append("\t")
            elif tg in ("br", "cr"):
                buf.append("\n")
        out.append("".join(buf))
    return "\n".join(out)


def _pptx_text(zf) -> str:
    slides = sorted((n for n in zf.namelist() if re.match(r"^ppt/slides/slide\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
    out = []
    for i, n in enumerate(slides, 1):
        root = _xml_root(zf, n)
        txt = [e.text for e in root.iter() if _t(e.tag) == "t" and e.text] if root is not None else []
        out.append(f"## Slide {i}\n" + "\n".join(txt))
        nn = n.replace("slides/slide", "notesSlides/notesSlide")
        nroot = _xml_root(zf, nn) if nn in zf.namelist() else None
        if nroot is not None:
            nt = [e.text for e in nroot.iter() if _t(e.tag) == "t" and e.text]
            if nt:
                out.append("Notas: " + " ".join(nt))
    return "\n\n".join(out)


def _col_index(ref: str) -> int:
    letters = re.match(r"[A-Z]+", ref or "")
    n = 0
    for ch in (letters.group(0) if letters else "A"):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _xlsx_text(zf, max_rows=5000, max_chars=MAX_TEXT_STORE) -> str:
    ss = []
    sroot = _xml_root(zf, "xl/sharedStrings.xml")
    if sroot is not None:
        for si in sroot:
            ss.append("".join(e.text or "" for e in si.iter() if _t(e.tag) == "t"))
    names = []
    wroot = _xml_root(zf, "xl/workbook.xml")
    if wroot is not None:
        names = [e.get("name") or "" for e in wroot.iter() if _t(e.tag) == "sheet"]
    sheets = sorted((n for n in zf.namelist() if re.match(r"^xl/worksheets/sheet\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))
    out, total = [], 0
    for idx, n in enumerate(sheets):
        root = _xml_root(zf, n)
        title = names[idx] if idx < len(names) else f"Planilha {idx + 1}"
        out.append(f"## Planilha: {title}")
        rows = 0
        for row in (e for e in root.iter() if _t(e.tag) == "row"):
            cells = {}
            for c in row:
                if _t(c.tag) != "c":
                    continue
                t, val = c.get("t"), ""
                v = next((x for x in c if _t(x.tag) == "v"), None)
                if t == "s" and v is not None and (v.text or "").isdigit() and int(v.text) < len(ss):
                    val = ss[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(e.text or "" for e in c.iter() if _t(e.tag) == "t")
                elif v is not None:
                    val = v.text or ""
                if val != "":
                    cells[_col_index(c.get("r"))] = val.replace("\t", " ").replace("\n", " ")
            if cells:
                line = "\t".join(cells.get(i, "") for i in range(max(cells) + 1))
                out.append(line)
                total += len(line) + 1
            rows += 1
            if rows >= max_rows or total > max_chars:
                out.append("[… planilha truncada]")
                break
        if total > max_chars:
            break
    return "\n".join(out)


def extract_office(path: str, ext: str) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            _zip_check(zf)
            names = set(zf.namelist())
            need = {"docx": "word/", "xlsx": "xl/", "pptx": "ppt/"}[ext]
            if "[Content_Types].xml" not in names or not any(n.startswith(need) for n in names):
                raise AttachError("bad_office", f"O arquivo não é um .{ext} válido.", 415)
            txt = {"docx": _docx_text, "xlsx": _xlsx_text, "pptx": _pptx_text}[ext](zf)
    except zipfile.BadZipFile:
        raise AttachError("bad_office", f"O arquivo não é um .{ext} válido.", 415)
    return txt[:MAX_TEXT_STORE]


# ── imagens (Pillow) ──────────────────────────────────────────────────────────────────────────────────────────────────────
def image_for_model(path: str, ext: str) -> tuple[str, bytes]:
    """(media_type, bytes) prontos para o modelo: BMP→PNG, imagem enorme reduzida/recomprimida. Pillow limita 'decompression bomb'."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 80_000_000
    size = os.path.getsize(path)
    native = IMAGE_NATIVE.get(ext)
    with Image.open(path) as im:
        w, h = im.size
        if native and size <= MODEL_IMAGE_BYTES and max(w, h) <= 8000:
            with open(path, "rb") as f:
                return native, f.read()
        im.load()
        if im.mode in ("P", "LA", "PA"):
            im = im.convert("RGBA")
        if max(w, h) > MODEL_IMAGE_SIDE:
            im.thumbnail((MODEL_IMAGE_SIDE, MODEL_IMAGE_SIDE))
        has_alpha = im.mode in ("RGBA", "LA")
        for fmt, q in (("PNG", None), ("JPEG", 85), ("JPEG", 70), ("JPEG", 55)):
            buf = io.BytesIO()
            src = im if (fmt == "PNG" or not has_alpha) else im.convert("RGB")
            if fmt == "JPEG" and src.mode != "RGB":
                src = src.convert("RGB")
            src.save(buf, fmt, **({"quality": q} if q else {}))
            if buf.tell() <= MODEL_IMAGE_BYTES:
                return ("image/png" if fmt == "PNG" else "image/jpeg"), buf.getvalue()
    raise AttachError("image_too_big", "Não foi possível reduzir a imagem ao tamanho aceito pelo modelo.", 413)


def make_thumb(src: str, dst: str, side=256) -> None:
    """Miniatura JPEG (regenerável; não entra no backup). Mesmo limite de 'decompression bomb' do restante."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 80_000_000
    with Image.open(src) as im:
        im.draft("RGB", (side * 2, side * 2))
        im = im.convert("RGBA") if im.mode in ("P", "LA", "PA", "RGBA") else im.convert("RGB")
        im.thumbnail((side, side))
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.split()[-1] if im.mode == "RGBA" else None)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + ".part"
        bg.save(tmp, "JPEG", quality=78)
    os.replace(tmp, dst)


def image_probe(path: str) -> dict:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = 80_000_000
    with Image.open(path) as im:
        im.verify()
    with Image.open(path) as im:
        return {"width": im.size[0], "height": im.size[1]}


# ── processamento completo de um arquivo recebido ─────────────────────────────────────────────────────────────────────────
def inspect_file(path: str, name: str, declared_mime: str = "") -> dict:
    """Valida e classifica. Devolve {name, ext, mime, kind, proc, error, text, text_truncated, meta}. Levanta AttachError se recusado."""
    size = os.path.getsize(path)
    nm = safe_name(name)
    ext = ext_of(nm)
    kind = classify_ext(ext)
    if size > (MAX_IMAGE_BYTES if kind == "image" else MAX_FILE_BYTES):
        raise AttachError("too_large", f"Arquivo acima do limite ({(MAX_IMAGE_BYTES if kind == 'image' else MAX_FILE_BYTES) // 1048576} MB).", 413)
    check_declared_mime(declared_mime, kind, ext)
    check_signature(path, ext, kind, size)
    out = {"name": nm, "ext": ext, "mime": mime_for(ext), "kind": kind, "proc": "stored", "error": "", "text": "", "text_truncated": False, "meta": {}}
    try:
        if kind == "image":
            out["meta"] = image_probe(path)
            out["proc"] = "vision"
        elif kind == "pdf":
            out["proc"] = "pdf" if size <= MODEL_PDF_BYTES else "stored"
            if out["proc"] == "stored":
                out["error"] = "PDF acima do limite que o modelo recebe; guardado sem análise."
        elif kind == "text":
            txt, tr = read_text_file(path)
            out.update(text=txt, text_truncated=tr, proc="text")
        elif kind == "office":
            out["text"] = extract_office(path, ext)
            out["proc"] = "text"
        elif kind == "archive":
            out["proc"] = "archive"       # o conteúdo é analisado por att_zip (extração segura) no serviço; aqui só o contêiner
        elif kind == "stored" and ext in IMAGE_HEIC:
            try:
                import pillow_heif  # noqa: F401  (opcional: só se instalado)
                out["error"] = "HEIC não convertido nesta versão."
            except ImportError:
                out["error"] = "HEIC/HEIF não é interpretável nesta instalação (sem conversor seguro); guardado para download."
        else:
            out["error"] = "Formato guardado para download; o Brain não consegue interpretá-lo."
    except AttachError:
        raise
    except Exception as e:      # imagem corrompida, DOCX quebrado…: o arquivo é recusado com mensagem clara, nada fica pela metade
        raise AttachError("process_failed", f"Falha ao processar o arquivo ({type(e).__name__}).", 422)
    if kind in ("text", "office") and not out["text"].strip():
        out["proc"] = "stored"
        out["error"] = "Sem texto extraível."
    return out


# ── disco ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def check_space(root: str, need: int):
    os.makedirs(root, exist_ok=True)
    if shutil.disk_usage(root).free < need + MIN_FREE_BYTES:
        raise AttachError("no_space", "Espaço em disco insuficiente para guardar o anexo.", 507)


def to_b64_block(proc: str, media_type: str, data: bytes) -> dict:
    """Bloco de conteúdo do formato oficial de mensagens (stream-json do Claude Code)."""
    b64 = base64.b64encode(data).decode("ascii")
    return {"type": "image" if proc == "vision" else "document", "source": {"type": "base64", "media_type": media_type, "data": b64}}


def clean_tmp(tmp_dir: str, max_age_s=3600) -> int:
    n = 0
    if not os.path.isdir(tmp_dir):
        return 0
    now = time.time()
    for f in os.listdir(tmp_dir):
        p = os.path.join(tmp_dir, f)
        try:
            if os.path.isfile(p) and now - os.path.getmtime(p) > max_age_s:
                os.unlink(p)
                n += 1
        except OSError:
            pass
    return n
