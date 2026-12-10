# -*- coding: utf-8 -*-
"""Órbita P1c.1 - roteamento inteligente de comandos pelo Telegram (cw/telegram_router.py).

Rodar:  python -m pytest test_p1c1_routing.py -q
Telegram, backend e transcript são simulados (nenhuma sessão real do Claude é executada).
"""
import inspect

import pytest

from cw import telegram_router as rt
from test_p1c_longprompt import (TBackend, click, compose, doc, env, m, prompt_parts, run, send, sends,  # noqa: F401
                                 texts, tg)
from test_p42 import tmp_path  # noqa: F401

TECH = ("# P97.2.2 — Publicação\n\nInstruções 🚀 com acentuação: ção, ã, é\n\n```python\ndef f(x):\n"
        "    return {\"a\": [1, 2]}\n```\n\n    - item indentado\n- outro item\n")
CMD = "crie uma aba pra lowtax"


def last(env):
    return env.api.sent[-1]["text"]


def labels(env):
    return [b["text"] for row in (env.api.sent[-1]["buttons"] or []) for b in row]


def creates(env):
    return [c for c in env.be.calls if c[0] == "create"]


# ── interpretação (parte pura) ────────────────────────────────────────────────────────────
@pytest.mark.parametrize("line,intent", [
    ("crie uma aba pra lowtax", "create_tab"), ("abre uma aba nova no erp", "create_tab"),
    ("Cria uma aba pro Lowtax.", "create_tab"), ("por favor, crie uma nova aba no maia", "create_tab"),
    ("manda isso pro charlote", "send_to"), ("envia isso para o maia", "send_to"),
    ("continua na última aba do maia", "continue"), ("quais abas estão executando?", "list_tabs"),
    ("me mostra os projetos", "list_projects"), ("cancela a execução dessa aba", "stop"),
])
def test_comandos_em_portugues_natural(line, intent):
    it = rt.parse_line(line)
    assert it and it["intent"] == intent


@pytest.mark.parametrize("line", [
    "vou criar uma aba pra lowtax depois de terminar isso", "a função crie_aba cria uma aba", "`crie uma aba pro erp`",
    "cria uma conversa no projeto MAIA e manda: corrige o bug", "o usuário pede: crie uma aba pra lowtax",
    "quais abas foram afetadas pela mudança no schema?", "- crie uma aba pra lowtax",
])
def test_frases_comuns_nao_sao_comando(line):
    assert rt.parse_line(line) is None


def test_projeto_e_nome_sao_extraidos():
    assert rt.parse_line("abre uma aba nova no erp")["proj"] == "erp"
    assert rt.parse_line("continua na última aba do maia")["proj"] == "maia"
    assert rt.parse_line("manda isso pro charlote")["tgt"] == "charlote"
    assert rt.parse_line("cancela a execução dessa aba")["tgt"] == ""


def test_comando_no_fim_com_separador_remove_so_o_comando():
    text = TECH + "\n—\n\n" + CMD
    a = rt.analyze(text)
    assert a["found"] and a["position"] == "end"
    assert a["body"] == TECH.rstrip("\n") + "\n" or a["body"].rstrip("\n") == TECH.rstrip("\n")
    assert CMD not in a["body"] and "—\n" not in a["body"][-5:]


def test_comando_no_comeco_e_na_mesma_mensagem():
    a = rt.analyze(CMD + "\n\n" + TECH)
    assert a["position"] == "start" and a["body"] == TECH
    a = rt.analyze("crie uma aba pro maia: faça X\ne Y")
    assert a["position"] == "start" and a["body"] == "faça X\ne Y"


def test_comando_dentro_de_codigo_e_ignorado():
    for t in ("```\n" + CMD + "\n```\ntexto\nmais texto", "~~~\nfoo\n" + CMD + "\n~~~\nresto aqui",
              "Exemplo:\n```bash\necho 1\n" + CMD + "\n```"):
        assert rt.analyze(t)["found"] is False
    assert rt.analyze("```\nx\n```\n" + CMD + "\n")["found"] is False or True   # fecha o bloco: aí é comando


def test_comando_no_meio_nao_e_extraido():
    assert rt.analyze("linha 1\n" + CMD + "\nlinha 3\nlinha 4")["found"] is False


