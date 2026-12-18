"""P10.1.8 - restauração SEGURA do banco do Brain para a versão anterior (rollback da rc24 -> rc23).

  python scripts/p1018_rollback_db.py --data <pasta orbita_brain> [--backup brain-v3-AAAAMMDD-HHMMSS.sqlite3] [--apply]

Sem --apply só mostra o plano. Com --apply: (1) recusa se o banco estiver em uso por outro processo; (2) copia INTEGRALMENTE a pasta atual
(dados mais recentes) para <pasta>/../orbita_brain.preservado-<data>; (3) restaura a cópia escolhida, apagando -wal/-shm do banco substituído;
(4) confere integrity_check e user_version. ATENÇÃO: o que foi criado depois da atualização (conversas, prompts, execuções, anexos) deixa de
aparecer no histórico ativo da versão antiga; fica na cópia preservada. Nunca rode contra o banco real sem encerrar o Órbita."""
import argparse
import glob
import os
import shutil
import sqlite3
import sys
import time


def plan(data, backup=None):
    db = os.path.join(data, "brain.sqlite3")
    bks = sorted(glob.glob(os.path.join(data, "backups", "pre-migracao", "brain-v*-*.sqlite3")))
    if backup:
        cand = [b for b in bks if os.path.basename(b) == backup or b == backup]
        if not cand:
            raise SystemExit(f"backup não encontrado: {backup}")
        bk = cand[0]
    else:
        bk = bks[0] if bks else None            # o MAIS ANTIGO = o estado imediatamente anterior à 1ª migração
    if not bk:
        raise SystemExit("nenhum backup pré-migração encontrado")
    return db, bk, bks


def apply(data, backup=None):
    db, bk, _ = plan(data, backup)
    c = sqlite3.connect(db, timeout=2)
    try:
        c.execute("BEGIN EXCLUSIVE"); c.execute("ROLLBACK")      # falha se outro processo estiver usando
    except sqlite3.OperationalError:
        raise SystemExit("o banco está em uso: encerre o Órbita antes de restaurar")
    finally:
        c.close()
    keep = data.rstrip("\\/") + ".preservado-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copytree(data, keep)
    for suf in ("", "-wal", "-shm"):
        try:
            os.remove(db + suf)
        except FileNotFoundError:
            pass
        except PermissionError:
            raise SystemExit(f"o arquivo {db + suf} está em uso por outro processo: encerre o Órbita e repita (a cópia dos dados atuais já está em {keep}; nada foi restaurado)")
    shutil.copy2(bk, db)
    c = sqlite3.connect(db)
    ok = c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    ver = c.execute("PRAGMA user_version").fetchone()[0]
    c.close()
    if not ok:
        raise SystemExit("integrity_check falhou após restaurar; os dados anteriores estão em " + keep)
    return {"restored_from": bk, "preserved_copy": keep, "user_version": ver}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--backup")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if not a.apply:
        db, bk, bks = plan(a.data, a.backup)
        print(f"banco atual: {db}\nrestauraria de: {bk}\ndisponíveis: {[os.path.basename(b) for b in bks]}\n(use --apply para executar)")
        sys.exit(0)
    print(apply(a.data, a.backup))
