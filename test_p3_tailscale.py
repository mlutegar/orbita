# -*- coding: utf-8 -*-
"""Brain-P3 - Tailscale Connect. Rodar: python -m pytest test_p3_tailscale.py -q
Nenhum teste executa o Tailscale real, conecta/desconecta ou usa a rede: tudo com runner/popen falsos."""
import json
import socket

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import tailscale_connect as T

EXE = "/usr/bin/tailscale"
_REAL_COLLECT = T.collect      # os testes de rota trocam T.collect; o helper usa o original


def st_json(bs="Running", peers=None, auth=""):
    return json.dumps({
        "Version": "1.80.0-t1", "BackendState": bs, "AuthURL": auth,
        "Self": {"HostName": "pc-casa", "DNSName": "pc-casa.tail1.ts.net.", "OS": "windows", "TailscaleIPs": ["100.64.0.1", "fd7a::1"], "Online": True},
        "CurrentTailnet": {"Name": "x@y.com", "MagicDNSSuffix": "tail1.ts.net"},
        "Peer": peers if peers is not None else {
            "nodekey:AAAA": {"HostName": "iphone", "DNSName": "iphone.tail1.ts.net.", "OS": "iOS", "TailscaleIPs": ["100.64.0.2"], "Online": False, "LastSeen": "2026-01-01T10:00:00Z", "PublicKey": "SECRET"},
            "nodekey:BBBB": {"HostName": "note", "DNSName": "note.tail1.ts.net.", "OS": "linux", "TailscaleIPs": ["100.64.0.3"], "Online": True},
        }})


def fake_run(status=(0, None, ""), version=(0, "1.80.0\n", ""), log=None):
    def run(argv, timeout):
        if log is not None:
            log.append(list(argv))
        if argv[1] == "version":
            return version
        if argv[1] == "status":
            r = status
            if isinstance(r, Exception):
                raise r
            return r
        raise AssertionError("comando inesperado: %r" % (argv,))
    return run


def collect(status, **kw):
    return _REAL_COLLECT("linux", {}, run=fake_run(status=status, **kw), locate_fn=lambda p, e: (EXE, "official_path"))


# ── estados ─────────────────────────────────────────────────────────────────────────────────────
def test_not_installed():
    s = T.collect("win32", {}, run=fake_run(), locate_fn=lambda p, e: (None, ""))
    assert s["state"] == T.NOT_INSTALLED and not s["installed"]


def test_locate_official_paths_and_path_fallback():
    p, src = T.locate("win32", {"PROGRAMFILES": r"C:\Program Files"}, isfile=lambda x: x.endswith("tailscale.exe") and "Program Files\\" in x, which=lambda n: None)
    assert p.endswith(r"Tailscale\tailscale.exe") and src == "official_path"
    p, src = T.locate("darwin", {}, isfile=lambda x: x == "/Applications/Tailscale.app/Contents/MacOS/Tailscale", which=lambda n: None)
    assert src == "official_path" and "Tailscale.app" in p
    assert T.locate("linux", {}, isfile=lambda x: False, which=lambda n: "/x/tailscale") == ("/x/tailscale", "path")
    assert T.locate("linux", {}, isfile=lambda x: False, which=lambda n: None) == (None, "")


@pytest.mark.parametrize("bs,state", [("Running", T.CONNECTED), ("Stopped", T.DISCONNECTED), ("NeedsLogin", T.NEEDS_AUTH),
                                       ("NeedsMachineAuth", T.NEEDS_AUTH), ("Starting", T.CONNECTING), ("Weird", T.UNVERIFIABLE)])
def test_backend_states(bs, state):
    assert collect((0, st_json(bs), ""))["state"] == state


def test_connected_view_whitelists_fields():
    s = collect((0, st_json(), ""))
    assert s["self"]["ip"] == "100.64.0.1" and s["version"] == "1.80.0" and s["tailnet_suffix"] == "tail1.ts.net"
    assert [p["name"] for p in s["peers"]] == ["note", "iphone"]          # online primeiro
    assert "SECRET" not in json.dumps(s) and "nodekey" not in json.dumps(s)


def test_auth_url_only_https_and_only_when_needs_auth():
    assert collect((0, st_json("NeedsLogin", auth="https://login.tailscale.com/a/abc"), ""))["auth_url"].startswith("https://")
    assert collect((0, st_json("NeedsLogin", auth="javascript:alert(1)"), ""))["auth_url"] == ""
    assert collect((0, st_json("NeedsLogin", auth="http://evil/"), ""))["auth_url"] == ""
    assert collect((0, st_json("Running", auth="https://login.tailscale.com/a/abc"), ""))["auth_url"] == ""