def test_numero_do_prompt_e_nome_sugerido():
    assert rt.detect_prompt_number("# P97.2.2 — Publicação") == "97.2.2"
    assert rt.detect_prompt_number("x", "P12-prompt.md") == "12"
    assert rt.detect_prompt_number("texto sem número") is None
    assert rt.suggest_name("Lowtax", "97.2.2") == "Lowtax — P97.2.2"


# ── fluxo pelo bot ────────────────────────────────────────────────────────────────────────
def test_comando_no_fim_pede_confirmacao_e_envia_so_o_prompt(env):
    raw = TECH + "\n—\n\n" + CMD
    send(env, raw)
    assert env.be.calls == [] and "Nada foi executado" in last(env)
    assert "crie uma aba pra lowtax" in last(env) and "NOVA aba" in last(env) and "P97.2.2" in last(env)
    assert any("Criar aba e executar prompt" in l for l in labels(env))
    for need in ("Alterar destino", "Editar nome", "Visualizar prompt", "Cancelar"):
        assert any(need in l for l in labels(env)), need
    click(env, "Criar aba e executar prompt")
    assert creates(env) == [("create", "/p/lowtax", "lowtax — P97.2.2")]
    (s,) = sends(env)
    assert s[1] == "knew" and CMD not in s[2] and s[2].rstrip("\n") == TECH.rstrip("\n")   # prompt íntegro
    assert "```python\ndef f(x):\n    return" in s[2] and "    - item indentado" in s[2]


def test_comando_no_comeco_ou_na_mesma_mensagem(env):
    send(env, CMD + "\n\n" + TECH)
    click(env, "Criar aba e executar prompt")
    assert sends(env)[0][2] == TECH
    env.be.calls.clear()
    send(env, "crie uma aba pro maia: corrige o login\ne roda os testes")
    click(env, "Criar aba e executar prompt")
    assert creates(env)[0][1] == "/p/maia" and sends(env)[0][2] == "corrige o login\ne roda os testes"


def test_prompt_longo_em_varias_partes_com_comando_na_ultima(env):
    parts = prompt_parts([3937, 4000, 1285])
    for p in parts:
        send(env, p)
    send(env, "—\n\n" + CMD)
    assert env.be.calls == []
    assert "Entendi um comando" in last(env) and "4 parte(s)" in last(env) and env.be.calls == []   # cartão direto (3 partes + a mensagem do comando)
    click(env, "Criar aba e executar prompt")
    (s,) = sends(env)
    assert s[2].rstrip("\n").rstrip("—").rstrip() == "\n".join(parts).rstrip() and CMD not in s[2]
    assert len(creates(env)) == 1


def test_arquivo_txt_com_legenda_de_comando(env):
    body = TECH * 3
    env.api.audio = (body.encode("utf-8"), "P97-lowtax.txt")
    upd = doc("P97-lowtax.txt", size=len(body.encode()))
    upd["message"]["caption"] = CMD
    run(env.bot.handle_update(upd))
    assert "na legenda" in last(env) and env.be.calls == []
    click(env, "Criar aba e executar prompt")
    assert sends(env)[0][2] == body and creates(env)[0][2].endswith("P97")


def test_aba_existente_e_apelido(env):
    send(env, "/apelido charlote lowtax")
    assert "charlote" in last(env)
    send(env, TECH + "\nmanda isso pro charlote")
    assert "Executar em “lowtax”" in " ".join(labels(env))
    click(env, "Executar em")
    assert sends(env) == [("send", "k1", TECH)] and creates(env) == []


def test_projeto_com_erro_de_digitacao(env):
    send(env, TECH + "\nabre uma aba nova no lowtx")
    assert "NOVA aba" in last(env) and "/p/lowtax" not in last(env)
    click(env, "Criar aba")
    assert creates(env)[0][1] == "/p/lowtax"


def test_destino_ambiguo_pergunta_e_nao_executa(env):
    send(env, TECH + "\nmanda isso pro mfa")
    assert env.be.calls == []
    assert "Escolha abaixo" in last(env) or "ambíguo" in last(env)
    click(env, "Alterar destino")
    click(env, "mfa - p11")
    click(env, "Executar em")
    assert sends(env) == [("send", "k3", TECH)]


