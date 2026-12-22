"""P10.1.23.3 — resposta falada com edge-tts (serviço de leitura em voz alta da Microsoft Edge).

edge-tts (rany2/edge-tts, LGPL-3.0-only; srt.py MIT) é um cliente NÃO oficial do endpoint de
"Ler em voz alta" do Edge. Não é uma API contratada: pode mudar, limitar ou bloquear sem aviso.
O texto sai do computador para o serviço externo, por isso só é enviado com consentimento
explícito (`consent=true`) e depois de higienizado (sem código, comandos, URLs, segredos).
O áudio fica só em memória (nenhum arquivo temporário). Sem fallback pago.
"""
import asyncio
import re

try:  # dependência opcional: sem ela o recurso fica "indisponível", o app segue
    import edge_tts as _edge
except Exception:  # pragma: no cover
    _edge = None

VOICES = [
    ("pt-BR-FranciscaNeural", "Francisca (feminina)"),
    ("pt-BR-ThalitaMultilingualNeural", "Thalita (feminina)"),
    ("pt-BR-AntonioNeural", "Antonio (masculino)"),
]
DEFAULT_VOICE = VOICES[0][0]
MAX_CHARS = 3000
CHUNK_CHARS = 300   # o edge-tts sintetiza ~em tempo real: trechos curtos começam a tocar em poucos segundos
TIMEOUT_S = 30
NOTICE = ("O texto desta resposta será enviado ao serviço de voz online da Microsoft (via edge-tts, "
          "não oficial) para virar áudio. Blocos de código, comandos, links e possíveis segredos são "
          "removidos antes. Não há garantia de disponibilidade nem de gratuidade.")


class TtsError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


_SECRET = re.compile(
    r"(?i)(?:\b(?:sk|gsk|ghp|gho|ghs|xox[bpas]|AKIA|AIza)[-_A-Za-z0-9]{12,}"
    r"|bearer\s+[A-Za-z0-9._~+/=-]{12,}"
    r"|(?:api[_-]?key|token|secret|senha|password|passwd)\s*[:=]\s*\S+"
    r"|\b[A-Fa-f0-9]{32,}\b|\b[A-Za-z0-9+/_-]{40,}={0,2})")


def clean_text(text):
    """Só o texto público para falar: remove código, comandos, links, markdown e segredos."""
    t = str(text or "")
    t = re.sub(r"```.*?(?:```|$)", " ", t, flags=re.S)           # blocos de código (inclusive abertos)
    t = re.sub(r"`[^`\n]*`", " ", t)                                # código inline
    t = re.sub(r"(?m)^\s*(?:\$|PS [^>\n]*>)\s+\S.*$", " ", t)           # linhas de comando de terminal
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)                  # [texto](url) -> texto
    t = re.sub(r"https?://\S+|\b[A-Za-z]:\\\S+", " ", t)           # URLs e caminhos Windows
    t = _SECRET.sub(" ", t)
    t = re.sub(r"(?m)^\s{0,3}(?:#{1,6}|[-*+>]|\d+[.)])\s+", "", t)  # marcadores markdown
    t = re.sub(r"[*_~|]{1,3}", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:MAX_CHARS]


def split_chunks(clean, size=CHUNK_CHARS):
    """Divide o texto já higienizado em trechos de até `size` caracteres, preferindo fim de frase."""
    out, cur = [], ""
    for sent in re.split(r"(?<=[.!?…;:])\s+", clean):
        while len(sent) > size:                       # frase gigante: corta no último espaço
            cut = sent.rfind(" ", 0, size) or size
            if cut <= 0:
                cut = size
            if cur:
                out.append(cur)
                cur = ""
            out.append(sent[:cut].strip())
            sent = sent[cut:].strip()
        if cur and len(cur) + 1 + len(sent) > size:
            out.append(cur)
            cur = ""
        cur = (cur + " " + sent).strip() if cur else sent
    if cur:
        out.append(cur)
    return [c for c in out if c]


def parts_count(text):
    return len(split_chunks(clean_text(text))) or 1


def available():
    return _edge is not None


def valid_voice(v):
    return v if any(v == x[0] for x in VOICES) else DEFAULT_VOICE


def status():
    return {"available": available(), "voices": [{"id": i, "label": l} for i, l in VOICES],
            "default_voice": DEFAULT_VOICE, "notice": NOTICE, "max_chars": MAX_CHARS,
            "provider": "edge-tts (não oficial)"}


async def _synth(text, voice):
    out = bytearray()
    async for ch in _edge.Communicate(text, voice).stream():
        if ch.get("type") == "audio":
            out += ch["data"]
    if not out:
        raise TtsError("no_audio", "O serviço não devolveu áudio.", 502)
    return bytes(out)


_pending = {}  # request_id -> task (cancelável por /api/tts/cancel)


async def speak(text, voice, consent, request_id=None, synth=None, part=0):
    """Devolve bytes MP3 do trecho `part` (0 = primeiro). Levanta TtsError (sem consentimento, sem texto, rede...)."""
    if consent is not True:
        raise TtsError("consent_required", "É preciso autorizar o envio do texto ao serviço externo.", 403)
    if not available() and synth is None:
        raise TtsError("unavailable", "edge-tts não está disponível neste executável.", 503)
    clean = clean_text(text)
    if not clean:
        raise TtsError("empty", "Nada público para ler nesta resposta.", 422)
    chunks = split_chunks(clean)
    try:
        clean = chunks[int(part or 0)]
    except (IndexError, ValueError, TypeError):
        raise TtsError("bad_part", "Trecho inexistente.", 400)
    task = asyncio.ensure_future(asyncio.wait_for((synth or _synth)(clean, valid_voice(voice)), TIMEOUT_S))
    rid = str(request_id or "")[:64]
    if rid:
        old = _pending.pop(rid, None)
        if old:
            old.cancel()
        _pending[rid] = task
    try:
        return await task
    except asyncio.CancelledError:
        task.cancel()
        raise
    except TtsError:
        raise
    except asyncio.TimeoutError:
        raise TtsError("timeout", "O serviço de voz demorou demais.", 504)
    except Exception as e:  # rede, bloqueio do serviço, etc.
        raise TtsError("network", "Falha ao contatar o serviço de voz: " + type(e).__name__, 502)
    finally:
        if rid and _pending.get(rid) is task:
            _pending.pop(rid, None)


def cancel(request_id=None):
    """Cancela a síntese pendente de um id (ou todas)."""
    ids = [str(request_id)] if request_id else list(_pending)
    n = 0
    for i in ids:
        t = _pending.pop(i, None)
        if t and not t.done():
            t.cancel()
            n += 1
    return n
