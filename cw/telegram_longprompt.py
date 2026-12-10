# -*- coding: utf-8 -*-
"""Brain-P1c - prompts longos pelo Telegram (composição, arquivos .md/.txt, execução única).

Problema que isto resolve: o Telegram divide um texto colado em várias mensagens (até ~4096 unidades).
Antes, cada parte virava um `send_prompt` independente: a parte 1 já executava sozinha e as seguintes
entravam na fila/interrompiam o trabalho. Aqui as partes só são ACUMULADAS; nada executa antes de um
clique explícito em "Executar prompt", e o texto inteiro vai numa ÚNICA chamada à sessão.

Este módulo não importa telegram_bot no topo (evita ciclo); fala com o bot por `self.bot`.
Persistência: `orbita_telegram_compose.json` no data dir (chmod 600). Depois de reiniciar, rascunhos
voltam como "recuperados" (nunca executam sozinhos) e execuções em andamento viram "desconhecidas"
(nunca são repetidas).
"""
import asyncio
import json
import os
import secrets
import inspect
import time
from collections import OrderedDict

from cw import telegram_router as trt

COMPOSE_TTL = 2 * 3600            # rascunho abandonado expira
MAX_PROMPT_CHARS = 200_000        # teto do Órbita (conservador; ver docs/brain/P1C_TELEGRAM_LONG_PROMPTS.md)
WARN_CHARS = 100_000              # acima disso avisa antes de executar
MAX_PARTS = 200
FILE_MAX_BYTES = 512 * 1024
FILE_EXTS = (".md", ".txt")
SPLIT_HINT = 3500                 # mensagem >= isto fora do modo longo é segurada (Telegram corta em ~4096)
RUNS_KEEP = 30
JOIN = "\n"                       # como as partes se juntam (o Telegram descarta o espaço/quebra do corte)

STATUS_PT = {
    "received": "📨 recebido", "awaiting": "🕓 aguardando confirmação", "queued": "⏳ na fila",
    "running": "⚙️ em execução", "done": "✅ concluído", "cancelled": "🚫 cancelado",
    "failed": "❌ falhou", "interrupted": "⏹ interrompido", "unknown": "❓ resultado desconhecido",
}
TERMINAL = {"done", "cancelled", "failed", "interrupted", "unknown"}


# ── texto ────────────────────────────────────────────────────────────────────────────────
def _u16(ch):
    return len(ch.encode("utf-16-le")) // 2


def apply_entities(text, entities):
    """Reconstrói o Markdown que o Telegram transformou em `entities` (offsets em UTF-16).

    Sem isso, colar do ChatGPT perderia crases/blocos de código/negrito. Sem entidades devolve o texto igual."""
    if not entities:
        return text
    opens, closes = {}, {}
    for e in entities:
        t, off, ln = e.get("type"), e.get("offset", 0), e.get("length", 0)
        if ln <= 0:
            continue
        if t == "pre":
            o, c = "```" + (e.get("language") or "") + "\n", "\n```"
        elif t == "code":
            o, c = "`", "`"
        elif t == "bold":
            o, c = "**", "**"
        elif t == "italic":
            o, c = "*", "*"
        elif t == "strikethrough":
            o, c = "~~", "~~"
        elif t == "text_link" and e.get("url"):
            o, c = "[", "](" + e["url"] + ")"
        else:
            continue
        opens.setdefault(off, []).append((-ln, o, t))
        closes.setdefault(off + ln, []).append((-off, c, t))
    out, pos, prev_pre_end = [], 0, False
    for ch in text:
        for _, o, t in sorted(opens.get(pos, [])):
            if t == "pre" and out and not out[-1].endswith("\n"):
                out.append("\n")
            out.append(o)
        for _, c, t in sorted(closes.get(pos, [])):
            out.append(c)
            prev_pre_end = t == "pre"
        if prev_pre_end and ch != "\n":
            out.append("\n")
        prev_pre_end = False
        out.append(ch)
        pos += _u16(ch)
    for _, c, t in sorted(closes.get(pos, [])):
        out.append(c)
    return "".join(out)


