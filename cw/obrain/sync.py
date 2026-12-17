"""P10.1.4 — Sincronização simplificada da base de conhecimento (sobre cw/obrain/git.py).

Fluxo de um clique: verificar estado → fetch → classificar alterações (elegíveis × excluídas) → commit SÓ dos elegíveis
(nunca `git add .`) → integrar o remoto (fast-forward; divergência vira merge e, havendo conflito, o merge fica
PENDENTE para resolução) → push (com upstream no primeiro envio) → confirmar o estado final.

Garantias: sem force push, sem reset/stash automático, sem descartar arquivos, sem tocar em alterações staged de terceiros
(`commit --only`), segredos/bancos/logs/.env nunca são enviados. Autenticação = a que o Git da máquina já tem.
"""
from __future__ import annotations

import os
import re
import time

from . import git as ogit
from . import kb
from .git import GitError, run

# Arquivos pessoais do Obsidian que não pertencem ao conhecimento compartilhado
PERSONAL_RE = re.compile(r"(^|/)\.obsidian/(workspace(-mobile)?\.json|cache|graph\.json)$", re.I)
EXTRA_FORBIDDEN_RE = re.compile(r"(\.(enc|bak|zip|7z|tar|gz|key|pem|p12|pfx)$)|(^|/)backups?/", re.I)
CONFLICT_MARK = re.compile(r"^(<{7}|={7}|>{7})( |$)", re.M)
UNMERGED = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
MAX_SIDE = 40_000
SENSITIVE = re.compile(r"\b(pre[çc]o|valor(es)?\s+do\s+contrato|contrato|proposta\s+comercial|desconto|or[çc]amento|margem|"
                       r"permiss[õo]es?|senha|token|credencia(l|is)|api[_ -]?key|chave\s+(privada|de\s+api)|pricing|price|"
                       r"contract|password|secret|salary|sal[áa]rio)\b", re.I)


def classify_code(err: str) -> str:
    low = (err or "").lower()
    if "tell me who you are" in low or "unable to auto-detect email" in low or "empty ident" in low:
        return "no_identity"
    if "authentication" in low or "could not read username" in low or "terminal prompts disabled" in low:
        return "auth_failed"
    if "permission denied" in low or "403" in low or "access denied" in low or "not allowed" in low:
        return "permission_denied"
    if "could not resolve host" in low or "unable to access" in low or "network" in low or "timed out" in low or "connection" in low:
        return "network"
    if "does not appear to be a git repository" in low or "repository not found" in low or "not found" in low:
        return "bad_remote"
    if "non-fast-forward" in low or "rejected" in low or "fetch first" in low:
        return "rejected"
    return ""


async def _unmerged(path: str) -> list[str]:
    rc, out, _ = await run(path, "diff", "--name-only", "--diff-filter=U", timeout=30)
    return [p for p in out.splitlines() if p.strip()] if rc == 0 else []


async def _merge_in_progress(path: str) -> bool:
    rc, out, _ = await run(path, "rev-parse", "-q", "--verify", "MERGE_HEAD", timeout=15)
    return rc == 0


def _reason(path: str, rel: str, code: str) -> str:
    """'' se elegível; senão o motivo da exclusão (mostrado ao usuário)."""
    if code in UNMERGED:
        return "em conflito"
    try:
        kb.safe_join(path, rel, allow_final_symlink=False)
    except kb.KBError as e:
        return f"caminho inválido ({e.message})"
    if kb.FORBIDDEN_COMMIT_RE.search(rel):
        return "tipo que nunca é versionado (segredo, banco, log ou backup)"
    if EXTRA_FORBIDDEN_RE.search(rel):
        return "backup, arquivo compactado ou chave (nunca é versionado)"
    if PERSONAL_RE.search(rel):
        return "configuração pessoal do Obsidian"
    fp = os.path.join(path, rel)
    if os.path.isfile(fp):
        try:
            if os.path.getsize(fp) > kb.MAX_DOC_BYTES * 4:
                return "arquivo grande demais para a base"
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                if kb.scan_secrets(f.read(kb.MAX_DOC_BYTES)):
                    return "parece conter um segredo (token/senha/chave)"
        except OSError:
            return "não foi possível ler"
    return ""


