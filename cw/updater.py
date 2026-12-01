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
GIT_HINT = "Atualize pelo git (git pull) e reinicie o Órbita."

_URL_RE = re.compile(
    r"^https://github\.com/" + re.escape(REPO) + r"/releases/download/[^/?#]+/[^/?#]+$")
_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_VER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-rc(\d+))?$")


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


def select_file(manifest: dict, plat: str, arch: str) -> dict:
    """Arquivo do manifesto para esta plataforma/arquitetura (valida os campos)."""
    for f in manifest.get("files", []):
        if not isinstance(f, dict):
            continue
        if f.get("platform") == plat and f.get("arch") == arch:
            url, name = f.get("url"), f.get("name")
            if not (isinstance(url, str) and _URL_RE.match(url)):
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
        return urllib.request.urlopen(req, timeout=timeout)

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
        if channel == CHANNEL_STABLE and (key[3] == 0 or rel.get("prerelease")):
            continue
        assets = {a.get("name"): a.get("browser_download_url")
                  for a in rel.get("assets") or [] if isinstance(a, dict)}
        if assets.get(MANIFEST_NAME) and assets.get(SIG_NAME):
            cands.append((key, ver, assets[MANIFEST_NAME], assets[SIG_NAME]))
    if not cands:
        return None
    cands.sort(key=lambda c: c[0], reverse=True)
    _k, ver, murl, surl = cands[0]
    return ver, murl, surl


# ── scripts auxiliares (fecham o app, instalam, reabrem) ─────────────────────

WIN_SCRIPT = r"""param([int]$OldPid, [string]$Installer, [string]$Exe, [string]$Result, [string]$Version)
$ErrorActionPreference = 'Continue'
try { Wait-Process -Id $OldPid -Timeout 60 -ErrorAction SilentlyContinue } catch {}
$code = -1
try {
  $p = Start-Process -FilePath $Installer -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/NORESTARTAPPLICATIONS' -PassThru -Wait
  $code = $p.ExitCode
} catch { $code = -2 }
$ts = [int][double]::Parse((Get-Date -UFormat %s))
$json = '{"version":"' + $Version + '","ok":' + ($(if ($code -eq 0) {'true'} else {'false'})) + ',"exit_code":' + $code + ',"ts":' + $ts + '}'
[System.IO.File]::WriteAllText($Result, $json, (New-Object System.Text.UTF8Encoding($false)))
Remove-Item -LiteralPath $Installer -ErrorAction SilentlyContinue
Start-Process -FilePath $Exe
"""

