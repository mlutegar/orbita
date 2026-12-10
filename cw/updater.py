# -*- coding: utf-8 -*-
"""Atualizacao automatica do Orbita instalado (Windows/Mac).

Fluxo: le o `latest.json` (+ `latest.json.sig`) do Release PUBLICO do GitHub, valida
a assinatura ed25519 com a chave publica embutida aqui, confere versao > atual, baixa
o instalador da plataforma/arquitetura certa, confere tamanho e SHA256 contra o
manifesto e so entao entrega a um script auxiliar que fecha o app, instala e reabre.
Qualquer falha: nada e' instalado, o app atual segue funcionando e o motivo aparece.

Nada aqui toca nos dados do usuario (DATA_DIR): so grava `orbita_update.json` e a
pasta `updates/`. Modo fonte e servidor (docker/kvm8) nao tem atualizador
(`supported=False`): mostram a versao e "atualize pelo git".

Tudo que nao depende de rede/GUI e' funcao pura e tem teste (test_updater.py).
"""
import base64
import hashlib
import json
import logging
import os
import platform as _platform
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

from cw.version import __version__

log = logging.getLogger("orbita.updater")

REPO = "mlutegar/orbita"
API_RELEASES = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
API_TAGS = f"https://api.github.com/repos/{REPO}/git/matching-refs/tags/v"
API_TAG_RELEASE = f"https://api.github.com/repos/{REPO}/releases/tags/"
MANIFEST_NAME = "latest.json"
SIG_NAME = "latest.json.sig"

# Chave PUBLICA ed25519 (32 bytes, hex). A privada vive so no secret
# UPDATE_SIGNING_KEY do GitHub e no gerenciador de senhas do dono.
UPDATE_PUBLIC_KEY_HEX = "ca70cd4b83e231c7582e487e4ed26dfc43007cbb718bf33cead38b7c741e67c8"

CHANNEL_STABLE = "stable"
CHANNEL_RC = "rc"
CHANNELS = (CHANNEL_STABLE, CHANNEL_RC)

MANIFEST_MAX_BYTES = 256 * 1024
CHECK_INTERVAL = 24 * 3600          # "no maximo 1 vez por dia"
SETTINGS_FILE = "orbita_update.json"
UPDATES_DIR = "updates"
READY_NAME = "helper.ready"
ABORT_NAME = "helper.abort"
LOG_NAME = "updater.log"
HELPER_OUT_NAME = "helper_output.log"      # stdout/stderr do auxiliar (P48)
PENDING_NAME = "orbita_update_pending.json"  # gravado antes de fechar; sem resultado = auxiliar morreu
GIT_HINT = "Atualize pelo git (git pull) e reinicie o Órbita."

_URL_RE = re.compile(
    r"^https://github\.com/" + re.escape(REPO) + r"/releases/download/[^/?#]+/[^/?#]+$")
_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_VER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?(?:-teste)?$")

# Canal de TESTE local (P48): so em builds "-teste" e so com as duas variaveis abaixo. Le o
# manifesto/instalador de um servidor local (ex.: http://127.0.0.1:8799) assinado com uma chave
# de teste. Um Orbita normal (sem "-teste" na versao) ignora tudo isso e so fala com o GitHub.
TEST_BASE_ENV = "ORBITA_UPDATE_TEST_BASE"
TEST_KEY_ENV = "ORBITA_UPDATE_TEST_PUBKEY"


def test_channel(current: str, env=None):
    """(base_url, public_key_hex) do canal de teste, ou None."""
    env = os.environ if env is None else env
    base, key = str(env.get(TEST_BASE_ENV) or "").rstrip("/"), str(env.get(TEST_KEY_ENV) or "").strip()
    if ("-teste" in str(current)
            and re.fullmatch(r"http://(127\.0\.0\.1|localhost):\d+", base)
            and re.fullmatch(r"[0-9a-fA-F]{64}", key)):
        return base, key
    return None


class UpdateError(Exception):
    """Falha de atualizacao com motivo legivel para o usuario."""


# ── versoes ──────────────────────────────────────────────────────────────────

def parse_version(text) -> tuple:
    """'0.2.0-rc3' -> (0, 2, 0, 0, 3); '0.2.0' -> (0, 2, 0, 1, 0). rc < final."""
    m = _VER_RE.match(str(text or "").strip())
    if not m:
        raise UpdateError(f"versão inválida: {str(text)[:40]!r}")
    major, minor, patch, rc = m.groups()
    return (int(major), int(minor), int(patch),
            0 if rc is not None else 1, int(rc) if rc is not None else 0)


def is_rc(text) -> bool:
    return parse_version(text)[3] == 0


def is_newer(candidate, current) -> bool:
    return parse_version(candidate) > parse_version(current)


def channel_of(version) -> str:
    return CHANNEL_RC if is_rc(version) else CHANNEL_STABLE


# ── assinatura e manifesto ──────────────────────────────────────────────────

def verify_signature(data: bytes, signature_b64, public_key_hex: str = UPDATE_PUBLIC_KEY_HEX) -> None:
    """Levanta UpdateError se a assinatura (base64 de 64 bytes) nao bate."""
    if not signature_b64:
        raise UpdateError("manifesto sem assinatura (latest.json.sig ausente)")
    try:
        sig = base64.b64decode(
            signature_b64 if isinstance(signature_b64, bytes) else str(signature_b64).encode(),
            validate=True)
    except Exception:
        raise UpdateError("assinatura do manifesto ilegível")
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key_hex))
        key.verify(sig, data)
    except InvalidSignature:
        raise UpdateError("assinatura do manifesto inválida")
    except ImportError:
        raise UpdateError("biblioteca de assinatura indisponível")
    except Exception:
        raise UpdateError("não foi possível validar a assinatura")


