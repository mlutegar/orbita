# -*- coding: utf-8 -*-
"""Localiza o executavel do Claude Code (e traduz erros ao abrir uma aba).

Por que existe: o SDK (claude-agent-sdk) so aceita, no Windows, um `claude.exe` NATIVO
(procurado no PATH e em ~/.local/bin) e recusa o atalho `claude.cmd` do npm. O app
instalado nao leva o `claude.exe` embutido que o SDK traz no pip do modo codigo, e quem
instalou pelo npm tem so o atalho: o Claude Code "nao era encontrado" mesmo instalado.

Ordem de busca (`find_claude`):
  1. caminho que o usuario configurou (Configuracoes > Caminho do Claude Code)
  2. variavel CLAUDE_CLI_PATH
  3. PATH do processo
  4. locais conhecidos (Windows: npm, %LOCALAPPDATA%\\Programs\\claude, ~\\.local\\bin;
     Mac/Linux: Homebrew, /usr/local/bin, ~/.local/bin, ~/.npm-global/bin ...)
No Windows um atalho (`claude.cmd`, `claude.ps1`, `claude`) e' resolvido para o
`claude.exe` real que o npm instala ao lado (node_modules/@anthropic-ai/claude-code/bin).

Funcoes puras (sistema de arquivos/env injetaveis) para teste sem depender da maquina.
"""
import json
import ntpath
import os
import posixpath
import re
import subprocess
import sys

NPM_EXE_REL = ntpath.join("node_modules", "@anthropic-ai", "claude-code", "bin", "claude.exe")
_SHIM_NAMES = ("claude.cmd", "claude.bat", "claude.ps1", "claude")
INSTALL_HINT_WIN = "irm https://claude.ai/install.ps1 | iex"
INSTALL_HINT_POSIX = "npm install -g @anthropic-ai/claude-code"


def _is_win(platform):
    return (platform or sys.platform) == "win32"


def _pp(platform):
    """Modulo de caminhos da plataforma ALVO (ntpath/posixpath), independente de onde roda."""
    return ntpath if _is_win(platform) else posixpath


def resolve_shim(path: str, exists=os.path.isfile, read=None):
    """Windows: de um atalho npm (claude.cmd/.ps1/extensionless) ao claude.exe real.
    Devolve o caminho do .exe, ou None se nao der (ex.: npm antigo com cli.js)."""
    if not path:
        return None
    base = ntpath.dirname(path)
    cand = ntpath.join(base, NPM_EXE_REL)
    if exists(cand):
        return cand
    # le o atalho: ele cita o .exe relativo a %dp0% / $basedir
    try:
        text = read(path) if read else open(path, encoding="utf-8", errors="replace").read(4000)
    except OSError:
        return None
    m = re.search(r'(?:%dp0%|\$basedir|\$PSScriptRoot)[\\/]+([^"\'\r\n]*?claude\.exe)', text, re.I)
    if m:
        cand = ntpath.normpath(ntpath.join(base, m.group(1).replace("/", "\\")))
        if exists(cand):
            return cand
    return None


def _env(env, key):
    return (env.get(key) or "").strip()


def known_locations(platform=None, env=None, home=None) -> list:
    env = os.environ if env is None else env
    home = home or os.path.expanduser("~")
    j = _pp(platform).join
    if _is_win(platform):
        appdata = _env(env, "APPDATA") or j(home, "AppData", "Roaming")
        local = _env(env, "LOCALAPPDATA") or j(home, "AppData", "Local")
        return [
            j(home, ".local", "bin", "claude.exe"),
            j(local, "Programs", "claude", "claude.exe"),
            j(local, "Programs", "Claude", "claude.exe"),
            j(appdata, "npm", NPM_EXE_REL),
            j(appdata, "npm", "claude.cmd"),
        ]
    return [
        "/opt/homebrew/bin/claude", "/usr/local/bin/claude",
        j(home, ".local", "bin", "claude"),
        j(home, ".npm-global", "bin", "claude"),
        j(home, ".claude", "local", "claude"),
        j(home, "node_modules", ".bin", "claude"),
        j(home, ".yarn", "bin", "claude"),
        "/usr/bin/claude",
    ]


def _path_candidates(env, platform):
    pp = _pp(platform)
    sep = ";" if _is_win(platform) else ":"
    names = ("claude.exe",) + _SHIM_NAMES if _is_win(platform) else ("claude",)
    out = []
    for d in _env(env, "PATH").split(sep):
        d = d.strip().strip('"')
        if d and pp.isabs(d):
            out += [pp.join(d, n) for n in names]
    return out


