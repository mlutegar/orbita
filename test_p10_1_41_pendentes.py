"""P10.1.41 — arquivar/restaurar prompt: campo `archived` (migração v16 idempotente, com backup), sem tocar em texto, rev nem histórico."""
import glob
import os
import sqlite3

import pytest

from cw.obrain import store as storemod


def test_arquivar_restaurar_e_migracao(tmp_path):
    db = str(tmp_path / "brain.sqlite3")
    s = storemod.Store(db)
    s.create_prompt("proj", "Objetivo", "Corpo", code="P1")
    with sqlite3.connect(db) as c:                      # volta ao esquema v15
        c.execute("ALTER TABLE prompts DROP COLUMN archived")
        c.execute("PRAGMA user_version=15")
    c.close()
    s = storemod.Store(db)
    storemod.Store(db)                                  # segunda abertura: nada a fazer
    assert len(glob.glob(os.path.join(str(tmp_path), "backups", "pre-migracao", "brain-v15-*"))) == 1
    assert s.list_prompts("proj", light=True)[0]["archived"] == 0
    a = s.set_prompt_archived("proj", "P1", True)
    assert (a["archived"], a["rev"], a["body"]) == (1, 1, "Corpo")
    assert s.list_prompts("proj", light=True)[0]["archived"] == 1
    assert s.set_prompt_archived("proj", "P1", False)["archived"] == 0
    with pytest.raises(storemod.StoreError):
        s.set_prompt_archived("outro", "P1", True)