def load_manifest(data: bytes, signature_b64, public_key_hex: str = UPDATE_PUBLIC_KEY_HEX) -> dict:
    """Valida a assinatura e a forma do manifesto; devolve o dict."""
    verify_signature(data, signature_b64, public_key_hex)
    try:
        m = json.loads(data.decode("utf-8"))
    except Exception:
        raise UpdateError("manifesto ilegível")
    if not isinstance(m, dict) or not isinstance(m.get("files"), list):
        raise UpdateError("manifesto malformado")
    parse_version(m.get("version"))
    if m.get("channel") not in CHANNELS:
        raise UpdateError("manifesto com canal desconhecido")
    return m


def normalize_platform(plat: str = None) -> str:
    plat = plat or sys.platform
    return {"win32": "windows", "darwin": "macos"}.get(plat, plat)


def normalize_arch(machine: str = None) -> str:
    machine = (machine or _platform.machine() or "").lower()
    if machine in ("amd64", "x86_64", "x64"):
        return "x86_64"
    if machine in ("arm64", "aarch64"):
        return "arm64"
    return machine


def select_file(manifest: dict, plat: str, arch: str, test_base: str = "") -> dict:
    """Arquivo do manifesto para esta plataforma/arquitetura (valida os campos)."""
    for f in manifest.get("files", []):
        if not isinstance(f, dict):
            continue
        if f.get("platform") == plat and f.get("arch") == arch:
            url, name = f.get("url"), f.get("name")
            ok_url = isinstance(url, str) and (url.startswith(test_base + "/") if test_base else bool(_URL_RE.match(url)))
            if not ok_url:
                raise UpdateError("endereço do instalador fora do repositório oficial")
            if not (isinstance(name, str) and _NAME_RE.match(name)):
                raise UpdateError("nome de arquivo inválido no manifesto")
            sha = str(f.get("sha256") or "").lower()
            if not re.fullmatch(r"[0-9a-f]{64}", sha):
                raise UpdateError("SHA256 ausente ou inválido no manifesto")
            size = f.get("size")
            if not (isinstance(size, int) and not isinstance(size, bool) and size > 0):
                raise UpdateError("tamanho ausente ou inválido no manifesto")
            return {"url": url, "name": name, "sha256": sha, "size": size}
    raise UpdateError(f"não há instalador para {plat}/{arch} nesta versão")


def evaluate(manifest: dict, current: str, channel: str) -> bool:
    """True se ha atualizacao aceitavel. Levanta UpdateError se o canal nao permite."""
    if channel not in CHANNELS:
        channel = CHANNEL_STABLE
    if channel == CHANNEL_STABLE and (manifest["channel"] != CHANNEL_STABLE
                                      or is_rc(manifest["version"])):
        return False                     # canal Estavel ignora rc
    if manifest["channel"] != channel_of(manifest["version"]):
        raise UpdateError("canal do manifesto não confere com a versão")
    return is_newer(manifest["version"], current)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_download(path: str, size: int, sha256: str) -> None:
    got = os.path.getsize(path)
    if got != size:
        raise UpdateError(f"tamanho do instalador não confere ({got} ≠ {size} bytes)")
    if sha256_file(path) != sha256.lower():
        raise UpdateError("SHA256 do instalador não confere com o manifesto")


# ── rede (injetavel nos testes) ──────────────────────────────────────────────

class Http:
    UA = "Orbita-Updater"

    def _open(self, url, timeout=20):
        req = urllib.request.Request(url, headers={"User-Agent": self.UA,
                                                   "Accept": "application/octet-stream, application/json"})
        try:
            r = urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            log.info("updater: GET %s -> HTTP %s", url, e.code)
            raise
        log.info("updater: GET %s -> HTTP %s", url, getattr(r, "status", "?"))
        return r

    def get(self, url: str, limit: int = MANIFEST_MAX_BYTES) -> bytes:
        with self._open(url) as r:
            data = r.read(limit + 1)
        if len(data) > limit:
            raise UpdateError("resposta grande demais")
        return data

    def download(self, url: str, dest: str, expected_size: int, progress=None) -> None:
        got = 0
        with self._open(url, timeout=30) as r, open(dest, "wb") as out:
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                got += len(chunk)
                if got > expected_size:
                    raise UpdateError("o arquivo baixado é maior que o informado no manifesto")
                out.write(chunk)
                if progress:
                    progress(got, expected_size)


def _accepts(key: tuple, prerelease, channel: str) -> bool:
    """O canal Estavel ignora rc; o canal rc aceita tudo."""
    return not (channel == CHANNEL_STABLE and (key[3] == 0 or prerelease))


def _manifest_urls(rel: dict):
    assets = {a.get("name"): a.get("browser_download_url")
              for a in rel.get("assets") or [] if isinstance(a, dict)}
    if assets.get(MANIFEST_NAME) and assets.get(SIG_NAME):
        return assets[MANIFEST_NAME], assets[SIG_NAME]
    return None


def pick_release(releases: list, channel: str):
    """Release mais novo aceitavel para o canal, entre os do GitHub API.
    Devolve (versao, url_manifest, url_sig) ou None."""
    cands = []
    for rel in releases if isinstance(releases, list) else []:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        try:
            ver = str(rel.get("tag_name") or "").lstrip("v")
            key = parse_version(ver)
        except UpdateError:
            continue
        if not _accepts(key, rel.get("prerelease"), channel):
            continue
        urls = _manifest_urls(rel)
        if urls:
            cands.append((key, ver) + urls)
    if not cands:
        return None
    cands.sort(key=lambda c: c[0], reverse=True)
    _k, ver, murl, surl = cands[0]
    return ver, murl, surl


def newest_tag(refs, channel: str):
    """Tag de versao mais nova aceitavel para o canal, na lista de refs do GitHub
    (git/matching-refs). Devolve (chave, 'x.y.z[-rcN]') ou None."""
    best = None
    for r in refs if isinstance(refs, list) else []:
        name = str(r.get("ref") or "")[len("refs/tags/"):] if isinstance(r, dict) else ""
        try:
            key = parse_version(name)
        except UpdateError:
            continue
        if name.startswith("v") and _accepts(key, False, channel) and (best is None or key > best[0]):
            best = (key, name.lstrip("v"))
    return best


