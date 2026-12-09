# -*- coding: utf-8 -*-
"""Brain-P2 - Órbita Brain Connect (cw/brain_connect.py + rotas /api/brain-connect/*).

Rodar:  python -m pytest test_p2_brain_connect.py -q
Nenhum teste acessa o ChatGPT nem a rede; o servidor usa DATA_DIR temporário.
"""
import json
import os
import re

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import brain_connect as B

U1 = "https://chatgpt.com/g/g-p-0123456789abcdef0123456789abcdef-brain/c/aaaaaaaa-1111-4222-8333-444444444444"
U2 = "https://chatgpt.com/c/11111111-2222-3333-4444-555555555555"


# ── fixture ─────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    brain = str(tmp_path / "claude_web_brain.json")
    monkeypatch.setattr(cw, "BRAIN_FILE", brain)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    pa, pb = tmp_path / "Orbita", tmp_path / "Charlote"
    pa.mkdir(); pb.mkdir()
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(tmp_path)])
    ka, kb, kb2 = f"{cw.norm(str(pa))}::aaa", f"{cw.norm(str(pb))}::bbb", f"{cw.norm(str(pb))}::ccc"
    monkeypatch.setattr(cw.S, "paths", {ka: str(pa), kb: str(pb), kb2: str(pb)}, raising=False)
    monkeypatch.setattr(cw.S, "labels", {ka: "Órbita — P1c"}, raising=False)
    monkeypatch.setattr(cw.S, "transcripts", {ka: []}, raising=False)

    def client(cookie=True, origin=None):
        c = TestClient(cw.app, base_url="http://testserver")
        if cookie:
            c.cookies.set("sid", cw.TOKEN)
        if origin:
            c.headers["origin"] = origin
        return c
    return type("E", (), dict(client=client, pa=str(pa), pb=str(pb), ka=ka, kb=kb, kb2=kb2, brain=brain, tmp=tmp_path))


def save(c, path, url=U1, **kw):
    return c.post("/api/brain-connect", json={"path": path, "enabled": True, "name": "Órbita Brain", "url": url,
                                              "open_pref": "window", **kw})


# ── validação de URL ────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("url", [U1, U2, U1 + "/", U1 + "?model=x#frag", "  " + U1 + "\n", "HTTPS://CHATGPT.COM/c/11111111-2222-3333-4444-555555555555",
                                 "https://chat.openai.com/c/11111111-2222-3333-4444-555555555555"])
def test_url_valida(url):
    ok, norm_url, err = B.validate_brain_url(url)
    assert ok and not err
    assert "?" not in norm_url and "#" not in norm_url and not norm_url.endswith("/")


@pytest.mark.parametrize("url", [
    "", "   ", None, 12, "javascript:alert(1)", "file:///etc/passwd", "data:text/html,x", "vbscript:x",
    "http://chatgpt.com/c/11111111-2222-3333-4444-555555555555",            # http
    "https://evil.com/c/11111111-2222-3333-4444-555555555555",
    "https://chatgpt.com.evil.com/c/11111111-2222-3333-4444-555555555555",
    "https://evil.com/?u=https://chatgpt.com/c/11111111-2222-3333-4444-555555555555",
    "https://user:pw@chatgpt.com/c/11111111-2222-3333-4444-555555555555",
    "https://chatgpt.com:8443/c/11111111-2222-3333-4444-555555555555",
    "https://chatgpt.com/",  "https://chatgpt.com/c/nao-e-uuid", "https://chatgpt.com/c/",
    "https://chatgpt.com/c/11111111-2222-3333-4444-555555555555 x",
    "https://chatgpt.com/c/11111111-2222-3333-4444-5555\n55555555", "https://chatgpt.com/c/1\x00",
    "https://chatgpt.com/" + "a" * 500,
])
def test_url_invalida(url):
    ok, _, err = B.validate_brain_url(url)
    assert not ok and err


