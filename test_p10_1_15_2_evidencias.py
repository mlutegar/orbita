# -*- coding: utf-8 -*-
"""P10.1.15.2 — Central de Evidências e autorização de prints. Imagens SINTÉTICAS (Pillow); nenhuma IA real; nada de captura de tela.

Rodar:  python -m pytest test_p10_1_15_2_evidencias.py -q
"""
import asyncio
import io
import os
import sys

import pytest
from PIL import Image
from starlette.testclient import TestClient

import claude_web as cw
from cw.obrain import claude_cli, kb
from cw.obrain import engine as eng
from cw.obrain import evidence as ev
from cw.obrain import service as svcmod
from cw.obrain.store import GLOBAL_KEY

FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts", "fake_claude.py")


def png(color=(200, 30, 30), size=(64, 48), fmt="PNG"):
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, fmt)
    return b.getvalue()


def run(c):
    return asyncio.new_event_loop().run_until_complete(c)


async def _agen(data):
    for i in range(0, len(data), 7000):
        yield data[i:i + 7000]


def code(fn, *a, **k):
    try:
        fn(*a, **k)
    except svcmod.ServiceError as e:
        return e.code
    return None


def acode(coro):
    try:
        run(coro)
    except svcmod.ServiceError as e:
        return e.code
    return None


@pytest.fixture
def S(tmp_path):
    svc = svcmod.BrainService(str(tmp_path / "data"), eng.Registry(), norm=lambda p: os.path.normcase(os.path.abspath(p)), allow_local_clone=True)
    pa, pb = tmp_path / "ProjA", tmp_path / "ProjB"
    pa.mkdir(); pb.mkdir()
    return type("S", (), dict(svc=svc, tp=tmp_path, pa=svc.norm(str(pa)), pb=svc.norm(str(pb)), ppa=str(pa)))


def imp(S, key, data, name="tela.png", **meta):
    return run(S.svc.ev_import(key, name, _agen(data), len(data), meta))


# ───────────────────────── padrão desligado, autorização, revogação ─────────────────────────
def test_desligado_por_padrao_e_agente_sem_token_e_recusado(S):
    d = S.svc.ev_list(S.pa)
    assert d["grants"] == [] and d["items"] == [] and d["prefs"]["prints"] is None
    img = png()
    for tok in ("", "orb_evd_inexistente", "orb_agt_outro", "x" * 300):
        assert acode(S.svc.ev_agent_register(tok, True, "a.png", _agen(img), len(img), {})) == "unauthorized"
    assert S.svc.ev_list(S.pa)["items"] == []          # nada foi capturado/registrado


def test_autorizar_nao_e_capturar_e_agente_registra_dentro_do_escopo(S):
    g = S.svc.ev_grant(S.pa, "project")
    assert g["token"].startswith("orb_evd_") and "SINTÉTICOS" in g["instructions"] and S.svc.ev_list(S.pa)["items"] == []     # autorização ≠ captura
    assert "token_hash" not in str(S.svc.ev_list(S.pa)["grants"]) and g["token"] not in str(S.svc.ev_list(S.pa))             # token só aparece uma vez
    img = png()
    r = run(S.svc.ev_agent_register(g["token"], True, "tela.png", _agen(img), len(img), {"description": "tela de login sintética"}))
    it = S.svc.ev_list(S.pa)["items"][0]
    assert r["id"] == it["id"] and it["source"] == "agent" and it["brain_access"] is False and it["auth_state"] == "ativa" and it["synthetic"] is True
    assert run(S.svc.ev_agent_register(g["token"], False, "a.png", _agen(img), len(img), {})) is None if False else True
    assert acode(S.svc.ev_agent_register(g["token"], False, "a.png", _agen(img), len(img), {})) == "local_only"