# ── scripts auxiliares (fecham o app, instalam, reabrem) ─────────────────────

WIN_SCRIPT = r"""param([int]$OldPid, [string]$Installer, [string]$Exe, [string]$Result, [string]$Version,
      [string]$Log, [string]$Ready, [string]$Abort, [string]$InstLog)
$ErrorActionPreference = 'Continue'
$utf8 = New-Object System.Text.UTF8Encoding($false)
function Write-Log([string]$m) {
  try {
    $line = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss,fff') + ' INFO helper: ' + $m + "`r`n"
    $fs = New-Object System.IO.FileStream($Log, [System.IO.FileMode]::Append, [System.IO.FileAccess]::Write, [System.IO.FileShare]::ReadWrite)
    $b = $utf8.GetBytes($line); $fs.Write($b, 0, $b.Length); $fs.Close()
  } catch {}
}
function Write-Result([bool]$ok, [int]$code, [string]$err) {
  $ts = [int][double]::Parse((Get-Date -UFormat %s))
  $o = @{ version = $Version; ok = $ok; exit_code = $code; error = $err; ts = $ts }
  try { [System.IO.File]::WriteAllText($Result, ($o | ConvertTo-Json -Compress), $utf8) } catch { Write-Log ('nao gravou o resultado: ' + $_) }
}
function Open-App {
  try { Start-Process -FilePath $Exe -WorkingDirectory (Split-Path -Parent $Exe); Write-Log 'Orbita reaberto' }
  catch { Write-Log ('nao conseguiu reabrir: ' + $_) }
}
Write-Log ('auxiliar iniciado; esperando o PID ' + $OldPid + ' sair')
try { [System.IO.File]::WriteAllText($Ready, 'ok', $utf8) } catch {}
try {
  if (Get-Process -Id $OldPid -ErrorAction SilentlyContinue) { Wait-Process -Id $OldPid -Timeout 40 -ErrorAction SilentlyContinue }
  if (Get-Process -Id $OldPid -ErrorAction SilentlyContinue) {
    Write-Log 'o Orbita nao fechou em 40s; encerrando o processo'
    Stop-Process -Id $OldPid -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
  }
  $dir = Split-Path -Parent $Exe
  Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith($dir, [System.StringComparison]::OrdinalIgnoreCase) } | ForEach-Object {
    Write-Log ('encerrando resto do app: ' + $_.Id + ' ' + $_.ProcessName); Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
} catch { Write-Log ('erro ao esperar o app fechar: ' + $_) }
if (Test-Path -LiteralPath $Abort) {
  Write-Log 'cancelado pelo app (abort); nada foi instalado'
  Write-Result $false -4 'atualizacao cancelada: o Orbita nao fechou a tempo'
  Open-App
  exit 0
}
$code = -1; $err = ''
try {
  Write-Log ('rodando o instalador ' + $Installer)
  $p = Start-Process -FilePath $Installer -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/NORESTARTAPPLICATIONS',('/LOG="' + $InstLog + '"') -PassThru
  $null = $p.Handle
  if ($p.WaitForExit(240000)) { $code = $p.ExitCode } else {
    $code = -3; $err = 'o instalador passou de 240s e foi encerrado'
    try { Stop-Process -Id $p.Id -Force } catch {}
  }
} catch { $code = -2; $err = 'nao foi possivel iniciar o instalador: ' + $_ }
Write-Log ('instalador terminou com codigo ' + $code)
if ($code -eq 0) {
  Write-Result $true 0 ''
  Remove-Item -LiteralPath $Installer -ErrorAction SilentlyContinue
} else {
  if (-not $err) { $err = 'o instalador terminou com o codigo ' + $code }
  Write-Result $false $code $err
  Write-Log ('FALHA: ' + $err + '; reabrindo a versao anterior')
}
Open-App
"""

MAC_SCRIPT = r"""#!/bin/bash
OLD_PID="$1"; DMG="$2"; APP="$3"; RESULT="$4"; VERSION="$5"; LOG="$6"; READY="$7"; ABORT="$8"
log() { printf '%s INFO helper: %s\n' "$(date '+%Y-%m-%d %H:%M:%S,000')" "$1" >> "$LOG"; }
log "auxiliar iniciado; esperando o PID $OLD_PID sair"
echo ok > "$READY"
for i in $(seq 1 60); do kill -0 "$OLD_PID" 2>/dev/null || break; sleep 1; done
if [ -e "$ABORT" ]; then
  log "cancelado pelo app (abort); nada foi instalado"
  printf '{"version":"%s","ok":false,"error":"atualizacao cancelada: o Orbita nao fechou a tempo","ts":%s}\n' "$VERSION" "$(date +%s)" > "$RESULT"
  open "$APP"; exit 0
fi
MNT="$(mktemp -d /tmp/orbita-upd.XXXXXX)"
ok=false
if hdiutil attach "$DMG" -nobrowse -readonly -noverify -mountpoint "$MNT" >/dev/null 2>&1; then
  SRC="$MNT/Orbita.app"
  if [ -d "$SRC" ]; then
    NEW="$APP.new.$$"; OLD="$APP.old.$$"
    if ditto "$SRC" "$NEW" && mv "$APP" "$OLD"; then
      if mv "$NEW" "$APP"; then ok=true; rm -rf "$OLD"; else mv "$OLD" "$APP"; fi
    fi
    [ -d "$NEW" ] && rm -rf "$NEW"
  fi
  hdiutil detach "$MNT" -quiet || hdiutil detach "$MNT" -force -quiet
fi
rmdir "$MNT" 2>/dev/null
log "troca do app: ok=$ok"
if [ "$ok" = true ]; then ERR=""; else ERR="nao foi possivel trocar o Orbita.app"; fi
printf '{"version":"%s","ok":%s,"error":"%s","ts":%s}\n' "$VERSION" "$ok" "$ERR" "$(date +%s)" > "$RESULT"
rm -f "$DMG"
open "$APP"
"""


