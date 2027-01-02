"""Rotas HTTP /api/obrain/*. Só administrador, mesma origem nas mutações. Fábrica com dependências injetadas."""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time

from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.routing import Route

from ..filebrowser import blocked_name
from . import git as ogit
from . import voice as ovoice
from .service import BrainService, ServiceError
from .store import GLOBAL_KEY


RUNS_LIMIT = 300      # P10.1.12.1: a lista traz as mais recentes + tudo que exige ação (vivas, pendentes, em análise, com falha de análise)


def build_routes(svc: BrainService, *, authed, is_admin, same_origin, projects, project_ok, norm, log=None, tab_info=lambda key: None, extra=None, tab_state=lambda key: {"state": "missing"}, tab_signals=None, close_tab=None, projects_dir=None, open_tab_for_sid=None, open_session=None):
    """projects() -> [{path, name}] conhecidos; project_ok(path) -> bool (pertence ao Órbita/pastas permitidas)."""

    def guard(mutate=False, raw=False):
        def deco(fn):
            async def inner(request):
                if not authed(request):
                    return JSONResponse({"error": "forbidden"}, status_code=403)
                if not is_admin(request):
                    return JSONResponse({"error": "Apenas o administrador do Órbita usa o Órbita Brain.", "code": "admin_only"},
                                        status_code=403)
                body = {}
                if mutate:
                    if not same_origin(request):
                        return JSONResponse({"error": "origem inválida"}, status_code=403)
                    if not raw:
                        try:
                            body = await request.json()
                        except Exception:
                            body = {}
                        if not isinstance(body, dict):
                            return JSONResponse({"error": "JSON inválido"}, status_code=400)
                try:
                    return await fn(request, body)
                except ServiceError as e:
                    return JSONResponse({"ok": False, "error": e.message, "code": e.code, **e.extra}, status_code=e.status)
                except ogit.GitError as e:
                    return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=400)
                except Exception:
                    if log:
                        log.exception("obrain: erro em %s", request.url.path)
                    return JSONResponse({"ok": False, "error": "erro interno", "code": "internal_error"}, status_code=500)
            return inner
        return deco

    def secret(rel):
        """P10.1.43: mesmo filtro de nomes do modo Arquivos. MENSAGENS.md e documento da propria base: continua visivel ao dono."""
        parts = [p for p in re.split(r"[\\/]+", str(rel or "")) if p]
        if ".git" in parts or ".." in parts:      # a base ja recusa (400), exista ou nao
            return False
        return any(blocked_name(p) for p in parts if p.upper() != "MENSAGENS.MD")

    def pkey(v):
        """'global' -> chave global; caminho -> chave normalizada, só se o projeto for conhecido/permitido."""
        if v in ("global", GLOBAL_KEY):
            return GLOBAL_KEY
        if not isinstance(v, str) or not v or not (project_ok(v) or svc.registry_has(v)):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        return norm(v)

    def q(request, k, default=""):
        return request.query_params.get(k, default)

    t = asyncio.to_thread

    def extra_projects():
        return extra() if extra else []

    @guard()
    async def cfg_get(request, _):
        c = svc.load_cfg()
        open_list = projects()                                   # só abas abertas: barato, sem disco
        open_now = {norm(p["path"]) for p in open_list}
        # histórico de sessões (varre metadados e confere pastas): SEMPRE fora do event loop
        known = await t(lambda: svc.sync_projects(open_list + list(extra_projects())))
        assoc = c["associations"]
        active = await t(svc.store.active_project_keys)
        used = await t(svc.store.last_used_by_project)

        def row(e):
            av = os.path.isdir(e["path"])
            return {"path": e["path"], "name": e["name"], "key": e["key"], "aliases": e.get("aliases", []), "association": assoc.get(e["key"]), "available": av,
                    "open_tab": e["key"] in open_now or any(a in open_now for a in e.get("aliases", [])), "active": e["key"] in active,
                    "last_seen": e.get("last_seen"), "last_used": used.get(e["key"])}
        rows = await t(lambda: [row(e) for e in known])
        rows.sort(key=lambda r: r["name"].lower())
        return JSONResponse({
            "bases": c["bases"], "global_base_id": c["global_base_id"], "default_base_id": c.get("default_base_id", ""), "scopes": ["personal", "corporate", "project"],
            "engines": svc.engines.describe(c["engines_allowed"]), "default_engine": c["default_engine"],
            "projects": rows, "global_active": GLOBAL_KEY in active,
            "instructions": svc.instructions(), "data_dir": svc.dir})

    @guard(True)
    async def base_add(request, b):
        return JSONResponse({"ok": True, **await t(svc.add_base, b.get("path"), b.get("name", ""), b.get("scope", "personal"),
                                                    bool(b.get("init")))})

    @guard(True)
    async def base_clone(request, b):
        r = await svc.clone_base(b.get("url"), b.get("dest"), b.get("confirm"), b.get("name", ""), b.get("scope", "corporate"))
        return JSONResponse({"ok": True, **r})

    @guard(True)
    async def base_remove(request, b):
        await t(svc.remove_base, b.get("id"))
        return JSONResponse({"ok": True})

    @guard(True)
    async def base_global(request, b):
        await t(svc.set_global_base, b.get("id") or "")
        return JSONResponse({"ok": True})

    @guard(True)
    async def engines_set(request, b):
        await t(svc.set_engines, b.get("allowed") or [], b.get("default") or "")
        return JSONResponse({"ok": True})

    # ── P10.1.11 — acesso de leitura a arquivos e entre projetos (somente configuração; o cliente NUNCA navega o disco) ──────────
    @guard()
    async def access_get(request, _):
        pk = q(request, "project")
        return JSONResponse({"ok": True, **(await t(svc.access_state, pkey(pk) if pk else None))})

    @guard(True)
    async def access_enable(request, b):
        await t(svc.access_set_enabled, bool(b.get("enabled")))
        return JSONResponse({"ok": True})

    @guard(True)
    async def access_root_add(request, b):
        projects_ = [pkey(x) for x in (b.get("projects") or [])[:50]] if isinstance(b.get("projects"), list) else []
        r = await t(svc.access_add_root, b.get("path"), b.get("label") or "", projects_)
        return JSONResponse({"ok": True, "root": {k: r[k] for k in ("id", "label", "path", "projects")}})

    @guard(True)
    async def access_root_del(request, b):
        await t(svc.access_remove_root, str(b.get("id") or ""))
        return JSONResponse({"ok": True})

    @guard(True)
    async def access_cross(request, b):
        req = pkey(b.get("project"))
        tg = b.get("targets") or []
        tg = ["*"] if tg == ["*"] else [norm(x) for x in tg if isinstance(x, str)]
        await t(svc.access_set_cross, req, tg)
        return JSONResponse({"ok": True})

    @guard(True)
    async def access_restrict(request, b):
        await t(svc.access_set_restricted, pkey(b.get("project")), bool(b.get("restricted")))
        return JSONResponse({"ok": True})

    @guard(True)
    async def access_aliases(request, b):
        await t(svc.access_set_aliases, pkey(b.get("project")), b.get("aliases") or [])
        return JSONResponse({"ok": True})

    @guard()
    async def access_audit(request, _):
        return JSONResponse({"ok": True, "items": await t(svc.access_audit, int(q(request, "limit", "100") or 100))})

    @guard(True)
    async def associate(request, b):
        path = b.get("project_path")
        if not isinstance(path, str) or not project_ok(path):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        if b.get("base_id") in (None, "") :
            await t(svc.dissociate, path)
            return JSONResponse({"ok": True, "removed": True})
        made = await t(svc.associate, path, b.get("base_id"), b.get("project_id") or "", use_global=b.get("use_global", True),
                       create=b.get("create", True), title=b.get("title", ""))
        return JSONResponse({"ok": True, **(made or {})})

    @guard(True)
    async def rekey(request, b):
        old, new = b.get("old_path"), b.get("new_path")
        if not all(isinstance(x, str) and x for x in (old, new)) or not project_ok(new):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        return JSONResponse({"ok": True, **await t(svc.rekey_project, old, new)})

    # ── conhecimento ──
    @guard()
    async def kb_tree(request, _):
        d = await t(svc.kb_tree, q(request, "base"))
        keep = lambda docs: [x for x in docs if not secret(x["rel"])]
        d.update({k: keep(d[k]) for k in ("global", "playbooks")})
        d["projects"] = {pid: keep(docs) for pid, docs in d["projects"].items()}
        return JSONResponse({"ok": True, **d})

    @guard()
    async def kb_doc_get(request, _):
        if secret(q(request, "rel")):
            raise ServiceError("not_found", "Não é um arquivo.", 404)
        return JSONResponse({"ok": True, **await t(svc.kb_read, q(request, "base"), q(request, "rel"))})

    @guard(True)
    async def kb_doc_put(request, b):
        return JSONResponse({"ok": True, **await t(svc.kb_write, b.get("base"), b.get("rel"), b.get("text"))})

    @guard(True)
    async def kb_import(request, b):
        return JSONResponse({"ok": True, **await t(svc.kb_import, b.get("base"), b.get("project_id"), b.get("filename"), b.get("text"))})

    @guard(True)
    async def promo_request(request, b):
        return JSONResponse({"ok": True, "promotion": await t(svc.promotion_request, pkey(b.get("project")), b.get("base"), b.get("rel") or "")})

    @guard()
    async def promo_list(request, _):
        return JSONResponse({"promotions": await t(svc.store.list_promotions, q(request, "status") or None)})

    @guard(True)
    async def promo_approve(request, b):
        return JSONResponse({"ok": True, **await t(svc.promotion_approve, b.get("id"), b.get("text"), b.get("confirm"))})

    @guard(True)
    async def promo_reject(request, b):
        await t(svc.store.resolve_promotion, b.get("id"), "rejected")
        return JSONResponse({"ok": True})

    # ── git ──
    async def base_dir(request, b=None):
        bid = (b or {}).get("base") or q(request, "base")
        return await t(svc.base_path, bid)

    @guard()
    async def git_status(request, _):
        return JSONResponse({"ok": True, **await ogit.inspect(await base_dir(request))})

    @guard()
    async def git_diff(request, _):
        return JSONResponse({"ok": True, **await ogit.diff(await base_dir(request), q(request, "rel") or None)})

    @guard(True)
    async def git_fetch(request, b):
        return JSONResponse({"ok": True, **await ogit.fetch(await base_dir(request, b))})

    @guard(True)
    async def git_pull(request, b):
        return JSONResponse({"ok": True, **await ogit.pull_ff(await base_dir(request, b))})

    @guard(True)
    async def git_commit(request, b):
        if b.get("confirm") is not True:
            raise ServiceError("needs_confirmation", "Commit exige revisão e confirmação explícitas.")
        return JSONResponse({"ok": True, **await ogit.commit(await base_dir(request, b), b.get("files") or [], b.get("message"))})

    @guard(True)
    async def git_push(request, b):
        return JSONResponse({"ok": True, **await ogit.push(await base_dir(request, b), b.get("confirm"))})

    # ── conversa ──
    @guard()
    async def conv_open(request, _):
        key = pkey(q(request, "project"))
        name = next((p["name"] for p in projects() if norm(p["path"]) == key), "")
        return JSONResponse({"ok": True, **await t(svc.open_conversation, key, name)})

    @guard()
    async def messages(request, _):
        return JSONResponse({"messages": await t(svc.store.messages, q(request, "conv"), limit=int(q(request, "limit", "200") or 200),
                                                 before_seq=int(q(request, "before", "0") or 0) or None)})

    @guard(True)
    async def send(request, b):
        """Inicia a execução e DEVOLVE NA HORA (a resposta chega por eventos/polling). Mesmo client_msg_id = mesmo envio."""
        r = await svc.start_run(b.get("conv_id"), b.get("text") if not b.get("retry_message_id") else "", engine_id=b.get("engine"),
                                retry_message_id=b.get("retry_message_id"), client_msg_id=b.get("client_msg_id"),
                                wait=b.get("wait") is True, attachment_ids=_idlist(b.get("attachment_ids")),
                                reuse_ids=_idlist(b.get("reuse_attachment_ids")))
        return JSONResponse(r, status_code=200)

    # ── anexos (P10.1.6) ──
    def _idlist(v):
        if v is None:
            return []
        if not isinstance(v, list) or any(not isinstance(x, str) or len(x) > 60 for x in v):
            raise ServiceError("bad_attachments", "Lista de anexos inválida.")
        return v

    async def _conv_ok(conv_id):
        cv = await t(svc.store.get_conversation, conv_id or "")
        if not cv:
            raise ServiceError("no_conv", "Conversa inexistente.", 404)
        if cv["project_key"] != GLOBAL_KEY and not project_ok(cv["project_key"]):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        return cv

    async def _att_row(aid):
        row = await t(svc.get_att, aid)
        if row["project_key"] != GLOBAL_KEY and not project_ok(row["project_key"]):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        return row

    async def _att_read_row(aid):
        """Leitura/download: anexo com nome sensivel responde como inexistente (remover continua possivel)."""
        row = await _att_row(aid)
        if secret(row["name"]):
            raise ServiceError("not_found", "Anexo inexistente.", 404)
        return row

    @guard(True, raw=True)
    async def att_upload(request, _):
        """Corpo = bytes do arquivo (octet-stream, em fluxo). Nome em ?name=; conversa em ?conv=. Progresso/cancelamento: XHR no cliente."""
        cv = await _conv_ok(q(request, "conv"))
        cl = request.headers.get("content-length")
        r = await svc.upload_attachment(cv["id"], q(request, "name"), request.headers.get("x-file-type", ""), request.stream(),
                                        int(cl) if cl and cl.isdigit() else None, request.is_disconnected, q(request, "uid") or None)
        return JSONResponse({"ok": True, "attachment": r})

    @guard(True)
    async def att_cancel(request, b):
        cv = await _conv_ok(b.get("conv_id"))
        return JSONResponse({"ok": True, **await svc.cancel_upload(cv["id"], b.get("upload_id"))})

    # ── P10.1.13: ditado (áudio -> rascunho). Nunca envia; não guarda áudio; sem log de conteúdo ──
    def vsvc():
        return ovoice.get_service(svc.dir)

    def _verr(e):
        return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=e.status)

    @guard()
    async def voice_status(request, _):
        return JSONResponse({"ok": True, **vsvc().status()})

    @guard(True)
    async def voice_config(request, b):
        try:
            return JSONResponse({"ok": True, "config": vsvc().set_config(b.get("engine"), b.get("openai_consent"), b.get("whisper_python"), b.get("groq_consent"), **{k: b[k] for k in ("language", "temperature", "context", "groq_model") if k in b})})
        except ovoice.VoiceError as e:
            return _verr(e)

    @guard(True, raw=True)
    async def voice_transcribe(request, _):
        """Corpo = bytes do áudio. ?conv=&uid=&lang=pt&normalize=1. Só devolve texto; o envio é sempre manual."""
        cv = await _conv_ok(q(request, "conv"))
        cl = request.headers.get("content-length")
        lang = q(request, "lang") or ""          # vazio = idioma salvo nos ajustes
        if lang and not (2 <= len(lang) <= 8 and lang.replace("-", "").isalpha()):
            lang = ""
        try:
            r = await vsvc().transcribe(cv["id"], q(request, "uid") or None, request.stream(), int(cl) if cl and cl.isdigit() else None,
                                        request.is_disconnected, lang, q(request, "normalize") != "0")
        except ovoice.VoiceError as e:
            return _verr(e)
        except asyncio.CancelledError:
            return JSONResponse({"ok": False, "error": "cancelado", "code": "cancelled"}, status_code=499)
        return JSONResponse(r, headers={"Cache-Control": "no-store"})

    @guard(True)
    async def voice_cancel(request, b):
        cv = await _conv_ok(b.get("conv_id"))
        return JSONResponse({"ok": True, **vsvc().cancel(cv["id"], b.get("uid"))})

    @guard()
    async def att_pending(request, _):
        cv = await _conv_ok(q(request, "conv"))
        return JSONResponse({"ok": True, "attachments": await t(svc.store.pending_attachments, cv["id"])})

    @guard()
    async def att_list(request, _):
        key = pkey(q(request, "project"))
        rows = await t(svc.list_project_attachments, key, q(request, "q"))
        return JSONResponse({"ok": True, "attachments": [a for a in rows if not secret(a["name"])]})

    @guard(True)
    async def att_delete(request, b):
        cv = await _conv_ok(b.get("conv_id"))
        return JSONResponse({"ok": True, **await t(svc.delete_pending_attachment, cv["id"], b.get("id"))})

    @guard()
    async def att_info(request, _):
        row = await _att_read_row(q(request, "id"))
        return JSONResponse({"ok": True, "attachment": svc.store._att_pub(row)})

    @guard()
    async def att_file(request, _):
        row = await _att_read_row(q(request, "id"))
        path, row = await t(svc.attachment_file, row["id"])
        from . import attachments as A
        inline = q(request, "inline") == "1" and (row["ext"] in A.IMAGE_NATIVE or row["ext"] == "pdf")
        hdr = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
               "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src 'self' data:" + ("" if row["ext"] == "pdf" else "; sandbox"),
               "Cross-Origin-Resource-Policy": "same-origin"}
        mime = row["mime"] if inline else "application/octet-stream"
        return FileResponse(path, media_type=mime, filename=row["name"], content_disposition_type="inline" if inline else "attachment", headers=hdr)

    @guard()
    async def att_thumb(request, _):
        row = await _att_read_row(q(request, "id"))
        path = await t(svc.attachment_thumb, row["id"])
        return FileResponse(path, media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600",
                                                                    "Cross-Origin-Resource-Policy": "same-origin"})

    @guard()
    async def att_text(request, _):
        row = await _att_read_row(q(request, "id"))
        return JSONResponse({"ok": True, **await t(svc.attachment_text, row["id"])})

    @guard(True)
    async def att_action(request, b):
        row = await _att_row(b.get("id"))
        return JSONResponse({"ok": True, **await t(svc.attachment_action, row["id"], b.get("action"), confirm=b.get("confirm") is True,
                                                    confirm_share=b.get("confirm_share") is True)})

    @guard()
    async def att_zip(request, _):
        row = await _att_read_row(q(request, "id"))
        d = await t(svc.zip_manifest, row["id"])
        d["entries"] = [e for e in d["entries"] if not secret(e["path"])]
        return JSONResponse({"ok": True, **d})

    @guard()
    async def att_verify(request, _):
        return JSONResponse({"ok": True, **await t(svc.verify_attachments)})

    @guard(True)
    async def cancel(request, b):
        return JSONResponse({"ok": True, "cancelled": await svc.cancel_run(b.get("conv_id"))})

    @guard()
    async def run_state(request, _):
        cid = q(request, "conv")
        cv = await t(svc.store.get_conversation, cid)
        if not cv:
            raise ServiceError("no_conv", "Conversa inexistente.", 404)
        after = int(q(request, "after_seq", "0") or 0)
        return JSONResponse({"ok": True, "run": await t(svc.store.running_run, cid), "session": await t(svc.session_info, cid),
                             "messages": await t(svc.store.messages_since, cid, after),
                             "last_seq": await t(svc.store.last_seq, cid)})

    @guard(True)
    async def session_restart(request, b):      # P10.1.34
        return JSONResponse(await svc.restart_brain_session(b.get("conv_id"), expected_session_id=b.get("expected_session_id") or None, force=bool(b.get("force"))))

    @guard()
    async def diagnostic(request, _):      # P10.1.34: texto do diagnóstico (já redigido, sem conteúdo de conversa) para "Copiar diagnóstico"
        cid, code = q(request, "conv"), q(request, "code")
        d = await t(svc.store.get_diagnostic_by_code, cid, code) if code else await t(svc.store.get_diagnostic, cid, q(request, "id"))
        if not d:
            raise ServiceError("not_found", "Diagnóstico não encontrado.", 404)
        return JSONResponse({"ok": True, "code": d["code"], "text": d["text"], "created_at": d["created_at"]})

    @guard()
    async def ck_list(request, _):
        return JSONResponse({"checkpoints": await t(svc.list_checkpoints, q(request, "conv")), "session": await t(svc.session_info, q(request, "conv"))})

    @guard(True)
    async def ck_create(request, b):
        return JSONResponse({"ok": True, "checkpoint": await svc.create_checkpoint(b.get("conv_id"))})

    @guard(True)
    async def ck_update(request, b):
        return JSONResponse({"ok": True, "checkpoint": await t(svc.update_checkpoint, b.get("conv_id"), b.get("id"), text=b.get("text"),
                                                                status=b.get("status"))})

    @guard(True)
    async def ck_publish(request, b):
        return JSONResponse({"ok": True, **await t(svc.publish_checkpoint, b.get("conv_id"), b.get("id"))})

    @guard()
    async def instr_get(request, _):
        return JSONResponse({"ok": True, **svc.instructions()})

    @guard(True)
    async def instr_set(request, b):
        scope = b.get("scope")
        if scope not in ("global", "personal", "project"):
            raise ServiceError("bad_scope", "Escopo inválido.")
        await t(svc.set_instructions, scope, b.get("text") or "", pkey(b.get("project")) if scope == "project" else None)
        return JSONResponse({"ok": True})

    @guard(True)
    async def kb_inspect(request, b):
        return JSONResponse({"ok": True, **await svc.kb_inspect(b.get("path"))})

    @guard(True)
    async def kb_upgrade(request, b):
        return JSONResponse({"ok": True, **await t(svc.kb_upgrade, b.get("base"), b.get("confirm"))})

    @guard(True)
    async def backup_enc(request, b):
        return JSONResponse({"ok": True, **await t(svc.backup_encrypted, b.get("password"))})

    @guard(True)
    async def restore_enc(request, b):
        return JSONResponse({"ok": True, **await t(svc.restore_encrypted, b.get("name"), b.get("password"), b.get("confirm"))})

    @guard(True)
    async def conv_engine(request, b):
        c = svc.load_cfg()
        if b.get("engine") not in c["engines_allowed"]:
            raise ServiceError("engine_not_allowed", "Motor não autorizado.", 403)
        await t(svc.store.set_conversation_engine, b.get("conv_id"), b["engine"])
        return JSONResponse({"ok": True})

    @guard()
    async def ctx_preview(request, _):
        return JSONResponse({"ok": True, **await t(svc.preview_context, pkey(q(request, "project")), q(request, "q"))})

    @guard()
    async def search(request, _):
        pk = q(request, "project")
        return JSONResponse({"results": await t(svc.store.search, q(request, "q"), pkey(pk) if pk else None)})

    # ── memória ──
    @guard()
    async def mem_list(request, _):
        return JSONResponse({"items": await t(svc.store.list_memory, pkey(q(request, "project")), kind=q(request, "kind") or None,
                                              status=q(request, "status") or None)})

    @guard(True)
    async def mem_add(request, b):
        from .service import _wrap
        return JSONResponse({"ok": True, "item": await t(_wrap, svc.store.add_memory, pkey(b.get("project")), b.get("kind"), b.get("text"),
                                                         status=b.get("status", "active"))})

    @guard(True)
    async def mem_update(request, b):
        from .service import _wrap
        return JSONResponse({"ok": True, "item": await t(_wrap, svc.store.update_memory, b.get("id"), text=b.get("text"), kind=b.get("kind"),
                                                         status=b.get("status"), confirm_fact=b.get("confirm_fact") is True)})

    @guard(True)
    async def mem_delete(request, b):
        from .service import _wrap
        await t(_wrap, svc.store.delete_memory, b.get("id"))
        return JSONResponse({"ok": True})

    # mensagens (P10.1.27): o caminho do MENSAGENS.md vem sempre da associação do projeto, nunca do cliente
    @guard()
    async def msgs_list(request, _):
        key = pkey(q(request, "project"))
        return JSONResponse({"ok": True, **await t(svc.msg_list, key, q(request, "q"), q(request, "status"), q(request, "to"), q(request, "subject"), q(request, "kind"), q(request, "role"))})

    @guard(True)
    async def msgs_create(request, b):
        return JSONResponse({"ok": True, "message": await t(svc.msg_create, pkey(b.get("project")), b)})

    @guard(True)
    async def msgs_delete(request, b):
        return JSONResponse({"ok": True, **await t(svc.msg_delete, pkey(b.get("project")), str(b.get("id") or ""), b.get("confirm"), b.get("rev"))})

    @guard(True)
    async def msgs_lookup(request, b):
        return JSONResponse({"ok": True, **await t(svc.msg_lookup, pkey(b.get("project")), b)})

    @guard(True)
    async def msgs_update(request, b):
        return JSONResponse({"ok": True, "message": await t(svc.msg_update, pkey(b.get("project")), str(b.get("id") or ""), b, b.get("rev"))})

    @guard(True)
    async def msgs_action(request, b):
        return JSONResponse({"ok": True, "message": await t(svc.msg_action, pkey(b.get("project")), str(b.get("id") or ""), str(b.get("action") or ""), b, b.get("rev"))})

    @guard(True)
    async def msgs_reply(request, b):
        return JSONResponse({"ok": True, "message": await t(svc.msg_reply, pkey(b.get("project")), str(b.get("id") or ""), b, b.get("rev"))})

    # ── prompts ──
    @guard()
    async def prompts_list(request, _):
        key = pkey(q(request, "project"))
        one = q(request, "code")
        if one:                                                      # P10.1.12.1: detalhe de UM prompt (antes: lista inteira só para achar um)
            p = await t(svc.store.get_prompt, key, one)
            return JSONResponse({"prompts": [p] if p else [], "conflicts": [], "next": None, "single": True})
        if any(q(request, k) for k in ("limit", "cursor", "q", "status")):
            # P10.1.12.2: lista PAGINADA (cursor opaco, ordem natural dos códigos, busca/filtro no projeto inteiro). Contrato aditivo:
            # `prompts` (= `items`) continua existindo; sem nenhum destes parâmetros a resposta é a de sempre (lista completa).
            from .service import _wrap
            pg = await svc.read_heavy(_wrap, svc.store.list_prompts_page, key, limit=q(request, "limit") or None, cursor=q(request, "cursor") or None,
                                      q=q(request, "q") or None, status=q(request, "status") or None)
            first = not q(request, "cursor")
            return JSONResponse({"ok": True, **pg, "prompts": pg["items"], "light": True, "paged": True,
                                 "conflicts": (await t(svc.prompt_conflicts, key)) if first else [],      # leitura da base: só na 1ª página
                                 "next": await t(svc.store.next_prompt_code, key)})
        return JSONResponse({"prompts": await svc.read_heavy(svc.store.list_prompts, key, q(request, "light") == "1"), "light": q(request, "light") == "1", "conflicts": await t(svc.prompt_conflicts, key),
                             "next": await t(svc.store.next_prompt_code, key)})

    @guard(True)
    async def prompt_create(request, b):
        p = await t(svc.create_prompt, pkey(b.get("project")), b.get("objective"), b.get("body"), code=b.get("code") or None,
                    parent=b.get("parent") or None, status=b.get("status", "draft"), dependencies=b.get("dependencies", ""),
                    source_msg=b.get("source_msg"), title=b.get("title") or "")
        return JSONResponse({"ok": True, "prompt": p})

    @guard(True)
    async def prompt_update(request, b):
        from .service import _wrap
        fields = {k: b[k] for k in ("objective", "body", "status", "dependencies", "decisions", "report", "commits", "pending", "title") if k in b}
        p = await t(_wrap, svc.store.update_prompt, pkey(b.get("project")), b.get("code"), b.get("rev"), **fields)
        reg = await t(svc.register_prompt, pkey(b.get("project")), b.get("code"))
        return JSONResponse({"ok": True, "prompt": p, "registered": bool(reg.get("registered"))})

    @guard(True)
    async def prompt_archive(request, b):
        from .service import _wrap
        p = await t(_wrap, svc.store.set_prompt_archived, pkey(b.get("project")), str(b.get("code") or ""), b.get("archived") is True)
        return JSONResponse({"ok": True, "prompt": p})

    @guard(True)
    async def prompt_publish(request, b):
        return JSONResponse({"ok": True, **await t(lambda: svc.publish_prompt(pkey(b.get("project")), b.get("code"),
                                                                              overwrite=b.get("overwrite") is True))})


    # ── P10.1.7: instruções, projetos, execução de prompts ──
    @guard()
    async def instr2_get(request, _):
        return JSONResponse({"ok": True, **await t(svc.instr_get, pkey(q(request, "project", "global")), q(request, "scope", "global"))})

    @guard(True)
    async def instr2_save(request, b):
        return JSONResponse({"ok": True, **await t(svc.instr_save, pkey(b.get("project", "global")), b.get("scope"), b.get("text"), b.get("sha"),
                                                                  b.get("confirm") is True)})

    @guard(True)
    async def instr2_migrate(request, b):
        return JSONResponse({"ok": True, **await t(svc.instr_migrate, pkey(b.get("project", "global")), b.get("scope"))})

    @guard()
    async def instr_effective(request, _):
        return JSONResponse({"ok": True, **await t(svc.instr_effective, pkey(q(request, "project", "global")))})

    @guard()
    async def instr_export(request, _):
        e = await t(svc.instr_export, pkey(q(request, "project", "global")), q(request, "scope", "personal"))
        return PlainTextResponse(e["text"], media_type="text/markdown; charset=utf-8",
                                 headers={"Content-Disposition": f'attachment; filename="{e["filename"]}"'})

    @guard()
    async def prompt_versions(request, _):
        return JSONResponse({"ok": True, "versions": await t(svc.store.prompt_versions, pkey(q(request, "project")), q(request, "code"))})

    @guard()
    async def instr_template(request, _):
        from .ui_service import TEMPLATE
        return JSONResponse({"ok": True, "text": TEMPLATE})

    @guard(True)
    async def project_locate(request, b):
        return JSONResponse({"ok": True, **await t(svc.locate_project, pkey(b.get("project")), b.get("path"), path_ok=project_ok)})

    @guard(True)
    async def exec_prepare(request, b):
        r = await t(lambda: svc.exec_prepare(pkey(b.get("project")), b.get("code"), text=b.get("text"), force_new=b.get("force_new") is True,
                                             source_msg=b.get("source_msg"), path_ok=project_ok, return_mode=b.get("return_mode"),
                                             auto_analyze=(b.get("auto_analyze") if isinstance(b.get("auto_analyze"), bool) else None),
                                             save_pref=b.get("save_pref") is True))
        return JSONResponse({"ok": True, **r})

    @guard(True)
    async def exec_opened(request, b):
        run = await t(svc.store.get_prompt_run, b.get("run_id") or "")
        info = tab_info(str(b.get("tab_key") or "")) if run else None
        from .exec_loop import public_run
        return JSONResponse({"ok": True, "run": await t(svc.run_view, await t(svc.exec_opened, b.get("run_id") or "", str(b.get("tab_key") or ""), info))})

    @guard(True)
    async def exec_sent(request, b):
        from .exec_loop import public_run
        return JSONResponse({"ok": True, "run": await t(svc.run_view, await t(svc.exec_sent, b.get("run_id") or "", str(b.get("msg_id") or "")[:64]))})

    @guard(True)
    async def exec_fail(request, b):
        from .exec_loop import public_run
        return JSONResponse({"ok": True, "run": await t(svc.run_view, await t(svc.exec_fail, b.get("run_id") or "", b.get("state") or "failed", b.get("error") or ""))})

    @guard(True)
    async def exec_retry(request, b):                  # P10.1.45: "Tentar de novo" (não duplica; o envio continua sendo do cliente)
        r = await t(lambda: svc.exec_retry(b.get("run_id") or ""))
        return JSONResponse({"ok": True, **r})

    # ── P10.1.20: instruções de continuidade para abas existentes (nunca enviam sozinhas; o envio é do cliente, após o clique) ──
    @guard(True)
    async def followup_lookup(request, b):
        r = await t(lambda: svc.followup_lookup(pkey(b.get("project")), code=b.get("code") or None, run_id=b.get("run_id") or None,
                                                source_msg=str(b.get("source_msg") or "")[:64] or None, tab_state=tab_state))
        return JSONResponse({"ok": True, **r})

    @guard(True)
    async def followup_prepare(request, b):
        r = await t(lambda: svc.followup_prepare(pkey(b.get("project")), b.get("text"), code=b.get("code") or None, run_id=b.get("run_id") or None,
                                                 source_msg=str(b.get("source_msg") or "")[:64] or None, tab_state=tab_state))
        return JSONResponse({"ok": True, **r})

    # ── P10.1.52: dispensar/restaurar continuação vale em todos os aparelhos ──
    @guard()
    async def followup_dismissed_get(request, _):
        return JSONResponse({"ok": True, "keys": await t(svc.store.followup_dismissed, pkey(q(request, "project")))})

    @guard(True)
    async def followup_dismissed_set(request, b):
        from .service import ServiceError
        key, origin = pkey(b.get("project")), str(b.get("key") or "")[:64]
        if not origin:
            raise ServiceError("empty", "Continuação não informada.")
        keys = await t(svc.store.set_followup_dismissed, key, origin, b.get("dismissed") is True)
        svc.emit({"type": "obrain", "event": "followup_dismissed", "project": key})      # as outras janelas/aparelhos releem
        return JSONResponse({"ok": True, "keys": keys})

    # ── P10.1.32: sugestão de encerramento de sessões concluídas (nunca fecha sozinho; fechar = clique do usuário) ──
    sigs = tab_signals or (lambda k: {"open": False})

    @guard()
    async def wrap_list(request, _):
        return JSONResponse({"ok": True, **await t(svc.wrap_list, pkey(q(request, "project")), sigs, tab_state)})

    @guard(True)
    async def wrap_dismiss(request, b):
        return JSONResponse({"ok": True, **await t(svc.wrap_dismiss, pkey(b.get("project")), str(b.get("run_id") or "")[:40])})

    @guard(True)
    async def wrap_recheck(request, b):
        return JSONResponse({"ok": True, **await t(svc.wrap_recheck, pkey(b.get("project")), str(b.get("run_id") or "")[:40], sigs, tab_state)})

    @guard(True)
    async def wrap_close(request, b):
        if not close_tab:
            raise ServiceError("unavailable", "Fechamento de aba indisponível.", 501)
        return JSONResponse({"ok": True, **await svc.wrap_close(pkey(b.get("project")), b.get("run_ids") if isinstance(b.get("run_ids"), list) else [b.get("run_id")], close_tab, sigs, tab_state)})

    @guard()
    async def wrap_pref_get(request, _):
        return JSONResponse({"ok": True, "pref": svc.wrap_pref_get()})

    @guard(True)
    async def wrap_pref_set(request, b):
        return JSONResponse({"ok": True, "pref": await t(svc.wrap_pref_set, b.get("mode"))})

    # ── P10.1.20.1: orquestração (inventário, perguntas, decisões, dependências). Alvo SEMPRE revalidado no backend. ──
    svc.set_session_env(tab_state=tab_state, tab_signals=tab_signals, tab_info=tab_info, close_tab=close_tab, projects_dir=projects_dir,
                        open_tab_for_sid=open_tab_for_sid, open_session=open_session)      # P10.1.33 (também define tab_state_fn no serviço REAL, não no proxy)

    @guard()
    async def orch_inventory(request, _):
        return JSONResponse({"ok": True, **await t(svc.orch_inventory, pkey(q(request, "project")), tab_state)})

    @guard(True)
    async def orch_config(request, b):
        return JSONResponse({"ok": True, "cfg": await t(lambda: svc.orch_config(pkey(b.get("project")), b.get("cfg") if isinstance(b.get("cfg"), dict) else None,
                                                                              authorize_minutes=b.get("authorize_minutes")))})

    @guard(True)
    async def orch_decide(request, b):
        return JSONResponse({"ok": True, "decision": await t(svc.orch_decide, pkey(b.get("project")), str(b.get("question_id") or "")[:40], tab_state)})

    @guard(True)
    async def orch_apply(request, b):
        # o ator vem da ROTA (usuário clicou) ou do modo automático explícito; nunca de texto de agente
        actor = "auto" if b.get("auto") is True else "user"
        return JSONResponse({"ok": True, "decision": await t(lambda: svc.orch_apply(pkey(b.get("project")), str(b.get("decision_id") or "")[:40], actor=actor,
                                                                                   text=b.get("text") if isinstance(b.get("text"), str) else None, tab_state=tab_state))})

    @guard(True)
    async def orch_dismiss(request, b):
        return JSONResponse({"ok": True, "decision": await t(svc.orch_dismiss, pkey(b.get("project")), str(b.get("decision_id") or "")[:40])})

    @guard(True)
    async def orch_dep(request, b):
        return JSONResponse({"ok": True, **await t(lambda: svc.orch_dep_set(pkey(b.get("project")), b.get("code"), b.get("on"), b.get("status") or "confirmed", remove=bool(b.get("remove"))))})

    @guard(True)
    async def orch_validate(request, b):
        return JSONResponse({"ok": True, **await t(svc.orch_validate, pkey(b.get("project")), b.get("code"), b.get("value") is not False)})

    @guard(True)
    async def orch_close(request, b):
        actor = "auto" if b.get("auto") is True else "user"
        return JSONResponse({"ok": True, **await t(lambda: svc.orch_close(pkey(b.get("project")), b.get("code"), actor=actor, tab_state=tab_state))})

    @guard()
    async def orch_parallel(request, _):
        return JSONResponse({"ok": True, **await t(svc.orch_parallel_suggest, pkey(q(request, "project")))})

    @guard(True)
    async def orch_parallel_auth(request, b):
        return JSONResponse({"ok": True, **await t(svc.orch_parallel_authorize, pkey(b.get("project")), b.get("codes"))})

    def _fill_sid(run):
        """O id da sessão Claude só existe depois da 1ª resposta: completa o rastreio (execução ↔ sessão) quando já houver."""
        if run.get("tab_key") and not run.get("claude_session_id"):
            info = tab_info(run["tab_key"])
            sid = (info or {}).get("claude_session_id")
            if sid:
                return svc.store.update_prompt_run(run["id"], claude_session_id=sid)
        return run

    @guard()
    async def exec_list(request, _):
        from .exec_loop import public_run
        await t(svc.reconcile_exec_runs)                                  # 1x por processo: execução órfã vira 'desconhecido', nunca reexecuta
        await t(svc.reconcile_sessions, pkey(q(request, "project")))      # P10.1.33: refaz vínculos (limitado em tempo e em frequência)
        if not q(request, "code") and (q(request, "limit") or q(request, "cursor")):        # P10.1.12.2: histórico paginado (aditivo)
            from .service import _wrap
            pg = await svc.read_heavy(_wrap, svc.store.list_prompt_runs_page, pkey(q(request, "project")), limit=q(request, "limit") or None,
                                      cursor=q(request, "cursor") or None, report_state=q(request, "report_state") or None)
            real = await t(svc.real_many, pg["items"])
            pub = [svc.run_view(r, real.get(r["id"])) for r in pg["items"]]
            return JSONResponse({"ok": True, **pg, "items": pub, "runs": pub, "paged": True, "pref": svc.report_pref_get()})
        def load():                         # UMA ida à thread (antes: 1 por execução → fila no pool sob carga)
            rs = svc.store.list_prompt_runs_light(pkey(q(request, "project")), q(request, "code") or None, limit=None if q(request, "code") else RUNS_LIMIT)
            return [_fill_sid(r) if (r["state"] in ("sent", "completed") and r.get("tab_key") and not r.get("claude_session_id")) else r for r in rs]
        runs = await svc.read_heavy(load)
        total = await t(svc.store.count_prompt_runs, pkey(q(request, "project"))) if not q(request, "code") else len(runs)
        if any(r["report_state"] == "queued" for r in runs):          # fila durável: reinício/Brain livre → tenta de novo (idempotente)
            for r in runs:
                if r["report_state"] == "queued" and r.get("conv_id"):
                    asyncio.create_task(svc.after_brain_run(r["conv_id"], "-", False))
                    break
        real = await t(svc.real_many, runs)
        return JSONResponse({"ok": True, "runs": [svc.run_view(r, real.get(r["id"])) for r in runs], "pref": svc.report_pref_get(), "limit": RUNS_LIMIT, "total": total, "truncated": total > len(runs)})

    async def _run_checked(rid):
        run = await t(svc.store.get_prompt_run, rid or "")
        if not run:
            raise ServiceError("not_found", "Execução inexistente.", 404)
        if not (svc.registry_has(run["project_key"]) or project_ok(run["cwd"])):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        return run

    @guard()
    async def exec_report_get(request, _):
        await _run_checked(q(request, "run_id"))
        return JSONResponse({"ok": True, "report": await t(svc.report_view, q(request, "run_id"))})

    @guard(True)
    async def exec_report(request, b):                 # compatível com o P10.1.7: {run_id, report}
        run = await _run_checked(b.get("run_id"))
        rep = b.get("report")
        if not isinstance(rep, str) or not rep.strip() or len(rep) > 60_000:
            raise ServiceError("bad_report", "Relatório vazio ou acima de 60.000 caracteres.")
        run = await t(_fill_sid, run)
        return JSONResponse({"ok": True, **await svc.report_forward(run["id"], text=rep)})

    @guard(True)
    async def report_forward(request, b):
        await _run_checked(b.get("run_id"))
        txt = b.get("text")
        return JSONResponse({"ok": True, **await svc.report_forward(b.get("run_id"), text=txt if isinstance(txt, str) else None)})

    @guard(True)
    async def report_retry(request, b):
        await _run_checked(b.get("run_id"))
        txt = b.get("text")
        if isinstance(txt, str):
            await t(svc.report_edit, b.get("run_id"), txt)
        return JSONResponse({"ok": True, **await svc.report_retry(b.get("run_id"), confirm_uncertain=b.get("confirm_uncertain") is True)})

    @guard()
    async def report_attempts(request, _):
        await _run_checked(q(request, "run_id"))
        return JSONResponse({"ok": True, "attempts": await t(svc.report_attempts, q(request, "run_id"))})

    @guard(True)
    async def report_edit(request, b):
        await _run_checked(b.get("run_id"))
        return JSONResponse({"ok": True, "run": await t(svc.report_edit, b.get("run_id"), b.get("text"))})

    @guard(True)
    async def exec_close(request, b):
        from .exec_loop import public_run
        await _run_checked(b.get("run_id"))
        return JSONResponse({"ok": True, "run": await t(svc.run_view, await t(svc.exec_close, b.get("run_id"), b.get("force") is True))})

    # ── P10.1.33: estado real, retomar sessão, recuperar relatório, exclusão segura ──
    @guard()
    async def exec_state(request, _):
        run = await _run_checked(q(request, "run_id"))
        real = await t(lambda: svc.exec_real(run, deep=True))
        from . import session_state as _ss
        return JSONResponse({"ok": True, "run_id": run["id"], "real": _ss.public(real)})

    @guard(True)
    async def exec_resume(request, b):
        await _run_checked(b.get("run_id"))
        return JSONResponse(await svc.session_resume(b.get("run_id")))

    @guard(True)
    async def exec_recover(request, b):
        await _run_checked(b.get("run_id"))
        return JSONResponse(await svc.report_recover(b.get("run_id"), forward=b.get("forward") is True))

    @guard()
    async def prompt_delete_preview(request, _):
        return JSONResponse({"ok": True, **await t(svc.prompt_delete_preview, pkey(q(request, "project")), q(request, "code"))})

    @guard(True)
    async def prompt_delete(request, b):
        return JSONResponse(await svc.prompt_delete(pkey(b.get("project")), str(b.get("code") or ""), session=b.get("session") or "keep", confirm=b.get("confirm") is True))

    @guard(True)
    async def exec_reopen(request, b):
        from .exec_loop import public_run
        await _run_checked(b.get("run_id"))
        return JSONResponse({"ok": True, "run": await t(svc.run_view, await t(svc.exec_reopen, b.get("run_id")))})

    @guard(True)
    async def report_dismiss(request, b):
        await _run_checked(b.get("run_id"))
        return JSONResponse({"ok": True, "run": await t(svc.report_dismiss, b.get("run_id"))})

    # ── P10.1.35: Enviar ao Brain a partir da aba técnica ──
    def _tsauth(key, path):
        return bool(svc.registry_has(key) or svc.registry_has(path) or project_ok(path))

    def _tsargs(b):
        proj = b.get("project")
        if proj:
            proj = pkey(proj)
        return dict(scope=b.get("scope") or "last", msg_id=b.get("msg_id") if isinstance(b.get("msg_id"), str) else None,
                    text=b.get("text") if isinstance(b.get("text"), str) else None, link=b.get("link") is not False, project=proj, authorize=_tsauth)

    @guard(True)
    async def tab_send_preview(request, b):
        tk = b.get("tab_key")
        if not isinstance(tk, str) or not tk:
            raise ServiceError("bad_tab", "Aba inválida.")
        return JSONResponse(await t(lambda: svc.tab_send_preview(tk, **_tsargs(b))))

    @guard(True)
    async def tab_send(request, b):
        tk = b.get("tab_key")
        if not isinstance(tk, str) or not tk:
            raise ServiceError("bad_tab", "Aba inválida.")
        return JSONResponse(await svc.tab_send(tk, analyze=b.get("analyze") is True, confirm_resend=b.get("confirm_resend") is True,
                                               confirm_uncertain=b.get("confirm_uncertain") is True, **_tsargs(b)))

    async def _received_checked(rid):
        r = await t(svc.store.received_get, rid or "")
        if not r:
            raise ServiceError("not_found", "Resultado recebido inexistente.", 404)
        if not _tsauth(r["project_key"], r.get("cwd") or ""):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        return r

    @guard()
    async def received_list(request, _):
        return JSONResponse({"ok": True, "items": await t(svc.received_list_view, pkey(q(request, "project")))})

    @guard()
    async def received_get(request, _):
        await _received_checked(q(request, "id"))
        return JSONResponse({"ok": True, "item": await t(svc.received_view, q(request, "id"))})

    @guard(True)
    async def received_analyze(request, b):
        await _received_checked(b.get("id"))
        return JSONResponse({"ok": True, **await svc.received_analyze(b.get("id"), confirm_resend=b.get("confirm") is True)})

    @guard(True)
    async def received_dismiss(request, b):
        await _received_checked(b.get("id"))
        return JSONResponse({"ok": True, "item": await t(svc.received_dismiss, b.get("id"))})

    @guard()
    async def report_pref_get(request, _):
        return JSONResponse({"ok": True, "pref": svc.report_pref_get()})

    @guard(True)
    async def report_pref_set(request, b):
        return JSONResponse({"ok": True, "pref": await t(svc.report_pref_set, b.get("mode"), b.get("auto_analyze") is True)})

    # ── backup / export ──
    @guard()
    async def backups(request, _):
        return JSONResponse({"backups": await t(svc.list_backups)})

    @guard(True)
    async def backup_make(request, b):
        return JSONResponse({"ok": True, **await t(svc.backup)})

    @guard(True)
    async def backup_restore(request, b):
        return JSONResponse({"ok": True, **await t(svc.restore, b.get("name"), b.get("confirm"))})

    @guard()
    async def export(request, _):
        pk = q(request, "project")
        key = pkey(pk) if pk else None
        if q(request, "format") == "md":
            return PlainTextResponse(await t(svc.export_markdown, key), media_type="text/markdown; charset=utf-8",
                                     headers={"Content-Disposition": 'attachment; filename="orbita-brain.md"'})
        data = await t(svc.store.export, key)
        return PlainTextResponse(json.dumps(data, ensure_ascii=False, indent=1), media_type="application/json",
                                 headers={"Content-Disposition": 'attachment; filename="orbita-brain.json"'})

    @guard()
    async def history(request, _):
        return JSONResponse({"history": await t(svc.store.history, q(request, "entity") or None)})

    # ── P10.1.4: assistente, base padrão, sincronização e conflitos ──
    @guard()
    async def setup_defaults(request, _):
        pp = q(request, "project")
        if pp and pp not in ("global", GLOBAL_KEY) and not project_ok(pp):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        return JSONResponse({"ok": True, **await t(svc.setup_defaults, pp if pp and pp not in ("global", GLOBAL_KEY) else None)})

    @guard(True)
    async def setup_apply(request, b):
        pp = b.get("project_path")
        if pp and pp not in ("global", GLOBAL_KEY) and not project_ok(pp):
            raise ServiceError("bad_project", "Projeto não permitido.", 403)
        r = await svc.setup_apply(project_path=pp if pp and pp not in ("global", GLOBAL_KEY) else None, mode=b.get("mode"),
                                  path=b.get("path") or "", name=b.get("name") or "", scope=b.get("scope") or "personal",
                                  project_id=b.get("project_id") or "", base_id=b.get("base_id") or "", clone_url=b.get("clone_url") or "",
                                  create=b.get("create") is True, make_default=b.get("make_default") is True,
                                  use_global=b.get("use_global", True), title=b.get("title") or "")
        return JSONResponse({"ok": True, **r})

    @guard(True)
    async def base_default(request, b):
        await t(svc.set_default_base, b.get("id") or "")
        return JSONResponse({"ok": True})

    @guard()
    async def sync_plan(request, _):
        return JSONResponse({"ok": True, **await svc.sync_plan(q(request, "base"), q(request, "fetch", "1") != "0")})

    @guard(True)
    async def sync_run(request, b):
        files = b.get("files")
        r = await svc.sync_run(b.get("base"), files=files if isinstance(files, list) else None, message=b.get("message"),
                               confirm=b.get("confirm"), push=b.get("push") is True)
        return JSONResponse(r)

    @guard()
    async def git_history(request, _):
        return JSONResponse({"ok": True, **await svc.git_history(q(request, "base"), int(q(request, "n", "20") or 20))})

    @guard(True)
    async def git_init(request, b):
        return JSONResponse({"ok": True, **await svc.git_init_local(b.get("base"), b.get("confirm"))})

    @guard(True)
    async def git_remote(request, b):
        return JSONResponse({"ok": True, **await svc.git_set_remote(b.get("base"), b.get("url"), b.get("confirm"))})

    @guard()
    async def conflicts_list(request, _):
        return JSONResponse({"ok": True, **await svc.conflicts_list(q(request, "base"))})

    @guard(True)
    async def conflicts_assist(request, b):
        return JSONResponse(await svc.conflicts_assist(b.get("base"), b.get("files") if isinstance(b.get("files"), list) else None))

    @guard(True)
    async def conflicts_apply(request, b):
        return JSONResponse(await svc.conflicts_apply(b.get("base"), b.get("resolutions"), b.get("confirm")))

    @guard(True)
    async def conflicts_abort(request, b):
        return JSONResponse({"ok": True, **await svc.conflicts_abort(b.get("base"), b.get("confirm"))})

    # ── Evidências (P10.1.15.2): armazenamento privado por projeto; o projeto vem SEMPRE da sessão/consulta autenticada, nunca de um caminho ──
    @guard()
    async def ev_list(request, _):
        return JSONResponse({"ok": True, **await t(svc.ev_list, pkey(q(request, "project")))})

    @guard(True, raw=True)
    async def ev_import(request, _):
        cl = request.headers.get("content-length")
        meta = {"description": q(request, "desc"), "purpose": q(request, "purpose"), "prompt_code": q(request, "prompt"), "run_id": q(request, "run"),
                "synthetic": q(request, "synthetic") != "0", "brain_access": q(request, "brain") == "1"}
        r = await svc.ev_import(pkey(q(request, "project")), q(request, "name"), request.stream(), int(cl) if cl and cl.isdigit() else None, meta)
        return JSONResponse({"ok": True, "item": r})

    @guard()
    async def ev_file(request, _):
        path, it = await t(svc.ev_file_path, pkey(q(request, "project")), q(request, "id"), q(request, "thumb") == "1")
        thumb = q(request, "thumb") == "1"
        hdr = {"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store", "Cross-Origin-Resource-Policy": "same-origin",
               "Content-Security-Policy": "default-src 'none'; sandbox"}
        return FileResponse(path, media_type="image/jpeg" if thumb else it["mime"], filename=it["name"],
                            content_disposition_type="inline" if (thumb or q(request, "inline") == "1") else "attachment", headers=hdr)

    @guard(True)
    async def ev_update(request, b):
        f = {k: b[k] for k in ("description", "purpose", "prompt_code", "run_id", "synthetic", "brain_access") if k in b}
        return JSONResponse({"ok": True, "item": await t(svc.ev_update, pkey(b.get("project")), str(b.get("id") or ""), f)})

    @guard(True)
    async def ev_delete(request, b):
        return JSONResponse({"ok": True, **await t(svc.ev_delete, pkey(b.get("project")), str(b.get("id") or ""))})

    @guard(True)
    async def ev_grant(request, b):
        return JSONResponse({"ok": True, **await t(svc.ev_grant, pkey(b.get("project")), str(b.get("scope") or ""), str(b.get("prompt_code") or ""),
                                                  str(b.get("run_id") or ""), str(b.get("label") or ""))})

    @guard(True)
    async def ev_revoke(request, b):
        return JSONResponse({"ok": True, **await t(svc.ev_revoke, pkey(b.get("project")), str(b.get("id") or ""), b.get("purge") is True)})

    @guard(True)
    async def ev_pref(request, b):
        return JSONResponse({"ok": True, **await t(svc.ev_pref, pkey(b.get("project")), b.get("value"))})

    async def ev_agent(request):
        """Registro por agente com autorização (token `orb_evd_…` no cabeçalho Authorization). Sem sessão de usuário: a autorização É a credencial,
        limitada ao escopo dela, revogável e só aceita do próprio computador (sem proxy)."""
        try:
            if request.method != "POST":
                return JSONResponse({"ok": False, "error": "método inválido"}, status_code=405)
            auth = request.headers.get("authorization", "")
            tok = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
            host = request.client.host if request.client else ""
            local = host in ("127.0.0.1", "::1", "localhost") and not request.headers.get("x-forwarded-for") and not request.headers.get("forwarded")
            cl = request.headers.get("content-length")
            r = await svc.ev_agent_register(tok, local, q(request, "name") or "print.png", request.stream(), int(cl) if cl and cl.isdigit() else None,
                                            {"description": q(request, "desc"), "prompt_code": q(request, "prompt"), "synthetic": q(request, "synthetic") != "0"})
            return JSONResponse({"ok": True, **r})
        except ServiceError as e:
            return JSONResponse({"ok": False, "error": e.message, "code": e.code}, status_code=e.status)
        except Exception:
            if log:
                log.exception("obrain: erro em evidence/agent")
            return JSONResponse({"ok": False, "error": "erro interno", "code": "internal_error"}, status_code=500)

    P = "/api/obrain"
    return [
        Route(f"{P}/config", cfg_get), Route(f"{P}/bases", base_add, methods=["POST"]),
        Route(f"{P}/bases/clone", base_clone, methods=["POST"]), Route(f"{P}/bases/remove", base_remove, methods=["POST"]),
        Route(f"{P}/bases/global", base_global, methods=["POST"]), Route(f"{P}/engines", engines_set, methods=["POST"]),
        Route(f"{P}/associate", associate, methods=["POST"]),
        Route(f"{P}/access", access_get), Route(f"{P}/access/enable", access_enable, methods=["POST"]),
        Route(f"{P}/access/roots/add", access_root_add, methods=["POST"]), Route(f"{P}/access/roots/remove", access_root_del, methods=["POST"]),
        Route(f"{P}/access/cross", access_cross, methods=["POST"]), Route(f"{P}/access/restrict", access_restrict, methods=["POST"]),
        Route(f"{P}/access/aliases", access_aliases, methods=["POST"]), Route(f"{P}/access/audit", access_audit),
        Route(f"{P}/rekey-project", rekey, methods=["POST"]),
        Route(f"{P}/setup/defaults", setup_defaults), Route(f"{P}/setup/apply", setup_apply, methods=["POST"]),
        Route(f"{P}/bases/default", base_default, methods=["POST"]),
        Route(f"{P}/sync/plan", sync_plan), Route(f"{P}/sync/run", sync_run, methods=["POST"]),
        Route(f"{P}/git/init", git_init, methods=["POST"]), Route(f"{P}/git/history", git_history), Route(f"{P}/git/remote", git_remote, methods=["POST"]),
        Route(f"{P}/conflicts", conflicts_list), Route(f"{P}/conflicts/assist", conflicts_assist, methods=["POST"]),
        Route(f"{P}/conflicts/apply", conflicts_apply, methods=["POST"]), Route(f"{P}/conflicts/abort", conflicts_abort, methods=["POST"]),
        Route(f"{P}/kb/tree", kb_tree), Route(f"{P}/kb/doc", kb_doc_get), Route(f"{P}/kb/doc", kb_doc_put, methods=["POST"]),
        Route(f"{P}/kb/import", kb_import, methods=["POST"]),
        Route(f"{P}/mensagens", msgs_list), Route(f"{P}/mensagens/create", msgs_create, methods=["POST"]), Route(f"{P}/mensagens/lookup", msgs_lookup, methods=["POST"]), Route(f"{P}/mensagens/delete", msgs_delete, methods=["POST"]),
        Route(f"{P}/mensagens/update", msgs_update, methods=["POST"]), Route(f"{P}/mensagens/action", msgs_action, methods=["POST"]),
        Route(f"{P}/mensagens/reply", msgs_reply, methods=["POST"]),
        Route(f"{P}/promotions", promo_list), Route(f"{P}/promotions/request", promo_request, methods=["POST"]),
        Route(f"{P}/promotions/approve", promo_approve, methods=["POST"]), Route(f"{P}/promotions/reject", promo_reject, methods=["POST"]),
        Route(f"{P}/git/status", git_status), Route(f"{P}/git/diff", git_diff),
        Route(f"{P}/git/fetch", git_fetch, methods=["POST"]), Route(f"{P}/git/pull", git_pull, methods=["POST"]),
        Route(f"{P}/git/commit", git_commit, methods=["POST"]), Route(f"{P}/git/push", git_push, methods=["POST"]),
        Route(f"{P}/voice/status", voice_status), Route(f"{P}/voice/config", voice_config, methods=["POST"]),
        Route(f"{P}/voice/transcribe", voice_transcribe, methods=["POST"]), Route(f"{P}/voice/cancel", voice_cancel, methods=["POST"]),
        Route(f"{P}/attachments/upload", att_upload, methods=["POST"]), Route(f"{P}/attachments/cancel", att_cancel, methods=["POST"]), Route(f"{P}/attachments/pending", att_pending),
        Route(f"{P}/attachments", att_list), Route(f"{P}/attachments/delete", att_delete, methods=["POST"]),
        Route(f"{P}/attachments/info", att_info), Route(f"{P}/attachments/file", att_file), Route(f"{P}/attachments/text", att_text), Route(f"{P}/attachments/thumb", att_thumb),
        Route(f"{P}/attachments/action", att_action, methods=["POST"]), Route(f"{P}/attachments/verify", att_verify), Route(f"{P}/attachments/zip", att_zip),
        Route(f"{P}/conversation", conv_open), Route(f"{P}/messages", messages), Route(f"{P}/send", send, methods=["POST"]),
        Route(f"{P}/conversation/engine", conv_engine, methods=["POST"]), Route(f"{P}/context", ctx_preview),
        Route(f"{P}/search", search), Route(f"{P}/cancel", cancel, methods=["POST"]), Route(f"{P}/run", run_state),
        Route(f"{P}/session/restart", session_restart, methods=["POST"]), Route(f"{P}/diagnostic", diagnostic),
        Route(f"{P}/checkpoints", ck_list), Route(f"{P}/checkpoints", ck_create, methods=["POST"]),
        Route(f"{P}/checkpoints/update", ck_update, methods=["POST"]), Route(f"{P}/checkpoints/publish", ck_publish, methods=["POST"]),
        Route(f"{P}/instr", instr2_get), Route(f"{P}/instr", instr2_save, methods=["POST"]),
        Route(f"{P}/instr/migrate", instr2_migrate, methods=["POST"]), Route(f"{P}/instr/effective", instr_effective),
        Route(f"{P}/instr/template", instr_template), Route(f"{P}/instr/export", instr_export), Route(f"{P}/prompts/versions", prompt_versions), Route(f"{P}/projects/locate", project_locate, methods=["POST"]),
        Route(f"{P}/prompts/exec", exec_prepare, methods=["POST"]), Route(f"{P}/prompts/exec/opened", exec_opened, methods=["POST"]),
        Route(f"{P}/prompts/exec/sent", exec_sent, methods=["POST"]), Route(f"{P}/prompts/exec/fail", exec_fail, methods=["POST"]),
        Route(f"{P}/prompts/exec/retry", exec_retry, methods=["POST"]),
        Route(f"{P}/orchestration", orch_inventory), Route(f"{P}/orchestration/config", orch_config, methods=["POST"]),
        Route(f"{P}/orchestration/decide", orch_decide, methods=["POST"]), Route(f"{P}/orchestration/apply", orch_apply, methods=["POST"]),
        Route(f"{P}/orchestration/dismiss", orch_dismiss, methods=["POST"]), Route(f"{P}/orchestration/dep", orch_dep, methods=["POST"]),
        Route(f"{P}/orchestration/validate", orch_validate, methods=["POST"]), Route(f"{P}/orchestration/close", orch_close, methods=["POST"]),
        Route(f"{P}/orchestration/parallel", orch_parallel), Route(f"{P}/orchestration/parallel/authorize", orch_parallel_auth, methods=["POST"]),
        Route(f"{P}/followups/dismissed", followup_dismissed_get), Route(f"{P}/followups/dismissed", followup_dismissed_set, methods=["POST"]),
        Route(f"{P}/followups/lookup", followup_lookup, methods=["POST"]), Route(f"{P}/followups", followup_prepare, methods=["POST"]),
        Route(f"{P}/prompts/exec/report", exec_report, methods=["POST"]), Route(f"{P}/prompts/runs", exec_list),
        Route(f"{P}/prompts/runs/report", exec_report_get), Route(f"{P}/prompts/runs/report/forward", report_forward, methods=["POST"]),
        Route(f"{P}/prompts/runs/report/edit", report_edit, methods=["POST"]),
        Route(f"{P}/prompts/runs/report/retry", report_retry, methods=["POST"]), Route(f"{P}/prompts/runs/report/attempts", report_attempts), Route(f"{P}/prompts/runs/report/dismiss", report_dismiss, methods=["POST"]),
        Route(f"{P}/prompts/runs/state", exec_state), Route(f"{P}/prompts/runs/resume", exec_resume, methods=["POST"]),
        Route(f"{P}/prompts/runs/recover-report", exec_recover, methods=["POST"]),
        Route(f"{P}/tab-send/preview", tab_send_preview, methods=["POST"]), Route(f"{P}/tab-send", tab_send, methods=["POST"]),
        Route(f"{P}/received", received_list), Route(f"{P}/received/get", received_get),
        Route(f"{P}/received/analyze", received_analyze, methods=["POST"]), Route(f"{P}/received/dismiss", received_dismiss, methods=["POST"]),
        Route(f"{P}/prompts/delete-preview", prompt_delete_preview), Route(f"{P}/prompts/delete", prompt_delete, methods=["POST"]),
        Route(f"{P}/prompts/runs/close", exec_close, methods=["POST"]), Route(f"{P}/prompts/runs/reopen", exec_reopen, methods=["POST"]),
        Route(f"{P}/session-wrap", wrap_list), Route(f"{P}/session-wrap/dismiss", wrap_dismiss, methods=["POST"]),
        Route(f"{P}/session-wrap/recheck", wrap_recheck, methods=["POST"]), Route(f"{P}/session-wrap/close", wrap_close, methods=["POST"]),
        Route(f"{P}/session-wrap/pref", wrap_pref_get), Route(f"{P}/session-wrap/pref", wrap_pref_set, methods=["POST"]),
        Route(f"{P}/report-pref", report_pref_get), Route(f"{P}/report-pref", report_pref_set, methods=["POST"]),
        Route(f"{P}/instructions", instr_get), Route(f"{P}/instructions", instr_set, methods=["POST"]),
        Route(f"{P}/kb/inspect", kb_inspect, methods=["POST"]), Route(f"{P}/kb/upgrade", kb_upgrade, methods=["POST"]),
        Route(f"{P}/backups/encrypted", backup_enc, methods=["POST"]), Route(f"{P}/backups/restore-encrypted", restore_enc, methods=["POST"]),
        Route(f"{P}/memory", mem_list), Route(f"{P}/memory", mem_add, methods=["POST"]),
        Route(f"{P}/memory/update", mem_update, methods=["POST"]), Route(f"{P}/memory/delete", mem_delete, methods=["POST"]),
        Route(f"{P}/prompts", prompts_list), Route(f"{P}/prompts", prompt_create, methods=["POST"]),
        Route(f"{P}/prompts/update", prompt_update, methods=["POST"]), Route(f"{P}/prompts/publish", prompt_publish, methods=["POST"]),
        Route(f"{P}/prompts/archive", prompt_archive, methods=["POST"]),
        Route(f"{P}/backups", backups), Route(f"{P}/backups/make", backup_make, methods=["POST"]),
        Route(f"{P}/backups/restore", backup_restore, methods=["POST"]),
        Route(f"{P}/evidence", ev_list), Route(f"{P}/evidence/import", ev_import, methods=["POST"]), Route(f"{P}/evidence/file", ev_file),
        Route(f"{P}/evidence/update", ev_update, methods=["POST"]), Route(f"{P}/evidence/delete", ev_delete, methods=["POST"]),
        Route(f"{P}/evidence/grant", ev_grant, methods=["POST"]), Route(f"{P}/evidence/revoke", ev_revoke, methods=["POST"]),
        Route(f"{P}/evidence/pref", ev_pref, methods=["POST"]), Route(f"{P}/evidence/agent", ev_agent, methods=["POST"]),
        Route(f"{P}/export", export), Route(f"{P}/history", history),
    ]