def test_escopo_prompt_forca_o_prompt_e_valida_referencias(S):
    S.svc.create_prompt(S.pa, "Obj", "corpo", code="P5")
    assert code(S.svc.ev_grant, S.pa, "prompt", "P99") == "bad_prompt"
    assert code(S.svc.ev_grant, S.pa, "run", "", "run_inexistente") == "bad_run"
    assert code(S.svc.ev_grant, S.pa, "tudo") == "bad_scope"
    g = S.svc.ev_grant(S.pa, "prompt", "P5")
    img = png()
    run(S.svc.ev_agent_register(g["token"], True, "a.png", _agen(img), len(img), {"prompt_code": "P1"}))      # o agente não escolhe outro prompt
    assert S.svc.ev_list(S.pa)["items"][0]["prompt_code"] == "P5"


def test_revogacao_invalida_token_corta_brain_e_preserva_ou_apaga(S):
    g = S.svc.ev_grant(S.pa, "project")
    img = png()
    run(S.svc.ev_agent_register(g["token"], True, "a.png", _agen(img), len(img), {}))
    eid = S.svc.ev_list(S.pa)["items"][0]["id"]
    S.svc.ev_update(S.pa, eid, {"brain_access": True})
    r = S.svc.ev_revoke(S.pa, g["grant"]["id"])
    assert r["grant"]["state"] == "revogada" and r["removed"] == 0
    assert acode(S.svc.ev_agent_register(g["token"], True, "b.png", _agen(img), len(img), {})) == "unauthorized"       # token morto na hora
    it = S.svc.ev_list(S.pa)["items"][0]
    assert it["auth_state"] == "revogada" and it["brain_access"] is False                  # imagem preservada; Brain perde o acesso
    g2 = S.svc.ev_grant(S.pa, "project")
    run(S.svc.ev_agent_register(g2["token"], True, "c.png", _agen(img), len(img), {}))
    assert S.svc.ev_revoke(S.pa, g2["grant"]["id"], purge=True)["removed"] == 1 and len(S.svc.ev_list(S.pa)["items"]) == 1
    assert len(os.listdir(os.path.join(S.svc.evidence._pdir(S.pa), "files"))) == 1          # purge apagou o arquivo do disco


# ───────────────────────── isolamento, caminhos e arquivos inválidos ─────────────────────────
def test_isolamento_entre_projetos_e_global(S):
    imp(S, S.pa, png(), description="só do A")
    eid = S.svc.ev_list(S.pa)["items"][0]["id"]
    assert S.svc.ev_list(S.pb)["items"] == [] and code(S.svc.ev_get, S.pb, eid) == "not_found"
    assert code(S.svc.ev_file_path, S.pb, eid) == "not_found" and code(S.svc.ev_delete, S.pb, eid) == "not_found"
    assert code(S.svc.ev_list, GLOBAL_KEY) == "bad_scope"
    gb = S.svc.ev_grant(S.pb, "project")
    run(S.svc.ev_agent_register(gb["token"], True, "b.png", _agen(png()), 100, {}))
    assert len(S.svc.ev_list(S.pb)["items"]) == 1 and len(S.svc.ev_list(S.pa)["items"]) == 1       # token de B nunca grava em A


def test_caminhos_maliciosos(S):
    imp(S, S.pa, png(), name="..\\..\\..\\evil.png")
    imp(S, S.pa, png(), name="../../x/../../fora.png")
    imp(S, S.pa, png(), name="C:\\Windows\\win.png")
    root = S.svc.evidence.root
    for dp, _, fs in os.walk(S.tp):
        assert not any(f.startswith(("evil", "fora", "win")) for f in fs)
    for it in S.svc.ev_list(S.pa)["items"]:
        assert it["path"] == f"files/{it['id']}.png" and "/" not in it["name"] and "\\" not in it["name"] and ".." not in it["name"]
    for bad in ("../x", "ev_../../a", "ev_" + "0" * 15, "", "ev_0000000000000000/../index", "EV_0000000000000000"):
        assert code(S.svc.ev_get, S.pa, bad) in ("bad_id", "not_found")
    assert code(S.svc.ev_file_path, S.pa, "..\\..\\index.json") == "bad_id"
    assert os.path.realpath(S.svc.evidence._pdir(S.pa)).startswith(os.path.realpath(root))