def test_peers_hidden_when_not_connected():
    assert collect((0, st_json("Stopped"), ""))["peers"] == []


def test_service_unavailable_permission_invalid_json_timeout():
    assert collect((1, "", "failed to connect to local tailscaled; it doesn't appear to be running"))["state"] == T.SERVICE_UNAVAILABLE
    assert collect((1, "", "Access denied: checkprefs access denied"))["state"] == T.PERMISSION_DENIED
    assert collect(PermissionError())["state"] == T.PERMISSION_DENIED
    assert collect((0, "not json", ""))["state"] == T.UNVERIFIABLE
    assert collect((0, "[]", ""))["state"] == T.UNVERIFIABLE
    assert collect(TimeoutError())["state"] == T.UNVERIFIABLE
    assert collect((1, "", "boom"))["state"] == T.ERROR


def test_platform_without_cli_integration():
    s = T.collect("freebsd", {}, run=fake_run())
    assert s["state"] == T.UNSUPPORTED and not s["supported"]


def test_collect_only_read_commands():
    log = []
    T.collect("linux", {}, run=fake_run(status=(0, st_json(), ""), log=log), locate_fn=lambda p, e: (EXE, ""))
    assert [a[1:] for a in log] == [["version"], ["status", "--json"]]


# ── comandos: lista fechada, sem flags perigosas ──────────────────────────────────────────────────
def test_up_has_no_flags_and_ping_validates_ip():
    assert T.cmd_up(EXE) == [EXE, "up"]
    joined = " ".join(T.cmd_up(EXE) + T.cmd_ping(EXE, "100.64.0.2"))
    for bad in ("--reset", "--auth-key", "--exit-node", "--ssh", "--advertise", "--accept", "--login-server", "funnel", "serve"):
        assert bad not in joined
    for evil in ("8.8.8.8", "100.64.0.2; rm -rf /", "$(id)", "--help", "", "100.200.0.1", "localhost", "100.64.0.2 --x"):
        with pytest.raises(ValueError):
            T.cmd_ping(EXE, evil)


def test_ping_device_results_and_timeout():
    ok = T.ping_device(EXE, "100.64.0.2", run=lambda a, t: (0, "pong from iphone (100.64.0.2) via DERP in 40ms\n", ""))
    assert ok["ok"]
    assert not T.ping_device(EXE, "100.64.0.2", run=lambda a, t: (1, "", "no reply"))["ok"]
    def boom(a, t): raise TimeoutError()
    assert not T.ping_device(EXE, "100.64.0.2", run=boom)["ok"]
    assert not T.ping_device(EXE, "1.1.1.1", run=boom)["ok"]


def test_open_app_argv_fixed():
    assert T.open_app_argv("darwin") == ["open", "-a", "Tailscale"]
    assert T.open_app_argv("linux") is None
    assert T.open_app_argv("win32", {"PROGRAMFILES": "C:\\PF"}, isfile=lambda p: True)[0].endswith("tailscale-ipn.exe")
    assert T.open_app_argv("win32", {"PROGRAMFILES": "C:\\PF"}, isfile=lambda p: False) is None
    calls = []
    ok, _ = T.open_app("darwin", popen=lambda argv, **kw: calls.append((argv, kw)))
    assert ok and calls[0][1]["shell"] is False


# ── conexão (mock de Popen) ───────────────────────────────────────────────────────────────────────
class FakeProc:
    def __init__(self, lines, rc=0):
        self.stdout, self._rc, self.terminated = iter(lines), rc, False
    def wait(self): return self._rc
    def poll(self): return self._rc
    def terminate(self): self.terminated = True


def wait_state(job, want, n=100):
    import time
    for _ in range(n):
        if job.snapshot()["state"] in want:
            return job.snapshot()
        time.sleep(0.02)
    return job.snapshot()


def test_connect_job_success_captures_auth_url_and_uses_up_without_flags():
    seen = []
    def popen(argv, **kw):
        seen.append((argv, kw))
        return FakeProc(["\nTo authenticate, visit:\n", "  https://login.tailscale.com/a/abc123\n", "Success.\n"], 0)
    j = T.ConnectJob(popen=popen)
    assert j.start(EXE)
    s = wait_state(j, ("done",))
    assert s["state"] == "done" and s["auth_url"] == "https://login.tailscale.com/a/abc123"
    assert seen[0][0] == [EXE, "up"] and seen[0][1]["shell"] is False


