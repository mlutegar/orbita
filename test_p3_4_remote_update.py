# -*- coding: utf-8 -*-
"""Órbita P3.4 - autorização individual de dispositivos, transporte, porta de execução em TODOS os caminhos, atualizador local
coordenado, estado persistido incoerente e recuperação. Rodar: python -m pytest test_p3_4_remote_update.py -q
Nada instala, baixa da rede nem reinicia: Http/Popen/quit são falsos; dados em pasta temporária."""
import asyncio
import json
import logging
import os
import re
import threading
import time

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import remote_update as ru
from test_p3_3_remote_update import HOST, IDENT, OTHER, Env, idle_snap, wait_for, env as _env_fixture  # noqa: F401
from test_updater import _fast  # noqa: F401

env = _env_fixture


# ── autorização individual de dispositivos ───────────────────────────────────────────
def test_dispositivo_nao_autorizado_nao_instala_mesmo_sendo_admin_com_senha(env):
    stranger = {"uid": 7, "email": "dono@example.com", "sid": "sess-CCCC", "sid_hash": "h-cccc"}
    t = env.co.issue_ticket(stranger["sid"], 7, "t")                    # até com ticket válido para a sessão
    st, p = env.co.request_install(stranger, {"mode": "now", "ticket": t["ticket"], "nonce": "n" * 20, "idempotency_key": "i" * 20,
                                              "confirm_host": HOST, "confirm_version": t["version"]})
    assert st == 403 and p["code"] == "device_not_authorized" and env.http.downloads == 0


def test_identidade_e_a_sessao_nao_ip_nome_nem_user_agent(env):
    env.store.devices_revoke_all()
    env.store.device_authorize("sess-IPHONE-1", 7, "iPhone · Safari")
    assert env.store.device_authorized("sess-IPHONE-1", 7)
    # mesmo nome/UA/IP, outra sessão (outro cookie): NÃO autorizada
    assert not env.store.device_authorized("sess-IPHONE-2", 7)
    assert not env.store.device_authorized("iPhone · Safari", 7) and not env.store.device_authorized("", 7)
    assert not env.store.device_authorized("sess-IPHONE-1", 8)              # outro usuário
    d = env.store.devices_list()
    assert len(d) == 1 and d[0]["name"] == "iPhone · Safari" and "sess-IPHONE-1" not in json.dumps(d)


def test_lista_ultima_utilizacao_revogar_um_e_todos(env):
    env.store.devices_revoke_all()
    env.store.device_authorize("s1", 7, "iPhone")
    env.store.device_authorize("s2", 7, "Android")
    assert all(x["last_used"] is None for x in env.store.devices_list())
    env.store.device_touch("s1")
    byname = {x["name"]: x for x in env.store.devices_list()}
    assert byname["iPhone"]["last_used"] and byname["Android"]["last_used"] is None
    assert env.store.device_revoke(byname["iPhone"]["id"]) and not env.store.device_authorized("s1")
    assert env.store.device_authorized("s2") and not env.store.device_revoke("naoexiste00")
    assert env.store.devices_revoke_all() == 1 and env.store.devices_list() == []


def test_autorizacao_so_vale_com_a_permissao_ligada(env):
    env.store.disable()
    assert not env.store.device_authorized(IDENT["sid"], 7)
    env.store.enable()
    assert env.store.device_authorized(IDENT["sid"], 7)         # a lista sobrevive ao liga/desliga


def test_revogar_dispositivo_cancela_a_espera_dele(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    b = env.body(mode="when_idle")
    assert env.co.request_install(IDENT, b)[0] == 202
    env.store.device_revoke(IDENT["sid"])
    assert env.store.get_request() is None                      # o pedido some junto
    env.act["v"] = idle_snap()
    time.sleep(0.4)
    assert not env.quits and env.http.downloads == 0


def test_dispositivo_perde_autorizacao_na_espera_cancela(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, env.body(mode="when_idle"))
    with env.store.lock:                                         # autorização removida sem apagar o pedido (corrida)
        env.store.d["devices"].clear()
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED)
    assert "autoriza" in env.store.get_op()["error"] and not env.quits