def test_mask_e_fingerprint_nao_vazam_a_url():
    assert B.mask_url(U1) == "chatgpt.com/…/c/aaaaaaaa…"
    assert "aaaaaaaa-1111" not in B.mask_url(U1) and len(B.url_fingerprint(U1)) == 8


# ── store: cadastro, edição, remoção, persistência, isolamento ───────────────────────────────────
def test_cadastro_edicao_remocao_e_persistencia(tmp_path):
    f = str(tmp_path / "b.json")
    ok, cfg, _ = B.set_config(f, "/p/orbita", enabled=True, name="Órbita Brain", url=U1, open_pref="window")
    assert ok and cfg["configured"] and cfg["enabled"] and cfg["url"] == U1
    # "reinicialização": estado vem do disco, não de memória
    assert B.get_config(f, "/p/orbita")["url"] == U1
    ok, cfg, _ = B.set_config(f, "/p/orbita", enabled=True, name="Outro", url=U2, open_pref="tab")
    assert ok and cfg["url"] == U2 and cfg["open_pref"] == "tab" and B.get_config(f, "/p/orbita")["name"] == "Outro"
    assert B.remove_config(f, "/p/orbita")
    c = B.get_config(f, "/p/orbita")
    assert not c["configured"] and not c["enabled"] and c["url"] == ""
    assert B.remove_config(f, "/p/orbita") is False


def test_projeto_sem_brain():
    c = B.get_config("/nao/existe/arquivo.json", "/p/x")
    assert c == {**B._empty(), "configured": False}


def test_url_invalida_nao_grava(tmp_path):
    f = str(tmp_path / "b.json")
    ok, _, err = B.set_config(f, "/p/a", enabled=True, name="x", url="javascript:alert(1)", open_pref="window")
    assert not ok and err and not os.path.exists(f)
    ok, _, err = B.set_config(f, "/p/a", enabled=True, name="x", url="", open_pref="window")  # habilitar sem URL
    assert not ok and err
    ok, cfg, _ = B.set_config(f, "/p/a", enabled=False, name="x", url="", open_pref="window")
    assert ok and not cfg["enabled"]


def test_open_pref_invalida_vira_padrao(tmp_path):
    ok, cfg, _ = B.set_config(str(tmp_path / "b.json"), "/p", enabled=True, name="", url=U1, open_pref="iframe")
    assert ok and cfg["open_pref"] == "window"        # "iframe" não é modalidade suportada


def test_projetos_com_conversas_diferentes_nao_se_misturam(tmp_path):
    f = str(tmp_path / "b.json")
    B.set_config(f, "/p/a", enabled=True, name="A", url=U1, open_pref="window")
    B.set_config(f, "/p/b", enabled=True, name="B", url=U2, open_pref="tab")
    assert B.get_config(f, "/p/a")["url"] == U1 and B.get_config(f, "/p/b")["url"] == U2
    B.remove_config(f, "/p/a")
    assert B.get_config(f, "/p/b")["url"] == U2 and B.get_config(f, "/p/c")["url"] == ""


def test_arquivo_corrompido_nao_derruba(tmp_path):
    f = tmp_path / "b.json"
    f.write_text("{nao é json", encoding="utf-8")
    assert B.get_config(str(f), "/p")["configured"] is False
    ok, _, _ = B.set_config(str(f), "/p", enabled=True, name="", url=U1, open_pref="window")
    assert ok


# ── análise de prompt: id, nome sugerido, sensíveis, conteúdo ───────────────────────────────────
@pytest.mark.parametrize("txt,pid", [
    ("# Brain-P1d — Brain Connect\n\nTexto", "P1d"), ("Prompt P96\nfaça", "P96"), ("P0 — contexto", "P0"),
    ("**Brain-P1a.1** x", "P1a.1"), ("# P2\nx", "P2"), ("Prompt P1b: algo", "P1b"),
    ("Olá, sem número", ""), ("Compre 3 tipos de Pipeline", ""), ("", ""),
    ("x" * 900 + "\nP5", ""),                                   # fora do cabeçalho: ignora
])
def test_extrai_id_do_prompt(txt, pid):
    assert B.extract_prompt_id(txt) == pid


