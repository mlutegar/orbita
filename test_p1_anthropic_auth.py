# -*- coding: utf-8 -*-
"""Brain-P1 - autenticacao Anthropic (cw/anthropic_auth.py + rotas /api/claude-login/*).

Rodar:  python -m pytest test_p1_anthropic_auth.py -q
Tudo com CLI/rede/processo FALSOS: nenhum teste toca a conta real, faz logout ou chama o modelo.
Matriz: docs/brain/P1_AUTH_TEST_MATRIX.md
"""
import io
import json
import os
import queue
import stat
import subprocess
import sys
import threading
import time

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import anthropic_auth as A
from cw import claude_locator as L

KEY = "sk-ant-api03-ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
KEY2 = "sk-ant-api03-ZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZZ"
URL = "https://claude.ai/oauth/authorize?code=true&client_id=x&state=SEGREDO-DO-STATE"


# ── fakes ───────────────────────────────────────────────────────────────────────────────
class FakeStdin:
    def __init__(self):
        self.data = []

    def write(self, s):
        self.data.append(s)

    def flush(self):
        pass

    def close(self):
        pass


class FakeProc:
    def __init__(self):
        self.q = queue.Queue()
        self.stdin = FakeStdin()
        self.rc = None
        self._ended = threading.Event()
        self.stdout = self._it()

    def _it(self):
        while True:
            x = self.q.get()
            if x is None:
                return
            yield x

    def feed(self, line):
        self.q.put(line + "\n")

    def finish(self, rc=0):
        if self._ended.is_set():
            return
        self.rc = rc
        self.q.put(None)
        self._ended.set()

    def wait(self, timeout=None):
        if not self._ended.wait(timeout):
            raise subprocess.TimeoutExpired("fake", timeout)
        return self.rc

    def poll(self):
        return self.rc if self._ended.is_set() else None

    def terminate(self):
        self.finish(-15)

    def kill(self):
        self.finish(-9)


class Spawner:
    def __init__(self):
        self.procs, self.calls = [], []

    def __call__(self, cmd, **kw):
        p = FakeProc()
        self.procs.append(p)
        self.calls.append((cmd, kw))
        return p


def wait_for(fn, t=3.0):
    end = time.time() + t
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.01)
    raise AssertionError("condicao nao ocorreu a tempo")


def new_mgr(verify=None, on_success=None, timeout=30, popen=None):
    sp = popen or Spawner()
    return A.LoginManager(popen=sp, verify=verify or (lambda: {"logged_in": True}), on_success=on_success,
                          timeout=timeout), sp


def posix_store(d):
    return A.SecretStore(str(d), platform="linux")


def win_store(d):
    # DPAPI falsa e reversivel: testa a logica de arquivos do Windows em qualquer SO
    return A.SecretStore(str(d), platform="win32", protect=lambda b: b[::-1], unprotect=lambda b: b[::-1])


def auth(d, environ=None, store=None, now=lambda: 1000.0):
    return A.AnthropicAuth(str(d), environ={} if environ is None else environ,
                           store=store or posix_store(d), now=now)


def status(logged, method="claude.ai", **info):
    return lambda env: {"logged_in": logged, "method": method, "error": "" if logged is not None else "sem resposta",
                        "info": {"authMethod": method, **info}}


# ═══ 1. politica de ambiente / precedencia (sem fallback silencioso) ═════════════════════
def test_build_env_assinatura_remove_api_key_e_token_sem_mutar_a_base():
    base = {"ANTHROPIC_API_KEY": KEY, "ANTHROPIC_AUTH_TOKEN": "tok", "PATH": "/bin", "OPENAI_API_KEY": "o"}
    env = A.build_env(base, A.METHOD_CLAUDE_AI, api_key=KEY2)
    assert "ANTHROPIC_API_KEY" not in env and "ANTHROPIC_AUTH_TOKEN" not in env
    assert env["PATH"] == "/bin" and env["OPENAI_API_KEY"] == "o"
    assert base["ANTHROPIC_API_KEY"] == KEY                      # a base do usuario nao foi tocada


def test_build_env_api_key_usa_so_a_salva_e_tira_o_token():
    env = A.build_env({"ANTHROPIC_AUTH_TOKEN": "tok", "ANTHROPIC_API_KEY": "velha"}, A.METHOD_API_KEY, KEY)
    assert env["ANTHROPIC_API_KEY"] == KEY and "ANTHROPIC_AUTH_TOKEN" not in env