def _usable(path, platform, exists, executable):
    if not path or not exists(path):
        return None
    if _is_win(platform):
        low = path.lower()
        if low.endswith(".exe"):
            return path
        if low.endswith((".cmd", ".bat", ".ps1")) or ntpath.basename(low) == "claude":
            return resolve_shim(path, exists)
        return None
    return path if executable(path) else None


def find_claude(configured: str = "", platform: str = None, env: dict = None, home: str = None,
                exists=os.path.isfile, executable=lambda p: os.access(p, os.X_OK)):
    """{'path','source'} do primeiro Claude Code utilizavel, ou None.
    source: configurado | variavel | path | local-conhecido."""
    env = os.environ if env is None else env
    steps = [("configurado", [configured.strip()] if configured and configured.strip() else []),
             ("variavel", [_env(env, "CLAUDE_CLI_PATH")] if _env(env, "CLAUDE_CLI_PATH") else []),
             ("path", _path_candidates(env, platform)),
             ("local-conhecido", known_locations(platform, env, home))]
    for source, cands in steps:
        for c in cands:
            p = _usable(c, platform, exists, executable)
            if p:
                return {"path": p, "source": source}
    return None


def shim_only(platform: str = None, env: dict = None, home: str = None, exists=os.path.isfile) -> bool:
    """Windows: ha um claude.cmd (npm) mas nenhum claude.exe nativo utilizavel
    (npm antigo, so com cli.js). O SDK nao roda esse atalho."""
    if not _is_win(platform):
        return False
    env = os.environ if env is None else env
    cands = _path_candidates(env, platform) + known_locations(platform, env, home)
    return any(exists(c) and c.lower().endswith((".cmd", ".bat")) for c in cands) \
        and find_claude("", platform, env, home, exists) is None


def run_version(path: str, timeout: float = 20.0) -> dict:
    """Roda `<path> --version`. {'ok':True,'version':'2.1.3'} ou {'ok':False,'error':...}."""
    kw = {}
    if sys.platform == "win32":
        kw["creationflags"] = 0x08000000   # CREATE_NO_WINDOW
    try:
        r = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace", **kw)
    except FileNotFoundError:
        return {"ok": False, "error": "arquivo não encontrado"}
    except PermissionError:
        return {"ok": False, "error": "sem permissão para executar"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "não respondeu em %ds" % int(timeout)}
    except OSError as e:
        return {"ok": False, "error": "não foi possível executar (%s)" % (e.strerror or e)}
    out = (r.stdout or r.stderr or "").strip()
    if r.returncode != 0:
        return {"ok": False, "error": (out or "saiu com erro %d" % r.returncode)[:200]}
    m = re.search(r"\d+\.\d+\.\d+\S*", out)
    return {"ok": True, "version": m.group(0) if m else out[:60], "raw": out[:120]}


def auth_status(path: str, timeout: float = 25.0, retries: int = 1, run=None, env=None,
                detail: bool = False) -> dict:
    """UNICA checagem de login do Claude Code (Diagnostico e painel "Autenticacao Anthropic").

    Roda `<path> auth status --json`. Devolve:
      {'logged_in': True|False|None, 'method': str, 'error': str}
    `None` = nao deu para saber (timeout, falha ao executar, saida ilegivel): NUNCA vira
    "nao autenticado", porque isso mandava quem ja estava logado refazer o login. So
    `False` quando o proprio CLI diz `loggedIn: false`. Tenta de novo (`retries`) antes
    de desistir; sem e-mail/org/token no retorno (so o metodo).

    P1: `env` (opcional) e' o ambiente exato do subprocesso (o chamador monta; ver
    cw/anthropic_auth.py). `detail=True` acrescenta `info` (campos NAO secretos do JSON do CLI:
    authMethod, apiKeySource, subscriptionType, loginExpiresAt, configDirectory e e-mail) para
    o modulo de autenticacao mascarar; o formato padrao (detail=False) nao muda."""
    run = run or subprocess.run
    if not path:
        return {"logged_in": None, "method": "", "error": "Claude Code não encontrado"}
    kw = {"stdin": subprocess.DEVNULL}
    if env is not None:
        kw["env"] = env
    if sys.platform == "win32":
        kw["creationflags"] = 0x08000000   # CREATE_NO_WINDOW
    last = "sem resposta"
    for _ in range(max(0, int(retries)) + 1):
        try:
            r = run([path, "auth", "status", "--json"], capture_output=True, text=True,
                    timeout=timeout, encoding="utf-8", errors="replace", **kw)
        except subprocess.TimeoutExpired:
            last = "o claude auth status não respondeu em %ds" % int(timeout)
            continue
        except FileNotFoundError:
            return {"logged_in": None, "method": "", "error": "arquivo do Claude Code não encontrado"}
        except OSError as e:
            return {"logged_in": None, "method": "",
                    "error": "não foi possível executar o Claude Code (%s)" % (e.strerror or e)}
        out = (r.stdout or "").strip()
        data = None
        i = out.find("{")
        if i >= 0:
            try:
                data = json.loads(out[i:out.rfind("}") + 1])
            except ValueError:
                data = None
        if isinstance(data, dict) and "loggedIn" in data:
            res = {"logged_in": bool(data["loggedIn"]), "method": str(data.get("authMethod") or ""),
                   "error": ""}
            if detail:
                res["info"] = {k: data.get(k) for k in ("authMethod", "apiKeySource", "subscriptionType",
                                                         "loginExpiresAt", "configDirectory", "email")}
            return res
        last = ((r.stderr or out or "saída ilegível").strip().splitlines() or ["saída ilegível"])[0][:160]
    return {"logged_in": None, "method": "", "error": last}


