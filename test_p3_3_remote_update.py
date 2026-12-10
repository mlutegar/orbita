# -*- coding: utf-8 -*-
"""Órbita P3.3 - atualização remota pelo celular. Rodar: python -m pytest test_p3_3_remote_update.py -q
Nada aqui instala, baixa da rede, fecha ou reinicia o Órbita: Http/Popen/quit são falsos e o diretório de dados é temporário."""
import json
import os
import threading
import time

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import remote_update as ru
from cw import updater as up
from test_updater import FakeHttp, _fake_popen, _fast, _keypair, _updater

HOST = "pc-casa"
IDENT = {"uid": 7, "email": "dono@example.com", "sid": "sess-AAAA", "sid_hash": "h-aaaa"}
OTHER = {"uid": 7, "email": "dono@example.com", "sid": "sess-BBBB", "sid_hash": "h-bbbb"}


class Env:
    pass


def wait_for(cond, t=8.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


def idle_snap(**kw):
    return ru.summarize(**{**dict(busy_tabs=0, queued_blocking=0, queued_idle=0, running_tools=0, pending_ops=0), **kw})


@pytest.fixture
def env(tmp_path, monkeypatch):
    e = Env()
    k, pub = _keypair()
    e.u, e.http = _updater(tmp_path, k, pub)
    e.u.set_settings(channel="rc")
    e.u.check()
    _fast(e.u)
    e.launched = []
    _fake_popen(monkeypatch, e.launched)
    e.store = ru.Store(str(tmp_path))
    e.store.enable()
    e.store.device_authorize(IDENT["sid"], 7, "iPhone")
    e.store.device_authorize(OTHER["sid"], 7, "iPad")
    e.gate = ru.UpdateGate()
    e.act = {"v": idle_snap()}
    e.quits = []
    e.quit_state = []
    e.valid = {"v": True}

    def quit_cb():
        e.quit_state.append((e.store.get_op() or {}).get("state"))      # estado EM DISCO no instante do fechamento
        e.quits.append(1)

    e.co = ru.Coordinator(e.store, e.u, e.gate, lambda: e.act["v"], quit_cb, host=HOST, kind="desktop",
                          running_version="0.2.0-rc2", identity_valid_fn=lambda r: e.valid["v"], poll=0.05)
    e.co.started = 0            # sem a carência de subida
    e.k, e.pub, e.tmp = k, pub, tmp_path

    def body(ident=IDENT, mode="now", **over):
        t = e.co.issue_ticket(ident["sid"], ident["uid"], "t")
        b = {"mode": mode, "ticket": t["ticket"], "nonce": os.urandom(12).hex(), "idempotency_key": os.urandom(12).hex(),
             "confirm_host": HOST, "confirm_version": t["version"]}
        b.update(over)
        return b
    e.body = body
    yield e
    e.co.stop()


# ── identificação e permissão ───────────────────────────────────────────────────
def test_view_identifica_computador_e_versao(env):
    v = env.co.view("s")
    assert v["instance"]["host"] == HOST and v["instance"]["kind"] == "desktop" and v["version"] == "0.2.0-rc2"
    assert v["available"]["version"] == "0.2.0-rc3" and v["enabled"] and v["supported"]
    assert "sha256" not in json.dumps(v)          # o hash nunca vai ao navegador; o servidor confere sozinho
    assert v["csrf"]


def test_permissao_desabilitada_bloqueia(env):
    b = env.body()
    env.store.disable()
    st, p = env.co.request_install(IDENT, b)
    assert st == 403 and p["code"] == "remote_disabled" and env.http.downloads == 0


def test_permissao_revogada_invalida_ticket_e_csrf(env):
    b = env.body()
    tok = env.store.csrf_token(IDENT["sid"])
    env.store.disable()
    env.store.enable()                              # nova habilitação = novo epoch
    assert not env.store.csrf_ok(IDENT["sid"], tok)
    st, p = env.co.request_install(IDENT, b)
    assert st == 403 and p["code"] == "ticket_mismatch"


def test_vps_docker_nao_instala_instalador_desktop(env, tmp_path):
    co = ru.Coordinator(env.store, env.u, env.gate, lambda: idle_snap(), lambda: None, host="vps", kind="server",
                        running_version="0.2.0-rc2")
    assert not co.supported() and "VPS" in co.unsupported_reason() and "deploy" in co.unsupported_reason()
    st, p = co.request_install(IDENT, {"mode": "now"})
    assert st == 409 and p["code"] == "unsupported" and env.http.downloads == 0 and env.launched == []
    assert ru.instance_kind(True, True, "windows") == "server" and ru.instance_kind(False, False, "windows") == "source"
    assert ru.instance_kind(True, False, "linux") == "unsupported_platform"


# ── ticket, nonce, idempotência, confirmação ─────────────────────────────────────────
def test_confirmacao_exige_computador_e_versao(env):
    for over in ({"confirm_host": "outro-pc"}, {"confirm_version": "0.2.0-rc9"}, {"confirm_host": ""}):
        st, p = env.co.request_install(IDENT, env.body(**over))
        assert st == 409 and p["code"] == "confirm_mismatch"
    assert env.http.downloads == 0 and env.store.get_op() is None


def test_ticket_invalido_expirado_de_outra_sessao_e_replay(env):
    st, p = env.co.request_install(IDENT, env.body(ticket="lixo"))
    assert st == 403 and p["code"] == "ticket_invalid"
    st, p = env.co.request_install(IDENT, env.body(ticket="00." + "0" * 64))
    assert st == 403
    b = env.body(ident=OTHER)                                       # ticket emitido para OUTRA sessão
    st, p = env.co.request_install(IDENT, b)
    assert st == 403 and p["code"] == "ticket_mismatch"
    tgt = env.u.target()
    t, _ = env.store.make_ticket(IDENT["sid"], 7, tgt["version"], tgt["sha256"], now=time.time() - 1000)
    st, p = env.co.request_install(IDENT, env.body(ticket=t))
    assert st == 403 and p["code"] == "ticket_expired"
    # ticket de outro SHA (instalador trocado) não vale
    t, _ = env.store.make_ticket(IDENT["sid"], 7, tgt["version"], "0" * 64)
    st, p = env.co.request_install(IDENT, env.body(ticket=t))
    assert st == 403 and p["code"] == "ticket_mismatch"
    assert env.http.downloads == 0


def test_replay_do_ticket_e_do_nonce(env):
    b = env.body(mode="when_idle")
    env.act["v"] = idle_snap(busy_tabs=1)
    st, p = env.co.request_install(IDENT, b)
    assert st == 202
    env.co.cancel("t")
    b2 = dict(b, idempotency_key=os.urandom(12).hex())              # mesmo ticket+nonce, outra chave de idempotência
    st, p = env.co.request_install(IDENT, b2)
    assert st == 409 and p["code"] == "replay"
    b3 = env.body(mode="when_idle", nonce=b["nonce"])               # ticket novo, nonce repetido
    st, p = env.co.request_install(IDENT, b3)
    assert st == 409 and p["code"] == "replay"


def test_idempotencia_mesma_chave_nao_dispara_duas_vezes(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    b = env.body(mode="when_idle")
    st1, p1 = env.co.request_install(IDENT, b)
    st2, p2 = env.co.request_install(IDENT, b)                      # retry do navegador
    assert st1 == st2 == 202 and p2.get("idempotent_replay") and p1["op"]["id"] == p2["op"]["id"]
    st3, p3 = env.co.request_install(IDENT, dict(b, mode="now"))    # mesma chave, pedido diferente
    assert st3 == 409 and p3["code"] == "idempotency_conflict"
    d = env.co._driver
    env.co.request_install(IDENT, b)
    assert env.co._driver is d
    env.co.cancel("t")


def test_cliente_nao_escolhe_url_arquivo_nem_comando(env):
    b = env.body(url="https://evil.example/x.exe", path="C:/x.exe", cmd="calc", installer="C:/evil.exe", sha256="0" * 64,
                 argv=["powershell"])
    st, p = env.co.request_install(IDENT, b)
    assert st == 202
    assert wait_for(lambda: env.quits), env.store.get_op()
    assert env.http.downloads == 1
    assert env.launched and env.launched[0][0][0] == "powershell" and "evil" not in json.dumps(env.launched[0][0])
    assert os.path.basename(env.u.target()["name"]) == "Orbita-Setup-0.2.0-rc3.exe"


# ── atividade, espera e instalação ───────────────────────────────────────────────────
def test_atualizar_agora_com_execucao_ativa_nao_instala(env):
    env.act["v"] = idle_snap(busy_tabs=2, running_tools=1)
    st, p = env.co.request_install(IDENT, env.body(mode="now"))
    assert st == 409 and p["code"] == "busy" and p["activity"]["busy_tabs"] == 2
    assert env.http.downloads == 0 and not env.quits and env.store.get_request() is None


def test_estado_desconhecido_nunca_instala(env):
    env.act["v"] = ru.summarize(0, 0, 0, 0, 0, known=False)
    st, p = env.co.request_install(IDENT, env.body(mode="now"))
    assert st == 409 and p["code"] == "activity_unknown"
    env.co.activity_fn = lambda: (_ for _ in ()).throw(RuntimeError("x"))     # a consulta explode
    assert env.co.activity()["known"] is False and not env.co.activity()["idle"]
    g = ru.UpdateGate()
    assert g.try_freeze(lambda: (_ for _ in ()).throw(RuntimeError("x")))[0] is False and not g.frozen
    assert g.try_freeze(lambda: {"known": False, "idle": True})[0] is False
    assert env.http.downloads == 0


def test_carencia_de_subida_e_desconhecida(env):
    env.co.started = time.time()
    assert env.co.activity()["known"] is False


def test_aguarda_execucoes_e_instala_quando_terminam(env):
    env.act["v"] = idle_snap(busy_tabs=1, queued_blocking=2)
    st, p = env.co.request_install(IDENT, env.body(mode="when_idle"))
    assert st == 202 and p["op"]["state"] == ru.WAITING
    time.sleep(0.4)
    assert env.http.downloads == 0 and not env.quits and not env.gate.frozen         # NÃO encerra sessões
    saved = ru.Store(str(env.tmp))                                                   # outro "processo" lê o disco
    assert saved.get_request()["version"] == "0.2.0-rc3" and saved.get_op()["state"] == ru.WAITING
    env.act["v"] = idle_snap()                                                       # tudo terminou
    assert wait_for(lambda: env.quits)
    assert env.http.downloads == 1 and env.gate.frozen
    assert env.quit_state == [ru.RESTARTING]          # RESTARTING já estava em disco quando o app fechou
    assert ru.Store(str(env.tmp)).get_op()["state"] == ru.RESTARTING


def test_solicitacao_sobrevive_ao_fechar_o_navegador_e_ao_reiniciar_o_orbita(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, env.body(mode="when_idle"))
    env.co.stop()
    time.sleep(0.2)
    # "novo processo": novo Store/Coordinator sobre o mesmo diretório
    store2 = ru.Store(str(env.tmp))
    co2 = ru.Coordinator(store2, env.u, ru.UpdateGate(), lambda: env.act["v"], lambda: env.quits.append(2), host=HOST,
                         kind="desktop", running_version="0.2.0-rc2", identity_valid_fn=lambda r: True, poll=0.05)
    co2.started = 0
    co2.reconcile_on_boot()
    assert store2.get_op()["state"] == ru.WAITING                  # continua esperando
    assert co2.resume_waiting()
    d = co2._driver
    co2.resume_waiting()
    assert co2._driver is d and d.is_alive()                       # sem consumidor duplicado
    env.act["v"] = idle_snap()
    assert wait_for(lambda: 2 in env.quits)
    co2.stop()


def test_cancelar_a_espera(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, env.body(mode="when_idle"))
    st, p = env.co.cancel("t")
    assert st == 200 and env.store.get_request() is None
    env.act["v"] = idle_snap()
    time.sleep(0.4)
    assert env.http.downloads == 0 and not env.quits


def test_revogar_permissao_durante_a_espera(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, env.body(mode="when_idle"))
    env.co.revoke()
    env.act["v"] = idle_snap()
    time.sleep(0.4)
    assert not env.quits and env.http.downloads == 0
    assert env.store.get_op()["state"] == ru.FAILED and not env.store.enabled


def test_dispositivo_revogado_durante_a_espera_nao_instala(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, env.body(mode="when_idle"))
    env.valid["v"] = False                                          # o celular foi revogado em Dispositivos
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED)
    env.act["v"] = idle_snap()
    time.sleep(0.2)
    assert not env.quits and env.http.downloads == 0


def test_manifesto_adulterado_na_revalidacao_nao_baixa(env):
    b = env.body()
    env.http.sig = False                                            # assinatura some/inválida no momento da instalação
    st, p = env.co.request_install(IDENT, b)
    assert st == 202
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED)
    op = env.store.get_op()
    assert "assinatura" in op["error"] and env.http.downloads == 0 and not env.quits and not env.gate.frozen