def validate_file(name, size, data):
    """-> (texto, erro). Lê o conteúdo INTEIRO em UTF-8 (aceita BOM). Nunca trunca."""
    base = os.path.basename(str(name or ""))
    ext = os.path.splitext(base)[1].lower()
    if ext not in FILE_EXTS:
        return None, f"formato “{ext or 'sem extensão'}” não suportado (use .md ou .txt)"
    if size is not None and size > FILE_MAX_BYTES:
        return None, f"arquivo grande demais ({size // 1024} KB; o limite é {FILE_MAX_BYTES // 1024} KB)"
    if len(data) > FILE_MAX_BYTES:
        return None, f"arquivo grande demais ({len(data) // 1024} KB; o limite é {FILE_MAX_BYTES // 1024} KB)"
    if b"\x00" in data:
        return None, "o arquivo parece binário (tem bytes nulos)"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, "o arquivo não está em UTF-8"
    if not text.strip():
        return None, "o arquivo está vazio"
    if len(text) > MAX_PROMPT_CHARS:
        return None, f"o texto tem {len(text):,} caracteres; o limite é {MAX_PROMPT_CHARS:,}".replace(",", ".")
    return text, None


def fmt_n(n):
    return f"{n:,}".replace(",", ".")


class Seen:
    """Conjunto com tamanho máximo (ids de update/callback já processados)."""

    def __init__(self, maxlen=1000):
        self.d, self.maxlen = OrderedDict(), maxlen

    def hit(self, k):
        """True se já tinha visto (e marca como visto)."""
        if k in self.d:
            return True
        self.d[k] = 1
        while len(self.d) > self.maxlen:
            self.d.popitem(last=False)
        return False


# ── armazenamento ────────────────────────────────────────────────────────────────────────
class ComposeStore:
    def __init__(self, data_dir, now=time.time):
        self.path = os.path.join(data_dir, "orbita_telegram_compose.json")
        self.now = now
        self.drafts, self.runs = {}, OrderedDict()
        self.expired = set()
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            return
        for cid, d in (raw.get("drafts") or {}).items():
            if isinstance(d, dict) and isinstance(d.get("parts"), list) and d.get("state") == "composing":
                d["recovered"] = True            # volta SEM executar; exige confirmação nova
                self.drafts[cid] = d
        for r in raw.get("runs") or []:
            if isinstance(r, dict) and r.get("id"):
                if r.get("status") in ("queued", "running"):
                    r["status"] = "unknown"      # servidor reiniciou no meio: não sabemos; nunca repete
                    r["terminal_sent"] = True
                self.runs[r["id"]] = r

    def save(self):
        data = {"drafts": self.drafts, "runs": list(self.runs.values())[-RUNS_KEEP:]}
        tmp = f"{self.path}.{os.getpid()}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            try:
                os.chmod(tmp, 0o600)
            except Exception:
                pass
            os.replace(tmp, self.path)
        except OSError:
            pass

    # -- rascunhos (um por chat; o chat é o usuário) -------------------------------------
    def get(self, chat):
        d = self.drafts.get(str(chat))
        if d and self.now() - d["updated"] > COMPOSE_TTL:
            self.drafts.pop(str(chat), None)
            self.expired.add(str(chat))
            self.save()
            return None
        return d

    def start(self, chat, target=None, parts=None, source="text", filename=""):
        d = {"id": secrets.token_hex(4), "chat": str(chat), "target": target, "parts": list(parts or []),
             "source": source, "filename": filename, "created": self.now(), "updated": self.now(),
             "state": "composing", "recovered": False}
        self.drafts[str(chat)] = d
        self.expired.discard(str(chat))
        self.save()
        return d

    @staticmethod
    def text(d):
        return JOIN.join(d["parts"])

    @classmethod
    def chars(cls, d):
        return len(cls.text(d))

    def add_part(self, d, text):
        """-> erro (texto) ou None. Nunca trunca: se não cabe, a parte é recusada inteira."""
        if len(d["parts"]) >= MAX_PARTS:
            return f"limite de {MAX_PARTS} partes atingido"
        if self.chars(d) + len(JOIN) + len(text) > MAX_PROMPT_CHARS:
            return f"passaria do limite de {fmt_n(MAX_PROMPT_CHARS)} caracteres"
        d["parts"].append(text)
        for k in ("final", "final_fp", "routed", "route", "tab_name"):   # P3.1: texto mudou → versão congelada/cartão antigos morrem
            d.pop(k, None)
        d["updated"] = self.now()
        d["recovered"] = False
        self.save()
        return None

    def touch(self, d):
        d["updated"] = self.now()
        self.save()

    def drop(self, chat):
        self.drafts.pop(str(chat), None)
        self.save()

    # -- execuções -------------------------------------------------------------------------
    def new_run(self, chat, key, name, chars, parts, status="queued"):
        r = {"id": "r" + secrets.token_hex(3), "chat": str(chat), "key": key, "name": name, "chars": chars,
             "parts": parts, "status": status, "created": self.now(), "start_idx": None, "terminal_sent": False}
        self.runs[r["id"]] = r
        while len(self.runs) > RUNS_KEEP:
            self.runs.popitem(last=False)
        self.save()
        return r

    def active_run(self, key, statuses=("queued", "running")):
        for r in self.runs.values():
            if r["key"] == key and r["status"] in statuses and not r["terminal_sent"]:
                return r
        return None