# ── rotas: dispositivos, transporte, limites ───────────────────────────────────────
@pytest.fixture
def web(env, monkeypatch):
    monkeypatch.setattr(cw, "_RU", env.co)
    monkeypatch.setattr(cw, "_upd", lambda: env.u)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    st = {"ident": dict(IDENT), "local": False, "live": {}}
    monkeypatch.setattr(cw, "_ru_ident", lambda r: st["ident"])
    monkeypatch.setattr(cw, "_strict_local", lambda r: st["local"])

    async def live():
        return st["live"]
    monkeypatch.setattr(cw, "_ru_live_devices", live)

    def client(host="100.64.0.9", csrf=True, sid=IDENT["sid"], origin=None):
        async def app(scope, receive, send):
            if scope["type"] in ("http", "websocket"):
                scope = {**scope, "client": (host, 50000)}
            await cw.app(scope, receive, send)
        c = TestClient(app, base_url="http://testserver")
        c.cookies.set("sid", cw.TOKEN)
        if csrf:
            c.headers["x-orbita-csrf"] = env.store.csrf_token(sid)
        if origin:
            c.headers["origin"] = origin
        return c
    return type("W", (), dict(client=client, st=st, env=env))


def test_rotas_negam_dispositivo_nao_autorizado(web):
    web.env.store.devices_revoke_all()
    c = web.client()
    for path in ("check", "authorize", "install", "cancel", "ack"):
        r = c.post("/api/update/remote/" + path, json={})
        assert r.status_code == 403 and r.json()["code"] == "device_not_authorized", path
    s = c.get("/api/update/remote/status").json()
    assert s["device_authorized"] is False and s["can_act"] is False
    assert web.env.http.downloads == 0


def test_gerenciar_dispositivos_so_no_computador(web):
    c = web.client()
    for m, path in (("get", "devices"), ("post", "devices/authorize"), ("post", "devices/revoke"), ("post", "devices/revoke-all")):
        r = getattr(c, m)("/api/update/remote/" + path)
        assert r.status_code == 403 and r.json()["code"] == "not_local", path
    web.st["local"] = True
    assert web.client(origin="https://evil.example").post("/api/update/remote/devices/authorize", json={"ref": "x"}).json()["code"] == "bad_origin"


def test_autorizar_listar_revogar_pelo_computador(web):
    web.env.store.devices_revoke_all()
    web.st["local"] = True
    ref = __import__("hashlib").sha256(b"SESSAO-PAREADA-IPHONE").hexdigest()[:10]
    web.st["live"] = {ref: {"sid": "SESSAO-PAREADA-IPHONE", "uid": 7, "name": "iPhone · Safari",
                            "paired_at": "2026-12-10T10:00:00", "last_seen_at": "2026-12-10T11:00:00"}}
    c = web.client()
    d = c.get("/api/update/remote/devices").json()["devices"]
    assert d == [{"ref": ref, "name": "iPhone · Safari", "paired_at": "2026-12-10T10:00:00", "last_seen_at": "2026-12-10T11:00:00",
                  "authorized": False, "authorized_at": None, "last_used": None}]
    assert "SESSAO-PAREADA-IPHONE" not in c.get("/api/update/remote/devices").text       # o id da sessão nunca sai do servidor
    assert c.post("/api/update/remote/devices/authorize", json={"ref": "inexistente"}).status_code == 404
    assert c.post("/api/update/remote/devices/authorize", json={"ref": ref}).json()["ok"]
    assert web.env.store.device_authorized("SESSAO-PAREADA-IPHONE", 7)
    d = c.get("/api/update/remote/devices").json()["devices"][0]
    assert d["authorized"] and d["authorized_at"]
    assert c.post("/api/update/remote/devices/revoke", json={"ref": ref}).json()["ok"]
    assert not web.env.store.device_authorized("SESSAO-PAREADA-IPHONE", 7)
    c.post("/api/update/remote/devices/authorize", json={"ref": ref})
    assert c.post("/api/update/remote/devices/revoke-all").json()["removed"] >= 1 and web.env.store.devices_list() == []