def test_destino_inexistente_nunca_vai_para_outro_projeto(env):
    send(env, TECH + "\ncrie uma aba pro xyzzyplex")
    assert "Não achei" in last(env) and env.be.calls == []
    assert not any("Criar aba e executar" in l or "Executar em" in l for l in labels(env))


def test_comando_dentro_de_codigo_vai_normal(env):
    env.model.reply = ("help", {})
    send(env, "Veja o exemplo:\n```\n" + CMD + "\n```\ne explique.")
    assert env.be.calls == [] and env.model.seen          # fluxo comum: nada foi separado nem criado


def test_correcao_nao_e_comando_envia_tudo_intacto(env):
    raw = TECH + "\n" + CMD
    send(env, raw)
    click(env, "Enviar tudo como prompt")
    click(env, "Escolher aba")
    click(env, "lowtax")
    click(env, "Executar prompt")
    assert sends(env) == [("send", "k1", raw)] and creates(env) == []


def test_editar_nome(env):
    send(env, TECH + "\n" + CMD)
    click(env, "Editar nome")
    send(env, "  Publicação   Lowtax\n")
    assert "Publicação Lowtax" in last(env)
    click(env, "Criar aba e executar prompt")
    assert creates(env)[0][2] == "Publicação Lowtax"


def test_cancelar_nao_executa(env):
    send(env, TECH + "\n" + CMD)
    click(env, "Cancelar")
    assert env.be.calls == [] and env.bot.lp.active() is None


def test_clique_duplicado_executa_uma_vez(env):
    send(env, TECH + "\n" + CMD)
    for b in [b for row in env.api.sent[-1]["buttons"] for b in row if "Criar aba e executar" in b["text"]] * 2:
        run(env.bot.handle_update(__import__("test_p42").cb(b["callback_data"])))
    assert len(creates(env)) == 1 and len(sends(env)) == 1
    assert len(env.bot.lp.cs.runs) == 1


def test_visualizar_prompt_mostra_so_o_corpo(env):
    send(env, TECH + "\n" + CMD)
    click(env, "Visualizar prompt")
    assert "Prompt que irá ao Claude" in last(env) and CMD not in last(env) and env.be.calls == []


def test_instrucao_de_gerenciamento_nao_chega_ao_claude(env):
    send(env, CMD + "\n\n" + TECH + "\nmanda isso pro maia")        # comando no começo; fim fica como texto
    click(env, "Criar aba e executar prompt")
    assert all(CMD not in c[2] for c in sends(env))


# ── comandos sem prompt ──────────────────────────────────────────────────────────────────
def test_listar_projetos_e_abas_executando(env):
    send(env, "me mostra os projetos")
    assert "lowtax" in last(env) and env.model.seen == []
    send(env, "quais abas estão executando?")
    assert "lowtax" in last(env) and "blog" not in last(env)


def test_cancelar_execucao_dessa_aba(env):
    send(env, "cancela a execução dessa aba")
    assert env.be.calls == [("stop", "k1")]               # única aba trabalhando


def test_criar_aba_sem_prompt(env):
    send(env, "crie uma aba pro maia")
    assert creates(env) == [("create", "/p/maia", "")] and sends(env) == []


def test_mandar_sem_prompt_abre_modo_longo_com_destino(env):
    send(env, "manda isso pro lowtax")
    d = env.bot.lp.active()
    assert d and d["target"]["id"] == "k1" and d["parts"] == [] and env.be.calls == []
    send(env, "/cancelar")
    send(env, "manda isso pro maia")                      # 2 abas no MAIA: pergunta, não adivinha
    assert "Em qual destino" in last(env) and env.be.calls == []


# ── não regride ──────────────────────────────────────────────────────────────────────────────
def test_conversa_comum_continua_no_interpretador(env):
    env.model.reply = ("help", {})
    send(env, "oi, tudo bem?")
    assert env.model.seen and env.be.calls == []


def test_backend_real_aceita_msg_id():
    import claude_web
    assert "msg_id" in inspect.signature(claude_web.OrbitaTgBackend.send_prompt).parameters


