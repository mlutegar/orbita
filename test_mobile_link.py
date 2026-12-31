"""P20 — GET /api/mobile-link e montagem dos links do celular.

Rodar:  python -m pytest test_mobile_link.py -q
Usa o app real (Starlette TestClient); deteccao de IP e banco sao simulados.
"""
import socket

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw import netutils

TOK = "tok-secreto-123"


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(cw, "TOKEN", TOK)
    monkeypatch.setattr(cw, "HIDE_TOKEN", False)
    monkeypatch.setattr(cw, "PUBLIC_URL", "")
    monkeypatch.setattr(cw, "_RUN_PORT", 8765)
    monkeypatch.setattr(cw, "is_server_instance", lambda: False)
    monkeypatch.setattr(cw, "tailscale_ip", lambda: "100.101.102.103")
    monkeypatch.setattr(cw, "_https_link", lambda: "")   # nunca lê o Tailscale real
    monkeypatch.setattr(cw, "lan_ip", lambda: "192.168.0.10")
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    return TestClient(cw.app)


def test_exige_autenticacao(client):
    assert client.get("/api/mobile-link").status_code in (401, 403)
    assert client.get("/api/mobile-link?t=errado").status_code in (401, 403)


def test_modo_token_inclui_token(client):
    d = client.get(f"/api/mobile-link?t={TOK}").json()
    assert d["mode"] == "token" and d["token_included"] is True
    assert d["tailscale"] == f"http://100.101.102.103:8765/?t={TOK}"
    assert d["lan"] == f"http://192.168.0.10:8765/?t={TOK}"
    assert d["local"] == f"http://127.0.0.1:8765/?t={TOK}"


def test_modo_login_nao_expoe_token(client, monkeypatch):
    monkeypatch.setattr(cw._db, "db_enabled", lambda: True)
    r = client.get(f"/api/mobile-link?t={TOK}")  # autenticado so p/ chegar la
    assert r.status_code == 200
    assert TOK not in r.text
    d = r.json()
    assert d["mode"] == "login" and d["token_included"] is False
    assert d["tailscale"] == "http://100.101.102.103:8765/"


def test_hide_token_nunca_devolve_token(client, monkeypatch):
    monkeypatch.setattr(cw, "HIDE_TOKEN", True)
    r = client.get(f"/api/mobile-link?t={TOK}")
    assert TOK not in r.text
    assert r.json()["needs_token"] is True


def test_sem_tailscale(client, monkeypatch):
    monkeypatch.setattr(cw, "tailscale_ip", lambda: None)
    d = client.get(f"/api/mobile-link?t={TOK}").json()
    assert d["tailscale"] is None
    assert d["lan"].startswith("http://192.168.0.10:8765")


def test_public_url_servidor(client, monkeypatch):
    monkeypatch.setattr(cw, "PUBLIC_URL", "https://orbita.exemplo.com/")
    monkeypatch.setattr(cw._db, "db_enabled", lambda: True)
    d = client.get(f"/api/mobile-link?t={TOK}").json()
    assert d["public"] == "https://orbita.exemplo.com/"
    assert d["tailscale"] is None and d["lan"] is None


def test_build_links_puro():
    d = netutils.build_mobile_links(port=1, token="x", db_mode=False,
                                    hide_token=False, ts_ip=None,
                                    lan="127.0.0.1")
    assert d["lan"] is None and d["tailscale"] is None


def test_qr_local_sem_rede_externa():
    """O frontend nao pode apontar para servico externo de QR."""
    import pathlib
    src = pathlib.Path("frontend/src")
    for f in src.rglob("*.js*"):
        t = f.read_text(encoding="utf-8", errors="ignore").lower()
        for bad in ("api.qrserver", "chart.googleapis", "qrcode.show",
                    "quickchart", "goqr.me"):
            assert bad not in t, f"{f} usa servico externo de QR: {bad}"
    assert (src / "components" / "MobileLinkModal.jsx").exists()


def test_servidor_sem_public_url_fica_indisponivel(client, monkeypatch):
    monkeypatch.setattr(cw, "is_server_instance", lambda: True)
    d = client.get(f"/api/mobile-link?t={TOK}").json()
    assert d["available"] is False
    assert not (d["tailscale"] or d["lan"] or d["local"] or d["public"])


def test_servidor_com_public_url_disponivel(client, monkeypatch):
    monkeypatch.setattr(cw, "is_server_instance", lambda: True)
    monkeypatch.setattr(cw, "PUBLIC_URL", "https://o.exemplo.com")
    d = client.get(f"/api/mobile-link?t={TOK}").json()
    assert d["available"] is True and d["public"].startswith("https://o.exemplo.com")