# ── mensagens de erro ao abrir aba (portugues claro + proximo passo) ─────────

def install_hint(platform=None) -> str:
    return INSTALL_HINT_WIN if _is_win(platform) else INSTALL_HINT_POSIX


def classify_open_error(exc, platform: str = None, folder_error: str = "") -> dict:
    """Traduz uma falha ao abrir a aba em {code, title, message, next_step}.
    Nunca devolve token/segredo: so texto fixo + um trecho curto do erro do SDK."""
    name = type(exc).__name__ if exc is not None else ""
    low = (str(exc) if exc is not None else "").lower()
    if folder_error == "not_allowed":
        return {"code": "folder_not_allowed", "title": "Pasta não permitida",
                "message": "O Órbita só abre pastas que estão entre as suas pastas de projetos.",
                "next_step": "Adicione a pasta em Configurações > Pastas de projetos e tente de novo."}
    if folder_error == "invalid":
        return {"code": "folder_invalid", "title": "Pasta não encontrada",
                "message": "Essa pasta não existe mais neste computador.",
                "next_step": "Escolha outra pasta em Projetos."}
    if name == "CLINotFoundError" or "claude code not found" in low:
        shim = _is_win(platform) and "claude.cmd" in low and shim_only(platform)
        return {"code": "claude_shim" if shim else "claude_not_found",
                "title": "Claude Code não encontrado",
                "message": ("Há um Claude Code do npm neste computador, mas sem o executável nativo "
                            "(claude.exe), que o Órbita precisa." if shim
                            else "O Órbita não encontrou o Claude Code neste computador."),
                "next_step": ("Instale a versão nativa (PowerShell): %s — ou informe o caminho em "
                              "Configurações > Diagnóstico > Caminho do Claude Code." % install_hint(platform))
                if _is_win(platform) else
                ("Instale com: %s — ou informe o caminho em Configurações > Diagnóstico > "
                 "Caminho do Claude Code." % install_hint(platform))}
    if any(k in low for k in ("not logged in", "please run /login", "/login", "invalid api key",
                              "authentication", "unauthorized", "401", "oauth token", "credit balance")):
        return {"code": "claude_not_logged_in", "title": "Claude Code sem login",
                "message": "O Claude Code encontrado não está logado (ou a sessão expirou).",
                "next_step": "Entre pelo botão de login em Configurações > Claude Code e tente de novo."}
    if name in ("CLIConnectionError", "ProcessError", "CLIJSONDecodeError") or "exit code" in low \
            or "terminated process" in low:
        return {"code": "claude_crashed", "title": "O Claude Code não iniciou",
                "message": "O Claude Code foi encontrado, mas fechou ao iniciar.",
                "next_step": "Abra Configurações > Diagnóstico, toque em “Testar” e copie o diagnóstico se continuar."}
    short = re.sub(r"\s+", " ", str(exc or "")).strip()[:160]
    return {"code": "sdk_error", "title": "Não foi possível abrir a aba",
            "message": "Erro ao iniciar o Claude Code" + (": " + short if short else "") + ".",
            "next_step": "Abra Configurações > Diagnóstico e use “Copiar diagnóstico” para investigar."}
