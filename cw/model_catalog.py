# -*- coding: utf-8 -*-
"""Órbita P10.1.30 - catálogo dinâmico de modelos Claude.

Fonte da lista: o PRÓPRIO Claude Code instalado. A resposta do pedido de controle `initialize`
(o mesmo que o SDK faz ao abrir uma sessão) traz `models`: os modelos que o CLI oferece para a
conta logada, com o id resolvido dos aliases (opus/sonnet/haiku/fable). Não envia prompt, não gasta
inferência, não usa API paga nem endpoint privado.

Este módulo é PURO (sem SDK, sem rede): o sondador (`probe`) é injetado por quem o usa, o que permite
testar descoberta, falha, timeout, cache e backoff com respostas simuladas.

Garantias:
  * nada aqui bloqueia a inicialização nem o envio de mensagens (tudo roda em segundo plano);
  * a última lista válida fica em disco e continua valendo se a consulta falhar;
  * a conta (e-mail/organização) que vem na mesma resposta NUNCA é lida nem gravada;
  * um modelo só é `verified` quando o CLI o listou; os demais ficam "não verificado".
"""
import asyncio
import json
import os
import re
import time

REFRESH_OK_SECONDS = 6 * 3600       # consulta periódica quando tudo deu certo
BACKOFF_BASE_SECONDS = 300          # 5 min, dobra a cada falha seguida
BACKOFF_MAX_SECONDS = 6 * 3600
MANUAL_MIN_GAP_SECONDS = 15         # "Atualizar modelos" repetido não dispara outro processo
PROBE_TIMEOUT_SECONDS = 25
NEW_BADGE_SECONDS = 14 * 24 * 3600  # "novo" some sozinho depois de 14 dias
MAX_DISCOVERED = 60
MAX_CUSTOM = 20

# id/alias aceito: começa com letra/dígito (nunca "-": viraria opção do CLI), só [A-Za-z0-9._:@\[\]-],
# sem espaço, aspas, ;, &, |, $, `, <, >, (, ), barras. Vai ao CLI como UM argumento (lista), nunca
# concatenado em comando de shell.
MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@\[\]-]{0,99}$")


def validate_model_id(raw):
    """(ok, id_limpo, erro_pt). Só formato; não diz se o modelo existe."""
    s = raw.strip() if isinstance(raw, str) else ""
    if not s:
        return False, "", "Digite o ID do modelo."
    if len(s) > 100:
        return False, "", "ID muito longo (máximo 100 caracteres)."
    if re.search(r"\s", s):
        return False, "", "O ID não pode ter espaços."
    if s[0] in "-_.:@[]":
        return False, "", "O ID deve começar com letra ou número."
    if not MODEL_ID_RE.match(s):
        return False, "", "ID inválido: use só letras, números e . _ - : @ [ ]."
    return True, s, ""


def _norm(mid):
    from model_status import norm_model_id
    return norm_model_id(mid)


def _clean_text(v, limit=160):
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(v or "")).strip()[:limit]


def parse_cli_models(raw_models):
    """Resposta do `initialize` (`models`) -> {"models": [...], "aliases": {alias: id}}.

    Cada item do CLI tem value (alias ou id), resolvedModel, displayName, description e flags.
    Só ids de formato válido entram; dedup por id normalizado; "default" (= o alias recomendado) não vira linha.
    Lança ValueError se a estrutura não for uma lista utilizável (para a consulta contar como falha)."""
    if not isinstance(raw_models, list) or not raw_models:
        raise ValueError("lista de modelos ausente ou vazia")
    rows, aliases, seen = [], {}, set()
    for m in raw_models:
        if not isinstance(m, dict):
            continue
        value = str(m.get("value") or "").strip()
        resolved = str(m.get("resolvedModel") or value).strip()
        if not validate_model_id(resolved)[0]:
            continue
        if value and value != resolved and validate_model_id(value)[0]:
            aliases[value.lower()] = resolved
        if value.lower() == "default":
            continue
        nid = _norm(resolved)
        if not nid or nid in seen:
            continue
        seen.add(nid)
        disp = _clean_text(m.get("displayName"), 60) or resolved
        name = disp if disp.lower().startswith("claude") else "Claude " + disp
        rows.append({"id": resolved, "name": name, "description": _clean_text(m.get("description")),
                     "supports_effort": bool(m.get("supportsEffort"))})
        if len(rows) >= MAX_DISCOVERED:
            break
    if not rows:
        raise ValueError("nenhum modelo válido na resposta")
    return {"models": rows, "aliases": aliases}


