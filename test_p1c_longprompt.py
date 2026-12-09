# -*- coding: utf-8 -*-
"""Brain-P1c - prompts longos pelo Telegram (cw/telegram_longprompt.py + integração no bot).

Rodar:  python -m pytest test_p1c_longprompt.py -q
Telegram, backend e transcript são simulados (nenhuma sessão real do Claude é executada).
"""
import asyncio
import itertools
import time

import pytest

from cw import telegram_bot as tg
from cw import telegram_longprompt as lp
from test_p42 import FakeApi, FakeBackend, FakeModel, ME, OTHER, TOKEN, cb, run, texts  # noqa: F401
from test_p42 import tmp_path  # noqa: F401  (fixture)

_ids = itertools.count(100)


class TBackend(FakeBackend):
    """FakeBackend + o que o Brain-P1c pede ao Órbita (transcript por aba)."""

    def __init__(self):
        super().__init__()
        self.tr = {"k1": [], "k2": [], "knew": []}
        self.send_error = None

    async def transcript_len(self, key):
        return len(self.tr.setdefault(key, []))

    async def turn_since(self, key, idx):
        items = self.tr.get(key, [])[idx:]
        texts_ = [i["text"] for i in items if i["type"] == "assistant"]
        return {"all": texts_, "last": texts_[-1] if texts_ else "",
                "interrupted": any(i["type"] == "sys" and i["text"].startswith("⏹ Interrompido") for i in items),
                "error": next((i["text"] for i in items if i["type"] == "error"), "")}

    async def orbita_url(self):
        return "http://100.64.0.9:8765/"

    async def send_prompt(self, key, text):
        if self.send_error:
            raise self.send_error
        self.calls.append(("send", key, text))
        self.tr.setdefault(key, []).append({"type": "user", "text": text})


@pytest.fixture
def env(tmp_path):
    clock = {"t": 1_700_000_000.0}
    store = tg.TgStore(str(tmp_path), now=lambda: clock["t"])
    store.d.update(token=TOKEN, enabled=True, chat_id=ME)
    api, be, model = FakeApi(), TBackend(), FakeModel()
    bot = tg.TelegramBot(store, api, be, model, now=lambda: clock["t"], localtime=time.gmtime)
    return type("E", (), dict(store=store, api=api, be=be, model=model, bot=bot, clock=clock, dir=tmp_path))


def m(text, chat=ME, **extra):
    n = next(_ids)
    return {"update_id": n, "message": {"chat": {"id": chat, "type": "private"}, "from": {"id": chat},
                                        "text": text, "date": 1_700_000_000, "message_id": n, **extra}}


def doc(name, size=100, chat=ME):
    n = next(_ids)
    return {"update_id": n, "message": {"chat": {"id": chat, "type": "private"}, "from": {"id": chat}, "date": 1_700_000_000,
                                        "message_id": n, "document": {"file_id": "f1", "file_name": name, "file_size": size}}}


def send(env, text, **kw):
    run(env.bot.handle_update(m(text, **kw)))


def click(env, label):
    """Toca no botão cujo texto contém `label` (procura nas mensagens mais recentes)."""
    for msg in reversed(env.api.sent):
        for row in msg["buttons"] or []:
            for b in row:
                if label in b["text"] and "callback_data" in b:
                    run(env.bot.handle_update(cb(b["callback_data"])))
                    return True
    raise AssertionError(f"botão {label!r} não encontrado")


def sends(env):
    return [c for c in env.be.calls if c[0] == "send"]


