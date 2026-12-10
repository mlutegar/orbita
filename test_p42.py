"""P42 - agente do Telegram (cw/telegram_bot.py): allowlist, vinculação, ferramentas com modelo
simulado, nome ambíguo, mensagem longa, avisos, silêncio e token fora de logs/diagnóstico.

Rodar:  python -m pytest test_p42.py -q
Telegram, backend do Órbita e modelo são simulados; o teste real fica no roteiro do CHANGELOG.
"""
import asyncio
import json
import logging
import time

import pytest

from cw import telegram_bot as tg

TOKEN = "123456789:AAH-segredo_do_bot_ABCDEFGHIJKLMNOP"
ME = 4242        # chat vinculado


@pytest.fixture
def tmp_path():
    """tmp_path próprio: o do pytest quebra na limpeza em algumas máquinas Windows."""
    import pathlib
    import shutil
    import tempfile
    d = tempfile.mkdtemp(prefix="p42-")
    yield pathlib.Path(d)
    shutil.rmtree(d, ignore_errors=True)

OTHER = 999


class FakeApi:
    def __init__(self, token=TOKEN):
        self.token = token
        self.sent, self.docs, self.edits, self.answers = [], [], [], []
        self.updates = []
        self.fail = None
        self.audio = (b"OGG", "voice.oga")

    async def get_updates(self, offset, timeout=25):
        if self.fail:
            raise self.fail
        ups, self.updates = self.updates, []
        if not ups:
            await asyncio.sleep(0.01)
        return ups

    async def send_message(self, chat_id, text, buttons=None):
        self.sent.append({"chat": chat_id, "text": text, "buttons": buttons})

    async def send_document(self, chat_id, filename, data, caption=""):
        self.docs.append({"chat": chat_id, "name": filename, "data": data})

    async def edit_message(self, chat_id, message_id, text):
        self.edits.append(text)

    async def answer_callback(self, cb_id, text=""):
        self.answers.append(text)

    async def chat_action(self, chat_id, action="typing"):
        pass

    async def download_file(self, file_id):
        return self.audio

    async def get_me(self):
        return {"username": "orbita_bot"}


class FakeBackend:
    def __init__(self):
        self.tab_list = [
            {"key": "k1", "name": "lowtax", "project": "lowtax", "project_path": "/p/lowtax", "state": "working", "bg_running": 0},
            {"key": "k2", "name": "mfa - p10", "project": "MAIA", "project_path": "/p/maia", "state": "done", "bg_running": 2},
            {"key": "k3", "name": "mfa - p11", "project": "MAIA", "project_path": "/p/maia", "state": "done", "bg_running": 0},
            {"key": "k4", "name": "blog", "project": "blog", "project_path": "/p/blog", "state": "error", "bg_running": 0},
        ]
        self.proj = [{"name": "lowtax", "path": "/p/lowtax"}, {"name": "MAIA", "path": "/p/maia"},
                     {"name": "blog", "path": "/p/blog"}]
        self.last = {"k1": "Pronto! Terminei o **lowtax**.\nTudo certo.", "k2": "x" * 5000}
        self.calls = []
        self.q = asyncio.Queue()
        self.pending_perm = {"r1"}
        self.bg = {"k2": [{"id": "t1", "status": "running", "status_label": "Rodando", "label": "npm run dev"}]}
        self.transcribe_error = None

    async def tabs(self): return [dict(t) for t in self.tab_list]
    async def projects(self): return list(self.proj)
    async def last_assistant(self, key): return self.last.get(key, "")
    async def create_tab(self, path, name):
        self.calls.append(("create", path, name)); return "knew"
    async def send_prompt(self, key, text): self.calls.append(("send", key, text))
    async def stop_tab(self, key): self.calls.append(("stop", key))
    async def bg_tasks(self, key): return self.bg.get(key, [])
    async def stop_bg(self, key, tid): self.calls.append(("stopbg", key, tid))
    async def pair_link(self): return {"url": "http://100.64.0.9:8765/pair?code=abc", "others": []}
    async def permission_decide(self, rid, allow):
        ok = rid in self.pending_perm
        self.pending_perm.discard(rid)
        self.calls.append(("perm", rid, allow, ok))
        return ok
    async def transcribe(self, data, filename):
        if self.transcribe_error:
            raise RuntimeError(self.transcribe_error)
        return "o lowtax acabou"
    def subscribe(self): return self.q
    def unsubscribe(self, q): pass