def clean_env(env: dict = None) -> dict:
    """Ambiente sem as variaveis internas do PyInstaller: o app novo (outra versao,
    mesma pasta) nao pode herdar o estado do bootloader do antigo."""
    env = dict(os.environ if env is None else env)
    for k in list(env):
        if k.startswith("_PYI") or k == "_MEIPASS2":
            env.pop(k)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def mac_app_bundle(executable: str):
    """.../Orbita.app a partir de .../Orbita.app/Contents/MacOS/Orbita; None se nao for."""
    import posixpath
    p = posixpath.normpath(executable)
    while True:
        if p.endswith(".app"):
            return p
        parent = posixpath.dirname(p)
        if parent == p:
            return None
        p = parent


def build_helper_command(plat: str, workdir: str, installer: str, executable: str,
                         pid: int, result_path: str, version: str, log_path: str = "",
                         ready_path: str = "", abort_path: str = "", installer_log: str = "") -> tuple:
    """(argv, caminho_do_script, texto_do_script) do auxiliar da plataforma."""
    log_path = log_path or os.path.join(os.path.dirname(workdir), LOG_NAME)
    ready_path = ready_path or os.path.join(workdir, READY_NAME)
    abort_path = abort_path or os.path.join(workdir, ABORT_NAME)
    installer_log = installer_log or os.path.join(workdir, "installer.log")
    if plat == "windows":
        script = os.path.join(workdir, "apply_update.ps1")
        argv = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                "-File", script, "-OldPid", str(pid), "-Installer", installer,
                "-Exe", executable, "-Result", result_path, "-Version", version,
                "-Log", log_path, "-Ready", ready_path, "-Abort", abort_path, "-InstLog", installer_log]
        return argv, script, WIN_SCRIPT
    if plat == "macos":
        app = mac_app_bundle(executable)
        if not app:
            raise UpdateError("não foi possível localizar o Orbita.app instalado")
        script = os.path.join(workdir, "apply_update.sh")
        argv = ["/bin/bash", script, str(pid), installer, app, result_path, version,
                log_path, ready_path, abort_path]
        return argv, script, MAC_SCRIPT
    raise UpdateError("atualização automática indisponível nesta plataforma")


CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def helper_creationflags() -> int:
    """Flags do Popen do auxiliar no Windows.

    NAO usar DETACHED_PROCESS: com ele o powershell.exe sai com codigo 0 sem executar o
    -File (causa do "travado em 97%" da rc2: o app fechava e nada instalava). NEW_PROCESS_GROUP
    + NO_WINDOW basta para sobreviver ao fim do app e nao abrir janela."""
    return 0x00000200 | 0x08000000      # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW


# ── gerenciador ──────────────────────────────────────────────────────────────

def updater_supported(frozen: bool, plat: str, server: bool) -> bool:
    return bool(frozen) and not server and plat in ("windows", "macos")


# Etapas visiveis da instalacao: estado -> texto para a interface. Cada uma tem timeout.
STAGE_LABELS = {
    "downloading": "Baixando",
    "verifying": "Verificando",
    "preparing": "Preparando instalação",
    "closing": "Fechando o Órbita",
}
STAGE_TIMEOUTS = {"downloading": 900.0, "verifying": 120.0, "preparing": 20.0, "closing": 25.0}
BUSY_STATES = ("checking",) + tuple(STAGE_LABELS)
LOG_MAX_BYTES = 1024 * 1024


def attach_file_log(data_dir: str) -> None:
    """Liga o %APPDATA%\\Orbita\\updater.log ao logger do atualizador (idempotente).
    O auxiliar (PowerShell/bash) acrescenta linhas no mesmo arquivo."""
    path = os.path.join(data_dir, LOG_NAME)
    for h in log.handlers:
        if getattr(h, "_orbita_updater_log", None) == path:
            return
    try:
        os.makedirs(data_dir, exist_ok=True)
        if os.path.getsize(path) > LOG_MAX_BYTES:
            os.replace(path, path + ".1")
    except OSError:
        pass
    try:
        h = logging.FileHandler(path, encoding="utf-8", delay=True)
        h._orbita_updater_log = path
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        log.addHandler(h)
        log.setLevel(logging.INFO)
    except OSError:
        pass


# Titulo da falha por etapa: "<titulo>: <motivo>" e' o que a tela mostra.
STAGE_FAIL = {
    "downloading": "Falha ao baixar",
    "verifying": "Falha ao verificar o arquivo",
    "preparing": "Falha ao preparar a instalação",
    "closing": "Falha ao fechar o Órbita",
    "installing": "Falha ao instalar",
}

# Codigos de saida do instalador (Inno Setup) e do nosso auxiliar -> motivo em portugues.
INSTALLER_EXIT = {
    1: "o instalador não conseguiu iniciar",
    2: "a instalação foi cancelada",
    3: "erro fatal ao preparar a instalação",
    4: "erro fatal durante a instalação (arquivos em uso ou sem permissão de gravação)",
    5: "a instalação foi interrompida",
    6: "o instalador foi encerrado por outro programa",
    7: "o Windows ou um antivírus impediu a preparação da instalação",
    8: "o Windows ou um antivírus impediu a preparação da instalação",
    -2: "Instalador recusado pelo Windows (bloqueado por antivírus/SmartScreen ou sem permissão)",
    -3: "o instalador demorou mais de 240s e foi interrompido",
    -4: "o Órbita não fechou a tempo e a instalação foi cancelada",
}


def describe_install_failure(code, err: str = "") -> str:
    """Motivo (portugues) de uma instalacao que o auxiliar relatou como falha."""
    try:
        code = int(code)
    except (TypeError, ValueError):
        code = None
    if code in INSTALLER_EXIT:
        return INSTALLER_EXIT[code] + (f" (código {code})" if code > 0 else "")
    if code is not None and code not in (0, -1):
        return f"o instalador terminou com o código {code}"
    return (err or "o instalador não terminou").strip()


