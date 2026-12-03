"""P61: clonar um repositório git ao criar uma pasta (validação, nome, erros em português, execução)."""
import asyncio
import os
import re
import shutil
import time

from cw.nowindow import NOWIN

# Não deixa o git pedir senha no terminal (travaria) nem abrir janela de credencial.
_ENV = {
    "GIT_TERMINAL_PROMPT": "0",
    "GCM_INTERACTIVE": "never",
    "GIT_ASKPASS": "",
    "SSH_ASKPASS": "",
    "LC_ALL": "C",
}
_SSH_CMD = "ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -o ConnectTimeout=20"

_SCP_RE = re.compile(r"^[A-Za-z0-9._-]+@[A-Za-z0-9._-]+:(?!//)[A-Za-z0-9._~/-]+?(?:\.git)?/?$")
_URL_RE = re.compile(r"^(https|ssh|git)://([^/\s]+)/(\S+)$", re.I)
_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,199}$")


class CloneError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def validate_url(url):
    """Devolve a URL limpa ou levanta CloneError (invalid_url / embedded_credentials)."""
    u = (url or "").strip()
    if not u:
        raise CloneError("invalid_url", "Informe a URL do repositório.")
    if any(ord(c) < 32 for c in u) or any(c.isspace() for c in u) or u.startswith("-"):
        raise CloneError("invalid_url", "URL inválida: não use espaços nem caracteres especiais.")
    m = _URL_RE.match(u)
    if m:
        authority = m.group(2)
        if "@" in authority:
            user_info = authority.rsplit("@", 1)[0]
            # ssh://git@host/... é normal (só usuário); usuário:senha/token não é.
            if ":" in user_info or m.group(1).lower() == "https":
                raise CloneError(
                    "embedded_credentials",
                    "Não aceito URL com usuário ou token dentro (https://usuario:token@...), "
                    "porque a credencial ficaria gravada no repositório e no histórico. "
                    "Use a URL sem credencial e configure o acesso no Git do servidor (gh auth login ou chave SSH).")
        return u
    if _SCP_RE.match(u):
        return u
    raise CloneError("invalid_url", "URL inválida. Use https://github.com/dono/repo.git ou git@github.com:dono/repo.git.")


def validate_branch(branch):
    b = (branch or "").strip()
    if not b:
        return ""
    if not _BRANCH_RE.match(b) or ".." in b or b.endswith(("/", ".lock")):
        raise CloneError("invalid_branch", "Nome de branch inválido.")
    return b


def suggest_name(url):
    """Nome da pasta a partir da URL: .../dono/repo.git -> repo."""
    u = (url or "").strip().rstrip("/")
    if not u:
        return ""
    tail = re.split(r"[/:]", u)[-1]
    if tail.endswith(".git"):
        tail = tail[:-4]
    return re.sub(r'[\\:*?"<>|\x00-\x1f]', "", tail).strip(". ")


def git_path():
    return shutil.which("git")


def in_container():
    return os.environ.get("ORBITA_TOOLS_HINT") == "1"


def _setup_hint():
    if in_container():
        return "Configure o Git no servidor (P60): faça login com `gh auth login` ou coloque uma chave em ~/.ssh do container."
    return "Configure o acesso no Git deste computador (login do GitHub ou chave SSH) e tente de novo."


def explain_failure(stderr):
    """(code, mensagem em português) a partir da saída de erro do git."""
    s = (stderr or "").lower()
    if "could not resolve host" in s or "unable to access" in s and "resolve" in s:
        return "network", "Não consegui acessar o endereço do repositório (sem rede ou domínio errado)."
    if ("permission denied (publickey" in s or "authentication failed" in s or "could not read username" in s
            or "could not read password" in s or "terminal prompts disabled" in s or "invalid username or password" in s
            or "http basic: access denied" in s or "host key verification failed" in s):
        return "auth", "Sem acesso a este repositório (privado ou credencial ausente). " + _setup_hint()
    if "repository not found" in s or "not found" in s and "repository" in s or "does not appear to be a git repository" in s:
        return "not_found", ("Repositório não encontrado. Confira a URL; se ele for privado, "
                             "a credencial do Git precisa ter acesso. " + _setup_hint())
    if "remote branch" in s and "not found" in s:
        return "branch_not_found", "Essa branch não existe no repositório."
    if "already exists and is not an empty directory" in s:
        return "exists", "Já existe uma pasta com esse nome."
    if "no space left" in s:
        return "disk_full", "Sem espaço em disco para clonar."
    return "git_failed", "O git não conseguiu clonar: " + ((stderr or "").strip().splitlines() or ["erro desconhecido"])[-1][:300]


_PCT_RE = re.compile(r"(Receiving objects|Resolving deltas|Counting objects|Compressing objects|Updating files):\s+(\d+)%")
_LABEL = {"Counting objects": "Contando objetos", "Compressing objects": "Compactando",
          "Receiving objects": "Baixando", "Resolving deltas": "Resolvendo deltas", "Updating files": "Gravando arquivos"}


class CloneJob:
    def __init__(self, job_id, url, dest, branch=""):
        self.id, self.url, self.dest, self.branch = job_id, url, dest, branch
        self.status = "running"          # running | done | error
        self.percent = 0
        self.phase = "Iniciando"
        self.code = ""
        self.error = ""
        self.created = time.time()
        self.proc = None

    def public(self):
        return {"id": self.id, "status": self.status, "percent": self.percent, "phase": self.phase,
                "path": self.dest, "code": self.code, "error": self.error}


async def run_clone(job, timeout=900):
    """Roda `git clone` e atualiza o job. Nunca levanta; o resultado fica em job.status."""
    git = git_path()
    if not git:
        job.status, job.code = "error", "no_git"
        job.error = "O git não está instalado. " + (
            "Configure o Git no servidor (P60): ele entra pela imagem do Órbita." if in_container()
            else "Instale o Git neste computador e tente de novo.")
        return
    args = [git, "clone", "--progress"]
    if job.branch:
        args += ["-b", job.branch]
    args += ["--", job.url, job.dest]
    env = {**os.environ, **_ENV}
    env.setdefault("GIT_SSH_COMMAND", _SSH_CMD)
    created = not os.path.exists(job.dest)
    tail = []
    try:
        job.proc = await asyncio.create_subprocess_exec(
            *args, env=env, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, **NOWIN)

        async def _read():
            buf = b""
            while True:
                chunk = await job.proc.stderr.read(512)
                if not chunk:
                    break
                buf += chunk
                parts = re.split(rb"[\r\n]", buf)
                buf = parts.pop()
                for p in parts:
                    line = p.decode("utf-8", "replace").strip()
                    if not line:
                        continue
                    tail.append(line)
                    del tail[:-30]
                    m = _PCT_RE.search(line)
                    if m:
                        job.phase = _LABEL.get(m.group(1), "Clonando")
                        job.percent = int(m.group(2))
        await asyncio.wait_for(asyncio.gather(_read(), job.proc.wait()), timeout=timeout)
        if job.proc.returncode == 0:
            job.status, job.percent, job.phase = "done", 100, "Concluído"
            return
        job.code, job.error = explain_failure("\n".join(tail))
    except asyncio.TimeoutError:
        try:
            job.proc.kill()
        except Exception:
            pass
        job.code, job.error = "timeout", "O clone demorou demais e foi cancelado."
    except OSError as e:
        job.code, job.error = "git_failed", "Não consegui executar o git: %s" % (e.strerror or e)
    job.status = "error"
    if created and os.path.isdir(job.dest):   # só apaga o que este clone criou
        shutil.rmtree(job.dest, ignore_errors=True)