class FakeModel:
    """Modelo simulado: devolve a ferramenta que o teste programar."""
    def __init__(self):
        self.reply = ("help", {})
        self.seen = []

    async def __call__(self, text):
        self.seen.append(text)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.fixture
def env(tmp_path):
    clock = {"t": 1_700_000_000.0}
    store = tg.TgStore(str(tmp_path), now=lambda: clock["t"])
    store.d.update(token=TOKEN, enabled=True, chat_id=ME)
    api, be, model = FakeApi(), FakeBackend(), FakeModel()
    bot = tg.TelegramBot(store, api, be, model, now=lambda: clock["t"], localtime=time.gmtime)
    return type("E", (), dict(store=store, api=api, be=be, model=model, bot=bot, clock=clock, dir=tmp_path))


def msg(text, chat=ME, frm=None, ctype="private", date=None, **extra):
    return {"update_id": 1, "message": {"chat": {"id": chat, "type": ctype}, "from": {"id": frm or chat},
                                        "text": text, "date": date or 1_700_000_000, **extra}}


def cb(data, chat=ME, mid=7, text="orig"):
    return {"update_id": 2, "callback_query": {"id": "cq", "from": {"id": chat}, "data": data,
                                               "message": {"chat": {"id": chat}, "message_id": mid, "text": text}}}


def run(coro):
    return asyncio.run(coro)


def texts(api):
    return "\n".join(m["text"] for m in api.sent)


# ── allowlist ─────────────────────────────────────────────────────────────────────────────
def test_chat_nao_autorizado_e_ignorado_em_silencio_e_registrado_sem_conteudo(env):
    run(env.bot.handle_update(msg("quais abas? SEGREDO-NO-TEXTO", chat=OTHER)))
    run(env.bot.handle_update(cb("p:a:r1", chat=OTHER)))
    assert env.api.sent == [] and env.api.answers == [] and env.be.calls == []
    log = (env.dir / "orbita_telegram_audit.log").read_text(encoding="utf-8")
    assert str(OTHER) in log and "ignored" in log
    assert "SEGREDO" not in log and "quais abas" not in log


def test_grupo_ou_remetente_diferente_nao_passa(env):
    run(env.bot.handle_update(msg("/abas", chat=ME, ctype="group")))
    run(env.bot.handle_update(msg("/abas", chat=ME, frm=OTHER)))
    assert env.api.sent == []


def test_mensagem_antiga_nao_executa(env):
    run(env.bot.handle_update(msg("/parar lowtax", date=1_700_000_000 - 3600)))
    assert env.be.calls == [] and env.api.sent == []


# ── vinculação ────────────────────────────────────────────────────────────────────────────
def test_vincular_com_codigo_certo_grava_chat_unico(env):
    env.store.d["chat_id"] = None
    code = env.bot.start_pairing()["code"]
    assert len(code) == 6 and code.isdigit()
    run(env.bot.handle_update(msg("/vincular 000000", chat=OTHER)))
    assert "inválido" in texts(env.api) and env.store.get("chat_id") is None
    run(env.bot.handle_update(msg(f"/vincular {code}", chat=OTHER)))
    assert env.store.get("chat_id") == OTHER
    saved = json.loads((env.dir / "orbita_telegram.json").read_text(encoding="utf-8"))
    assert saved["chat_id"] == OTHER
    assert env.bot.pairing_info() is None            # código de uso único
    # agora o outro chat (ex.: o dono antigo) é estranho
    env.api.sent.clear()
    run(env.bot.handle_update(msg("/abas", chat=ME)))
    assert env.api.sent == []


def test_vincular_sem_janela_aberta_e_silencio_e_codigo_expira(env):
    env.store.d["chat_id"] = None
    run(env.bot.handle_update(msg("/vincular 123456", chat=OTHER)))
    assert env.api.sent == []
    code = env.bot.start_pairing()["code"]
    env.clock["t"] += tg.PAIR_TTL + 1
    run(env.bot.handle_update(msg(f"/vincular {code}", chat=OTHER)))
    assert env.store.get("chat_id") is None and env.api.sent == []


