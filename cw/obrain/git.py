"""Git assíncrono para a base de conhecimento. Sem shell, sem prompts interativos, sem guardar credenciais.

Usa a autenticação Git já configurada na máquina (credential helper / ssh-agent). Nenhuma operação faz force push,
reset ou descarte; pull é sempre `--ff-only`; push e clone exigem confirmação explícita do chamador.
"""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess

from . import kb

_ENV = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "GIT_ASKPASS": "", "LC_ALL": "C",
        "GIT_OPTIONAL_LOCKS": "0"}
_URL_CRED = re.compile(r"(https?://)[^/@\s]+@")
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}
MAX_DIFF = 60_000


class GitError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def redact(s: str) -> str:
    return _URL_CRED.sub(r"\1***@", s or "")


def git_bin():
    return shutil.which("git")


async def run(cwd: str, *args, timeout=60, input_text=None, config=()):
    """(rc, stdout, stderr). `config` = pares -c k=v. Sem shell."""
    exe = git_bin()
    if not exe:
        raise GitError("no_git", "Git não encontrado neste computador.")
    cmd = [exe]
    for kv in config:
        cmd += ["-c", kv]
    cmd += list(args)
    env = {**os.environ, **_ENV}
    proc = await asyncio.create_subprocess_exec(
        *cmd, cwd=cwd, env=env, stdin=asyncio.subprocess.PIPE if input_text is not None else asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, **NOWIN)
    try:
        out, err = await asyncio.wait_for(proc.communicate(input_text.encode() if input_text is not None else None), timeout)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        raise GitError("timeout", "O Git demorou demais (rede ou autenticação).")
    except asyncio.CancelledError:         # cancelado pelo usuário/janela fechada: não deixa o git órfão rodando
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        raise
    return proc.returncode, out.decode("utf-8", "replace"), redact(err.decode("utf-8", "replace"))