def test_arquivos_invalidos_sao_recusados_sem_deixar_lixo(S):
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    cases = [("a.svg", svg, "bad_format"), ("a.exe", b"MZ" + b"\0" * 50, "bad_format"), ("a.png", b"MZ\x90\0" + b"\0" * 100, "bad_signature"),
             ("a.png", b"", "empty_file"), ("a.png", b"\x89PNG\r\n\x1a\n" + b"lixo" * 40, "bad_image"), ("a.bmp", b"BM" + b"\0" * 40, "bad_format"),
             ("a.jpg", png(), "bad_signature"), ("a", png(), "bad_format"), ("a.html", b"<html>", "bad_format")]
    for name, data, want in cases:
        assert acode(S.svc.ev_import(S.pa, name, _agen(data), len(data), {})) == want, name
    assert S.svc.ev_list(S.pa)["items"] == []
    pd = S.svc.evidence._pdir(S.pa)
    leftovers = [f for dp, _, fs in os.walk(S.svc.evidence.root) for f in fs if f.endswith(".part")]
    assert leftovers == [] and not any(os.path.exists(os.path.join(pd, "files", f)) for f in (os.listdir(os.path.join(pd, "files")) if os.path.isdir(os.path.join(pd, "files")) else []))


def test_limites_de_tamanho_e_quota(S, monkeypatch):
    monkeypatch.setattr(ev, "MAX_BYTES", 2000)
    big = png(size=(400, 400), color=(1, 2, 3))
    noisy = io.BytesIO(); Image.frombytes("RGB", (64, 64), os.urandom(64 * 64 * 3)).save(noisy, "PNG")
    assert acode(S.svc.ev_import(S.pa, "g.png", _agen(noisy.getvalue()), len(noisy.getvalue()), {})) == "too_large"      # cabeçalho declara demais
    assert acode(S.svc.ev_import(S.pa, "g.png", _agen(noisy.getvalue()), None, {})) == "too_large"                      # corpo excede (sem content-length)
    monkeypatch.setattr(ev, "MAX_BYTES", 10 * 1024 * 1024)
    monkeypatch.setattr(ev, "MAX_PROJECT_ITEMS", 2)
    imp(S, S.pa, png()); imp(S, S.pa, png((1, 1, 1)))
    assert acode(S.svc.ev_import(S.pa, "z.png", _agen(png()), 100, {})) == "quota_items"


def test_segredos_na_descricao_sao_recusados_e_imagem_e_reencodada(S):
    for txt in ("senha: abc123456", "token=ghp_" + "a" * 30, "sk-" + "b" * 30, "-----BEGIN RSA PRIVATE KEY-----", "orb_evd_" + "x" * 20):
        assert acode(S.svc.ev_import(S.pa, "a.png", _agen(png()), 100, {"description": txt})) == "secret_in_text", txt
    raw = png() + b"<script>EXFIL</script>"                        # dado extra após o PNG (polyglot) não pode sobreviver
    imp(S, S.pa, raw, description="tela inicial")
    it = S.svc.ev_list(S.pa)["items"][0]
    p, _ = S.svc.ev_file_path(S.pa, it["id"])
    data = open(p, "rb").read()
    assert b"EXFIL" not in data and data.startswith(b"\x89PNG") and it["width"] == 64


