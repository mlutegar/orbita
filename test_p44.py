"""P44 - Quick Prompts em cards (migracao/validacao) e editar mensagem enviada (fork real do SDK + versoes).

Sem Claude, sem rede: usa o fork_session de verdade do claude_agent_sdk sobre transcripts sinteticos
numa pasta temporaria (CLAUDE_CONFIG_DIR). Rode: python -m pytest test_p44.py
"""
import asyncio
import json
import os
import types
import uuid

import pytest

from cw import quickprompts as qp


# ───────────────────────── Quick Prompts em cards ─────────────────────────
def test_migracao_nome_sem_emoji_e_sem_perder_conteudo():
    longo = "📱 Rode pro celular: Leia o projeto completo.\n\n## ETAPA 1\n- item **um**\n" + "x" * 900
    pc = "💻 Analise este projeto e execute tudo o que for necessario para que a aplicacao rode."
    cards = qp.migrate(["resuma o estado atual do projeto", longo, pc, "continue"])
    assert [c["name"] for c in cards][:1] == ["resuma o estado atual do projeto"]
    c_cel = cards[1]
    assert c_cel["name"] == "Rode pro celular" and c_cel["icon"] == "smartphone"
    assert c_cel["text"] == longo, "o texto (inclui markdown e varias linhas) nao pode mudar"
    assert not any(ch in cards[2]["name"] for ch in "💻📱")
    assert cards[2]["name"].startswith("Analise este projeto") and cards[2]["icon"] == "laptop"
    assert all(c["action"] == "send" and c["scope"] == "all" and c["enabled"] and c["devices"] == "both" for c in cards)
    assert len({c["id"] for c in cards}) == len(cards)


def test_migracao_nomes_unicos_e_n_literal():
    cards = qp.migrate(["continue", "continue", "Quero deployar\\n\\n**Dados**\\n- IP"])
    assert [c["name"] for c in cards[:2]] == ["continue", "continue 2"]
    assert "\n" in cards[2]["text"] and "\\n" not in cards[2]["text"]


def test_migracao_prompts_por_projeto_viram_cards_do_projeto():
    cards = qp.migrate(["a"], {"C:/proj/x": ["so do x"]})
    assert cards[1]["scope"] == "projects" and cards[1]["projects"] == ["C:/proj/x"]


def test_normalize_card_valida_campos():
    c = qp.normalize_card({"name": "N", "text": "t", "action": "hack", "devices": "tv", "scope": "projects", "projects": ["p", 3]})
    assert c["action"] == "insert" and c["devices"] == "both" and c["projects"] == ["p"]
    assert qp.normalize_card({"scope": "all", "projects": ["p"], "name": "x"})["projects"] == []
    assert qp.normalize_card("lixo") is None
    ids = [c["id"] for c in qp.normalize_cards([{"id": "a", "name": "1"}, {"id": "a", "name": "2"}])]
    assert len(set(ids)) == 2


def test_nome_derivado_curto():
    assert qp.derive_name("Voce e um especialista em gestao de produto e desenvolvimento de software. Vou passar") .endswith("…")
    assert len(qp.derive_name("a" * 200)) <= qp.NAME_MAX + 1


# ───────────────────────── Editar mensagem (fork da sessao) ─────────────────────────
import claude_web as cw  # noqa: E402

KEY = "proj-edit::p44"


def _write_session(cfg_dir, cwd, sid, turns):
    """turns: [(texto_do_usuario, resposta)]. Devolve a lista de uuids em ordem."""
    from claude_agent_sdk._internal.sessions import _sanitize_path
    d = os.path.join(cfg_dir, "projects", _sanitize_path(os.path.realpath(cwd)))
    os.makedirs(d, exist_ok=True)
    uuids, parent, lines = [], None, []
    for u, a in turns:
        for role, text in (("user", u), ("assistant", a)):
            uid = str(uuid.uuid4())
            msg = {"role": role, "content": text} if role == "user" else {"role": "assistant", "content": [{"type": "text", "text": text}]}
            lines.append({"parentUuid": parent, "isSidechain": False, "type": role, "message": msg, "uuid": uid,
                          "sessionId": sid, "timestamp": "2026-12-02T10:00:00.000Z", "cwd": cwd})
            uuids.append(uid)
            parent = uid
    with open(os.path.join(d, sid + ".jsonl"), "w", encoding="utf-8") as f:
        for ln in lines:
            f.write(json.dumps(ln) + "\n")
    return uuids