async def inspect(path: str) -> dict:
    """Identifica o repositório e o estado de sincronização (sem tocar na rede)."""
    info = {"is_repo": False, "path": path}
    if not git_bin():
        return {**info, "error": "no_git"}
    if not os.path.isdir(path):
        return {**info, "error": "no_dir"}
    rc, top, _ = await run(path, "rev-parse", "--show-toplevel", timeout=15)
    if rc != 0:
        return info
    top = top.strip()
    if os.path.normcase(os.path.realpath(top)) != os.path.normcase(os.path.realpath(path)):
        # a pasta está DENTRO de outro repositório: não tratamos como repo próprio da base
        return {**info, "is_repo": False, "inside_other_repo": True}
    info["is_repo"] = True
    rc, br, _ = await run(path, "symbolic-ref", "--short", "-q", "HEAD", timeout=15)
    info["branch"] = br.strip() if rc == 0 else None
    rc, rem, _ = await run(path, "remote", "-v", timeout=15)
    remotes = {}
    for ln in rem.splitlines():
        p = ln.split()
        if len(p) >= 2 and "(fetch)" in ln:
            remotes[p[0]] = redact(p[1])
    info["remotes"] = remotes
    rc, up, _ = await run(path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", timeout=15)
    info["upstream"] = up.strip() if rc == 0 else None
    info["ahead"] = info["behind"] = 0
    if info["upstream"]:
        rc, cnt, _ = await run(path, "rev-list", "--left-right", "--count", "HEAD...@{u}", timeout=15)
        if rc == 0 and cnt.split():
            a, b = cnt.split()[:2]
            info["ahead"], info["behind"] = int(a), int(b)
    st = await changes(path)
    info["changes"] = st
    info["dirty"] = bool(st)
    info["state"] = ("no_upstream" if not info["upstream"] else "diverged" if info["ahead"] and info["behind"] else
                     "ahead" if info["ahead"] else "behind" if info["behind"] else "clean" if not st else "dirty")
    return info


async def changes(path: str) -> list[dict]:
    rc, out, _ = await run(path, "status", "--porcelain=v1", "-z", "--untracked-files=all", timeout=30)
    res = []
    if rc != 0:
        return res
    items = out.split("\0")
    i = 0
    while i < len(items):
        e = items[i]
        i += 1
        if len(e) < 4:
            continue
        code, p = e[:2], e[3:]
        if code[0] in "RC":
            i += 1
        res.append({"code": code.strip() or "?", "path": p})
    return res


async def diff(path: str, rel: str | None = None) -> dict:
    args = ["diff", "--no-color", "--no-ext-diff", "HEAD"]
    if rel:
        kb.safe_join(path, rel)
        args += ["--", rel]
    rc, out, err = await run(path, *args, timeout=30)
    if rc != 0 and "unknown revision" in err:      # repositório sem commits
        rc, out, err = await run(path, "diff", "--no-color", "--no-ext-diff", "--cached", timeout=30)
    trunc = len(out) > MAX_DIFF
    return {"diff": out[:MAX_DIFF], "truncated": trunc}


async def fetch(path: str) -> dict:
    rc, out, err = await run(path, "fetch", "--prune", "--no-tags", timeout=90)
    if rc != 0:
        raise GitError("fetch_failed", _explain(err))
    return await inspect(path)


async def pull_ff(path: str) -> dict:
    """Só avança por fast-forward. Divergência ou alterações conflitantes: não toca em nada e explica."""
    info = await inspect(path)
    if not info.get("is_repo"):
        raise GitError("not_repo", "A pasta não é um repositório Git.")
    if not info.get("upstream"):
        raise GitError("no_upstream", "A branch não tem upstream configurado.")
    if info["ahead"] and info["behind"]:
        raise GitError("diverged", "A base local e a remota divergiram. Resolva manualmente (merge/rebase) antes; "
                                   "o Órbita não sobrescreve trabalho de colaboradores.")
    if not info["behind"]:
        return {**info, "pulled": False}
    rc, out, err = await run(path, "merge", "--ff-only", "--no-edit", "@{u}", timeout=90)
    if rc != 0:
        raise GitError("pull_blocked", "Não foi possível avançar sem sobrescrever alterações locais: " + _explain(err))
    return {**(await inspect(path)), "pulled": True}


async def commit(path: str, rels: list[str], message: str) -> dict:
    """Commit SOMENTE dos arquivos listados. Recusa segredos, bancos e arquivos fora da base."""
    message = (message or "").strip()
    if not message or len(message) > 500:
        raise GitError("bad_message", "Mensagem de commit obrigatória (até 500 caracteres).")
    if not rels or len(rels) > 200:
        raise GitError("bad_files", "Selecione os arquivos a incluir.")
    cur = {c["path"] for c in await changes(path)}
    clean = []
    for r in rels:
        r = str(r).replace("\\", "/")
        try:
            kb.safe_join(path, r, allow_final_symlink=False)
        except kb.KBError as e:
            raise GitError("bad_path", f"{r}: {e.message}")
        if kb.FORBIDDEN_COMMIT_RE.search(r):
            raise GitError("forbidden_file", f"{r}: tipo de arquivo que nunca é versionado (segredo, banco ou log).")
        if r not in cur:
            raise GitError("not_changed", f"{r}: sem alterações.")
        fp = os.path.join(path, r)
        if os.path.isfile(fp):
            try:
                with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                    if kb.scan_secrets(f.read(kb.MAX_DOC_BYTES)):
                        raise GitError("secret_detected", f"{r}: parece conter um segredo (token/senha/chave). Remova antes.")
            except OSError:
                pass
        clean.append(r)
    rc, _, err = await run(path, "add", "--", *clean, timeout=60)
    if rc != 0:
        raise GitError("add_failed", _explain(err))
    rc, _, err = await run(path, "commit", "-m", message, "--only", "--", *clean, timeout=60)
    if rc != 0:
        raise GitError("commit_failed", _explain(err))
    rc, sha, _ = await run(path, "rev-parse", "--short", "HEAD", timeout=15)
    return {"sha": sha.strip(), **(await inspect(path))}


async def push(path: str, confirm: bool) -> dict:
    if confirm is not True:
        raise GitError("needs_confirmation", "Push exige confirmação explícita.")
    info = await inspect(path)
    if not info.get("is_repo") or not info.get("branch"):
        raise GitError("not_repo", "Sem repositório/branch para enviar.")
    if info.get("behind"):
        raise GitError("behind", "A remota tem commits novos. Faça fetch/pull antes de enviar.")
    if not info.get("upstream"):
        remote = next(iter(info.get("remotes") or {}), None)
        if not remote:
            raise GitError("no_remote", "Nenhum remote configurado.")
        args = ["push", "-u", remote, info["branch"]]
    else:
        args = ["push"]
    rc, _, err = await run(path, *args, timeout=120)
    if rc != 0:
        raise GitError("push_failed", _explain(err))
    return await inspect(path)


async def clone(url: str, dest: str, confirm: bool, *, allow_local=False) -> dict:
    """Clone mediante confirmação. `dest` precisa não existir ou estar vazio. Só https/ssh (file:// só em testes)."""
    if confirm is not True:
        raise GitError("needs_confirmation", "Clone exige confirmação explícita.")
    from .. import gitclone
    if allow_local and os.path.isdir(url):
        u = url
    else:
        try:
            u = gitclone.validate_url(url)
        except gitclone.CloneError as e:
            raise GitError(e.code, e.message)
    if not os.path.isabs(dest):
        raise GitError("bad_path", "Use um caminho de destino absoluto.")
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        raise GitError("dest_not_empty", "O destino já existe e não está vazio.")
    parent = os.path.dirname(dest.rstrip("/\\"))
    os.makedirs(parent, exist_ok=True)
    rc, _, err = await run(parent, "clone", "--", u, dest, timeout=600,
                           config=("protocol.ext.allow=never", "protocol.file.allow=" + ("always" if allow_local else "never")))
    if rc != 0:
        raise GitError("clone_failed", _explain(err))
    return await inspect(dest)


def _explain(err: str) -> str:
    e = (err or "").strip().splitlines()
    msg = " ".join(e[-3:])[:300] if e else "falha do Git"
    low = (err or "").lower()
    if "authentication" in low or "permission denied" in low or "could not read username" in low:
        return "Autenticação do Git falhou (configure gh auth login ou chave SSH). " + msg
    return msg