def friendly_error(e: Exception, stage_label: str = "") -> str:
    """Motivo legivel para o usuario (a excecao completa vai para o updater.log)."""
    if isinstance(e, UpdateError):
        return str(e)
    if isinstance(e, urllib.error.HTTPError):
        return f"o GitHub respondeu {e.code} ao baixar"
    if isinstance(e, TimeoutError) or "timed out" in str(e):
        return "tempo esgotado"
    if isinstance(e, urllib.error.URLError):
        return "sem conexão com o GitHub"
    if isinstance(e, PermissionError):
        return "sem permissão para gravar o arquivo temporário (antivírus ou pasta protegida?)"
    if isinstance(e, OSError):
        return f"não foi possível gravar/ler o arquivo temporário ({e.strerror or type(e).__name__})"
    return f"falha inesperada na etapa “{stage_label or 'atualização'}” ({type(e).__name__})"


class Updater:
    def __init__(self, data_dir: str, current: str = __version__, supported: bool = False,
                 plat: str = None, arch: str = None, http=None,
                 public_key_hex: str = UPDATE_PUBLIC_KEY_HEX, executable: str = None):
        attach_file_log(data_dir)
        self.timeouts = dict(STAGE_TIMEOUTS)    # por etapa; os testes encurtam
        self._cancel = threading.Event()
        self.check_result = None         # {kind: latest|available|error, message, version, ts}
        self.data_dir = data_dir
        self.current = current
        self.supported = supported
        self.plat = plat or normalize_platform()
        self.arch = arch or normalize_arch()
        self.http = http or Http()
        self.public_key_hex = public_key_hex
        self.test_base = ""
        tc = test_channel(current)
        if tc:
            self.test_base, self.public_key_hex = tc
            log.warning("updater: CANAL DE TESTE local ativo (%s) - build %s", self.test_base, current)
        self.executable = executable or sys.executable
        self.notifier = None             # callable(titulo, texto): aviso da bandeja
        self._lock = threading.RLock()
        self.available = None            # {version, channel, date, notes, file, tag}
        self.state = "idle"              # idle|checking|downloading|installing|error
        self.progress = 0.0
        self.error = ""
        self.manual_url = ""
        self.last_result = None
        self._settings = self._load()
        self._pick_up_result()
        self._check_pending()

    # -- persistencia (arquivo proprio: nao mexe no claude_web_config.json) --
    def _path(self, name=SETTINGS_FILE):
        return os.path.join(self.data_dir, name)

    def _load(self) -> dict:
        s = {"auto": True, "channel": CHANNEL_STABLE, "last_check": 0, "dismissed": ""}
        try:
            with open(self._path(), encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if isinstance(data.get("auto"), bool):
                    s["auto"] = data["auto"]
                if data.get("channel") in CHANNELS:
                    s["channel"] = data["channel"]
                if isinstance(data.get("last_check"), (int, float)):
                    s["last_check"] = data["last_check"]
                s["dismissed"] = str(data.get("dismissed") or "")
        except (OSError, ValueError):
            pass
        return s

    def _save(self) -> None:
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            tmp = self._path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._settings, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self._path())
        except OSError:
            log.exception("updater: nao salvou as preferencias")

    def _pick_up_result(self) -> None:
        """Resultado deixado pelo script auxiliar da atualizacao anterior."""
        p = self._path("orbita_update_result.json")
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
            os.remove(p)
        except (OSError, ValueError):
            return
        if isinstance(r, dict):
            ok = bool(r.get("ok"))
            detail = "" if ok else describe_install_failure(r.get("exit_code"), str(r.get("error") or ""))[:300]
            self.last_result = {"version": str(r.get("version") or ""), "ok": ok, "error": detail}
            log.info("updater: resultado da atualizacao anterior: %s", r)
            if ok:
                self._settings["dismissed"] = ""
            else:
                self._set_failed_result(self.last_result["version"], f"{STAGE_FAIL['installing']}: {detail}")

    def _set_failed_result(self, version: str, msg: str) -> None:
        v = version or "a nova versão"
        self.manual_url = (f"https://github.com/{REPO}/releases/tag/v{version}" if version
                           else f"https://github.com/{REPO}/releases")
        self.error = (f"{msg.rstrip('. ')}. A atualização para {v} não foi concluída; "
                      f"o Órbita continua na versão {self.current}.")

    def _write_pending(self, target: dict, helper_pid) -> None:
        try:
            with open(self._path(PENDING_NAME), "w", encoding="utf-8") as f:
                json.dump({"version": target["version"], "from": self.current, "tag": target["tag"],
                           "helper_pid": helper_pid, "ts": time.time()}, f)
        except OSError:
            log.exception("updater: nao gravou o marcador de atualizacao pendente")

    def _check_pending(self) -> None:
        """Sobrou marcador sem resultado do auxiliar: o app fechou para atualizar, mas o auxiliar
        morreu (ou nunca instalou). Sem isso a falha era silenciosa - o caso da rc11->rc13."""
        p = self._path(PENDING_NAME)
        try:
            with open(p, encoding="utf-8") as f:
                pend = json.load(f)
            os.remove(p)
        except (OSError, ValueError):
            return
        if not isinstance(pend, dict) or self.last_result is not None:
            return                              # o auxiliar falou: vale o resultado dele
        ver = str(pend.get("version") or "")
        try:
            if ver and not is_newer(ver, self.current):
                log.info("updater: marcador pendente de %s ignorado (ja estamos em %s)", ver, self.current)
                return
        except UpdateError:
            pass
        log.error("updater: o Orbita fechou para atualizar para %s mas o auxiliar nao deixou resultado "
                  "(provavel: foi encerrado junto com o app); veja %s", ver, HELPER_OUT_NAME)
        self.last_result = {"version": ver, "ok": False,
                            "error": "o auxiliar de instalação foi encerrado antes de instalar"}
        self._set_failed_result(ver, f"{STAGE_FAIL['installing']}: o auxiliar de instalação foi encerrado "
                                     f"antes de instalar (nada foi alterado).")

    def ack_result(self) -> None:
        """Usuario viu o aviso de falha/sucesso da atualizacao anterior."""
        with self._lock:
            self.last_result = None
            if self.state == "idle":
                self.error = ""
                self.manual_url = ""

    def settings(self) -> dict:
        return {"auto": self._settings["auto"], "channel": self._settings["channel"]}

    def set_settings(self, auto=None, channel=None) -> dict:
        with self._lock:
            if isinstance(auto, bool):
                self._settings["auto"] = auto
            if channel in CHANNELS:
                if channel != self._settings["channel"]:
                    self.available = None
                self._settings["channel"] = channel
            self._save()
        return self.settings()

    def dismiss(self) -> None:
        with self._lock:
            if self.available:
                self._settings["dismissed"] = self.available["version"]
                self._save()

    # -- estado para a interface --
    def status(self) -> dict:
        with self._lock:
            av = self.available
            return {
                "supported": self.supported,
                "version": self.current,
                "hint": "" if self.supported else GIT_HINT,
                "settings": self.settings(),
                "state": self.state,
                "progress": round(self.progress, 3),
                "error": self.error,
                "manual_url": self.manual_url,
                "last_check": self._settings["last_check"],
                "last_result": self.last_result,
                "check_result": self.check_result,
                "stage": STAGE_LABELS.get(self.state, ""),
                "available": ({k: av[k] for k in ("version", "channel", "date", "notes")}
                              if av else None),
                "dismissed": bool(av and self._settings["dismissed"] == av["version"]),
            }

    def target(self):
        """Alvo atual (versão, canal, SHA256, tamanho, notas) para a atualização remota confirmar; None se não há."""
        with self._lock:
            av = self.available
            if not av:
                return None
            f = av["file"]
            return {"version": av["version"], "channel": av["channel"], "date": av["date"], "notes": av["notes"],
                    "sha256": f["sha256"], "size": f["size"], "name": f["name"], "platform": self.plat, "arch": self.arch}

    def _notify(self, title, text) -> None:
        cb = self.notifier
        if cb:
            try:
                cb(title, text)
            except Exception:
                log.exception("updater: falha ao notificar")

    # -- consulta --
    def fetch_manifest(self, channel: str) -> tuple:
        """(manifest, tag) validado, ou (None, None) se nao ha release com manifesto."""
        if self.test_base:
            data = self.http.get(self.test_base + "/" + MANIFEST_NAME)
            sig = self.http.get(self.test_base + "/" + SIG_NAME, limit=4096).strip()
            manifest = load_manifest(data, sig, self.public_key_hex)
            log.info("updater: manifesto de teste lido: versao %s, canal %s", manifest["version"], manifest["channel"])
            return manifest, manifest["version"]
        raw = self.http.get(API_RELEASES, limit=2 * 1024 * 1024)
        try:
            releases = json.loads(raw.decode("utf-8"))
        except Exception:
            raise UpdateError("resposta inesperada do GitHub")
        picked = pick_release(releases, channel)
        log.info("updater: lista de releases: %d; mais novo (canal %s): %s",
                 len(releases) if isinstance(releases, list) else 0, channel, picked[0] if picked else "nenhum")
        # A lista de releases do GitHub pode ficar defasada (indice proprio, ja ficou ~30 min
        # sem mostrar um release recem-publicado). Confere contra a lista de tags, que vem
        # de outro indice: se ha tag mais nova, busca aquele release direto pela tag.
        picked = self._cross_check_tags(picked, channel)
        if not picked:
            return None, None
        ver, murl, surl = picked
        for u in (murl, surl):
            if not _URL_RE.match(u):
                raise UpdateError("endereço do manifesto fora do repositório oficial")
        data = self.http.get(murl)
        sig = self.http.get(surl, limit=4096).strip()
        manifest = load_manifest(data, sig, self.public_key_hex)
        log.info("updater: manifesto lido: versao %s, canal %s (release escolhido: %s)",
                 manifest["version"], manifest["channel"], ver)
        if manifest["version"] != ver:
            raise UpdateError("versão do manifesto não confere com a do Release")
        return manifest, ver

    def _cross_check_tags(self, picked, channel: str):
        try:
            refs = json.loads(self.http.get(API_TAGS, limit=2 * 1024 * 1024).decode("utf-8"))
        except UpdateError:
            raise
        except urllib.error.HTTPError:
            raise
        except (OSError, ValueError):
            raise UpdateError("resposta inesperada do GitHub (lista de tags)")
        tag = newest_tag(refs, channel)
        log.info("updater: tag mais nova (canal %s): %s", channel, tag[1] if tag else "nenhuma")
        if not tag or (picked and tag[0] <= parse_version(picked[0])):
            return picked
        try:
            rel = json.loads(self.http.get(API_TAG_RELEASE + "v" + tag[1], limit=2 * 1024 * 1024).decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:            # tag criada, release ainda nao publicado (CI em andamento)
                return picked
            raise
        except ValueError:
            raise UpdateError("resposta inesperada do GitHub (release da tag)")
        if not isinstance(rel, dict) or rel.get("draft") or not _accepts(tag[0], rel.get("prerelease"), channel):
            return picked
        urls = _manifest_urls(rel)
        log.info("updater: release %s achado pela tag (ausente da lista de releases)", tag[1])
        return (tag[1],) + urls if urls else picked

    def check(self, manual: bool = False) -> dict:
        """Consulta o GitHub. Nunca levanta: o resultado fica em status()."""
        with self._lock:
            if not self.supported or self.state in BUSY_STATES:
                return self.status()
            self.state = "checking"
            self.error = ""
            self.manual_url = ""
            channel = self._settings["channel"]
        found, err = None, ""
        try:
            manifest, tag = self.fetch_manifest(channel)
            if manifest and evaluate(manifest, self.current, channel):
                f = select_file(manifest, self.plat, self.arch, self.test_base)
                found = {"version": manifest["version"], "channel": manifest["channel"],
                         "date": str(manifest.get("date") or ""),
                         "notes": str(manifest.get("notes") or "")[:4000], "file": f, "tag": "v" + tag}
        except UpdateError as e:
            err = str(e)
        except urllib.error.HTTPError as e:
            err = f"o GitHub respondeu {e.code}"
        except Exception as e:
            err = "sem conexão com o GitHub" if isinstance(e, (urllib.error.URLError, OSError)) \
                else "falha ao consultar atualizações"
            log.warning("updater: consulta falhou: %r", e)
        with self._lock:
            self.state = "idle"
            self._settings["last_check"] = time.time()
            if err:
                self.error = err
                self.check_result = {"kind": "error", "version": "", "ts": time.time(),
                                     "message": f"Não foi possível buscar atualizações: {err}."}
            else:
                self.available = found
                if found:
                    self.manual_url = f"https://github.com/{REPO}/releases/tag/{found['tag']}"
                    self.check_result = {"kind": "available", "version": found["version"], "ts": time.time(),
                                         "message": f"Nova versão {found['version']} disponível."}
                else:
                    self.check_result = {"kind": "latest", "version": self.current, "ts": time.time(),
                                         "message": f"Você está na versão mais recente ({self.current})."}
            self._save()
            st = self.status()
            cr = dict(self.check_result)
        log.info("updater: busca (%s) -> %s: %s", "manual" if manual else "auto", cr["kind"], cr["message"])
        if found and not err and (manual or self._settings["dismissed"] != found["version"]):
            first = (found["notes"].strip().splitlines() or [""])[0][:160]
            self._notify(f"Órbita {found['version']} disponível",
                         (first + "\n" if first else "") + "Abra o Órbita para atualizar.")
        elif manual:
            self._notify("Órbita", cr["message"])
        return st

    def due(self, now: float = None) -> bool:
        now = time.time() if now is None else now
        return (self.supported and self._settings["auto"]
                and now - float(self._settings["last_check"] or 0) >= CHECK_INTERVAL)

    def start_auto_check(self, delay: float = 20.0) -> None:
        """Na abertura: no maximo 1 consulta por dia, em segundo plano."""
        if not self.due():
            return

        def _run():
            time.sleep(delay)
            if self.due():
                self.check()
        threading.Thread(target=_run, name="orbita-update-check", daemon=True).start()

    # -- instalacao --
    def _set_state(self, state: str, progress: float = None) -> None:
        with self._lock:
            self.state = state
            if progress is not None:
                self.progress = progress
        log.info("updater: etapa -> %s", STAGE_LABELS.get(state, state))

    def install(self, quit_cb, expect_version: str = None, expect_sha256: str = None) -> None:
        """Baixa, confere e entrega ao script auxiliar (em thread). Erro -> state=error
        com motivo e link manual; o app atual segue funcionando.

        `expect_version`/`expect_sha256` (P3.3, atualização remota): o alvo que o usuário confirmou. Se o manifesto
        mudou entre a confirmação e agora, NADA é baixado. Nunca instala versão que não seja mais nova que a atual."""
        with self._lock:
            if not self.supported:
                raise UpdateError(GIT_HINT)
            if self.state in BUSY_STATES:
                raise UpdateError("já há uma atualização em andamento")
            if not self.available:
                raise UpdateError("nenhuma atualização disponível")
            if not is_newer(self.available["version"], self.current):
                raise UpdateError("a versão disponível não é mais nova que a instalada (downgrade recusado)")
            if expect_version is not None and self.available["version"] != expect_version:
                raise UpdateError("a versão disponível mudou; confirme de novo")
            if expect_sha256 is not None and self.available["file"]["sha256"] != str(expect_sha256).lower():
                raise UpdateError("o instalador oficial mudou; confirme de novo")
            self.state, self.progress, self.error = "downloading", 0.0, ""
            self.last_result = None
            self._cancel.clear()
            target = dict(self.available)
        log.info("updater: instalacao pedida: %s -> %s (%s/%s, exe=%s)", self.current,
                 target["version"], self.plat, self.arch, self.executable)
        threading.Thread(target=self._run_install, args=(target, quit_cb),
                         name="orbita-update-install", daemon=True).start()

    def _run_stage(self, state: str, fn, grace: float = 0.0):
        """Roda `fn` numa thread com o timeout da etapa; estouro -> UpdateError com o motivo.
        `grace`: folga extra para `fn` ter a chance de falhar sozinha com a mensagem mais precisa."""
        label = STAGE_LABELS[state]
        limit = float(self.timeouts.get(state, 60.0))
        t0 = time.time()
        box = {}

        def _w():
            try:
                box["v"] = fn()
            except BaseException as e:           # noqa: BLE001 - repassado ao chamador
                box["e"] = e
        th = threading.Thread(target=_w, name=f"orbita-update-{state}", daemon=True)
        th.start()
        th.join(limit + grace)
        if th.is_alive():
            self._cancel.set()
            log.error("updater: etapa %s estourou o tempo (%.0fs)", label, limit)
            raise UpdateError(f"tempo esgotado na etapa “{label}” (mais de {int(limit)}s)")
        if "e" in box:
            log.error("updater: etapa %s falhou apos %.1fs: %r", label, time.time() - t0, box["e"],
                      exc_info=box["e"] if not isinstance(box["e"], UpdateError) else None)
            raise box["e"]
        log.info("updater: etapa %s ok (%.1fs)", label, time.time() - t0)
        return box.get("v")

    def _wait_helper_ready(self, ready: str, proc) -> None:
        """O auxiliar prova que esta vivo gravando o arquivo `ready`; sem isso NAO fechamos o
        app (era o 97% da rc2: o auxiliar nunca rodava e o app fechava mesmo assim)."""
        limit = float(self.timeouts["preparing"])
        t0 = time.time()
        while time.time() - t0 < limit:
            if os.path.exists(ready):
                return
            rc = proc.poll() if hasattr(proc, "poll") else None
            if rc is not None:
                raise UpdateError(f"o auxiliar de instalação encerrou na hora (código {rc}); nada foi instalado")
            time.sleep(0.1)
        raise UpdateError(f"o auxiliar de instalação não iniciou em {int(limit)}s; nada foi instalado")

    def _run_install(self, target: dict, quit_cb) -> None:
        f = target["file"]
        stage = "downloading"
        part = proc = None
        workdir = os.path.join(self.data_dir, UPDATES_DIR)
        ready = os.path.join(workdir, READY_NAME)
        abort = os.path.join(workdir, ABORT_NAME)
        try:
            os.makedirs(workdir, exist_ok=True)
            dest = os.path.join(workdir, f["name"])
            part = dest + ".part"
            for p in (part, dest, ready, abort):
                if os.path.exists(p):
                    os.remove(p)

            # 1. baixar (progresso real contra o tamanho do manifesto)
            def _prog(got, total):
                if self._cancel.is_set():
                    raise UpdateError("download cancelado")
                self.progress = got / total if total else 0.0
            log.info("updater: baixando %s (%d bytes) de %s", f["name"], f["size"], f["url"])
            self._run_stage("downloading", lambda: self.http.download(f["url"], part, f["size"], _prog))

            # 2. verificar tamanho + SHA256
            stage = "verifying"
            self._set_state("verifying", 1.0)
            self._run_stage("verifying", lambda: verify_download(part, f["size"], f["sha256"]))
            os.replace(part, dest)

            # 3. preparar: grava o script, lanca o auxiliar e espera ele confirmar que vive
            stage = "preparing"
            self._set_state("preparing")
            result = self._path("orbita_update_result.json")
            argv, script, text = build_helper_command(
                self.plat, workdir, dest, self.executable, os.getpid(), result, target["version"],
                os.path.join(self.data_dir, LOG_NAME), ready, abort, os.path.join(workdir, "installer.log"))

            def _prepare():
                with open(script, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
                # a saida do auxiliar (stdout+stderr do PowerShell/bash) vai para arquivo proprio:
                # erro de sintaxe, politica de execucao etc. antes iam para o DEVNULL (P31/P48)
                hout = open(os.path.join(workdir, HELPER_OUT_NAME), "wb")
                hout.write(f"# {time.strftime('%Y-%m-%d %H:%M:%S')} auxiliar para {target['version']} "
                           f"(app {self.current}, pid {os.getpid()})\n".encode("utf-8"))
                hout.flush()
                kw = {"env": clean_env(), "stdin": subprocess.DEVNULL, "stdout": hout,
                      "stderr": subprocess.STDOUT, "cwd": workdir}
                log.info("updater: lancando o auxiliar: %s", " ".join(str(a) for a in argv))
                try:
                    if self.plat == "windows":
                        flags = helper_creationflags()
                        try:    # sai do Job Object do app (KILL_ON_JOB_CLOSE) se ele permitir
                            proc = subprocess.Popen(argv, creationflags=flags | CREATE_BREAKAWAY_FROM_JOB, **kw)
                        except OSError as e:
                            log.info("updater: sem breakaway do Job Object (%s); lancando normal", e)
                            proc = subprocess.Popen(argv, creationflags=flags, **kw)
                    else:
                        proc = subprocess.Popen(argv, start_new_session=True, **kw)
                finally:
                    hout.close()
                self._helper = proc
                from cw import lifecycle
                lifecycle.protect_pid(getattr(proc, "pid", None))     # o "Sair" do app nao pode matar o auxiliar
                self._wait_helper_ready(ready, proc)
                return proc
            proc = self._run_stage("preparing", _prepare, grace=3.0)
            log.info("updater: auxiliar confirmou que esta rodando")
        except Exception as e:
            self._fail(target, stage, e, part, proc)
            return

        # 4. fechar o app (o auxiliar espera o PID sair e roda o instalador)
        self._set_state("closing")
        self._write_pending(target, getattr(proc, "pid", None))
        try:
            quit_cb()
        except Exception:
            log.exception("updater: quit_cb falhou")
        limit = float(self.timeouts["closing"])
        time.sleep(limit)                       # normalmente o processo morre antes (os._exit)
        log.error("updater: o Orbita nao fechou em %.0fs; cancelando a instalacao", limit)
        try:
            with open(abort, "w") as fh:
                fh.write("abort")
        except OSError:
            pass
        try:
            os.remove(self._path(PENDING_NAME))
        except OSError:
            pass
        self._fail(target, "closing", UpdateError(
            f"o Órbita não conseguiu fechar em {int(limit)}s; a instalação foi cancelada"), None, None)

    def _fail(self, target: dict, stage: str, e: Exception, part, proc) -> None:
        label = STAGE_LABELS.get(stage, stage)
        title = STAGE_FAIL.get(stage, "Falha na atualização")
        msg = friendly_error(e, label)
        if not isinstance(e, UpdateError):
            log.error("updater: instalacao falhou na etapa %s", label, exc_info=e)
        log.error("updater: ERRO na etapa %s: %s", label, msg)
        proc = proc or getattr(self, '_helper', None)
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        with self._lock:
            self.state, self.error = "error", f"{title}: {msg}"
            self.manual_url = f"https://github.com/{REPO}/releases/tag/{target['tag']}"
        for p in (part,):
            try:
                if p and os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass


_updater = None


def get_updater() -> "Updater":
    return _updater


def init_updater(data_dir: str, frozen: bool, server: bool) -> "Updater":
    """Cria o gerenciador do processo (chamado uma vez na subida do servidor)."""
    global _updater
    _updater = Updater(data_dir, __version__,
                       supported=updater_supported(frozen, normalize_platform(), server))
    return _updater
