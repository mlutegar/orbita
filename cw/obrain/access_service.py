"""P10.1.11 — Integração do acesso de leitura ao serviço do Brain (configuração, permissões, rodadas de consulta no turno).

Configuração em `config.json["access"]`:
  enabled      bool  (padrão True)  chave geral
  roots        [{id, path, label, projects[]}]  pastas EXTRAS autorizadas (projects vazio = todos os Brains)
  cross        {chave_do_projeto: [chaves autorizadas] | ["*"]}  quem pode consultar o conhecimento de quem
  restricted   [chaves]  projetos que NUNCA podem ser consultados por outro Brain
  cross_all    bool  (padrão False)  P10.1.39: "Acesso total entre projetos" — todo Brain consulta todos os projetos (somente leitura)
  cross_folders bool (padrão False)  P10.1.39: além da base, permite find/grep/read/list nas PASTAS dos projetos consultáveis (somente leitura)
  schema       int   2 = migrado pelo P10.1.39
Precedência: restrito > configuração por Brain (`cross[req]`: ["*"]=Todos, []=Nenhum, [chaves]=Escolher) > acesso total > padrão (nenhum).
  aliases      {chave: [apelidos]}  nomes alternativos para "consulte o Brain da X"
Sem autorização explícita (cross ou cross_all), nenhum Brain consulta outro. O mesmo computador/repositório NÃO basta.
"""
from __future__ import annotations

import asyncio
import os
import shutil
import threading
import time
import uuid

from . import access as acc
from . import context as ctx
from . import kb
from .store import GLOBAL_KEY

OP_LABEL = {"list": "Pesquisando arquivos", "find": "Pesquisando arquivos", "grep": "Pesquisando arquivos", "read": "Lendo arquivo",
            "stat": "Pesquisando arquivos", "kb": "Consultando documentação", "project": "Consultando outro Brain", "exec": "Consultando execuções", "execucao": "Consultando execuções"}


