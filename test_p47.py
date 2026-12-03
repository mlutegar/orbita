# -*- coding: utf-8 -*-
"""P47 - memória persistente do bot do Telegram (histórico, resumo contínuo e memória de longo prazo).

Rodar:  python -m pytest test_p47.py -q
Tudo simulado (gateway, Telegram, backend). Um "reinício do Órbita" é um Setup novo sobre o mesmo data dir.
"""
import asyncio
import json
import logging
import os
import re

import pytest

from cw import orbita_gateway as og
from cw import telegram_agent as ag
from cw import telegram_bot as tg
from cw import telegram_memory as tm
from test_p42 import ME, FakeApi, cb, msg, run   # noqa: F401
from test_p46 import J, MockModel, Setup, tmp_path   # noqa: F401

CID = str(ME)
NL = chr(10)


def boot(tmp, llm=None, clock=None):
    """Sobe o bot/agente sobre o data dir `tmp` (de novo = reinício do servidor)."""
    s = Setup(llm or MockModel(), tmp)
    if clock is not None:
        s.clock["t"] = clock
    return s


def press(s, label, nth=-1):
    """Toca no botão `label` da última mensagem do bot que o tem."""
    for m in reversed(s.api.sent):
        for row in m.get("buttons") or []:
            for b in row:
                if b["text"] == label:
                    n = len(s.api.sent)
                    run(s.bot.handle_update(cb(b["callback_data"])))
                    return "\n".join(x["text"] for x in s.api.sent[n:])
    raise AssertionError(f"sem botão {label}")


# ═════════════════════════ 1. o que NUNCA é guardado ═════════════════════════════════════
@pytest.mark.parametrize("text,reason", [
    ("minha senha do banco é 1234", "segredo"),
    ("o token do bot é 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw", "segredo"),
    ("a chave de api é sk-abcdef1234567890abcdef", "segredo"),
    ("use o password hunter2", "segredo"),
    ("guarda o segredo: abcdef0123456789abcdef0123456789abcd", "segredo"),
    ("tenho diabetes e tomo remédio", "sensivel"),
    ("meu saldo no banco é 1000", "sensivel"),
    ("meu cpf é 123.456.789-09", "sensivel"),
    ("meu cartão é 4111 1111 1111 1111", "sensivel"),
    ("o arquivo diz que a meta é 10", "arquivo"),
    ("```\nprint(1)\n```", "arquivo"),
    ("linha 1\nlinha 2\nlinha 3", "arquivo"),
    ("o claude respondeu que o bug é no login", "claude"),
    ("x" * 301, "grande"),
    ("   ", "vazio"),
])
def test_recusa_o_que_nao_pode_ser_guardado(text, reason):
    assert tm.sensitive_reason(text) == reason


@pytest.mark.parametrize("text", [
    "maia é a PLATAFORMA-MAIA", "o 126 é a aba PLATAFORMA-MAIA - 126", "sempre crie abas novas com Opus",
    "não me avise de tarefas em segundo plano", "estou trabalhando no P46 do Órbita", "o banco de dados do Órbita é SQLite",
    "prefiro respostas curtas",
])
def test_aceita_apelidos_preferencias_e_contexto(text):
    assert tm.sensitive_reason(text) is None


def test_historico_nunca_guarda_token_no_disco(tmp_path):
    s = boot(tmp_path)
    s.say("fecha o blog 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw por favor")
    raw = open(os.path.join(tmp_path, "orbita_telegram_memory.json"), encoding="utf-8").read()
    assert "AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw" not in raw and "[segredo removido]" in raw


# ═════════════════════════ 2. memória explícita ═══════════════════════════════════════════
def test_lembra_que_salva_responde_anotado_e_sobrevive_ao_reinicio(tmp_path):
    s = boot(tmp_path)
    assert s.say("lembra que maia é a PLATAFORMA-MAIA") == "Anotado: maia é a PLATAFORMA-MAIA"
    assert s.llm.calls == []                                   # o código resolve; o modelo nem foi chamado
    s2 = boot(tmp_path)                                         # reinício
    facts = s2.agent.mem.list_facts(CID)
    assert [f["text"] for f in facts] == ["maia é a PLATAFORMA-MAIA"]
    assert facts[0]["source"] == "explicita" and facts[0]["created"] > 0
    assert (facts[0]["alias"], facts[0]["target"]) == ("maia", "PLATAFORMA-MAIA")


@pytest.mark.parametrize("phrase,fact", [
    ("anota que prefiro respostas curtas", "prefiro respostas curtas"),
    ("Lembre que estou trabalhando no P46", "estou trabalhando no P46"),
    ("a partir de agora, sempre crie abas novas com Opus", "sempre crie abas novas com Opus"),
    ("guarda aí que o blog é o projeto blog", "o blog é o projeto blog"),
    ("anota: não me avise de tarefas em segundo plano", "não me avise de tarefas em segundo plano"),
])
def test_formas_de_pedir_para_lembrar(tmp_path, phrase, fact):
    s = boot(tmp_path)
    assert s.say(phrase) == "Anotado: " + fact