def suggest_message(rels: list[str]) -> str:
    if not rels:
        return "docs(brain): atualiza conhecimento e decisões dos projetos"
    tops = {r.split("/")[1] if r.startswith("projects/") and r.count("/") >= 2 else r.split("/")[0] for r in rels}
    if all("/checkpoints/" in r for r in rels):
        return "docs(brain): publica checkpoints"
    if all("/prompts/" in r or r.startswith("prompts/") for r in rels):
        return "docs(brain): atualiza prompts"
    if len(tops) == 1 and next(iter(tops)) not in ("global", ""):
        return f"docs(brain): atualiza conhecimento de {next(iter(tops))}"
    return "docs(brain): atualiza conhecimento e decisões dos projetos"


async def plan(path: str, *, do_fetch=True) -> dict:
    """Só leitura (e fetch). Nunca altera arquivos nem o repositório além de refs remotas."""
    info = await ogit.inspect(path)
    out = {"is_repo": bool(info.get("is_repo")), "path": path}
    if not info.get("is_repo"):
        out.update(state="not_repo", error=info.get("error") or ("inside_other_repo" if info.get("inside_other_repo") else ""),
                   message="A pasta ainda não é um repositório Git. Você pode usar a base só localmente ou publicá-la no GitHub.")
        return out
    fetch_error = None
    remote = next(iter((info.get("remotes") or {}).items()), (None, None))
    if do_fetch and remote[0]:
        try:
            info = await ogit.fetch(path)
        except GitError as e:
            fetch_error = {"code": classify_code(e.message) or e.code, "message": e.message}
    elif do_fetch:
        pass
    conflicts = await _unmerged(path)
    merging = await _merge_in_progress(path)
    eligible, excluded = [], []
    for c in info.get("changes", []):
        r = _reason(path, c["path"], c["code"])
        (excluded.append({"path": c["path"], "reason": r, "code": c["code"]}) if r else eligible.append(
            {"path": c["path"], "code": c["code"]}))
    state = ("conflict" if (conflicts or merging) else "no_remote" if not remote[0] else "no_upstream" if not info.get("upstream")
             else info.get("state"))
    rels = [e["path"] for e in eligible]
    out.update(branch=info.get("branch"), remote_name=remote[0], remote_url=remote[1], upstream=info.get("upstream"),
               ahead=info.get("ahead", 0), behind=info.get("behind", 0), state=state, fetch_error=fetch_error,
               eligible=eligible, excluded=excluded, conflicts=conflicts, merge_in_progress=merging,
               suggested_message=suggest_message(rels), n_changes=len(eligible) + len(excluded),
               first_push=bool(remote[0] and not info.get("upstream")), has_commits=bool(info.get("branch")) and await _has_commits(path))
    return out


async def _has_commits(path: str) -> bool:
    rc, _, _ = await run(path, "rev-parse", "-q", "--verify", "HEAD", timeout=15)
    return rc == 0