def test_instalador_trocado_depois_da_confirmacao(env):
    b = env.body(mode="when_idle")
    env.act["v"] = idle_snap(busy_tabs=1)
    env.co.request_install(IDENT, b)
    env.http.manifest = json.loads(json.dumps(env.http.manifest))
    env.http.manifest["files"][0]["sha256"] = "a" * 64              # outro instalador no mesmo "release"
    env.act["v"] = idle_snap()
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED)
    assert "mudou" in env.store.get_op()["error"] and env.http.downloads == 0 and not env.quits


def test_instalador_incompativel_com_a_plataforma(tmp_path, monkeypatch):
    k, pub = _keypair()
    u, http = _updater(tmp_path, k, pub, plat="windows", arch="arm64")        # manifesto não tem windows/arm64
    u.set_settings(channel="rc")
    st = u.check()
    assert st["available"] is None and u.target() is None
    store = ru.Store(str(tmp_path)); store.enable(); store.device_authorize(IDENT["sid"], 7, "iPhone")
    co = ru.Coordinator(store, u, ru.UpdateGate(), lambda: idle_snap(), lambda: None, host=HOST, kind="desktop",
                        running_version="0.2.0-rc2")
    st, p = co.request_install(IDENT, {"mode": "now"})
    assert st == 409 and p["code"] == "no_update" and http.downloads == 0