def test_connect_job_failure_redacts_and_classifies():
    j = T.ConnectJob(popen=lambda a, **k: FakeProc(["Access denied: tskey-auth-ABC123\n"], 1))
    j.start(EXE)
    s = wait_state(j, ("failed",))
    assert s["state"] == "failed" and "tskey-auth-ABC123" not in s["error"] and "Sem permissão" in s["error"]


def test_connect_job_popen_errors_and_single_instance():
    def nope(a, **k): raise PermissionError()
    j = T.ConnectJob(popen=nope)
    j.start(EXE)
    assert j.snapshot()["state"] == "failed"
    class Hang(FakeProc):
        def wait(self):
            import time; time.sleep(0.3); return 0
    j2 = T.ConnectJob(popen=lambda a, **k: Hang([]))
    assert j2.start(EXE) is True and j2.start(EXE) is False
    assert j2.cancel() is True


def test_connect_job_timeout_terminates():
    class Hang(FakeProc):
        def __init__(self): super().__init__([]); self.n = None
        def poll(self): return self.n
        def wait(self):
            import time
            while not self.terminated: time.sleep(0.02)
            return -15
    p = Hang()
    j = T.ConnectJob(popen=lambda a, **k: p, window=0.1)
    j.start(EXE)
    s = wait_state(j, ("timeout",))
    assert s["state"] == "timeout" and p.terminated


# ── diagnóstico ───────────────────────────────────────────────────────────────────────────────────
def snap_connected():
    return collect((0, st_json(), ""))


def test_diagnose_branches():
    ok_ping = lambda exe, ip, run=None: {"ok": True, "detail": "pong"}
    bad_ping = lambda exe, ip, run=None: {"ok": False, "detail": ""}
    last = lambda steps: (steps[-1]["id"], steps[-1]["code"], steps[-1]["ok"])
    assert last(T.diagnose({"state": T.NOT_INSTALLED})) == ("install", "not_installed", False)
    assert last(T.diagnose({"state": T.SERVICE_UNAVAILABLE, "message": "m"}))[0] == "service"
    assert last(T.diagnose({"state": T.NEEDS_AUTH})) == ("login", "needs_auth", False)
    assert last(T.diagnose({"state": T.DISCONNECTED}))[0] == "connected"
    s = snap_connected()
    assert last(T.diagnose(s, "100.64.0.99", exe=EXE)) == ("peer", "peer_unknown", False)
    assert last(T.diagnose(s, "100.64.0.2", exe=EXE)) == ("peer_online", "peer_offline", False)          # remoto offline
    assert last(T.diagnose(s, "100.64.0.3", exe=EXE, ping=bad_ping))[:2] == ("ping", "ping_fail")
    for code in ("port_closed", "timeout", "not_orbita", "unreachable"):
        r = T.diagnose(s, "100.64.0.3", 8765, exe=EXE, ping=ok_ping, probe=lambda ip, p, c=code: {"ok": False, "code": c})
        assert last(r) == ("orbita", code, False) and r[-1]["help"]
    r = T.diagnose(s, "100.64.0.3", 8765, exe=EXE, ping=ok_ping, probe=lambda ip, p: {"ok": True, "code": "ok"})
    assert last(r) == ("orbita", "ok", True)
    assert last(T.diagnose(s))[0] == "connected"          # sem alvo: não testa nenhum dispositivo


class FakeSock:
    def __init__(self, reply=b""): self.reply, self.sent = reply, b""; self.first = True
    def settimeout(self, t): pass
    def sendall(self, b): self.sent += b
    def recv(self, n):
        r, self.reply = self.reply, b""
        return r
    def close(self): pass