async def sync(path: str, *, files: list[str] | None, message: str | None, confirm, push: bool) -> dict:
    """Executa o fluxo completo. `files=None` = todos os elegíveis; senão tem de ser subconjunto dos elegíveis."""
    if confirm is not True:
        raise GitError("needs_confirmation", "A sincronização exige confirmação depois de ver o resumo das alterações.")
    p = await plan(path, do_fetch=True)
    steps = []
    if not p["is_repo"]:
        raise GitError("not_repo", p["message"])
    if p["state"] == "conflict":
        raise GitError("conflict_pending", "Há conflitos pendentes. Resolva-os (ou cancele a integração) antes de sincronizar.")
    if p.get("fetch_error") and p["fetch_error"]["code"] in ("auth_failed", "permission_denied", "bad_remote"):
        raise GitError(p["fetch_error"]["code"], p["fetch_error"]["message"])
    elig = [e["path"] for e in p["eligible"]]
    sel = elig if files is None else [str(f).replace("\\", "/") for f in files]
    bad = [f for f in sel if f not in elig]
    if bad:
        raise GitError("not_eligible", f"Arquivo não elegível para sincronizar: {bad[0]}")
    steps.append({"step": "verificado", "ok": True, "detail": f"{len(elig)} elegíveis, {len(p['excluded'])} excluídos"})
    if sel:
        msg = (message or "").strip() or p["suggested_message"]
        try:
            await ogit.commit(path, sel, msg)
        except GitError as e:
            raise GitError(classify_code(e.message) or e.code, e.message)
        steps.append({"step": "commit", "ok": True, "detail": f"{len(sel)} arquivo(s)"})
    info = await ogit.inspect(path)
    if info.get("upstream") and info.get("behind"):
        if not info.get("ahead"):
            await ogit.pull_ff(path)
            steps.append({"step": "receber", "ok": True, "detail": "atualizações remotas aplicadas (fast-forward)"})
        else:
            rc, _, err = await run(path, "merge", "--no-edit", "@{u}", timeout=120)
            if rc != 0:
                conf = await _unmerged(path)
                if conf:
                    steps.append({"step": "integrar", "ok": False, "detail": "conflito"})
                    return {"ok": False, "code": "conflict", "conflicts": conf, "steps": steps, "plan": await plan(path, do_fetch=False)}
                await run(path, "merge", "--abort", timeout=30)
                raise GitError("pull_blocked", "Não foi possível integrar o remoto sem sobrescrever alterações locais: " + ogit._explain(err))
            steps.append({"step": "integrar", "ok": True, "detail": "remoto integrado (merge)"})
    pushed = False
    if push:
        info = await ogit.inspect(path)
        if not (info.get("remotes") or {}):
            steps.append({"step": "enviar", "ok": False, "detail": "sem repositório remoto configurado"})
        elif info.get("upstream") and not info.get("ahead"):
            steps.append({"step": "enviar", "ok": True, "detail": "nada novo para enviar"})
        else:
            try:
                await ogit.push(path, True)
            except GitError as e:
                raise GitError(classify_code(e.message) or e.code, e.message)
            pushed = True
            steps.append({"step": "enviar", "ok": True, "detail": "enviado ao remoto"})
    final = await plan(path, do_fetch=False)
    return {"ok": True, "pushed": pushed, "steps": steps, "plan": final, "synced_at": time.time()}


async def set_remote(path: str, url: str, confirm) -> dict:
    """Adiciona o remote `origin` (só se não existir nenhum). URL https/ssh validada; nunca troca um remote existente."""
    if confirm is not True:
        raise GitError("needs_confirmation", "Confirme o repositório que receberá a base.")
    from .. import gitclone
    try:
        u = gitclone.validate_url(url)
    except gitclone.CloneError as e:
        raise GitError(e.code, e.message)
    info = await ogit.inspect(path)
    if not info.get("is_repo"):
        raise GitError("not_repo", "A pasta não é um repositório Git.")
    if info.get("remotes"):
        raise GitError("remote_exists", "Esta base já tem um repositório remoto; o Órbita não o substitui.")
    rc, _, err = await run(path, "remote", "add", "origin", u, timeout=15)
    if rc != 0:
        raise GitError("remote_failed", ogit._explain(err))
    return await plan(path, do_fetch=False)


async def init_repo(path: str, confirm) -> dict:
    """Transforma a pasta da base num repositório local (sem remote). Idempotente; não toca em arquivos."""
    if confirm is not True:
        raise GitError("needs_confirmation", "Confirme a criação do repositório Git local.")
    info = await ogit.inspect(path)
    if info.get("is_repo"):
        return await plan(path, do_fetch=False)
    if info.get("inside_other_repo"):
        raise GitError("inside_other_repo", "A pasta já está dentro de outro repositório Git.")
    rc, _, err = await run(path, "init", timeout=30)
    if rc != 0:
        raise GitError("init_failed", ogit._explain(err))
    gi = os.path.join(path, ".gitignore")
    if not os.path.exists(gi):
        with open(gi, "w", encoding="utf-8", newline="\n") as f:
            f.write(".obsidian/workspace*.json\n*.sqlite3\n*.db\n.env\n.env.*\n*.log\n*.enc\nbackups/\n")
    return await plan(path, do_fetch=False)


# ── conflitos ────────────────────────────────────────────────────────────────
async def _show(path: str, stage: int, rel: str) -> str | None:
    rc, out, _ = await run(path, "show", f":{stage}:{rel}", timeout=20)
    return out[:MAX_SIDE] if rc == 0 else None