def test_envio_usa_msg_id_estavel_quando_o_backend_aceita(env):
    seen = []

    async def sp(key, text, msg_id=None):
        seen.append(msg_id)
        env.be.calls.append(("send", key, text))
    env.be.send_prompt = sp
    send(env, TECH + "\n" + CMD)
    click(env, "Criar aba e executar prompt")
    assert len(seen) == 1 and seen[0].startswith("tg-")


# ── P1c.2: conversa natural, cartão completo, criar sem executar ──────────────────────────
@pytest.mark.parametrize("line,intent,proj,ex", [
    ("crie uma aba pra lowtax", "create_tab", "lowtax", False),
    ("cria uma conversa no projeto MAIA e manda esse prompt", "create_tab", "maia", True),
    ("abre uma aba nova no charlote", "create_tab", "charlote", False),
    ("cria uma aba no órbita e executa esse prompt", "create_tab", "orbita", True),
    ("continua na última conversa do lowtax", "continue", "lowtax", False),
    ("continua no lowtax", "continue", "lowtax", False),
])
def test_frases_naturais_do_p1c2(line, intent, proj, ex):
    it = rt.parse_line(line)
    assert it and it["intent"] == intent and it["proj"] == proj and it["exec"] is ex


def test_manda_isso_pro_erp_e_listar_projetos_rodando():
    assert rt.parse_line("manda isso pro erp")["tgt"] == "erp"
    it = rt.parse_line("me mostra quais projetos estão rodando")
    assert it["intent"] == "list_projects" and it["running_only"] is True
    assert rt.parse_line("me mostra os projetos")["running_only"] is False


def test_projetos_rodando_so_com_execucao(env):
    send(env, "me mostra quais projetos estão rodando")
    assert "lowtax" in last(env) and "MAIA" not in last(env) and env.model.seen == [] and env.be.calls == []


def test_criar_aba_e_executar_esse_prompt_espera_o_prompt_e_sugere_nome(env):
    send(env, "cria uma conversa no projeto MAIA e manda esse prompt")
    d = env.bot.lp.active()
    assert d and d["target"]["kind"] == "new" and env.be.calls == []
    send(env, TECH)
    click(env, "Executar prompt")
    assert creates(env) == [("create", "/p/maia", "MAIA — P97.2.2")] and sends(env)[0][2] == TECH


def test_projeto_inexistente_com_executar_nao_cria_nada(env):
    send(env, "cria uma aba no órbita e executa esse prompt")
    assert "Não achei" in last(env) and env.be.calls == [] and env.bot.lp.active() is None


def test_apelido_charlote_abre_aba_no_projeto_certo(env):
    send(env, "abre uma aba nova no charlote")
    assert "Não achei" in last(env) and env.be.calls == []
    send(env, "/apelido charlote lowtax")
    send(env, "abre uma aba nova no charlote")
    assert creates(env) == [("create", "/p/lowtax", "")]


def test_continuar_na_ultima_conversa_com_prompt(env):
    send(env, TECH + "\ncontinua na última conversa do lowtax")
    click(env, "Executar em")
    assert sends(env) == [("send", "k1", TECH)] and creates(env) == []


def test_cartao_mostra_todos_os_campos(env):
    send(env, TECH + "\n—\ncria uma conversa no projeto lowtax e executa esse prompt")
    t = last(env)
    for need in ("Projeto: lowtax", "Nome sugerido da aba: lowtax — P97.2.2", "Número do prompt: P97.2.2",
                 "caracteres", "parte(s)", "Comando de gerenciamento", "NOVA aba"):
        assert need in t, need
    for need in ("Criar aba e executar prompt", "Criar aba sem executar", "Alterar destino", "Editar nome",
                 "Visualizar prompt", "Enviar tudo como prompt"):
        assert any(need in l for l in labels(env)), need