def test_nome_sugerido_editavel_e_sem_sobrescrever():
    assert B.suggest_tab_name("Órbita", "P1d") == "Órbita — P1d"
    assert B.suggest_tab_name("Lowtax", "P96") == "Lowtax — P96"
    assert B.suggest_tab_name("Charlote", "P0") == "Charlote — P0"
    assert B.suggest_tab_name("Órbita", "P1d", ["órbita — p1d"]) == "Órbita — P1d (2)"
    assert B.suggest_tab_name("Órbita", "P1d", ["Órbita — P1d", "Órbita — P1d (2)"]) == "Órbita — P1d (3)"
    assert B.suggest_tab_name("Órbita", "") == "Órbita — Brain"


LONG = ("# Brain-P1d\n\n## Seção ✅ acentuação çãõ\n```json\n{\n  \"a\": [1, 2],\n    \"b\": \"x\"\n}\n```\n"
        "- item **negrito**\n\ttab e   espaços  \n" + ("linha longa com emoji 🚀 — ç\n" * 2500))


def test_analise_de_prompt_longo():
    a = B.analyze_text(LONG, "Órbita")
    assert a["chars"] == len(LONG) > 60000 and a["prompt_id"] == "P1d" and a["code_blocks"] == 1
    assert a["suggested_name"] == "Órbita — P1d" and a["lines"] == LONG.count("\n") + 1 and not a["sensitive"]
    assert len(a["sha256"]) == 64


def test_scan_sensivel_so_devolve_rotulos():
    seg = "sk-" + "a" * 30
    txt = f"OPENAI_API_KEY={seg}\nAuthorization: Bearer {'x' * 40}\n{U1}\n-----BEGIN RSA PRIVATE KEY-----"
    found = B.scan_sensitive(txt)
    assert {"chave de API (sk-…)", "token Bearer", "variável de ambiente com segredo", "chave privada",
            "URL privada do ChatGPT"} <= set(found)
    assert seg not in json.dumps(found, ensure_ascii=False)
    assert B.scan_sensitive("texto normal, senha é um conceito") == []


# ── vínculos: idempotência (anti execução duplicada) ─────────────────────────────────────────────
def test_record_import_idempotente(tmp_path):
    f = str(tmp_path / "b.json")
    kw = dict(import_id="imp-12345678", session_key="/p::s1", prompt_id="P1d", sha256="ab" * 32, chars=10)
    first, ln, err = B.record_import(f, "/p", **kw)
    assert first and not err and ln["session_key"] == "/p::s1"
    first2, ln2, _ = B.record_import(f, "/p", **kw)
    assert first2 is False and ln2["import_id"] == ln["import_id"]
    assert len(B.list_links(f, "/p")) == 1
    assert B.record_import(f, "/p", **{**kw, "import_id": "curto"})[2]          # id inválido


def test_record_report_liga_ao_prompt_da_sessao(tmp_path):
    f = str(tmp_path / "b.json")
    B.record_import(f, "/p", import_id="imp-12345678", session_key="/p::s1", prompt_id="P1d", sha256="x", chars=5)
    ln = B.record_report(f, "/p", session_key="/p::s1", mode="final", chars=99, sha256="y")
    assert ln["import_id"] == "imp-12345678" and ln["report"]["chars"] == 99 and ln["report"]["mode"] == "final"
    assert "text" not in json.dumps(B.list_links(f, "/p"))      # só metadados, nunca o conteúdo
    ln2 = B.record_report(f, "/p", session_key="/p::outra", mode="last", chars=1, sha256="z")
    assert ln2["import_id"] == "" and len(B.list_links(f, "/p")) == 2