async def conflict_files(path: str) -> list[dict]:
    res = []
    for rel in await _unmerged(path):
        try:
            kb.safe_join(path, rel, allow_final_symlink=False)
        except kb.KBError:
            continue
        work = ""
        fp = os.path.join(path, rel)
        if os.path.isfile(fp):
            with open(fp, "r", encoding="utf-8", errors="replace") as f:
                work = f.read(MAX_SIDE)
        ours, theirs, base = await _show(path, 2, rel), await _show(path, 3, rel), await _show(path, 1, rel)
        sensitive = bool(SENSITIVE.search((ours or "") + (theirs or "")))
        res.append({"path": rel, "ours": ours, "theirs": theirs, "base": base, "working": work, "sensitive": sensitive,
                    "prompt_dir": "/prompts/" in "/" + rel})
    return res


def validate_resolution(text: str) -> str:
    """'' se a resolução pode ser aplicada; senão o motivo."""
    if CONFLICT_MARK.search(text or ""):
        return "ainda há marcadores de conflito (<<<<<<<, =======, >>>>>>>)"
    if kb.scan_secrets(text or ""):
        return "o texto parece conter um segredo"
    if len(text or "") > kb.MAX_DOC_BYTES:
        return "documento grande demais"
    return ""


async def apply_resolution(path: str, resolutions: dict[str, str], confirm) -> dict:
    """Grava os textos resolvidos, marca como resolvidos e (quando não resta conflito) conclui o merge. NUNCA faz push."""
    if confirm is not True:
        raise GitError("needs_confirmation", "Revise e confirme a resolução.")
    pend = set(await _unmerged(path))
    if not pend:
        raise GitError("no_conflict", "Não há conflitos pendentes.")
    for rel, text in resolutions.items():
        if rel not in pend:
            raise GitError("not_conflicted", f"{rel}: não está em conflito.")
        why = validate_resolution(text)
        if why:
            raise GitError("bad_resolution", f"{rel}: {why}.")
    for rel, text in resolutions.items():
        fp = kb.safe_join(path, rel, allow_final_symlink=False)
        with open(fp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        rc, _, err = await run(path, "add", "--", rel, timeout=30)
        if rc != 0:
            raise GitError("add_failed", ogit._explain(err))
    left = await _unmerged(path)
    done = False
    if not left:
        rc, _, err = await run(path, "commit", "--no-edit", timeout=60)
        if rc != 0:
            raise GitError(classify_code(err) or "commit_failed", ogit._explain(err))
        done = True
    check = await structure_check(path) if done else None
    return {"ok": True, "remaining": left, "merged": done, "structure": check, "plan": await plan(path, do_fetch=False)}


async def abort_merge(path: str, confirm) -> dict:
    """Cancela a integração em andamento: volta ao estado anterior ao merge (seus commits locais ficam)."""
    if confirm is not True:
        raise GitError("needs_confirmation", "Confirme o cancelamento da integração.")
    if not await _merge_in_progress(path):
        raise GitError("no_merge", "Não há integração em andamento.")
    rc, _, err = await run(path, "merge", "--abort", timeout=30)
    if rc != 0:
        raise GitError("abort_failed", ogit._explain(err))
    return await plan(path, do_fetch=False)


async def structure_check(path: str) -> dict:
    """Valida a base após a resolução: registry válido e nenhum marcador de conflito em Markdown/JSON."""
    problems = []
    try:
        reg = kb.load_registry(path)
        problems += [str(e) for e in kb.validate_registry(reg)]
    except kb.KBError as e:
        problems.append(e.message)
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if d not in (".git", ".obsidian")]
        for fn in files:
            if fn.endswith((".md", ".json")):
                try:
                    with open(os.path.join(root, fn), "r", encoding="utf-8", errors="ignore") as f:
                        if CONFLICT_MARK.search(f.read(kb.MAX_DOC_BYTES)):
                            problems.append(f"marcador de conflito em {os.path.relpath(os.path.join(root, fn), path)}")
                except OSError:
                    pass
    return {"ok": not problems, "problems": problems[:20]}


async def history(path: str, n: int = 20) -> list[dict]:
    rc, out, _ = await run(path, "log", f"-{max(1, min(int(n), 100))}", "--format=%h%x1f%an%x1f%cI%x1f%s", timeout=30)
    res = []
    for ln in (out.splitlines() if rc == 0 else []):
        p = ln.split("\x1f")
        if len(p) == 4:
            res.append({"sha": p[0], "author": p[1], "date": p[2], "subject": p[3]})
    return res