class AccessMixin:
    # ── infraestrutura ───────────────────────────────────────────────────────
    def _acc(self) -> acc.AccessEngine:
        e = getattr(self, "_access_engine", None)
        if e is None:
            e = self._access_engine = acc.AccessEngine(self, acc.Audit(os.path.join(self.dir, "access_audit.jsonl")))
        return e

    def access_cfg(self) -> dict:
        a = dict(self.load_cfg().get("access") or {})
        a.setdefault("enabled", True)
        a.setdefault("roots", [])
        a.setdefault("cross", {})
        a.setdefault("restricted", [])
        a.setdefault("aliases", {})
        a["cross_all"] = bool(a.get("cross_all", False))
        a["cross_folders"] = bool(a.get("cross_folders", False))
        return a

    def _migrate_access(self):
        """P10.1.39 — idempotente. Preserva `cross`/`restricted` como estão (viram a configuração por Brain do modo avançado); o acesso total
        começa DESLIGADO e as pastas de outros projetos também. Antes de gravar, guarda cópia do config.json (uma vez)."""
        c = self.load_cfg()
        a = c.get("access")
        if not isinstance(a, dict) or int(a.get("schema") or 1) >= 2:
            return
        try:
            d = os.path.join(self.dir, "backups", "pre-migracao")
            os.makedirs(d, exist_ok=True)
            dst = os.path.join(d, "config.p10139.json")
            if not os.path.exists(dst) and os.path.exists(self.cfg_path):
                shutil.copy2(self.cfg_path, dst)
        except OSError:
            return          # sem backup não migra; refeito no próximo início (os padrões já valem em memória)

        def go(cfg):
            ac = cfg.setdefault("access", {})
            if int(ac.get("schema") or 1) >= 2:
                return
            ac.setdefault("cross_all", False)
            ac.setdefault("cross_folders", False)
            ac["schema"] = 2
        self._mutate(go)

    def _project_name(self, cfg, key) -> str:
        if key == GLOBAL_KEY:
            return "Órbita Brain (global)"
        e = (cfg.get("projects") or {}).get(key)
        a = (cfg.get("associations") or {}).get(key) or {}
        return (e or {}).get("name") or a.get("title") or os.path.basename(str(key).rstrip("/\\")) or "Projeto"

    def access_label(self, key) -> str:
        return self._project_name(self.load_cfg(), key)

    def access_roots(self, key) -> list[dict]:
        """Pastas que o Brain de `key` pode LER: diretório do projeto, base de conhecimento (só a pasta do projeto + global autorizada) e extras."""
        cfg = self.load_cfg()
        a = self.access_cfg()
        roots, seen = [], set()

        def add(path, label, kind):
            if not path or not os.path.isdir(path):
                return
            try:
                rp = os.path.normcase(os.path.realpath(path))
            except OSError:
                return
            if rp in seen:
                return
            seen.add(rp)
            roots.append({"path": os.path.abspath(path), "label": label, "kind": kind})
        if key != GLOBAL_KEY:
            pp = self.project_path(key) or (key if isinstance(key, str) and os.path.isabs(key) else None)
            too_broad = False
            try:        # o diretório do projeto nunca pode ser a raiz de um disco nem a pasta pessoal inteira (acesso amplo demais)
                rp = os.path.realpath(pp) if pp else ""
                too_broad = bool(rp) and (os.path.dirname(rp) == rp or os.path.normcase(rp) == os.path.normcase(os.path.realpath(os.path.expanduser("~"))))
            except OSError:
                pass
            if pp and not too_broad and not acc.is_sensitive_rel(os.path.basename(pp.rstrip("/\\"))):
                add(pp, f"Projeto {self._project_name(cfg, key)}", "project")
        res = self._resolve_kb(cfg, key)
        if res:
            try:
                if res["project"]:
                    b, pid = res["project"]
                    reg = kb.load_registry(b["path"])
                    add(os.path.join(b["path"], kb.project_dir(reg, pid)), "Base de conhecimento (projeto)", "kb")
                for b in res["globals"]:
                    reg = kb.load_registry(b["path"])
                    add(os.path.join(b["path"], reg["layout"]["global_dir"]), "Base de conhecimento (global)", "kb")
            except Exception:       # noqa: BLE001 — base ilegível não derruba o turno
                pass
        for r in a["roots"]:
            if not r.get("projects") or key in r["projects"]:
                add(r.get("path"), r.get("label") or os.path.basename(r.get("path", "").rstrip("/\\")) or "Pasta autorizada", "extra")
        return roots

    def access_known_projects(self, key) -> list[dict]:
        cfg = self.load_cfg()
        out = []
        for k, e in (cfg.get("projects") or {}).items():
            if k != key:
                out.append({"key": k, "name": e.get("name") or os.path.basename(str(e.get("path", "")).rstrip("/\\"))})
                for al in (cfg.get("access") or {}).get("aliases", {}).get(k, []):
                    out.append({"key": k, "name": al})
        return [o for o in out if o["name"]]

    def _name_index(self, cfg):
        idx = {}
        a = cfg.get("access") or {}
        for k, e in (cfg.get("projects") or {}).items():
            names = {e.get("name") or "", os.path.basename(str(e.get("path", "")).rstrip("/\\"))}
            asc = (cfg.get("associations") or {}).get(k) or {}
            names |= {asc.get("title") or "", asc.get("project_id") or ""}
            names |= set(a.get("aliases", {}).get(k, []))
            idx[k] = {n for n in names if n}
        return idx

    def access_resolve_project(self, name: str, requester) -> dict:
        cfg = self.load_cfg()
        q = ctx.norm_text(name).strip()
        if not q:
            return {"status": "none"}
        idx = self._name_index(cfg)
        exact = [k for k, ns in idx.items() if q in {ctx.norm_text(n).strip() for n in ns}]
        cands = exact
        if not cands:
            qt = ctx.tokens(q) or set(q.split())
            cands = [k for k, ns in idx.items() if qt and any(qt <= (ctx.tokens(n) | set(ctx.norm_text(n).split())) for n in ns)]
        if len(cands) > 1 and requester in cands:       # prefere outro projeto quando o nome também casa com o próprio
            cands = [c for c in cands if c != requester] or cands
        if len(cands) == 1:
            return {"status": "ok", "key": cands[0], "name": self._project_name(cfg, cands[0])}
        if len(cands) > 1:
            return {"status": "ambiguo", "names": sorted({self._project_name(cfg, c) + f" ({idx[c] and sorted(idx[c])[0]})" for c in cands})[:6]}
        return {"status": "none"}

    def access_cross_decision(self, requester, target) -> tuple[bool, str, str]:
        """(permitido, via, motivo). Precedência: restrito > por Brain > acesso total > padrão (nenhum). Aplicada no servidor a cada operação."""
        if requester == target:
            return True, "proprio", ""
        a = self.access_cfg()
        name = self.access_label(target)
        if target in a["restricted"]:
            return False, "restrito", f"O projeto '{name}' é restrito: outros Brains não podem consultá-lo."
        if requester in a["cross"]:
            allowed = a["cross"].get(requester) or []
            if "*" in allowed or target in allowed:
                return True, "brain", ""
            return False, "brain", (f"Este Brain não tem permissão para consultar '{name}' (configuração por Brain). O usuário pode ajustar em "
                                    "Configurações → Órbita Brain → Acesso a arquivos e entre projetos.")
        if a["cross_all"]:
            return True, "total", ""
        return False, "padrao", (f"Sem autorização para consultar '{name}' a partir deste Brain. O usuário pode autorizar em "
                                 "Configurações → Órbita Brain → Acesso a arquivos e entre projetos.")

    def access_cross_denied(self, requester, target) -> str:
        """'' se `requester` pode consultar o conhecimento de `target`; senão o motivo (mostrado ao modelo e ao usuário)."""
        return self.access_cross_decision(requester, target)[2]

    def access_other_roots(self, requester, target) -> tuple[list[dict], str]:
        """(raízes, motivo). Pastas LEGÍVEIS de OUTRO projeto: só o diretório do projeto, só com cross_folders ligado e o alvo consultável."""
        ok, _via, why = self.access_cross_decision(requester, target)
        if not ok:
            return [], why
        if not self.access_cfg()["cross_folders"]:
            return [], (f"A leitura das pastas de outros projetos está desligada ('{self.access_label(target)}'); só a base de conhecimento pode ser consultada. "
                        "O usuário pode ligar \"Incluir pastas dos projetos\" em Configurações → Órbita Brain → Acesso a arquivos e entre projetos.")
        own = os.path.realpath(self.dir)
        roots = []
        for r in self.access_roots(target):
            if r["kind"] != "project":
                continue
            rp = os.path.realpath(r["path"])
            if acc.inside(own, rp) or acc.inside(rp, own):      # nunca a pasta de dados do Órbita (nem um projeto que a contenha)
                continue
            roots.append(r)
        if not roots:
            return [], f"O projeto '{self.access_label(target)}' não tem pasta legível."
        return roots, ""

    def access_kb_chunks(self, key, query, target=False) -> list[dict]:
        _, chunks = self._retrieve(key, query, messages=not target)      # P10.1.27.1: mensagens privadas nunca saem em consulta cross-project
        return chunks[:6]

    # ── configuração (rotas) ─────────────────────────────────────────────────
    def access_state(self, key=None) -> dict:
        cfg = self.load_cfg()
        a = self.access_cfg()
        names = self._name_index(cfg)
        def mode(k):
            if k not in a["cross"]:
                return "default"
            c = a["cross"][k] or []
            return "all" if "*" in c else ("some" if c else "none")
        projects = [{"key": k, "name": self._project_name(cfg, k), "restricted": k in a["restricted"], "mode": mode(k),
                     "can_consult": a["cross"].get(k, []), "aliases": a["aliases"].get(k, [])} for k in names]
        out = {"enabled": a["enabled"], "cross_all": a["cross_all"], "cross_folders": a["cross_folders"], "extra_roots": [{"id": r["id"], "label": r["label"], "path": r["path"], "projects": r.get("projects", [])}
                                                          for r in a["roots"]],
               "projects": sorted(projects, key=lambda p: p["name"].lower()),
               "limits": {"rounds": acc.MAX_ROUNDS, "files": acc.MAX_FILES_TURN, "chars": acc.MAX_CHARS_TURN}}
        if key:
            out["roots"] = [{"label": r["label"], "kind": r["kind"], "path": r["path"]} for r in self.access_roots(key)]
        return out

    def access_set_enabled(self, on: bool):
        self._mutate(lambda c: c.setdefault("access", {}).__setitem__("enabled", bool(on)))

    def access_add_root(self, path: str, label: str = "", projects=None) -> dict:
        from .service import ServiceError
        try:
            real = acc.validate_new_root(path, forbidden=(self.dir,))
        except acc.AccessDenied as e:
            raise ServiceError(e.code, e.message, 400)
        label = (label or os.path.basename(real.rstrip("/\\")) or "Pasta")[:60]
        projects = [p for p in (projects or []) if isinstance(p, str)][:50]

        def go(c):
            a = c.setdefault("access", {})
            roots = a.setdefault("roots", [])
            if len(roots) >= 30:
                raise ServiceError("too_many", "Limite de pastas extras atingido.", 400)
            for r in roots:
                if os.path.normcase(r["path"]) == os.path.normcase(real):
                    raise ServiceError("dup", "Esta pasta já está autorizada.", 409)
            r = {"id": "ar_" + uuid.uuid4().hex[:8], "path": real, "label": label, "projects": projects, "added_at": time.time()}
            roots.append(r)
            return r
        r = self._mutate(go)
        self._acc().audit.write({"op": "grant_root", "requester": "usuario", "path": label, "status": "ok"})
        return r

    def access_remove_root(self, rid: str):
        def go(c):
            a = c.setdefault("access", {})
            n = len(a.get("roots", []))
            a["roots"] = [r for r in a.get("roots", []) if r.get("id") != rid]
            return n - len(a["roots"])
        if not self._mutate(go):
            from .service import ServiceError
            raise ServiceError("not_found", "Pasta não encontrada.", 404)
        self._acc().audit.write({"op": "revoke_root", "requester": "usuario", "status": "ok"})

    def access_set_cross(self, requester: str, targets: list, mode: str | None = None):
        """Configuração por Brain. `mode`: default (segue a regra geral) | all (Todos) | none (Nenhum) | some (Escolher). Sem `mode` (legado):
        lista vazia remove a entrada; ["*"] = Todos."""
        known = set((self.load_cfg().get("projects") or {}))
        t = [x for x in (targets or []) if isinstance(x, str) and (x in known or x == "*")][:200]
        if mode not in (None, "default", "all", "none", "some"):
            from .service import ServiceError
            raise ServiceError("bad_mode", "Modo inválido.", 400)

        def go(c):
            a = c.setdefault("access", {})
            cr = a.setdefault("cross", {})
            if mode == "default" or (mode is None and not t):
                cr.pop(requester, None)
            elif mode == "all":
                cr[requester] = ["*"]
            elif mode == "none":
                cr[requester] = []
            else:
                cr[requester] = ["*"] if "*" in t else t
                if mode == "some" and not t:
                    cr[requester] = []
        self._mutate(go)
        self._acc().audit.write({"op": "set_cross", "requester": self.access_label(requester), "status": "ok", "bytes": len(t)})

    def access_set_cross_all(self, on: bool, folders: bool | None = None):
        """"Acesso total entre projetos". Ao LIGAR sem `folders` explícito, as pastas dos projetos também são incluídas (padrão do P10.1.39)."""
        def go(c):
            a = c.setdefault("access", {})
            a["cross_all"] = bool(on)
            if folders is not None:
                a["cross_folders"] = bool(folders)
            elif on:
                a["cross_folders"] = True
            a.setdefault("schema", 2)
        self._mutate(go)
        self._acc().audit.write({"op": "set_cross_all", "requester": "usuario", "status": "ok", "bytes": int(bool(on))})

    def access_set_cross_folders(self, on: bool):
        self._mutate(lambda c: c.setdefault("access", {}).__setitem__("cross_folders", bool(on)))
        self._acc().audit.write({"op": "set_cross_folders", "requester": "usuario", "status": "ok", "bytes": int(bool(on))})

    def access_set_restricted(self, key: str, on: bool):
        def go(c):
            a = c.setdefault("access", {})
            lst = [k for k in a.setdefault("restricted", []) if k != key]
            if on:
                lst.append(key)
            a["restricted"] = lst
        self._mutate(go)

    def access_set_aliases(self, key: str, names: list):
        nm = [n.strip()[:60] for n in (names or []) if isinstance(n, str) and n.strip()][:10]
        self._mutate(lambda c: c.setdefault("access", {}).setdefault("aliases", {}).__setitem__(key, nm))

    def access_audit(self, limit=100) -> list[dict]:
        return self._acc().audit.tail(min(int(limit or 100), 500))

    # ── no turno ─────────────────────────────────────────────────────────────
    async def access_begin(self, key, text, conv_id, *, native) -> dict:
        """Antes do 1º turno: resolve referências EXPLÍCITAS (arquivos/projetos citados). Sem chamada ao modelo."""
        st = {"budget": acc.Budget(), "cancel": threading.Event(), "parts": [], "sources": [], "blocks": [], "native": native, "rounds": 0,
              "ms": 0, "ops": 0}
        t0 = time.perf_counter()
        try:
            results = await asyncio.to_thread(self._acc().run_auto, key, text, st["budget"], st["cancel"], native_ok=native, conv=conv_id)
        except asyncio.CancelledError:      # cancelar a resposta interrompe a varredura em andamento
            st["cancel"].set()
            raise
        if results:
            rendered, sources, blocks = acc.render(results, st["budget"])
            st["parts"].append(acc.AUTO_HEAD + "\n" + rendered)
            st["sources"] += sources
            st["blocks"] += blocks if native else []
            st["ops"] += len(results)
            self.emit({"type": "obrain", "event": "consulta", "conv_id": conv_id, "stage": "done", "label": self._stage_label(results),
                       "sources": sources, "auto": True})
        st["ms"] += int((time.perf_counter() - t0) * 1000)
        return st

    @staticmethod
    def _stage_label(results) -> str:
        for r in results:
            if r.op in OP_LABEL:
                return OP_LABEL[r.op]
        return "Consultando arquivos"

    async def access_rounds(self, st, key, conv_id, r, redo, acc_text):
        """Rodadas pedidas pelo modelo (bloco orbita-consulta). `redo(prompt, blocks)` chama o motor de novo (mesma sessão).
        Sem pedido => nenhuma chamada extra. Devolve o último resultado do motor."""
        while r.ok and st["rounds"] < acc.MAX_ROUNDS and self.access_cfg().get("enabled", True):
            ops = acc.parse_requests(r.text)
            if not ops:
                break
            st["rounds"] += 1
            st["budget"].rounds = st["rounds"]
            label = OP_LABEL.get(str(ops[0].get("op", "")).lower(), "Consultando arquivos")
            self.emit({"type": "obrain", "event": "consulta", "conv_id": conv_id, "stage": "start", "label": label, "n": len(ops)})
            t0 = time.perf_counter()
            try:
                results = await asyncio.to_thread(self._acc().run, key, ops, st["budget"], st["cancel"], native_ok=st["native"], conv=conv_id)
            except asyncio.CancelledError:
                st["cancel"].set()
                raise
            st["ms"] += int((time.perf_counter() - t0) * 1000)
            st["ops"] += len(results)
            rendered, sources, blocks = acc.render(results, st["budget"])
            st["sources"] += sources
            self.emit({"type": "obrain", "event": "consulta", "conv_id": conv_id, "stage": "done", "label": label, "sources": sources})
            last = st["rounds"] >= acc.MAX_ROUNDS
            seg = acc.strip_requests(acc_text["text"] or r.text)      # P10.1.19: o texto público já emitido é preservado como segmento do mesmo turno
            if seg and seg != acc_text.get("last_seg"):
                acc_text["prefix"] = acc_text.get("prefix", "") + seg + f"\n\n_↳ {label}…_\n\n"
                acc_text["last_seg"] = seg
            elif seg:
                acc_text["prefix"] = acc_text.get("prefix", "") + f"_↳ {label}…_\n\n"
            acc_text["text"] = ""
            r = await redo(acc.followup_prompt(rendered, last), blocks if st["native"] else [])
        return r