def test_probe_orbita():
    good = b'HTTP/1.1 200 OK\r\n\r\n{"ok":true,"ts":1.5}'
    assert T.probe_orbita("100.64.0.3", 8765, connect=lambda a, timeout: FakeSock(good))["ok"]
    assert T.probe_orbita("100.64.0.3", 8765, connect=lambda a, timeout: FakeSock(b"HTTP/1.1 200 OK\r\n\r\nhello"))["code"] == "not_orbita"
    def refuse(a, timeout): raise ConnectionRefusedError()
    def slow(a, timeout): raise socket.timeout()
    def down(a, timeout): raise OSError("net")
    assert T.probe_orbita("100.64.0.3", 8765, connect=refuse)["code"] == "port_closed"
    assert T.probe_orbita("100.64.0.3", 8765, connect=slow)["code"] == "timeout"
    assert T.probe_orbita("100.64.0.3", 8765, connect=down)["code"] == "unreachable"
    called = []
    for ip, port in (("8.8.8.8", 80), ("127.0.0.1", 8765), ("100.64.0.3", 0), ("100.64.0.3", "80")):
        assert T.probe_orbita(ip, port, connect=lambda *a, **k: called.append(1))["code"] == "bad_target"
    assert not called          # alvo fora da faixa Tailscale nunca é contatado (sem SSRF)


def test_access_address():
    s = snap_connected()
    assert T.access_address(s, 8765) == "http://100.64.0.1:8765/"
    assert T.access_address(s, 8765, with_dns=True) == "http://pc-casa.tail1.ts.net:8765/"
    assert T.access_address(collect((0, st_json("Stopped"), "")), 8765) is None


# ── rotas: isolamento local × VPS, autorização, nenhuma execução arbitrária ───────────────────────
@pytest.fixture
def web(monkeypatch):
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    calls = []
    monkeypatch.setattr(cw._ts, "collect", lambda *a, **k: collect((0, st_json("Stopped"), "")))
    class J:
        def start(self, exe): calls.append(("up", exe)); return True
        def cancel(self): return False
        def snapshot(self): return {"state": "running", "auth_url": "", "error": ""}
    monkeypatch.setattr(cw, "_TS_JOB", J())
    monkeypatch.setattr(cw._ts, "open_app", lambda *a, **k: (calls.append(("open",)) or (True, "")))
    def client(local=True, server=False, origin=None, cookie=True):
        monkeypatch.setattr(cw, "_ts_is_local", lambda r: local and not server)
        c = TestClient(cw.app, base_url="http://testserver")
        if cookie:
            c.cookies.set("sid", cw.TOKEN)
        if origin:
            c.headers["origin"] = origin
        return c
    return type("W", (), dict(client=client, calls=calls))


def test_status_local_and_remote(web):
    d = web.client().get("/api/tailscale/status").json()
    assert d["local"] and d["state"] == "disconnected" and d["label"] == "Instalado e desconectado" and d["can_open_app"] in (True, False)
    d = web.client(local=False).get("/api/tailscale/status").json()
    assert d["state"] == "unsupported" and d["local"] is False and d["links"]["download"].startswith("https://tailscale.com")
    assert "up" not in str(web.calls)


def test_requires_auth(web):
    assert web.client(cookie=False).get("/api/tailscale/status").status_code in (401, 403)
    assert web.client(cookie=False).post("/api/tailscale/connect").status_code in (401, 403)


def test_vps_or_remote_cannot_control_local_vpn(web):
    for path in ("connect", "connect/cancel", "open-app", "ping", "diagnose"):
        r = web.client(local=False).post("/api/tailscale/" + path, json={"ip": "100.64.0.2"})
        assert r.status_code == 403 and r.json()["code"] == "not_local", path
    assert web.calls == []          # nada executado
    r = web.client(server=True).post("/api/tailscale/connect")
    assert r.status_code == 403 and web.calls == []


def test_cross_origin_blocked(web):
    r = web.client(origin="https://evil.example").post("/api/tailscale/connect")
    assert r.status_code == 403 and web.calls == []


def test_connect_requires_explicit_post_and_uses_fixed_exe(web):
    assert web.client().get("/api/tailscale/connect").status_code == 405
    r = web.client().post("/api/tailscale/connect", json={"args": ["--ssh", "--reset"], "exe": "/bin/sh"})
    assert r.status_code == 200 and web.calls == [("up", EXE)]


def test_connect_when_already_connected_is_noop(web, monkeypatch):
    monkeypatch.setattr(cw._ts, "collect", lambda *a, **k: collect((0, st_json(), "")))
    r = web.client().post("/api/tailscale/connect")
    assert r.json().get("already") and web.calls == []


def test_connect_not_installed(web, monkeypatch):
    monkeypatch.setattr(cw._ts, "collect", lambda *a, **k: _REAL_COLLECT("win32", {}, run=fake_run(), locate_fn=lambda p, e: (None, "")))
    assert web.client().post("/api/tailscale/connect").status_code == 409