def test_codigo_cai_apos_muitas_tentativas_erradas(env):
    env.store.d["chat_id"] = None
    code = env.bot.start_pairing()["code"]
    for _ in range(tg.PAIR_MAX_FAILS):
        run(env.bot.handle_update(msg("/vincular 000000" if code != "000000" else "/vincular 111111", chat=OTHER)))
    run(env.bot.handle_update(msg(f"/vincular {code}", chat=OTHER)))
    assert env.store.get("chat_id") is None


def test_nao_gera_codigo_se_ja_vinculado(env):
    with pytest.raises(tg.TgError):
        env.bot.start_pairing()
    env.bot.unlink()
    assert env.store.get("chat_id") is None and env.bot.start_pairing()["code"]


# ── roteamento das ferramentas (modelo simulado) ──────────────────────────────────────────
def test_texto_livre_vai_ao_modelo_e_executa_so_a_ferramenta_escolhida(env):
    env.model.reply = ("status", {"target": "lowtax"})
    run(env.bot.handle_update(msg("o lowtax acabou?")))
    assert env.model.seen == ["o lowtax acabou?"]
    assert "trabalhando" in texts(env.api) and "lowtax" in texts(env.api)


def test_criar_aba_e_enviar_prompt(env):
    # caminho do interpretador (frase fora dos padrões do roteador): comportamento original, inalterado
    env.model.reply = ("create_tab", {"project": "maia", "prompt": "corrige o bug do login"})
    run(env.bot.handle_update(msg("cria uma conversa no projeto MAIA, depois manda corrige o bug do login")))
    assert env.be.calls == [("create", "/p/maia", ""), ("send", "knew", "corrige o bug do login")]


def test_criar_aba_e_enviar_prompt_pelo_roteador_pede_confirmacao(env):
    # P1c.2: "…e manda: <prompt>" é reconhecido pelo roteador -> cartão -> só executa após o toque
    run(env.bot.handle_update(msg("cria uma conversa no projeto MAIA e manda: corrige o bug do login")))
    assert env.be.calls == [] and env.model.seen == []
    btn = next(b for m_ in reversed(env.api.sent) for row in (m_["buttons"] or []) for b in row
               if "Criar aba e executar" in b["text"])
    run(env.bot.handle_update(cb(btn["callback_data"])))
    assert env.be.calls == [("create", "/p/maia", ""), ("send", "knew", "corrige o bug do login")]


def test_comandos_diretos(env):
    run(env.bot.handle_update(msg("/nova MAIA corrige o bug")))
    run(env.bot.handle_update(msg("/enviar mfa - p10 roda os testes")))
    run(env.bot.handle_update(msg("/parar lowtax")))
    assert env.be.calls == [("create", "/p/maia", ""), ("send", "knew", "corrige o bug"),
                            ("send", "k2", "roda os testes"), ("stop", "k1")]
    assert env.model.seen == []                       # comandos diretos não chamam o modelo
    audit = (env.dir / "orbita_telegram_audit.log").read_text(encoding="utf-8")
    assert "corrige o bug" not in audit and "roda os testes" not in audit    # auditoria sem conteúdo


def test_abas_e_projetos(env):
    run(env.bot.handle_update(msg("/abas")))
    run(env.bot.handle_update(msg("/projetos")))
    t = texts(env.api)
    assert "mfa - p10" in t and "2 em segundo plano" in t and "MAIA — 2 aba(s)" in t


def test_modelo_nao_entendeu_pergunta(env):
    env.model.reply = ("ask", {"question": "Qual projeto?"})
    run(env.bot.handle_update(msg("faz aquilo")))
    assert texts(env.api) == "Qual projeto?"
    env.model.reply = tg.InterpreterError("sem JSON")
    run(env.bot.handle_update(msg("blablabla")))
    assert "Não consegui entender" in env.api.sent[-1]["text"]


def test_ferramenta_inexistente_nunca_e_executada(env):
    run(env.bot.run_tool("rm_rf", {"target": "/"}))
    assert "Não sei" in texts(env.api) and env.be.calls == []


def test_prompt_com_exclamacao_e_recusado(env):
    run(env.bot.handle_update(msg("/enviar lowtax !rm -rf /")))
    env.model.reply = ("send_prompt", {"target": "lowtax", "prompt": "!del *"})
    run(env.bot.handle_update(msg("manda um comando")))
    assert env.be.calls == [] and texts(env.api).count("terminal") == 2