def test_autorizar_dispositivo_em_vps_e_recusado(web):
    web.st["local"] = True
    web.env.co.kind = "server"
    r = web.client().post("/api/update/remote/devices/authorize", json={"ref": "x"})
    assert r.status_code == 409 and r.json()["code"] == "unsupported"


def test_transporte_protegido_para_senha_e_ticket(web):
    web.env.store.device_authorize(IDENT["sid"], 7, "iPhone")
    for path in ("authorize", "install"):
        lan = web.client(host="192.168.1.50").post("/api/update/remote/" + path, json={})          # HTTP puro na rede local
        assert lan.status_code == 403 and lan.json()["code"] == "insecure_transport", path
    spoof = web.client(host="192.168.1.50")
    spoof.headers["x-forwarded-proto"] = "https"
    spoof.headers["cf-visitor"] = '{"scheme":"https"}'
    assert spoof.post("/api/update/remote/authorize", json={}).json()["code"] == "insecure_transport"   # cabeçalho forjado não vale
    ok = web.client(host="100.101.102.103").post("/api/update/remote/authorize", json={"password": ""})
    assert ok.json()["code"] != "insecure_transport"                                                      # Tailscale: cifrado pela VPN
    assert web.client(host="127.0.0.1").post("/api/update/remote/authorize", json={}).json()["code"] != "insecure_transport"


def test_unidades_de_transporte():
    class Rq:
        def __init__(self, host, scheme="http", headers=None):
            self.client = type("C", (), {"host": host})()
            self.url = type("U", (), {"scheme": scheme})()
            self.headers = headers or {}
    assert cw._ru_secure_transport(Rq("203.0.113.5", "https"))
    assert not cw._ru_secure_transport(Rq("203.0.113.5", "http", {"x-forwarded-proto": "https"}))
    assert cw._ru_tailscale_peer("100.64.0.1") and cw._ru_tailscale_peer("100.127.255.254") and cw._ru_tailscale_peer("fd7a:115c:a1e0::1")
    assert not cw._ru_tailscale_peer("100.128.0.1") and not cw._ru_tailscale_peer("192.168.0.2") and not cw._ru_tailscale_peer("lixo")


def test_senha_e_ticket_nao_vazam_em_logs_nem_auditoria(web, monkeypatch, caplog):
    async def verify(email, password):
        return {"id": 7, "email": email} if password == "SenhaMuitoSecreta!1" else None
    monkeypatch.setattr(cw._db, "verify_password", verify)
    caplog.set_level(logging.DEBUG)
    c = web.client()
    t = c.post("/api/update/remote/authorize", json={"password": "SenhaMuitoSecreta!1"}).json()
    c.post("/api/update/remote/authorize", json={"password": "outra-errada-123"})
    c.post("/api/update/remote/install", json={"mode": "now", "ticket": t["ticket"], "nonce": "n" * 20, "idempotency_key": "i" * 20,
                                               "confirm_host": HOST, "confirm_version": t["version"]})
    blob = caplog.text + open(web.env.store.audit_path, encoding="utf-8").read() + str(web.env.co.view("s"))
    for secret in ("SenhaMuitoSecreta!1", "outra-errada-123", t["ticket"], web.env.store.d["secret"], IDENT["sid"]):
        assert secret not in blob
    assert "?t=" not in str(c.get("/api/update/remote/status").json())