def test_pergunta_nao_vira_memoria_e_repetido_nao_duplica(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que dia é hoje?")
    assert s.agent.mem.list_facts(CID) == []
    s.say("lembra que prefiro respostas curtas")
    assert s.say("lembra que prefiro respostas curtas.") == "Já estava anotado: prefiro respostas curtas"
    assert len(s.agent.mem.list_facts(CID)) == 1


def test_recusa_token_e_senha_explica_e_nao_guarda_nem_no_historico(tmp_path):
    s = boot(tmp_path)
    r = s.say("lembra que a senha do servidor é Hunter2-secreta")
    assert "Não guardo tokens, senhas nem chaves" in r and "Anotado" not in r
    r = s.say("anota que o token é 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw")
    assert "Não guardo tokens" in r
    r = s.say("lembra que tenho diabetes")
    assert "dados sensíveis" in r
    assert s.agent.mem.list_facts(CID) == []
    raw = open(os.path.join(tmp_path, "orbita_telegram_memory.json"), encoding="utf-8").read()
    for leak in ("Hunter2", "AAHdqTc", "diabetes"):
        assert leak not in raw
    assert s.llm.calls == []                                   # nada disso foi para o modelo


def test_nao_guarda_conteudo_de_arquivo_nem_resposta_do_claude(tmp_path):
    s = boot(tmp_path)
    assert "conteúdo de arquivos" in s.say("lembra que o arquivo diz que a meta é 10 mil")
    assert "respostas do Claude" in s.say("anota que o claude respondeu que o bug é no login")
    assert s.agent.mem.list_facts(CID) == []


# ═════════════════════════ 3. apelidos na resolução de nomes ═══════════════════════════════
def test_apelido_lembrado_resolve_depois_do_reinicio(tmp_path):
    m = MockModel()
    m.script = [J([("fechar_aba", {"aba": "zeta 126"})])]
    s = boot(tmp_path, m)
    assert "não achei a aba" in s.say("fecha a zeta 126").lower()            # sem o apelido, não há como saber
    s.say("lembra que zeta é a PLATAFORMA-MAIA")
    m2 = MockModel()
    m2.script = [J([("fechar_aba", {"aba": "zeta 126"})])]
    s2 = boot(tmp_path, m2)                                                 # reinício
    s2.say("fecha a zeta 126")
    assert s2.be.closed == ["PLATAFORMA-MAIA - 126"]
    assert s2.agent.mem.list_facts(CID)[0]["uses"] == 1                     # o uso foi contado


def test_lembra_que_maia_e_a_plataforma_maia_reinicia_e_fecha_a_maia_126(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    s2 = boot(tmp_path)
    s2.say("fecha a maia 126")
    assert s2.be.closed == ["PLATAFORMA-MAIA - 126"]
    # o modelo recebeu a memória no system prompt
    assert "maia é a PLATAFORMA-MAIA" in s2.llm.last_system


def test_apelido_de_aba_o_126(tmp_path):
    m = MockModel()
    m.script = [J([("fechar_aba", {"aba": "o 126"})])]
    s = boot(tmp_path, m)
    s.say("lembra que o 126 é a aba PLATAFORMA-MAIA - 126")
    s.say("fecha o 126")
    assert s.be.closed == ["PLATAFORMA-MAIA - 126"]


def test_apelido_de_projeto_em_lote(tmp_path):
    m = MockModel()
    m.script = [J([("fechar_abas", {"projeto": "pm"})], pc=True)]
    s = boot(tmp_path, m)
    s.say("lembra que pm é PLATAFORMA-MAIA")
    r = s.say("fecha tudo do pm")
    assert "5 abas" in r and s.be.closed == []
    s.say("sim")
    assert len(s.be.closed) == 5


# ═════════════════════════ 4. comandos ═══════════════════════════════════════════════════════
def test_o_que_voce_lembra_e_memoria_listam_numerado(tmp_path):
    s = boot(tmp_path)
    assert "nada na memória" in s.say("o que você lembra?")
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    s.say("anota que prefiro respostas curtas")
    for ask in ("o que você lembra?", "/memoria"):
        r = s.say(ask)
        assert "1. maia é a PLATAFORMA-MAIA (" in r and "2. prefiro respostas curtas (" in r and "/esquecer <número>" in r
    assert s.llm.calls == []


def test_esquece_que_pede_confirmacao_e_apaga(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    s.say("anota que prefiro respostas curtas")
    r = s.say("esquece que prefiro respostas curtas")
    assert "Apagar da memória" in r and "prefiro respostas curtas" in r
    assert len(s.agent.mem.list_facts(CID)) == 2                  # ainda não apagou
    assert [b["text"] for b in s.api.sent[-1]["buttons"][0]] == ["Sim", "Não"]
    assert s.say("sim") == "Esqueci: prefiro respostas curtas"
    assert [f["text"] for f in s.agent.mem.list_facts(CID)] == ["maia é a PLATAFORMA-MAIA"]


def test_esquecer_n_com_botao_e_cancelando(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    s.say("anota que prefiro respostas curtas")
    s.say("/esquecer 1")
    assert "maia é a PLATAFORMA-MAIA" in s.api.sent[-1]["text"]
    assert press(s, "Não") == "Ok, mantive na memória."          # nada é apagado
    assert len(s.agent.mem.list_facts(CID)) == 2
    s.say("/esquecer 1")
    press(s, "Sim")
    assert [f["text"] for f in s.agent.mem.list_facts(CID)] == ["prefiro respostas curtas"]
    assert "Não existe o item 9" in s.say("/esquecer 9")
    assert "Uso: /esquecer" in s.say("/esquecer")


def test_esquecer_que_sem_correspondencia_e_ambiguo(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que o blog fica no servidor A")
    s.say("lembra que o blog usa Astro")
    assert "Não achei" in s.say("esquece que a lua é de queijo")
    r = s.say("esquece que o blog")
    assert "mais de um item" in r and "1. " in r and "2. " in r and len(s.agent.mem.list_facts(CID)) == 2


def test_esquecer_tudo_confirma_duas_vezes(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    s.say("quais abas estão abertas?")
    r = s.say("/esquecer_tudo")
    assert "Tem certeza" in r
    r = s.say("sim")
    assert "Última confirmação" in r and len(s.agent.mem.list_facts(CID)) == 1
    assert "apagar de verdade" in s.say("sim")                    # "sim" de novo não basta
    assert len(s.agent.mem.list_facts(CID)) == 1
    assert "Apaguei toda a memória" in s.say("apagar tudo")
    assert s.agent.mem.list_facts(CID) == [] and s.agent.mem.history_count(CID) == 0
    assert s.agent.mem.summary(CID) == "" and len(s.agent.hist) == 0
    assert "nada na memória" in s.say("o que você lembra?")


def test_esquecer_tudo_pelos_botoes_e_cancelando(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    s.say("/esquecer_tudo")
    press(s, "Sim")
    press(s, "Cancelar")
    assert len(s.agent.mem.list_facts(CID)) == 1
    s.say("/esquecer_tudo")
    press(s, "Sim")
    press(s, "Apagar tudo")
    assert s.agent.mem.list_facts(CID) == []
    s.say("lembra que x1 é y1")
    s.say("/esquecer_tudo")
    assert "Cancelado" in s.say("não") and len(s.agent.mem.list_facts(CID)) == 1


def test_resumo_mostra_o_resumo_atual(tmp_path):
    s = boot(tmp_path)
    assert "Ainda não há resumo" in s.say("/resumo")
    for i in range(14):
        s.say(f"conversa {i}")
    r = s.say("/resumo")
    assert r.startswith("Resumo da conversa") and "conversa 0" in r


def test_outra_mensagem_descarta_a_pergunta_de_memoria(tmp_path):
    s = boot(tmp_path)
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    s.say("esquece que maia é a PLATAFORMA-MAIA")
    s.say("fecha a maia 126")                                     # outra coisa: a pergunta some
    assert s.agent.mem_pending is None and len(s.agent.mem.list_facts(CID)) == 1
    assert s.say("sim") != "Esqueci: maia é a PLATAFORMA-MAIA"
    assert len(s.agent.mem.list_facts(CID)) == 1


# ═════════════════════════ 5. sugestões (sempre com confirmação) ═══════════════════════════════
def test_apelido_repetido_vira_pergunta_e_so_salva_com_sim(tmp_path):
    s = boot(tmp_path)
    for _ in range(3):
        s.say("o que a maia 128 esta fazendo")
    ask = s.api.sent[-1]
    assert ask["text"].startswith("Quer que eu lembre que") and "maia 128" in ask["text"]
    assert [b["text"] for b in ask["buttons"][0]] == ["Sim", "Não"]
    assert s.agent.mem.list_facts(CID) == []                       # nunca salva sozinho
    press(s, "Sim")
    facts = s.agent.mem.list_facts(CID)
    assert len(facts) == 1 and facts[0]["source"] == "confirmada" and facts[0]["text"].startswith("maia 128 é ")
    assert "Anotado:" in s.api.sent[-1]["text"]


def test_sugestao_recusada_nao_volta(tmp_path):
    s = boot(tmp_path)
    for _ in range(3):
        s.say("o que a maia 128 esta fazendo")
    press(s, "Não")
    assert s.agent.mem.list_facts(CID) == []
    s.clock["t"] += 3600
    n = len(s.api.sent)
    for _ in range(5):
        s.say("o que a maia 128 esta fazendo")
    assert not any(m["text"].startswith("Quer que eu lembre") for m in s.api.sent[n:])


def test_sugestao_por_sim_digitado_e_por_resposta_do_modelo(tmp_path):
    m = MockModel()
    m.script = [json.dumps({"acoes": [], "resposta": "Feito.", "precisa_confirmar": False,
                            "sugerir_memoria": "sempre abre abas novas com Opus"})]
    s = boot(tmp_path, m)
    s.say("cria uma aba")
    assert s.api.sent[-1]["text"] == "Quer que eu lembre que sempre abre abas novas com Opus?"
    assert s.agent.mem.list_facts(CID) == []
    assert s.say("sim") == "Anotado: sempre abre abas novas com Opus"


def test_sugestao_do_modelo_sensivel_e_ignorada(tmp_path):
    m = MockModel()
    m.script = [json.dumps({"acoes": [], "resposta": "ok", "precisa_confirmar": False,
                            "sugerir_memoria": "a senha do usuário é abc123"})]
    s = boot(tmp_path, m)
    s.say("oi")
    assert not any("Quer que eu lembre" in x["text"] for x in s.api.sent) and s.agent.mem_pending is None


# ═════════════════════════ 6. histórico, resumo e reinício ═════════════════════════════════════
def test_reiniciar_o_servidor_no_meio_da_conversa_o_bot_continua_sabendo(tmp_path):
    s = boot(tmp_path)
    r = s.say("pode fechar todas")
    assert "8 abas" in r
    s2 = boot(tmp_path)                                         # reinício: pendência (RAM) perdida, conversa não
    assert s2.agent.pending is None
    s2.say("todas da maia")                                     # o modelo só entende pelo histórico
    assert s2.agent.pending is not None
    assert s2.llm.calls[-1][0][0] == ("user", "pode fechar todas")
    s2.say("sim")
    assert len(s2.be.closed) == 5


def test_trocas_sao_todas_salvas_e_o_prompt_leva_as_ultimas_12(tmp_path):
    s = boot(tmp_path)
    for i in range(20):
        s.say(f"conversa {i}")
    assert s.agent.mem.history_count(CID) == 20
    s2 = boot(tmp_path)
    s2.say("oi de novo")
    hist = s2.llm.calls[-1][0]
    assert len(hist) == 24 and hist[0] == ("user", "conversa 8") and hist[-2] == ("user", "conversa 19")


def test_resumo_continuo_gerado_pela_ia_atualizado_aos_poucos_e_persistido(tmp_path):
    s = boot(tmp_path)
    for i in range(13):
        s.say(f"conversa {i}")
    assert len(s.llm.summaries) == 1                             # 13 trocas: só a mais antiga virou resumo
    assert "conversa 0" in s.agent.mem.summary(CID)
    for i in range(13, 16):
        s.say(f"conversa {i}")
    assert len(s.llm.summaries) == 4                             # uma atualização por troca que saiu das 12
    assert "RESUMO ATUAL:\nResumo da conversa: conversa 0" in s.llm.summaries[1]     # incremental, não do zero
    summary = s.agent.mem.summary(CID)
    assert len(summary) <= tm.SUMMARY_MAX and "conversa 3" in summary
    s2 = boot(tmp_path)                                          # sobrevive ao reinício
    assert s2.agent.mem.summary(CID) == summary
    s2.say("e agora?")
    assert "RESUMO DA CONVERSA ANTERIOR" in s2.llm.calls[-1][1] and "conversa 3" in s2.llm.calls[-1][1]


def test_resumo_nunca_passa_de_1500_caracteres(tmp_path):
    class Verbose(MockModel):
        async def chat(self, history, new_message, system):
            if system.startswith("Você mantém o resumo"):
                return "palavra " * 600
            return await super().chat(history, new_message, system)
    s = boot(tmp_path, Verbose())
    for i in range(16):
        s.say(f"conversa {i}")
    assert 0 < len(s.agent.mem.summary(CID)) <= 1500


def test_se_a_ia_falha_o_resumo_simples_nao_perde_as_trocas(tmp_path):
    class Broken(MockModel):
        async def chat(self, history, new_message, system):
            if system.startswith("Você mantém o resumo"):
                raise tg.InterpreterError("fora do ar")
            return await super().chat(history, new_message, system)
    s = boot(tmp_path, Broken())
    for i in range(14):
        s.say(f"pedido numero {i}")
    summary = s.agent.mem.summary(CID)
    assert "pedido numero 0" in summary and "pedido numero 1" in summary and len(summary) <= 1500
    assert s.agent.mem.unfolded_old(CID) == []


def test_resumo_pela_ia_que_devolve_json_e_rejeitado(tmp_path):
    class Wrong(MockModel):
        async def chat(self, history, new_message, system):
            if system.startswith("Você mantém o resumo"):
                return '{"acoes": [], "resposta": "x"}'
            return await super().chat(history, new_message, system)
    s = boot(tmp_path, Wrong())
    for i in range(13):
        s.say(f"pedido numero {i}")
    assert "acoes" not in s.agent.mem.summary(CID) and "pedido numero 0" in s.agent.mem.summary(CID)


def test_trocas_ainda_fora_do_resumo_nao_somem_do_prompt(tmp_path):
    s = boot(tmp_path)
    for i in range(14):
        s.say(f"conversa {i}")
    s.agent.mem.apply_fold(CID, [], "")                              # simula resumo atrasado
    cid = CID
    for e in s.agent.mem._chat(cid)["history"]:
        e["folded"] = False
    s.agent.mem.set_summary(cid, "")
    s.say("e agora?")
    assert "TROCAS RECENTES AINDA FORA DO RESUMO" in s.llm.calls[-1][1] or "RESUMO DA CONVERSA" in s.llm.calls[-1][1]


def test_guardar_historico_desligado_nao_grava_nada(tmp_path):
    s = boot(tmp_path)
    s.agent.mem.set_settings(keep_history=False)
    for i in range(15):
        s.say(f"conversa {i}")
    s.say("lembra que maia é a PLATAFORMA-MAIA")                      # memória de longo prazo continua funcionando
    assert s.agent.mem.history_count(CID) == 0 and s.agent.mem.summary(CID) == ""
    assert len(s.agent.mem.list_facts(CID)) == 1 and s.llm.summaries == []


def test_retencao_apaga_trocas_velhas_e_elas_viram_resumo(tmp_path):
    s = boot(tmp_path)
    for i in range(5):
        s.say(f"assunto antigo {i}")
    s.clock["t"] += 31 * 86400                                         # passaram 31 dias (retenção 30)
    s.say("assunto novo")
    mem = s.agent.mem
    assert mem.history_count(CID) == 1                                  # só a troca nova ficou no histórico
    assert "assunto antigo 0" in mem.summary(CID) and "assunto antigo 4" in mem.summary(CID)


def test_retencao_configuravel(tmp_path):
    s = boot(tmp_path)
    s.agent.mem.set_settings(retention_days=2)
    s.say("assunto antigo")
    s.clock["t"] += 3 * 86400
    s.say("assunto novo")
    assert s.agent.mem.history_count(CID) == 1 and "assunto antigo" in s.agent.mem.summary(CID)


def test_arquivo_corrompido_nao_derruba_e_guarda_copia(tmp_path):
    (tmp_path / "orbita_telegram_memory.json").write_text("{isso nao é json", encoding="utf-8")
    s = boot(tmp_path)
    assert s.say("anota que x1 é y1") == "Anotado: x1 é y1"
    assert (tmp_path / "orbita_telegram_memory.json.corrupt").exists()


# ═════════════════════════ 7. orçamento do prompt (< 19.000) ═════════════════════════════════════
def _fill(s, facts=60, summary=1500, exch=12, size=700):
    mem = s.agent.mem
    for i in range(facts):
        mem.add_fact(CID, f"fato numero {i} sobre o projeto e as abas do usuario " + "x" * 30 + f" {i}", "manual")
    for i in range(exch):
        mem.add_exchange(CID, f"pedido {i} " + "u" * size, f"resposta {i} " + "b" * size)
    mem.set_summary(CID, "Resumo: " + "r" * (summary - 9))


@pytest.mark.parametrize("size", [0, 150, 300, 450, 600, 800, 1000, 1400])
def test_orcamento_nunca_passa_de_19000_e_corta_memoria_antes_do_resumo(tmp_path, size):
    s = boot(tmp_path)
    _fill(s, size=size)
    sizes = []
    orig = s.llm.chat

    async def spy(history, new_message, system):
        if not system.startswith("Você mantém o resumo"):
            sizes.append((len(system) + len(og.format_chat(history, new_message, limit=10 ** 9)), system, new_message, history))
        return await orig(history, new_message, system)
    s.llm.chat = spy
    s.say("quais abas estão abertas?")
    assert sizes
    for total, system, message, history in sizes:
        assert total < 19000, total
        for t in s.be.tab_list:                                        # o estado das abas nunca é cortado
            assert f"- {t['name']} | projeto" in message
        assert len(history) == 24 and history[-2][1].startswith("pedido 11")   # nem as trocas recentes (só encurtadas)
        has_mem = "MEMÓRIA DE LONGO PRAZO (apelidos" in system
        has_sum = "RESUMO DA CONVERSA ANTERIOR" in message
        assert not (has_mem and not has_sum)                           # o resumo só cai depois que a memória caiu
        if has_mem:
            assert len(system.split(NL * 2 + "MEMÓRIA DE LONGO PRAZO (apelidos", 1)[1]) <= tm.MEMORY_PROMPT_MAX
        if size <= 150:                                                # trocas pequenas: memória e resumo cabem inteiros
            assert has_mem and has_sum


def test_memoria_acima_de_3000_tira_as_mais_antigas_e_menos_usadas_sem_apagar(tmp_path):
    s = boot(tmp_path)
    mem = s.agent.mem
    for i in range(80):
        mem.add_fact(CID, f"fato {i:02d} " + "y" * 60, "manual")
        s.clock["t"] += 1
    f0 = mem.list_facts(CID)[0]
    mem.touch_fact(CID, f0["id"])                                      # o mais antigo foi usado: ganha prioridade
    block, shown, total = mem.prompt_block(CID)
    assert total == 80 and shown < 80 and len(block) <= tm.MEMORY_PROMPT_MAX
    assert "fato 00 " in block and "fato 79 " in block and "fato 01 " not in block
    assert len(mem.list_facts(CID)) == 80                              # nada foi apagado
    assert "não cabem no prompt" in s.say("/memoria")


# ═════════════════════════ 8. logs e auditoria sem conteúdo ═════════════════════════════════════
def test_memoria_nunca_aparece_em_logs_nem_na_auditoria(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    logging.getLogger().setLevel(logging.DEBUG)
    s = boot(tmp_path)
    marks = ["ZEBRA-ALFA-111", "ZEBRA-BETA-222", "ZEBRA-GAMA-333"]
    s.say(f"lembra que apelido {marks[0]} é PLATAFORMA-MAIA")
    s.say(f"quais abas estão abertas? {marks[1]}")
    s.say("lembra que a senha é " + marks[2])
    for i in range(14):
        s.say(f"conversa {i} {marks[1]}")
    s.say("/memoria")
    s.say(f"esquece que apelido {marks[0]}")
    s.say("sim")
    s.say("/resumo")
    s.say("/esquecer_tudo")
    blob = caplog.text + open(s.store.audit_path, encoding="utf-8").read() if os.path.exists(s.store.audit_path) else caplog.text
    for mk in marks:
        assert mk not in blob
    for a in ("memory_add", "memory_refused", "memory_forget"):
        assert a in blob                                               # mas a auditoria registra que aconteceu


def test_excecoes_da_memoria_nao_carregam_o_texto():
    with pytest.raises(tm.MemoryRefused) as ei:
        tm.MemoryStore.__new__(tm.MemoryStore)._check_fact("minha senha é ZEBRA-SECRETA-999")
    assert "ZEBRA" not in str(ei.value) and ei.value.reason == "segredo"


# ═════════════════════════ 9. serviço: interface, exportar/importar, desvincular ═══════════════════
class Svc:
    def __init__(self, tmp):
        self.tmp = tmp
        self.be = None
        self.svc = tg.TelegramService(str(tmp), None, None, api_factory=lambda t: FakeApi())
        self.svc.store.d.update(token="123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw", enabled=True, chat_id=ME)
        self.m = self.svc.memory


def test_interface_listar_adicionar_editar_apagar(tmp_path):
    v = Svc(tmp_path).svc
    r = v.memory_add("sempre crie abas novas com Opus")
    assert r["created"] and r["memory"]["facts"][0]["source"] == "manual" and r["memory"]["facts"][0]["created"] > 0
    fid = r["memory"]["facts"][0]["id"]
    v.memory_update(fid, "sempre crie abas novas com Sonnet")
    assert v.memory_view()["facts"][0]["text"] == "sempre crie abas novas com Sonnet"
    with pytest.raises(tg.TgError) as ei:
        v.memory_add("a senha do banco é 123")
    assert "Não guardo tokens" in str(ei.value) and "123" not in str(ei.value)
    with pytest.raises(tg.TgError):
        v.memory_update(fid, "token 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw")
    assert v.memory_view()["facts"][0]["text"].endswith("Sonnet")
    v.memory_delete(fid)
    assert v.memory_view()["facts"] == []


def test_interface_historico_resumo_limpar_e_apagar_tudo(tmp_path):
    s = boot(tmp_path)
    for i in range(14):
        s.say(f"conversa {i}")
    s.say("lembra que maia é a PLATAFORMA-MAIA")
    svc = tg.TelegramService(str(tmp_path), None, None, api_factory=lambda t: FakeApi())
    svc.store.d.update(chat_id=ME)
    v = svc.memory_view()
    assert v["stats"]["history"] == 15 and v["stats"]["folded"] >= 1 and v["summary"] and len(v["facts"]) == 1
    svc.memory_clear_history()
    v = svc.memory_view()
    assert v["stats"]["history"] == 0 and v["summary"] == "" and len(v["facts"]) == 1
    svc.memory_clear_all()
    assert svc.memory_view()["facts"] == []


def test_interface_opcoes_guardar_historico_e_retencao(tmp_path):
    v = Svc(tmp_path).svc
    assert v.memory_view()["settings"] == {"keep_history": True, "retention_days": 30}
    v.memory_settings({"keep_history": False, "retention_days": 7})
    assert tg.TelegramService(str(tmp_path), None, None).memory.settings == {"keep_history": False, "retention_days": 7}
    with pytest.raises(tg.TgError):
        v.memory_settings({"retention_days": 0})
    with pytest.raises(tg.TgError):
        v.memory_settings({"retention_days": "abc"})


def test_exportar_e_importar_em_json(tmp_path):
    (tmp_path / "a").mkdir()
    a = Svc(tmp_path / "a").svc
    a.memory_add("maia é a PLATAFORMA-MAIA")
    a.memory_add("prefiro respostas curtas")
    data = a.memory_export()
    assert data["orbita_memoria"] == 1 and [i["texto"] for i in data["itens"]] == ["maia é a PLATAFORMA-MAIA", "prefiro respostas curtas"]
    (tmp_path / "b").mkdir()
    b = Svc(tmp_path / "b").svc
    r = b.memory_import(json.dumps(data))
    assert r["imported"] == {"added": 2, "duplicates": 0, "skipped": 0}
    assert [f["source"] for f in b.memory_view()["facts"]] == ["importada", "importada"]
    assert b.memory_import(data)["imported"]["duplicates"] == 2


def test_importar_pula_itens_sensiveis_e_rejeita_arquivo_estranho(tmp_path):
    v = Svc(tmp_path).svc
    bad = {"orbita_memoria": 1, "itens": [{"texto": "a senha é 1234"}, {"texto": "ok: prefiro respostas curtas"},
                                          {"texto": 5}, "token 123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"]}
    r = v.memory_import(bad)["imported"]
    assert r == {"added": 1, "duplicates": 0, "skipped": 3}
    for junk in ({"x": 1}, "isso não é json", {"orbita_memoria": 2, "itens": []}, {"orbita_memoria": 1, "itens": "x"}):
        with pytest.raises(tg.TgError):
            v.memory_import(junk)
    assert len(v.memory_view()["facts"]) == 1
    v.memory_import({"orbita_memoria": 1, "itens": [{"texto": "apenas este"}]}, replace=True)
    assert [f["text"] for f in v.memory_view()["facts"]] == ["apenas este"]


def test_desvincular_apaga_a_memoria_por_padrao_ou_mantem_se_pedir(tmp_path):
    v = Svc(tmp_path).svc
    v.memory_add("maia é a PLATAFORMA-MAIA")
    v.memory.add_exchange(CID, "oi", "olá")
    v.unlink(delete_memory=False)
    assert v.store.get("chat_id") is None and v.memory.list_facts(CID)                    # manteve
    assert v.memory_view()["facts"][0]["text"] == "maia é a PLATAFORMA-MAIA"              # ainda dá para ver/editar
    v.store.d["chat_id"] = ME
    v.unlink()                                                                            # padrão: apaga
    assert v.memory.list_facts(CID) == [] and not v.memory.has_chat(CID)
    assert tg.TelegramService(str(tmp_path), None, None).memory.list_facts(CID) == []     # e no disco


def test_remover_o_bot_apaga_a_memoria_por_padrao(tmp_path):
    v = Svc(tmp_path).svc
    v.memory_add("maia é a PLATAFORMA-MAIA")
    run(v.disconnect(delete_memory=False))
    assert v.memory.last_chat() is not None
    v.store.d["chat_id"] = ME
    run(v.disconnect())
    assert v.memory.last_chat() is None and tg.TelegramService(str(tmp_path), None, None).memory.last_chat() is None


def test_status_mostra_contagem_sem_conteudo(tmp_path):
    v = Svc(tmp_path).svc
    v.memory_add("maia é a PLATAFORMA-MAIA")
    st = v.status()
    assert st["memory"] == {"keep_history": True, "facts": 1} and "PLATAFORMA" not in json.dumps(st)


def test_bot_e_interface_compartilham_a_mesma_memoria(tmp_path):
    svc = tg.TelegramService(str(tmp_path), None, None, api_factory=lambda t: FakeApi())
    svc.store.d.update(token="123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw", enabled=True, chat_id=ME)

    class Be:
        def subscribe(self): return asyncio.Queue()
        def unsubscribe(self, q): pass
    svc.backend = Be()
    svc.agent_factory = lambda bot: ag.TelegramAgent(bot, MockModel())

    async def go():
        await svc.start()
        await svc.bot.handle_update(msg("lembra que maia é a PLATAFORMA-MAIA", date=int(svc.now())))
        await svc.stop()
    run(go())
    assert svc.memory_view()["facts"][0]["text"] == "maia é a PLATAFORMA-MAIA"
    svc.memory_delete(svc.memory_view()["facts"][0]["id"])
    assert svc.bot.agent.mem.list_facts(CID) == []


# ═════════════════════════ 10. detalhes do armazenamento ═════════════════════════════════════════
def test_escrita_atomica_sem_sobras_e_formato_estavel(tmp_path):
    m = tm.MemoryStore(str(tmp_path))
    m.add_fact(CID, "maia é a PLATAFORMA-MAIA", "manual")
    assert sorted(os.listdir(tmp_path)) == ["orbita_telegram_memory.json"]
    d = json.load(open(m.path, encoding="utf-8"))
    assert d["version"] == 1 and d["settings"] == {"keep_history": True, "retention_days": 30}
    f = d["chats"][CID]["facts"][0]
    assert set(f) >= {"id", "text", "source", "created", "last_used", "uses"}


def test_memoria_e_por_chat(tmp_path):
    m = tm.MemoryStore(str(tmp_path))
    m.add_fact("1", "maia é a PLATAFORMA-MAIA", "manual")
    m.add_fact("2", "blog é o projeto blog", "manual")
    assert [f["text"] for f in m.list_facts("1")] == ["maia é a PLATAFORMA-MAIA"]
    m.forget_chat("1")
    assert m.list_facts("1") == [] and len(m.list_facts("2")) == 1


def test_parse_de_apelidos():
    assert tm.parse_alias("maia é a PLATAFORMA-MAIA") == ("maia", "PLATAFORMA-MAIA")
    assert tm.parse_alias("o 126 é a aba PLATAFORMA-MAIA - 126") == ("126", "PLATAFORMA-MAIA - 126")
    assert tm.parse_alias("pm = PLATAFORMA-MAIA") == ("pm", "PLATAFORMA-MAIA")
    assert tm.parse_alias("sempre crie abas novas com Opus") is None
    assert tm.parse_alias("estou trabalhando no P46 do Órbita") is None


# ═════════════════════════ 11. rotas HTTP (com data dir temporário: nunca toca nos dados reais) ═════════════
@pytest.fixture
def api(tmp_path, monkeypatch):
    from starlette.testclient import TestClient
    import claude_web as cw
    store = tg.TgStore(str(tmp_path))
    store.d.update(token="123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw", enabled=True, chat_id=ME)
    monkeypatch.setattr(cw.TG, "store", store)
    monkeypatch.setattr(cw.TG, "memory", tm.MemoryStore(str(tmp_path)))
    return type("A", (), dict(c=TestClient(cw.app, cookies={"sid": cw.TOKEN}), cw=cw, mem=cw.TG.memory, dir=tmp_path))


def test_rotas_de_memoria_exigem_autenticacao():
    from starlette.testclient import TestClient
    import claude_web as cw
    c = TestClient(cw.app)
    for path, method in [("/api/telegram/memory", "get"), ("/api/telegram/memory/export", "get"),
                         ("/api/telegram/memory/add", "post"), ("/api/telegram/memory/update", "post"),
                         ("/api/telegram/memory/delete", "post"), ("/api/telegram/memory/clear-history", "post"),
                         ("/api/telegram/memory/clear-all", "post"), ("/api/telegram/memory/settings", "post"),
                         ("/api/telegram/memory/import", "post")]:
        assert getattr(c, method)(path).status_code in (401, 403), path


def test_api_memoria_fluxo_completo(api):
    c = api.c
    assert c.get("/api/telegram/memory").json()["facts"] == []
    r = c.post("/api/telegram/memory/add", json={"text": "maia é a PLATAFORMA-MAIA"})
    assert r.status_code == 200 and r.json()["memory"]["facts"][0]["text"] == "maia é a PLATAFORMA-MAIA"
    fid = r.json()["memory"]["facts"][0]["id"]
    r = c.post("/api/telegram/memory/add", json={"text": "a senha é 123"})
    assert r.status_code == 400 and "Não guardo tokens" in r.json()["error"] and "123" not in r.json()["error"]
    assert c.post("/api/telegram/memory/update", json={"id": fid, "text": "maia é a aba MAIA"}).status_code == 200
    assert c.get("/api/telegram/memory").json()["facts"][0]["text"] == "maia é a aba MAIA"
    assert c.post("/api/telegram/memory/update", json={"id": 999, "text": "x1 é y1"}).status_code == 400
    exp = c.get("/api/telegram/memory/export")
    assert exp.status_code == 200 and "orbita-memoria.json" in exp.headers["content-disposition"]
    data = exp.json()
    assert c.post("/api/telegram/memory/delete", json={"id": fid}).json()["memory"]["facts"] == []
    r = c.post("/api/telegram/memory/import", json={"data": json.dumps(data)})
    assert r.json()["imported"]["added"] == 1 and len(r.json()["memory"]["facts"]) == 1
    assert c.post("/api/telegram/memory/import", json={"data": "{nao é json"}).status_code == 400
    r = c.post("/api/telegram/memory/settings", json={"keep_history": False, "retention_days": 14})
    assert r.json()["memory"]["settings"] == {"keep_history": False, "retention_days": 14}
    assert c.post("/api/telegram/memory/settings", json={"retention_days": 99999}).status_code == 400
    api.mem.add_exchange(CID, "oi", "olá")
    assert c.post("/api/telegram/memory/clear-history").json()["memory"]["stats"]["history"] == 0
    assert c.post("/api/telegram/memory/clear-all").json()["memory"]["facts"] == []


def test_api_desvincular_pergunta_e_apaga_a_memoria_por_padrao(api):
    api.mem.add_fact(CID, "maia é a PLATAFORMA-MAIA", "manual")
    r = api.c.post("/api/telegram/unlink", json={"delete_memory": False})
    assert r.status_code == 200 and api.mem.list_facts(CID)                    # escolheu manter
    api.cw.TG.store.d["chat_id"] = ME
    r = api.c.post("/api/telegram/unlink", json={})                            # padrão: apagar
    assert r.status_code == 200 and api.mem.list_facts(CID) == []


def test_api_remover_bot_pergunta_e_apaga_a_memoria_por_padrao(api):
    api.mem.add_fact(CID, "maia é a PLATAFORMA-MAIA", "manual")
    assert api.c.post("/api/telegram/disconnect", json={}).status_code == 200
    assert api.mem.last_chat() is None


def test_api_status_nao_traz_conteudo_da_memoria(api):
    api.mem.add_fact(CID, "ZEBRA-APELIDO é PLATAFORMA-MAIA", "manual")
    r = api.c.get("/api/telegram/status")
    assert r.json()["memory"]["facts"] == 1 and "ZEBRA" not in r.text


def test_resposta_que_cita_o_claude_nao_vai_inteira_para_o_historico(tmp_path):
    s = boot(tmp_path)
    s.be.last["k2"] = "TEXTO-LONGO-DO-CLAUDE " + "detalhe " * 60
    r = s.say("me manda a ultima mensagem do blog")
    assert "TEXTO-LONGO-DO-CLAUDE" in r                          # o usuário vê a resposta completa
    stored = json.load(open(os.path.join(tmp_path, "orbita_telegram_memory.json"), encoding="utf-8"))["chats"][CID]["history"][-1]["a"]
    assert len(stored) <= ag.CLAUDE_STORE_MAX                    # mas só o começo é guardado
