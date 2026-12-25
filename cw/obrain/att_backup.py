"""P10.1.6 — backup criptografado v2 do Brain: banco + anexos privados + manifesto com SHA-256, em fluxo (sem carregar tudo na memória).

Formato: `OBRAINENC2` + salt(16) + blocos [tamanho(4, big-endian)][token Fernet de ≤1 MiB] + bloco final de tamanho 0.
O conteúdo decifrado é um ZIP (sem compressão) com `manifest.json`, `brain.sqlite3` e `attachments/<rel>`.
Compatível com o formato v1 (`OBRAINENC1`, só banco), que continua restaurável. NÃO inclui credenciais, config.json nem arquivos externos.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import time
import zipfile

from . import attachments as att

MAGIC2 = b"OBRAINENC2"
CHUNK = 1 << 20
MANIFEST = "manifest.json"
DB_NAME = "brain.sqlite3"


class BackupError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _fernet(password, salt):
    from cryptography.fernet import Fernet
    from .service import _enc_key
    return Fernet(_enc_key(password, salt))


def _sha_copy(src, dst) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    for b in iter(lambda: src.read(CHUNK), b""):
        h.update(b)
        dst.write(b)
        n += len(b)
    return h.hexdigest(), n


def pack(svc, password, dest) -> dict:
    """Escreve o backup criptografado em `dest` (atomicamente). Devolve estatísticas."""
    os.makedirs(svc.backup_dir, exist_ok=True)
    tmp_db = os.path.join(svc.backup_dir, "enc-tmp.sqlite3")
    tmp_zip = os.path.join(svc.backup_dir, "enc-tmp.zip")
    files, missing = {}, []
    try:
        svc.store.backup_to(tmp_db)
        with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_STORED, allowZip64=True) as zf:
            with open(tmp_db, "rb") as s, zf.open(DB_NAME, "w", force_zip64=True) as d:
                sha, n = _sha_copy(s, d)
            files[DB_NAME] = {"sha256": sha, "size": n}
            rels = {f["blob"] for f in svc.store.all_attachment_files()} | set(svc.store.all_text_files())
            for rel in sorted(rels):
                try:
                    p = att.abs_path(svc.attach_dir, rel)
                    with open(p, "rb") as s, zf.open("attachments/" + rel, "w", force_zip64=True) as d:
                        sha, n = _sha_copy(s, d)
                    files["attachments/" + rel] = {"sha256": sha, "size": n}
                except (OSError, att.AttachError):
                    missing.append(rel)
            msgs = []
            try:
                for arc, p in svc.msg_backup_files():          # P10.1.27.3: MENSAGENS.md privados (ficam fora do Git) entram no backup criptografado
                    with open(p, "rb") as s, zf.open(arc, "w", force_zip64=True) as d:
                        sha, n = _sha_copy(s, d)
                    files[arc] = {"sha256": sha, "size": n}
                    msgs.append(arc)
            except OSError:
                missing.append("mensagens")
            zf.writestr(MANIFEST, json.dumps({"format": "orbita-brain-backup", "version": 2, "created": time.time(), "files": files,
                                              "missing": missing, "messages": msgs}, ensure_ascii=False))
        salt = os.urandom(16)
        f = _fernet(password, salt)
        with open(dest + ".part", "wb") as out, open(tmp_zip, "rb") as src:
            out.write(MAGIC2 + salt)
            for b in iter(lambda: src.read(CHUNK), b""):
                tok = f.encrypt(b)
                out.write(struct.pack(">I", len(tok)) + tok)
            out.write(struct.pack(">I", 0))
        os.replace(dest + ".part", dest)
    finally:
        for p in (tmp_db, tmp_zip, dest + ".part"):
            try:
                os.unlink(p)
            except OSError:
                pass
    return {"attachments": sum(1 for k in files if k.startswith("attachments/") and k.endswith(".dat")), "files": len(files), "missing": missing, "messages": len(msgs),
            "bytes": os.path.getsize(dest)}


def _decrypt_to(src_path, password, out_zip):
    from cryptography.fernet import InvalidToken
    with open(src_path, "rb") as f:
        head = f.read(len(MAGIC2) + 16)
        if not head.startswith(MAGIC2) or len(head) < len(MAGIC2) + 16:
            raise BackupError("bad_backup", "Arquivo não é um backup criptografado do Órbita Brain.")
        fer = _fernet(password or "", head[len(MAGIC2):])
        with open(out_zip, "wb") as out:
            while True:
                lb = f.read(4)
                if len(lb) < 4:
                    raise BackupError("bad_backup", "Backup truncado.")
                (n,) = struct.unpack(">I", lb)
                if n == 0:
                    return
                if n > 4 * CHUNK:
                    raise BackupError("bad_backup", "Backup corrompido.")
                tok = f.read(n)
                if len(tok) < n:
                    raise BackupError("bad_backup", "Backup truncado.")
                try:
                    out.write(fer.decrypt(tok))
                except InvalidToken:
                    raise BackupError("bad_password", "Senha incorreta ou arquivo corrompido.")


def is_v2(path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(len(MAGIC2)) == MAGIC2
    except OSError:
        return False


def unpack_to_staging(svc, src_path, password, staging_dir, db_out, msg_dir=None) -> dict:
    """Decifra, VALIDA o manifesto/hashes e extrai para `staging_dir` (anexos) e `db_out` (banco). Nada do app é tocado."""
    tmp_zip = os.path.join(svc.backup_dir, "restore-tmp.zip")
    try:
        _decrypt_to(src_path, password, tmp_zip)
        try:
            zf = zipfile.ZipFile(tmp_zip)
        except zipfile.BadZipFile:
            raise BackupError("bad_backup", "Backup corrompido.")
        with zf:
            try:
                man = json.loads(zf.read(MANIFEST))
            except (KeyError, ValueError):
                raise BackupError("bad_backup", "Backup sem manifesto válido.")
            files = man.get("files") or {}
            if man.get("format") != "orbita-brain-backup" or DB_NAME not in files:
                raise BackupError("bad_backup", "Manifesto inválido.")
            os.makedirs(staging_dir, exist_ok=True)
            for name, meta in files.items():
                if name == DB_NAME:
                    target = db_out
                elif name.startswith("mensagens/"):
                    # Mensagens NUNCA sobrescrevem o arquivo vivo da base: vão para uma pasta de recuperação, para o usuário conferir e copiar.
                    if not msg_dir:
                        continue
                    parts = name.split("/")
                    if ".." in parts or any(x in ("", ".") for x in parts) or "\\" in name or ":" in name:
                        raise BackupError("bad_backup", "Caminho inválido dentro do backup.")
                    target = os.path.join(msg_dir, *parts[1:])
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                else:
                    if not name.startswith("attachments/"):
                        raise BackupError("bad_backup", "Entrada inesperada no backup.")
                    rel = name[len("attachments/"):]
                    try:
                        target = att.abs_path(staging_dir, rel)         # sem '..', absoluto, symlink
                    except att.AttachError:
                        raise BackupError("bad_backup", "Caminho inválido dentro do backup.")
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                h, n = hashlib.sha256(), 0
                try:
                    zi = zf.open(name)
                except KeyError:
                    raise BackupError("integrity", f"Arquivo ausente no backup: {name}")
                with zi, open(target, "wb") as out:
                    for b in iter(lambda: zi.read(CHUNK), b""):
                        h.update(b)
                        out.write(b)
                        n += len(b)
                if h.hexdigest() != meta.get("sha256") or n != meta.get("size"):
                    raise BackupError("integrity", f"Falha de integridade (SHA-256) em {name}.")
            nmsg = sum(1 for k in files if k.startswith("mensagens/"))
            return {"files": len(files) - 1 - nmsg, "missing": man.get("missing") or [], "messages": nmsg, "messages_dir": msg_dir if nmsg and msg_dir else ""}
    except BaseException:
        shutil.rmtree(staging_dir, ignore_errors=True)
        raise
    finally:
        try:
            os.unlink(tmp_zip)
        except OSError:
            pass