# ── nome ambíguo ──────────────────────────────────────────────────────────────────────────
def test_nome_ambiguo_mostra_botoes_e_botao_conclui(env):
    run(env.bot.handle_update(msg("/status mfa")))
    m = env.api.sent[-1]
    labels = [b[0]["text"] for b in m["buttons"]]
    assert "Qual destes" in m["text"] and any("p10" in l for l in labels) and any("p11" in l for l in labels)
    data = next(b[0]["callback_data"] for b in m["buttons"] if "p11" in b[0]["text"])
    assert len(data.encode()) <= 64
    run(env.bot.handle_update(cb(data)))
    assert "mfa - p11" in env.api.sent[-1]["text"]


def test_ambiguo_em_acao_envia_so_para_a_escolhida(env):
    run(env.bot.handle_update(msg("/enviar mfa roda tudo")))
    data = next(b[0]["callback_data"] for b in env.api.sent[-1]["buttons"] if "p10" in b[0]["text"])
    assert env.be.calls == []
    run(env.bot.handle_update(cb(data)))
    assert env.be.calls == [("send", "k2", "roda tudo")]


def test_projeto_com_varias_abas_pergunta_qual_aba(env):
    env.model.reply = ("last_message", {"target": "MAIA"})
    run(env.bot.handle_update(msg("última mensagem do maia")))
    assert "Qual destes" in env.api.sent[-1]["text"]


def test_nome_inexistente(env):
    run(env.bot.handle_update(msg("/ultima zzzzzzz")))
    assert "Não achei" in texts(env.api)


def test_nome_aproximado_e_sem_acento(env):
    r = tg.resolve("Low tax", [{"kind": "tab", "id": "a", "labels": ["lowtax"]}])
    assert r["status"] in ("one", "none")
    r = tg.resolve("blóg", [{"kind": "tab", "id": "a", "labels": ["Blog"]}])
    assert r["status"] == "one"


# ── mensagem longa ────────────────────────────────────────────────────────────────────────
def test_ultima_mensagem_curta_vai_inteira(env):
    run(env.bot.handle_update(msg("/ultima lowtax")))
    assert "Terminei o **lowtax**" in texts(env.api) and env.api.docs == []


def test_ultima_mensagem_longa_vira_arquivo_md_com_resumo(env):
    run(env.bot.handle_update(msg("/ultima mfa - p10")))
    assert len(env.api.docs) == 1
    d = env.api.docs[0]
    assert d["name"].endswith(".md") and d["data"].decode() == "x" * 5000
    assert all(len(m["text"]) < 4096 for m in env.api.sent)
    assert "arquivo .md" in texts(env.api)


def test_mensagem_grande_e_dividida(env):
    run(env.bot.say("linha\n" * 2000))
    assert len(env.api.sent) > 1 and all(len(m["text"]) <= 4096 for m in env.api.sent)


# ── tarefas em segundo plano ──────────────────────────────────────────────────────────────
def test_listar_e_parar_bg(env):
    run(env.bot.handle_update(msg("/tarefas")))
    assert "npm run dev" in texts(env.api)
    run(env.bot.handle_update(msg("/pararbg mfa - p10")))
    assert env.be.calls == [("stopbg", "k2", "t1")]


def test_celular_manda_link(env):
    run(env.bot.handle_update(msg("/celular")))
    assert "pair?code=abc" in texts(env.api)


# ── áudio ─────────────────────────────────────────────────────────────────────────────────
def test_audio_e_transcrito_e_roteado(env):
    env.model.reply = ("status", {"target": "lowtax"})
    run(env.bot.handle_update(msg("", voice={"file_id": "F"})))
    assert "Entendi: “o lowtax acabou”" in texts(env.api) and env.model.seen == ["o lowtax acabou"]


def test_audio_sem_transcricao_avisa(env):
    env.be.transcribe_error = "Whisper não instalado. Rode: pip install openai-whisper"
    run(env.bot.handle_update(msg("", voice={"file_id": "F"})))
    assert "Não consegui transcrever" in texts(env.api) and env.model.seen == []


