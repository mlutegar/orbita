# -*- coding: utf-8 -*-
"""P10.1.55 — toda mensagem gerada fica no MENSAGENS.md e o Brain vê o estado real a cada turno. Motor FALSO, dados sintéticos.

Rodar:  python -m pytest test_p10_1_55_inventario_mensagens.py -q
"""
import asyncio

import pytest

from cw.obrain import engine as eng
from cw.obrain import messages as M
from cw.obrain.service import ServiceError
from test_p10_1_27_mensagens import env, fpath  # noqa: F401  (fixture reutilizada)


def blk(body, para="Ana", assunto="Prazo"):
    return f"```orbita-mensagem\nPara: {para}\nAssunto: {assunto}\n---\n{body}\n```"


def auto(env, content, mid="m"):
    return env.svc._auto_mensagens(env.ka, {"id": mid, "content": content})


def only(env):
    return {m["id"]: m for m in M.messages_of(M.read_segments(fpath(env)))}


def test_todo_bloco_fechado_e_gravado():
    v = ["```orbita-mensagem\n**Para:** Ana\n**Assunto:** Prazo\n---\nv1\n```",
         "```orbita-mensagem\nPara: Ana\nAssunto: Prazo\nVersão: 2\n---\nv1\n```",
         "```orbita-mensagem\nPara: Ana\nAssunto: Prazo\n\nv1\n```",
         "~~~orbita-mensagem\nPara: Ana\nAssunto: Prazo\n---\nv1\n~~~",
         "1. Opção:\n\n   ```orbita-mensagem\n   Para: Ana\n   Assunto: Prazo\n   ---\n   v1\n   ```"]
    for t in v:
        d = M.extract_drafts(t)
        assert len(d) == 1 and d[0]["to"] == "Ana" and d[0]["subject"] == "Prazo" and "v1" in d[0]["body"], t
    assert "Versão: 2" in M.extract_drafts(v[1])[0]["body"]


def test_gravacao_revisao_envio_resposta_cancelamento_duas_janelas(env):
    s = env.svc
    assert auto(env, blk("versão 1"))[0]["action"] == "created"
    m = only(env)["M-0001"]
    s.msg_update(env.ka, "M-0001", {"body": "versão 1 editada"}, m["rev"])
    # revisão (mesmo Para/Assunto) atualiza a não enviada, mesmo editada, e guarda o texto anterior
    assert auto(env, blk("versão 2"))[0] | {} == {"id": "M-0001", "subject": "Prazo", "to": "Ana", "status": "pendente", "action": "updated"}
    got = only(env)["M-0001"]
    assert got["suggested"] == "versão 2" and [v["text"] for v in got["versions"]] == ["versão 1", "versão 1 editada"]
    # copiar não muda a revisão: a outra janela consegue marcar enviada em seguida
    rev = got["rev"]
    s.msg_action(env.ka, "M-0001", "copied", {}, rev)
    sent = s.msg_action(env.ka, "M-0001", "sent", {}, rev)
    assert only(env)["M-0001"]["status"] == "enviada"
    again = s.msg_action(env.ka, "M-0001", "sent", {}, rev)          # 2ª janela, revisão antiga: idempotente
    assert again["rev"] == sent["rev"] and again["sent_at"] == sent["sent_at"] and len(only(env)["M-0001"]["history"]) == 2
    with pytest.raises(ServiceError):                                # outro texto enviado com revisão antiga é conflito de verdade
        s.msg_action(env.ka, "M-0001", "sent", {"sent": "outro texto"}, rev)
    r1 = s.msg_reply(env.ka, "M-0001", {"text": "Fechado", "from": "Ana"}, sent["rev"])
    r2 = s.msg_reply(env.ka, "M-0001", {"text": "Fechado", "from": "Ana"}, sent["rev"])
    assert r2["rev"] == r1["rev"] and len(only(env)["M-0001"]["replies"]) == 1 and only(env)["M-0001"]["status"] == "respondida"
    # cancelar (descartar), repetido
    assert auto(env, blk("outra", para="Bia"))[0]["id"] == "M-0002"
    a = s.msg_action(env.ka, "M-0002", "cancel", {}, 1)
    b = s.msg_action(env.ka, "M-0002", "cancel", {}, 1)
    assert a["rev"] == b["rev"] and only(env)["M-0002"]["status"] == "cancelada"
    # sugestão antiga com outra mais nova (mesmo Para/Assunto) aparece superada, fora de 'pendente'
    auto(env, blk("antiga", para="Caio"))
    s.msg_create(env.ka, {"to": "Caio", "subject": "Prazo", "body": "nova", "status": "pendente"})
    lst = s.msg_list(env.ka)
    assert {m["id"]: m["superseded_by"] for m in lst["messages"]}["M-0003"] == "M-0004" and lst["counts"]["pendente"] == 1
    assert [m["id"] for m in s.msg_list(env.ka, status="pendente")["messages"]] == ["M-0004"]