def _append_turn(cfg_dir, cwd, sid, user_text, answer):
    from claude_agent_sdk import get_session_messages
    from claude_agent_sdk._internal.sessions import _sanitize_path
    path = os.path.join(cfg_dir, "projects", _sanitize_path(os.path.realpath(cwd)), sid + ".jsonl")
    msgs = get_session_messages(sid, directory=cwd) if os.path.exists(path) else []
    parent = msgs[-1].uuid if msgs else None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for role, text in (("user", user_text), ("assistant", answer)):
            uid = str(uuid.uuid4())
            msg = {"role": role, "content": text} if role == "user" else {"role": "assistant", "content": [{"type": "text", "text": text}]}
            f.write(json.dumps({"parentUuid": parent, "isSidechain": False, "type": role, "message": msg, "uuid": uid,
                                "sessionId": sid, "timestamp": "2026-12-02T10:00:00.000Z", "cwd": cwd}) + chr(10))
            parent = uid


@pytest.fixture
def env(monkeypatch, tmp_path):
    cfg_dir = str(tmp_path / "cfg")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", cfg_dir)
    cwd = str(tmp_path / "proj")
    os.makedirs(cwd)
    monkeypatch.setattr(cw, "HISTORY_DIR", str(tmp_path / "hist"))
    os.makedirs(cw.HISTORY_DIR)
    cw._history_seq.clear()
    monkeypatch.setattr(cw, "_history_buffer", {})
    monkeypatch.setattr(cw, "mark_transcripts_dirty", lambda: None)
    monkeypatch.setattr(cw, "authed", lambda r: True)
    sent, bcast, recon = [], [], []
    monkeypatch.setattr(cw, "broadcast", lambda ev: bcast.append(ev))

    async def fake_run_send(text, key, **kw):
        sent.append((text, kw))
        # simula o Claude gravando o turno na sessao atual (ou criando uma, se a aba comecou do zero)
        meta = cw.S.session_meta[key]
        if not meta.get("claude_session_id"):
            meta["claude_session_id"] = str(uuid.uuid4())
        _append_turn(cfg_dir, cwd, meta["claude_session_id"], text, "resposta nova a: " + text)
        cw.emit(key, {"type": "user", "text": text, **(kw.get("extra_emit") or {})})
        cw.emit(key, {"type": "assistant", "text": "resposta nova a: " + text})

    async def fake_reconnect(key):
        recon.append(cw.S.session_meta[key].get("claude_session_id"))
        return object()

    monkeypatch.setattr(cw, "run_send", fake_run_send)
    monkeypatch.setattr(cw, "_reconnect_client", fake_reconnect)
    monkeypatch.setattr(cw, "provider_for_key", lambda k: "claude")
    monkeypatch.setattr(cw, "record_prompt", lambda *a, **k: None)
    monkeypatch.setattr(cw, "save_session_meta", lambda m: None)
    cw.S.paths[KEY] = cwd
    cw.S.busy[KEY] = False
    cw.S.transcripts.pop(KEY, None)
    sid = str(uuid.uuid4())
    uuids = _write_session(cfg_dir, cwd, sid, [("primeira pergunta", "r1"), ("segunda pergunta", "r2"), ("terceira pergunta", "r3")])
    cw.S.session_meta[KEY] = {"claude_session_id": sid, "path": cwd}
    for u, a in [("primeira pergunta", "r1"), ("segunda pergunta", "r2"), ("terceira pergunta", "r3")]:
        cw.emit(KEY, {"type": "user", "text": u})
        cw.emit(KEY, {"type": "assistant", "text": a})
    yield types.SimpleNamespace(cwd=cwd, sid=sid, uuids=uuids, sent=sent, bcast=bcast, recon=recon, cfg=cfg_dir)
    cw.S.session_meta.pop(KEY, None)
    cw.S.paths.pop(KEY, None)
    cw.S.transcripts.pop(KEY, None)