def test_downgrade_recusado_pelo_atualizador(tmp_path):
    k, pub = _keypair()
    u, _ = _updater(tmp_path, k, pub, current="0.2.0-rc5")
    u.set_settings(channel="rc")
    u.available = {"version": "0.2.0-rc3", "channel": "rc", "date": "", "notes": "", "tag": "v0.2.0-rc3",
                   "file": {"url": "x", "name": "a.exe", "sha256": "0" * 64, "size": 1}}
    with pytest.raises(up.UpdateError, match="downgrade"):
        u.install(lambda: None)
    with pytest.raises(up.UpdateError, match="confirme"):
        u.available["version"] = "0.2.0-rc9"
        u.install(lambda: None, expect_version="0.2.0-rc8")


def test_falha_de_instalacao_descongela_e_preserva(env, monkeypatch):
    env.http.tamper = True
    env.http.payload = env.http.payload + b"!"                      # download corrompido -> SHA256 não confere
    st, p = env.co.request_install(IDENT, env.body())
    assert st == 202
    assert wait_for(lambda: (env.store.get_op() or {}).get("state") == ru.FAILED, 12)
    op = env.store.get_op()
    assert "SHA256" in op["error"] or "confere" in op["error"]
    assert not env.gate.frozen and not env.quits                    # volta ao normal, prompts voltam a funcionar


