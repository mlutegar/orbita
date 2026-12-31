"""P10.1.49 — QR/links em https quando o Tailscale Serve aponta para o Órbita. Status sempre simulado (nada real)."""
import json

import pytest

import claude_web as cw
from cw import netutils, pairing
from starlette.testclient import TestClient
from test_pairing import PORT, TAILSCALE, code_of, env, gen, make_admin  # noqa: F401 (fixture env)

DNS = "pc.tail1.ts.net"
HTTPS = "https://%s:8443" % DNS
REAL_LINK = cw._https_link          # a fixture env troca por "" para os demais testes


def fake(monkeypatch, serve, rc=0, boom=None):
    """Troca o CLI do Tailscale por um falso; `serve` é o JSON de `serve status`."""
    def run(argv, timeout):
        assert timeout <= 3.0 and argv[1:] in (["status", "--json"], ["serve", "status", "--json"])
        if boom:
            raise boom
        if argv[1] == "status":
            return rc, json.dumps({"BackendState": "Running", "Self": {"DNSName": DNS + "."}, "CertDomains": [DNS]}), ""
        return rc, json.dumps(serve), ""
    monkeypatch.setattr(cw, "_https_link", REAL_LINK)
    monkeypatch.setattr(cw._ts, "locate", lambda *a, **k: ("tailscale-fake", "test"))
    monkeypatch.setattr(cw._ts, "_real_run", run)
    monkeypatch.setattr(cw, "is_server_instance", lambda: False)
    monkeypatch.setattr(cw, "_HTTPS_CACHE", {"t": 0.0, "v": None})
    monkeypatch.setattr(cw, "_LOCAL_PORT", PORT)


def route(https_port, target):
    return {"TCP": {str(https_port): {"HTTPS": True}},
            "Web": {"%s:%d" % (DNS, https_port): {"Handlers": {"/": {"Proxy": "http://127.0.0.1:%d" % target}}}}}


def test_rota_na_8443_vira_o_link(monkeypatch):
    fake(monkeypatch, route(8443, PORT))
    assert cw._https_link() == HTTPS + "/"
    links = pairing.build_pair_links(port=PORT, code="C", ts_ip="100.64.0.1", lan=None, https_url=cw._https_link())
    assert links["https"] == HTTPS + "/pair?code=C" and links["tailscale"].startswith("http://100.64.0.1:")
    m = netutils.build_mobile_links(port=PORT, token="", db_mode=True, hide_token=False, ts_ip="100.64.0.1", lan=None,
                                    https_url=cw._https_link())
    assert m["https"] == HTTPS + "/"


@pytest.mark.parametrize("kw", [
    {"serve": route(443, PORT + 1)},                                   # 443 de outro sistema, sem rota do Órbita
    {"serve": {}, "rc": 1},                                            # status com erro
    {"serve": {}, "boom": TimeoutError("timeout")},
    {"serve": {}, "boom": RuntimeError("inesperado")},
])
def test_sem_rota_erro_ou_timeout_segue_como_hoje(monkeypatch, kw):
    fake(monkeypatch, **kw)
    assert cw._https_link() == ""
    assert "https" not in pairing.build_pair_links(port=PORT, code="C", ts_ip="100.64.0.1", lan=None, https_url="")


def test_sem_tailscale(monkeypatch):
    fake(monkeypatch, {})
    monkeypatch.setattr(cw._ts, "locate", lambda *a, **k: ("", ""))
    assert cw._https_link() == ""


def test_pareamento_pela_origem_https(env, monkeypatch):  # noqa: F811
    fake(monkeypatch, route(8443, PORT))
    admin = make_admin()
    link = gen(admin)["links"]["https"]
    assert link.startswith(HTTPS + "/pair?code=")

    async def serve(scope, receive, send):          # como o Serve entrega: pelo loopback, com cabeçalhos de proxy
        if scope["type"] in ("http", "websocket"):
            scope = {**scope, "client": ("127.0.0.1", 50000)}
        await cw.app(scope, receive, send)
    phone = TestClient(serve, base_url=HTTPS, follow_redirects=False)
    phone.headers.update({"x-forwarded-proto": "https", "x-forwarded-for": TAILSCALE})
    r = phone.get("/pair?code=" + code_of(link))
    assert r.status_code == 303 and "secure" in r.headers["set-cookie"].lower()
    assert phone.get("/api/https-access").status_code == 200        # a sessão vale na origem https
