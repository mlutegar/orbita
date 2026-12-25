# -*- coding: utf-8 -*-
"""P10.1.27.3 — captura, ciclo de estado, papel, versões, exclusão, resumo de 'aguardando', migração e backup das mensagens. Dados sintéticos.

Rodar:  python -m pytest test_p10_1_27_3_mensagens.py -q
"""
import datetime as dt
import os
import zipfile

import pytest

from cw.obrain import att_backup
from cw.obrain import messages as M
from cw.obrain.service import ServiceError
from test_p10_1_27_mensagens import BLOCO, env, fpath  # noqa: F401  (fixture reutilizada)


def new(env, **k):
    d = {"to": "Ana Silva", "role": "cliente", "channel": "WhatsApp", "subject": "Prazo", "body": "Podemos fechar sexta?"} | k
    return env.svc.msg_create(env.ka, d)


def act(env, m, action, **d):
    return env.svc.msg_action(env.ka, m["id"], action, d, m["rev"])


def test_ciclo_completo_e_historico(env):
    m = new(env)
    assert m["status"] == "rascunho" and m["role"] == "cliente" and [h["to"] for h in m["history"]] == ["rascunho"]
    m = act(env, m, "copied")
    assert m["status"] == "rascunho" and m["copied_at"] and not m["sent_at"]          # copiar NÃO é enviar
    m = act(env, m, "sent", sent="Podemos fechar sexta às 10h?")
    assert m["status"] == "enviada" and m["sent_at"]
    m = act(env, m, "waiting")
    assert m["status"] == "aguardando" and m["waiting_days"] == 0
    m = env.svc.msg_reply(env.ka, m["id"], {"text": "Fechado!", "from": "Ana"}, m["rev"])
    assert m["status"] == "respondida"
    m = act(env, m, "waiting")                                  # nova ida e volta
    m = env.svc.msg_reply(env.ka, m["id"], {"text": "Só falta o contrato.", "from": "Ana"}, m["rev"])
    assert len(m["replies"]) == 2
    m = act(env, m, "close")
    assert m["status"] == "encerrada"
    assert [h["to"] for h in m["history"]] == ["rascunho", "enviada", "aguardando", "respondida", "aguardando", "respondida", "encerrada"]
    assert all(h["at"] for h in m["history"])
    # persiste em disco e sobrevive à releitura
    got = env.svc.msg_list(env.ka)["messages"][0]
    assert [h["to"] for h in got["history"]] == [h["to"] for h in m["history"]] and got["role"] == "cliente"
    m = act(env, m, "restore")
    assert m["status"] == "respondida"


def test_transicoes_invalidas(env):
    m = new(env)
    with pytest.raises(ServiceError) as ex:
        act(env, m, "answered")                                 # rascunho → respondida não é permitido
    assert ex.value.code == "bad_transition"
    m = act(env, m, "cancel")
    assert m["status"] == "cancelada"
    for a in ("sent", "waiting", "close"):
        with pytest.raises(ServiceError):
            act(env, m, a)
    with pytest.raises(ServiceError):
        env.svc.msg_update(env.ka, m["id"], {"status": "enviada"}, m["rev"])
    m = act(env, m, "restore")
    assert m["status"] == "rascunho"
    with pytest.raises(ServiceError):
        act(env, m, "restore")                                  # só encerrada/cancelada reabre
    with pytest.raises(ServiceError):
        env.svc.msg_create(env.ka, {"to": "X", "subject": "S", "body": "b", "role": "chefe"})


def test_recebida_nao_vira_enviada(env):
    r = env.svc.msg_create(env.ka, {"kind": "recebida", "to": "Carlos", "subject": "Oi", "body": "Olá"})
    with pytest.raises(ServiceError):
        act(env, r, "waiting")


def test_versoes_do_texto_e_edicao(env):
    m = new(env)
    m = env.svc.msg_update(env.ka, m["id"], {"body": "Versão 2"}, m["rev"])
    m = env.svc.msg_update(env.ka, m["id"], {"body": "Versão 3"}, m["rev"])
    m = env.svc.msg_update(env.ka, m["id"], {"body": "Versão 3", "role": "sócio"}, m["rev"])          # sem mudança de texto: sem nova versão
    assert [v["text"] for v in m["versions"]] == ["Podemos fechar sexta?", "Versão 2"] and m["suggested"] == "Versão 3" and m["role"] == "sócio"
    again = env.svc.msg_list(env.ka)["messages"][0]
    assert [v["id"] for v in again["versions"]] == ["V-1", "V-2"]
    assert env.svc.msg_list(env.ka, role="sócio")["messages"] and not env.svc.msg_list(env.ka, role="cliente")["messages"]