# ── avisos automáticos ────────────────────────────────────────────────────────────────────
def test_aviso_de_aba_terminou_com_botao_ver_resposta(env):
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k1"}))
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))
    m = env.api.sent[-1]
    assert "“lowtax” terminou" in m["text"] and "Terminei o lowtax" in m["text"]
    assert m["buttons"][0][0]["text"] == "Ver resposta"
    run(env.bot.handle_update(cb(m["buttons"][0][0]["callback_data"])))
    assert "Terminei o **lowtax**" in env.api.sent[-1]["text"]


def test_busy_false_sem_busy_true_nao_avisa(env):
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))
    assert env.api.sent == []


def test_aviso_de_permissao_com_aprovar_negar(env):
    run(env.bot.on_event({"type": "permission", "id": "r1", "name": "Bash", "summary": "npm test", "key": "k1"}))
    m = env.api.sent[-1]
    assert "npm test" in m["text"] and [b["text"] for b in m["buttons"][0]] == ["✅ Aprovar", "🚫 Negar"]
    run(env.bot.handle_update(cb("p:a:r1", text=m["text"])))
    assert ("perm", "r1", True, True) in env.be.calls and "Aprovado" in env.api.edits[-1]
    run(env.bot.handle_update(cb("p:d:r1")))              # segunda vez: já resolvido
    assert "Já tinha sido resolvido" in env.api.edits[-1]


def test_aviso_de_erro_e_nao_duplica_com_done(env):
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k4"}))
    run(env.bot.on_event({"type": "error", "key": "k4", "text": "Erro: falhou feio"}))
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k4"}))
    assert len(env.api.sent) == 1 and "Erro em “blog”" in env.api.sent[0]["text"]


def test_bg_desligado_por_padrao_e_liga_na_config(env):
    ev = {"type": "bg_task", "action": "end", "key": "k2", "task": {"status": "completed", "description": "npm run dev"}}
    run(env.bot.on_event(ev))
    assert env.api.sent == []
    env.store.d["notify"]["bg"] = True
    run(env.bot.on_event(ev))
    assert "Tarefa em segundo plano" in texts(env.api)


def test_avisos_desligados_nao_enviam(env):
    env.store.d["notify"].update(done=False, permission=False, error=False)
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k1"}))
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))
    run(env.bot.on_event({"type": "permission", "id": "r1", "name": "Bash", "summary": "x", "key": "k1"}))
    run(env.bot.on_event({"type": "error", "key": "k1", "text": "x"}))
    assert env.api.sent == []


def test_parar_pelo_bot_nao_gera_aviso_de_terminou(env):
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k1"}))
    run(env.bot.handle_update(msg("/parar lowtax")))
    env.api.sent.clear()
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))
    assert env.api.sent == []


def test_silencio_entre_horarios_segura_e_libera_depois(env):
    env.store.d["quiet"] = {"enabled": True, "start": "23:00", "end": "07:00"}
    env.clock["t"] = time.mktime((2026, 1, 1, 0, 0, 0, 0, 0, 0)) - time.timezone      # 00:00 UTC
    assert env.bot.in_quiet()
    run(env.bot.on_event({"type": "busy", "busy": True, "key": "k1"}))
    run(env.bot.on_event({"type": "busy", "busy": False, "key": "k1"}))
    assert env.api.sent == [] and len(env.bot.held) == 1
    env.clock["t"] += 9 * 3600                                                           # 09:00
    assert not env.bot.in_quiet()
    run(env.bot.flush_held())
    assert "Avisos durante o silêncio (1)" in texts(env.api)


def test_silencio_desligado_ou_janela_no_mesmo_dia(env):
    assert not env.bot.in_quiet()
    env.store.d["quiet"] = {"enabled": True, "start": "13:00", "end": "14:00"}
    env.clock["t"] = time.mktime((2026, 1, 1, 13, 30, 0, 0, 0, 0)) - time.timezone
    assert env.bot.in_quiet()


# ── modelo: validação e provedores ────────────────────────────────────────────────────────
def test_parse_model_reply_valida_ferramenta_e_argumentos():
    assert tg.parse_model_reply('```json\n{"tool":"status","args":{"target":"lowtax","x":"y"}}\n```') == ("status", {"target": "lowtax"})
    for bad in ('{"tool":"bash","args":{"cmd":"rm -rf /"}}', '{"tool":"status","args":{}}', "sem json", '{"tool":"status","args":{"target":"' + "a" * 500 + '"}}', '{"tool":"status","args":[1]}'):
        with pytest.raises(tg.InterpreterError):
            tg.parse_model_reply(bad)


