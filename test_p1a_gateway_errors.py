# -*- coding: utf-8 -*-
"""Brain-P1a - gateway /api/ask*: erros classificados, sem 'limite de uso' por chute, sem fallback faturado.

Rodar:  python -m pytest test_p1a_gateway_errors.py -q
Processo, rede e CLI FALSOS: nenhuma chamada ao modelo, nenhuma conta real.
"""
import asyncio
import json
import logging

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import anthropic_auth as A
from cw import gateway_errors as G

KEY = "sk-ant-api03-ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
PROMPT_PRIVADO = "CPF 123.456.789-09 da cliente Maria Souza, telefone 5511999998888"


# ═══ 1. classificacao pura ═══════════════════════════════════════════════════════════════
@pytest.mark.parametrize("rc,out,err,esperado", [
    (1, "", "Claude AI usage limit reached|1760000000", "usage_limit"),
    (1, "You've hit your limit · resets 2pm", "", "usage_limit"),
    (1, "Weekly limit reached", "", "usage_limit"),
    (1, "", "API Error: 429 rate_limit_error: Number of requests", "rate_limited"),
    (1, "Invalid API key · Please run /login", "", "auth_invalid"),
    (1, "", "Error: Not logged in", "auth_invalid"),
    (1, "", "API Error: 401 authentication_error", "auth_invalid"),
    (1, "OAuth token has expired. Please obtain a new token", "", "session_expired"),
    (1, "", "API Error: 529 overloaded_error", "provider_overloaded"),
    (1, "", "model: claude-x not_found_error", "model_unavailable"),
    (1, "", "request failed: getaddrinfo ENOTFOUND api.anthropic.com", "network_error"),
    (1, "", "spawn claude ENOENT: command not found", "config_error"),
    (1, "", "alguma coisa que ninguem conhece", "internal_error"),
    (2, "", "", "internal_error"),
    (0, "", "", "empty_response"),
])
def test_classify_categorias(rc, out, err, esperado):
    assert G.classify(rc, out, err)["code"] == esperado


def test_sucesso_e_codigo_zero_com_resposta():
    assert G.classify(0, "Olá! Posso ajudar.", "") is None
    assert G.classify(0, "Resposta que fala de usage e limit de crédito do cliente", "") is None   # texto != erro


def test_codigo_diferente_de_zero_nunca_vira_resposta_de_sucesso():
    """Bug antigo: o gateway devolvia o texto da FALHA como ok:true,response."""
    c = G.classify(1, "Invalid API key · Please run /login", "")
    assert c and c["code"] == "auth_invalid"


@pytest.mark.parametrize("texto", ["usage", "Usage: claude [options]", "token usage report", "quota", "limit",
                                   "limitada", "the usage of the tool"])
def test_palavra_solta_nao_e_limite_de_uso(texto):
    """Classificacao incorreta como limite: a regex /limit|usage|quota/ do consumidor casava com isso."""
    assert G.classify(1, "", texto)["code"] == "internal_error"


def test_timeout_e_erro_de_spawn():
    assert G.classify(None, timed_out=True)["code"] == "timeout"
    assert G.classify(None, spawn_error=FileNotFoundError())["code"] == "config_error"
    assert G.classify(None, spawn_error=RuntimeError("x"))["code"] == "internal_error"


def test_retry_after_so_quando_o_provedor_informa():
    assert G.classify(1, "", "usage limit reached, try again in 5 minutes")["retry_after_s"] == 300
    assert G.classify(1, "", "rate limit: retry after 30 seconds")["retry_after_s"] == 30
    assert G.classify(1, "", "usage limit reached")["retry_after_s"] is None
    assert G.classify(1, "", "invalid api key, try again in 5 minutes")["retry_after_s"] is None   # so p/ limites


def test_redact_remove_segredos_e_dados_pessoais():
    r = G.redact(f"Authorization: Bearer abcdefghijklmnop key {KEY} a@b.com tel 5511999998888 http://x.y/z?code=abc")
    for sec in (KEY, "abcdefghijklmnop", "a@b.com", "5511999998888", "http://x.y"):
        assert sec not in r
    assert len(G.redact("x" * 999)) == 200