def merge_models(base, discovered, custom=(), first_seen=None, now=None, requirement=None, cli_version=""):
    """Lista final do seletor (única, compartilhada por abas, Configurações e padrão das abas novas).

    base:       modelos já conhecidos (API real ou lista embutida), dicts com id/name/description/preço.
    discovered: linhas de `parse_cli_models` (o que o CLI listou para a conta).
    custom:     ids digitados pelo usuário e lembrados.
    requirement(id) -> {"min","level","evidence"} | None;  cli_version: versão instalada (texto).
    Cada linha ganha: source (cli|api|built-in|custom), verified, is_new, min_cli, cli_warning.
    IDs já gravados (base) são preservados exatamente; modelos novos entram no topo."""
    now = now or time.time()
    first_seen = first_seen or {}
    disc = {_norm(d["id"]): d for d in (discovered or [])}
    out, used = [], set()
    from cw.claude_runtime import parse_version, version_str
    cur = parse_version(cli_version)

    def decorate(row, source, verified):
        r = dict(row)
        nid = _norm(r["id"])
        r["source"] = source
        r["verified"] = bool(verified)
        ts = first_seen.get(nid)
        r["is_new"] = bool(verified and ts and (now - float(ts)) < NEW_BADGE_SECONDS and source == "cli")
        req = requirement(r["id"]) if requirement else None
        if req and req.get("min"):
            r["min_cli"] = req["min"]
            need = parse_version(req["min"])
            if cur and need and cur < need:
                r["cli_warning"] = ("Exige Claude Code %s ou mais novo; o instalado é %s. "
                                    "Atualize em Diagnóstico → Motor Claude." % (req["min"], version_str(cur)))
        return r

    new_rows = []
    for nid, d in disc.items():
        if any(_norm(b["id"]) == nid for b in base):
            continue
        new_rows.append(decorate({"id": d["id"], "name": d["name"], "description": d.get("description", "")},
                                 "cli", True))
        used.add(nid)
    out.extend(new_rows)
    for b in base:
        nid = _norm(b["id"])
        if nid in used:
            continue
        used.add(nid)
        verified = nid in disc
        src = b.get("source") or "built-in"
        out.append(decorate(b, "cli" if verified and src == "built-in" else src, verified))
    for cid in custom or []:
        nid = _norm(cid)
        if nid in used:
            continue
        used.add(nid)
        out.append(decorate({"id": cid, "name": cid, "description": "ID personalizado"}, "custom", False))
    return out