def test_limite_de_tentativas_de_instalar_com_ticket_invalido(web):
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()
    c = web.client()
    body = {"mode": "now", "ticket": "lixo", "nonce": "n" * 20, "idempotency_key": "", "confirm_host": HOST, "confirm_version": "x"}
    codes = []
    for i in range(8):
        codes.append(c.post("/api/update/remote/install", json=dict(body, idempotency_key=f"chave-{i:016d}")).status_code)
    assert 429 in codes and codes[0] in (403, 409)
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def test_autorizacao_de_atualizar_nao_alcanca_claude_code_tailscale_nem_comandos(web):
    c = web.client()                                               # dispositivo totalmente autorizado, no Tailscale
    for m, path in (("post", "/api/claude-runtime/update"), ("post", "/api/tailscale/connect"), ("post", "/api/tailscale/ping"),
                    ("post", "/api/claude/cli/set"), ("post", "/api/update/install"), ("post", "/api/update/settings")):
        r = getattr(c, m)(path, json={"confirm": True, "path": "C:/x"})
        assert r.status_code == 403, path
    assert web.env.http.downloads == 0 and web.env.launched == []


def test_apagar_dispositivo_pelo_fluxo_existente_remove_a_autorizacao(web, monkeypatch):
    web.env.store.device_authorize("SESS-DEV", 7, "iPhone")

    async def dele(uid, sid):
        return True
    monkeypatch.setattr(cw._db, "delete_device_session", dele)
    monkeypatch.setattr(cw, "_ru_coordinator", lambda: web.env.co)

    class R:
        state = type("S", (), {"user": {"id": 7}})()
        cookies = {}

        async def json(self):
            return {"id": "SESS-DEV"}
    r = asyncio.run(cw.api_devices_revoke(R()))
    assert r.status_code == 200 and not web.env.store.device_authorized("SESS-DEV", 7)


# ── porta de execução em TODOS os caminhos ──────────────────────────────────────────
@pytest.fixture
def frozen():
    cw.UPDATE_GATE.frozen = True
    yield
    cw.UPDATE_GATE.unfreeze()
    assert cw.UPDATE_GATE.admitted == 0


def test_todos_os_caminhos_de_execucao_recusam_com_a_porta_congelada(frozen, monkeypatch):
    events = []
    monkeypatch.setattr(cw, "emit", lambda key, ev: events.append(("emit", ev)))
    monkeypatch.setattr(cw, "term_push", lambda *a, **k: events.append(("term", a)))
    monkeypatch.setattr(cw, "_run_state", lambda *a, **k: None)

    async def boom(*a, **k):
        raise AssertionError("executou durante a atualização")
    for n in ("_run_send_impl", "_run_send_codex_impl", "_run_send_antigravity_impl", "_run_shell_cmd_impl", "_run_terminal_cmd_impl"):
        monkeypatch.setattr(cw, n, boom)
    asyncio.run(cw.run_send("x", "k"))
    asyncio.run(cw.run_send_codex("x", "k"))
    asyncio.run(cw.run_send_antigravity("x", "k"))
    asyncio.run(cw.run_shell_cmd("echo", ".", "k"))
    asyncio.run(cw.run_terminal_cmd("echo", ".", "k", "main"))
    assert len(events) == 5
    c = TestClient(cw.app, base_url="http://testserver")
    c.cookies.set("sid", cw.TOKEN)
    for path, body in (("/api/ask", {"message": "oi"}), ("/api/ask-image", {}), ("/api/improve-prompt", {"text": "x"}),
                       ("/api/usage/plan", {}), ("/api/v1/agents/run", {})):
        r = c.post(path, json=body)
        if path.startswith("/api/v1/agents"):
            assert r.status_code in (401, 503)          # recusado pela porta (503) ou pela credencial própria
        elif path == "/api/ask-image":
            assert r.status_code in (400, 503)
        else:
            assert r.status_code in (404, 405, 503) or r.json().get("code") == "update_in_progress", (path, r.status_code)