# ── relatório (Órbita -> Brain) ─────────────────────────────────────────────────────────────────
TR = [{"type": "user", "text": "tarefa 1"}, {"type": "assistant", "text": "resp A"},
      {"type": "user", "text": "tarefa 2"}, {"type": "tool", "text": "LOG privado"},
      {"type": "assistant", "text": "parcial"}, {"type": "error", "text": "ERR"}, {"type": "sys", "text": "sys"},
      {"type": "assistant", "text": "final ✅\n```py\nx = 1\n```"}]


def test_relatorio_modos():
    assert B.build_report(TR, "last")["text"] == "final ✅\n```py\nx = 1\n```"
    fin = B.build_report(TR, "final")
    assert fin["count"] == 2 and "resp A" not in fin["text"] and "parcial" in fin["text"]
    assert "LOG privado" not in fin["text"] and "ERR" not in fin["text"]               # logs fora
    h = B.build_report(TR, "history", 2)
    assert h["count"] == 2 and h["text"].startswith("parcial")
    assert B.build_report(TR, "xx")["ok"] is False and B.build_report([], "last")["text"] == ""


def test_relatorio_longo_integral():
    big = "# Relatório\n" + ("linha ç 🚀\n" * 30000)
    r = B.build_report([{"type": "assistant", "text": big}], "last")
    assert r["text"] == big.strip() and r["chars"] == len(big.strip())                 # sem truncar


# ── rotas HTTP ──────────────────────────────────────────────────────────────────────────────────
def test_rota_cadastro_get_edicao_remocao(env):
    c = env.client()
    g = c.get("/api/brain-connect", params={"path": env.pa}).json()
    assert g["configured"] is False and g["embed_supported"] is False and g["open_prefs"] == ["window", "tab"]
    r = save(c, env.pa)
    assert r.status_code == 200 and r.json()["url"] == U1 and r.json()["enabled"]
    assert c.get("/api/brain-connect", params={"key": env.ka}).json()["url"] == U1        # por chave de sessão
    assert save(c, env.pa, url=U2, open_pref="tab").json()["url"] == U2
    d = c.post("/api/brain-connect/remove", json={"path": env.pa}).json()
    assert d["removed"] and not d["configured"] and d["url"] == ""


def test_rota_isolamento_entre_projetos(env):
    c = env.client()
    save(c, env.pa, url=U1)
    save(c, env.pb, url=U2)
    assert c.get("/api/brain-connect", params={"path": env.pa}).json()["url"] == U1
    assert c.get("/api/brain-connect", params={"path": env.pb}).json()["url"] == U2
    c.post("/api/brain-connect/remove", json={"path": env.pa})
    assert c.get("/api/brain-connect", params={"path": env.pb}).json()["url"] == U2


def test_rota_persistencia_em_disco_privado(env):
    save(env.client(), env.pa)
    raw = open(env.brain, encoding="utf-8").read()
    assert "aaaaaaaa" in raw and os.path.basename(env.brain).startswith("claude_web_")  # coberto por .gitignore
    ignore = open(os.path.join(os.path.dirname(cw.__file__), ".gitignore"), encoding="utf-8").read()
    assert "claude_web_*.json" in ignore
    # a URL não está hardcoded no código-fonte nem no bundle versionado
    for p in ("claude_web.py", "cw/brain_connect.py"):
        assert "aaaaaaaa" not in open(os.path.join(os.path.dirname(cw.__file__), p), encoding="utf-8").read()


def test_rota_url_invalida_400(env):
    c = env.client()
    for bad in ("javascript:alert(1)", "file:///etc/hosts", "https://evil.com/c/11111111-2222-3333-4444-555555555555", ""):
        r = save(c, env.pa, url=bad)
        assert r.status_code == 400 and r.json()["error"]
    assert c.get("/api/brain-connect", params={"path": env.pa}).json()["configured"] is False