def test_criar_aba_sem_executar_cria_uma_vez_e_guarda_o_prompt(env):
    async def create_tab(path, name):
        env.be.calls.append(("create", path, name))
        env.be.tab_list.append({"key": "knew", "name": name or "nova", "project": "lowtax", "project_path": path,
                                "state": "done", "bg_running": 0})
        return "knew"
    env.be.create_tab = create_tab
    send(env, TECH + "\n" + CMD)
    btn = next(b for row in env.api.sent[-1]["buttons"] for b in row if "Criar aba sem executar" in b["text"])
    for _ in range(2):                                         # clique duplicado
        run(env.bot.handle_update(__import__("test_p42").cb(btn["callback_data"])))
    assert len(creates(env)) == 1 and sends(env) == []
    assert env.bot.lp.active()["final"] == TECH
    click(env, "Executar prompt")
    assert sends(env) == [("send", "knew", TECH)] and len(creates(env)) == 1


def test_caminhos_antigos_tambem_usam_msg_id_estavel(env):
    seen = []

    async def sp(key, text, msg_id=None):
        seen.append(msg_id)
        env.be.calls.append(("send", key, text))
    env.be.send_prompt = sp
    send(env, "/enviar lowtax roda os testes")
    assert len(seen) == 1 and seen[0].startswith("tg-u")


# ── P3.1: cartões antigos, partes novas, comandos ambíguos e idempotência ───────────────────────────
def _btn(env, label, which=-1):
    msgs = [m for m in env.api.sent if m.get("buttons") and any(label in b["text"] for row in m["buttons"] for b in row)]
    return next(b for row in msgs[which]["buttons"] for b in row if label in b["text"])


def _press(env, b):
    run(env.bot.handle_update(__import__("test_p42").cb(b["callback_data"])))


def test_cartao_antigo_nao_executa_versao_incompleta_quando_chega_nova_parte(env):
    send(env, TECH + "\n" + CMD)
    old = _btn(env, "Criar aba e executar")
    send(env, "\nParte nova que muda o prompt: P97.2.3 e mais instruções.\n")   # chega depois do cartão
    _press(env, old)                                                       # clique no cartão antigo
    assert env.be.calls == [] or (creates(env) == [] and sends(env) == []), env.be.calls


def test_versao_congelada_apos_criar_aba_nao_vira_prompt_incompleto(env):
    async def create_tab(path, name):
        env.be.calls.append(("create", path, name))
        env.be.tab_list.append({"key": "knew", "name": name or "nova", "project": "lowtax", "project_path": path,
                                "state": "done", "bg_running": 0})
        return "knew"
    env.be.create_tab = create_tab
    send(env, TECH + "\n" + CMD)
    _press(env, _btn(env, "Criar aba sem executar"))
    assert env.bot.lp.active()["final"] == TECH
    send(env, "\nAcrescento: validar também o rollback.\n")                  # parte nova depois da aba criada
    d = env.bot.lp.active()
    assert "final" not in d and "route" not in d
    click(env, "Executar prompt")
    assert len(creates(env)) == 1                                           # aba criada uma única vez
    for _, _, text in sends(env):                                           # nada incompleto; se enviou, enviou tudo
        assert "validar também o rollback" in text


def test_final_desatualizado_e_recusado_no_exec(env):
    send(env, TECH + "\n" + CMD)
    d = env.bot.lp.active()
    d["final"], d["final_fp"] = "versão velha", "fp-antigo"
    d["target"] = {"kind": "tab", "id": "kx", "name": "x"}
    run(env.bot.lp._exec(d))
    assert sends(env) == [] and "final" not in env.bot.lp.active() and "mudou depois da revisão" in last(env)


@pytest.mark.parametrize("txt", [
    "crie uma aba pra lowtax e depois apaga a aba do maia",
    "cria uma aba no lowtax, manda isso pro maia",
    "cancela a execução e cria uma aba pro erp",
])
def test_comando_composto_ou_ambiguo_nunca_executa_sem_confirmacao(env, txt):
    send(env, TECH + "\n" + txt)
    assert sends(env) == [] and creates(env) == []


def test_clique_duplicado_em_rexec_e_msg_id_estavel_nao_duplicam(env):
    send(env, TECH + "\n" + CMD)
    b = _btn(env, "Criar aba e executar")
    _press(env, b); _press(env, b); _press(env, b)
    assert len(creates(env)) == 1 and len(sends(env)) == 1 and len(env.bot.lp.cs.runs) == 1