def test_agent_gateway_corre_pela_porta_e_conta_como_atividade(frozen, monkeypatch):
    called = []

    async def fake_start(integ, body):
        called.append(1)
        return 200, {}
    monkeypatch.setattr(cw.AGENTS, "start", fake_start)
    monkeypatch.setattr(cw, "_agents_auth", lambda r: ({"id": "i"}, None))

    class R:
        async def json(self):
            return {}
    r = asyncio.run(cw.api_agents_run(R()))
    assert r.status_code == 503 and not called


def test_atividade_inclui_agentes_terminais_e_execucoes_do_gateway(monkeypatch):
    class Run:
        status = "running"
    monkeypatch.setattr(cw.AGENTS, "runs", {"r1": Run()})
    a = cw._ru_activity()
    assert a["known"] and not a["idle"] and a["running_tools"] >= 1
    monkeypatch.setattr(cw.AGENTS, "runs", {})
    monkeypatch.setitem(cw.S.busy, "kx", True)
    assert not cw._ru_activity()["idle"]
    monkeypatch.delitem(cw.S.busy, "kx")
    cw.UPDATE_GATE.admit()
    try:
        assert not cw._ru_activity()["idle"]
    finally:
        cw.UPDATE_GATE.release()


def test_inventario_de_subprocessos_todo_novo_caminho_precisa_ser_classificado():
    """Falha se surgir um create_subprocess_* fora de função já classificada (protegida pela porta ou isenta de propósito)."""
    gated = {"api_ask", "api_ask_stream", "api_ask_image", "api_improve_prompt", "api_usage_plan", "_run_shell_cmd_impl",
             "_run_terminal_cmd_impl"}   # (o motor do Brain mora em cw/obrain/claude_cli.py e usa _OB_GATE)
    exempt = {"_frontend_watch_loop"}                   # observa o build do front em desenvolvimento; não executa trabalho do usuário
    src = open(os.path.join(os.path.dirname(cw.__file__), "claude_web.py"), encoding="utf-8").read().splitlines()
    found, cur = set(), None
    for line in src:
        m = re.match(r"^(?:async )?def (\w+)\(", line)
        if m:
            cur = m.group(1)
        if re.search(r"\bawait asyncio\.create_subprocess_(exec|shell)\(|=\s*await asyncio\.create_subprocess_(exec|shell)\(", line) \
                or re.search(r"asyncio\.create_subprocess_(exec|shell)\(", line) and not line.lstrip().startswith(("#", '"')):
            found.add(cur)
    assert found, "inventário vazio: regex quebrada"
    assert found <= gated | exempt, f"caminho de execução sem a porta da atualização: {sorted(found - gated - exempt)}"
    for fn in gated - {"api_ask", "api_ask_stream", "api_ask_image"}:
        assert fn in found


def test_sdk_do_chat_e_codex_so_nascem_dentro_das_run_send():
    """Quem chama client.query/turn é o run_send* (gated); o Telegram usa HTTP local (/api/send, /api/ask) e herda a porta."""
    src = open(os.path.join(os.path.dirname(cw.__file__), "claude_web.py"), encoding="utf-8").read()
    assert "async def run_send(" in src and "UPDATE_GATE.admit()" in src
    tg = open(os.path.join(os.path.dirname(cw.__file__), "cw", "telegram_bot.py"), encoding="utf-8").read()
    assert "create_subprocess" not in tg and "ClaudeSDKClient" not in tg