# ───────────────────────── persistência, importação manual, edição ─────────────────────────
def test_persistencia_apos_reinicio_e_edicao(S):
    S.svc.create_prompt(S.pa, "Obj", "corpo", code="P3")
    imp(S, S.pa, png(), description="v1", purpose="homologação", prompt_code="P3", synthetic=True)
    svc2 = svcmod.BrainService(str(S.tp / "data"), eng.Registry(), norm=S.svc.norm, allow_local_clone=True)
    it = svc2.ev_list(S.pa)["items"][0]
    assert it["description"] == "v1" and it["prompt_code"] == "P3" and it["source"] == "manual" and it["auth_state"] == "manual"
    svc2.ev_update(S.pa, it["id"], {"description": "v2", "synthetic": False})
    it2 = svc2.ev_list(S.pa)["items"][0]
    assert it2["description"] == "v2" and it2["synthetic"] is False
    assert code(svc2.ev_update, S.pa, it["id"], {"prompt_code": "P77"}) == "bad_prompt"
    assert svc2.ev_pref(S.pa, "yes")["prefs"]["prints"] == "yes" and svc2.ev_pref(S.pa, None)["prefs"]["prints"] is None and code(svc2.ev_pref, S.pa, "talvez") == "bad_pref"
    svc2.ev_delete(S.pa, it["id"])
    assert svc2.ev_list(S.pa)["items"] == [] and not os.listdir(os.path.join(svc2.evidence._pdir(S.pa), "files"))


# ───────────────────────── consulta do Brain ─────────────────────────
def test_brain_consulta_so_metadados_liberados_e_nao_alega_ter_visto(S):
    imp(S, S.pa, png(), description="tela de cadastro zebrafish", name="cadastro.png")
    imp(S, S.pa, png((9, 9, 9)), description="outra tela zebrafish privada", name="privada.png")
    ids = [i["id"] for i in S.svc.ev_list(S.pa)["items"]]
    _, ch = S.svc._retrieve(S.pa, "zebrafish")
    assert not any("evidencias/" in c["path"] for c in ch)                          # nada liberado => nada chega ao Brain
    S.svc.ev_update(S.pa, [i["id"] for i in S.svc.ev_list(S.pa)["items"] if i["name"] == "cadastro.png"][0], {"brain_access": True})
    _, ch = S.svc._retrieve(S.pa, "zebrafish")
    ev_ch = [c for c in ch if c["path"].startswith("evidencias/")]
    assert len(ev_ch) == 1 and "NÃO foi enviada ao modelo" in ev_ch[0]["text"] and "cadastro.png" in ev_ch[0]["text"] and "privada" not in ev_ch[0]["text"]
    assert not any(c["path"].startswith("evidencias/") for c in S.svc._retrieve(S.pb, "zebrafish")[1])      # outro projeto não vê


def test_politica_de_prints_no_contexto_do_brain(S):
    g0 = S.svc._guidelines(S.svc.load_cfg(), S.pa)
    assert "EVIDÊNCIAS E PRINTS" in g0 and "Nenhuma autorização de captura ativa (desligada)" in g0 and "ainda não perguntada" in g0 and "UMA vez" in g0
    S.svc.ev_pref(S.pa, "no"); gr = S.svc.ev_grant(S.pa, "project")
    g1 = S.svc._guidelines(S.svc.load_cfg(), S.pa)
    assert "ativas: 1 (project)" in g1 and "NÃO quer prints" in g1 and gr["token"] not in g1                    # o token nunca vai ao modelo
    assert "EVIDÊNCIAS E PRINTS" not in S.svc._guidelines(S.svc.load_cfg(), GLOBAL_KEY)