def test_interpreter_usa_cli_haiku_sem_api_key():
    calls = []

    def fake_run(path, text, timeout):
        calls.append((path, text))
        return '{"tool":"list_tabs","args":{}}'
    it = tg.ClaudeInterpreter(lambda: "claude", env={}, run=fake_run)
    assert run(it("quais abas?")) == ("list_tabs", {})
    assert calls[0][0] == "claude" and "quais abas?" in calls[0][1]


def test_interpreter_cai_na_api_se_cli_falhar_e_oculta_a_chave():
    def bad_run(path, text, timeout):
        raise tg.InterpreterError("cli quebrou")
    it = tg.ClaudeInterpreter(lambda: "claude", env={"ANTHROPIC_API_KEY": "sk-ant-SEGREDO"}, run=bad_run,
                              http=lambda k, t, to: '{"tool":"help","args":{}}')
    assert run(it("oi")) == ("help", {})

    def bad_http(k, t, to):
        raise RuntimeError("401 para sk-ant-SEGREDO")
    it = tg.ClaudeInterpreter(lambda: "claude", env={"ANTHROPIC_API_KEY": "sk-ant-SEGREDO"}, run=bad_run, http=bad_http)
    with pytest.raises(tg.InterpreterError) as e:
        run(it("oi"))
    assert "sk-ant-SEGREDO" not in str(e.value)


def test_interpreter_sem_cli_e_sem_chave():
    it = tg.ClaudeInterpreter(lambda: None, env={})
    with pytest.raises(tg.InterpreterError):
        run(it("oi"))


# ── token fora de logs / diagnóstico ──────────────────────────────────────────────────────
def test_token_nunca_aparece_em_erros_log_status_ou_auditoria(env, caplog):
    caplog.set_level(logging.DEBUG)

    def transport(method, params, files, timeout):
        raise RuntimeError(f"HTTPSConnectionPool: https://api.telegram.org/bot{TOKEN}/getUpdates falhou")
    api = tg.TelegramApi(TOKEN, transport=transport)
    with pytest.raises(tg.TgError) as e:
        run(api.get_updates(0))
    assert TOKEN not in str(e.value) and "AAH-segredo" not in str(e.value)

    svc = tg.TelegramService(str(env.dir), env.be, env.model, api_factory=lambda t: api)
    svc.store.d["token"] = TOKEN
    svc.bot = tg.TelegramBot(svc.store, api, env.be, env.model)
    svc.bot.last_error = tg.redact(f"erro com {TOKEN}", TOKEN)
    assert TOKEN not in json.dumps(svc.status()) and "token" not in svc.status()
    svc.store.audit("connected", bot="x", token=TOKEN)
    assert TOKEN not in (env.dir / "orbita_telegram_audit.log").read_text(encoding="utf-8")
    assert TOKEN not in caplog.text


def test_token_so_no_arquivo_do_data_dir(env):
    env.store.save()
    assert TOKEN in (env.dir / "orbita_telegram.json").read_text(encoding="utf-8")
    other = [p for p in env.dir.iterdir() if p.name != "orbita_telegram.json"]
    assert all(TOKEN not in p.read_text(encoding="utf-8", errors="ignore") for p in other)


def test_diagnostico_e_config_do_orbita_nao_vazam_o_token(env, tmp_path, monkeypatch):
    import claude_web as cw
    monkeypatch.setattr(cw.TG.store, "d", {**cw.TG.store.d, "token": TOKEN})
    d = cw._diagnostics_sync()
    assert TOKEN not in json.dumps(d, default=str) and TOKEN not in cw._diagnostics_report(d)