def test_corrida_entre_caminhos_diferentes_e_congelamento():
    """Execuções de vários caminhos (chat, gateway, terminal, agente) × instalação: nenhuma admitida depois do congelamento."""
    for _ in range(200):
        g = ru.UpdateGate()
        n = 8
        bar = threading.Barrier(n + 1)
        res = []

        def path():
            bar.wait()
            if g.admit():
                res.append(("in", time.monotonic()))
        ts = [threading.Thread(target=path) for _ in range(n)]
        out = {}

        def installer():
            bar.wait()
            out["ok"], out["t"] = g.try_freeze(lambda: idle_snap())[0], time.monotonic()
        ti = threading.Thread(target=installer)
        [t.start() for t in ts]; ti.start()
        [t.join() for t in ts]; ti.join()
        if out["ok"]:
            assert g.admitted == 0                      # congelou ⇒ ninguém tinha entrado
        else:
            assert g.admitted >= 1                      # não congelou ⇒ alguém estava dentro
        assert g.frozen == out["ok"]


# ── atualizador local e remoto compartilham a coordenação ───────────────────────────
def test_local_instala_ocioso_com_a_mesma_porta_e_persiste_antes_de_reiniciar(env):
    st, p = env.co.local_install(False)
    assert st == 202 and p["op"]["mode"] == "local"
    assert wait_for(lambda: env.quits) and env.gate.frozen
    assert env.quit_state == [ru.RESTARTING]
    assert ru.Store(str(env.tmp)).get_op()["state"] == ru.RESTARTING


def test_local_com_atividade_pede_confirmacao_e_force_congela_sem_matar_nada(env):
    env.act["v"] = idle_snap(busy_tabs=2)
    st, p = env.co.local_install(False)
    assert st == 409 and p["code"] == "busy" and p["busy"] == 2 and not env.gate.frozen and env.http.downloads == 0
    st, p = env.co.local_install(True)                              # confirmação explícita do usuário no PC
    assert st == 202 and env.gate.frozen
    assert wait_for(lambda: env.quits)


def test_local_com_estado_desconhecido_nunca_instala_nem_com_force(env):
    env.act["v"] = ru.summarize(0, 0, 0, 0, 0, known=False)
    for force in (False, True):
        st, p = env.co.local_install(force)
        assert st == 409 and p["code"] == "activity_unknown"
    assert not env.gate.frozen and env.http.downloads == 0


def test_local_e_remoto_nao_rodam_ao_mesmo_tempo(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, env.body(mode="when_idle"))
    st, p = env.co.local_install(True)
    assert st == 409 and p["code"] == "already_active" and not env.gate.frozen
    env.co.cancel("t")
    env.act["v"] = idle_snap()
    assert env.co.local_install(False)[0] == 202


def test_falha_local_descongela(env):
    env.http.payload = env.http.payload + b"!"
    assert env.co.local_install(False)[0] == 202
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED, 40)
    assert not env.gate.frozen and not env.quits and env.store.d["history"][0]["state"] == ru.FAILED


def test_rota_local_antiga_usa_o_coordenador(web, monkeypatch):
    monkeypatch.setattr(cw, "_is_local_request", lambda r: True)
    web.env.act["v"] = idle_snap(busy_tabs=1)
    monkeypatch.setattr(cw, "_upd", lambda: web.env.u)
    r = web.client(host="127.0.0.1").post("/api/update/install", json={})
    assert r.status_code == 409 and r.json()["busy"] == 1
    r = web.client(host="127.0.0.1").post("/api/update/install", json={"force": True})
    assert r.status_code == 200 and wait_for(lambda: web.env.quits) and web.env.gate.frozen


# ── espera agendada: estado persistido incoerente, restart, versão mudou ─────────────────
def _req(env, **over):
    r = {"id": "upd_1", "version": "0.2.0-rc3", "sha256": "a" * 64, "mode": "when_idle", "epoch": env.store.epoch, "at": time.time(),
         "sid": IDENT["sid"], "uid": 7}
    r.update(over)
    return r