def test_rota_acesso_nao_autorizado(env, tmp_path):
    anon = env.client(cookie=False)
    for r in (anon.get("/api/brain-connect", params={"path": env.pa}), anon.post("/api/brain-connect", json={"path": env.pa, "url": U1}),
              anon.post("/api/brain-connect/remove", json={"path": env.pa}),
              anon.post("/api/brain-connect/analyze", json={"path": env.pa, "text": "x"}),
              anon.get("/api/brain-connect/report", params={"key": env.ka}),
              anon.get("/api/brain-connect/links", params={"path": env.pa})):
        assert r.status_code in (401, 403)
    c = env.client()
    outside = str(tmp_path.parent / "fora_das_pastas")
    assert c.get("/api/brain-connect", params={"path": outside}).status_code == 403
    assert save(c, outside).status_code == 403
    assert c.get("/api/brain-connect", params={"path": ""}).status_code == 403
    assert save(c, env.pa, ).status_code == 200
    # CSRF: origem diferente do host é recusada para mutações
    assert env.client(origin="https://evil.example").post("/api/brain-connect/remove", json={"path": env.pa}).status_code == 403
    assert env.client(origin="https://evil.example").post("/api/brain-connect", json={"path": env.pa, "url": U2}).status_code == 403
    assert c.get("/api/brain-connect", params={"path": env.pa}).json()["url"] == U1


def test_rota_sem_url_nos_logs(env, caplog):
    import logging
    with caplog.at_level(logging.DEBUG):
        save(env.client(), env.pa)
    assert "aaaaaaaa" not in caplog.text and "chatgpt.com" not in caplog.text


def test_rota_analyze_prompt_longo_e_nome(env):
    r = env.client().post("/api/brain-connect/analyze", json={"path": env.pa, "text": LONG})
    a = r.json()
    assert r.status_code == 200 and a["chars"] == len(LONG) and a["prompt_id"] == "P1d"
    assert a["suggested_name"] == "Orbita — P1d"       # nome da pasta; ver project_display_name
    assert a["limits"]["max_chars"] is None
    assert env.client().post("/api/brain-connect/analyze", json={"path": env.pa, "text": 5}).status_code == 400


def test_rota_nome_sugerido_nao_sobrescreve_aba_existente(env):
    cw.S.labels[env.ka] = "Orbita — P1d"
    a = env.client().post("/api/brain-connect/analyze", json={"path": env.pa, "text": "# P1d\nx"}).json()
    assert a["suggested_name"] == "Orbita — P1d (2)"


def test_rota_confirmacao_exige_confirmed_e_e_idempotente(env):
    c = env.client()
    body = {"path": env.pa, "key": env.ka, "text": LONG, "import_id": "imp-aaaaaaaa", "confirmed": True}
    assert c.post("/api/brain-connect/confirm-import", json={**body, "confirmed": False}).status_code == 400
    assert c.post("/api/brain-connect/confirm-import", json={k: v for k, v in body.items() if k != "confirmed"}).status_code == 400
    r1 = c.post("/api/brain-connect/confirm-import", json=body).json()
    r2 = c.post("/api/brain-connect/confirm-import", json=body).json()
    assert r1["first"] is True and r1["chars"] == len(LONG)
    assert r2["first"] is False and r2["duplicate"] is True                    # nunca executa 2x
    links = c.get("/api/brain-connect/links", params={"path": env.pa}).json()["links"]
    assert len(links) == 1 and links[0]["session_key"] == env.ka and links[0]["prompt_id"] == "P1d"
    assert "text" not in links[0]
    assert c.post("/api/brain-connect/confirm-import", json={**body, "import_id": "imp-bbbbbbbb", "text": "  "}).status_code == 400