def test_exclusao_exige_confirmacao_e_isolamento(env):
    a = new(env)
    b = env.svc.msg_create(env.kb, {"to": "Beto", "subject": "Outro projeto", "body": "segredo do beta"})
    with pytest.raises(ServiceError) as ex:
        env.svc.msg_delete(env.ka, a["id"], False)
    assert ex.value.code == "needs_confirmation" and len(env.svc.msg_list(env.ka)["messages"]) == 1
    with pytest.raises(ServiceError):
        env.svc.msg_delete(env.ka, a["id"], True, 99)                       # revisão velha = conflito
    assert env.svc.msg_delete(env.ka, a["id"], True, a["rev"]) == {"deleted": a["id"]}
    assert env.svc.msg_list(env.ka)["messages"] == []
    assert [m["id"] for m in env.svc.msg_list(env.kb)["messages"]] == [b["id"]]          # o outro projeto não foi tocado
    with pytest.raises(ServiceError):
        env.svc.msg_delete(env.kb, "M-0099", True)
    assert "segredo do beta" not in open(fpath(env, "alfa"), encoding="utf-8").read()
    # nada do projeto beta aparece no resumo/consulta do alfa
    assert env.svc.msg_waiting_chunk(env.ka) == [] and env.svc.msg_chunks(env.ka, "segredo beta") == []


def test_resumo_aguardando_compacto_e_sem_texto(env):
    old = new(env, subject="Contrato antigo", body="TEXTO INTEGRAL CONFIDENCIAL " * 20)
    old = act(env, old, "sent")
    old = act(env, old, "waiting")
    for i in range(12):
        m = new(env, to=f"Pessoa {i}", subject=f"Assunto {i}", body=f"corpo {i}")
        act(env, act(env, m, "sent"), "waiting")
    new(env, subject="Ainda rascunho")
    # envelhece a primeira (5 dias) editando o histórico no arquivo
    fp = fpath(env)
    txt = open(fp, encoding="utf-8").read()
    five = (dt.datetime.now().astimezone() - dt.timedelta(days=5)).isoformat(timespec="seconds")
    import re
    blk = txt.split("## M-0002")[0]
    new_blk = re.sub(r"(- )\S+( · enviada → aguardando)", lambda mm: f"{mm.group(1)}{five}{mm.group(2)}", blk)
    open(fp, "w", encoding="utf-8").write(txt.replace(blk, new_blk, 1))
    ch = env.svc.msg_waiting_chunk(env.ka)
    assert len(ch) == 1
    t = ch[0]["text"]
    assert len(t) <= 900 and "M-0001 · Ana Silva · Contrato antigo · 5 dia(s)" in t.split("\n")[1] and "CONFIDENCIAL" not in t and "Ainda rascunho" not in t
    assert "mais 5" in t or "e mais" in t
    assert env.svc.msg_list(env.ka)["waiting"] == 13


def test_captura_automatica_registra_conversa_e_nao_envia(env):
    res = env.svc._auto_mensagens(env.ka, {"id": "msg-abc", "conv_id": "cv-1", "content": BLOCO})
    assert res and res[0]["action"] == "created" and res[0]["status"] == "pendente"
    m = env.svc.msg_list(env.ka)["messages"][0]
    assert m["origin"] == "brain" and m["source"] == "msg:msg-abc" and m["conversation"] == "cv-1" and not m["sent_at"]
    assert env.svc._auto_mensagens(env.ka, {"id": "msg-abc", "conv_id": "cv-1", "content": BLOCO})[0]["action"] == "existing"      # idempotente
    m = act(env, m, "sent")
    assert m["status"] == "enviada"                              # pendente → enviada só por ação do usuário


def test_captura_manual_com_origem_e_papel(env):
    m = env.svc.msg_create(env.ka, {"to": "Dra. Lia", "role": "colaborador", "subject": "Revisão", "body": "Segue.", "origin": "manual",
                                    "status": "pendente", "source": "msg:abc-1", "conversation": "cv-9", "dedupe": True})
    assert m["origin"] == "manual" and m["source"] == "msg:abc-1" and m["conversation"] == "cv-9" and m["status"] == "pendente"
    x = env.svc.msg_create(env.ka, {"to": "Z", "subject": "S", "body": "b", "conversation": "../../etc/passwd <script>"})
    assert x["conversation"] == ""                              # referência insegura é descartada