@pytest.mark.parametrize("over,frag", [
    ({"epoch": "outro"}, "revogada"), ({"mode": "xx"}, "inválidos"), ({"version": "0.1.0"}, "divergem"),
    ({"sid": ""}, "incompleta"), ({"sha256": None}, "incompleta"), ({"at": "ontem"}, "inválidos"),
])
def test_estado_persistido_incoerente_nao_prossegue(env, over, frag):
    req = _req(env, **over)
    op = {"id": "upd_1", "version": "0.2.0-rc3", "state": ru.WAITING}
    assert frag in ru.validate_request(req, op, env.store.epoch, "0.2.0-rc2", lambda a, b: a > b)


def test_validate_request_ok_e_versao_nao_mais_nova():
    req = {"id": "u", "version": "0.2.0-rc3", "sha256": "a", "mode": "now", "epoch": "e", "sid": "s", "uid": 1, "at": 1.0}
    op = {"id": "u", "version": "0.2.0-rc3"}
    assert ru.validate_request(req, op, "e", "0.2.0-rc2", lambda a, b: True) == ""
    assert "mais nova" in ru.validate_request(req, op, "e", "0.2.0-rc3", lambda a, b: False)
    assert "ausente" in ru.validate_request(None, op, "e", "x", lambda a, b: True)


def test_resume_com_estado_incoerente_cancela_e_nao_instala(env):
    env.co.stop(); time.sleep(0.1)
    env.store.set_op({"id": "upd_1", "version": "0.2.0-rc3", "state": ru.WAITING, "boot_id": "antigo"})
    env.store.set_request(_req(env, version="0.2.0-rc3", id="OUTRO"))            # id diverge da operação
    co = ru.Coordinator(env.store, env.u, ru.UpdateGate(), lambda: idle_snap(), lambda: env.quits.append(9), host=HOST,
                        kind="desktop", running_version="0.2.0-rc2", poll=0.05)
    co.started = 0
    assert co.resume_waiting() is False
    assert env.store.get_op()["state"] == ru.FAILED and env.store.get_request() is None
    time.sleep(0.3)
    assert 9 not in env.quits and env.http.downloads == 0


def test_espera_sem_operacao_ou_operacao_sem_pedido_nao_prossegue(env):
    env.store.set_request(_req(env))                                             # pedido sem operação
    assert env.co.resume_waiting() is False and env.store.get_request() is None
    env.store.set_op({"id": "u", "version": "0.2.0-rc3", "state": ru.WAITING})   # operação sem pedido
    assert env.co.resume_waiting() is False


def test_arquivo_de_estado_corrompido_recomeca_desligado(tmp_path):
    p = tmp_path / ru.STATE_FILE
    p.write_text("{isto não é json", encoding="utf-8")
    s = ru.Store(str(tmp_path))
    assert s.corrupt and not s.enabled and s.get_request() is None and s.devices_list() == []


def test_computador_reiniciado_na_espera_e_a_versao_ja_e_a_do_alvo(env):
    """Reiniciou durante a espera e o usuário já atualizou pelo PC: conclui (não reinstala) e limpa o pedido."""
    env.co.stop(); time.sleep(0.1)
    env.store.set_op({"id": "upd_1", "version": "0.2.0-rc3", "state": ru.WAITING, "boot_id": "antigo"})
    env.store.set_request(_req(env))
    co = ru.Coordinator(env.store, env.u, ru.UpdateGate(), lambda: idle_snap(), lambda: env.quits.append(9), host=HOST,
                        kind="desktop", running_version="0.2.0-rc3", poll=0.05)
    new = co.reconcile_on_boot()
    assert new["state"] == ru.DONE and env.store.get_request() is None and env.store.d["history"][0]["state"] == ru.DONE


def test_sucesso_exige_backend_funcional(env):
    env.store.set_op({"id": "u", "version": "0.2.0-rc3", "state": ru.RESTARTING, "boot_id": "antigo"})
    co = ru.Coordinator(env.store, env.u, ru.UpdateGate(), lambda: idle_snap(), lambda: None, host=HOST, kind="desktop",
                        running_version="0.2.0-rc3")
    new = co.reconcile_on_boot(healthy=False, health_reason="OperationalError")
    assert new["state"] == ru.FAILED and "não está funcional" in new["error"] and "OperationalError" in new["error"]
    env.store.set_op({"id": "u2", "version": "0.2.0-rc3", "state": ru.RESTARTING, "boot_id": "antigo"})
    assert co.reconcile_on_boot(healthy=True)["state"] == ru.DONE