# ───────────────────────── EVIDENCIAS.md na base ─────────────────────────
def test_evidencias_md_na_base_sem_imagens_e_sem_sobrescrever_arquivo_alheio(S):
    root = str(S.tp / "adapt"); kb.init_kb(root, "Base", "corporate"); kb.add_project(root, "projx", "Proj X")
    b = S.svc.add_base(root)["base"]; S.svc.associate(S.ppa, b["id"], "projx")
    imp(S, S.pa, png(), description="descrição liberada", brain_access=True)
    imp(S, S.pa, png(), description="descrição reservada")
    md = kb.read_doc(root, "projects/projx/EVIDENCIAS.md")
    assert "descrição liberada" in md and "descrição reservada" not in md and "restrita" in md and "files/ev_" in md and "PRIVADO" in md
    assert not any(f.lower().endswith((".png", ".jpg")) for _, _, fs in os.walk(root) for f in fs)      # imagens nunca vão para a base/Git
    _, ch = S.svc._retrieve(S.pa, "descrição liberada evidências")
    assert not any(c["path"].endswith("EVIDENCIAS.md") for c in ch)                                           # o índice não é um canal paralelo
    kb.write_doc(root, "projects/projx/EVIDENCIAS.md", "# meu arquivo manual\n")
    imp(S, S.pa, png((3, 3, 3)), description="nova")
    assert kb.read_doc(root, "projects/projx/EVIDENCIAS.md") == "# meu arquivo manual\n"


# ───────────────────────── HTTP ─────────────────────────
@pytest.fixture
def http(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_CLAUDE_HOME", str(tmp_path / "fakehome"))
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path / "d"))
    os.makedirs(tmp_path / "d", exist_ok=True)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    from cw import gateway_errors
    e = claude_cli.ClaudeCliSessionEngine(lambda: [sys.executable, FAKE], lambda: dict(os.environ), str(tmp_path / "wd"), classify=gateway_errors.classify)
    reg = eng.Registry(); reg.register(e)
    monkeypatch.setattr(cw, "_OB_ENGINES", reg); monkeypatch.setattr(cw, "_OB_SVC", None)
    pa, pb = tmp_path / "ProjA", tmp_path / "ProjB"
    pa.mkdir(); pb.mkdir()
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(tmp_path)])
    monkeypatch.setattr(cw.S, "paths", {f"{cw.norm(str(pa))}::aaa": str(pa), f"{cw.norm(str(pb))}::bbb": str(pb)}, raising=False)
    monkeypatch.setattr(cw.S, "session_meta", {}, raising=False)

    def client(cookie=True, origin=None, host=None):
        if host:
            async def remote_app(scope, receive, send):     # Starlette < 0.43 não aceita TestClient(client=...): troca o IP do escopo
                if scope.get("type") in ("http", "websocket"):
                    scope = dict(scope, client=(host, 5000))
                return await cw.app(scope, receive, send)
            c = TestClient(remote_app, base_url="http://testserver")
        else:
            c = TestClient(cw.app, base_url="http://testserver")
        if cookie:
            c.cookies.set("sid", cw.TOKEN)
        if origin:
            c.headers["origin"] = origin
        return c
    return type("H", (), dict(client=client, pa=str(pa), pb=str(pb)))