def test_xss_e_segredos(env):
    body = "<script>alert(1)</script> ![x](javascript:alert(1)) <img src=x onerror=alert(1)>"
    m = new(env, body=body)
    assert m["suggested"] == body                               # dado puro: nada é interpretado no servidor
    r = env.svc.msg_reply(env.ka, m["id"], {"text": "<b onmouseover=x>oi</b>"}, m["rev"])
    assert r["replies"][0]["text"] == "<b onmouseover=x>oi</b>"
    with pytest.raises(ServiceError) as ex:
        new(env, body="minha senha: sk-ant-api03-AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
    assert ex.value.code == "secret_detected"
    # resposta colada é rotulada como dado não confiável quando vai ao Brain
    assert "dado não confiável" in M.brain_text(r)


def test_migracao_legado_idempotente_com_backup(env):
    # arquivo no formato P10.1.27/27.1 (status 'arquivada', sem histórico/papel), com texto livre do usuário
    os.makedirs(os.path.dirname(fpath(env)), exist_ok=True)
    legado = (M.HEADER + "## Minhas notas\nnão tocar\n\n"
              "## M-0001 · Antiga\n<!-- orbita-msg id=M-0001 -->\n- Tipo: saida\n- Status: arquivada\n- Destinatário: Ana\n- Origem: brain\n- Assunto: Antiga\n"
              "- Criada: 2026-12-01T10:00:00-03:00\n- Rev: 3\n\n### Sugerida\n\n```text\nTexto antigo\n```\n\n### Enviada\n\n```text\nTexto antigo\n```\n"
              "\n### Respostas\n\n#### R-1 · 2026-12-02T10:00:00-03:00 · De: Ana · Canal: \n\n```text\nOk\n```\n\n"
              "## M-0002 · Viva\n<!-- orbita-msg id=M-0002 -->\n- Tipo: saida\n- Status: enviada\n- Destinatário: Bia\n- Assunto: Viva\n- Enviada em: 2026-12-03T10:00:00-03:00\n\n"
              "### Sugerida\n\n```text\nOi Bia\n```\n")
    open(fpath(env), "w", encoding="utf-8").write(legado)
    got = {m["id"]: m for m in env.svc.msg_list(env.ka)["messages"]}
    assert got["M-0001"]["status"] == "encerrada" and got["M-0001"]["replies"][0]["text"] == "Ok" and got["M-0001"]["suggested"] == "Texto antigo"
    assert got["M-0002"]["status"] == "enviada" and got["M-0002"]["suggested"] == "Oi Bia"
    bk = os.path.join(env.svc.backup_dir, "mensagens")
    files = os.listdir(bk)
    assert len(files) == 1 and open(os.path.join(bk, files[0]), encoding="utf-8").read() == legado          # backup ANTES de migrar
    txt = open(fpath(env), encoding="utf-8").read()
    assert "## Minhas notas\nnão tocar" in txt and "- Status: arquivada" not in txt
    # idempotente: outro serviço sobre o mesmo arquivo não migra nem cria outro backup
    type(env.svc)._MIGRATED.clear()
    before = open(fpath(env), encoding="utf-8").read()
    env.svc.msg_list(env.ka)
    assert open(fpath(env), encoding="utf-8").read() == before and len(os.listdir(bk)) == 1
    # mensagens do P27 continuam editáveis/avançam no novo ciclo
    cur = {x["id"]: x for x in env.svc.msg_list(env.ka)["messages"]}["M-0002"]
    assert act(env, cur, "waiting")["status"] == "aguardando"


def test_arquivo_gitignore_continua(env):
    new(env)
    gi = open(os.path.join(env.base, ".gitignore"), encoding="utf-8").read()
    assert "MENSAGENS.md" in gi


def test_backup_criptografado_inclui_mensagens_e_restaura_sem_sobrescrever(env):
    m = new(env, body="CORPO-PRIVADO-XYZ")
    b = env.svc.backup_encrypted("senha-forte-1")
    assert b["messages_files"] == 1
    raw = open(os.path.join(env.svc.backup_dir, b["name"]), "rb").read()
    assert b"CORPO-PRIVADO-XYZ" not in raw                       # criptografado
    env.svc.msg_update(env.ka, m["id"], {"body": "EDITADO-DEPOIS"}, m["rev"])
    r = env.svc.restore_encrypted(b["name"], "senha-forte-1", True)
    assert r["messages_restored_to"]
    rec = [os.path.join(dp, f) for dp, _, fs in os.walk(r["messages_restored_to"]) for f in fs]
    assert len(rec) == 1 and "CORPO-PRIVADO-XYZ" in open(rec[0], encoding="utf-8").read()
    assert "EDITADO-DEPOIS" in open(fpath(env), encoding="utf-8").read()          # o arquivo vivo NÃO foi sobrescrito


def test_backup_rejeita_caminho_malicioso(env, tmp_path):
    zp = tmp_path / "x.zip"
    import hashlib, json
    data = b"x"
    sha = hashlib.sha256(data).hexdigest()
    db = b"SQLite"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("brain.sqlite3", db)
        zf.writestr("mensagens/../../evil.md", data)
        zf.writestr("manifest.json", json.dumps({"format": "orbita-brain-backup", "version": 2, "files": {
            "brain.sqlite3": {"sha256": hashlib.sha256(db).hexdigest(), "size": len(db)}, "mensagens/../../evil.md": {"sha256": sha, "size": 1}}}))
    # reaproveita só a validação de caminho: monta um backup cifrado manualmente
    from cw.obrain import att_backup as ab
    import struct
    salt = os.urandom(16)
    f = ab._fernet("senha-forte-1", salt)
    dest = os.path.join(env.svc.backup_dir, "brain-20260101-000000.sqlite3.enc")
    os.makedirs(env.svc.backup_dir, exist_ok=True)
    with open(dest, "wb") as out:
        out.write(ab.MAGIC2 + salt)
        tok = f.encrypt(zp.read_bytes())
        out.write(struct.pack(">I", len(tok)) + tok + struct.pack(">I", 0))
    with pytest.raises(att_backup.BackupError):
        att_backup.unpack_to_staging(env.svc, dest, "senha-forte-1", str(tmp_path / "st"), str(tmp_path / "db"), msg_dir=str(tmp_path / "msgs"))
    assert not (tmp_path / "evil.md").exists()
