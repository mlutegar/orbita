# -*- coding: utf-8 -*-
"""Órbita P1c.1 - roteamento de comandos de GERENCIAMENTO pelo Telegram.

Problema: um prompt técnico terminava com "crie uma aba pra lowtax". O bot mandava tudo ao Claude, que
tratava a criação da aba como parte da tarefa. Aqui o Órbita separa, de forma DETERMINÍSTICA (sem LLM),

    comando de gerenciamento  (criar aba, mandar para um projeto, listar, cancelar...)   -> o BACKEND executa
    prompt técnico                                                                       -> vai ao Claude, intacto

Regras de segurança (todas testadas):
  * só reconhece uma lista FECHADA de intenções; nunca executa texto livre;
  * o comando precisa ser uma LINHA INTEIRA no começo ou no fim do texto (ou a mensagem toda); frases
    comuns no meio de um prompt nunca são comandos;
  * nada dentro de bloco de código (``` ou ~~~) ou com crase na linha é comando;
  * quando há prompt junto, SEMPRE pede confirmação mostrando a interpretação; nada é removido em silêncio;
  * o prompt é preservado byte a byte: só as linhas do comando (e o separador "—"/"---" colado a elas)
    saem do texto; Markdown, código, indentação e quebras de linha do resto não mudam;
  * destino inexistente/ambíguo -> pergunta; nunca encaminha a outro projeto como alternativa.

Parte pura (parse/analyze/strip/nomes) + `RouteController` (conversa com o bot). Sem importar telegram_bot
no topo (evita ciclo).
"""
import hashlib
import re
import unicodedata

# ── normalização ────────────────────────────────────────────────────────────────────────────