# ── serviço / API do servidor ─────────────────────────────────────────────────────────────
def test_conectar_valida_formato_e_guarda_token(tmp_path):
    be, model = FakeBackend(), FakeModel()
    api = FakeApi()
    svc = tg.TelegramService(str(tmp_path), be, model, api_factory=lambda t: api)

    async def go():
        with pytest.raises(tg.TgError):
            await svc.connect("lixo")
        r = await svc.connect(TOKEN)
        assert r["username"] == "orbita_bot"
        st = svc.status()
        assert st["token_set"] and st["enabled"] and not st["linked"]
        pairing = svc.pair()
        assert len(pairing["code"]) == 6
        api.updates = [msg(f"/vincular {pairing['code']}", chat=ME)]
        for _ in range(100):
            await asyncio.sleep(0.02)
            if svc.status()["linked"]:
                break
        st = svc.status()
        assert st["linked"] and st["connected"] and st["last_contact"]
        await svc.disconnect()
        assert not svc.status()["token_set"]
    run(go())
    assert TOKEN not in (tmp_path / "orbita_telegram.json").read_text(encoding="utf-8")


def test_conflito_409_avisa_uma_instancia_so(tmp_path):
    be, model = FakeBackend(), FakeModel()
    api = FakeApi()
    api.fail = tg.TgError("Conflict: terminated by other getUpdates request", 409)
    store = tg.TgStore(str(tmp_path))
    store.d.update(token=TOKEN, chat_id=ME, enabled=True)
    bot = tg.TelegramBot(store, api, be, model)

    async def go():
        import cw.telegram_bot as m
        orig = asyncio.sleep

        async def fast(s): await orig(0.001)
        m.asyncio.sleep = fast
        try:
            t = asyncio.create_task(bot.run())
            await orig(0.1)
            bot.stop_flag = True
            t.cancel()
        finally:
            m.asyncio.sleep = orig
    run(go())
    assert "só pode ser lido por uma instância" in bot.last_error


def test_token_invalido_para_o_servico(tmp_path):
    api = FakeApi()
    api.fail = tg.TgError("Unauthorized", 401)
    store = tg.TgStore(str(tmp_path))
    store.d.update(token=TOKEN, chat_id=ME, enabled=True)
    bot = tg.TelegramBot(store, api, FakeBackend(), FakeModel())
    run(asyncio.wait_for(bot.run(), 2))
    assert "Token recusado" in bot.last_error and not bot.connected


def test_configuracoes_de_avisos_e_silencio_persistem(tmp_path):
    svc = tg.TelegramService(str(tmp_path), FakeBackend(), FakeModel())
    svc.update_settings({"notify": {"bg": True, "done": False, "hack": True},
                         "quiet": {"enabled": True, "start": "22:30", "end": "99:99"}})
    again = tg.TgStore(str(tmp_path))
    assert again.get("notify") == {"done": False, "permission": True, "error": True, "bg": True}
    assert again.get("quiet") == {"enabled": True, "start": "22:30", "end": "07:00"}


def test_rotas_do_telegram_exigem_autenticacao():
    from starlette.testclient import TestClient
    import claude_web as cw
    c = TestClient(cw.app)
    for path, method in [("/api/telegram/status", "get"), ("/api/telegram/connect", "post"),
                         ("/api/telegram/pair", "post"), ("/api/telegram/unlink", "post"),
                         ("/api/telegram/settings", "post"), ("/api/telegram/disconnect", "post")]:
        r = getattr(c, method)(path)
        assert r.status_code in (401, 403), path


def test_status_pela_api_com_token_nao_expoe_o_segredo(monkeypatch):
    from starlette.testclient import TestClient
    import claude_web as cw
    monkeypatch.setattr(cw.TG.store, "d", {**cw.TG.store.d, "token": TOKEN, "bot_username": "orbita_bot"})
    c = TestClient(cw.app, cookies={"sid": cw.TOKEN})
    r = c.get("/api/telegram/status")
    assert r.status_code == 200 and r.json()["token_set"] is True
    assert TOKEN not in r.text and "AAH-segredo" not in r.text


def test_versao_rc10_e_changelog():
    import os
    import re
    root = os.path.dirname(__file__)
    # a VERSION avança a cada release (rc11, rc12...): aqui só importa que a seção rc10 do CHANGELOG exista
    assert re.match(r"^0\.2\.0-rc\d+$", open(root + "/VERSION", encoding="utf-8").read().strip())
    cl = open(root + "/CHANGELOG.md", encoding="utf-8").read()
    assert len(re.findall(r"^## 0\.2\.0-rc10\s*$", cl, re.M)) == 1
    sec = cl.split("## 0.2.0-rc10")[1]
    for k in ("/vincular", "@BotFather", "orbita_telegram.json", "claude -p --model haiku", "Silêncio entre horários"):
        assert k in sec, k