class Req:
    def __init__(self, body):
        self._b = body

    async def json(self):
        return self._b


def call(fn, body):
    async def run():
        r = await fn(Req(body))
        await asyncio.sleep(0)       # deixa a task do run_send simulado rodar
        await asyncio.sleep(0)
        return r
    r = asyncio.run(run())
    return r.status_code, json.loads(r.body)


def visible(key=KEY):
    return [(x["type"], x["text"]) for x in cw._history_iter(key) if x["type"] in ("user", "assistant")]


def user_item(key, text):
    return next(x for x in cw._history_iter(key, raw=True) if x["type"] == "user" and x["text"] == text)


def test_editar_forka_a_sessao_antes_da_mensagem_e_esconde_o_ramo_antigo(env):
    it = user_item(KEY, "segunda pergunta")
    st, d = call(cw.api_edit_message, {"key": KEY, "id": it["id"], "text": "segunda pergunta EDITADA"})
    assert st == 200, d
    # o fork foi de verdade: sessao nova, com so o que vem ANTES da mensagem editada
    new_sid = cw.S.session_meta[KEY]["claude_session_id"]
    assert new_sid != env.sid and env.recon == [new_sid]
    from claude_agent_sdk import get_session_messages
    forked = get_session_messages(new_sid, directory=env.cwd)
    # so o que vem ANTES da mensagem editada foi copiado (1a pergunta + resposta); depois vem o turno novo
    assert [m.type for m in forked] == ["user", "assistant", "user", "assistant"]
    assert forked[0].message["content"] == "primeira pergunta"
    assert forked[2].message["content"] == "segunda pergunta EDITADA"
    assert all("segunda pergunta" != getattr(m, "message", {}).get("content") for m in forked[:2])
    assert len(get_session_messages(env.sid, directory=env.cwd)) == 6, "a sessao original nao pode ser alterada"
    # o envio saiu com o texto novo e o id esperado
    assert env.sent[0][0] == "segunda pergunta EDITADA" and env.sent[0][1]["extra_emit"]["id"] == d["id"]
    # a tela mostra a conversa ate a mensagem anterior + a nova versao; o resto do ramo antigo some
    assert visible() == [("user", "primeira pergunta"), ("assistant", "r1"),
                         ("user", "segunda pergunta EDITADA"), ("assistant", "resposta nova a: segunda pergunta EDITADA")]
    g = cw._edits_payload(KEY)
    assert g == [{"gid": it["id"], "active": 1, "total": 2, "anchor": d["id"]}]
    load = [e for e in env.bcast if e["type"] == "load"][-1]
    assert load["edits"] == g


def test_alternar_versoes_ida_e_volta_restaura_sessao_e_conteudo(env):
    it = user_item(KEY, "segunda pergunta")
    call(cw.api_edit_message, {"key": KEY, "id": it["id"], "text": "versao B"})
    sid_b = cw.S.session_meta[KEY]["claude_session_id"]
    gid = it["id"]
    st, _ = call(cw.api_edit_switch, {"key": KEY, "gid": gid, "version": 0})
    assert st == 200
    assert cw.S.session_meta[KEY]["claude_session_id"] == env.sid
    assert visible()[-4:] == [("user", "segunda pergunta"), ("assistant", "r2"), ("user", "terceira pergunta"), ("assistant", "r3")]
    assert ("user", "versao B") not in visible()
    assert cw._edits_payload(KEY)[0]["active"] == 0
    call(cw.api_edit_switch, {"key": KEY, "gid": gid, "version": 1})
    assert cw.S.session_meta[KEY]["claude_session_id"] == sid_b
    assert visible()[-2:] == [("user", "versao B"), ("assistant", "resposta nova a: versao B")]
    assert ("user", "terceira pergunta") not in visible()