def test_corpo_de_erro_mantem_compatibilidade():
    b = G.error_body(G.classify(1, "", "usage limit reached"), 120, "abcd1234")
    assert b["ok"] is False and isinstance(b["error"], str) and b["elapsed_ms"] == 120
    assert b["code"] == "usage_limit" and b["retryable"] is True and b["request_id"] == "abcd1234"


# ═══ 2. gateway HTTP com processo falso ══════════════════════════════════════════════════
class FakeProc:
    def __init__(self, out=b"", err=b"", rc=0, hang=False):
        self.out, self.err, self._rc, self.hang = out, err, rc, hang
        self.returncode = None
        self.killed = False

    async def communicate(self, data=None):
        if self.hang:
            await asyncio.sleep(30)
        self.returncode = self._rc
        return self.out, self.err

    def kill(self):
        self.killed = True
        self.returncode = -9


@pytest.fixture
def gw(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    a = A.AnthropicAuth(str(tmp_path), environ={"ANTHROPIC_API_KEY": KEY}, store=A.SecretStore(str(tmp_path), "linux"))
    a.set_method(A.METHOD_CLAUDE_AI)
    monkeypatch.setattr(cw, "ANTH", a)
    spawns = []
    plan = {"proc": FakeProc(out=b"ola")}

    async def fake_exec(*cmd, **kw):
        spawns.append((cmd, kw))
        return plan["proc"]
    monkeypatch.setattr(cw.asyncio, "create_subprocess_exec", fake_exec)

    def client(ip="127.0.0.1", cookie=True):
        async def app(scope, receive, send):
            if scope["type"] in ("http", "websocket"):
                scope = {**scope, "client": (ip, 50000)}
            await cw.app(scope, receive, send)
        c = TestClient(app, base_url="http://testserver")
        if cookie:
            c.cookies.set("sid", cw.TOKEN)
        return c
    return client, plan, spawns, a


def ask(c, **extra):
    return c.post("/api/ask", json={"message": PROMPT_PRIVADO, "timeout": 5, **extra})


def test_autenticacao_valida_responde_ok_com_modelo_e_request_id(gw):
    client, plan, spawns, _ = gw
    plan["proc"] = FakeProc(out=b"Resposta sintetica")
    r = ask(client())
    d = r.json()
    assert r.status_code == 200 and d["ok"] is True and d["response"] == "Resposta sintetica"
    assert d["model"] == "claude-sonnet-5-5" and len(d["request_id"]) == 8 and "elapsed_ms" in d
    assert len(spawns) == 1                                   # 1 tentativa, sem retry/loop


def test_sem_token_do_gateway_continua_403(gw):
    client, *_ = gw
    r = client(cookie=False).post("/api/ask", json={"message": "oi"})
    assert r.status_code == 403 and r.json() == {"error": "forbidden"}


@pytest.mark.parametrize("out,err,rc,http,code,retry", [
    (b"", b"Claude AI usage limit reached", 1, 429, "usage_limit", False),
    (b"", b"usage limit reached. try again in 5 minutes", 1, 429, "usage_limit", True),
    (b"", b"API Error: 429 rate_limit_error", 1, 429, "rate_limited", False),
    (b"Invalid API key \xc2\xb7 Please run /login", b"", 1, 503, "auth_invalid", False),
    (b"OAuth token has expired", b"", 1, 503, "session_expired", False),
    (b"", b"API Error: 529 overloaded_error", 1, 503, "provider_overloaded", False),
    (b"", b"getaddrinfo ENOTFOUND api.anthropic.com", 1, 502, "network_error", False),
    (b"", b"ENOENT command not found", 1, 500, "config_error", False),
    (b"", b"", 0, 500, "empty_response", False),
    (b"", b"erro desconhecido", 1, 500, "internal_error", False),
])
def test_categorias_http_estaveis_e_sem_texto_cru(gw, out, err, rc, http, code, retry):
    client, plan, spawns, _ = gw
    plan["proc"] = FakeProc(out=out, err=err, rc=rc)
    r = ask(client())
    d = r.json()
    assert r.status_code == http and d["ok"] is False and d["code"] == code
    assert isinstance(d["error"], str) and d["error"] == G.CATEGORIES[code][2]    # mensagem FIXA, nunca o cru
    for cru in ("Invalid API key", "usage limit reached", "ENOTFOUND", "OAuth token"):
        assert cru not in r.text
    assert ("Retry-After" in r.headers) is retry
    assert len(spawns) == 1                                                       # sem retentativa/loop


def test_falha_com_texto_no_stdout_nao_e_devolvida_como_sucesso(gw):
    client, plan, *_ = gw
    plan["proc"] = FakeProc(out=b"Invalid API key \xc2\xb7 Please run /login", rc=1)
    r = ask(client())
    assert r.status_code == 503 and r.json().get("ok") is False and "response" not in r.json()


def test_timeout_mata_o_processo_e_classifica(gw):
    client, plan, *_ = gw
    plan["proc"] = FakeProc(hang=True)
    r = client().post("/api/ask", json={"message": "oi", "timeout": 1})
    assert r.status_code == 504 and r.json()["code"] == "timeout" and r.json()["retryable"] is True
    assert plan["proc"].killed is True                        # nao deixa orfao consumindo limite


def test_modelo_invalido_continua_400_com_a_mensagem_antiga(gw):
    client, *_ = gw
    r = ask(client(), model="claude-inventado-9")
    assert r.status_code == 400 and r.json()["error"] == "modelo indisponível: claude-inventado-9"


def test_falha_ao_iniciar_o_cli_e_config_error(gw, monkeypatch):
    client, *_ = gw

    async def boom(*a, **k):
        raise FileNotFoundError("claude")
    monkeypatch.setattr(cw.asyncio, "create_subprocess_exec", boom)
    r = ask(client())
    assert r.status_code == 500 and r.json()["code"] == "config_error"


# ═══ 3. autenticacao consistente, sem fallback faturado ═══════════════════════════════════
def test_gateway_nao_herda_api_key_na_assinatura_e_nao_tenta_de_novo_com_ela(gw):
    client, plan, spawns, a = gw
    plan["proc"] = FakeProc(out=b"Invalid API key", rc=1)
    r = ask(client())
    assert r.status_code == 503 and len(spawns) == 1
    env = spawns[0][1]["env"]
    assert "ANTHROPIC_API_KEY" not in env and "ANTHROPIC_AUTH_TOKEN" not in env
    assert a.environ["ANTHROPIC_API_KEY"] == KEY              # a chave segue la, so nao e' usada


def test_web_sdk_e_gateway_usam_a_mesma_decisao_de_credencial(gw):
    client, plan, spawns, a = gw
    ask(client())
    gw_env = spawns[0][1]["env"]
    sdk = cw._sdk_kwargs()["env"]
    assert sdk["ANTHROPIC_API_KEY"] == "" and sdk["ANTHROPIC_AUTH_TOKEN"] == ""
    assert "ANTHROPIC_API_KEY" not in gw_env                  # mesmo metodo (assinatura) nos dois caminhos
    a.set_api_key(KEY, http=lambda k: 200)                    # usuario escolhe EXPLICITAMENTE a API key
    assert cw._sdk_kwargs()["env"]["ANTHROPIC_API_KEY"] == KEY
    ask(client())
    assert spawns[1][1]["env"]["ANTHROPIC_API_KEY"] == KEY


# ═══ 4. observabilidade ══════════════════════════════════════════════════════════════════
def test_log_estruturado_sem_prompt_nem_segredo(gw, caplog):
    caplog.set_level(logging.INFO)
    client, plan, *_ = gw
    plan["proc"] = FakeProc(out=b"", err=f"usage limit reached key {KEY} {PROMPT_PRIVADO}".encode(), rc=1)
    r = client().post("/api/ask", json={"message": PROMPT_PRIVADO, "timeout": 5}, headers={"X-Orbita-Client": "whatsapp"})
    rid = r.json()["request_id"]
    linhas = [x for x in caplog.text.splitlines() if "gateway /api/ask" in x]
    meta = next(x for x in linhas if f"req={rid}" in x and "status=429" in x)
    for campo in ("provider=claude", "modelo=claude-sonnet-5-5", "auth=claude_ai", "code=usage_limit",
                  "tentativas=1", "dur_ms=", "origem=127.0.0.1/whatsapp"):
        assert campo in meta
    assert KEY not in caplog.text and "123.456.789-09" not in caplog.text and "Maria Souza" not in caplog.text
    assert "5511999998888" not in caplog.text


def test_log_de_sucesso_registra_metodo_e_origem(gw, caplog):
    caplog.set_level(logging.INFO)
    client, *_ = gw
    ask(client())
    assert any("status=200" in x and "auth=claude_ai" in x and "code=-" in x for x in caplog.text.splitlines())
    assert PROMPT_PRIVADO not in caplog.text


# ═══ 5. streaming ════════════════════════════════════════════════════════════════════════
class FakeReader:
    def __init__(self, data):
        self.data = data

    async def read(self, n=-1):
        d, self.data = self.data[:n if n and n > 0 else None], self.data[n if n and n > 0 else len(self.data):]
        return d


class FakeStdin:
    def write(self, b):
        pass

    async def drain(self):
        pass

    def close(self):
        pass


class FakeStreamProc:
    def __init__(self, out=b"", err=b"", rc=0):
        self.stdout, self.stderr, self.stdin = FakeReader(out), FakeReader(err), FakeStdin()
        self.returncode, self._rc = None, rc

    async def wait(self):
        self.returncode = self._rc
        return self._rc

    def kill(self):
        self.returncode = -9


def eventos(resp):
    return [json.loads(l[5:].strip()) for l in resp.text.splitlines() if l.startswith("data:")]


def test_stream_sucesso_termina_com_done_e_request_id(gw):
    client, plan, *_ = gw
    plan["proc"] = FakeStreamProc(out=b"abc")
    ev = eventos(client().post("/api/ask/stream", json={"message": "oi", "timeout": 5}))
    assert ev[-1]["type"] == "done" and ev[-1]["request_id"] and any(e.get("type") == "token" for e in ev)


def test_stream_codigo_diferente_de_zero_e_erro_estruturado_nao_done(gw):
    client, plan, *_ = gw
    plan["proc"] = FakeStreamProc(out=b"", err=b"Claude AI usage limit reached", rc=1)
    ev = eventos(client().post("/api/ask/stream", json={"message": PROMPT_PRIVADO, "timeout": 5}))
    assert ev[-1]["type"] == "error" and ev[-1]["code"] == "usage_limit" and ev[-1]["retryable"] is True
    assert not any(e.get("type") == "done" for e in ev) and "usage limit" not in json.dumps(ev)


# ═══ 6. imagem ═══════════════════════════════════════════════════════════════════════════
def test_ask_image_falha_do_claude_e_classificada(gw):
    client, plan, *_ = gw
    plan["proc"] = FakeProc(out=b"", err=b"API Error: 401 authentication_error", rc=1)
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 32
    r = client().post("/api/ask-image", files={"files": ("a.png", png, "image/png")}, data={"message": "x"})
    assert r.status_code == 503 and r.json()["code"] == "auth_invalid" and "401" not in r.text


def test_log_de_causa_desconhecida_traz_so_a_1a_linha_redigida(gw, caplog):
    caplog.set_level(logging.INFO)
    client, plan, *_ = gw
    erro = f"falha esquisita de {KEY} e a@b.com" + chr(10) + "CPF 123.456.789-09 Maria"
    plan["proc"] = FakeProc(out=b"", err=erro.encode(), rc=7)
    r = ask(client())
    assert r.json()["code"] == "internal_error"
    assert "falha esquisita" in caplog.text and "exit=7" in caplog.text
    for segredo in (KEY, "a@b.com", "123.456.789-09", "Maria"):
        assert segredo not in caplog.text


def test_gateway_telegram_e_sessoes_usam_o_mesmo_cli(monkeypatch):
    """No kvm8 o gateway usava /usr/bin/claude (2.1.270) e as sessoes o embutido do SDK (2.1.337)."""
    monkeypatch.setattr(cw, "_session_cli", lambda: ("/sdk/_bundled/claude", "sdk-embutido"))
    monkeypatch.setattr(cw, "claude_cli_effective", lambda: {"path": "/usr/bin/claude", "source": "path"})
    assert cw.get_claude_cmd() == "/sdk/_bundled/claude"
    assert cw._tg_cli_path() == "/sdk/_bundled/claude"
    monkeypatch.setattr(cw, "_session_cli", lambda: ("", ""))          # sem CLI de sessao: cai no do PATH
    assert cw.get_claude_cmd() == "/usr/bin/claude" and cw._tg_cli_path() == "/usr/bin/claude"