def test_falha_de_gravacao_nao_e_silenciosa(env):
    auto(env, blk("v1"))
    with open(fpath(env), "a", encoding="utf-8") as f:
        f.write("\n## Notas\n" + "x" * 262144)
    with pytest.raises(ServiceError) as e:
        auto(env, blk("v2", para="Bia"))
    assert e.value.code == "too_big"


class Fake(eng.Engine):
    id = label = provider = "fake"
    streaming = False

    def __init__(self):
        self.prompts, self.answer, self.ok = [], "ok", True

    def available(self):
        return True, ""

    async def complete(self, system, prompt, *, timeout=120):
        self.prompts.append(prompt)
        return eng.EngineResult(self.ok, self.answer if self.ok else "", code="" if self.ok else "timeout")


def test_bloco_no_contexto_limite_sem_texto_e_aviso_uma_vez(env):
    s, fake = env.svc, Fake()
    s.engines = eng.Registry()
    s.engines.register(fake)

    def cfg(c):
        c["default_engine"], c["engines_allowed"] = "fake", ["fake"]
    s._mutate(cfg)
    cv = s.open_conversation(env.ka)["conversation"]

    def turn(text="oi"):
        r = asyncio.run(s.send(cv["id"], text, engine_id="fake"))
        p = fake.prompts[-1]
        return r, (p.split('origem="inventario-mensagens">')[1].split("</")[0] if 'origem="inventario-mensagens">' in p else "")

    fake.answer = blk("CORPO-SECRETO " + "palavra " * 50)
    r, block = turn()
    assert r["ok"] and block == "" and r["mensagens_registered"][0]["action"] == "created"
    fake.answer = "ok"
    _, block = turn()
    assert "M-0001 · para Ana · Prazo · pendente de envio · sem envio" in block and "Mudanças" not in block and "CORPO-SECRETO" not in block
    s.msg_action(env.ka, "M-0001", "sent", {}, None)
    fake.ok = False
    turn()                                  # turno que falha não consome o aviso
    fake.ok = True
    _, block = turn()
    assert block.count("M-0001 marcada como enviada em ") == 1 and "· enviada · enviada em " in block
    _, block = turn()
    assert "Mudanças" not in block and "· enviada · enviada em " in block
    for i in range(30):
        s.msg_create(env.ka, {"to": f"Pessoa {i} " + "n" * 80, "subject": "Assunto " + "a" * 150, "body": "CORPO-SECRETO", "status": "pendente"})
    block, _, _ = s.msg_inventory_block(env.ka)
    assert len(block) <= 2600 and "CORPO-SECRETO" not in block and "mais antigas" in block
    assert block.count("\n- M-") <= 15 + 8
    assert s.msg_inventory_block(env.kb)[0] == ""          # isolamento: outro projeto não vê nada


def test_resposta_falha_parcial_ainda_grava(env):
    s = env.svc
    cv = s.open_conversation(env.ka)["conversation"]
    am = s.store.add_message(cv["id"], "assistant", blk("parcial"), engine="fake", status="partial")
    asyncio.run(s._capture_msgs({"id": "r"}, cv["id"], env.ka, am["id"], Fake()))
    assert only(env)["M-0001"]["suggested"] == "parcial"


def test_segredo_aparente_nao_e_gravado_e_o_usuario_e_avisado(env):
    s, fake = env.svc, Fake()
    s.engines = eng.Registry()
    s.engines.register(fake)
    s._mutate(lambda c: c.update(default_engine="fake", engines_allowed=["fake"]))
    cv = s.open_conversation(env.ka)["conversation"]
    auto(env, blk("versão limpa"))
    chave = "sk-" + "a1B2" * 8
    casos = [("senha: hunter2hunter2", blk("senha: hunter2hunter2", para="Bia")),
             ("abcdefgh12345678", blk("token: abcdefgh12345678", para="Caio")),
             (chave, blk(f"use {chave}", para="Duda")),
             ("hunter2hunter2", blk("senha: hunter2hunter2")),                                  # revisão de uma pendente
             (chave, blk("texto limpo", para="Edu", assunto=chave)),                            # no assunto
             (chave, blk("senha: outrasenha123", para="Ana", assunto="Prazo") + "\n" + blk("x", para=chave)),      # no destinatário
             (chave, f"```orbita-mensagem\nPara: Ana\nAssunto: Prazo\nCanal: {chave}\n---\nrevisão limpa\n```")]   # no canal, em revisão
    for segredo, bloco in casos:
        antes = len(s.store.messages(cv["id"]))
        fake.answer = bloco
        r = asyncio.run(s.send(cv["id"], "oi", engine_id="fake"))
        assert r["ok"] and all(x["action"] == "blocked" for x in r["mensagens_registered"]), bloco
        with open(fpath(env), encoding="utf-8") as f:
            assert segredo not in f.read()
        assert list(only(env)) == ["M-0001"] and only(env)["M-0001"]["suggested"] == "versão limpa" and not only(env)["M-0001"]["versions"]
        avisos = [m["content"] for m in s.store.messages(cv["id"])[antes:] if m["role"] == "system"]
        assert len(avisos) == 1 and avisos[0].startswith("Mensagem não registrada no MENSAGENS.md") and "parece conter segredo" in avisos[0] and segredo not in avisos[0]