def nl(s):
    """minúsculas, sem acento, sem pontuação final, espaços colapsados."""
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[“”\"'`]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip(" .!?,;:")


_FILLER = re.compile(r"^(?:(?:por favor|pfv|pf|agora|entao|ai|e|ok|tambem|depois|so),?\s+)+")
_PREP = r"(?:pra|para|pro|no|na|em|do|da|de|ao|a)"

# intenção -> regex sobre a linha normalizada (linha INTEIRA)
_I = [
    ("stop", re.compile(
        r"^(?:cancela|cancele|cancelar|para|pare|parar|interrompe|interrompa|interromper)\s+(?:a\s+)?execucao"
        r"(?:\s+(?:dessa|desse|desta|deste|nessa|nesta|d[aeo]s?)\s*(?:aba)?\s*(?P<tgt>.*))?$")),
    ("stop", re.compile(
        r"^(?:cancela|cancele|cancelar|para|pare|parar|interrompe|interrompa|interromper)\s+(?:a\s+)?aba\s*(?P<tgt>.*)$")),
    ("create_tab", re.compile(
        r"^(?:cria|crie|criar|abre|abra|abrir|faz|faca|fazer|inicia|inicie|iniciar|nova)\s+(?:uma\s+)?(?:nova\s+)?"
        r"(?:aba|sessao|conversa)(?:\s+nova)?(?:\s+(?:" + _PREP + r"\s+)?(?P<proj>.+))?$")),
    ("continue", re.compile(
        r"^continu[ae]r?\s+(?:" + _PREP + r"\s+)?(?:a\s+)?(?:ultima|ultimo)\s+(?:aba|sessao|conversa)(?:\s+(?:" + _PREP + r"\s+)?(?P<proj>.+))?$")),
    ("continue", re.compile(
        r"^continu[ae]r?\s+(?:" + _PREP + r"\s+)?(?:a\s+)?(?:aba|sessao|conversa)\s+(?:" + _PREP + r"\s+)?(?P<proj>.+)$")),
    ("continue", re.compile(
        r"^continu[ae]r?\s+" + _PREP + r"\s+(?P<proj>[a-z0-9][a-z0-9 _-]*)$")),
    ("send_to", re.compile(
        r"^(?:manda|mande|mandar|envia|envie|enviar|encaminha|encaminhe|encaminhar|joga|jogue|passa|passe)\s+"
        r"(?:isso|isto|tudo|isso tudo|esse prompt|este prompt|o prompt|esse texto|este texto)?\s*"
        r"(?:" + _PREP + r")\s+(?:a\s+)?(?:aba\s+)?(?:" + _PREP + r"\s+)?(?P<tgt>.+)$")),
    ("list_tabs", re.compile(
        r"^(?:quais|que)\s+abas?(?:\s+(?:estao|tem|ha|sao))?(?:\s+(?P<flt>[a-z]+))?$")),
    ("list_tabs", re.compile(
        r"^(?:me\s+)?(?:mostra|mostre|lista|liste|ver|me diz)\s+(?:as\s+|todas as\s+)?abas?(?:\s+(?P<flt>[a-z]+))?$")),
    ("list_projects", re.compile(
        r"^(?:me\s+)?(?:(?:mostra|mostre|lista|liste|ver|diz)\s+(?:quais\s+(?:sao\s+)?)?|quais\s+(?:sao\s+)?)"
        r"(?:os\s+|meus\s+|todos os\s+)?projetos?(?:\s+(?:que\s+)?(?:estao|tem|ha|esta)\s+(?P<flt>[a-z]+))?$")),
]
_RUNNING_WORDS = {"executando", "rodando", "trabalhando", "ocupadas", "ativas", "ativos", "andamento"}
_CURRENT = {"", "aba", "essa", "esta", "essa aba", "esta aba", "dessa aba", "desta aba", "atual", "aqui", "essa conversa"}
ROUTING_INTENTS = ("create_tab", "send_to", "continue")
_CONNECT = {"e", "manda", "mande", "envia", "envie", "depois", "entao", "que", "onde", "com", "se", "mas"}


def _simple_target(it):
    """Alvo curto e limpo (<=3 palavras, sem conectivos): evita confundir frase corrida com comando."""
    w = nl(it.get("proj") or it.get("tgt") or "").split()
    return bool(w) and len(w) <= 3 and not (set(w) & _CONNECT)


_SEP = re.compile(r"^\s*(?:—|–|-{2,}|_{3,}|\*{3,}|={3,})\s*$")


_EXEC_TAIL = re.compile(
    r"^(?P<head>.+?)\s+e\s+(?:manda|mande|mandar|envia|envie|enviar|executa|execute|executar|roda|rode|rodar|"
    r"coloca|bota|joga|cola)(?:\s+(?:esse|este|o|isso|isto|aquele|tudo)(?:\s+(?:prompt|texto|conteudo|ai|la|nela|nele))?)?$")


def parse_line(line):
    """Uma linha -> {intent, ...args} ou None. A LINHA INTEIRA precisa ser o comando."""
    raw = str(line or "").strip()
    if not raw or len(raw) > 160 or "`" in raw or raw.startswith((">", "#", "-", "*", "•")) and not raw.startswith(("—", "–")):
        return None
    raw = re.sub(r"^[—–]+\s*", "", raw)          # travessão colado ("— crie uma aba ...")
    n = nl(raw)
    if not n or len(n.split()) > 18:
        return None
    for _ in range(3):
        n2 = _FILLER.sub("", n)
        if n2 == n:
            break
        n = n2
    tail = _EXEC_TAIL.match(n)
    cands = [(n, False)] if not tail else [(tail.group("head"), True), (n, False)]
    for n, wants in cands:
        got = _match(n, line, wants)
        if got is not None:
            return got
    return None


def _match(n, line, wants):
    for name, rx in _I:
        m = rx.match(n)
        if not m:
            continue
        if wants and name not in ROUTING_INTENTS:
            continue
        g = {k: (v or "").strip() for k, v in m.groupdict().items()}
        out = {"intent": name, "line": str(line).strip(), "exec": wants}
        _strip = lambda v: re.sub(r"^(?:(?:o|a|os|as)\s+)?(?:projeto|aba|conversa|sessao)\s+(?:(?:do|da|de)\s+)?", "", v)
        if name in ("create_tab", "continue"):
            out["proj"] = _strip(g.get("proj", ""))
        elif name == "send_to":
            out["tgt"] = _strip(re.sub(r"^(?:o|a|os|as)\s+", "", g.get("tgt", "")))
        elif name == "stop":
            t = g.get("tgt", "")
            out["tgt"] = "" if t in _CURRENT else re.sub(r"^(?:aba\s+)?(?:d[aeo]s?\s+)?", "", t)
        if name in ROUTING_INTENTS:
            tg = out.get("proj") or out.get("tgt") or ""
            if tg and (":" in tg or not _simple_target(out)):
                return None                       # frase corrida ("...e manda: ..."): não é comando, vai ao interpretador
            if name == "send_to" and not tg:
                return None
        if name == "list_projects":
            f = g.get("flt", "")
            out["running_only"] = f in _RUNNING_WORDS
            if f and f not in _RUNNING_WORDS:
                return None
        if name == "list_tabs":
            f = g.get("flt", "")
            out["running_only"] = f in _RUNNING_WORDS
            if f and f not in _RUNNING_WORDS and f not in ("abertas", "abertos", "todas", "aqui"):
                return None                       # "quais abas foram ..." etc.: não é o comando
        return out
    return None


# ── código ──────────────────────────────────────────────────────────────────────────────────
_FENCE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")


def _lines(text):
    """[(start, end, linha_sem_quebra, dentro_de_codigo)] — 'end' inclui a quebra de linha."""
    out, pos, fence = [], 0, None
    for raw in text.splitlines(keepends=True):
        body = raw.rstrip("\r\n")
        m = _FENCE.match(body)
        inside = fence is not None
        if m:
            ch = m.group(1)[0]
            if fence is None:
                fence, inside = ch, True
            elif fence == ch:
                fence, inside = None, True            # a linha de fechamento também é "código"
        out.append((pos, pos + len(raw), body, inside))
        pos += len(raw)
    return out


def analyze(text, caption=None):
    """Procura UM comando de gerenciamento no começo, no fim ou na mensagem toda.

    -> {found, position: only|start|end|caption, intent: {...}, cmd_text, spans: [(a, b)], body}
       `spans` são os trechos removidos (linha do comando + separador colado + brancos da fronteira);
       `body` = texto sem eles. Sem comando: {found: False}."""
    text = str(text or "")
    if caption:
        it = parse_line(caption.strip().splitlines()[0] if caption.strip() else "")
        if it and len(caption.strip().splitlines()) == 1:
            return {"found": True, "position": "caption", "intent": it, "cmd_text": caption.strip(),
                    "spans": [], "body": text}
    L = _lines(text)
    idx = [i for i, (_, _, b, ins) in enumerate(L) if b.strip() and not ins]
    nonblank = [i for i, (_, _, b, _) in enumerate(L) if b.strip()]
    if not nonblank:
        return {"found": False}
    first, last = nonblank[0], nonblank[-1]

    def cmd_at(i):
        if i not in idx:
            return None
        return parse_line(L[i][2])

    # mensagem inteira = um comando (ignora linhas em branco)
    if len(nonblank) == 1 and len(text) <= 400:
        it = cmd_at(first)
        if it:
            return {"found": True, "position": "only", "intent": it, "cmd_text": L[first][2].strip(),
                    "spans": [(0, len(text))], "body": ""}
    # "crie uma aba pro lowtax: <texto>" (o texto pode continuar nas linhas seguintes)
    if first in idx and first == 0 and cmd_at(first) is None:
        head, sep, rest = L[first][2].partition(":")
        if sep and "`" not in head:
            it = parse_line(head)
            if it and it["intent"] in ROUTING_INTENTS and _simple_target(it):
                a = len(head) + 1
                body = text[a:].lstrip(" ")
                if body.strip():
                    return {"found": True, "position": "start", "intent": it, "cmd_text": head.strip() + ":",
                            "spans": [(0, a)], "body": body}
    # começo (inclui "comando:" na 1ª linha com corpo nas seguintes)
    it = cmd_at(first)
    if it is None and first in idx:
        head, sep, rest = L[first][2].partition(":")
        if sep and not rest.strip():
            it = parse_line(head)
            if it and it["intent"] not in ("create_tab", "send_to", "continue"):
                it = None
    if it and first != last:
        a, b = L[first][0], L[first][1]
        k = first + 1
        while k < len(L) and not L[k][2].strip():     # brancos seguintes
            b = L[k][1]
            k += 1
        if k < len(L) and _SEP.match(L[k][2]) and k in idx:    # separador colado
            b = L[k][1]
            k += 1
            while k < len(L) and not L[k][2].strip():
                b = L[k][1]
                k += 1
        body = text[:a] + text[b:]
        if body.strip():
            return {"found": True, "position": "start", "intent": it, "cmd_text": L[first][2].strip(),
                    "spans": [(a, b)], "body": body}
    # fim
    it = cmd_at(last)
    if it and first != last:
        b = L[last][1]
        a = L[last][0]
        k = last - 1
        while k >= 0 and not L[k][2].strip():         # brancos anteriores
            a = L[k][0]
            k -= 1
        if k >= 0 and _SEP.match(L[k][2]) and k in idx:        # separador colado ("—")
            a = L[k][0]
            k -= 1
            while k >= 0 and not L[k][2].strip():
                a = L[k][0]
                k -= 1
        body = text[:a] + text[b:]
        if body.strip():
            return {"found": True, "position": "end", "intent": it, "cmd_text": L[last][2].strip(),
                    "spans": [(a, b)], "body": body}
    return {"found": False}


def strip_spans(text, spans):
    out, pos = [], 0
    for a, b in sorted(spans):
        out.append(text[pos:a])
        pos = b
    out.append(text[pos:])
    return "".join(out)


# ── número do prompt e nome da aba ───────────────────────────────────────────────────────────
_NUM = re.compile(r"(?<![A-Za-z0-9])(?:P|Prompt\s+)\s?(\d+(?:\.\d+){0,5})(?![\w])", re.I)


def detect_prompt_number(text, filename=""):
    """'P97.2.2' / 'Prompt 97.2.2' no nome do arquivo ou no começo do texto -> '97.2.2'."""
    for src in (filename or "", str(text or "")[:1500]):
        m = _NUM.search(src)
        if m:
            return m.group(1)
    return None


def suggest_name(project_label, number):
    return f"{project_label} — P{number}" if number else str(project_label)


def fingerprint(text):
    return hashlib.sha1(str(text).encode("utf-8")).hexdigest()[:12]


# ── controlador (lado do bot) ──────────────────────────────────────────────────────────────
ROUTING = ("create_tab", "send_to", "continue")       # únicas intenções que combinam com um prompt
PREVIEW = 220


def _fmt_n(n):
    return f"{n:,}".replace(",", ".")


def clean_name(s):
    s = re.sub(r"[\x00-\x1f\x7f]", " ", str(s or ""))
    return re.sub(r"\s+", " ", s).strip()[:80]


class RouteController:
    def __init__(self, lp):
        self.lp = lp

    @property
    def bot(self):
        return self.lp.bot

    # -- apelidos ------------------------------------------------------------------------------
    def aliases(self):
        return self.bot.store.d.setdefault("aliases", {})

    async def alias_command(self, cmd, rest):
        from cw.telegram_bot import resolve
        al = self.aliases()
        if cmd == "apelidos" or not rest.strip():
            if not al:
                return await self.bot.say("Nenhum apelido. Uso: /apelido <apelido> <projeto>  (ex.: /apelido charlote lowtax)")
            return await self.bot.say("Apelidos:\n" + "\n".join(f"• {k} → {v['label']}" for k, v in sorted(al.items())))
        parts = rest.split(None, 1)
        if parts[0].lower() in ("remover", "apagar") and len(parts) > 1:
            k = nl(parts[1])
            if al.pop(k, None) is None:
                return await self.bot.say("Esse apelido não existe.")
            self.bot.store.save()
            return await self.bot.say(f"🗑 Apelido “{k}” removido.")
        if len(parts) < 2:
            return await self.bot.say("Uso: /apelido <apelido> <projeto>")
        items, _ = await self.bot._items(("project",))
        r = resolve(parts[1], items)
        if r["status"] != "one":
            return await self.bot.say("Não achei um projeto único com esse nome. Veja /projetos.")
        it = r["items"][0]
        al[nl(parts[0])] = {"id": it["id"], "label": it["label"]}
        self.bot.store.save()
        self.bot.store.audit("alias_set", project=it["label"])
        await self.bot.say(f"✅ “{nl(parts[0])}” agora aponta para o projeto {it['label']}.")

    # -- resolução ----------------------------------------------------------------------------
    async def _resolve(self, intent, query):
        """-> (target|None, candidatos[], aviso). target {kind: tab|new, id, name, proj}. Nunca adivinha."""
        from cw.telegram_bot import resolve
        bot = self.bot
        query = (query or "").strip()
        if not query:
            return None, [], "Não identifiquei o destino."
        kinds = ("project",) if intent == "create_tab" else ("tab", "project")
        items, tabs = await bot._items(kinds)
        hit = self.aliases().get(nl(query))
        if hit:
            r = {"status": "one", "items": [{"kind": "project", "id": hit["id"], "label": hit["label"]}]}
        else:
            r = resolve(query, items)
        if r["status"] == "none":
            return None, [], f"Não achei “{query}” entre os projetos/abas registrados."
        if r["status"] == "many":
            return None, r["items"], f"“{query}” é ambíguo."
        return self._expand(intent, r["items"][0], tabs)

    def _expand(self, intent, it, tabs):
        if it["kind"] == "tab":
            t = next((x for x in tabs if x["key"] == it["id"]), None)
            if not t:
                return None, [], "Essa aba não está mais aberta."
            return {"kind": "tab", "id": t["key"], "name": t["name"], "proj": t.get("project", "")}, [], ""
        if intent == "create_tab":
            return {"kind": "new", "id": it["id"], "name": f"nova aba em {it['label']}", "proj": it["label"]}, [], ""
        mine = [t for t in tabs if t.get("project_path") == it["id"]]
        if not mine:
            return None, [{"kind": "new", "id": it["id"], "label": f"➕ Nova aba em {it['label']}", "sub": ""}], \
                f"O projeto {it['label']} não tem abas abertas."
        if len(mine) == 1:
            t = mine[0]
            return {"kind": "tab", "id": t["key"], "name": t["name"], "proj": it["label"]}, [], ""
        return None, [{"kind": "tab", "id": t["key"], "label": t["name"], "sub": it["label"]} for t in mine[:6]], \
            f"O projeto {it['label']} tem {len(mine)} abas abertas."

    # -- mensagem curta, sem rascunho -----------------------------------------------------------
    async def try_message(self, raw):
        """True se tratou a mensagem como comando de gerenciamento (ou abriu o cartão de confirmação)."""
        a = analyze(raw)
        if not a.get("found"):
            return False
        it, bot = a["intent"], self.bot
        if a["position"] == "only":
            if bot.agent is not None and it["intent"] in ("list_tabs", "list_projects") and not it.get("running_only"):
                return False                  # com o agente do bot (P46/P47), listar/cancelar seguem por ele
            if it["intent"] == "create_tab" and not it.get("proj"):
                return False                  # sem projeto: o interpretador de sempre pergunta
            return await self._only(it)
        if it["intent"] not in ROUTING or not a["body"].strip():
            return False
        d = self.lp.cs.start(self.lp.cid, None, [raw], source="text")
        if not await self.card(d):
            self.lp.cs.drop(self.lp.cid)
            return False
        return True

    async def _only(self, it):
        bot, k = self.bot, it["intent"]
        bot.store.audit("route_only", intent=k)
        if k == "list_projects" and not it.get("running_only"):
            await bot.run_tool("list_projects", {}, via="route")
        elif k == "list_projects" and it.get("running_only"):
            tabs = [t for t in await bot.backend.tabs() if t["state"] in ("working", "waiting")]
            by = {}
            for t in tabs:
                by.setdefault(t.get("project", ""), []).append(t)
            await bot.say("\n".join(f"📁 {p} — {len(ts)} aba(s) executando" for p, ts in by.items())
                          if by else "Nenhum projeto com execução em andamento agora.")
        elif k == "list_tabs":
            if it.get("running_only"):
                tabs = [t for t in await bot.backend.tabs() if t["state"] in ("working", "waiting")]
                if not tabs:
                    await bot.say("Nenhuma aba executando agora.")
                else:
                    await bot.say("\n".join(f"⚙️ {t['name']} ({t.get('project', '')}) — {bot._fmt_tab(t)}" for t in tabs))
            else:
                await bot.run_tool("list_tabs", {}, via="route")
        elif k == "stop":
            if it.get("tgt"):
                await bot.run_tool("stop_tab", {"target": it["tgt"]}, via="route")
            else:
                tabs = [t for t in await bot.backend.tabs() if t["state"] in ("working", "waiting")]
                if not tabs:
                    await bot.say("Nenhuma aba está executando agora; nada a cancelar.")
                elif len(tabs) == 1:
                    await bot.run_tool("stop_tab", {}, via="route", pick={"kind": "tab", "id": tabs[0]["key"]})
                else:
                    await bot._ask_choice("stop_tab", {}, [{"kind": "tab", "id": t["key"], "label": t["name"],
                                                           "sub": t.get("project", "")} for t in tabs], "qual execução cancelar")
        elif k == "create_tab":
            proj = it.get("proj", "")
            if not proj:
                await bot.say("Para qual projeto? Ex.: “crie uma aba pro lowtax”.")
                return True
            tgt, cands, warn = await self._resolve("create_tab", proj)
            if tgt and it.get("exec"):                  # "crie uma aba no X e execute esse prompt": falta o prompt
                await self.lp.on_button({"lp": "target", "kind": "new", "id": tgt["id"], "name": tgt["name"],
                                         "proj": tgt["proj"]})
            elif tgt:
                await bot.run_tool("create_tab", {"project": tgt["proj"]}, via="route",
                                   pick={"kind": "project", "id": tgt["id"], "label": tgt["proj"]})
            elif cands:
                await bot._ask_choice("create_tab", {}, [dict(c, kind="project") for c in cands], "projeto")
            else:
                await bot.say(warn + " /projetos mostra o que existe. Nada foi criado.")
        else:                                           # send_to / continue sem prompt: abre o modo prompt longo
            q = it.get("tgt") or it.get("proj") or ""
            tgt, cands, warn = await self._resolve(k, q)
            if tgt:
                await self.lp.on_button({"lp": "target", "kind": tgt["kind"], "id": tgt["id"], "name": tgt["name"]})
            elif cands:
                await self._ask_dest(None, cands, warn)
            else:
                await bot.say((warn or "Destino não identificado.") + " Nada foi enviado.")
        return True

    # -- cartão de confirmação -------------------------------------------------------------------
    def _analysis(self, d):
        full = self.lp.cs.text(d)
        a = analyze(full, caption=d.get("cap"))
        if not a.get("found") or a["intent"]["intent"] not in ROUTING:
            return full, None
        if not a["body"].strip():
            return full, None
        return full, a

    def has_route(self, d):
        return not d.get("route_off") and self._analysis(d)[1] is not None

    def auto_name(self, d, full):
        """Nome sugerido 'Projeto — P97.2.2' para aba nova sem nome definido (vazio = padrão do Órbita)."""
        tgt = d.get("target") or {}
        proj = tgt.get("proj") or str(tgt.get("name", "")).replace("nova aba em ", "")
        num = detect_prompt_number(full, d.get("filename", ""))
        return suggest_name(proj, num) if (num and proj) else ""

    async def card(self, d, fresh=True, head=""):
        """Mostra a interpretação e pede confirmação. False = não há comando de roteamento (segue normal)."""
        if d.get("route_off"):
            return False
        full, a = self._analysis(d)
        if a is None:
            return False
        it = a["intent"]
        q = it.get("proj") if it["intent"] in ("create_tab", "continue") else it.get("tgt")
        old = d.get("route") or {}
        tgt, cands, warn = (old.get("target"), [], "") if (old.get("fp") == fingerprint(full) and old.get("target")) \
            else await self._resolve(it["intent"], q)
        number = detect_prompt_number(a["body"], d.get("filename", ""))
        proj = (tgt or {}).get("proj") or (q or "").strip().title()
        name = old.get("name") if (old.get("fp") == fingerprint(full) and old.get("name") is not None) else \
            (suggest_name(proj, number) if (tgt and tgt["kind"] == "new" and number) else "")
        d["route"] = {"fp": fingerprint(full), "intent": it["intent"], "line": it["line"], "position": a["position"],
                      "target": tgt, "name": name, "number": number, "cands": cands, "warn": warn}
        d["state"] = "composing"
        self.lp.cs.touch(d)
        self.bot.store.audit("route_card", intent=it["intent"], position=a["position"], chars=len(a["body"]),
                             resolved=bool(tgt))
        text, rows = self._card_view(d, a)
        await self.bot.say((head + "\n" if head else "") + text, rows)
        return True

    def _card_view(self, d, a):
        r, reg = d["route"], self.bot.reg
        pos = {"start": "no começo", "end": "no fim", "caption": "na legenda do arquivo"}.get(r["position"], "")
        body = a["body"]
        pv = body.strip().replace("\n", " ⏎ ")
        pv = pv[:PREVIEW] + ("…" if len(pv) > PREVIEW else "")
        t = r["target"]
        L = ["🧭 Entendi um comando de gerenciamento junto do prompt.",
             f"Comando de gerenciamento: “{r['line']}” ({pos})"]
        if t:
            if t["kind"] == "new":
                L.append(f"Projeto: {t['proj']} → NOVA aba")
                L.append(f"Nome sugerido da aba: {r['name'] or '(padrão do Órbita)'}")
            else:
                L.append(f"Projeto: {t.get('proj', '')} → aba existente “{t['name']}”")
        else:
            L.append("Destino: ⚠️ " + (r["warn"] or "não resolvido") + " Escolha abaixo.")
        L.append(f"Número do prompt: {'P' + r['number'] if r['number'] else 'não identificado'}")
        L.append(f"Prompt técnico: {_fmt_n(len(body))} caracteres · {len(d['parts'])} parte(s)")
        L.append(f"Prévia: {pv}")
        L.append("Nada foi executado. Só a linha do comando sai do texto; o restante vai idêntico ao Claude.")
        b = lambda label, act, **kw: [{"text": label, "callback_data": "c:" + reg({"lp": act, "d": d["id"], **kw})}]
        rows = []
        if t:
            rows.append(b("✅ Criar aba e executar prompt" if t["kind"] == "new" else f"✅ Executar em “{t['name']}”"[:60], "rexec"))
            if t["kind"] == "new":
                rows.append(b("📄 Criar aba sem executar", "rcreate"))
        rows.append(b("🔀 Alterar destino", "rchg"))
        if not t or t["kind"] == "new":
            rows.append(b("✏️ Editar nome", "rname"))
        rows.append(b("👁 Visualizar prompt", "rview"))
        rows.append(b("↩️ Enviar tudo como prompt", "rraw"))
        rows.append(b("✖ Cancelar", "cancel"))
        return "\n".join(L), rows

    async def _ask_dest(self, d, cands, warn):
        reg = self.bot.reg
        rows = []
        for c in cands[:8]:
            kind = "new" if c["kind"] == "new" else c["kind"]
            icon = {"tab": "💬", "project": "📁", "new": ""}[kind]
            label = c["label"] if kind == "new" else f"{icon} {c['label']}" + (f" ({c['sub']})" if c.get("sub") and c["sub"] != c["label"] else "")
            rows.append([{"text": label[:60], "callback_data": "c:" + reg(
                {"lp": "rpick", "d": d["id"] if d else "", "kind": c["kind"], "id": c["id"], "label": c["label"]})}])
        rows.append([{"text": "✖ Cancelar", "callback_data": "c:" + reg({"lp": "cancel", "d": d["id"] if d else ""})}])
        await self.bot.say((warn + " " if warn else "") + "Em qual destino?", rows)

    async def pick_no_draft(self, p):
        items, tabs = await self.bot._items(("tab", "project"))
        if p["kind"] == "new":
            t = {"kind": "new", "id": p["id"], "name": f"nova aba em {p['label']}"}
        else:
            t, cands, warn = self._expand("send_to", {"kind": p["kind"], "id": p["id"], "label": p["label"]}, tabs)
            if not t:
                return await (self._ask_dest(None, cands, warn) if cands else self.bot.say(warn))
        await self.lp.on_button({"lp": "target", "kind": t["kind"], "id": t["id"], "name": t["name"]})

    # -- botões -------------------------------------------------------------------------------------
    async def on_button(self, act, p, d):
        r = d.get("route") or {}
        if d["state"] != "composing":
            return await self.bot.say("Esse prompt já foi enviado para execução. Não envio duas vezes.")
        full, a = self._analysis(d)
        if act != "rraw" and (a is None or r.get("fp") != fingerprint(full)):
            return (await self.card(d)) or await self.bot.say("O texto mudou; revisei: não há mais comando.", self.lp._panel(d))
        if act == "rview":
            body = a["body"]
            if len(body) <= 3500:
                return await self.bot.say("👁 Prompt que irá ao Claude (" + _fmt_n(len(body)) + " caracteres):\n\n" + body,
                                          self._card_view(d, a)[1])
            await self.bot.api.send_document(self.lp.cid, "prompt-tecnico.md", body.encode("utf-8"),
                                             f"Prompt que irá ao Claude ({_fmt_n(len(body))} caracteres)")
            return await self.bot.say("👁 Prompt técnico enviado em arquivo.", self._card_view(d, a)[1])
        if act == "rraw":
            d["route_off"] = True
            d.pop("route", None)
            self.lp.cs.touch(d)
            self.bot.store.audit("route_off")
            return await self.bot.say("↩️ Ok: nada será separado; o texto inteiro seguirá como prompt. Escolha o destino/Executar.",
                                      self.lp._panel(d))
        if act == "rname":
            d["await_name"] = True
            self.lp.cs.touch(d)
            return await self.bot.say("✏️ Digite o novo nome da aba (uma linha, até 80 caracteres). “-” volta ao padrão.")
        if act == "rchg":
            items, tabs = await self.bot._items(("tab", "project"))
            cands = [{"kind": "new", "id": i["id"], "label": f"➕ Nova aba em {i['label']}", "sub": ""}
                     for i in items if i["kind"] == "project"][:5]
            cands += [{"kind": "tab", "id": i["id"], "label": i["label"], "sub": i.get("sub", "")}
                      for i in items if i["kind"] == "tab"][:8]
            return await self._ask_dest(d, cands, "")
        if act == "rpick":
            kind = p["kind"]
            if kind == "new":
                t = {"kind": "new", "id": p["id"], "name": f"nova aba em {p['label']}", "proj": p["label"].replace("➕ Nova aba em ", "")}
            else:
                items, tabs = await self.bot._items(("tab", "project"))
                if kind == "project":
                    t, cands, warn = self._expand(r.get("intent", "send_to"), {"kind": "project", "id": p["id"], "label": p["label"]}, tabs)
                else:
                    t, cands, warn = self._expand("send_to", {"kind": "tab", "id": p["id"], "label": p["label"]}, tabs)
                if not t:
                    return await self._ask_dest(d, cands, warn) if cands else await self.bot.say(warn)
            r["target"], r["cands"], r["warn"] = t, [], ""
            if t["kind"] == "new" and not r.get("name") and r.get("number"):
                r["name"] = suggest_name(t["proj"], r["number"])
            if t["kind"] != "new":
                r["name"] = ""
            self.lp.cs.touch(d)
            return await self.bot.say(*self._card_view(d, a))
        if act == "rcreate":
            t = r.get("target")
            if not t or t["kind"] != "new":
                return await self.bot.say("Escolha antes um projeto para a nova aba.", self._card_view(d, a)[1])
            async with self.lp._lock:
                if d.get("tab_created"):
                    return await self.bot.say("A aba já foi criada; não crio de novo.", self.lp._panel(d))
                d["tab_created"] = True
                self.lp.cs.touch(d)
                try:
                    key = await self.bot.backend.create_tab(t["id"], r.get("name") or "")
                except Exception as e:   # noqa: BLE001
                    d["tab_created"] = False
                    self.lp.cs.touch(d)
                    return await self.bot.say("❌ Não consegui criar a aba: " + str(e)[:200] + "\nNada foi enviado.",
                                              self._card_view(d, a)[1])
                name = next((x["name"] for x in await self.bot.backend.tabs() if x["key"] == key), r.get("name") or t["name"])
                d["target"] = {"kind": "tab", "id": key, "name": name}
                d["final"], d["routed"], d["final_fp"] = a["body"], r["line"], fingerprint(full)
                self.lp.cs.touch(d)
            self.bot.store.audit("route_create_only", chars=len(a["body"]))
            return await self.bot.say(f"📄 Aba “{name}” criada. O prompt ({_fmt_n(len(a['body']))} caracteres) ficou guardado "
                                      "e NÃO foi executado. Toque em Executar prompt quando quiser.", self.lp._panel(d))
        if act == "rexec":
            t = r.get("target")
            if not t:
                return await self.bot.say("Escolha o destino antes de executar.", self._card_view(d, a)[1])
            d["target"] = {"kind": t["kind"], "id": t["id"], "name": t["name"]}
            d["final"], d["final_fp"] = a["body"], fingerprint(full)
            d["tab_name"] = r.get("name") or ""
            d["routed"] = r["line"]
            self.lp.cs.touch(d)
            return await self.lp._exec(d)

    async def on_name(self, d, raw):
        d["await_name"] = False
        r = d.get("route") or {}
        name = "" if raw.strip() == "-" else clean_name(raw)
        r["name"] = name
        d["route"] = r
        self.lp.cs.touch(d)
        full, a = self._analysis(d)
        if a is None:
            return await self.bot.say("Não há mais comando de roteamento.", self.lp._panel(d))
        await self.bot.say(*self._card_view(d, a))