def test_ping_only_selected_known_peer(web, monkeypatch):
    monkeypatch.setattr(cw._ts, "collect", lambda *a, **k: collect((0, st_json(), "")))
    ran = []
    monkeypatch.setattr(cw._ts, "ping_device", lambda exe, ip, run=None: (ran.append(ip) or {"ok": True, "detail": "pong"}))
    for evil in ("8.8.8.8", "100.64.0.2; id", "--help", ""):
        assert web.client().post("/api/tailscale/ping", json={"ip": evil}).status_code == 400
    assert ran == []
    assert web.client().post("/api/tailscale/ping", json={"ip": "100.64.0.3"}).json()["ok"] and ran == ["100.64.0.3"]


def test_diagnose_route_does_not_change_network(web, monkeypatch):
    monkeypatch.setattr(cw._ts, "collect", lambda *a, **k: collect((0, st_json(), "")))
    r = web.client().post("/api/tailscale/diagnose", json={"ip": "100.64.0.2", "port": 99999})
    d = r.json()
    assert r.status_code == 200 and d["steps"][-1]["id"] == "peer_online" and d["steps"][-1]["code"] == "peer_offline"
    assert web.calls == []          # diagnóstico nunca chama up/open


def test_module_has_no_shell_or_dangerous_commands():
    import inspect
    src = inspect.getsource(T)
    assert "shell=True" not in src and "os.system" not in src
    for bad in ('"down"', '"logout"', '"funnel"', '"serve"', '"ssh"', '"set"', '"switch"', '"--exit-node', '"--auth-key', '"--reset"'):
        assert bad not in src, bad


def test_other_features_still_registered():
    paths = {getattr(r, "path", "") for r in cw.app.routes}
    for p in ("/api/mobile-link", "/api/pair/code", "/api/brain-connect", "/api/ping", "/api/devices"):
        assert p in paths, p
    assert cw.tailscale_ip is not None and callable(cw.build_mobile_links)


# ── P3.1: "local" real (sem mock): loopback por proxy/túnel NÃO é local ───────────────────────────
class _Req:
    def __init__(self, peer="127.0.0.1", headers=None):
        self.client = type("C", (), {"host": peer})()
        self.headers = {k.lower(): v for k, v in (headers or {}).items()}


@pytest.fixture
def realgate(monkeypatch):
    monkeypatch.setattr(cw, "is_server_instance", lambda: False)
    monkeypatch.setattr(cw._local_proof, "peer_is_local_app", lambda *a, **k: True)   # dono do socket = navegador
    return cw._ts_is_local


def test_local_real_browser_on_same_pc(realgate):
    assert realgate(_Req(headers={"host": "localhost:8765"}))
    assert realgate(_Req(headers={"host": "127.0.0.1:8765", "origin": "http://127.0.0.1:8765"}))
    assert realgate(_Req("::1", {"host": "[::1]:8765"}))


@pytest.mark.parametrize("hdr", [
    {"x-forwarded-for": "203.0.113.9"}, {"x-forwarded-host": "orbita.exemplo.com"}, {"x-forwarded-proto": "https"},
    {"forwarded": "for=1.2.3.4"}, {"x-real-ip": "1.2.3.4"}, {"cf-connecting-ip": "1.2.3.4"}, {"cf-ray": "abc"},
    {"via": "1.1 proxy"}, {"tailscale-user-login": "a@b.c"}])
def test_loopback_through_proxy_or_tunnel_is_not_local(realgate, hdr):
    assert not realgate(_Req(headers={"host": "localhost:8765", **hdr}))


def test_rebinding_and_foreign_peer_not_local(realgate):
    assert not realgate(_Req(headers={"host": "evil.example:8765"}))          # DNS rebinding: Host estrangeiro
    assert not realgate(_Req(headers={"host": "orbita.exemplo.com"}))        # túnel que mantém o Host público
    assert not realgate(_Req("100.64.0.2", {"host": "localhost:8765"}))      # par remoto (Tailscale/LAN) com Host forjado
    assert not realgate(_Req("192.168.0.5", {"host": "127.0.0.1"}))
    assert not realgate(_Req(headers={"host": "localhost:8765", "origin": "https://evil.example"}))
    assert not realgate(_Req(headers={}))                                     # sem Host