# ── controlador (lado do bot) ──────────────────────────────────────────────────────────────
class LongPrompt:
    def __init__(self, bot, data_dir):
        self.bot = bot
        self.cs = ComposeStore(data_dir, now=bot.now)
        self.seen_updates = Seen(2000)
        self.turn_start = {}
        self._lock = asyncio.Lock()
        self.rt = trt.RouteController(self)          # P1c.1: comandos de gerenciamento

    # -- utilidades ----------------------------------------------------------------------
    @property
    def cid(self):
        return self.bot.chat_id

    def _has(self, name):
        return hasattr(self.bot.backend, name)

    def active(self):
        return self.cs.get(self.cid)

    def _panel(self, d, extra=None):
        reg = self.bot.reg
        b = lambda label, act, **kw: {"text": label, "callback_data": "c:" + reg({"lp": act, "d": d["id"], **kw})}
        rows = []
        if d["target"] or self.rt.has_route(d):          # P1c.1: o destino pode vir do comando no texto
            rows.append([b("▶️ Executar como prompt" if d["source"] == "file" else "▶️ Executar prompt", "exec")])
        else:
            rows.append([b("📂 Escolher aba", "choose")])
        row = [b("👁 Visualizar conteúdo", "view")]
        rows.append(row)
        rows.append([b("🧹 Limpar conteúdo", "clear"), b("✖ Cancelar", "cancel")])
        if d["target"]:
            rows.append([b("🔁 Trocar aba", "choose")])
        if d["source"] == "hold":
            rows.append([b("➡️ Enviar normal (só esta)", "normal")])
        return rows + (extra or [])

    def _status_text(self, d, head=""):
        n, ch = len(d["parts"]), self.cs.chars(d)
        tgt = d["target"]["name"] if d["target"] else "(aba ainda não escolhida)"
        s = [head] if head else []
        s.append(f"{STATUS_PT['awaiting']} · destino: {tgt}")
        s.append(f"{n} parte(s) · {fmt_n(ch)} caracteres")
        if d.get("filename"):
            s.append(f"Arquivo: {d['filename']}")
        if ch >= WARN_CHARS:
            s.append("⚠️ Prompt muito grande: pode não caber na janela de contexto do modelo.")
        s.append("Nada foi executado. Quando terminar de enviar, toque em Executar prompt.")
        return "\n".join(s)

    async def _ack(self, d, head=""):
        if self.rt.has_route(d) and await self.rt.card(d, head=head):     # P1c.2: já mostra a interpretação
            return
        await self.bot.say(self._status_text(d, head), self._panel(d))

    # -- entrada de texto ------------------------------------------------------------------
    async def on_text(self, text, entities=None):
        """True se a mensagem foi consumida (acumulada ou segurada); False = fluxo normal."""
        d = self.active()
        if d is None and str(self.cid) in self.cs.expired:
            self.cs.expired.discard(str(self.cid))
            await self.bot.say("⌛ O prompt longo em composição expirou por inatividade e foi descartado.")
        raw = apply_entities(text, entities)
        if d is not None and d.get("await_name") and d["state"] == "composing":
            await self.rt.on_name(d, raw)                 # P1c.1: "Editar nome"
            return True
        if d is None:
            if len(raw) < SPLIT_HINT:
                return await self.rt.try_message(raw) if raw.strip() else False
            d = self.cs.start(self.cid, None, [], source="hold")
            err = self.cs.add_part(d, raw)
            if err:
                self.cs.drop(self.cid)
                await self.bot.say("🚫 Mensagem recusada: " + err + ". Nada foi executado.")
                return True
            self.bot.store.audit("longprompt_hold", chars=len(raw))
            await self._ack(d, "📨 Mensagem longa recebida. O Telegram divide textos grandes em várias mensagens; "
                               "NÃO executei nada. Se vierem mais partes, junto todas aqui.")
            return True
        if d["state"] != "composing":
            return False
        if not raw.strip():
            return True
        n0 = len(d["parts"])
        err = self.cs.add_part(d, raw)
        if err:
            await self.bot.say(f"🚫 Esta parte NÃO foi adicionada: {err}. O que já foi recebido continua guardado "
                               f"({n0} parte(s)).", self._panel(d))
            return True
        self.bot.store.audit("longprompt_part", parts=len(d["parts"]), chars=self.cs.chars(d))
        await self._ack(d, f"➕ Parte {len(d['parts'])} recebida.")
        return True

    async def on_document(self, msg):
        doc = msg.get("document") or {}
        name = doc.get("file_name") or ""
        if os.path.splitext(name)[1].lower() not in FILE_EXTS:
            return await self.bot.say("Só entendo arquivos .md e .txt como prompt. Outros formatos não são lidos "
                                      "(este bot não analisa anexos).")
        d = self.active()
        if d is not None and d["parts"]:
            return await self.bot.say("Já existe um prompt longo em composição. Execute ou cancele antes de enviar "
                                      "um arquivo.", self._panel(d))
        size = doc.get("file_size")
        if size is not None and size > FILE_MAX_BYTES:
            return await self.bot.say(f"🚫 Arquivo grande demais ({size // 1024} KB; limite {FILE_MAX_BYTES // 1024} KB).")
        try:
            data, _ = await self.bot.api.download_file(doc["file_id"])
        except Exception as e:   # noqa: BLE001
            return await self.bot.say("🚫 Não consegui baixar o arquivo: " + str(e)[:200])
        text, err = validate_file(name, size, data)
        if err:
            return await self.bot.say("🚫 Arquivo recusado: " + err + ".")
        target = d["target"] if d else None
        d = self.cs.start(self.cid, target, [text], source="file", filename=os.path.basename(name))
        cap = (msg.get("caption") or "").strip()
        if cap and trt.parse_line(cap) and trt.parse_line(cap)["intent"] in trt.ROUTING and "\n" not in cap:
            d["cap"] = cap                               # P1c.1: "crie uma aba pra lowtax" na legenda do arquivo
            self.cs.touch(d)
        self.bot.store.audit("longprompt_file", chars=len(text), ext=os.path.splitext(name)[1].lower())
        head = f"📄 Arquivo “{os.path.basename(name)}” lido em UTF-8 ({fmt_n(len(text))} caracteres). " \
               "Ele será usado COMO PROMPT (não como anexo) só se você confirmar."
        await self._ack(d, head)

    # -- comandos ----------------------------------------------------------------------------
    async def command(self, cmd, rest):
        if cmd == "cancelar":
            d = self.active()
            if not d:
                return await self.bot.say("Não há prompt longo em composição.")
            self.cs.drop(self.cid)
            return await self.bot.say("🚫 Cancelado. Nada foi executado.")
        d = self.active()
        if d:
            return await self._ack(d, "📝 Prompt longo em composição." + (
                " (recuperado após reinício; confira o conteúdo)" if d.get("recovered") else ""))
        await self._choose(None)

    async def _choose(self, d):
        tabs = await self.bot.backend.tabs()
        rows = []
        reg = self.bot.reg
        for t in tabs[:12]:
            rows.append([{"text": f"💬 {t['name']} ({t.get('project', '')})"[:60],
                          "callback_data": "c:" + reg({"lp": "target", "kind": "tab", "id": t["key"], "name": t["name"]})}])
        seen = set()
        for p in await self.bot.backend.projects():
            if len(seen) >= 6:
                break
            seen.add(p["path"])
            rows.append([{"text": f"➕ Nova aba em {p['name']}"[:60],
                          "callback_data": "c:" + reg({"lp": "target", "kind": "new", "id": p["path"], "name": f"nova aba em {p['name']}"})}])
        rows.append([{"text": "✖ Cancelar", "callback_data": "c:" + reg({"lp": "cancel", "d": d["id"] if d else ""})}])
        await self.bot.say("Em qual aba executar o prompt longo?", rows)

    # -- botões --------------------------------------------------------------------------------
    async def on_button(self, p):
        act = p["lp"]
        if act == "ans":
            return await self._answer(p)
        d = self.active()
        if act == "rpick" and d is None:
            return await self.rt.pick_no_draft(p)
        if act == "target":
            if d is None:
                d = self.cs.start(self.cid, None, [], source="text")
            d["target"] = {"kind": p["kind"], "id": p["id"], "name": p["name"]}
            if p.get("proj"):
                d["target"]["proj"] = p["proj"]
            self.cs.touch(d)
            self.bot.store.audit("longprompt_target", kind=p["kind"])
            if d["parts"]:
                return await self._ack(d, f"🔁 Destino definido: {p['name']}.")
            return await self.bot.say(f"📝 Modo prompt longo ativo — destino: {p['name']}.\n"
                                      "Envie as partes (texto ou arquivo .md/.txt). Nada executa até você confirmar.",
                                      self._panel(d))
        if d is None or d["id"] != p.get("d"):
            return await self.bot.say("Essa composição não existe mais (expirou, foi cancelada ou já foi executada).")
        if act == "choose":
            return await self._choose(d)
        if act == "view":
            return await self._view(d)
        if act == "clear":
            d["parts"] = []
            d["source"] = "text"
            d["filename"] = ""
            self.cs.touch(d)
            return await self.bot.say("🧹 Conteúdo limpo. O destino foi mantido; pode reenviar.", self._panel(d))
        if act == "cancel":
            self.cs.drop(self.cid)
            self.bot.store.audit("longprompt_cancel")
            return await self.bot.say("🚫 Cancelado. Nada foi executado.")
        if act == "normal":
            held = d["parts"][0] if len(d["parts"]) == 1 else None
            self.cs.drop(self.cid)
            if held is None:
                return await self.bot.say("Há mais de uma parte; use Prompt longo (juntar) ou Cancelar.")
            return await self.bot.handle_text_normal(held)
        if act in ("rexec", "rcreate", "rview", "rraw", "rname", "rchg", "rpick"):
            return await self.rt.on_button(act, p, d)
        if act == "exec":
            if not d.get("route_off") and not d.get("routed") and await self.rt.card(d):
                return                                    # P1c.1: confirma a interpretação antes de executar
            return await self._exec(d)

    async def _view(self, d):
        full = self.cs.text(d)
        if not full:
            return await self.bot.say("Ainda não há conteúdo.", self._panel(d))
        if len(full) <= 3500:
            return await self.bot.say("👁 Conteúdo (" + fmt_n(len(full)) + " caracteres):\n\n" + full, self._panel(d))
        await self.bot.api.send_document(self.cid, "prompt-longo.md", full.encode("utf-8"),
                                         f"Conteúdo completo ({fmt_n(len(full))} caracteres, {len(d['parts'])} parte(s))")
        await self.bot.say("👁 Conteúdo completo enviado em arquivo.", self._panel(d))

    # -- execução (uma chamada, um id) ---------------------------------------------------------------
    async def _exec(self, d):
        async with self._lock:
            if d["state"] != "composing":
                return await self.bot.say("Esse prompt já foi enviado para execução. Não envio duas vezes.")
            if not d["target"]:
                return await self._choose(d)
            if not any(x.strip() for x in d["parts"]):
                return await self.bot.say("Não há conteúdo para executar.", self._panel(d))
            full = self.cs.text(d)
            if d.get("final"):                           # P1c.1: sem a linha do comando de gerenciamento
                if d.get("final_fp") != trt.fingerprint(full):     # P3.1: nunca executa versão congelada desatualizada
                    for k in ("final", "final_fp", "routed", "route"):
                        d.pop(k, None)
                    self.cs.touch(d)
                    return await self.bot.say("O prompt mudou depois da revisão; revise de novo antes de executar.", self._panel(d))
                full = d["final"]
            if full.lstrip().startswith("!"):
                return await self.bot.say("🚫 Não envio comandos de terminal (texto começado por “!”).", self._panel(d))
            if len(full) > MAX_PROMPT_CHARS:
                return await self.bot.say("🚫 Passou do limite de caracteres; nada foi enviado.", self._panel(d))
            tgt, be = d["target"], self.bot.backend
            tabs = await be.tabs()
            if tgt["kind"] == "tab":
                tab = next((t for t in tabs if t["key"] == tgt["id"]), None)
                if not tab:
                    return await self.bot.say("🚫 A aba de destino não está mais aberta. Escolha outra; o conteúdo foi "
                                              "mantido.", self._panel(d))
                key, name, busy = tab["key"], tab["name"], tab["state"] in ("working", "waiting")
            else:
                key, name, busy = None, tgt["name"], False
            d["state"] = "executing"                  # trava: um segundo clique cai no aviso acima
            self.cs.touch(d)
            run = None
            try:
                if key is None:
                    tname = d.get("tab_name") or self.rt.auto_name(d, full)
                    key = await be.create_tab(tgt["id"], tname)
                    name = next((t["name"] for t in await be.tabs() if t["key"] == key), name)
                run = self.cs.new_run(self.cid, key, name, len(full), len(d["parts"]))   # "queued" até o busy=True da aba
                await self._send(be, key, full, d["id"])     # UMA chamada, texto inteiro
            except RuntimeError as e:                  # o Órbita recusou: sabemos que NÃO foi
                d["state"] = "composing"
                self.cs.touch(d)
                if run:
                    run["status"], run["terminal_sent"] = "failed", True
                    self.cs.save()
                self.bot.store.audit("longprompt_exec", ok=False, chars=len(full))
                return await self.bot.say("❌ Não foi enviado: " + str(e)[:200] + "\nO conteúdo foi mantido; "
                                          "você pode tentar de novo.", self._panel(d))
            except Exception as e:   # noqa: BLE001      # resultado desconhecido: NUNCA reenvia sozinho
                self.cs.drop(self.cid)
                if run:
                    run["status"], run["terminal_sent"] = "unknown", True
                    self.cs.save()
                self.bot.store.audit("longprompt_exec", ok="unknown", chars=len(full), error=e.__class__.__name__)
                return await self.bot.say(f"❓ Não sei se o prompt chegou ({e.__class__.__name__}). Confira a aba "
                                          f"“{name}” no Órbita antes de enviar de novo; não repito automaticamente.")
            self.cs.drop(self.cid)
            self.bot.store.audit("longprompt_exec", ok=True, chars=len(full), parts=run["parts"], run=run["id"])
            await self.bot.say(f"▶️ Enviado como UM prompt para “{name}” — {fmt_n(len(full))} caracteres "
                               f"({run['parts']} parte(s)).\nExecução {run['id']} · {STATUS_PT['queued' if busy else 'running']}. "
                               "Aviso uma única vez quando terminar.")

    @staticmethod
    async def _send(be, key, full, mid):
        """msg_id estável por rascunho: o /api/send do Órbita deduplica (idempotência do rc17)."""
        if mid and "msg_id" in inspect.signature(be.send_prompt).parameters:
            return await be.send_prompt(key, full, msg_id=mid if mid.startswith("tg-") else "tg-" + mid)
        return await be.send_prompt(key, full)

    # -- eventos do Órbita (andamento e término) ---------------------------------------------------
    async def on_busy_start(self, key):
        if not self._has("transcript_len"):
            return
        idx = await self.bot.backend.transcript_len(key)
        self.turn_start[key] = idx
        run = self.cs.active_run(key, ("queued",))
        if run:
            run["status"], run["start_idx"] = "running", idx
            self.cs.save()

    def mark_error(self, key):
        run = self.cs.active_run(key)
        if run:
            run["status"], run["terminal_sent"] = "failed", True
            self.cs.save()
            return run["id"]
        return None

    async def done_notice(self, key, name):
        """-> (texto, botões) do aviso de término, ou None (nada novo / duplicado)."""
        be = self.bot.backend
        run = self.cs.active_run(key, ("running",))
        start = run["start_idx"] if run else self.turn_start.pop(key, None)
        if run is None and start is None:
            return None
        data = await be.turn_since(key, start or 0)
        answer = data["last"]
        if run:
            self.turn_start.pop(key, None)
            status = "interrupted" if data["interrupted"] else ("failed" if data["error"] and not answer else "done")
            run["status"], run["terminal_sent"] = status, True
            self.cs.save()
            head = f"{STATUS_PT[status].split(' ', 1)[0]} “{name}” — execução {run['id']}: {STATUS_PT[status].split(' ', 1)[1]}."
            ref = {"lp": "ans", "key": key, "idx": run["start_idx"], "run": run["id"]}
        else:
            if not answer and not data["interrupted"]:
                return None                                   # nada novo: não repete aviso
            status = "interrupted" if data["interrupted"] else "done"
            head = f"{'⏹' if status == 'interrupted' else '✅'} “{name}” {'foi interrompida' if status == 'interrupted' else 'terminou'}."
            ref = {"lp": "ans", "key": key, "idx": start, "run": ""}
        from cw.telegram_bot import short
        msg = head + ("\n" + short(answer, 260) if answer else "")
        reg = self.bot.reg
        row = [{"text": "Ver resposta", "callback_data": "c:" + reg({**ref, "fmt": "view"})}]
        if answer and len(answer) > 260:
            row += [{"text": "⬇ .md", "callback_data": "c:" + reg({**ref, "fmt": "md"})},
                    {"text": "⬇ .txt", "callback_data": "c:" + reg({**ref, "fmt": "txt"})}]
        rows = [row]
        if self._has("orbita_url"):
            url = await be.orbita_url()
            if url:
                rows.append([{"text": "🔗 Abrir no Órbita", "url": url}])
        return msg, rows

    async def _answer(self, p):
        """Resposta DA EXECUÇÃO certa (a partir do índice guardado), inteira e sem truncar."""
        be, key = self.bot.backend, p["key"]
        if not self._has("turn_since"):
            return await self.bot.say("Resposta indisponível neste servidor.")
        data = await be.turn_since(key, p.get("idx") or 0)
        if not data["last"]:
            return await self.bot.say("Essa execução ainda não tem resposta.")
        fmt = p.get("fmt", "view")
        full_all = "\n\n---\n\n".join(data["all"])
        if fmt in ("md", "txt"):
            slug = p.get("run") or "resposta"
            return await self.bot.api.send_document(self.cid, f"{slug}.{fmt}", full_all.encode("utf-8"))
        text = data["last"]
        if len(text) <= 3500:
            return await self.bot.say(text)
        if len(text) <= 24000:
            await self.bot.say(text)             # say() divide em mensagens de 4000, sem perder nada
        else:
            await self.bot.api.send_document(self.cid, (p.get("run") or "resposta") + ".md", text.encode("utf-8"),
                                             "Resposta completa (grande demais para mensagens)")