def prompt_parts(sizes):
    """Texto sintético com acentos, emoji, JSON, código e indentação, cortado em partes dos tamanhos dados."""
    base = ("## Título — instruções 🚀\n- item com acentuação: ção, ã, é\n```python\ndef f(x):\n    return {\"a\": [1, 2]}\n```\n"
            "{\n  \"k\": \"v\"\n}\n")
    out, n = [], 0
    for s in sizes:
        chunk = (base * (s // len(base) + 1))[:s]
        out.append(f"[{n}]" + chunk[3 + len(str(n)):])
        n += 1
    return out


def compose(env, parts, tab="lowtax"):
    send(env, "/longo")
    click(env, tab)
    for p in parts:
        send(env, p)


# ── fluxo básico ──────────────────────────────────────────────────────────────────────────
def test_mensagem_curta_fora_do_modo_segue_o_fluxo_normal(env):
    env.model.reply = ("help", {})
    send(env, "quais abas estão rodando?")
    assert env.model.seen and env.bot.lp.active() is None and sends(env) == []


def test_tres_partes_viram_um_unico_prompt_na_ordem(env):
    parts = prompt_parts([3937, 4000, 1285])
    compose(env, parts)
    assert sends(env) == []                                   # nada executou durante a composição
    assert "3 parte(s)" in env.api.sent[-1]["text"] and lp.fmt_n(sum(map(len, parts)) + 2) in env.api.sent[-1]["text"]
    click(env, "Executar prompt")
    assert sends(env) == [("send", "k1", "\n".join(parts))]    # UMA chamada, texto inteiro, ordem preservada
    assert env.bot.lp.active() is None


def test_caso_real_a_primeira_parte_grande_e_segurada_sem_escolher_aba(env):
    parts = prompt_parts([3937, 4000, 1285])
    for p in parts:
        send(env, p)                                           # sem /longo: detecção de texto dividido
    assert sends(env) == [] and env.model.seen == []           # nem executou, nem foi para o modelo
    assert "NÃO executei" in env.api.sent[0]["text"]
    d = env.bot.lp.active()
    assert d["parts"] == parts and d["target"] is None
    click(env, "Escolher aba")
    click(env, "mfa - p10")
    click(env, "Executar prompt")
    assert sends(env) == [("send", "k2", "\n".join(parts))]


def test_enviar_normal_so_a_mensagem_segurada(env):
    env.model.reply = ("help", {})
    big = "x" * 3600
    send(env, big)
    assert env.model.seen == []
    click(env, "Enviar normal")
    assert env.model.seen and env.bot.lp.active() is None


@pytest.mark.parametrize("total", [10_000, 20_000, 50_000])
def test_prompts_grandes_chegam_inteiros(env, total):
    sizes = [4000] * (total // 4000) + ([total % 4000] if total % 4000 else [])
    parts = prompt_parts(sizes)
    compose(env, parts)
    click(env, "Executar prompt")
    (_, _, full), = sends(env)
    assert full == "\n".join(parts) and len(full) == sum(map(len, parts)) + len(parts) - 1
    assert full.startswith("[0]") and full.endswith(parts[-1])


def test_limite_recusa_a_parte_sem_truncar(env, monkeypatch):
    monkeypatch.setattr(lp, "MAX_PROMPT_CHARS", 5000)
    compose(env, ["a" * 3000, "b" * 3000])
    d = env.bot.lp.active()
    assert d["parts"] == ["a" * 3000]
    assert "NÃO foi adicionada" in env.api.sent[-1]["text"]


# ── arquivos ──────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("name", ["prompt.md", "PROMPT.TXT"])
def test_arquivo_md_txt_executa_como_um_prompt_preservando_o_conteudo(env, name):
    content = "# P0\n\n```json\n{\n  \"a\": \"ção 🚀\"\n}\n```\n    indentado\n"
    env.api.audio = (("﻿" + content).encode("utf-8"), "x")      # BOM é aceito
    send_u = doc(name)
    run(env.bot.handle_update(send_u))
    assert "lido em UTF-8" in env.api.sent[-1]["text"] and "COMO PROMPT" in env.api.sent[-1]["text"]
    assert sends(env) == []
    click(env, "Escolher aba")
    click(env, "lowtax")
    click(env, "Executar como prompt")
    assert sends(env) == [("send", "k1", content)]


@pytest.mark.parametrize("name,data,frag", [
    ("a.pdf", b"x", "só entendo"), ("a.md", b"\xff\xfe\x00bad", "binário"), ("a.txt", b"\xe9\xe8", "UTF-8"),
    ("a.md", b"   \n", "vazio"), ("a.md", "BIG", "grande demais"),
], ids=["pdf", "binario", "nao-utf8", "vazio", "grande"])
def test_arquivo_invalido_e_recusado(env, name, data, frag):
    if data == "BIG":
        data = b"x" * (lp.FILE_MAX_BYTES + 1)
    env.api.audio = (data, "x")
    run(env.bot.handle_update(doc(name, size=len(data))))
    assert frag.lower() in env.api.sent[-1]["text"].lower() and env.bot.lp.active() is None and sends(env) == []


# ── preservação ───────────────────────────────────────────────────────────────────────────
def test_entidades_do_telegram_voltam_a_ser_markdown_com_emoji_antes():
    text = "🚀 veja:\ncódigo aqui\ne `x`"
    # utf-16: o emoji ocupa 2 unidades
    ents = [{"type": "pre", "offset": 9, "length": 11, "language": "python"}, {"type": "code", "offset": 24, "length": 1},
            {"type": "bold", "offset": 3, "length": 4}]
    out = lp.apply_entities(text, ents)
    assert "```python\ncódigo aqui\n```\n" in out and "**veja**" in out
    assert lp.apply_entities("sem entidades", None) == "sem entidades"


# ── cancelar, limpar, trocar aba, expirar ─────────────────────────────────────────────────
def test_cancelar_e_limpar(env):
    compose(env, ["parte um", "parte dois"])
    click(env, "Limpar")
    d = env.bot.lp.active()
    assert d["parts"] == [] and d["target"]["id"] == "k1"
    send(env, "novo")
    click(env, "Cancelar")
    assert env.bot.lp.active() is None and sends(env) == []
    send(env, "/cancelar")
    assert "Não há" in env.api.sent[-1]["text"]


def test_trocar_aba_durante_a_composicao_mantem_o_conteudo(env):
    compose(env, ["parte um", "parte dois"])
    click(env, "Trocar aba")
    click(env, "mfa - p10")
    assert env.bot.lp.active()["parts"] == ["parte um", "parte dois"]
    click(env, "Executar prompt")
    assert sends(env) == [("send", "k2", "parte um\nparte dois")]


def test_rascunho_abandonado_expira(env):
    compose(env, ["parte"])
    env.clock["t"] += lp.COMPOSE_TTL + 1
    assert env.bot.lp.active() is None
    send(env, "/abas")


def test_aba_de_destino_fechada_nao_executa_nem_perde_o_texto(env):
    compose(env, ["parte"])
    env.be.tab_list = [t for t in env.be.tab_list if t["key"] != "k1"]
    click(env, "Executar prompt")
    assert sends(env) == [] and env.bot.lp.active()["parts"] == ["parte"]


# ── deduplicação e proteção contra cliques repetidos ─────────────────────────────────────────
def test_update_duplicado_nao_duplica_a_parte(env):
    compose(env, [])
    u = m("so uma vez")
    run(env.bot.handle_update(u))
    run(env.bot.handle_update(u))
    assert env.bot.lp.active()["parts"] == ["so uma vez"]


def test_cliques_simultaneos_em_executar_enviam_uma_vez(env):
    compose(env, ["parte"])
    tok = next(b["callback_data"] for r in env.api.sent[-1]["buttons"] for b in r if "Executar" in b["text"])

    async def both():
        await asyncio.gather(env.bot.handle_update(cb(tok)), env.bot.handle_update(cb(tok)),
                             env.bot.handle_update(cb(tok)))
    run(both())
    assert len(sends(env)) == 1


def test_resultado_desconhecido_nunca_e_repetido(env):
    compose(env, ["parte"])
    env.be.send_error = ConnectionError("timeout")
    click(env, "Executar prompt")
    assert "Não sei se o prompt chegou" in env.api.sent[-1]["text"]
    env.be.send_error = None
    send(env, "/longo")                                        # sem rascunho: só o seletor de aba
    assert sends(env) == [] and env.bot.lp.cs.runs and list(env.bot.lp.cs.runs.values())[-1]["status"] == "unknown"


def test_recusa_conhecida_mantem_o_rascunho_para_tentar_de_novo(env):
    compose(env, ["parte"])
    env.be.send_error = RuntimeError("a aba não está mais aberta")
    click(env, "Executar prompt")
    assert env.bot.lp.active()["parts"] == ["parte"] and "Não foi enviado" in env.api.sent[-1]["text"]


# ── reinício e isolamento ───────────────────────────────────────────────────────────────────
def test_reinicio_recupera_rascunho_sem_executar_e_botoes_velhos_morrem(env):
    compose(env, ["parte um"])
    old_tok = next(b["callback_data"] for r in env.api.sent[-1]["buttons"] for b in r if "Executar" in b["text"])
    store2 = tg.TgStore(str(env.dir), now=lambda: env.clock["t"])
    store2.d.update(chat_id=ME)
    bot2 = tg.TelegramBot(store2, env.api, env.be, env.model, now=lambda: env.clock["t"], localtime=time.gmtime)
    d = bot2.lp.active()
    assert d["parts"] == ["parte um"] and d["recovered"] is True
    run(bot2.handle_update(cb(old_tok)))                       # botão de antes do reinício
    assert sends(env) == [] and "expirou" in env.api.sent[-1]["text"]
    run(bot2.handle_update(m("/longo")))
    assert "recuperado" in env.api.sent[-1]["text"] and sends(env) == []


def test_execucao_em_andamento_vira_desconhecida_apos_reinicio(env):
    compose(env, ["parte"])
    click(env, "Executar prompt")
    cs = lp.ComposeStore(str(env.dir), now=lambda: env.clock["t"])
    (r,) = cs.runs.values()
    assert r["status"] == "unknown" and r["terminal_sent"] is True


def test_outro_chat_nao_compoe_nem_executa(env):
    compose(env, ["parte"])
    run(env.bot.handle_update(m("intruso " * 600, chat=OTHER)))
    assert env.bot.lp.active()["parts"] == ["parte"] and sends(env) == []


# ── notificações e respostas ──────────────────────────────────────────────────────────────────
def _turn(env, key, answers, extra=None, finish=True):
    run(env.bot.on_event({"type": "busy", "busy": True, "key": key}))
    for a in answers:
        env.be.tr[key].append({"type": "assistant", "text": a})
    for x in extra or []:
        env.be.tr[key].append(x)
    if finish:
        run(env.bot.on_event({"type": "busy", "busy": False, "key": key}))


def test_um_unico_aviso_terminal_com_a_resposta_da_execucao_certa(env):
    compose(env, prompt_parts([3937, 4000]))
    click(env, "Executar prompt")
    n_before = len(env.api.sent)
    final = "# Relatório final\n" + "linha longa\n" * 600
    _turn(env, "k1", ["Vou começar a imersão pela estrutura.", final])
    notices = env.api.sent[n_before:]
    assert len(notices) == 1 and "concluído" in notices[0]["text"] and "execução r" in notices[0]["text"]
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))      # evento repetido
    assert len(env.api.sent) == n_before + 1
    labels = [b["text"] for r in notices[0]["buttons"] for b in r]
    assert {"Ver resposta", "⬇ .md", "⬇ .txt", "🔗 Abrir no Órbita"} <= set(labels)
    click(env, "Ver resposta")                                   # é a resposta FINAL, não a intermediária
    shown = "".join(s["text"] for s in env.api.sent[n_before + 1:])
    assert "Relatório final" in shown and "Vou começar" not in shown
    assert shown.count("linha longa") == 600                      # inteira, em várias mensagens
    click(env, ".md")
    assert env.api.docs[-1]["name"].endswith(".md") and b"Vou come" in env.api.docs[-1]["data"]
    click(env, ".txt")
    assert env.api.docs[-1]["name"].endswith(".txt")


def test_turno_interrompido_nao_se_passa_por_concluido(env):
    compose(env, ["parte"])
    click(env, "Executar prompt")
    n = len(env.api.sent)
    _turn(env, "k1", ["Vou começar a imersão."], extra=[{"type": "sys", "text": "⏹ Interrompido."}])
    assert "interrompido" in env.api.sent[n]["text"] and "concluído" not in env.api.sent[n]["text"]


def test_aviso_so_depois_do_fim_do_turno_e_estado_em_execucao(env):
    compose(env, ["parte"], tab="mfa - p10")
    click(env, "Executar prompt")
    assert "em execução" in env.api.sent[-1]["text"]
    n = len(env.api.sent)
    _turn(env, "k2", ["Vou começar."], finish=False)             # mensagem intermediária
    assert len(env.api.sent) == n                                 # nada de "terminou" antes do fim


def test_aba_ocupada_mostra_na_fila(env):
    compose(env, ["parte"], tab="lowtax")                         # k1 está "working" no FakeBackend
    click(env, "Executar prompt")
    assert "na fila" in env.api.sent[-1]["text"]


def test_sem_execucao_rastreada_nao_repete_aviso_igual(env):
    _turn(env, "k1", ["Pronto."])
    n = len(env.api.sent)
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k1"}))
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))   # nada novo na transcrição
    assert len(env.api.sent) == n


def test_execucoes_simultaneas_em_abas_distintas_avisam_cada_uma(env):
    compose(env, ["um"], tab="lowtax")
    click(env, "Executar prompt")
    compose(env, ["dois"], tab="mfa - p10")
    click(env, "Executar prompt")
    n = len(env.api.sent)
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k1"}))
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k2"}))
    env.be.tr["k1"].append({"type": "assistant", "text": "resposta k1"})
    env.be.tr["k2"].append({"type": "assistant", "text": "resposta k2"})
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k2"}))
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))
    msgs = env.api.sent[n:]
    assert len(msgs) == 2 and "resposta k2" in msgs[0]["text"] and "resposta k1" in msgs[1]["text"]


def test_nova_aba_cria_uma_vez_e_envia_uma_vez(env):
    send(env, "/longo")
    click(env, "Nova aba em lowtax")
    send(env, "conteúdo")
    click(env, "Executar prompt")
    assert [c[0] for c in env.be.calls] == ["create", "send"] and env.be.calls[1][1] == "knew"