MAC_SCRIPT = r"""#!/bin/bash
OLD_PID="$1"; DMG="$2"; APP="$3"; RESULT="$4"; VERSION="$5"
for i in $(seq 1 60); do kill -0 "$OLD_PID" 2>/dev/null || break; sleep 1; done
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
printf '{"version":"%s","ok":%s,"ts":%s}\n' "$VERSION" "$ok" "$(date +%s)" > "$RESULT"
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
                         pid: int, result_path: str, version: str) -> tuple:
    """(argv, caminho_do_script, texto_do_script) do auxiliar da plataforma."""
    if plat == "windows":
        script = os.path.join(workdir, "apply_update.ps1")
        argv = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                "-File", script, "-OldPid", str(pid), "-Installer", installer,
                "-Exe", executable, "-Result", result_path, "-Version", version]
        return argv, script, WIN_SCRIPT
    if plat == "macos":
        app = mac_app_bundle(executable)
        if not app:
            raise UpdateError("não foi possível localizar o Orbita.app instalado")
        script = os.path.join(workdir, "apply_update.sh")
        argv = ["/bin/bash", script, str(pid), installer, app, result_path, version]
        return argv, script, MAC_SCRIPT
    raise UpdateError("atualização automática indisponível nesta plataforma")


# ── gerenciador ──────────────────────────────────────────────────────────────

def updater_supported(frozen: bool, plat: str, server: bool) -> bool:
    return bool(frozen) and not server and plat in ("windows", "macos")


class Updater:
    def __init__(self, data_dir: str, current: str = __version__, supported: bool = False,
                 plat: str = None, arch: str = None, http=None,
                 public_key_hex: str = UPDATE_PUBLIC_KEY_HEX, executable: str = None):
        self.data_dir = data_dir
        self.current = current
        self.supported = supported
        self.plat = plat or normalize_platform()
        self.arch = arch or normalize_arch()
        self.http = http or Http()
        self.public_key_hex = public_key_hex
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
            self.last_result = {"version": str(r.get("version") or ""), "ok": bool(r.get("ok"))}
            if r.get("ok"):
                self._settings["dismissed"] = ""
            else:
                self.manual_url = f"https://github.com/{REPO}/releases"
                self.error = "A atualização anterior não foi concluída; o Órbita atual continua funcionando."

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
                "available": ({k: av[k] for k in ("version", "channel", "date", "notes")}
                              if av else None),
                "dismissed": bool(av and self._settings["dismissed"] == av["version"]),
            }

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
        raw = self.http.get(API_RELEASES, limit=2 * 1024 * 1024)
        try:
            releases = json.loads(raw.decode("utf-8"))
        except Exception:
            raise UpdateError("resposta inesperada do GitHub")
        picked = pick_release(releases, channel)
        if not picked:
            return None, None
        ver, murl, surl = picked
        for u in (murl, surl):
            if not _URL_RE.match(u):
                raise UpdateError("endereço do manifesto fora do repositório oficial")
        data = self.http.get(murl)
        sig = self.http.get(surl, limit=4096).strip()
        manifest = load_manifest(data, sig, self.public_key_hex)
        if manifest["version"] != ver:
            raise UpdateError("versão do manifesto não confere com a do Release")
        return manifest, ver

    def check(self, manual: bool = False) -> dict:
        """Consulta o GitHub. Nunca levanta: o resultado fica em status()."""
        with self._lock:
            if not self.supported or self.state in ("checking", "downloading", "installing"):
                return self.status()
            self.state = "checking"
            self.error = ""
            self.manual_url = ""
            channel = self._settings["channel"]
        found, err = None, ""
        try:
            manifest, tag = self.fetch_manifest(channel)
            if manifest and evaluate(manifest, self.current, channel):
                f = select_file(manifest, self.plat, self.arch)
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
            else:
                self.available = found
                if found:
                    self.manual_url = f"https://github.com/{REPO}/releases/tag/{found['tag']}"
            self._save()
            st = self.status()
        if found and not err and self._settings["dismissed"] != found["version"]:
            self._notify(f"Órbita {found['version']} disponível",
                         (found["notes"].strip().splitlines() or ["Nova versão disponível."])[0][:200]
                         + "\nAbra o Órbita para atualizar.")
        elif manual and not err:
            self._notify("Órbita", "Você já está na versão mais recente." if not found
                         else f"Versão {found['version']} disponível.")
        elif manual and err:
            self._notify("Órbita", f"Não foi possível buscar atualizações: {err}")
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
    def install(self, quit_cb) -> None:
        """Baixa, confere e entrega ao script auxiliar (em thread). Erro -> state=error
        com motivo e link manual; o app atual segue funcionando."""
        with self._lock:
            if not self.supported:
                raise UpdateError(GIT_HINT)
            if self.state in ("checking", "downloading", "installing"):
                raise UpdateError("já há uma atualização em andamento")
            if not self.available:
                raise UpdateError("nenhuma atualização disponível")
            self.state, self.progress, self.error = "downloading", 0.0, ""
            target = dict(self.available)
        threading.Thread(target=self._run_install, args=(target, quit_cb),
                         name="orbita-update-install", daemon=True).start()

    def _run_install(self, target: dict, quit_cb) -> None:
        f = target["file"]
        try:
            workdir = os.path.join(self.data_dir, UPDATES_DIR)
            os.makedirs(workdir, exist_ok=True)
            dest = os.path.join(workdir, f["name"])
            part = dest + ".part"
            for p in (part, dest):
                if os.path.exists(p):
                    os.remove(p)

            def _prog(got, total):
                self.progress = got / total if total else 0.0
            self.http.download(f["url"], part, f["size"], _prog)
            verify_download(part, f["size"], f["sha256"])
            os.replace(part, dest)
            with self._lock:
                self.state, self.progress = "installing", 1.0
            result = self._path("orbita_update_result.json")
            argv, script, text = build_helper_command(
                self.plat, workdir, dest, self.executable, os.getpid(), result, target["version"])
            with open(script, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            kw = {"env": clean_env(), "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                  "stderr": subprocess.DEVNULL, "cwd": workdir}
            if self.plat == "windows":
                kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED|NEW_GROUP|NO_WINDOW
            else:
                kw["start_new_session"] = True
            subprocess.Popen(argv, **kw)
            log.info("updater: instalando %s (%s)", target["version"], f["name"])
        except Exception as e:
            msg = str(e) if isinstance(e, UpdateError) else "falha ao baixar ou preparar a atualização"
            if not isinstance(e, UpdateError):
                log.exception("updater: instalacao falhou")
            with self._lock:
                self.state, self.error = "error", msg
                self.manual_url = f"https://github.com/{REPO}/releases/tag/{target['tag']}"
            for p in (locals().get("part"),):
                try:
                    if p and os.path.exists(p):
                        os.remove(p)
                except OSError:
                    pass
            return
        quit_cb()


_updater = None


def get_updater() -> "Updater":
    return _updater


def init_updater(data_dir: str, frozen: bool, server: bool) -> "Updater":
    """Cria o gerenciador do processo (chamado uma vez na subida do servidor)."""
    global _updater
    _updater = Updater(data_dir, __version__,
                       supported=updater_supported(frozen, normalize_platform(), server))
    return _updater
