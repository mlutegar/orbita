"""P10.1.23.3 — resposta falada (cw/tts.py). Rede real só com ORBITA_TTS_LIVE=1 (texto sintético)."""
import asyncio
import os

import pytest

from cw import tts


def run(c):
    return asyncio.run(c)


def test_clean_text_remove_codigo_comandos_links_segredos():
    t = "Olá **mundo**.\n```bash\nrm -rf /\n```\nUse `git push` e veja https://x.com/a.\n$ npm test\napi_key=abc123 sk-ABCDEFGHIJKLMNOP1234\nFim."
    c = tts.clean_text(t)
    for ruim in ("rm -rf", "git push", "https", "npm test", "abc123", "sk-ABC", "**"):
        assert ruim not in c
    assert "Olá mundo" in c and c.endswith("Fim.")
    assert len(tts.clean_text("a " * 5000)) <= tts.MAX_CHARS


def test_exige_consentimento_e_texto():
    async def ok(t, v): return b"x"
    for consent in (None, False, "true", 1):
        with pytest.raises(tts.TtsError) as e:
            run(tts.speak("oi", None, consent, synth=ok))
        assert e.value.code == "consent_required" and e.value.status == 403
    with pytest.raises(tts.TtsError) as e:
        run(tts.speak("```x```", None, True, synth=ok))
    assert e.value.code == "empty"


def test_voz_invalida_cai_no_padrao_e_envia_texto_limpo():
    seen = {}
    async def synth(t, v): seen.update(t=t, v=v); return b"mp3"
    assert run(tts.speak("Olá `segredo`", "en-US-Evil", True, synth=synth)) == b"mp3"
    assert seen == {"t": "Olá", "v": tts.DEFAULT_VOICE}


def test_erro_de_rede_e_timeout_mapeados():
    async def boom(t, v): raise ConnectionError("x")
    with pytest.raises(tts.TtsError) as e:
        run(tts.speak("oi", None, True, synth=boom))
    assert e.value.code == "network" and e.value.status == 502


def test_cancelar_sintese_pendente():
    async def main():
        async def slow(t, v): await asyncio.sleep(30)
        job = asyncio.ensure_future(tts.speak("oi", None, True, request_id="r1", synth=slow))
        await asyncio.sleep(0.05)
        assert tts.cancel("r1") == 1
        with pytest.raises(asyncio.CancelledError):
            await job
        assert not tts._pending
    run(main())


def test_trechos_curtos_e_parte_pedida():
    texto = " ".join("Esta é a frase número %d da resposta longa." % i for i in range(60))
    ch = tts.split_chunks(tts.clean_text(texto))
    assert len(ch) > 3 and all(len(c) <= tts.CHUNK_CHARS for c in ch)
    assert tts.parts_count(texto) == len(ch)
    vistos = []

    async def fake(t, v):
        vistos.append(t)
        return b"mp3"
    assert run(tts.speak(texto, None, True, synth=fake, part=1)) == b"mp3" and vistos == [ch[1]]
    with pytest.raises(tts.TtsError) as e:
        run(tts.speak(texto, None, True, synth=fake, part=999))
    assert e.value.code == "bad_part"


@pytest.mark.skipif(os.environ.get("ORBITA_TTS_LIVE") != "1", reason="rede externa só com autorização explícita")
def test_sintese_real_ptbr():
    audio = run(tts.speak("Olá, este é um teste sintético do Órbita.", "pt-BR-FranciscaNeural", True))
    assert len(audio) > 2000 and (audio[:3] == b"ID3" or audio[0] == 0xFF)
