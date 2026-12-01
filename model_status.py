"""Disponibilidade de modelos Claude para a conta atual (P33).

Dois jeitos de saber que um modelo não funciona mais:
  1. aposentadoria conhecida (RETIRED: id -> data "AAAA-MM-DD"), sempre vale a partir da data;
  2. o primeiro erro real ("model_not_found" / "There's an issue with the selected model"),
     guardado em disco por 24h. Passadas as 24h o modelo volta a ser selecionável e,
     se ainda estiver quebrado, o próximo erro o marca de novo (sem chamadas extras).

Sem dependências do resto do app para poder ser testado isoladamente.
"""
import datetime
import json
import os
import re
import time

TTL_SECONDS = 24 * 3600

# Modelos aposentados pela Anthropic (o CLI avisa: "Claude Sonnet 4.5 was retired on November 30, 2026").
RETIRED = {
    "claude-sonnet-4-5": "2026-11-30",
}

_ERR_RE = re.compile(r"issue with the selected model \(([^)]+)\)", re.I)


def norm_model_id(mid):
    """Normaliza id p/ comparação: tira prefixo de região/provider, sufixo bedrock e data.

    'us.anthropic.claude-sonnet-4-5-20250929-v1:0' e 'claude-sonnet-4-5' -> 'claude-sonnet-4-5'.
    """
    s = (mid or "").strip().lower()
    if not s:
        return ""
    s = s.rsplit("/", 1)[-1]
    s = re.sub(r"^(us|eu|apac)\.", "", s)
    s = re.sub(r"^anthropic\.", "", s)
    s = re.sub(r"-v\d+:\d+$", "", s)
    s = re.sub(r"[-@]\d{8}$", "", s)
    return s


def model_from_error_text(text):
    """Extrai o id do modelo de 'There's an issue with the selected model (X)...'. None se não casar."""
    m = _ERR_RE.search(text or "")
    return m.group(1).strip() if m else None


def is_model_error(error_field=None, text=None):
    """True se a resposta do SDK é o erro de modelo indisponível."""
    if (error_field or "") == "model_not_found":
        return True
    return bool(_ERR_RE.search(text or ""))


class ModelStatus:
    def __init__(self, path=None, clock=time.time):
        self.path = path
        self._clock = clock
        self._learned = {}          # norm id -> {"ts": float, "reason": str}
        self._load()

    # -- persistência -------------------------------------------------
    def _load(self):
        if not self.path:
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
            self._learned = {k: v for k, v in data.items() if isinstance(v, dict) and "ts" in v}
        except Exception:
            self._learned = {}

    def _save(self):
        if not self.path:
            return
        try:
            tmp = f"{self.path}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._learned, f)
            os.replace(tmp, self.path)
        except Exception:
            pass

    # -- consulta -----------------------------------------------------
    def _retired(self, nid):
        date = RETIRED.get(nid)
        if not date:
            return False
        try:
            when = datetime.datetime.strptime(date, "%Y-%m-%d").timestamp()
        except ValueError:
            return False
        return self._clock() >= when

    def reason(self, model):
        """Texto do motivo se indisponível, senão None."""
        nid = norm_model_id(model)
        if not nid:
            return None
        if self._retired(nid):
            return "Aposentado pela Anthropic"
        ent = self._learned.get(nid)
        if ent and (self._clock() - float(ent["ts"])) < TTL_SECONDS:
            return ent.get("reason") or "Indisponível na sua conta"
        return None

    def is_unavailable(self, model):
        return self.reason(model) is not None

    # -- atualização --------------------------------------------------
    def mark_unavailable(self, model, reason="Indisponível na sua conta"):
        nid = norm_model_id(model)
        if not nid:
            return
        self._learned[nid] = {"ts": self._clock(), "reason": reason}
        self._save()

    def mark_ok(self, model):
        nid = norm_model_id(model)
        if nid in self._learned:
            self._learned.pop(nid, None)
            self._save()
