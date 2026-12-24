"""P10.1.13.5 — HTTPS privado (Tailscale Serve): decisão pura, validação de destino, endpoint e endurecimento do 'local'."""
import json
import types

import pytest

from cw import client_ip as ci
from cw import https_access as ha

DNS = "pc.tail1.ts.net"


def st(backend="Running", dns=DNS + ".", certs=(DNS,)):
    return ha.parse_status(json.dumps({"BackendState": backend, "Self": {"DNSName": dns}, "CertDomains": list(certs)}))


def sv(web=None, tcp=None, funnel=None):
    d = {}
    if tcp is not None:
        d["TCP"] = {str(p): {"HTTPS": True} for p in tcp}
    if web is not None:
        d["Web"] = {hp: {"Handlers": {p: {"Proxy": x} for p, x in h.items()}} for hp, h in web.items()}
    if funnel:
        d["AllowFunnel"] = {hp: True for hp in funnel}
    return ha.parse_serve(json.dumps(d) if d else "")


def test_ready_quando_ha_rota_para_a_porta_do_orbita():
    s = sv(tcp=[8443], web={DNS + ":8443": {"/": "http://127.0.0.1:8765"}})
    r = ha.analyze(st(), s, 8765)
    assert r["state"] == ha.READY and r["https_url"] == "https://%s:8443/" % DNS and r["https_port"] == 8443


def test_rota_443_sem_porta_no_url():
    s = sv(tcp=[443], web={DNS + ":443": {"/": "http://localhost:8765"}})
    assert ha.analyze(st(), s, 8765)["https_url"] == "https://%s/" % DNS


def test_rotas_alheias_na_443_nao_sao_sobrescritas_e_propoe_porta_livre():
    s = sv(tcp=[443], web={DNS + ":443": {"/": "http://127.0.0.1:8080", "/api": "http://127.0.0.1:3333/api"}})
    r = ha.analyze(st(), s, 8765)
    assert r["state"] == ha.NEEDS_SERVE and r["https_port"] == 8443
    c = r["commands"]
    assert c["apply"] == "tailscale serve --bg --https=8443 http://127.0.0.1:8765"
    assert c["rollback"] == "tailscale serve --https=8443 off" and "funnel" not in json.dumps(c).lower()
    assert r["https_url"] == ""            # ainda não é destino válido


def test_rota_so_em_subcaminho_nao_conta():
    s = sv(tcp=[8443], web={DNS + ":8443": {"/orbita": "http://127.0.0.1:8765"}})
    assert ha.analyze(st(), s, 8765)["state"] == ha.NEEDS_SERVE


def test_sem_porta_https_livre():
    s = sv(tcp=[443, 8443, 10000], web={})
    r = ha.analyze(st(), s, 8765)
    assert r["state"] == ha.NEEDS_SERVE and r["commands"] is None


def test_funnel_nunca_vira_destino():
    s = sv(tcp=[443], web={DNS + ":443": {"/": "http://127.0.0.1:8765"}}, funnel=[DNS + ":443"])
    r = ha.analyze(st(), s, 8765)
    assert r["state"] == ha.FUNNEL_BLOCKED and r["https_url"] == ""


def test_sem_certificados_e_tailscale_parado():
    assert ha.analyze(st(certs=()), sv(), 8765)["state"] == ha.NEEDS_CERTS
    assert ha.analyze(st(backend="Stopped"), sv(), 8765)["state"] == ha.UNAVAILABLE
    assert ha.analyze(None, None, 8765)["state"] == ha.UNAVAILABLE
    assert ha.analyze(st(), None, 8765)["state"] == ha.UNAVAILABLE


def test_validate_target_exato():
    r = ha.analyze(st(), sv(tcp=[8443], web={DNS + ":8443": {"/": "http://127.0.0.1:8765"}}), 8765)
    assert ha.validate_target("https://%s:8443/" % DNS, r)
    for bad in ("http://%s:8443/" % DNS, "https://evil.com:8443/", "https://%s:443/" % DNS, "https://%s@evil.com:8443/" % DNS,
                "https://%s:8443/x" % DNS, "https://%s:8443/?a=1" % DNS, "https://%s.evil.com:8443/" % DNS):
        assert not ha.validate_target(bad, r), bad


def test_collect_so_le_status_e_serve_status():
    calls = []

    def run(argv, t):
        calls.append(argv[1:])
        if argv[1] == "status":
            return 0, json.dumps({"BackendState": "Running", "Self": {"DNSName": DNS + "."}, "CertDomains": [DNS]}), ""
        return 0, "{}", ""
    r = ha.collect(8765, "tailscale", run)
    assert r["state"] == ha.NEEDS_SERVE and calls == [["status", "--json"], ["serve", "status", "--json"]]
    assert not any(a[0] in ("funnel", "cert") or "--bg" in a for a in calls)


def test_parse_invalido():
    with pytest.raises(ValueError):
        ha.parse_status("lixo")
    with pytest.raises(ValueError):
        ha.parse_serve("[1]")


def _req(host, headers=None):
    return types.SimpleNamespace(client=types.SimpleNamespace(host=host), headers=headers or {})


class H(dict):
    def get(self, k, d=None):
        return super().get(k.lower(), d)


def test_loopback_com_cabecalho_de_proxy_nao_e_local():
    import claude_web as cw
    assert cw._is_local_request(_req("127.0.0.1", H()))
    for h in ("x-forwarded-for", "tailscale-user-login", "x-forwarded-proto"):
        assert not cw._is_local_request(_req("127.0.0.1", H({h: "100.64.0.9"}))), h
    assert not cw._is_local_request(_req("100.64.0.9", H()))
    assert ci.has_proxy_headers(_req("127.0.0.1", H({"cf-ray": "x"})))


def test_endpoint_exige_sessao_e_nao_mostra_comandos_a_nao_admin(monkeypatch, tmp_path):
    import claude_web as cw
    from starlette.testclient import TestClient
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    monkeypatch.setattr(cw, "_https_info", lambda: {"state": "needs_serve", "reason": "x", "https_url": "", "dns": DNS, "https_port": 8443,
                                                    "commands": {"apply": "tailscale serve ..."}, "planned_url": "https://x/"})
    anon = TestClient(cw.app, base_url="http://testserver")
    assert anon.get("/api/https-access").status_code in (401, 403)
    c = TestClient(cw.app, base_url="http://testserver")
    c.cookies.set("sid", cw.TOKEN)
    monkeypatch.setattr(cw, "_is_admin_req", lambda r: False)
    j = c.get("/api/https-access").json()
    assert j["state"] == "needs_serve" and "commands" not in j
    monkeypatch.setattr(cw, "_is_admin_req", lambda r: True)
    assert c.get("/api/https-access").json()["commands"]["apply"].startswith("tailscale serve")