def test_terceira_versao_do_mesmo_ponto_e_navegacao_1_de_3(env):
    it = user_item(KEY, "segunda pergunta")
    st0, d0 = call(cw.api_edit_message, {"key": KEY, "id": it["id"], "text": "versao B"})
    assert st0 == 200, d0
    b = cw._edits_payload(KEY)[0]["anchor"]
    st, d = call(cw.api_edit_message, {"key": KEY, "id": b, "text": "versao C"})
    assert st == 200, d
    p = cw._edits_payload(KEY)
    assert len(p) == 1 and p[0]["total"] == 3 and p[0]["active"] == 2
    assert visible()[-2:] == [("user", "versao C"), ("assistant", "resposta nova a: versao C")]
    assert ("user", "versao B") not in visible()


def test_editar_a_primeira_mensagem_comeca_sessao_nova(env):
    it = user_item(KEY, "primeira pergunta")
    st, d = call(cw.api_edit_message, {"key": KEY, "id": it["id"], "text": "recomeco"})
    assert st == 200, d
    new_sid = cw.S.session_meta[KEY]["claude_session_id"]
    assert new_sid != env.sid and env.recon == [None], "reconectou SEM resume (sessao nova)"
    from claude_agent_sdk import get_session_messages
    assert [m.type for m in get_session_messages(new_sid, directory=env.cwd)] == ["user", "assistant"]
    assert visible() == [("user", "recomeco"), ("assistant", "resposta nova a: recomeco")]


def test_bloqueia_edicao_com_claude_trabalhando(env):
    it = user_item(KEY, "segunda pergunta")
    cw.S.busy[KEY] = True
    st, d = call(cw.api_edit_message, {"key": KEY, "id": it["id"], "text": "x"})
    assert st == 409 and "trabalhando" in d["error"]
    assert not env.sent and cw.S.session_meta[KEY]["claude_session_id"] == env.sid
    st2, _ = call(cw.api_edit_switch, {"key": KEY, "gid": it["id"], "version": 0})
    assert st2 in (404, 409)


def test_mensagem_repetida_pega_a_ocorrencia_certa(env):
    # mesma pergunta duas vezes: editar a ULTIMA deve forkar depois da primeira resposta repetida
    from claude_agent_sdk import get_session_messages
    sid2 = str(uuid.uuid4())
    _write_session(env.cfg, env.cwd, sid2, [("oi", "a"), ("oi", "b")])
    cw.S.session_meta[KEY]["claude_session_id"] = sid2
    cw.emit(KEY, {"type": "user", "text": "oi"})
    cw.emit(KEY, {"type": "assistant", "text": "a"})
    cw.emit(KEY, {"type": "user", "text": "oi"})
    cw.emit(KEY, {"type": "assistant", "text": "b"})
    last = [x for x in cw._history_iter(KEY) if x["type"] == "user" and x["text"] == "oi"][-1]
    st, d = call(cw.api_edit_message, {"key": KEY, "id": last["id"], "text": "oi de novo"})
    assert st == 200, d
    forked = get_session_messages(cw.S.session_meta[KEY]["claude_session_id"], directory=env.cwd)
    assert [m.type for m in forked] == ["user", "assistant", "user", "assistant"]
    assert [m.message["content"] if m.type == "user" else None for m in forked][::2] == ["oi", "oi de novo"],         "forkou depois da 1a resposta (a anterior), nao da 2a"


def test_limpar_conversa_marca_versoes_como_obsoletas(env):
    it = user_item(KEY, "segunda pergunta")
    call(cw.api_edit_message, {"key": KEY, "id": it["id"], "text": "versao B"})
    for g in cw.S.session_meta[KEY]["edits"]:
        g["stale"] = True
    assert cw._edits_payload(KEY) == []
    assert ("user", "terceira pergunta") not in visible(), "o ramo escondido continua escondido"
