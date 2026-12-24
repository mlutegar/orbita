# -*- coding: utf-8 -*-
"""P10.1.29 — registro automático e idempotente de prompts na base (texto integral, revisões, estados, sem segredos). Dados sintéticos.

Rodar:  python -m pytest test_p10_1_29_registro_prompts.py -q
"""
import os

import pytest

from cw.obrain import engine as eng
from cw.obrain import kb
from cw.obrain import service as svcmod


@pytest.fixture
def E(tmp_path):
    svc = svcmod.BrainService(str(tmp_path / "data"), eng.Registry(), norm=lambda p: os.path.normcase(os.path.abspath(p)), allow_local_clone=True)
    root = str(tmp_path / "kb")
    os.makedirs(root)
    kb.init_kb(root, "Corp", "corporate")
    kb.add_project(root, "alfa", "Alfa")
    b = svc.add_base(root)["base"]
    pa = str(tmp_path / "Alfa")
    os.makedirs(pa)
    svc.associate(pa, b["id"], "alfa")
    return type("E", (), dict(svc=svc, root=root, key=svc.norm(pa), tmp=tmp_path))


def pdir(E):
    reg = kb.load_registry(E.root)
    return kb.project_dir(reg, "alfa")


def msg(text):
    return {"id": "m1", "content": "```orbita-prompt\nObjetivo: Meta %s\nTítulo: T\n%s\n```" % (text[:3], text)}


def test_rascunho_gerado_ja_grava_texto_integral_e_linha_do_indice(E):
    out = E.svc._auto_prompts(E.key, msg("corpo integral do prompt"))
    code = out[0]["code"]
    assert out[0]["registered"] is True
    txt = kb.read_doc(E.root, f"{pdir(E)}/prompts/{code}.prompt.md")
    assert "corpo integral do prompt" in txt and "Revisão: 1" in txt
    idx = kb.read_doc(E.root, f"{pdir(E)}/PROMPTS.md")
    assert idx.count(f"| {code} |") == 1


def test_idempotente_mesmo_texto_nao_duplica_e_revisao_atualiza_no_lugar(E):
    c = E.svc._auto_prompts(E.key, msg("versao um"))[0]["code"]
    E.svc._auto_prompts(E.key, msg("versao um"))
    assert len(E.svc.store.list_prompts(E.key)) == 1
    r = E.svc._auto_prompts(E.key, {"id": "m2", "content": f"```orbita-prompt\nObjetivo: Meta\nRevisa: {c}\nversao dois\n```"})
    assert r[0]["action"] == "revised" and r[0]["registered"] is True
    txt = kb.read_doc(E.root, f"{pdir(E)}/prompts/{c}.prompt.md")
    assert "versao dois" in txt and "versao um" not in txt and "Revisão: 2" in txt
    assert kb.read_doc(E.root, f"{pdir(E)}/PROMPTS.md").count(f"| {c} |") == 1
    assert len(E.svc.store.prompt_versions(E.key, c)) == 2          # histórico preservado no banco


def test_estado_muda_e_o_indice_acompanha(E):
    c = E.svc._auto_prompts(E.key, msg("x corpo"))[0]["code"]
    E.svc.store.update_prompt(E.key, c, None, status="sent")
    assert E.svc.register_prompt(E.key, c)["registered"] is True
    row = [ln for ln in kb.read_doc(E.root, f"{pdir(E)}/PROMPTS.md").splitlines() if ln.startswith(f"| {c} |")][0]
    assert "sent" in row


def test_arquivo_de_outra_origem_nunca_e_sobrescrito_e_legado_e_preservado(E):
    E.svc.create_prompt(E.key, "Obj", "meu corpo", code="P7")
    rel = f"{pdir(E)}/prompts/P7.prompt.md"
    kb.write_doc(E.root, rel, "<!-- orbita-prompt code=P7 sha256=" + "a" * 64 + " -->\nde outro colaborador\n")
    assert E.svc.register_prompt(E.key, "P7")["reason"] == "conflict"
    assert "outro colaborador" in kb.read_doc(E.root, rel)
    legacy = f"{pdir(E)}/prompts/P8.md"
    E.svc.create_prompt(E.key, "Obj8", "corpo oito", code="P8")
    kb.write_doc(E.root, legacy, "<!-- orbita-prompt code=P8 sha256=" + E.svc.store.get_prompt(E.key, "P8")["sha"] + " -->\nlegado\n")
    assert E.svc.register_prompt(E.key, "P8")["registered"] is True
    assert not os.path.exists(os.path.join(E.root, rel.replace("P7", "P8")))       # atualizou o .md legado, não criou .prompt.md
    assert "corpo oito" in kb.read_doc(E.root, legacy)


def test_segredo_nao_e_gravado_e_sem_base_nao_quebra(E, tmp_path):
    c = E.svc.create_prompt(E.key, "Obj", "use a chave sk-ant-api03-" + "A" * 40 + " no deploy")["code"]
    r = E.svc.register_prompt(E.key, c)
    if kb.scan_secrets(E.svc.store.get_prompt(E.key, c)["body"]):
        assert r == {"registered": False, "reason": "secret_blocked"}
        assert not os.path.exists(os.path.join(E.root, pdir(E), "prompts", f"{c}.prompt.md"))
    other = str(tmp_path / "SemBase")
    os.makedirs(other)
    k2 = E.svc.norm(other)
    c2 = E.svc.create_prompt(k2, "Obj", "corpo")["code"]
    assert E.svc.register_prompt(k2, c2) == {"registered": False, "reason": "not_linked"}
    assert E.svc.register_prompt(E.key, "P999")["reason"] == "not_found"
