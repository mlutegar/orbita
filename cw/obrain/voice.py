"""P10.1.13 — ditado no Brain: áudio -> texto (rascunho). Sem envio automático, sem guardar áudio, sem log de conteúdo.

Motores (adaptadores):
  local_whisper  openai-whisper já instalado + modelo JÁ presente em disco. Nunca baixa modelo, nunca chama ffmpeg
                 (recebe WAV PCM; o cliente converte para WAV 16 kHz mono no navegador). Custo: zero. Áudio não sai do PC.
  openai         API de transcrição da OpenAI (mesmo contrato do bot Telegram do ERP). EXTERNO e PAGO: só com
                 consentimento explícito na configuração + OPENAI_API_KEY no ambiente. Nunca é fallback automático.
  fake           somente testes.
Formatos não-WAV só são aceitos se houver ffmpeg no PATH (conversão por argv, sem shell); caso contrário, 415.
"""
from __future__ import annotations

import asyncio
import contextvars
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import uuid
import wave
from concurrent.futures import ThreadPoolExecutor

MAX_BYTES = 16 * 1024 * 1024          # corpo máximo (WAV 16 kHz mono 16 bit ≈ 32 KB/s -> ~8 min)
MAX_SECONDS = 300                     # duração máxima aceita
MAX_CONCURRENT = 1                    # um motor por vez (CPU/RAM)
TIMEOUT_S = 120
RESULT_TTL_S = 180                    # idempotência: mesmo uid devolve o mesmo resultado nesse intervalo
OPENAI_URL = "https://api.openai.com/v1/audio/transcriptions"
OPENAI_LIMIT = 25 * 1024 * 1024
GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
GROQ_MODEL = "whisper-large-v3"
GROQ_LIMIT = 25 * 1024 * 1024
GROQ_MODELS = ("whisper-large-v3", "whisper-large-v3-turbo")
CONTEXT_MAX = 800                     # limite prático do parâmetro prompt/initial_prompt (~224 tokens)
GROQ_CONTEXT = "Michel Lutegar, IAZAN, IBMEC, Órbita, Claude."   # só orienta a grafia (parâmetro prompt do Whisper)
MAX_ABANDONED = 3                     # threads de motor externo já canceladas e ainda terminando (não bloqueiam o usuário)
ENGINES = ("auto", "local_whisper", "groq", "openai", "off")


class CancelToken:
    """Sinal de cancelamento de UMA chamada de motor (nunca compartilhado entre transcrições)."""
    def __init__(self):
        self.event = threading.Event()
        self.proc = None
        self._lock = threading.Lock()

    def attach(self, proc):
        with self._lock:
            self.proc = proc
            if self.event.is_set():
                self._kill(proc)

    def cancel(self):
        with self._lock:
            self.event.set()
            if self.proc is not None:
                self._kill(self.proc)

    @staticmethod
    def _kill(proc):
        try:
            proc.kill()
        except Exception:
            pass


_CANCEL = contextvars.ContextVar("voice_cancel", default=None)


class VoiceError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


# ── detecção de conteúdo (nunca confia no nome/Content-Type) ─────────────────────────────────────
def sniff(head: bytes) -> str:
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    if head[:4] == b"OggS":
        return "ogg"
    if head[4:8] == b"ftyp":
        return "mp4"
    if head[:4] == b"fLaC":
        return "flac"
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return "mp3"
    return ""