def test_env_overrides_do_sdk_anulam_credenciais_do_outro_metodo():
    assert A.env_overrides(A.METHOD_CLAUDE_AI, KEY) == {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": ""}
    assert A.env_overrides(A.METHOD_API_KEY, KEY) == {"ANTHROPIC_API_KEY": KEY, "ANTHROPIC_AUTH_TOKEN": ""}
    assert A.env_overrides(A.METHOD_API_KEY, "")["ANTHROPIC_API_KEY"] == ""      # sem chave: nada


def test_assinatura_com_api_key_no_ambiente_nao_fatura_calado(tmp_path):
    a = auth(tmp_path, environ={"ANTHROPIC_API_KEY": KEY})
    a.set_method(A.METHOD_CLAUDE_AI)
    assert a.sdk_env()["ANTHROPIC_API_KEY"] == ""
    assert "ANTHROPIC_API_KEY" not in a.env_for()
    r = a.resolve(status(True), "/x/claude")
    assert r["effective_method"] == "claude_ai"
    assert any(d["code"] == "env_credential_ignored" for d in r["divergences"])
    assert r["state"] == "divergent"                              # avisa, nao esconde


@pytest.mark.parametrize("cfg,has_key,logged,esperado", [
    ("api_key", True, True, ("api_key", "configurado")),           # explicito vence
    ("claude_ai", True, False, ("claude_ai", "configurado")),
    (None, True, False, ("api_key", "inferido")),                  # so ha chave e CLI diz "sem login"
    (None, True, True, ("claude_ai", "padrao")),                   # login ativo + chave = assinatura
    (None, True, None, ("claude_ai", "padrao")),                   # inconclusivo nunca vira API faturada
    (None, False, False, ("claude_ai", "padrao")),
])
def test_decide_method(cfg, has_key, logged, esperado):
    assert A.decide_method(cfg, has_key, logged) == esperado


def test_apply_sem_metodo_salvo_com_chave_e_cli_logado_fica_na_assinatura(tmp_path):
    a = auth(tmp_path, environ={"ANTHROPIC_API_KEY": KEY})
    assert a.apply(status(True)) == ("claude_ai", "padrao")
    assert a.sdk_env()["ANTHROPIC_API_KEY"] == ""
    assert auth(tmp_path, environ={"ANTHROPIC_API_KEY": KEY}).apply(status(False)) == ("api_key", "inferido")
    assert auth(tmp_path, environ={"ANTHROPIC_API_KEY": KEY}).apply(lambda e: 1 / 0) == ("claude_ai", "padrao")


def test_apply_nao_mexe_em_os_environ_do_processo(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    a = A.AnthropicAuth(str(tmp_path), store=posix_store(tmp_path))
    a.set_method(A.METHOD_CLAUDE_AI)
    assert os.environ["ANTHROPIC_API_KEY"] == KEY                  # terminais/projetos do usuario intactos


def test_sdk_e_subprocessos_usam_o_mesmo_ambiente_decidido(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "ANTH", auth(tmp_path, environ={"ANTHROPIC_API_KEY": KEY, "ANTHROPIC_AUTH_TOKEN": "t"}))
    cw.ANTH.set_method(A.METHOD_CLAUDE_AI)
    assert cw._sdk_kwargs()["env"] == {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": ""}
    assert "ANTHROPIC_API_KEY" not in cw._claude_env() and "ANTHROPIC_AUTH_TOKEN" not in cw._claude_env()


def test_todo_subprocesso_claude_do_servidor_recebe_o_ambiente_central():
    src = open(os.path.join(os.path.dirname(cw.__file__), "claude_web.py"), encoding="utf-8").read()
    assert src.count("env=_claude_env(),") >= 5                    # gateway x2, imagem, melhorar prompt, /usage
    assert src.count("**_sdk_kwargs()") >= 5 and "ClaudeAgentOptions(cwd=cwd, **_cli_kwargs()," not in src
    assert '"--console"' not in src                                 # o login da assinatura nao e' o do Console


def test_telegram_nao_cai_na_api_faturada_quando_o_metodo_e_assinatura():
    from cw import telegram_bot as tg
    env_assinatura = A.build_env({"ANTHROPIC_API_KEY": KEY}, A.METHOD_CLAUDE_AI)
    chamadas = []

    def run(path, text, timeout, *a):
        raise RuntimeError("cli falhou")
    interp = tg.ClaudeInterpreter(lambda: "/x/claude", run=run,
                                  http=lambda *a: chamadas.append(a) or "{}", env_fn=lambda: env_assinatura)
    import asyncio
    with pytest.raises(tg.InterpreterError):
        asyncio.run(interp("oi"))
    assert chamadas == []                                          # nenhuma chamada paga
    interp2 = tg.ClaudeInterpreter(lambda: "/x/claude", run=run, http=lambda *a: chamadas.append(a) or '{"tool":"x"}',
                                   env_fn=lambda: A.build_env({}, A.METHOD_API_KEY, KEY))
    try:
        asyncio.run(interp2("oi"))
    except tg.InterpreterError:
        pass
    assert len(chamadas) == 1 and chamadas[0][0] == KEY             # com metodo API key (explicito) usa a chave


# ═══ 2. API key: validacao sem falhar em aberto ═══════════════════════════════════════════
@pytest.mark.parametrize("http,esperado", [
    (lambda k: 200, "valid"), (lambda k: 401, "invalid"), (lambda k: 403, "invalid"),
    (lambda k: 429, "rate_limited"), (lambda k: 500, "provider_error"), (lambda k: 529, "provider_error"),
    (lambda k: 418, "inconclusive"), (lambda k: (_ for _ in ()).throw(OSError("rede")), "network_error"),
    (lambda k: (_ for _ in ()).throw(RuntimeError(k)), "inconclusive"),
])
def test_validate_api_key_classifica(http, esperado):
    assert A.validate_api_key(KEY, http=http)["status"] == esperado


def test_validate_api_key_formato_ruim_nem_chama_a_rede():
    chamou = []
    assert A.validate_api_key("sk-qualquer", http=lambda k: chamou.append(1))["status"] == "bad_format"
    assert A.validate_api_key("", http=lambda k: chamou.append(1))["status"] == "bad_format"
    assert chamou == []


@pytest.mark.parametrize("http", [lambda k: 401, lambda k: 429, lambda k: 503,
                                  lambda k: (_ for _ in ()).throw(OSError("x"))])
def test_falha_de_validacao_preserva_a_chave_e_o_metodo_anteriores(tmp_path, http):
    a = auth(tmp_path)
    assert a.set_api_key(KEY, http=lambda k: 200)["saved"] is True
    a.set_method(A.METHOD_CLAUDE_AI)
    r = a.set_api_key(KEY2, http=http)
    assert r["saved"] is False and r["status"] != "valid"
    assert a.store.load()[0] == KEY                                 # a anterior continua
    assert a.configured_method() == A.METHOD_CLAUDE_AI              # metodo nao foi trocado


def test_chave_valida_e_salva_ativa_o_metodo_e_persiste_apos_reinicio(tmp_path):
    a = auth(tmp_path)
    r = a.set_api_key(KEY, http=lambda k: 200)
    assert r == {"saved": True, "status": "valid", "backend": "arquivo-0600"}
    assert a.effective == ("api_key", "configurado") and a.sdk_env()["ANTHROPIC_API_KEY"] == KEY
    b = auth(tmp_path)                                              # "reinicia" o Orbita: instancia nova, mesmo disco
    assert b.apply() == ("api_key", "configurado") and b.api_key() == (KEY, "arquivo-0600")
    assert A.AnthropicAuth(str(tmp_path), environ={}).configured_method() == "api_key"


def test_remover_chave_apaga_so_a_do_orbita_e_volta_para_assinatura(tmp_path):
    a = auth(tmp_path, environ={})
    a.set_api_key(KEY, http=lambda k: 200)
    assert a.remove_api_key() == {"removed": True}
    assert a.api_key() == ("", "") and a.configured_method() is None and a.effective[0] == "claude_ai"
    assert a.remove_api_key() == {"removed": False}


def test_chave_do_ambiente_externo_e_usada_so_no_metodo_api_key(tmp_path):
    a = auth(tmp_path, environ={"ANTHROPIC_API_KEY": KEY})
    assert a.api_key() == (KEY, "variavel-de-ambiente")
    a.set_method(A.METHOD_API_KEY)
    assert a.sdk_env()["ANTHROPIC_API_KEY"] == KEY


# ═══ 3. armazenamento (Windows x Linux/macOS) ════════════════════════════════════════════
def test_store_windows_nao_grava_texto_puro_e_nao_apaga_o_legado_sozinho(tmp_path):
    legado = tmp_path / ".anthropic_api_key"
    legado.write_text(KEY)
    s = win_store(tmp_path)
    assert s.load() == (KEY, "arquivo-legado-texto-puro")           # le (nao-destrutivo), nao migra sozinho
    assert legado.exists()
    assert s.save(KEY2) == "dpapi"
    assert not legado.exists()                                      # substituicao EXPLICITA pelo usuario
    assert KEY2.encode() not in (tmp_path / ".anthropic_api_key.dpapi").read_bytes()
    assert s.load() == (KEY2, "dpapi") and s.backend == "dpapi"


def test_store_windows_falha_de_roundtrip_preserva_a_anterior(tmp_path):
    s = win_store(tmp_path)
    s.save(KEY)
    ruim = A.SecretStore(str(tmp_path), platform="win32", protect=lambda b: b[::-1], unprotect=lambda b: b"outra")
    with pytest.raises(OSError):
        ruim.save(KEY2)
    assert s.load()[0] == KEY and not (tmp_path / ".anthropic_api_key.dpapi.tmp").exists()


def test_docker_legado_em_outra_pasta_e_lido_e_a_nova_chave_vai_para_o_volume(tmp_path):
    """Docker: o Orbita antigo gravava em /app (efemero); o volume persistente e' /app/data."""
    app, vol = tmp_path / "app", tmp_path / "data"
    app.mkdir(); vol.mkdir()
    (app / ".anthropic_api_key").write_text(KEY)
    s = A.SecretStore(str(vol), platform="linux", legacy_dir=str(app))
    assert s.load() == (KEY, "arquivo-0600")                      # le o legado (nao-destrutivo)
    s.save(KEY2)
    assert (vol / ".anthropic_api_key").read_text() == KEY2 and (app / ".anthropic_api_key").read_text() == KEY
    assert s.load()[0] == KEY2                                    # a do volume vence
    assert s.remove() is True and not (app / ".anthropic_api_key").exists() and s.load() == ("", "")


@pytest.mark.skipif(sys.platform == "win32", reason="modo 0600 so existe em POSIX")
def test_store_posix_arquivo_0600(tmp_path):
    s = posix_store(tmp_path)
    s.save(KEY)
    assert stat.S_IMODE(os.stat(tmp_path / ".anthropic_api_key").st_mode) == 0o600
    assert s.backend == "arquivo-0600"


def test_store_posix_roundtrip_e_remocao(tmp_path):
    s = posix_store(tmp_path)
    assert s.load() == ("", "")
    s.save(KEY)
    assert s.load()[0] == KEY and s.remove() is True and s.load() == ("", "")


@pytest.mark.skipif(sys.platform != "win32", reason="DPAPI real so no Windows")
def test_dpapi_real_roundtrip(tmp_path):
    s = A.SecretStore(str(tmp_path))
    s.save(KEY)
    raw = (tmp_path / ".anthropic_api_key.dpapi").read_bytes()
    assert KEY.encode() not in raw and KEY.encode() not in __import__("base64").b64decode(raw)
    assert s.load() == (KEY, "dpapi")


# ═══ 4. resolucao do estado ══════════════════════════════════════════════════════════════
def test_ausencia_de_autenticacao(tmp_path):
    r = auth(tmp_path).resolve(status(False, method="none"), "/x/claude")
    assert r["state"] == "not_configured" and r["logged_in"] is False and r["operational"] == {"known": False}


def test_autenticacao_valida_mascara_o_email_e_identifica_a_origem(tmp_path):
    a = auth(tmp_path)
    a.set_method(A.METHOD_CLAUDE_AI)
    r = a.resolve(status(True, email="maria@exemplo.com", subscriptionType="max",
                         configDirectory=os.path.join(a.home, ".claude")), "/x/claude")
    assert r["state"] == "authenticated" and r["account"] == "m***@exemplo.com" and r["plan"] == "max"
    assert r["shared_profile"] is True and r["configured_method"] == "claude_ai"
    assert "maria@exemplo.com" not in json.dumps(r)


def test_perfil_dedicado_do_docker_nao_e_compartilhado(tmp_path):
    a = auth(tmp_path, environ={"CLAUDE_CONFIG_DIR": "/home/orbita/.claude"})
    r = a.resolve(status(True, configDirectory="/home/orbita/.claude"), "/x/claude")
    assert r["shared_profile"] is False


def test_sessao_invalida_e_sessao_expirada(tmp_path):
    a = auth(tmp_path)
    a.set_method(A.METHOD_CLAUDE_AI)
    assert a.resolve(status(False), "/x/claude")["state"] == "disconnected"
    a.mark_authenticated()
    assert a.resolve(status(False), "/x/claude")["state"] == "session_expired"


def test_saida_do_cli_ilegivel_e_inconclusivo_nunca_deslogado(tmp_path):
    r = auth(tmp_path).resolve(status(None), "/x/claude")
    assert r["state"] == "inconclusive" and r["logged_in"] is None


def test_sem_cli_e_erro(tmp_path):
    assert auth(tmp_path).resolve(status(True), "")["state"] == "error"


def test_metodo_configurado_diferente_do_efetivo_e_divergencia(tmp_path):
    a = auth(tmp_path)
    a.set_method(A.METHOD_CLAUDE_AI)
    r = a.resolve(status(True, method="api_key"), "/x/claude")       # CLI usa chave, usuario escolheu assinatura
    assert r["state"] == "divergent" and r["divergences"][0]["code"] == "method_mismatch"


def test_credencial_em_disco_nao_vira_operacional(tmp_path):
    a = auth(tmp_path)
    a.set_api_key(KEY, http=lambda k: 200)
    r = a.resolve(status(True, method="api_key"), "/x/claude")
    assert r["api_key_available"] and r["operational"] == {"known": False} and r["billing_warning"] is True


def test_visao_publica_esconde_conta_caminho_e_origem(tmp_path):
    a = auth(tmp_path)
    r = a.resolve(status(True, email="a@b.com"), "/x/claude", include_private=False)
    for k in ("account", "cli_path", "config_dir", "api_key_source", "plan"):
        assert k not in r


def test_estado_do_cli_externo_x_embutido(tmp_path, monkeypatch):
    """CLI das sessoes (SDK) != CLI do PATH: o painel consulta o das sessoes e mostra o outro."""
    monkeypatch.setattr(cw, "ANTH", auth(tmp_path))
    monkeypatch.setattr(cw, "_session_cli", lambda: ("/sdk/claude", "sdk-embutido"))
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: {"path": "/usr/bin/claude", "source": "path"})
    monkeypatch.setattr(cw, "_cli_version", lambda p: {"/sdk/claude": "2.1.165", "/usr/bin/claude": "2.1.337"}[p])
    vistos = []
    monkeypatch.setattr(L, "auth_status", lambda path, *a, **k: vistos.append(path) or
                        {"logged_in": True, "method": "claude.ai", "error": "", "info": {}})
    r = cw._resolve_sync(True)
    assert vistos == ["/sdk/claude"] and r["cli"]["origin"] == "sdk-embutido"
    assert r["cli"]["external_path"] == "/usr/bin/claude" and r["cli"]["external_version"] == "2.1.337"


# ═══ 5. LoginManager ═════════════════════════════════════════════════════════════════════
def iniciar(m, owner=1):
    return m.start(owner, ["claude", "auth", "login", "--claudeai"], {"X": "1"})


def test_login_sucesso_so_com_exit_zero_e_status_verificado(tmp_path):
    ok = []
    m, sp = new_mgr(on_success=lambda: ok.append(1))
    v = iniciar(m)
    assert v["state"] == "starting"
    sp.procs[0].feed("Opening browser to sign in…")
    sp.procs[0].feed(URL)
    wait_for(lambda: m.view(1)["state"] == "awaiting_browser")
    assert m.view(1)["url"] == URL
    sid = m.view(1)["session_id"]
    assert m.submit_code(1, sid, "abcDEF123-xyz_9") == "ok"
    assert sp.procs[0].stdin.data == ["abcDEF123-xyz_9\n"]
    assert m.view(1)["state"] == "authenticating"
    sp.procs[0].finish(0)
    wait_for(lambda: m.view(1)["state"] == "success")
    assert ok == [1] and m.view(1)["active"] is False


def test_palavra_de_sucesso_na_saida_nao_basta(tmp_path):
    m, sp = new_mgr()
    iniciar(m)
    sp.procs[0].feed("Login successful! You are now logged in")        # texto enganoso
    sp.procs[0].finish(1)                                              # mas o CLI saiu com erro
    wait_for(lambda: m.view(1)["state"] == "failed")
    assert "código 1" in m.view(1)["error"]


@pytest.mark.parametrize("verify,msg", [(lambda: {"logged_in": False}, "não mostra"),
                                        (lambda: {"logged_in": None}, "não foi possível confirmar"),
                                        (lambda: 1 / 0, "não foi possível confirmar")])
def test_exit_zero_sem_confirmacao_do_status_e_falha(verify, msg):
    ok = []
    m, sp = new_mgr(verify=verify, on_success=lambda: ok.append(1))
    iniciar(m)
    sp.procs[0].finish(0)
    wait_for(lambda: m.view(1)["state"] == "failed")
    assert msg in m.view(1)["error"] and ok == []


def test_processo_morre_inesperadamente():
    m, sp = new_mgr()
    iniciar(m)
    sp.procs[0].finish(-9)
    wait_for(lambda: m.view(1)["state"] == "failed")
    assert m.view(1)["active"] is False


def test_cancelar_mata_o_processo_e_libera_nova_tentativa():
    m, sp = new_mgr()
    sid = iniciar(m)["session_id"]
    assert m.cancel(1, sid) == "ok"
    assert m.view(1)["state"] == "cancelled" and sp.procs[0].poll() == -15
    iniciar(m)                                                         # libera: nova sessao sobe
    assert len(sp.procs) == 2


def test_timeout_encerra_o_processo():
    m, sp = new_mgr(timeout=0.15)
    iniciar(m)
    wait_for(lambda: m.view(1)["state"] == "timeout")
    assert sp.procs[0].poll() == -15 and "Tempo esgotado" in m.view(1)["error"]


def test_autenticacoes_concorrentes_so_uma_por_vez_e_sem_vazar_a_url():
    m, sp = new_mgr()
    iniciar(m, owner=1)
    sp.procs[0].feed(URL)
    wait_for(lambda: m.view(1)["state"] == "awaiting_browser")
    with pytest.raises(A.Busy):
        iniciar(m, owner=2)
    outro = m.view(2)
    assert outro["state"] == "busy_other" and outro["url"] is None and outro["session_id"] is None
    assert "SEGREDO" not in json.dumps(outro)
    assert iniciar(m, owner=1)["session_id"] == m.view(1)["session_id"] and len(sp.procs) == 1   # mesma sessao
    sid = m.view(1)["session_id"]
    assert m.cancel(2, sid) == "forbidden" and m.submit_code(2, sid, "abcdefgh12") == "forbidden"
    assert m.cancel(1, "id-errado") == "no_session"


def test_codigo_validacao_e_uso_unico():
    m, sp = new_mgr()
    sid = iniciar(m)["session_id"]
    assert m.submit_code(1, sid, "abcdefgh12") == "not_ready"          # ainda sem URL
    sp.procs[0].feed(URL)
    wait_for(lambda: m.view(1)["url"])
    for ruim in ("curto", "com espaco no meio", "x;rm -rf /", "a" * 600, "linha\nnova", ""):
        assert m.submit_code(1, sid, ruim) == "bad_code"
    assert m.submit_code(1, "outra-sessao", "abcdefgh12") == "no_session"
    assert m.submit_code(1, sid, "abcdefgh12") == "ok"
    assert m.submit_code(1, sid, "abcdefgh12") == "already_sent"       # sessao nao e' reutilizavel
    assert sp.procs[0].stdin.data == ["abcdefgh12\n"]


def test_so_aceita_url_de_host_oficial():
    assert A.official_url("visit https://claude.ai/oauth/authorize?x=1") == "https://claude.ai/oauth/authorize?x=1"
    assert A.official_url("https://console.anthropic.com/oauth") == "https://console.anthropic.com/oauth"
    assert A.official_url("https://claude.ai.evil.com/x") is None
    assert A.official_url("https://evil.com/?u=https://claude.ai/x") is None
    assert A.official_url("http://claude.ai/x") is None
    m, sp = new_mgr()
    iniciar(m)
    sp.procs[0].feed("https://evil.example/phishing")
    sp.procs[0].feed(URL)
    wait_for(lambda: m.view(1)["url"])
    assert m.view(1)["url"] == URL


def test_login_nao_registra_url_nem_codigo_em_log(caplog):
    caplog.set_level("DEBUG")
    m, sp = new_mgr()
    sid = iniciar(m)["session_id"]
    sp.procs[0].feed(URL)
    wait_for(lambda: m.view(1)["url"])
    m.submit_code(1, sid, "CODIGO-SECRETO-123")
    sp.procs[0].finish(0)
    wait_for(lambda: not m.view(1)["active"])
    assert "SEGREDO" not in caplog.text and "CODIGO-SECRETO" not in caplog.text


def test_shutdown_cancela_login_pendente_reinicio_do_backend():
    m, sp = new_mgr()
    iniciar(m)
    m.shutdown()
    assert sp.procs[0].poll() == -15 and m.view(1)["state"] == "cancelled"
    novo, _ = new_mgr()                                                # backend reiniciado: sem sessao herdada
    assert novo.view(1) == {"active": False, "state": "idle"}


def test_login_usa_o_ambiente_e_o_comando_passados(tmp_path):
    m, sp = new_mgr()
    m.start(1, ["/x/claude", "auth", "login", "--claudeai"], {"SO": "isto"})
    cmd, kw = sp.calls[0]
    assert cmd[-1] == "--claudeai" and kw["env"] == {"SO": "isto"} and kw["stdin"] == subprocess.PIPE


# ═══ 6. rotas: autorizacao, CSRF, fluxo, segredos ════════════════════════════════════════
@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    a = auth(tmp_path, environ={"ANTHROPIC_API_KEY": KEY})
    monkeypatch.setattr(cw, "ANTH", a)
    sp = Spawner()
    mgr = A.LoginManager(popen=sp, verify=lambda: {"logged_in": True}, on_success=cw._login_success, timeout=30)
    monkeypatch.setattr(cw, "LOGIN", mgr)
    monkeypatch.setattr(cw, "_session_cli", lambda: ("/fake/claude", "externo"))
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: {"path": "/fake/claude", "source": "path"})
    monkeypatch.setattr(cw, "_cli_version", lambda p: "2.1.337")
    estado = {"logged_in": True, "method": "claude.ai", "info": {"email": "dono@exemplo.com", "subscriptionType": "max"}}
    monkeypatch.setattr(L, "auth_status", lambda path, *a, **k: {"error": "", **estado})
    users = {"u": None}

    async def fake_user(request):
        return users["u"] if users["u"] is not None else {"id": 0, "email": "local", "name": "Admin", "is_admin": True}
    monkeypatch.setattr(cw, "get_request_user", fake_user)

    def client(ip="127.0.0.1", user=None, origin=None):
        users["u"] = user
        async def app(scope, receive, send):
            if scope["type"] in ("http", "websocket"):
                scope = {**scope, "client": (ip, 50000)}
            await cw.app(scope, receive, send)
        c = TestClient(app, base_url="http://testserver")
        c.cookies.set("sid", cw.TOKEN)
        if origin:
            c.headers["origin"] = origin
        return c
    return client, a, sp, mgr, estado, tmp_path


COMUM = {"id": 7, "email": "u@x.com", "name": "U", "is_admin": False}
ADMIN2 = {"id": 9, "email": "a2@x.com", "name": "A2", "is_admin": True}
POSTS = [("/api/claude-login/start", {"kind": "login"}), ("/api/claude-login/submit-code", {"session_id": "x", "code": "abcdefgh12"}),
         ("/api/claude-login/cancel", {}), ("/api/claude-login/logout", {"confirm": True}),
         ("/api/claude-login/set-method", {"method": "api_key"}), ("/api/claude-login/set-key", {"api_key": KEY2}),
         ("/api/claude-login/remove-key", {"confirm": True}), ("/api/claude-login/probe", {"confirm_cost": True})]


@pytest.mark.parametrize("rota,corpo", POSTS)
def test_usuario_comum_nao_altera_a_autenticacao_global(web, rota, corpo):
    client, a, *_ = web
    r = client(user=COMUM).post(rota, json=corpo)
    assert r.status_code == 403 and r.json()["code"] == "admin_only"
    assert a.configured_method() is None and a.store.load()[0] == ""            # nada mudou


def test_usuario_comum_ve_o_estado_mas_nao_a_conta(web):
    client, *_ = web
    d = client(user=COMUM).get("/api/claude-login/check").json()
    assert d["state"] in ("authenticated", "divergent") and d["is_admin"] is False
    for k in ("account", "path", "cli", "config_dir", "api_key_source", "plan"):
        assert not d.get(k)
    assert "dono@exemplo.com" not in json.dumps(d) and "d***" not in json.dumps(d)


def test_admin_ve_conta_mascarada_e_origem(web):
    client, *_ = web
    d = client().get("/api/claude-login/check").json()
    assert d["is_admin"] is True and d["account"] == "d***@exemplo.com" and d["plan"] == "max"
    assert d["cli"]["path"] == "/fake/claude" and d["found"] is True and d["path"] == "/fake/claude"
    assert KEY not in json.dumps(d)


def test_sem_autenticacao_do_orbita_nenhuma_rota_responde(web, monkeypatch):
    client, *_ = web
    c = client()
    c.cookies.clear()
    async def nobody(request):
        return None
    monkeypatch.setattr(cw, "get_request_user", nobody)
    assert c.get("/api/claude-login/check").status_code in (401, 403)
    for rota, corpo in POSTS:
        assert c.post(rota, json=corpo).status_code in (401, 403)


def test_csrf_origem_diferente_e_bloqueada_nas_rotas_mutaveis(web):
    client, a, *_ = web
    for rota, corpo in POSTS:
        r = client(origin="https://site-malicioso.example").post(rota, json=corpo)
        assert r.status_code == 403 and r.json()["code"] == "bad_origin"
    ok = client(origin="http://testserver").post("/api/claude-login/set-method", json={"method": "claude_ai"})
    assert ok.status_code == 200


def test_iniciar_login_usa_claudeai_e_ambiente_sem_api_key(web):
    client, a, sp, mgr, *_ = web
    r = client().post("/api/claude-login/start", json={"kind": "login"})
    assert r.status_code == 200 and r.json()["state"] in ("starting", "awaiting_browser")
    cmd, kw = sp.calls[0]
    assert cmd == ["/fake/claude", "auth", "login", "--claudeai"]
    assert "ANTHROPIC_API_KEY" not in kw["env"] and "ANTHROPIC_AUTH_TOKEN" not in kw["env"]


def test_trocar_conta_exige_confirmacao_e_nao_faz_logout(web, monkeypatch):
    client, a, sp, *_ = web
    rodou = []
    monkeypatch.setattr(cw.subprocess, "run", lambda *x, **k: rodou.append(x))
    r = client().post("/api/claude-login/start", json={"kind": "switch"})
    assert r.status_code == 400 and r.json()["code"] == "needs_confirmation" and not sp.calls
    r = client().post("/api/claude-login/start", json={"kind": "switch", "confirm": True})
    assert r.status_code == 200 and r.json()["kind"] == "switch"
    assert sp.calls[0][0][1:3] == ["auth", "login"] and rodou == []      # reautentica; nenhum "auth logout"


def test_fluxo_remoto_ip_de_celular_recebe_a_url_para_abrir_no_proprio_navegador(web):
    client, a, sp, *_ = web
    c = client(ip="100.64.0.9")
    assert c.post("/api/claude-login/start", json={"kind": "login"}).status_code == 200
    sp.procs[0].feed(URL)
    d = wait_for(lambda: (lambda x: x if x.get("url") else None)(c.get("/api/claude-login/state").json()))
    assert d["url"] == URL and d["state"] == "awaiting_browser"


def test_fluxo_completo_define_o_metodo_e_atualiza_o_status(web):
    client, a, sp, mgr, estado, _ = web
    c = client()
    c.post("/api/claude-login/start", json={"kind": "login"})
    sp.procs[0].feed(URL)
    sid = wait_for(lambda: c.get("/api/claude-login/state").json().get("session_id"))
    wait_for(lambda: c.get("/api/claude-login/state").json().get("url"))
    assert c.post("/api/claude-login/submit-code", json={"session_id": sid, "code": "abcdefgh12"}).status_code == 200
    sp.procs[0].finish(0)
    wait_for(lambda: c.get("/api/claude-login/state").json()["state"] == "success")
    assert a.configured_method() == "claude_ai" and a.load_config()["last_authenticated_at"] == 1000
    d = c.get("/api/claude-login/check").json()
    assert d["state"] in ("authenticated", "divergent") and d["configured_method"] == "claude_ai"


def test_segunda_autenticacao_de_outro_usuario_recebe_409_e_nao_ve_a_url(web):
    client, a, sp, *_ = web
    client().post("/api/claude-login/start", json={"kind": "login"})
    sp.procs[0].feed(URL)
    wait_for(lambda: client().get("/api/claude-login/state").json().get("url"))
    c2 = client(user=ADMIN2)
    r = c2.post("/api/claude-login/start", json={"kind": "login"})
    assert r.status_code == 409 and r.json()["code"] == "busy"
    s = c2.get("/api/claude-login/state")
    assert s.json()["state"] == "busy_other" and "SEGREDO" not in s.text
    assert c2.post("/api/claude-login/cancel", json={"session_id": "x"}).json()["cancelled"] is False
    assert "SEGREDO" not in c2.get("/api/claude-login/check").text


def test_cancelar_pela_rota(web):
    client, a, sp, *_ = web
    c = client()
    sid = c.post("/api/claude-login/start", json={"kind": "login"}).json()["session_id"]
    assert c.post("/api/claude-login/cancel", json={"session_id": sid}).json() == {"ok": True, "cancelled": True}
    assert c.get("/api/claude-login/state").json()["state"] == "cancelled"


def test_logout_exige_confirmacao_e_so_roda_com_ambiente_sem_api_key(web, monkeypatch):
    client, a, *_ = web
    rodou = []

    class R:
        returncode = 0
    monkeypatch.setattr(cw.subprocess, "run", lambda cmd, **k: rodou.append((cmd, k)) or R())
    assert client().post("/api/claude-login/logout", json={}).status_code == 400 and rodou == []
    assert client().post("/api/claude-login/logout", json={"confirm": True}).status_code == 200
    cmd, kw = rodou[0]
    assert cmd == ["/fake/claude", "auth", "logout"] and "ANTHROPIC_API_KEY" not in kw["env"]


def test_logout_bloqueado_durante_login_em_andamento(web, monkeypatch):
    client, *_ = web
    client().post("/api/claude-login/start", json={"kind": "login"})
    assert client().post("/api/claude-login/logout", json={"confirm": True}).status_code == 409


def test_set_key_invalida_nao_falha_em_aberto(web, monkeypatch):
    client, a, *_ = web
    a.set_api_key(KEY, http=lambda k: 200)
    casos = {"invalid": 400, "rate_limited": 429, "provider_error": 502, "network_error": 503,
             "inconclusive": 502, "bad_format": 400}
    for st, code in casos.items():
        monkeypatch.setattr(A, "validate_api_key", lambda key, http=None, _s=st: {"status": _s})
        r = client().post("/api/claude-login/set-key", json={"api_key": KEY2})
        assert r.status_code == code and r.json()["ok"] is False and r.json()["kept_previous"] is True
        assert KEY2 not in r.text
    assert a.store.load()[0] == KEY                                    # continua a antiga


def test_set_key_valida_salva_sem_vazar_a_chave(web, monkeypatch, caplog):
    caplog.set_level("DEBUG")
    client, a, *_ = web
    monkeypatch.setattr(A, "validate_api_key", lambda key, http=None: {"status": "valid", "http": 200})
    r = client().post("/api/claude-login/set-key", json={"api_key": KEY2})
    assert r.status_code == 200 and r.json()["ok"] is True and "cobrado" in r.json()["billing_warning"]
    assert KEY2 not in r.text and KEY2 not in caplog.text
    assert a.effective == ("api_key", "configurado") and a.store.load()[0] == KEY2
    chk = client().get("/api/claude-login/check")
    assert KEY2 not in chk.text and chk.json()["billing_warning"] is True


def test_set_method_api_key_sem_chave_salva_e_recusado(web):
    client, a, *_ = web
    a.environ.pop("ANTHROPIC_API_KEY")
    r = client().post("/api/claude-login/set-method", json={"method": "api_key"})
    assert r.status_code == 409 and r.json()["code"] == "no_key"
    assert client().post("/api/claude-login/set-method", json={"method": "xyz"}).status_code == 400


def test_remover_chave_exige_confirmacao(web):
    client, a, *_ = web
    a.set_api_key(KEY, http=lambda k: 200)
    assert client().post("/api/claude-login/remove-key", json={}).status_code == 400
    assert a.store.load()[0] == KEY
    r = client().post("/api/claude-login/remove-key", json={"confirm": True})
    assert r.json()["removed"] is True and r.json()["effective_method"] == "claude_ai"


def test_chamada_real_so_com_autorizacao_explicita_de_custo(web, monkeypatch):
    client, a, *_ = web
    chamadas = []

    class R:
        returncode, stdout, stderr = 0, '{"result":"ok","is_error":false}', ""
    monkeypatch.setattr(A.subprocess, "run", lambda cmd, **k: chamadas.append((cmd, k)) or R())
    assert client().post("/api/claude-login/probe", json={}).status_code == 400 and chamadas == []
    d = client().post("/api/claude-login/probe", json={"confirm_cost": True}).json()
    assert d["operational"]["ok"] is True and len(chamadas) == 1
    assert "ANTHROPIC_API_KEY" not in chamadas[0][1]["env"]
    assert client().get("/api/claude-login/check").json()["operational"]["ok"] is True


@pytest.mark.parametrize("saida,kind", [("rate limit exceeded", "limit"), ("Invalid API key", "auth"),
                                        ("getaddrinfo ENOTFOUND", "network"), ("falha estranha", "error")])
def test_probe_classifica_limite_auth_rede(saida, kind):
    class R:
        returncode, stdout, stderr = 1, "", saida
    assert A.probe_model("/x", {}, run=lambda *a, **k: R())["kind"] == kind


def test_check_com_cli_inexistente_orienta_a_instalar(web, monkeypatch):
    client, *_ = web
    monkeypatch.setattr(cw, "_session_cli", lambda: ("", ""))
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: None)
    d = client().get("/api/claude-login/check").json()
    assert d["state"] == "error" and d["found"] is False and "Instale" in d["next_step"]