def test_http_importacao_visualizacao_download_e_seguranca(http):
    c = http.client()
    c.get("/api/obrain/config")
    img = png()
    r = c.post("/api/obrain/evidence/import", params={"project": http.pa, "name": "tela.png", "desc": "tela sintética", "brain": "1"}, content=img,
               headers={"content-type": "application/octet-stream"}).json()
    assert r["ok"] and r["item"]["brain_access"] is True
    eid = r["item"]["id"]
    lst = c.get("/api/obrain/evidence", params={"project": http.pa}).json()
    assert lst["items"][0]["id"] == eid and lst["prefs"]["prints"] is None and lst["grants"] == []
    f = c.get("/api/obrain/evidence/file", params={"project": http.pa, "id": eid, "inline": "1"})
    assert f.status_code == 200 and f.headers["content-type"] == "image/png" and f.headers["x-content-type-options"] == "nosniff" and "inline" in f.headers["content-disposition"]
    assert "sandbox" in f.headers["content-security-policy"]
    d = c.get("/api/obrain/evidence/file", params={"project": http.pa, "id": eid})
    assert "attachment" in d.headers["content-disposition"] and d.content[:4] == b"\x89PNG"
    th = c.get("/api/obrain/evidence/file", params={"project": http.pa, "id": eid, "thumb": "1"})
    assert th.status_code == 200 and th.headers["content-type"] == "image/jpeg"
    assert c.get("/api/obrain/evidence/file", params={"project": http.pb, "id": eid}).status_code == 404            # outro projeto
    assert c.get("/api/obrain/evidence/file", params={"project": "C:/Windows", "id": eid}).status_code == 403          # projeto não permitido
    assert c.get("/api/obrain/evidence", params={"project": "global"}).status_code == 400
    assert c.post("/api/obrain/evidence/import", params={"project": http.pa, "name": "x.svg"}, content=b"<svg/>").status_code == 415
    anon, evil = http.client(cookie=False), http.client(origin="http://evil.example")
    assert anon.get("/api/obrain/evidence", params={"project": http.pa}).status_code in (401, 403)
    assert anon.get("/api/obrain/evidence/file", params={"project": http.pa, "id": eid}).status_code in (401, 403)
    for path, body in (("/api/obrain/evidence/grant", {"project": http.pa, "scope": "project"}), ("/api/obrain/evidence/delete", {"project": http.pa, "id": eid}),
                       ("/api/obrain/evidence/pref", {"project": http.pa, "value": "yes"})):
        assert anon.post(path, json=body).status_code in (401, 403) and evil.post(path, json=body).status_code == 403
    assert c.post("/api/obrain/evidence/update", json={"project": http.pa, "id": eid, "description": "senha: abc123456"}).status_code == 422


def test_http_agente_local_com_token_e_nunca_remoto_ou_revogado(http):
    c = http.client()
    c.get("/api/obrain/config")
    g = c.post("/api/obrain/evidence/grant", json={"project": http.pa, "scope": "project", "label": "teste"}).json()
    tok, gid = g["token"], g["grant"]["id"]
    img = png()
    local = http.client(cookie=False, host="127.0.0.1")                         # agente: SEM cookie de usuário, só o token
    r = local.post("/api/obrain/evidence/agent", params={"name": "a.png", "desc": "print do agente"}, content=img, headers={"authorization": f"Bearer {tok}"})
    assert r.status_code == 200 and r.json()["ok"]
    remote = http.client(cookie=False, host="10.1.2.3")
    assert remote.post("/api/obrain/evidence/agent", params={"name": "a.png"}, content=img, headers={"authorization": f"Bearer {tok}"}).status_code == 403
    fwd = local.post("/api/obrain/evidence/agent", params={"name": "a.png"}, content=img, headers={"authorization": f"Bearer {tok}", "x-forwarded-for": "8.8.8.8"})
    assert fwd.status_code == 403                                                # atrás de proxy não vale
    assert local.post("/api/obrain/evidence/agent", params={"name": "a.png"}, content=img).status_code == 401
    assert local.post("/api/obrain/evidence/agent", params={"name": "a.png"}, content=img, headers={"authorization": "Bearer orb_evd_falso"}).status_code == 401
    assert local.get("/api/obrain/evidence/agent").status_code in (404, 405)
    assert local.get("/api/obrain/evidence", params={"project": http.pa}).status_code in (401, 403)           # o token não lê nada, nem lista
    assert len(c.get("/api/obrain/evidence", params={"project": http.pa}).json()["items"]) == 1
    assert c.post("/api/obrain/evidence/revoke", json={"project": http.pa, "id": gid}).json()["grant"]["state"] == "revogada"
    assert local.post("/api/obrain/evidence/agent", params={"name": "b.png"}, content=img, headers={"authorization": f"Bearer {tok}"}).status_code == 401
    assert len(c.get("/api/obrain/evidence", params={"project": http.pa}).json()["items"]) == 1


def test_instrucao_ao_agente_traz_o_token_isolado_em_sua_linha(S):
    g = S.svc.ev_grant(S.pa, "project")
    line = [l for l in g["instructions"].splitlines() if l.startswith("Authorization: Bearer ")][0]
    assert line == f"Authorization: Bearer {g['token']}"                     # sem ponto final colado ao token