class ModelCatalog:
    """Estado + cache persistente da descoberta. Um único voo por vez; falha NÃO apaga a última lista boa."""

    def __init__(self, path=None, clock=time.time):
        self.path = path
        self._clock = clock
        self._lock = None            # criado sob demanda dentro do loop
        self._inflight = None
        self.data = {"models": [], "aliases": {}, "cli_version": "", "last_ok": 0.0, "last_try": 0.0,
                     "error": "", "fails": 0, "next_try": 0.0, "first_seen": {}, "custom": []}
        self._load()

    # -- persistência -------------------------------------------------
    def _load(self):
        if not self.path:
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                return
            for k, v in d.items():
                if k in self.data and isinstance(v, type(self.data[k])):
                    self.data[k] = v
            # cache corrompido/adulterado: refiltra tudo que vem do disco
            self.data["models"] = [m for m in self.data["models"] if isinstance(m, dict)
                                   and validate_model_id(m.get("id"))[0]][:MAX_DISCOVERED]
            self.data["custom"] = [c for c in self.data["custom"] if validate_model_id(c)[0]][:MAX_CUSTOM]
        except Exception:
            pass

    def _save(self):
        if not self.path:
            return
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            tmp = f"{self.path}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except Exception:
            pass

    # -- consulta -----------------------------------------------------
    @property
    def discovered(self):
        return list(self.data["models"])

    @property
    def aliases(self):
        return dict(self.data["aliases"])

    @property
    def custom(self):
        return list(self.data["custom"])

    def due(self):
        return self._clock() >= float(self.data["next_try"] or 0)

    def status(self):
        d = self.data
        return {"last_ok": d["last_ok"] or None, "last_try": d["last_try"] or None, "error": d["error"],
                "cli_version": d["cli_version"], "fails": d["fails"],
                "source": "cli" if d["models"] else "none", "count": len(d["models"]),
                "refreshing": self._inflight is not None and not self._inflight.done()}

    # -- escrita ------------------------------------------------------
    def add_custom(self, model_id, known_ids=()):
        ok, mid, _ = validate_model_id(model_id)
        if not ok:
            return False
        nid = _norm(mid)
        if any(_norm(k) == nid for k in known_ids) or any(_norm(c) == nid for c in self.data["custom"]):
            return True
        self.data["custom"] = (self.data["custom"] + [mid])[-MAX_CUSTOM:]
        self._save()
        return True

    def record_success(self, parsed, cli_version="", builtin_ids=()):
        now = self._clock()
        builtin = {_norm(i) for i in builtin_ids}
        fs = self.data["first_seen"]
        for m in parsed["models"]:
            nid = _norm(m["id"])
            # "novo" = o CLI listou e o Órbita ainda não conhecia (nem embutido, nem em consulta anterior)
            if nid not in fs and nid not in builtin:
                fs[nid] = now
        self.data.update(models=parsed["models"], aliases=parsed["aliases"], cli_version=cli_version or "",
                         last_ok=now, last_try=now, error="", fails=0, next_try=now + REFRESH_OK_SECONDS)
        self._save()

    def record_failure(self, err):
        now = self._clock()
        self.data["fails"] = int(self.data["fails"]) + 1
        delay = min(BACKOFF_BASE_SECONDS * (2 ** (self.data["fails"] - 1)), BACKOFF_MAX_SECONDS)
        self.data.update(last_try=now, error=_clean_text(err, 200), next_try=now + delay)
        self._save()

    async def refresh(self, probe, force=False, builtin_ids=(), timeout=PROBE_TIMEOUT_SECONDS):
        """Roda a consulta (probe: async -> (raw_models, cli_version)). Deduplica chamadas simultâneas;
        sem `force` respeita o backoff; com `force` (botão) só exige um intervalo mínimo. Nunca lança."""
        if self._inflight is not None and not self._inflight.done():
            await asyncio.shield(self._inflight)
            return self.status()
        now = self._clock()
        if force:
            if now - float(self.data["last_try"] or 0) < MANUAL_MIN_GAP_SECONDS:
                return self.status()
        elif not self.due():
            return self.status()
        self._inflight = asyncio.ensure_future(self._run(probe, builtin_ids, timeout))
        await asyncio.shield(self._inflight)
        return self.status()

    async def _run(self, probe, builtin_ids, timeout):
        try:
            raw, ver = await asyncio.wait_for(probe(), timeout=timeout)
            self.record_success(parse_cli_models(raw), ver, builtin_ids)
        except asyncio.TimeoutError:
            self.record_failure("tempo esgotado ao consultar o Claude Code")
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - qualquer falha vira backoff + mensagem curta
            self.record_failure("%s: %s" % (type(e).__name__, e))
