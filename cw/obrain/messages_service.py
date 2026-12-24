"""P10.1.27 — Serviço da central de mensagens (mixin do BrainService). O caminho do MENSAGENS.md SEMPRE vem da associação do projeto
(`_resolve_kb`): o cliente nunca informa caminho, então não há path traversal nem acesso a outro Brain. Reaproveita as permissões
existentes (rotas só do administrador, mesma origem nas mutações). Nada é enviado: "enviada" é um registro feito pelo usuário."""
from __future__ import annotations

import os

from . import context as ctx
from . import kb
from . import messages as M


class MessagesMixin:
    def _msg_file(self, project_key) -> str:
        from .service import ServiceError
        res = self._resolve_kb(self.load_cfg(), project_key)
        if not res:
            raise ServiceError("not_linked", "Associe este Brain a uma base de conhecimento para usar as mensagens.")
        try:
            if res["project"]:
                b, pid = res["project"]
                rel = f"{kb.project_dir(kb.load_registry(b['path']), pid)}/{M.FILE_NAME}"
            else:
                b = res["globals"][0]
                rel = f"{kb.load_registry(b['path'])['layout']['global_dir']}/{M.FILE_NAME}"
            fp = kb.safe_join(b["path"], rel)
        except kb.KBError as e:
            raise ServiceError(e.code, e.message)
        self._msg_ignore_remote(b["path"], rel)
        return fp

    @staticmethod
    def _msg_ignore_remote(root, rel):
        """Mensagens são privadas: garante `MENSAGENS.md` no .gitignore da base (só acrescenta; nunca reescreve o que existe)."""
        try:
            gi = os.path.join(root, ".gitignore")
            cur = open(gi, "r", encoding="utf-8", errors="replace").read() if os.path.isfile(gi) else ""
            if any(ln.strip() in (M.FILE_NAME, f"**/{M.FILE_NAME}", f"/{rel}") for ln in cur.splitlines()):
                return
            with open(gi, "a", encoding="utf-8", newline="\n") as f:
                f.write(("" if not cur or cur.endswith("\n") else "\n") + f"# P10.1.27: mensagens privadas do Brain não vão para o Git remoto\n**/{M.FILE_NAME}\n")
        except OSError:
            pass

    @staticmethod
    def _wrapm(fn, *a, **k):
        from .service import ServiceError
        try:
            return fn(*a, **k)
        except M.MsgError as e:
            raise ServiceError(e.code, e.message, e.status)
        except OSError:
            raise ServiceError("io_error", "Não foi possível ler/gravar o arquivo de mensagens.", 500)

    # ── leitura ─────────────────────────────────────────────────────────────
    def msg_list(self, project_key, q="", status="", to="", subject="", kind="") -> dict:
        fp = self._msg_file(project_key)
        msgs = [m for m in M.messages_of(self._wrapm(M.read_segments, fp)) if M.matches(m, q, status, to, subject, kind)]
        msgs.sort(key=lambda m: (m.get("updated") or m.get("created") or ""), reverse=True)
        allm = M.messages_of(self._wrapm(M.read_segments, fp))
        counts = {s: sum(1 for m in allm if m["status"] == s) for s in M.STATUSES}
        return {"messages": [M.public(m) for m in msgs], "total": len(allm), "counts": counts,
                "recipients": sorted({m.get("to", "") for m in allm if m.get("to")}, key=str.lower),
                "statuses": list(M.STATUSES), "file": M.FILE_NAME}

    # ── criação ─────────────────────────────────────────────────────────────
    def _msg_new(self, segs, d, *, origin, status, kind="saida", source="") -> tuple[dict, bool]:
        to, subject = M.check_line("Destinatário", d.get("to")), M.check_line("Assunto", d.get("subject"))
        if origin == "brain" and not subject:        # P10.1.27.3: captura automática não inventa dados; o assunto provisório é editável
            subject = M.check_line("Assunto", f"Mensagem para {to}") if to else "Mensagem sugerida pelo Brain"
        if not subject:
            raise M.MsgError("bad_input", "Informe o assunto.")
        if kind == "saida" and not to and origin != "brain":
            raise M.MsgError("bad_input", "Informe o destinatário.")
        body = M.check_text("Mensagem", d.get("body", d.get("suggested", "")))
        if not body.strip():
            raise M.MsgError("bad_input", "A mensagem está vazia.")
        dk = M.dedup_key(to, subject, body)
        for m in M.messages_of(segs):
            if m.get("dedup") == dk and m["kind"] == kind and (origin in ("brain", "antiga") or d.get("dedupe")):
                return m, False
        ts = M.now_iso()
        m = {"id": M.next_id(segs), "kind": kind, "status": status, "to": to, "channel": M.check_line("Canal", d.get("channel")), "origin": origin,
             "subject": subject, "created": ts, "updated": ts, "source": M._line(source), "dedup": dk, "rev": 1, "suggested": body, "sent": "", "replies": []}
        segs.append(("msg", m))
        return m, True

    @staticmethod
    def _msg_revise(segs, d, source):
        """Revisão do Brain (mesmo Para+Assunto, ambos informados): atualiza a sugestão AINDA NÃO ENVIADA e não editada pelo usuário; nunca mexe em
        enviada/respondida/arquivada, e texto idêntico a qualquer mensagem existente é só replay (tratado pela deduplicação)."""
        to, subject = M._norm(d.get("to")), M._norm(d.get("subject"))
        if not to or not subject:
            return None
        body = M.check_text("Mensagem", d.get("body", ""))
        dk = M.dedup_key(d.get("to"), d.get("subject"), body)
        if any(m.get("dedup") == dk for m in M.messages_of(segs)):
            return None
        for m in reversed(M.messages_of(segs)):
            untouched = m.get("dedup") == M.dedup_key(m.get("to"), m.get("subject"), m.get("suggested", ""))     # o usuário não editou o texto
            if (m["kind"] == "saida" and m["origin"] == "brain" and m["status"] == "pendente" and not m.get("sent_at") and not m.get("replies") and untouched
                    and M._norm(m.get("to")) == to and M._norm(m.get("subject")) == subject):
                m["suggested"], m["dedup"], m["source"] = body, dk, M._line(source)
                m["rev"], m["updated"] = int(m.get("rev") or 1) + 1, M.now_iso()
                return m
        return None

    def msg_lookup(self, project_key, d) -> dict:
        """Consulta (sem gravar) se o texto de um cartão já está registrado neste projeto: exato (mesma chave) ou, se foi revisado depois, a
        mensagem vigente com mesmo destinatário+assunto."""
        fp = self._msg_file(project_key)
        to, subject, body = M._line(d.get("to")), M._line(d.get("subject")), M.check_text("Mensagem", d.get("body", ""))
        subject = subject or (f"Mensagem para {to}" if to else "Mensagem sugerida pelo Brain")
        dk = M.dedup_key(to, subject, body)
        msgs = M.messages_of(self._wrapm(M.read_segments, fp))
        for m in msgs:
            if m.get("dedup") == dk and m["kind"] == "saida":
                return {"found": True, "exact": True, "message": M.public(m)}
        for m in reversed(msgs):
            if m["kind"] == "saida" and to and M._norm(m.get("to")) == M._norm(to) and M._norm(m.get("subject")) == M._norm(subject):
                return {"found": True, "exact": False, "message": M.public(m)}
        return {"found": False}

    def msg_create(self, project_key, d) -> dict:
        kind = "recebida" if d.get("kind") == "recebida" else "saida"
        origin = "recebida" if kind == "recebida" else (d.get("origin") if d.get("origin") in ("antiga", "brain") else "manual")
        status = d.get("status") if d.get("status") in M.STATUSES else ("pendente" if kind == "recebida" else "rascunho")
        fp = self._msg_file(project_key)

        def go(segs):
            m, new = self._msg_new(segs, d, origin=origin, status=status, kind=kind)
            return M.public(m) | {"existing": not new}
        return self._wrapm(M.mutate, fp, go)

    def _auto_mensagens(self, project_key, msg) -> list[dict]:
        """Só blocos ```orbita-mensagem``` válidos da resposta FINAL; idempotente (mesmo destinatário+assunto+texto = mesmo ID). Entram como
        'pendente de envio' (sugestão do Brain): registrar não envia nada."""
        drafts = M.extract_drafts(msg.get("content", ""))
        if not drafts:
            return []
        try:
            fp = self._msg_file(project_key)
        except Exception:        # sem base associada: nada a registrar (a mensagem continua visível no chat)
            return []
        out = []

        def go(segs):
            for d in drafts:
                try:
                    rev = self._msg_revise(segs, d, f"msg:{msg.get('id', '')}")
                    if rev:
                        out.append({"id": rev["id"], "subject": rev["subject"], "to": rev["to"], "status": rev["status"], "action": "updated"})
                        continue
                    m, new = self._msg_new(segs, d, origin="brain", status="pendente", source=f"msg:{msg.get('id', '')}")
                    out.append({"id": m["id"], "subject": m["subject"], "to": m["to"], "status": m["status"], "action": "created" if new else "existing"})
                except M.MsgError as e:
                    out.append({"id": "", "subject": d["subject"], "to": d["to"], "status": "", "action": "blocked", "code": e.code})
        try:
            self._wrapm(M.mutate, fp, go)
        except Exception:
            return []
        return out

    # ── edição / ações ──────────────────────────────────────────────────────
    def _msg_find(self, segs, mid) -> dict:
        for m in M.messages_of(segs):
            if m["id"] == mid:
                return m
        raise M.MsgError("not_found", "Mensagem inexistente neste Brain.", 404)

    def _msg_edit(self, project_key, mid, expected_rev, fn):
        fp = self._msg_file(project_key)

        def go(segs):
            m = self._msg_find(segs, mid)
            if expected_rev is not None and int(m["rev"]) != int(expected_rev):
                raise M.MsgError("conflict", "A mensagem foi alterada em outro lugar. Recarregue e tente de novo.", 409)
            fn(m)
            m["rev"] = int(m["rev"]) + 1
            m["updated"] = M.now_iso()
            return M.public(m)
        try:
            return self._wrapm(M.mutate, fp, go)
        except (TypeError, ValueError):
            from .service import ServiceError
            raise ServiceError("bad_input", "Revisão inválida.")

    def msg_update(self, project_key, mid, d, expected_rev=None) -> dict:
        def fn(m):
            for k, label in (("to", "Destinatário"), ("channel", "Canal"), ("subject", "Assunto")):
                if k in d:
                    m[k] = M.check_line(label, d[k])
            if not m.get("subject"):
                raise M.MsgError("bad_input", "Informe o assunto.")
            if "body" in d:        # edita a versão sugerida/rascunho; a versão efetivamente enviada tem campo próprio
                m["suggested"] = M.check_text("Mensagem", d["body"])
            if "sent" in d:
                m["sent"] = M.check_text("Texto enviado", d["sent"])
            if d.get("status") in M.STATUSES:
                m["status"] = d["status"]
        return self._msg_edit(project_key, mid, expected_rev, fn)

    def msg_action(self, project_key, mid, action, d=None, expected_rev=None) -> dict:
        d = d or {}

        def fn(m):
            ts = M.now_iso()
            if action == "copied":              # copiar NÃO é enviar: só anota a data; o status não muda
                m["copied_at"] = ts
            elif action == "sent":
                if m["kind"] != "saida":
                    raise M.MsgError("bad_input", "Só mensagens de saída são marcadas como enviadas.")
                m["sent"] = M.check_text("Texto enviado", d["sent"]) if d.get("sent") else (m.get("sent") or m.get("suggested", ""))
                m["sent_at"] = M.check_line("Data", d.get("sent_at")) or ts
                if d.get("channel"):
                    m["channel"] = M.check_line("Canal", d["channel"])
                if d.get("to"):
                    m["to"] = M.check_line("Destinatário", d["to"])
                m["status"] = "respondida" if m.get("replies") else "enviada"
            elif action == "pending":
                m["status"] = "pendente"
            elif action == "archive":
                m["status"] = "arquivada"
            elif action == "restore":
                m["status"] = ("respondida" if m.get("replies") else "enviada") if m.get("sent_at") else "rascunho"
            elif action == "answered":
                m["status"] = "respondida"
            else:
                raise M.MsgError("bad_action", "Ação desconhecida.")
        return self._msg_edit(project_key, mid, expected_rev, fn)

    def msg_reply(self, project_key, mid, d, expected_rev=None) -> dict:
        def fn(m):
            text = M.check_text("Resposta", d.get("text"))
            if not text.strip():
                raise M.MsgError("bad_input", "A resposta está vazia.")
            if len(m["replies"]) >= M.MAX_REPLIES:
                raise M.MsgError("too_many", "Limite de respostas desta mensagem atingido.")
            n = 1 + max([int(r["id"][2:]) for r in m["replies"] if r["id"][2:].isdigit()] + [0])
            m["replies"].append({"id": f"R-{n}", "at": M.check_line("Data", d.get("at")) or M.now_iso(), "from": M.check_line("De", d.get("from") or m.get("to")),
                                 "channel": M.check_line("Canal", d.get("channel") or m.get("channel")), "text": text})
            if m["kind"] == "saida" and m.get("sent_at") and m["status"] in ("enviada", "respondida"):
                m["status"] = "respondida"
        return self._msg_edit(project_key, mid, expected_rev, fn)

    # ── consulta pelo Brain (mecanismo existente: _retrieve → chunks) ────────
    def msg_chunks(self, project_key, query, base_id="", max_chunks=4, max_chars=2500) -> list[dict]:
        try:
            fp = self._msg_file(project_key)
            msgs = M.messages_of(M.read_segments(fp))
        except Exception:
            return []
        q = ctx.tokens(query)
        scored = []
        for m in msgs:
            if m["status"] == "arquivada":
                continue
            c = {"tok": ctx.tokens(" ".join([m.get("subject", ""), m.get("to", ""), m.get("suggested", ""), m.get("sent", "")]
                                             + [r.get("text", "") for r in m.get("replies", [])])), "heading": m.get("subject", "")}
            s = ctx._score(q, c, 0.0)
            if s > 0:
                scored.append((s, m))
        scored.sort(key=lambda x: -x[0])
        out, used = [], 0
        for s, m in scored:
            txt = M.brain_text(m)[:2000]
            if len(out) >= max_chunks or used + len(txt) > max_chars:
                continue
            used += len(txt)
            out.append({"type": "kb", "base": base_id, "path": f"{M.FILE_NAME}#{m['id']}", "heading": f"{m['id']} · {m.get('subject', '')}",
                        "scope": "project", "score": round(s, 3), "text": txt})
        return out
