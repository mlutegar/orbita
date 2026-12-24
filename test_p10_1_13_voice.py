# -*- coding: utf-8 -*-
"""P10.1.13 — ditado no Brain: áudio sintético + motor falso. Rodar: python -m pytest test_p10_1_13_voice.py -q"""
import asyncio
import io
import math
import os
import struct
import sys
import time
import wave

import pytest
from starlette.testclient import TestClient

import claude_web as cw
from cw.obrain import voice as V


def wav_bytes(seconds=1.0, rate=16000, ch=1, sw=2):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(ch); w.setsampwidth(sw); w.setframerate(rate)
        n = int(seconds * rate)
        w.writeframes(b"".join(struct.pack("<" + "h" * ch, *([int(8000 * math.sin(i / 20.0))] * ch)) for i in range(n)))
    return b.getvalue()


async def agen(data, step=4096, delay=0.0):
    for i in range(0, len(data), step):
        if delay:
            await asyncio.sleep(delay)
        yield data[i:i + step]


def run(c):
    return asyncio.new_event_loop().run_until_complete(c)


def never():
    async def f():
        return False
    return f


def svc(tmp_path, engine=None, **kw):
    e = engine or V.FakeEngine("é... hum, então abre o P10.1.13 em C:\\dev\\app_x e roda o ERP")
    return V.VoiceService(str(tmp_path), engines={"local_whisper": e}, **kw), e


# ── ajuste de fala ─────────────────────────────────────────────────────────────────────────
def test_ajuste_preserva_termos_tecnicos_e_nao_remove_palavras_reais():
    t = "hum, então abre o P10.1.13 em C:\\dev\\app_x e roda o ERP,  é isso"
    r = V.adjust(t)
    assert "P10.1.13" in r and "C:\\dev\\app_x" in r and "ERP" in r and "é isso" in r
    assert "hum" not in r and r[0] == "E"
    assert V.adjust("O problema é, na verdade, o cache") == "O problema é, na verdade, o cache"   # "é" nunca é removido
    assert V.adjust("") == ""


# ── serviço ────────────────────────────────────────────────────────────────────────────────
def test_transcreve_wav_e_remove_temporario(tmp_path):
    s, e = svc(tmp_path)
    r = run(s.transcribe("c1", "u1", agen(wav_bytes()), None, never()))
    assert r["ok"] and "P10.1.13" in r["text"] and r["original"].startswith("é...") and r["engine"] == "fake" and r["external"] is False
    assert os.listdir(s.tmp) == []                                  # nada de áudio retido


def test_normalize_desligado_devolve_original(tmp_path):
    s, _ = svc(tmp_path)
    r = run(s.transcribe("c1", "u", agen(wav_bytes()), None, never(), normalize=False))
    assert r["text"] == r["original"] and r["adjusted"] is False


def test_formato_invalido_vazio_e_nao_wav_sem_ffmpeg(tmp_path):
    s, e = svc(tmp_path, ffmpeg="")
    for data, code in ((b"lixo" * 100, "bad_audio"), (b"RIFF", "bad_audio"), (b"\x1aE\xdf\xa3" + b"\0" * 200, "format_unsupported")):
        with pytest.raises(V.VoiceError) as x:
            run(s.transcribe("c", None, agen(data), None, never()))
        assert x.value.code == code and x.value.status == 415
    assert e.calls == 0 and os.listdir(s.tmp) == []


def test_wav_corrompido_e_formato_wav_nao_suportado(tmp_path):
    s, e = svc(tmp_path)
    bad = wav_bytes()[:60]
    with pytest.raises(V.VoiceError) as x:
        run(s.transcribe("c", None, agen(bad), None, never()))
    assert x.value.code == "bad_audio"
    with pytest.raises(V.VoiceError):
        run(s.transcribe("c", None, agen(wav_bytes(sw=1)), None, never()))      # 8 bits
    assert e.calls == 0