def test_rota_confirmacao_seleciona_sessao_correta_e_barra_outro_projeto(env):
    c = env.client()
    ok = c.post("/api/brain-connect/confirm-import", json={"path": env.pb, "key": env.kb2, "text": "# P0\nx",
                                                          "import_id": "imp-cccccccc", "confirmed": True})
    assert ok.status_code == 200
    links = c.get("/api/brain-connect/links", params={"path": env.pb}).json()["links"]
    assert [l["session_key"] for l in links] == [env.kb2]                        # sessão escolhida, não a outra
    assert c.get("/api/brain-connect/links", params={"path": env.pa}).json()["links"] == []
    # sessão do projeto B apontada com path do projeto A: negado
    bad = c.post("/api/brain-connect/confirm-import", json={"path": env.pa, "key": env.kb, "text": "x",
                                                           "import_id": "imp-dddddddd", "confirmed": True})
    assert bad.status_code == 403
    assert c.post("/api/brain-connect/confirm-import", json={"path": env.pa, "key": "nao::existe", "text": "x",
                                                            "import_id": "imp-eeeeeeee", "confirmed": True}).status_code == 403


def test_rota_confirmacao_nao_dispara_envio(env, monkeypatch):
    called = []
    monkeypatch.setattr(cw, "emit", lambda *a, **k: called.append(a), raising=False)
    env.client().post("/api/brain-connect/confirm-import", json={"path": env.pa, "key": env.ka, "text": "rm -rf /",
                                                               "import_id": "imp-ffffffff", "confirmed": True})
    assert called == [] and cw.S.transcripts.get(env.ka) == []                     # importar != executar


def test_rota_relatorio_longo_e_modos(env):
    big = "# Relatório\n" + ("linha ç 🚀\n" * 20000)
    cw.S.transcripts[env.ka] = [{"type": "user", "text": "t"}, {"type": "tool", "text": "LOG"}, {"type": "assistant", "text": big}]
    c = env.client()
    r = c.get("/api/brain-connect/report", params={"key": env.ka, "mode": "last"}).json()
    assert r["ok"] and r["text"] == big.strip() and r["chars"] == len(big.strip())
    assert c.get("/api/brain-connect/report", params={"key": env.ka, "mode": "x"}).status_code == 400
    assert c.get("/api/brain-connect/report", params={"key": "nao::existe"}).status_code == 404
    sent = c.post("/api/brain-connect/report-sent", json={"key": env.ka, "mode": "last", "text": big}).json()
    assert sent["ok"] and sent["link"]["report"]["chars"] == len(big)


def test_regressao_rotas_existentes_continuam(env):
    c = env.client()
    assert c.get("/api/project-notes", params={"path": env.pa}).status_code == 200
    assert not any(r.path.startswith("/api/brain-connect") for r in cw.app.routes if r.path in ("/api/send", "/api/open"))


def test_frontend_nao_embute_chatgpt():
    """Sem iframe/proxy: o código do Brain Connect não pode criar <iframe> nem remover cabeçalhos."""
    base = os.path.join(os.path.dirname(cw.__file__), "frontend", "src", "components", "brain")
    if not os.path.isdir(base):
        pytest.skip("frontend ainda não gerado")
    for fn in os.listdir(base):
        src = open(os.path.join(base, fn), encoding="utf-8").read()
        assert not re.search(r"<iframe|<webview|document\.cookie|localStorage\.setItem\([^)]*chatgpt", src, re.I)


# ── P2.1: validador de URL (conversas comuns, de projeto e de GPT) ───────────────────────────────
_UU = "aaaaaaaa-1111-4222-8333-444444444444"


@pytest.mark.parametrize("url", [
    f"https://chatgpt.com/c/{_UU}",                                                     # conversa convencional
    f"https://chatgpt.com/g/g-p-0123456789abcdef0123456789abcdef-brain/c/{_UU}",        # conversa dentro de um projeto
    f"https://chatgpt.com/g/g-p-0123456789abcdef0123456789abcdef/c/{_UU}",              # projeto sem slug
    f"https://chatgpt.com/g/g-AbCdEf123-meu-gpt/c/{_UU}",                               # conversa com um GPT
    f"https://www.chatgpt.com/g/g-p-0123456789abcdef-charlote-brain/c/{_UU}",
    f"https://chat.openai.com/g/g-p-0123456789abcdef-x/c/{_UU.upper()}",
])
def test_p2_1_conversas_validas(url):
    ok, norm_url, err = B.validate_brain_url(url)
    assert ok, err
    assert norm_url.lower() == url.lower().split("?")[0]