def read_wav_pcm(path: str):
    """WAV PCM16 -> (amostras float32 mono 16 kHz | None sem numpy, duração em s). Rejeita o resto com VoiceError.
    Sem numpy (ex.: pacote enxuto) só WAV 16 kHz mono passa — é o que o navegador envia — e o motor local não roda."""
    try:
        import numpy as np
    except Exception:
        np = None
    try:
        with wave.open(path, "rb") as w:
            ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if sw != 2 or ch not in (1, 2) or not (8000 <= rate <= 48000):
                raise VoiceError("bad_audio", "WAV não suportado (use PCM 16 bits, mono/estéreo, 8–48 kHz).", 415)
            dur = n / float(rate) if rate else 0
            if dur > MAX_SECONDS:
                raise VoiceError("too_long", f"Áudio maior que {MAX_SECONDS // 60} minutos.", 413)
            if np is None:
                if ch != 1 or rate != 16000:
                    raise VoiceError("bad_audio", "Sem numpy no Órbita: envie WAV 16 kHz mono.", 415)
                w.readframes(min(n, 16000))      # valida que o corpo é legível
                return None, dur
            raw = w.readframes(n)
    except VoiceError:
        raise
    except (wave.Error, EOFError, struct.error):
        raise VoiceError("bad_audio", "Arquivo de áudio inválido ou corrompido.", 415)
    a = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    if ch == 2:
        a = a[: len(a) // 2 * 2].reshape(-1, 2).mean(axis=1)
    if rate != 16000 and len(a):
        m = int(len(a) * 16000 / rate)
        a = np.interp(np.linspace(0, len(a) - 1, m), np.arange(len(a)), a).astype("float32")
    return a, dur


# ── ajuste natural da fala (determinístico, local; sem LLM) ───────────────────────────────────────
# nunca remove "é"/"e" simples (são palavras): só hesitações inequívocas, com vírgula/reticências opcionais
_FILLER = re.compile(r"(?i)(?<![\w])(?:é{2,}|é(?=\.{3}|…)|e{2,}h*|eh+|hm+|hum+|ahn+|ãh+|uhn+)(?![\w])\s*[,.…]*")
# tokens protegidos: caminhos, identificadores com dígito/_/./-, SIGLAS, P10.1.13, URLs, e-mails
_PROTECT = re.compile(r"(?:[A-Za-z]:\\\S+|/\S*[/.]\S+|\S*[\\/]\S+|\b[A-Z]{2,}\d*[\w.\-]*\b|\b\w*[\d_]\w*(?:[.\-]\w+)*\b|https?://\S+|\S+@\S+\.\S+)")


def adjust(text: str) -> str:
    """Limpeza segura: remove só hesitações isoladas (“é…”, “hum,”), espaços, repetição idêntica de palavra
    curta colada (“de de” fica — pode ser intencional) e capitaliza o início. Tokens técnicos ficam intactos."""
    t = (text or "").strip()
    if not t:
        return ""
    keep = []

    def stash(m):
        keep.append(m.group(0))
        return f"\u0000{len(keep) - 1}\u0000"

    t = _PROTECT.sub(stash, t)
    t = _FILLER.sub("", t)
    t = re.sub(r"[ \t]{2,}", " ", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t).strip(" ,;")
    if t and t[0].isalpha():
        t = t[0].upper() + t[1:]
    return re.sub(r"\u0000(\d+)\u0000", lambda m: keep[int(m.group(1))], t)


# ── motores ───────────────────────────────────────────────────────────────────────────────────────
class Engine:
    id = ""
    label = ""
    external = False
    destination = ""
    # "abandon": serviço externo (só espera rede); cancelar descarta a resposta e libera a vaga na hora.
    # "kill": subprocesso; cancelar encerra o processo. False: thread não interrompível (a vaga só volta ao terminar).
    cancel_mode = False
    opts = None                    # ajustes do usuário (voice.json) aplicados nesta chamada; definido pelo serviço

    def available(self):
        return False, "indisponível"

    def params(self, language: str) -> dict:
        """Parâmetros REAIS desta transcrição (os mesmos que run() usa). Nunca inclui chave/cabeçalho."""
        return {"language": language or None}

    def run(self, samples, wav_path: str, language: str) -> str:   # bloqueante; roda em thread
        raise NotImplementedError


class FakeEngine(Engine):
    id, label = "fake", "Motor de teste"

    def __init__(self, text="olá mundo", delay=0.0, fail=None, cancel_mode=False):
        self.text, self.delay, self.fail, self.calls, self.cancel_mode = text, delay, fail, 0, cancel_mode

    def available(self):
        return True, ""

    def run(self, samples, wav_path, language):
        self.calls += 1
        time.sleep(self.delay)
        if self.fail:
            raise RuntimeError(self.fail)
        return self.text


def _local_params(opts, language):
    """Parâmetros do Whisper local (em processo ou no Python externo)."""
    o = opts or {}
    ctx, t = o.get("context"), o.get("temperature")
    lang = None if language == "auto" else (language if re.fullmatch(r"[a-z]{2,3}", language or "") else "pt")
    return {"model": LocalWhisperEngine.MODEL, "language": lang,
            "temperature": t if t is not None else "padrão do Whisper (0 com fallback até 1)",
            "initial_prompt": (LocalWhisperEngine.PROMPT if ctx is None else ctx)[:CONTEXT_MAX]}


class LocalWhisperEngine(Engine):
    id, label = "local_whisper", "Whisper local (neste PC)"
    MODEL = os.environ.get("ORBITA_WHISPER_MODEL", "base")
    # vocabulário do domínio: só orienta a grafia de termos (não é instrução); pode ser trocado/zerado por ORBITA_WHISPER_PROMPT
    PROMPT = os.environ.get("ORBITA_WHISPER_PROMPT", "Órbita, Brain, Claude Code, ERP, Tailscale, SQLite, Telegram, Whisper, prompt P10.1.13, GitHub, Python.")

    def __init__(self, get_python=lambda: ""):
        self._model = None
        self.bind(get_python)

    def bind(self, get_python):
        self.get_python = get_python
        self._ext = ExternalWhisperEngine(get_python)

    def _use_external(self):
        import sys
        if self.get_python():
            return True
        try:
            import importlib.util
            if importlib.util.find_spec("whisper") is not None:
                return False
        except Exception:
            pass
        return bool(getattr(sys, "frozen", False))

    @staticmethod
    def _model_file(name):
        root = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
        return os.path.join(root, "whisper", f"{name}.pt")

    def available(self):
        if self._use_external():
            return self._ext.available()
        try:
            import importlib.util
            if importlib.util.find_spec("whisper") is None:
                return False, "openai-whisper não instalado"
        except Exception:
            return False, "openai-whisper não instalado"
        if not os.path.exists(self._model_file(self.MODEL)):
            return False, f"modelo '{self.MODEL}' não baixado (o Órbita não baixa modelos sozinho)"
        return True, ""

    def params(self, language):
        return _local_params(self.opts, language)

    def run(self, samples, wav_path, language):
        if self._use_external():
            self._ext.opts = self.opts
            return self._ext.run(samples, wav_path, language)
        import whisper
        if samples is None:
            raise VoiceError("engine_unavailable", "numpy ausente: o motor local não pode rodar.", 503)
        if self._model is None:
            self._model = whisper.load_model(self.MODEL, download_root=os.path.dirname(self._model_file(self.MODEL)))
        p = self.params(language)
        kw = {"temperature": p["temperature"]} if isinstance(p["temperature"], float) else {}
        r = self._model.transcribe(samples, language=p["language"], fp16=False, condition_on_previous_text=False,
                                  initial_prompt=p["initial_prompt"] or None, **kw)
        return (r.get("text") or "").strip()


# Código FIXO do worker (nunca montado a partir de entrada do usuário). Roda no Python configurado, lê o WAV
# 16 kHz mono que o servidor já validou e imprime uma linha JSON. Sem rede, sem download de modelo.
_WORKER_CODE = r"""
import sys, os, json, wave
try:
    import numpy as np, whisper
    model, lang, wav, root = sys.argv[1:5]
    temp = sys.argv[5] if len(sys.argv) > 5 else ""
    kw = {"temperature": float(temp)} if temp else {}
    if not os.path.exists(os.path.join(root, model + ".pt")):
        print(json.dumps({"err": "model_missing"})); sys.exit(0)
    with wave.open(wav, "rb") as w:
        raw = w.readframes(w.getnframes())
    a = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
    m = whisper.load_model(model, download_root=root)
    r = m.transcribe(a, language=lang or None, fp16=False, condition_on_previous_text=False,
                     initial_prompt=os.environ.get("ORBITA_WHISPER_PROMPT_IN") or None, **kw)
    print(json.dumps({"text": (r.get("text") or "").strip()}))
except ImportError:
    print(json.dumps({"err": "import"}))
"""


def validate_python_path(p):
    """Caminho explícito do Python que tem openai-whisper. Só aceita arquivo absoluto existente chamado python*/pythonw*."""
    if not isinstance(p, str) or not p.strip() or len(p) > 400 or "\x00" in p:
        return False, "caminho vazio ou inválido"
    p = p.strip().strip('"')
    if not os.path.isabs(p):
        return False, "use o caminho completo do python.exe"
    if not os.path.isfile(p):
        return False, "arquivo não encontrado"
    if not re.fullmatch(r"(?i)python(w)?(\d+(\.\d+)*)?(\.exe)?", os.path.basename(p)):
        return False, "o arquivo precisa se chamar python (python.exe, python3.12...)"
    return True, os.path.abspath(p)


def _site_dirs(py):
    base = os.path.dirname(py)
    out = []
    for root in (base, os.path.dirname(base)):
        out.append(os.path.join(root, "Lib", "site-packages"))
        try:
            import glob
            out += glob.glob(os.path.join(root, "lib", "python3*", "site-packages"))
        except Exception:
            pass
    return out


def python_has_whisper(py):
    """Checagem barata, SEM executar nada: procura os pacotes no site-packages do interpretador."""
    for d in _site_dirs(py):
        if os.path.isdir(os.path.join(d, "whisper")) and os.path.isdir(os.path.join(d, "torch")):
            return True
    return False


class ExternalWhisperEngine(Engine):
    """Whisper local rodando num Python JÁ instalado e configurado pelo usuário (app empacotado não leva whisper/torch).
    Subprocesso por argv fixo, sem shell, ambiente mínimo (sem chaves), timeout, apaga nada além do próprio WAV do servidor."""
    id, label = "local_whisper", "Whisper local (Python configurado)"
    cancel_mode = "kill"

    def __init__(self, get_python):
        self.get_python = get_python

    def available(self):
        py = self.get_python()
        if not py:
            return False, ("o app instalado não traz o Whisper: informe o Python que já tem openai-whisper "
                           "(POST /api/obrain/voice/config {\"whisper_python\": \"C:\\...\\python.exe\"}) ou use um Órbita rodando do código-fonte")
        ok, v = validate_python_path(py)
        if not ok:
            return False, f"Python configurado inválido ({v})"
        if not python_has_whisper(v):
            return False, "o Python configurado não tem openai-whisper/torch instalados"
        if not os.path.exists(LocalWhisperEngine._model_file(LocalWhisperEngine.MODEL)):
            return False, f"modelo '{LocalWhisperEngine.MODEL}' não baixado (o Órbita não baixa modelos sozinho)"
        return True, ""

    def run(self, samples, wav_path, language):
        ok, v = validate_python_path(self.get_python())
        if not ok:
            raise VoiceError("engine_unavailable", "Python do Whisper não configurado.", 503)
        pr = _local_params(self.opts, language)        # mesmos parâmetros mostrados ao usuário
        lang = pr["language"] if re.fullmatch(r"[a-z]{2,3}", pr["language"] or "") else ""
        root = os.path.dirname(LocalWhisperEngine._model_file(LocalWhisperEngine.MODEL))
        keep = ("SystemRoot", "SYSTEMROOT", "PATH", "TEMP", "TMP", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "XDG_CACHE_HOME", "LANG")
        env = {k: os.environ[k] for k in keep if k in os.environ}
        env["ORBITA_WHISPER_PROMPT_IN"] = pr["initial_prompt"]
        env["PYTHONIOENCODING"] = "utf-8"
        tok = _CANCEL.get()
        try:
            proc = subprocess.Popen([v, "-E", "-c", _WORKER_CODE, LocalWhisperEngine.MODEL, lang, wav_path, root,
                                     str(pr["temperature"]) if isinstance(pr["temperature"], float) else ""],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, stdin=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError:
            raise VoiceError("engine_unavailable", "Não consegui executar o Python do Whisper.", 503)
        if tok is not None:
            tok.attach(proc)                       # cancelar encerra este processo (e só este)
        try:
            out, _err = proc.communicate(timeout=TIMEOUT_S - 5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise VoiceError("timeout", "A transcrição demorou demais e foi interrompida.", 504)
        if tok is not None and tok.event.is_set():
            raise VoiceError("cancelled", "Transcrição cancelada.", 499)
        try:
            j = json.loads(out.decode("utf-8", "replace").strip().splitlines()[-1])
        except Exception:
            raise VoiceError("engine_failed", "Falha ao transcrever o áudio.", 502)
        if j.get("err") == "import":
            raise VoiceError("engine_unavailable", "O Python configurado não conseguiu importar openai-whisper.", 503)
        if j.get("err") == "model_missing":
            raise VoiceError("engine_unavailable", "Modelo do Whisper não baixado.", 503)
        return (j.get("text") or "").strip()


class OpenAIEngine(Engine):
    id, label = "openai", "OpenAI (serviço externo, pago)"
    external = True
    cancel_mode = "abandon"
    destination = "api.openai.com"

    def __init__(self, consent=lambda: False, opener=None, model=None):
        self.consent, self.opener = consent, opener
        self.model = model or os.environ.get("TRANSCRICAO_MODELO") or "whisper-1"

    def available(self):
        if not os.environ.get("OPENAI_API_KEY"):
            return False, "OPENAI_API_KEY ausente no ambiente"
        if not self.consent():
            return False, "sem consentimento: o áudio sairia do PC para a OpenAI (cobrança por minuto)"
        return True, ""

    def params(self, language):
        return {"model": self.model, "language": language or "pt", "response_format": "json"}

    def run(self, samples, wav_path, language):
        if os.path.getsize(wav_path) > OPENAI_LIMIT:
            raise VoiceError("too_big", "Áudio acima de 25 MB.", 413)
        import urllib.request
        b = "----orbita" + uuid.uuid4().hex
        with open(wav_path, "rb") as f:
            data = f.read()
        parts = []
        for k, v in (("model", self.model), ("language", language or "pt"), ("response_format", "json")):
            parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
                     + data + b"\r\n")
        parts.append(f"--{b}--\r\n".encode())
        req = urllib.request.Request(OPENAI_URL, data=b"".join(parts), method="POST", headers={
            "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": f"multipart/form-data; boundary={b}"})
        try:
            with (self.opener or urllib.request.urlopen)(req, timeout=TIMEOUT_S) as r:
                j = json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:     # sem detalhes (podem conter URL/headers)
            code = getattr(e, "code", 0)
            if code in (401, 403):
                raise VoiceError("engine_auth", "A chave de transcrição foi recusada.", 502)
            raise VoiceError("engine_failed", "O serviço de transcrição não respondeu.", 502)
        return (j.get("text") or "").strip() if isinstance(j, dict) else ""


class GroqEngine(Engine):
    """Whisper large-v3 hospedado na Groq. EXTERNO: só com consentimento explícito + GROQ_API_KEY no ambiente (.env).
    A chave nunca é devolvida, logada nem incluída em mensagens de erro."""
    id, label = "groq", "Groq Whisper (serviço externo)"
    external = True
    cancel_mode = "abandon"
    destination = "api.groq.com"

    def __init__(self, consent=lambda: False, opener=None):
        self.consent, self.opener = consent, opener

    @staticmethod
    def has_key():
        return bool(os.environ.get("GROQ_API_KEY", "").strip())

    def available(self):
        if not self.has_key():
            return False, "GROQ_API_KEY ausente no .env"
        if not self.consent():
            return False, "sem consentimento: o áudio sairia do PC para a Groq"
        return True, ""

    def params(self, language):
        o = self.opts or {}
        lang = "" if language == "auto" else (language if re.fullmatch(r"[a-z]{2,3}", language or "") else "pt")
        t = o.get("temperature")
        ctx = o.get("context")
        p = {"model": o.get("groq_model") if o.get("groq_model") in GROQ_MODELS else GROQ_MODEL, "language": lang or None,
             "temperature": 0.0 if t is None else min(1.0, max(0.0, float(t))), "response_format": "json"}
        ctx = (GROQ_CONTEXT if ctx is None else ctx)[:CONTEXT_MAX]
        if ctx:
            p["prompt"] = ctx
        return p

    def run(self, samples, wav_path, language):
        if os.path.getsize(wav_path) > GROQ_LIMIT:
            raise VoiceError("too_big", "Áudio acima de 25 MB.", 413)
        import urllib.error
        import urllib.request
        b = "----orbita" + uuid.uuid4().hex
        with open(wav_path, "rb") as f:
            data = f.read()
        parts = []
        for k, v in self.params(language).items():
            if v is None:
                continue
            v = "%g" % v if isinstance(v, float) else v
            parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode()
                     + data + b"\r\n")
        parts.append(f"--{b}--\r\n".encode())
        req = urllib.request.Request(GROQ_URL, data=b"".join(parts), method="POST", headers={
            "Authorization": "Bearer " + os.environ.get("GROQ_API_KEY", "").strip(),
            "Content-Type": f"multipart/form-data; boundary={b}", "User-Agent": "Orbita/voice"})
        try:
            with (self.opener or urllib.request.urlopen)(req, timeout=TIMEOUT_S - 10) as r:
                j = json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:     # mensagens fixas: nada do corpo/headers (podem citar a chave)
            if e.code in (401, 403):
                raise VoiceError("engine_auth", "Chave da Groq inválida ou sem permissão. Confira GROQ_API_KEY no .env.", 502)
            if e.code == 429:
                raise VoiceError("rate_limited", "Limite da Groq atingido. Aguarde um pouco e tente de novo.", 429)
            raise VoiceError("engine_failed", "A Groq não conseguiu transcrever (erro do serviço). Tente de novo.", 502)
        except (urllib.error.URLError, OSError, TimeoutError):
            raise VoiceError("offline", "Sem conexão com a internet (ou com a Groq). Verifique a rede e tente de novo.", 503)
        except Exception:
            raise VoiceError("engine_failed", "A Groq não respondeu como esperado.", 502)
        return (j.get("text") or "").strip() if isinstance(j, dict) else ""


# ── chave da Groq: .env privado em DATA_DIR (fora do Git e da pasta de instalação) ──────────────────
_KEY_RE = re.compile(r"[A-Za-z0-9_\-]{16,256}")
GROQ_MODELS_URL = "https://api.groq.com/openai/v1/models"


def _env_rewrite(env_path, name, value):
    """Grava/substitui/remove NAME no .env preservando as demais linhas. Escrita atômica; nunca loga o valor."""
    try:
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    lines = [ln for ln in lines if not re.match(rf"\s*(export\s+)?{re.escape(name)}\s*=", ln)]
    lines.append(f"{name}={value}")      # valor vazio = remoção: a linha vazia (carregada com override) impede que outro .env a reponha
    os.makedirs(os.path.dirname(env_path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".env-", dir=os.path.dirname(env_path))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, env_path)


def set_groq_key(env_path, key):
    """key=None/'' remove (grava GROQ_API_KEY= vazio no .env privado; credenciais em outros arquivos/ambiente não são editadas). Retorna só um bool."""
    key = (key or "").strip()
    if key and not _KEY_RE.fullmatch(key):
        raise VoiceError("bad_key", "Chave inválida: use só letras, números, '-' e '_' (cole a chave inteira da Groq).", 400)
    _env_rewrite(env_path, "GROQ_API_KEY", key)
    os.environ["GROQ_API_KEY"] = key       # remoção = vazio (has_key() fica falso); não toca em .env de outros projetos
    return bool(key)


def groq_check_connection(opener=None):
    """GET /models: autentica a chave sem enviar áudio e sem custo."""
    import urllib.error
    import urllib.request
    if not GroqEngine.has_key():
        raise VoiceError("no_key", "Nenhuma GROQ_API_KEY cadastrada.", 400)
    req = urllib.request.Request(GROQ_MODELS_URL, method="GET", headers={
        "Authorization": "Bearer " + os.environ.get("GROQ_API_KEY", "").strip(), "User-Agent": "Orbita/voice"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=15) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise VoiceError("engine_auth", "Chave da Groq inválida ou sem permissão.", 502)
        if e.code == 429:
            raise VoiceError("rate_limited", "Limite da Groq atingido. Aguarde um pouco e tente de novo.", 429)
        raise VoiceError("engine_failed", "A Groq respondeu com erro. Tente de novo.", 502)
    except (urllib.error.URLError, OSError, TimeoutError):
        raise VoiceError("offline", "Sem conexão com a internet (ou com a Groq).", 503)
    except Exception:
        raise VoiceError("engine_failed", "A Groq não respondeu como esperado.", 502)
    ids = [m.get("id") for m in (j.get("data") or []) if isinstance(m, dict)] if isinstance(j, dict) else []
    return {"model_available": GROQ_MODEL in ids}


def groq_test_transcription(opener=None):
    """Transcreve 1 s de silêncio gerado aqui (nenhum áudio do usuário). Pode gerar custo mínimo: o chamador exige confirmação."""
    import wave
    if not GroqEngine.has_key():
        raise VoiceError("no_key", "Nenhuma GROQ_API_KEY cadastrada.", 400)
    fd, path = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    try:
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(16000)
            w.writeframes(b"\x00\x00" * 16000)
        t0 = time.time()
        GroqEngine(consent=lambda: True, opener=opener).run(None, path, "pt")   # lança VoiceError com mensagem fixa
        return {"elapsed": round(time.time() - t0, 2)}
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


# ── serviço ───────────────────────────────────────────────────────────────────────────────────────
class VoiceService:
    def __init__(self, base_dir: str, engines=None, ffmpeg=None):
        self.cfg_path = os.path.join(base_dir, "voice.json")
        self.tmp = os.path.join(base_dir, "voice_tmp")
        self.ffmpeg = ffmpeg if ffmpeg is not None else shutil.which("ffmpeg")
        self._pool = ThreadPoolExecutor(max_workers=MAX_CONCURRENT + MAX_ABANDONED, thread_name_prefix="voice")
        self._busy = 0                      # motores ocupando o PC (cancelados externos/processos mortos já não contam)
        self._lock = threading.Lock()
        self._abandoned = 0                 # threads de serviço externo canceladas, só terminando em segundo plano
        self._jobs = {}                     # (conv, uid) -> Task
        self._done = {}                     # (conv, uid) -> (ts, resultado)
        self.last_test = None               # {"kind","ok","at","error"} do último teste da Groq (só memória)
        self.engines = engines if engines is not None else {
            "local_whisper": LocalWhisperEngine(), "groq": GroqEngine(consent=lambda: bool(self.config().get("groq_consent"))), "openai": OpenAIEngine(consent=lambda: bool(self.config().get("openai_consent")))}
        bind = getattr(self.engines.get("local_whisper"), "bind", None)
        if bind:
            bind(lambda: self.config().get("whisper_python", ""))
        self.purge()

    # limpeza em reinício: nada de áudio sobra
    def purge(self):
        shutil.rmtree(self.tmp, ignore_errors=True)
        os.makedirs(self.tmp, exist_ok=True)
        try:
            os.chmod(self.tmp, 0o700)
        except OSError:
            pass

    def config(self):
        try:
            with open(self.cfg_path, "r", encoding="utf-8") as f:
                c = json.load(f)
            c = c if isinstance(c, dict) else {}
        except (OSError, ValueError):
            c = {}
        return {"engine": c.get("engine") if c.get("engine") in ENGINES else "auto", "openai_consent": bool(c.get("openai_consent")),
                "groq_consent": bool(c.get("groq_consent")),
                "language": c["language"] if isinstance(c.get("language"), str) and re.fullmatch(r"[a-z]{2,3}|auto", c["language"]) else "pt",
                "temperature": float(c["temperature"]) if isinstance(c.get("temperature"), (int, float)) and not isinstance(c.get("temperature"), bool) and 0 <= c["temperature"] <= 1 else None,
                "context": c["context"][:CONTEXT_MAX] if isinstance(c.get("context"), str) else None,
                "groq_model": c["groq_model"] if c.get("groq_model") in GROQ_MODELS else GROQ_MODEL,
                "whisper_python": c["whisper_python"] if isinstance(c.get("whisper_python"), str) else ""}

    def set_config(self, engine=None, openai_consent=None, whisper_python=None, groq_consent=None, **tune):
        c = self.config()
        if engine is not None:
            if engine not in ENGINES:
                raise VoiceError("bad_engine", "Motor inválido.", 400)
            c["engine"] = engine
        if openai_consent is not None:
            c["openai_consent"] = bool(openai_consent)
        if groq_consent is not None:
            c["groq_consent"] = bool(groq_consent)
        if "language" in tune:
            if not (isinstance(tune["language"], str) and re.fullmatch(r"[a-z]{2,3}|auto", tune["language"])):
                raise VoiceError("bad_language", "Idioma inválido (use um código como pt, en ou auto).", 400)
            c["language"] = tune["language"]
        if "temperature" in tune:
            t = tune["temperature"]
            if t is None or t == "":
                c["temperature"] = None
            elif isinstance(t, bool) or not isinstance(t, (int, float)) or not 0 <= t <= 1:
                raise VoiceError("bad_temperature", "A temperatura deve ficar entre 0 e 1.", 400)
            else:
                c["temperature"] = float(t)
        if "context" in tune:
            x = tune["context"]
            if x is not None and not isinstance(x, str):
                raise VoiceError("bad_context", "Contexto inválido.", 400)
            c["context"] = None if x is None else x.strip()[:CONTEXT_MAX]
        if "groq_model" in tune:
            if tune["groq_model"] not in GROQ_MODELS:
                raise VoiceError("bad_model", "Modelo da Groq inválido.", 400)
            c["groq_model"] = tune["groq_model"]
        if whisper_python is not None:
            if whisper_python == "":
                c["whisper_python"] = ""
            else:
                ok, v = validate_python_path(whisper_python)
                if not ok:
                    raise VoiceError("bad_python", f"Python do Whisper inválido: {v}.", 400)
                c["whisper_python"] = v
        fd, p = tempfile.mkstemp(prefix=".voice-", dir=os.path.dirname(self.cfg_path))
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(c, f)
        os.replace(p, self.cfg_path)
        return c

    def record_test(self, kind, err=None):
        self.last_test = {"kind": kind, "ok": err is None, "at": int(time.time()), "error": (err.message if err else "")}

    def pick(self):
        """'auto' = Groq se há GROQ_API_KEY (pede consentimento na 1ª vez), senão Whisper local. O local também é escolha
        manual (engine=local_whisper). Nunca troca de motor sozinho depois de uma falha."""
        c = self.config()
        want = c["engine"]
        if want == "off":
            raise VoiceError("disabled", "O ditado está desligado nas configurações.", 503)
        if want == "auto":
            g = self.engines.get("groq")
            want = "groq" if g is not None and getattr(g, "has_key", lambda: False)() else "local_whisper"
        if want == "groq" and not c["groq_consent"] and self.engines.get("groq") and self.engines["groq"].has_key():
            raise VoiceError("consent_required", "O áudio será enviado à Groq (api.groq.com) para ser transcrito. Confirme para continuar.", 403)
        order = [want]
        for k in order:
            e = self.engines.get(k)
            if e and e.available()[0]:
                return e
        e = self.engines.get(order[0])
        why = e.available()[1] if e else "motor desconhecido"
        raise VoiceError("engine_unavailable", f"Nenhum motor de transcrição disponível ({why}).", 503)

    def status(self):
        c = self.config()
        out = []
        for e in self.engines.values():
            ok, why = e.available()
            out.append({"id": e.id, "label": e.label, "available": ok, "reason": why, "external": e.external, "destination": e.destination})
        needs_consent = False
        try:
            cur = self.pick().id
        except VoiceError as ex:
            cur = ""
            needs_consent = ex.code == "consent_required"      # motor = Groq, só falta o aceite: mostra o que será usado
        g = self.engines.get("groq")
        key = bool(g is not None and getattr(g, "has_key", lambda: False)())
        state = "error" if (self.last_test and not self.last_test["ok"]) else ("available" if key and c["groq_consent"] else ("configured" if key else "not_configured"))
        eff = None
        eff_id = cur or ("groq" if needs_consent else "")
        if eff_id:
            e = next(x for x in self.engines.values() if x.id == eff_id)
            e.opts = c
            eff = {"engine": eff_id, "label": e.label, "external": e.external, "destination": e.destination,
                   "params": e.params(c["language"]), "needs_consent": needs_consent}
        return {"effective": eff, "options": {"groq_models": list(GROQ_MODELS), "context_max": CONTEXT_MAX, "groq_context": GROQ_CONTEXT,
                                              "local_context": getattr(LocalWhisperEngine, "PROMPT", ""), "local_model": getattr(LocalWhisperEngine, "MODEL", "")},
                "groq": {"key_configured": key, "state": state, "last_test": self.last_test, "model": GROQ_MODEL},
                "config": c, "engines": out, "current": cur, "ffmpeg": bool(self.ffmpeg),
                "limits": {"max_bytes": MAX_BYTES, "max_seconds": MAX_SECONDS, "concurrent": MAX_CONCURRENT, "timeout_s": TIMEOUT_S},
                "formats": {"wav": True, "other": bool(self.ffmpeg)}}

    # ── transcrição ─────────────────────────────────────────────────────────────────────────────
    async def transcribe(self, conv_id, uid, stream, content_length, is_disconnected, language="pt", normalize=True):
        key = (conv_id, uid or uuid.uuid4().hex)
        now = time.time()
        self._done = {k: v for k, v in self._done.items() if now - v[0] < RESULT_TTL_S}
        if key in self._done:
            return dict(self._done[key][1], repeated=True)
        job = self._jobs.get(key)
        if job is None:
            job = asyncio.ensure_future(self._run(key, stream, content_length, language, normalize))
            self._jobs[key] = job
            job.add_done_callback(lambda _t, k=key: self._jobs.pop(k, None))
        # cliente desconectou -> cancela (só o dono do job decide; duplicatas apenas aguardam)
        watcher = asyncio.ensure_future(self._watch(job, is_disconnected))
        try:
            return dict(await asyncio.shield(job))
        finally:
            watcher.cancel()

    async def _watch(self, job, is_disconnected):
        while not job.done():
            await asyncio.sleep(0.5)
            try:
                if await is_disconnected():
                    job.cancel()
                    return
            except Exception:
                return

    def cancel(self, conv_id, uid):
        job = self._jobs.get((conv_id, uid))
        if job and not job.done():
            job.cancel()
            return {"cancelled": True}
        return {"cancelled": False}

    async def _run(self, key, stream, content_length, language, normalize):
        if content_length is not None and content_length > MAX_BYTES:
            raise VoiceError("too_big", f"Áudio acima de {MAX_BYTES // (1024 * 1024)} MB.", 413)
        engine = self.pick()
        cfg = self.config()
        language = language or cfg["language"]
        if self._busy >= MAX_CONCURRENT:
            raise VoiceError("busy", "Já há uma transcrição em andamento. Aguarde e tente de novo.", 429)
        src = os.path.join(self.tmp, uuid.uuid4().hex + ".bin")
        wav = None
        try:
            n = 0
            with open(src, "wb") as f:
                async for chunk in stream:
                    n += len(chunk)
                    if n > MAX_BYTES:
                        raise VoiceError("too_big", f"Áudio acima de {MAX_BYTES // (1024 * 1024)} MB.", 413)
                    f.write(chunk)
            if n < 64:
                raise VoiceError("bad_audio", "Áudio vazio.", 415)
            with open(src, "rb") as f:
                kind = sniff(f.read(16))
            if not kind:
                raise VoiceError("bad_audio", "Formato de áudio não reconhecido.", 415)
            wav = src
            if kind != "wav":
                if not self.ffmpeg:
                    raise VoiceError("format_unsupported", f"Formato {kind} exige conversão no navegador (ffmpeg não está instalado no PC).", 415)
                wav = src + ".wav"
                await asyncio.to_thread(self._convert, src, wav)
            samples, dur = await asyncio.to_thread(read_wav_pcm, wav)
            if dur < 0.3:
                raise VoiceError("bad_audio", "Áudio curto demais.", 415)
            t0 = time.time()
            engine.opts = cfg
            text = await self._engine_call(engine, samples, wav, language)
            if not text.strip():
                raise VoiceError("empty", "Não entendi nada no áudio. Pode repetir?", 422)
            res = {"ok": True, "params": dict(engine.params(language)),
                   "input": {"format": kind, "bytes": n, "wav_bytes": os.path.getsize(wav)},
                   "label": engine.label, "destination": engine.destination, "original": text.strip(), "text": adjust(text) if normalize else text.strip(),
                   "adjusted": bool(normalize), "engine": engine.id, "external": engine.external,
                   "duration": round(dur, 1), "elapsed": round(time.time() - t0, 2)}
            self._done[key] = (time.time(), res)
            return res
        finally:
            for p in {src, wav}:
                if p:
                    try:
                        os.remove(p)
                    except OSError:
                        pass

    async def _engine_call(self, engine, samples, wav, language):
        loop = asyncio.get_running_loop()
        if self._busy >= MAX_CONCURRENT or self._abandoned >= MAX_ABANDONED:
            raise VoiceError("busy", "Já há uma transcrição em andamento. Aguarde e tente de novo.", 429)
        tok = CancelToken()
        state = {"slot": True, "gone": False}       # slot: ainda conta em _busy; gone: cancelada/abandonada
        lock = self._lock
        with lock:
            self._busy += 1

        def give_back():                            # devolve a vaga uma única vez
            with lock:
                if state["slot"]:
                    state["slot"] = False
                    self._busy = max(0, self._busy - 1)

        def work():                                 # roda na thread do motor; ao terminar, nada fica contado
            try:
                return engine.run(samples, wav, language)
            finally:
                with lock:
                    if state["gone"] and engine.cancel_mode == "abandon":
                        self._abandoned = max(0, self._abandoned - 1)
                give_back()

        ctx = contextvars.copy_context()
        ctx.run(_CANCEL.set, tok)
        fut = loop.run_in_executor(self._pool, ctx.run, work)
        fut.add_done_callback(lambda f: f.cancelled() or f.exception())   # resultado descartado nunca vaza nem gera aviso

        def drop():
            """Cancelamento/timeout: libera a vaga só quando isso é seguro para os recursos do PC."""
            tok.cancel()
            with lock:
                state["gone"] = True
                if engine.cancel_mode == "abandon" and state["slot"]:
                    self._abandoned += 1            # serviço externo: só espera rede; o resultado é descartado
            if engine.cancel_mode == "abandon":
                give_back()
            elif engine.cancel_mode == "kill":
                give_back()                         # processo encerrado: CPU/RAM já liberados
            # thread não interrompível (Whisper em processo): a vaga volta quando ela terminar

        try:
            return await asyncio.wait_for(asyncio.shield(fut), TIMEOUT_S)
        except asyncio.TimeoutError:
            drop()
            raise VoiceError("timeout", "A transcrição demorou demais e foi interrompida.", 504)
        except VoiceError as e:
            if e.code == "cancelled":
                drop()
            raise
        except asyncio.CancelledError:
            drop()
            raise
        except Exception:
            raise VoiceError("engine_failed", "Falha ao transcrever o áudio.", 502)

    def _convert(self, src, dst):
        try:
            subprocess.run([self.ffmpeg, "-nostdin", "-v", "error", "-y", "-i", src, "-t", str(MAX_SECONDS + 1), "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", "-f", "wav", dst], check=True, timeout=60, capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except Exception:
            raise VoiceError("bad_audio", "Não consegui converter o áudio.", 415)


_SERVICES = {}


def get_service(base_dir: str) -> "VoiceService":
    """Uma instância por pasta de dados, compartilhada por Brain e abas normais (mesmo limite de concorrência e mesma limpeza)."""
    base_dir = os.path.abspath(base_dir)
    if base_dir not in _SERVICES:
        _SERVICES.clear()
        os.makedirs(base_dir, exist_ok=True)
        _SERVICES[base_dir] = VoiceService(base_dir)
    return _SERVICES[base_dir]
