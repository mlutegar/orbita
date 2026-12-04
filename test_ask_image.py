"""Testes do endpoint /api/ask-image e do helper _strip_code_fences.

Rode com:  python -m pytest test_ask_image.py -v

Não invocam o Claude CLI — cobrem o parsing de cercas e as validações
(auth, campo ausente, extensão inválida) que acontecem antes do subprocess.
Os testes de extração real (com imagens) são feitos manualmente/integração.
"""
import io

import pytest
from starlette.testclient import TestClient

import claude_web
from claude_web import app, _strip_code_fences, TOKEN


client = TestClient(app)


# ── _strip_code_fences ────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw,expected", [
    ("texto puro", "texto puro"),
    ("```json\n[{\"i\":1}]\n```", '[{"i":1}]'),
    ("```\nabc\n```", "abc"),
    ("  ```json\n{\"a\":1}\n```  ", '{"a":1}'),
    ("```json\n{\"a\":1}", '{"a":1}'),  # cerca inicial sem fechamento
])
def test_strip_code_fences(raw, expected):
    assert _strip_code_fences(raw) == expected


# ── Validações do endpoint (antes do subprocess) ──────────────────────────────

def _png_bytes():
    from PIL import Image
    im = Image.new("RGB", (10, 10), "white")
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()


def test_forbidden_sem_token():
    # Contrato do gateway (rc15): /api/ask* sem token ou com token errado responde 403.
    r = client.post("/api/ask-image", files={"files": ("x.png", _png_bytes(), "image/png")})
    assert r.status_code == 403


def test_400_sem_arquivo():
    r = client.post(f"/api/ask-image?t={TOKEN}")
    assert r.status_code == 400


def test_415_extensao_invalida():
    r = client.post(f"/api/ask-image?t={TOKEN}",
                    files={"files": ("nota.txt", b"oi", "text/plain")})
    assert r.status_code == 415