@pytest.mark.parametrize("url", [
    "https://chatgpt.com/g/g-p-0123456789abcdef0123456789abcdef-brain/project",          # página do projeto, não conversa
    "https://chatgpt.com/g/g-p-0123456789abcdef-brain",
    f"https://chatgpt.com/share/{_UU}",                                                  # link compartilhado: não é a conversa
    f"https://chatgpt.com/g/c/{_UU}", f"https://chatgpt.com/g//c/{_UU}", f"https://chatgpt.com/g/x/y/c/{_UU}",
    f"https://chatgpt.com/g/../c/{_UU}", f"https://chatgpt.com/g/%2e%2e/c/{_UU}",
    f"https://chatgpt.com.evil.com/g/g-p-0123456789abcdef-brain/c/{_UU}",
    f"https://evilchatgpt.com/g/g-p-0123456789abcdef-brain/c/{_UU}",
    f"https://chatgpt.com@evil.com/g/g-p-0123456789abcdef-brain/c/{_UU}",
    f"https://xn--chatgpt-9ya.com/c/{_UU}", f"https://chatgpt.co/c/{_UU}", f"https://chatgpt.com.br/c/{_UU}",
    f"//chatgpt.com/c/{_UU}", f"chatgpt.com/c/{_UU}", f"http://chatgpt.com/c/{_UU}",
    f"javascript://chatgpt.com/c/{_UU}", f"JaVaScRiPt:alert(1)//chatgpt.com/c/{_UU}", f"data:text/html;base64,AAAA",
    f"file://chatgpt.com/c/{_UU}", f"ftp://chatgpt.com/c/{_UU}", f"blob:https://chatgpt.com/{_UU}",
])
def test_p2_1_urls_recusadas(url):
    ok, _, err = B.validate_brain_url(url)
    assert not ok and err


def test_p2_1_url_real_do_dono_via_ambiente():
    """A URL real é privada: só roda quando ORBITA_TEST_REAL_BRAIN_URL está no ambiente (nunca no repositório)."""
    real = os.environ.get("ORBITA_TEST_REAL_BRAIN_URL")
    if not real:
        pytest.skip("defina ORBITA_TEST_REAL_BRAIN_URL para validar a URL real")
    ok, norm_url, err = B.validate_brain_url(real)
    assert ok and norm_url == real.strip().split("?")[0].rstrip("/"), err


# ── P2.1: segurança das rotas ───────────────────────────────────────────────────────────────────
ROTAS_GET = [("/api/brain-connect", {"path": "{pa}"}), ("/api/brain-connect/links", {"path": "{pa}"}),
             ("/api/brain-connect/report", {"key": "{ka}", "mode": "last"})]
ROTAS_POST = [("/api/brain-connect", {"path": "{pa}", "enabled": True, "url": U2}),
              ("/api/brain-connect/remove", {"path": "{pa}"}),
              ("/api/brain-connect/analyze", {"path": "{pa}", "text": "x"}),
              ("/api/brain-connect/confirm-import", {"path": "{pa}", "key": "{ka}", "text": "x", "import_id": "imp-zzzzzzzz", "confirmed": True}),
              ("/api/brain-connect/report-sent", {"key": "{ka}", "mode": "last", "text": "x"})]


def _fmt(d, env):
    return {k: (v.format(pa=env.pa, ka=env.ka) if isinstance(v, str) else v) for k, v in d.items()}