# ═══ 7. regressao: gateway continua exigindo token e a validacao de status nao quebrou ═════
def test_gateway_ask_continua_403_sem_token(web, monkeypatch):
    client, *_ = web
    c = client()
    c.cookies.clear()
    async def nobody(request):
        return None
    monkeypatch.setattr(cw, "get_request_user", nobody)
    r = c.post("/api/ask", json={"prompt": "oi"})
    assert r.status_code == 403 and r.json() == {"error": "forbidden"}


def test_auth_status_com_env_e_detail_mantem_o_formato_padrao():
    visto = {}

    class R:
        stdout, stderr, returncode = '{"loggedIn": true, "authMethod": "api_key", "apiKeySource": "ANTHROPIC_API_KEY", "email": "a@b"}', "", 0

    def run(cmd, **k):
        visto.update(k)
        return R()
    assert L.auth_status("c", run=run, env={"E": "1"}) == {"logged_in": True, "method": "api_key", "error": ""}
    assert visto["env"] == {"E": "1"}
    visto.clear()
    d = L.auth_status("c", run=run, detail=True)
    assert d["info"]["apiKeySource"] == "ANTHROPIC_API_KEY" and "env" not in visto   # sem env: herda o do processo


def test_auth_status_saida_json_invalida_e_inconclusiva():
    class R:
        stdout, stderr, returncode = "{isto nao e json", "", 0
    assert L.auth_status("c", retries=0, run=lambda *a, **k: R())["logged_in"] is None


def test_mask_email():
    assert A.mask_email("maria@exemplo.com") == "m***@exemplo.com"
    assert A.mask_email("sem-arroba") == "" and A.mask_email(None) == ""