def test_docker_or_server_never_local(monkeypatch):
    monkeypatch.setattr(cw, "is_server_instance", lambda: True)
    assert not cw._ts_is_local(_Req(headers={"host": "localhost:8765"}))


def test_diagnose_ignores_client_port_and_serializes(web, monkeypatch):
    monkeypatch.setattr(cw._ts, "collect", lambda *a, **k: collect((0, st_json(), "")))
    seen = []
    monkeypatch.setattr(cw._ts, "diagnose", lambda snap, ip, port, exe=None: (seen.append(port) or []))
    web.client().post("/api/tailscale/diagnose", json={"ip": "100.64.0.3", "port": 22})
    assert seen == [cw._RUN_PORT]                      # porta vinda do cliente é ignorada (sem varredura do par)
    import asyncio
    # a TestClient roda em outra thread/loop; valida a regra diretamente: com o lock tomado a rota responde 429
    cw._TS_PROBE_LOCK = type("L", (), {"locked": lambda s: True, "__aenter__": None, "__aexit__": None})()
    try:
        assert web.client().post("/api/tailscale/diagnose", json={}).status_code == 429
        assert web.client().post("/api/tailscale/ping", json={"ip": "100.64.0.3"}).status_code == 429
    finally:
        cw._TS_PROBE_LOCK = asyncio.Lock()


def test_cancel_without_running_job_is_noop_and_never_touches_connection():
    ran = []
    job = T.ConnectJob(popen=lambda *a, **k: ran.append(a))
    assert job.cancel() is False and ran == []          # nada a cancelar: nenhuma conexão existente é tocada


def test_no_forwarded_header_trust_for_origin_check(realgate):
    # Origin igual ao Host por cabeçalho encaminhado NÃO vale: sem X-Forwarded-Host no gate de local
    assert not realgate(_Req(headers={"host": "localhost:8765", "origin": "http://orbita.exemplo.com", "x-forwarded-host": "orbita.exemplo.com"}))


def test_loopback_sem_cabecalhos_mas_com_proxy_local_nao_e_local(monkeypatch):
    """Proxy/túnel local que remove cabeçalhos e reescreve o Host: só a prova do dono do socket o denuncia."""
    monkeypatch.setattr(cw, "is_server_instance", lambda: False)
    monkeypatch.setattr(cw._local_proof, "client_process_name", lambda *a, **k: "cloudflared.exe")
    assert not cw._ts_is_local(_Req(headers={"host": "localhost:8765"}))
    monkeypatch.setattr(cw._local_proof, "client_process_name", lambda *a, **k: None)     # desconhecido => falha fechada
    assert not cw._ts_is_local(_Req(headers={"host": "localhost:8765"}))
    for ok in ("chrome.exe", "msedgewebview2.exe", "Orbita.exe", "Safari", "firefox"):
        monkeypatch.setattr(cw._local_proof, "client_process_name", lambda *a, _o=ok, **k: _o)
        assert cw._ts_is_local(_Req(headers={"host": "localhost:8765"})), ok


def test_local_proof_parsers():
    from cw import local_proof as lp
    import os
    net = "\n".join(["  TCP    127.0.0.1:8765    0.0.0.0:0    LISTENING    4000",
                     "  TCP    127.0.0.1:51234    127.0.0.1:8765    ESTABLISHED    777",
                     "  TCP    127.0.0.1:8765    127.0.0.1:51234    ESTABLISHED    4000", ""])

    class R:
        def __init__(self, o): self.stdout = o

    def run(argv, **k):
        return R(net) if argv[0] == "netstat" else R('"chrome.exe","777","Console","1","100 K"\n')
    assert lp.client_process_name(51234, 8765, plat="win32", run=run) == "chrome.exe"
    assert lp.client_process_name(40000, 8765, plat="win32", run=run) is None          # conexão desconhecida
    lsof = f"p{os.getpid()}\ncpython\np999\ncfirefox\n"
    assert lp.client_process_name(51234, 8765, plat="linux", run=lambda a, **k: R(lsof)) == "firefox"
    assert lp.client_process_name(1, 2, plat="linux", run=lambda a, **k: (_ for _ in ()).throw(FileNotFoundError())) is None
    assert lp.name_allowed("Chrome.EXE") and not lp.name_allowed("cloudflared.exe") and not lp.name_allowed("ssh") and not lp.name_allowed("node.exe")