def test_limites_tamanho_e_duracao(tmp_path, monkeypatch):
    s, e = svc(tmp_path)
    with pytest.raises(V.VoiceError) as x:
        run(s.transcribe("c", None, agen(b""), V.MAX_BYTES + 1, never()))
    assert x.value.code == "too_big" and x.value.status == 413
    monkeypatch.setattr(V, "MAX_BYTES", 1000)
    with pytest.raises(V.VoiceError) as x:
        run(s.transcribe("c", None, agen(wav_bytes()), None, never()))          # sem content-length: corta no fluxo
    assert x.value.code == "too_big" and os.listdir(s.tmp) == []
    monkeypatch.setattr(V, "MAX_BYTES", 10 ** 8)
    monkeypatch.setattr(V, "MAX_SECONDS", 0.5)
    with pytest.raises(V.VoiceError) as x:
        run(s.transcribe("c", None, agen(wav_bytes(1.0)), None, never()))
    assert x.value.code == "too_long"


def test_motor_falha_vazio_e_indisponivel(tmp_path):
    s, _ = svc(tmp_path, V.FakeEngine(fail="boom segredo"))
    with pytest.raises(V.VoiceError) as x:
        run(s.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert x.value.code == "engine_failed" and "segredo" not in x.value.message
    s2, _ = svc(tmp_path, V.FakeEngine(text="   "))
    with pytest.raises(V.VoiceError) as x:
        run(s2.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert x.value.code == "empty"
    s3 = V.VoiceService(str(tmp_path), engines={"local_whisper": V.LocalWhisperEngine()})
    s3.engines["local_whisper"].available = lambda: (False, "sem modelo")
    with pytest.raises(V.VoiceError) as x:
        run(s3.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert x.value.code == "engine_unavailable" and x.value.status == 503


def test_auto_nunca_usa_servico_pago(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    s = V.VoiceService(str(tmp_path))
    s.engines["local_whisper"].available = lambda: (False, "x")
    with pytest.raises(V.VoiceError):
        s.pick()                                                      # auto + chave presente, mas sem consentimento: não cai no pago
    s.set_config(engine="openai")
    with pytest.raises(V.VoiceError):
        s.pick()                                                      # escolhido, mas sem consentimento
    s.set_config(openai_consent=True)
    assert s.pick().id == "openai" and s.pick().external
    s.set_config(engine="auto")
    with pytest.raises(V.VoiceError):
        s.pick()                                                      # consentimento sozinho não habilita fallback automático
    s.set_config(engine="off")
    with pytest.raises(V.VoiceError) as x:
        s.pick()
    assert x.value.code == "disabled"


def test_openai_adaptador_com_http_falso(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    seen = {}

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def opener(req, timeout=0):
        seen["url"], seen["auth"], seen["body"] = req.full_url, req.headers.get("Authorization"), req.data
        return R(b'{"text": " ola openai "}')
    e = V.OpenAIEngine(consent=lambda: True, opener=opener)
    s = V.VoiceService(str(tmp_path), engines={"openai": e})
    s.set_config(engine="openai", openai_consent=True)
    r = run(s.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert r["original"] == "ola openai" and r["external"] is True
    assert seen["url"].startswith("https://api.openai.com/") and b'name="language"' in seen["body"] and b"\r\npt\r\n" in seen["body"]
    assert "sk-teste" not in str(s.status())


def test_idempotencia_duplo_clique_e_cache(tmp_path):
    e = V.FakeEngine("uma vez", delay=0.3)
    s, _ = svc(tmp_path, e)

    async def go():
        a = asyncio.ensure_future(s.transcribe("c", "same", agen(wav_bytes()), None, never()))
        await asyncio.sleep(0.05)
        b = asyncio.ensure_future(s.transcribe("c", "same", agen(wav_bytes()), None, never()))
        ra, rb = await asyncio.gather(a, b)
        rc = await s.transcribe("c", "same", agen(wav_bytes()), None, never())
        return ra, rb, rc
    ra, rb, rc = run(go())
    assert e.calls == 1 and ra["text"] == rb["text"] == rc["text"] and rc.get("repeated")


def test_isolamento_por_conversa_no_cancelamento(tmp_path):
    e = V.FakeEngine("x", delay=0.4)
    s, _ = svc(tmp_path, e)

    async def go():
        t = asyncio.ensure_future(s.transcribe("c1", "u", agen(wav_bytes()), None, never()))
        await asyncio.sleep(0.1)
        other = s.cancel("c2", "u")                                    # outra conversa não cancela
        mine = s.cancel("c1", "u")
        with pytest.raises(asyncio.CancelledError):
            await t
        return other, mine
    other, mine = run(go())
    assert other == {"cancelled": False} and mine == {"cancelled": True}
    time.sleep(0.5)
    assert os.listdir(s.tmp) == []                                    # limpeza no cancelamento


def test_desconexao_cancela_e_limpa(tmp_path):
    e = V.FakeEngine("x", delay=2.0)
    s, _ = svc(tmp_path, e)
    calls = {"n": 0}

    async def disc():
        calls["n"] += 1
        return calls["n"] > 1

    async def go():
        with pytest.raises(asyncio.CancelledError):
            await s.transcribe("c", "u", agen(wav_bytes()), None, disc)
    run(go())
    time.sleep(2.2)
    assert os.listdir(s.tmp) == []


def test_concorrencia_limitada_e_timeout(tmp_path, monkeypatch):
    e = V.FakeEngine("x", delay=0.6)
    s, _ = svc(tmp_path, e)

    async def go():
        a = asyncio.ensure_future(s.transcribe("c", "a", agen(wav_bytes()), None, never()))
        await asyncio.sleep(0.15)
        with pytest.raises(V.VoiceError) as x:
            await s.transcribe("c", "b", agen(wav_bytes()), None, never())
        assert x.value.code == "busy" and x.value.status == 429
        await a
    run(go())
    monkeypatch.setattr(V, "TIMEOUT_S", 0.1)
    s2, _ = svc(tmp_path / "t", V.FakeEngine("x", delay=0.5)) if (tmp_path / "t").mkdir() is None else (None, None)
    with pytest.raises(V.VoiceError) as x:
        run(s2.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert x.value.code == "timeout"


def test_reinicio_limpa_temporarios(tmp_path):
    os.makedirs(tmp_path / "voice_tmp")
    (tmp_path / "voice_tmp" / "sobra.bin").write_bytes(b"x" * 100)
    s, _ = svc(tmp_path)
    assert os.listdir(s.tmp) == []


def test_sem_log_de_conteudo(tmp_path, caplog):
    s, _ = svc(tmp_path, V.FakeEngine("SEGREDO-FALADO"))
    with caplog.at_level("DEBUG"):
        run(s.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert "SEGREDO-FALADO" not in caplog.text


def test_resample_estereo_44k(tmp_path):
    p = tmp_path / "a.wav"
    p.write_bytes(wav_bytes(1.0, rate=44100, ch=2))
    a, d = V.read_wav_pcm(str(p))
    assert abs(len(a) - 16000) < 5 and abs(d - 1.0) < 0.01


# ── HTTP (app real) ────────────────────────────────────────────────────────────────────────
@pytest.fixture
def http(tmp_path, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(cw, "DATA_DIR", str(tmp_path / "d"))
    os.makedirs(tmp_path / "d", exist_ok=True)
    monkeypatch.setattr(cw._db, "db_enabled", lambda: False)
    monkeypatch.setattr(cw, "_OB_SVC", None)
    fake = V.FakeEngine("texto ditado de teste")
    monkeypatch.setattr(V, "LocalWhisperEngine", lambda: fake)
    pa, pb = tmp_path / "ProjA", tmp_path / "ProjB"
    pa.mkdir(); pb.mkdir()
    monkeypatch.setattr(cw, "_allowed_open_roots", lambda: [str(tmp_path)])
    monkeypatch.setattr(cw.S, "paths", {f"{cw.norm(str(pa))}::aaa": str(pa), f"{cw.norm(str(pb))}::bbb": str(pb)}, raising=False)

    def client(cookie=True, origin=None):
        c = TestClient(cw.app, base_url="http://testserver")
        if cookie:
            c.cookies.set("sid", cw.TOKEN)
        if origin:
            c.headers["origin"] = origin
        return c
    return type("H", (), dict(client=client, pa=str(pa), pb=str(pb), fake=fake))


def conv_of(c, proj):
    return c.get("/api/obrain/conversation", params={"project": proj}).json()["conversation"]["id"]


def test_http_transcreve_sem_enviar_mensagem(http):
    c = http.client()
    cid = conv_of(c, http.pa)
    n0 = len(c.get("/api/obrain/messages", params={"conv": cid}).json()["messages"])
    r = c.post("/api/obrain/voice/transcribe", params={"conv": cid, "uid": "u1"}, content=wav_bytes())
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ok"] and j["text"] == "Texto ditado de teste" and j["original"] == "texto ditado de teste" and r.headers["cache-control"] == "no-store"
    assert len(c.get("/api/obrain/messages", params={"conv": cid}).json()["messages"]) == n0        # nunca envia
    assert c.get("/api/obrain/attachments/pending", params={"conv": cid}).json()["attachments"] == []  # nem vira anexo


def test_http_autenticacao_origem_projeto_e_formato(http):
    c = http.client()
    cid = conv_of(c, http.pa)
    assert http.client(cookie=False).post("/api/obrain/voice/transcribe", params={"conv": cid}, content=wav_bytes()).status_code in (401, 403)
    assert http.client(origin="http://evil.example").post("/api/obrain/voice/transcribe", params={"conv": cid}, content=wav_bytes()).status_code == 403
    assert c.post("/api/obrain/voice/transcribe", params={"conv": "nao-existe"}, content=wav_bytes()).status_code == 404
    r = c.post("/api/obrain/voice/transcribe", params={"conv": cid}, content=b"nao e audio" * 20)
    assert r.status_code == 415 and r.json()["code"] == "bad_audio"
    assert http.fake.calls == 0
    s = c.get("/api/obrain/voice/status").json()
    assert s["ok"] and s["limits"]["max_seconds"] == 300 and "OPENAI" not in str(s) and "sk-" not in str(s)
    assert http.client(cookie=False).get("/api/obrain/voice/status").status_code in (401, 403)


def test_http_config_exige_origem_e_valida(http):
    c = http.client()
    assert c.post("/api/obrain/voice/config", json={"engine": "off"}).json()["config"]["engine"] == "off"
    cid = conv_of(c, http.pa)
    r = c.post("/api/obrain/voice/transcribe", params={"conv": cid}, content=wav_bytes())
    assert r.status_code == 503 and r.json()["code"] == "disabled"
    assert c.post("/api/obrain/voice/config", json={"engine": "rm -rf"}).status_code == 400
    assert http.client(origin="http://evil.example").post("/api/obrain/voice/config", json={"engine": "auto"}).status_code == 403


def test_http_cancelar_outra_conversa_nao_afeta(http):
    c = http.client()
    ca, cb = conv_of(c, http.pa), conv_of(c, http.pb)
    r = c.post("/api/obrain/voice/cancel", json={"conv_id": cb, "uid": "u"}).json()
    assert r["ok"] and r["cancelled"] is False


# ── P10.1.13.1: abas normais (mesmo serviço) ───────────────────────────────────────────────
def test_http_aba_normal_transcreve_com_o_mesmo_servico(http):
    c = http.client()
    key = next(iter(cw.S.paths))
    r = c.post("/api/voice/transcribe", params={"tab": key, "uid": "t1"}, content=wav_bytes())
    assert r.status_code == 200, r.text
    assert r.json()["text"] == "Texto ditado de teste" and r.headers["cache-control"] == "no-store"
    assert http.fake.calls == 1
    assert c.post("/api/voice/transcribe", params={"tab": "nao::existe"}, content=wav_bytes()).status_code == 404
    assert c.post("/api/voice/transcribe", params={"tab": key}, content=b"lixo" * 50).status_code == 415
    assert http.client(cookie=False).post("/api/voice/transcribe", params={"tab": key}, content=wav_bytes()).status_code in (401, 403)
    assert http.client(origin="http://evil.example").post("/api/voice/transcribe", params={"tab": key}, content=wav_bytes()).status_code == 403
    assert c.get("/api/voice/status").json()["ok"]
    # mesmo uid em outra aba não reaproveita o resultado (isolamento por escopo)
    key2 = [k for k in cw.S.paths if k != key][0]
    r2 = c.post("/api/voice/transcribe", params={"tab": key2, "uid": "t1"}, content=wav_bytes())
    assert r2.status_code == 200 and not r2.json().get("repeated") and http.fake.calls == 2
    assert c.post("/api/voice/cancel", json={"tab": key, "uid": "x"}).json()["cancelled"] is False


def test_aba_e_brain_compartilham_instancia_e_limite(http):
    c = http.client()
    from cw.obrain import voice as VV
    conv_of(c, http.pa)                       # cria o serviço do Brain
    assert VV.get_service(os.path.join(cw.DATA_DIR, "orbita_brain")) is VV.get_service(os.path.join(cw.DATA_DIR, "orbita_brain"))


# ── P10.1.13.1b: Whisper externo (app empacotado) ─────────────────────────────────────────────────
def test_validate_python_path(tmp_path):
    assert not V.validate_python_path("")[0]
    assert not V.validate_python_path("python.exe")[0]                  # relativo
    assert not V.validate_python_path(str(tmp_path / "python.exe"))[0]  # inexistente
    ev = tmp_path / "evil.exe"; ev.write_bytes(b"x")
    assert not V.validate_python_path(str(ev))[0]                       # nome inesperado
    assert not V.validate_python_path("python.exe; calc")[0]
    assert V.validate_python_path(sys.executable)[0]


def test_externo_indisponivel_mensagens(tmp_path, monkeypatch):
    svc = V.VoiceService(str(tmp_path))
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(V.LocalWhisperEngine, "_use_external", lambda self: True)
    ok, why = svc.engines["local_whisper"].available()
    assert not ok and "whisper_python" in why
    with pytest.raises(V.VoiceError) as e:
        svc.set_config(whisper_python="relativo/python.exe")
    assert e.value.code == "bad_python"
    c = svc.set_config(whisper_python=sys.executable)
    assert c["whisper_python"] == os.path.abspath(sys.executable)
    ok, why = svc.engines["local_whisper"].available()
    assert not ok or why == ""          # depende do Python de teste ter whisper+modelo; nunca levanta exceção
    assert svc.config()["whisper_python"]
    svc.set_config(whisper_python="")
    assert svc.config()["whisper_python"] == ""


def test_externo_run_subprocesso_sem_segredos(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "segredo-nao-pode-vazar")
    monkeypatch.setattr(V, "_WORKER_CODE", 'import os,json,sys\nprint(json.dumps({"text": "ok:" + os.environ.get("OPENAI_API_KEY","sem-chave") + ":" + sys.argv[2]}))')
    eng = V.ExternalWhisperEngine(lambda: sys.executable)
    p = tmp_path / "a.wav"; p.write_bytes(wav_bytes(0.5))
    assert eng.run(None, str(p), "pt") == "ok:sem-chave:pt"
    assert eng.run(None, str(p), "pt; rm -rf /") == "ok:sem-chave:pt"      # idioma inválido vira pt
    monkeypatch.setattr(V, "_WORKER_CODE", 'import json\nprint(json.dumps({"err":"import"}))')
    with pytest.raises(V.VoiceError) as e:
        eng.run(None, str(p), "pt")
    assert e.value.status == 503
    monkeypatch.setattr(V, "_WORKER_CODE", 'raise SystemExit(3)')
    with pytest.raises(V.VoiceError) as e:
        eng.run(None, str(p), "pt")
    assert e.value.code == "engine_failed"


# ── P10.1.13.2: Groq ──────────────────────────────────────────────────────────────────────
def _groq_svc(tmp_path, monkeypatch, opener, consent=True):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-segredo-teste")
    e = V.GroqEngine(consent=lambda: consent, opener=opener)
    s = V.VoiceService(str(tmp_path), engines={"local_whisper": V.FakeEngine("local"), "groq": e})
    return s


def test_groq_contrato_consentimento_e_sem_vazar_chave(tmp_path, monkeypatch):
    seen = {}

    class R(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def opener(req, timeout=0):
        seen["url"], seen["auth"], seen["body"] = req.full_url, req.headers.get("Authorization"), req.data
        return R(b'{"text": " ola groq "}')
    s = _groq_svc(tmp_path, monkeypatch, opener, consent=False)
    with pytest.raises(V.VoiceError) as x:
        s.pick()
    assert x.value.code == "consent_required"                         # auto + chave: pede consentimento, nada enviado
    assert "url" not in seen
    s.set_config(groq_consent=True)
    s.engines["groq"].consent = lambda: True
    r = run(s.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert r["original"] == "ola groq" and r["engine"] == "groq" and r["external"] is True
    assert seen["url"] == "https://api.groq.com/openai/v1/audio/transcriptions" and seen["auth"] == "Bearer gsk-segredo-teste"
    for need in (b"whisper-large-v3", b"\r\npt\r\n", b'name="temperature"\r\n\r\n0\r\n'):
        assert need in seen["body"]
    assert "gsk-segredo-teste" not in str(s.status()) and "gsk-segredo-teste" not in str(r)
    s.set_config(engine="local_whisper")
    assert s.pick().id == "fake"                                      # local segue como opção manual


@pytest.mark.parametrize("exc,code", [("401", "engine_auth"), ("429", "rate_limited"), ("500", "engine_failed"),
                                      ("net", "offline"), ("timeout", "offline"), ("json", "engine_failed")])
def test_groq_erros_sem_expor_segredo(tmp_path, monkeypatch, exc, code):
    import urllib.error

    def opener(req, timeout=0):
        if exc in ("401", "429", "500"):
            raise urllib.error.HTTPError(req.full_url, int(exc), "gsk-segredo-teste", {}, io.BytesIO(b"gsk-segredo-teste"))
        if exc == "net":
            raise urllib.error.URLError("gsk-segredo-teste")
        if exc == "timeout":
            raise TimeoutError("gsk-segredo-teste")
        class R(io.BytesIO):
            def __enter__(self): return self
            def __exit__(self, *a): return False
        return R(b"<html>nao json</html>")
    s = _groq_svc(tmp_path, monkeypatch, opener)
    s.set_config(engine="groq", groq_consent=True)
    with pytest.raises(V.VoiceError) as x:
        run(s.transcribe("c", None, agen(wav_bytes()), None, never()))
    assert x.value.code == code and "gsk-segredo-teste" not in str(x.value)
    assert not os.listdir(os.path.join(str(tmp_path), "tmp")) if os.path.isdir(os.path.join(str(tmp_path), "tmp")) else True


def test_cancelar_servico_externo_libera_na_hora_sem_duplicar_nem_misturar(tmp_path):
    e = V.FakeEngine("antigo", delay=1.5, cancel_mode="abandon")
    s, _ = svc(tmp_path, e)

    async def go():
        t = asyncio.ensure_future(s.transcribe("c", "u1", agen(wav_bytes()), None, never()))
        await asyncio.sleep(0.3)
        assert s.cancel("c", "u1") == {"cancelled": True}
        with pytest.raises(asyncio.CancelledError):
            await t
        e.text, e.delay = "novo", 0.0
        t0 = time.time()
        r = await s.transcribe("c", "u2", agen(wav_bytes()), None, never())   # sem 429 e sem esperar a antiga
        return r, time.time() - t0
    r, dt = run(go())
    assert r["text"] == "Novo" and dt < 1.0 and e.calls == 2
    assert s._busy == 0 or s._busy == 1                                     # a antiga ainda termina em segundo plano
    time.sleep(1.5)
    assert s._busy == 0 and s._abandoned == 0 and os.listdir(s.tmp) == []
    assert ("c", "u1") not in s._done                                        # resultado cancelado nunca é entregue


def test_cancelar_motor_nao_interrompivel_mantem_a_vaga(tmp_path):
    e = V.FakeEngine("x", delay=0.8)                                        # sem cancel_mode: thread não interrompível
    s, _ = svc(tmp_path, e)

    async def go():
        t = asyncio.ensure_future(s.transcribe("c", "u1", agen(wav_bytes()), None, never()))
        await asyncio.sleep(0.3)
        s.cancel("c", "u1")
        with pytest.raises(asyncio.CancelledError):
            await t
        with pytest.raises(V.VoiceError) as x:
            await s.transcribe("c", "u2", agen(wav_bytes()), None, never())
        assert x.value.code == "busy"
    run(go())
    time.sleep(0.8)
    assert s._busy == 0


def test_limite_de_abandonadas_evita_acumulo(tmp_path):
    e = V.FakeEngine("x", delay=1.0, cancel_mode="abandon")
    s, _ = svc(tmp_path, e)

    async def go():
        for i in range(V.MAX_ABANDONED):
            t = asyncio.ensure_future(s.transcribe("c", f"u{i}", agen(wav_bytes()), None, never()))
            await asyncio.sleep(0.2)
            s.cancel("c", f"u{i}")
            with pytest.raises(asyncio.CancelledError):
                await t
        with pytest.raises(V.VoiceError) as x:
            await s.transcribe("c", "z", agen(wav_bytes()), None, never())
        assert x.value.code == "busy"
    run(go())
    time.sleep(1.3)
    assert s._busy == 0 and s._abandoned == 0


def test_token_de_cancelamento_encerra_so_o_processo_da_chamada():
    import subprocess
    tok = V.CancelToken()
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        tok.attach(p)
        tok.cancel()
        assert p.wait(timeout=5) is not None and other.poll() is None
        late = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        tok.attach(late)                                   # cancelado antes de o processo existir: morre ao anexar
        assert late.wait(timeout=5) is not None
    finally:
        other.kill()