# ── atomicidade ─────────────────────────────────────────────────────────────────────
def test_gate_admit_depois_de_congelar_e_recusado():
    g = ru.UpdateGate()
    assert g.admit()
    ok, snap = g.try_freeze(lambda: idle_snap())
    assert not ok and not g.frozen and any("iniciando" in r for r in snap["reasons"])
    g.release()
    ok, _ = g.try_freeze(lambda: idle_snap())
    assert ok and g.frozen and not g.admit()
    g.unfreeze()
    assert g.admit()


def test_gate_corrida_prompt_vs_instalacao():
    """Para cada rodada: ou a execução entrou ANTES (e o congelamento falha) ou foi recusada DEPOIS. Nunca as duas coisas."""
    bad = 0
    for _ in range(300):
        g = ru.UpdateGate()
        res = {}
        bar = threading.Barrier(2)

        def runner():
            bar.wait()
            res["admit"] = g.admit()

        def installer():
            bar.wait()
            res["freeze"] = g.try_freeze(lambda: idle_snap())[0]
        ts = [threading.Thread(target=runner), threading.Thread(target=installer)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        if res["admit"] and res["freeze"]:
            bad += 1
    assert bad == 0


def test_run_send_recusado_durante_a_instalacao(monkeypatch):
    import asyncio
    events = []
    monkeypatch.setattr(cw, "emit", lambda key, ev: events.append(ev))
    monkeypatch.setattr(cw, "_run_state", lambda *a, **k: events.append(("state", a[2])))

    async def boom(*a, **k):
        raise AssertionError("não pode executar durante a atualização")
    monkeypatch.setattr(cw, "_run_send_impl", boom)
    monkeypatch.setattr(cw, "_run_send_codex_impl", boom)
    cw.UPDATE_GATE.frozen = True
    try:
        asyncio.run(cw.run_send("oi", "k", extra_emit={"msg_id": "m1"}))
        asyncio.run(cw.run_send_codex("oi", "k"))
    finally:
        cw.UPDATE_GATE.unfreeze()
    assert events and events[0]["type"] == "error" and ("state", "failed") in events and cw.UPDATE_GATE.admitted == 0


def test_run_send_libera_o_gate_mesmo_com_erro(monkeypatch):
    import asyncio

    async def boom(*a, **k):
        raise RuntimeError("x")
    monkeypatch.setattr(cw, "_run_send_impl", boom)
    with pytest.raises(RuntimeError):
        asyncio.run(cw.run_send("oi", "k"))
    assert cw.UPDATE_GATE.admitted == 0


def test_oneshot_gateway_recusado_durante_a_instalacao(monkeypatch):
    c = TestClient(cw.app, base_url="http://testserver")
    c.cookies.set("sid", cw.TOKEN)
    cw.UPDATE_GATE.frozen = True
    try:
        r = c.post("/api/ask", json={"message": "oi"})
    finally:
        cw.UPDATE_GATE.unfreeze()
    assert r.status_code == 503 and r.json()["code"] == "update_in_progress" and cw.UPDATE_GATE.admitted == 0


# ── reinício, reconexão e reconciliação ─────────────────────────────────────────────
def op_restarting(**kw):
    return dict({"id": "u1", "version": "0.2.0-rc3", "state": ru.RESTARTING, "boot_id": "antigo", "from_version": "0.2.0-rc2"}, **kw)


def test_sucesso_somente_com_a_versao_do_alvo():
    new, ch = ru.reconcile(op_restarting(), "0.2.0-rc3", None, 1.0, "novo")
    assert ch and new["state"] == ru.DONE and new["running_version"] == "0.2.0-rc3"
    # voltou a conectar, mas na versão ANTIGA: NÃO é sucesso
    new, ch = ru.reconcile(op_restarting(), "0.2.0-rc2", None, 1.0, "novo")
    assert ch and new["state"] == ru.FAILED and "anterior" in new["error"]
    # o auxiliar deixou o motivo
    new, _ = ru.reconcile(op_restarting(), "0.2.0-rc2", {"ok": False, "error": "instalador recusado pelo Windows"}, 1.0, "novo")
    assert new["state"] == ru.FAILED and "recusado" in new["error"]
    # mesmo processo (sem reinício): nada a reconciliar
    same = op_restarting(boot_id="novo")
    assert ru.reconcile(same, "0.2.0-rc2", None, 1.0, "novo") == (same, False)
    # esperando execuções continua válido após reiniciar
    w = op_restarting(state=ru.WAITING)
    assert ru.reconcile(w, "0.2.0-rc2", None, 1.0, "novo") == (w, False)
    # processo morreu no meio do download
    new, _ = ru.reconcile(op_restarting(state=ru.DOWNLOADING), "0.2.0-rc2", None, 1.0, "novo")
    assert new["state"] == ru.FAILED and "encerrado" in new["error"]


def test_reconcile_on_boot_nao_reexecuta_prompts(env, monkeypatch):
    async def boom(*a, **k):
        raise AssertionError("prompt reexecutado")
    monkeypatch.setattr(cw, "run_send", boom)
    env.store.set_op(op_restarting())
    new = env.co.reconcile_on_boot()
    assert new["state"] == ru.FAILED
    assert env.store.get_op()["state"] == ru.FAILED


def test_audit_nao_vaza_segredos(env):
    b = env.body()
    env.co.request_install(IDENT, b)
    env.store.audit("x", password="senha-super-secreta", ticket=b["ticket"], token="tok")
    wait_for(lambda: env.quits)
    raw = open(env.store.audit_path, encoding="utf-8").read()
    assert "senha-super-secreta" not in raw and b["ticket"] not in raw and b["nonce"] not in raw
    assert "install_requested" in raw and "permission_enabled" in raw
    assert "sess-AAAA" not in raw                                    # só o hash curto da sessão


def test_estado_persiste_em_disco_e_nao_expoe_segredo(env):
    d = json.load(open(env.store.path, encoding="utf-8"))
    assert d["enabled"] and d["epoch"] and d["instance_id"]
    assert ru.Store(str(env.tmp)).enabled and ru.Store(str(env.tmp)).instance_id == env.store.instance_id


# ── rotas HTTP ──────────────────────────────────────────────────────────────────────
@pytest.fixture
def web(env, monkeypatch):
    monkeypatch.setattr(cw, "_RU", env.co)
    monkeypatch.setattr(cw, "_upd", lambda: env.u)
    monkeypatch.setattr(cw, "_ru_secure_transport", lambda request: True)   # transporte é testado em test_p3_4
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    state = {"ident": dict(IDENT), "local": False}
    monkeypatch.setattr(cw, "_ru_ident", lambda request: state["ident"])
    monkeypatch.setattr(cw, "_strict_local", lambda request: state["local"])

    def client(cookie=True, origin=None, csrf=True, sid=IDENT["sid"]):
        c = TestClient(cw.app, base_url="http://testserver")
        if cookie:
            c.cookies.set("sid", cw.TOKEN)
        if origin:
            c.headers["origin"] = origin
        if csrf:
            c.headers["x-orbita-csrf"] = env.store.csrf_token(sid)
        return c
    return type("W", (), dict(client=client, state=state, env=env))


def test_rotas_exigem_autenticacao(web):
    c = web.client(cookie=False, csrf=False)
    for m, path in (("get", "status"), ("post", "check"), ("post", "authorize"), ("post", "install"), ("post", "permission")):
        assert getattr(c, m)("/api/update/remote/" + path).status_code in (401, 403), path


def test_status_para_admin_com_csrf_e_sem_segredo(web):
    r = web.client().get("/api/update/remote/status")
    d = r.json()
    assert r.status_code == 200 and d["instance"]["host"] == HOST and d["can_act"] and d["csrf"]
    assert "secret" not in json.dumps(d) and "sha256" not in json.dumps(d)
    assert r.headers["cache-control"] == "no-store"


def test_csrf_origem_e_conta_real(web):
    r = web.client(csrf=False).post("/api/update/remote/check")
    assert r.status_code == 403 and r.json()["code"] == "bad_csrf"
    r = web.client(csrf=True, sid="outra-sessao").post("/api/update/remote/check")
    assert r.json()["code"] == "bad_csrf"
    r = web.client(origin="https://evil.example").post("/api/update/remote/check")
    assert r.status_code == 403 and r.json()["code"] == "bad_origin"
    web.state["ident"] = None                                       # token legado / sem conta de administrador
    r = web.client().post("/api/update/remote/install", json={})
    assert r.status_code == 403 and r.json()["code"] == "needs_account"
    assert web.env.http.downloads == 0


def test_permissao_desligada_bloqueia_check_authorize_install(web):
    web.env.store.disable()
    c = web.client(csrf=False)
    c.headers["x-orbita-csrf"] = web.env.store.csrf_token(IDENT["sid"])
    for path in ("check", "authorize", "install"):
        r = c.post("/api/update/remote/" + path, json={})
        assert r.status_code == 403 and r.json()["code"] == "remote_disabled", path


def test_so_o_computador_habilita_e_revoga(web):
    c = web.client()
    web.env.store.disable()
    r = c.post("/api/update/remote/permission", json={"enabled": True})          # celular / Tailscale
    assert r.status_code == 403 and r.json()["code"] == "not_local" and not web.env.store.enabled
    r = web.client(origin="https://evil.example").post("/api/update/remote/permission", json={"enabled": True})
    assert r.json()["code"] == "bad_origin"
    web.state["local"] = True
    assert c.post("/api/update/remote/permission", json={"enabled": "sim"}).status_code == 400
    r = c.post("/api/update/remote/permission", json={"enabled": True})
    assert r.status_code == 200 and web.env.store.enabled
    r = c.post("/api/update/remote/permission", json={"enabled": False})
    assert r.status_code == 200 and not web.env.store.enabled
    # a auditoria só aparece no próprio computador
    web.state["local"] = False
    assert c.get("/api/update/remote/audit").status_code == 403


def test_vps_rota_de_instalar_responde_409(web, monkeypatch):
    web.env.co.kind = "server"
    c = web.client()
    for path in ("check", "authorize"):
        r = c.post("/api/update/remote/" + path, json={})
        assert r.status_code == 409 and r.json()["code"] == "unsupported"
    r = c.post("/api/update/remote/install", json={"mode": "now"})
    assert r.status_code == 409 and r.json()["code"] == "unsupported" and web.env.http.downloads == 0
    s = c.get("/api/update/remote/status").json()
    assert s["supported"] is False and "VPS" in s["unsupported_reason"] and not s["can_act"]


def test_fluxo_completo_pela_rota_com_senha(web, monkeypatch):
    async def verify(email, password):
        return {"id": 7, "email": email} if password == "senha-certa" else None
    monkeypatch.setattr(cw._db, "verify_password", verify)
    c = web.client()
    r = c.post("/api/update/remote/authorize", json={"password": "errada"})
    assert r.status_code == 401 and r.json()["code"] == "bad_password"
    t = c.post("/api/update/remote/authorize", json={"password": "senha-certa"}).json()
    assert t["host"] == HOST and t["version"] == "0.2.0-rc3" and t["ticket"]
    payload = {"mode": "now", "ticket": t["ticket"], "nonce": os.urandom(12).hex(), "idempotency_key": os.urandom(12).hex(),
               "confirm_host": HOST, "confirm_version": t["version"]}
    r = c.post("/api/update/remote/install", json=payload)
    assert r.status_code == 202 and r.json()["accepted"]
    assert wait_for(lambda: web.env.quits)
    r2 = c.post("/api/update/remote/install", json=payload)                      # reenvio idêntico: idempotente
    assert r2.json().get("idempotent_replay") is True and web.env.http.downloads == 1
    op = c.get("/api/update/remote/status").json()["op"]
    assert op["state"] == ru.RESTARTING and op["version"] == "0.2.0-rc3" and op["from_version"] == "0.2.0-rc2"


def test_senha_com_rate_limit(web, monkeypatch):
    async def verify(email, password):
        return None
    monkeypatch.setattr(cw._db, "verify_password", verify)
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()
    c = web.client()
    codes = [c.post("/api/update/remote/authorize", json={"password": "x"}).status_code for _ in range(7)]
    assert 429 in codes and codes[0] == 401
    cw._LOGIN_FAILS.clear(); cw._LOGIN_LOCK.clear()


def test_autorizacao_nao_alcanca_claude_code_tailscale_nem_comandos(web):
    c = web.client()
    for path in ("claude", "claude-code", "tailscale", "firewall", "exec", "install-program"):
        assert c.post("/api/update/remote/" + path, json={}).status_code in (404, 405), path
    # o Tailscale e o Claude Code seguem exigindo o gate local estrito do P3.2 (não o da atualização remota)
    r = c.post("/api/tailscale/connect")
    assert r.status_code == 403 and r.json()["code"] in ("not_local", "admin_only")


def test_endpoints_locais_antigos_continuam_so_neste_computador(web, monkeypatch):
    c = web.client()
    monkeypatch.setattr(cw, "_is_local_request", lambda r: False)
    assert c.post("/api/update/install", json={"force": True}).status_code == 403
    assert c.post("/api/update/check", json={}).status_code == 403
    assert c.post("/api/update/settings", json={"channel": "rc"}).status_code == 403


def test_dois_pedidos_simultaneos_criam_uma_unica_operacao(env):
    env.act["v"] = idle_snap(busy_tabs=1)
    bodies = [env.body(mode="when_idle") for _ in range(6)]
    res = []
    bar = threading.Barrier(6)

    def go(b):
        bar.wait()
        res.append(env.co.request_install(IDENT, b)[0])
    ts = [threading.Thread(target=go, args=(b,)) for b in bodies]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(res) == [202, 409, 409, 409, 409, 409]
    env.co.cancel("t")