def test_p2_1_as_oito_rotas_exigem_autenticacao(env):
    anon = env.client(cookie=False)
    assert len(ROTAS_GET) + len(ROTAS_POST) == 8
    for url, q in ROTAS_GET:
        assert anon.get(url, params=_fmt(q, env)).status_code in (401, 403), url
    for url, b in ROTAS_POST:
        assert anon.post(url, json=_fmt(b, env)).status_code in (401, 403), url
    assert not os.path.exists(env.brain)          # nada foi gravado por anônimo


def test_p2_1_usuario_nao_admin_nao_ve_nem_altera_o_brain(env, monkeypatch):
    save(env.client(), env.pa)                    # dono configura
    async def non_admin(request):
        return {"id": 7, "email": "outro@x.com", "name": "Outro", "is_admin": False}
    orig = cw.get_request_user
    monkeypatch.setattr(cw, "get_request_user", non_admin)
    c = env.client()
    for url, q in ROTAS_GET:
        r = c.get(url, params=_fmt(q, env))
        assert r.status_code == 403 and r.json().get("code") == "admin_only", url
        assert "chatgpt.com" not in r.text, url
    for url, b in ROTAS_POST:
        r = c.post(url, json=_fmt(b, env))
        assert r.status_code == 403 and r.json().get("code") == "admin_only", url
    monkeypatch.setattr(cw, "get_request_user", orig)
    assert env.client().get("/api/brain-connect", params={"path": env.pa}).json()["url"] == U1   # intacto


def test_p2_1_report_sent_exige_mesma_origem(env):
    r = env.client(origin="https://evil.example").post("/api/brain-connect/report-sent", json={"key": env.ka, "mode": "last", "text": "x"})
    assert r.status_code == 403
    assert env.client().get("/api/brain-connect/links", params={"path": env.pa}).json()["links"] == []


def test_p2_1_arquivo_privado_somente_dono(env):
    save(env.client(), env.pa)
    if os.name == "nt":
        pytest.skip("chmod 0600 não é verificável no Windows")
    assert (os.stat(env.brain).st_mode & 0o777) == 0o600


def test_p2_1_erros_nao_vazam_url_nem_conteudo(env, caplog):
    import logging
    c = env.client()
    save(c, env.pa)
    with caplog.at_level(logging.DEBUG):
        c.post("/api/brain-connect/confirm-import", json={"path": env.pa, "key": env.ka, "text": "SEGREDO-NO-PROMPT-123",
                                                          "import_id": "imp-llllllll", "confirmed": True})
        c.post("/api/brain-connect/analyze", json={"path": env.pa, "text": "SEGREDO-NO-PROMPT-123"})
        bad = save(c, env.pa, url="https://evil.com/c/" + _UU)
    assert "SEGREDO-NO-PROMPT-123" not in caplog.text and "evil.com" not in bad.text


def test_p2_1_confirmacao_concorrente_so_uma_vez(env):
    import concurrent.futures as cf
    body = {"path": env.pa, "key": env.ka, "text": "# P9\nx", "import_id": "imp-concorr1", "confirmed": True}
    def go(_):
        return env.client().post("/api/brain-connect/confirm-import", json=body).json()["first"]
    with cf.ThreadPoolExecutor(8) as ex:
        firsts = list(ex.map(go, range(8)))
    assert firsts.count(True) == 1


def test_p2_1_importacao_como_rascunho_registra_vinculo_sem_executar(env, monkeypatch):
    called = []
    monkeypatch.setattr(cw, "emit", lambda *a, **k: called.append(a), raising=False)
    c = env.client()
    r = c.post("/api/brain-connect/confirm-import", json={"path": env.pa, "key": env.ka, "text": "# P5\nx", "import_id": "imp-rascunho1",
                                                          "confirmed": True, "as_draft": True}).json()
    assert r["first"] is True and called == [] and cw.S.transcripts.get(env.ka) == []
    ln = c.get("/api/brain-connect/links", params={"path": env.pa}).json()["links"][0]
    assert ln["draft"] is True and ln["prompt_id"] == "P5" and "text" not in ln
