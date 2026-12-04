# -*- coding: utf-8 -*-
"""P63 - modelos aceitos pelo gateway (/api/ask, /api/ask/stream, /api/ask-image).

Único lugar com o mapa de apelidos. A cada lançamento, só ALIASES muda; os consumidores (Mnemo,
bot do Telegram) mandam "sonnet", "opus" ou "haiku" e seguem na versão atual.

Sem dependências do resto do app, para testar isoladamente.
"""
import os

# Apelido estável -> versão atual de cada família.
ALIASES = {
    "sonnet": "claude-sonnet-5-5",
    "opus": "claude-opus-5-5",
    "haiku": "claude-haiku-5-5",
}

# Padrão quando o consumidor não manda `model` e GATEWAY_DEFAULT_MODEL não está definida (ou é inválida).
BUILTIN_DEFAULT = ALIASES["sonnet"]
ENV_VAR = "GATEWAY_DEFAULT_MODEL"


def norm(mid):
    """Normaliza p/ comparação (caixa e espaços; o resto, como data e prefixo, fica a cargo do chamador)."""
    return (mid or "").strip().lower()


def expand_alias(name):
    """'Sonnet' -> 'claude-sonnet-5-5'; qualquer outro nome volta igual (sem espaços)."""
    n = norm(name)
    return ALIASES.get(n, (name or "").strip())


def resolve(raw, is_valid):
    """(modelo, None) ou (None, nome_pedido).

    raw: o que veio no campo `model` (vazio = padrão). is_valid(id) -> bool diz se o id existe e
    não foi aposentado. Nunca cai em outro modelo em silêncio."""
    raw = (raw or "").strip()
    if not raw:
        return default_model(is_valid), None
    model = expand_alias(raw)
    if is_valid(model):
        return model, None
    return None, raw


def default_model(is_valid=None):
    """GATEWAY_DEFAULT_MODEL (id ou apelido) se válida; senão o padrão embutido."""
    env = expand_alias(os.environ.get(ENV_VAR, ""))
    if env and (is_valid is None or is_valid(env)):
        return env
    return BUILTIN_DEFAULT


def describe(is_valid=None):
    """Resumo para a tela de administração (sem segredo nenhum)."""
    return {"default_model": default_model(is_valid),
            "default_from_env": bool(os.environ.get(ENV_VAR, "").strip()),
            "aliases": dict(ALIASES)}
