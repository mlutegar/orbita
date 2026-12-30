"""P10.1.41 — arquivar/restaurar prompt: campo `archived` (migração v16 idempotente, com backup), sem tocar em texto, rev nem histórico."""
import glob
import os
import sqlite3

import pytest

from cw.obrain import store as storemod


def test_numero_excluido_nao_volta_e_tentativas_ficam(tmp_path):
    s = storemod.Store(str(tmp_path / "brain.sqlite3"))
    for code in ("P0", "P1"):
        s.create_prompt("proj", "Objetivo", "Corpo " + code, code=code)
    run = s.create_prompt_run("proj", "P1", text="Corpo P1", cwd=str(tmp_path))
    s.update_prompt_run(run["id"], state="failed", error="a aba não abriu")
    s.delete_prompt("proj", "P1")
    assert [p["code"] for p in s.list_prompts("proj")] == ["P0"]
    assert [r["state"] for r in s.list_prompt_runs("proj", "P1")] == ["failed"]
    assert s.next_prompt_code("proj") == "P2"
    assert s.create_prompt("proj", "Novo", "Outro corpo")["code"] == "P2"
    with pytest.raises(storemod.StoreError):
        s.create_prompt("proj", "Novo", "Mais um", code="P1")


def test_arquivar_restaurar_e_migracao(tmp_path):
    db = str(tmp_path / "brain.sqlite3")
    s = storemod.Store(db)
    s.create_prompt("proj", "Objetivo", "Corpo", code="P1")
    with sqlite3.connect(db) as c:                      # volta ao esquema v15
        c.execute("ALTER TABLE prompts DROP COLUMN archived")
        c.execute("ALTER TABLE prompt_runs DROP COLUMN pending_task")          # v17 (P10.1.45)
        c.execute("ALTER TABLE prompt_runs DROP COLUMN report_updated_at")
        c.execute("DROP TABLE report_versions")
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