def test_versao_disponivel_muda_durante_a_espera(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, env.body(mode="when_idle"))
    import copy
    env.http.manifest = copy.deepcopy(env.http.manifest)
    env.http.manifest["version"] = "0.2.0-rc4"                                   # saiu outra versão enquanto esperava
    env.http.releases[0]["tag_name"] = "v0.2.0-rc4"
    env.act["v"] = idle_snap()
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED)
    assert env.http.downloads == 0 and not env.quits and not env.gate.frozen


# ── recuperação de falhas ────────────────────────────────────────────────────────────
def test_download_interrompido_limpa_parcial_e_descongela(env, monkeypatch):
    def broken(url, dest, size, progress=None):
        with open(dest, "wb") as f:
            f.write(b"x" * 10)
        raise OSError("conexão perdida")
    monkeypatch.setattr(env.http, "download", broken)
    assert env.co.request_install(IDENT, env.body())[0] == 202
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED, 12)
    assert not env.gate.frozen and not env.quits
    assert not [f for f in os.listdir(os.path.join(str(env.tmp), "updates")) if f.endswith(".part")]


def test_aplicativo_encerrado_durante_o_download_vira_falha_no_proximo_boot(env):
    env.store.set_op({"id": "u", "version": "0.2.0-rc3", "state": ru.DOWNLOADING, "boot_id": "morto"})
    new, ch = ru.reconcile(env.store.get_op(), "0.2.0-rc2", None, time.time(), "novo")
    assert ch and new["state"] == ru.FAILED and "nada foi instalado" in new["error"]


def test_manifesto_invalido_ilegivel(env):
    env.http.manifest = {"nao": "e um manifesto"}
    assert env.co.request_install(IDENT, env.body())[0] == 202
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED)
    assert env.http.downloads == 0 and not env.gate.frozen


def test_falha_ao_reiniciar_descongela_e_preserva_a_versao(env):
    def quit_boom():
        raise RuntimeError("janela não fechou")
    env.co.quit_cb = quit_boom
    assert env.co.request_install(IDENT, env.body())[0] == 202
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED, 15)
    assert not env.gate.frozen and "fechar" in env.store.get_op()["error"].lower() or "fechou" in env.store.get_op()["error"].lower()


def test_historico_guarda_o_resultado(env):
    env.co.request_install(IDENT, env.body())
    assert wait_for(lambda: env.quits)
    new, _ = ru.reconcile(env.store.get_op(), "0.2.0-rc3", None, time.time(), "novo")
    env.store.set_op(new)
    env.store.history_add(new)
    v = env.co.view("s", local=True)
    assert v["history"][0]["state"] == ru.DONE and v["history"][0]["version"] == "0.2.0-rc3"
    assert v["devices"] and v["devices_count"] == 2 and "csrf" in v


def test_prompts_nunca_sao_reexecutados_no_boot_nem_na_retomada(env, monkeypatch):
    async def boom(*a, **k):
        raise AssertionError("reexecutou")
    for n in ("run_send", "run_send_codex", "run_send_antigravity", "run_shell_cmd", "run_terminal_cmd"):
        monkeypatch.setattr(cw, n, boom)
    env.store.set_op({"id": "u", "version": "0.2.0-rc3", "state": ru.RESTARTING, "boot_id": "antigo"})
    env.co.reconcile_on_boot()
    env.co.resume_waiting()
    assert cw.RUNS.mark_orphans_unknown.__doc__ and "NUNCA reexecutadas" in cw.RUNS.mark_orphans_unknown.__doc__
