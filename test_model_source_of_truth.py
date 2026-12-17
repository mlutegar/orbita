"""Testes do 'modelo real' por aba — SEM chamadas reais ao Claude.

Simula os eventos de stream do SDK (init / result) com o campo `model` em
fixtures e verifica que o backend passa a expor o modelo REAL (actualModel),
distinto do selecionado, e que emite o evento SSE `tab_actual_model`.

Rode com:  python test_model_source_of_truth.py
"""
import types

import pytest


@pytest.fixture(autouse=True)
def _restaura_estado_global():
    """_setup() troca funções globais de claude_web (broadcast, set_claude_session_id…) por atribuição direta; sem restaurar, os
    testes seguintes da suíte inteira herdavam os substitutos (causa dos falsos negativos em test_sessions, vista no P10.1.1)."""
    import claude_web as cw
    keep = {n: getattr(cw, n) for n in ("broadcast", "mark_session_meta_dirty", "set_claude_session_id")}
    meta = cw.S.session_meta
    yield
    for n, v in keep.items():
        setattr(cw, n, v)
    cw.S.session_meta = meta


def _load_module():
    import claude_web as cw
    return cw


# ── Fixtures: mensagens fake do SDK (mesma "forma" das reais) ────────────────
class FakeSystemMessage:
    def __init__(self, subtype, data):
        self.subtype = subtype
        self.data = data


class FakeResultMessage:
    def __init__(self, total_cost_usd=None, session_id=None, model=None):
        self.total_cost_usd = total_cost_usd
        self.session_id = session_id
        if model is not None:
            self.model = model


def _setup(cw):
    """Isola o estado global e captura broadcasts."""
    cw.S.session_meta = {}
    sent = []
    cw.broadcast = lambda ev: sent.append(ev)          # captura SSE
    cw.mark_session_meta_dirty = lambda: None           # noop
    cw.set_claude_session_id = lambda key, sid: None     # fora do escopo
    return sent


def test_init_event_captures_real_model():
    cw = _load_module()
    sent = _setup(cw)
    key = "proj::sess1"
    cw.S.session_meta[key] = {"claude_model": "claude-sonnet-4-5"}  # selecionado

    # init reporta um modelo DIFERENTE do selecionado
    cw.set_claude_actual_model_for_key(key, "claude-opus-4-8")

    assert cw.claude_actual_model_for_key(key) == "claude-opus-4-8", "actualModel errado"
    assert cw.claude_model_for_key(key) == "claude-sonnet-4-5", "selected nao deve mudar"
    assert any(e.get("type") == "tab_actual_model" and e.get("model") == "claude-opus-4-8"
               for e in sent), "deveria ter emitido tab_actual_model"
    print("ok: init divergente captura modelo real e emite SSE")


def test_manual_match_no_false_divergence():
    cw = _load_module()
    sent = _setup(cw)
    key = "proj::sess2"
    cw.S.session_meta[key] = {"claude_model": "claude-haiku-4-5"}
    cw.set_claude_actual_model_for_key(key, "claude-haiku-4-5")
    assert cw.claude_actual_model_for_key(key) == "claude-haiku-4-5"
    assert cw.claude_model_for_key(key) == "claude-haiku-4-5"
    print("ok: manual igual -> sem divergencia")


def test_auto_mode_fallback():
    cw = _load_module()
    _setup(cw)
    key = "proj::sess3"
    cw.S.session_meta[key] = {}  # sem claude_model -> modo Auto (usa default global)
    # antes de qualquer init, actual cai no selecionado (global)
    assert cw.claude_actual_model_for_key(key) == cw.claude_model_for_key(key)
    # init reporta o modelo que o Auto escolheu
    cw.set_claude_actual_model_for_key(key, "claude-sonnet-5")
    assert cw.claude_actual_model_for_key(key) == "claude-sonnet-5"
    print("ok: modo Auto reporta o modelo real escolhido")


def test_handle_init_message_shape():
    """Exercita o parsing como no _handle_msg (init e result)."""
    cw = _load_module()
    sent = _setup(cw)
    key = "proj::sess4"
    cw.S.session_meta[key] = {"claude_model": "claude-sonnet-4-5"}

    # Replica a lógica de _handle_msg para SystemMessage/init:
    msg = FakeSystemMessage("init", {"session_id": "abc", "model": "claude-opus-5"})
    data = getattr(msg, "data", None) or {}
    if msg.subtype == "init" and data.get("model"):
        cw.set_claude_actual_model_for_key(key, data.get("model"))
    assert cw.claude_actual_model_for_key(key) == "claude-opus-5"

    # ResultMessage com model (fallback defensivo)
    rm = FakeResultMessage(total_cost_usd=0.01, session_id="abc", model="claude-haiku-4-5")
    _rm = getattr(rm, "model", None)
    if _rm:
        cw.set_claude_actual_model_for_key(key, _rm)
    assert cw.claude_actual_model_for_key(key) == "claude-haiku-4-5"
    print("ok: _handle_msg (init+result) atualiza o modelo real")


def test_models_list_has_pricing():
    cw = _load_module()
    ids = {m["id"]: m for m in cw._CLAUDE_MODELS_FALLBACK}
    haiku = ids.get("claude-haiku-4-5")
    assert haiku and haiku.get("input_mtok") == 1.0 and haiku.get("output_mtok") == 5.0, \
        "lista de modelos deve ter preco por MTok estruturado"
    print("ok: fonte unica de modelos tem preco por MTok")


def test_normalize_model_id_avoids_false_divergence():
    """id datado/bedrock normaliza igual ao alias (#4)."""
    cw = _load_module()
    assert cw._norm_model_id("claude-sonnet-4-5-20250929") == "claude-sonnet-4-5"
    assert cw._norm_model_id("us.anthropic.claude-sonnet-4-5-20250929-v1:0") == "claude-sonnet-4-5"
    assert cw._norm_model_id("claude-sonnet-4-5") == "claude-sonnet-4-5"
    # divergência não deve disparar quando só muda o sufixo de data
    _setup(cw)
    key = "proj::sess_norm"
    cw.S.session_meta[key] = {"claude_model": "claude-sonnet-4-5"}
    cw.set_claude_actual_model_for_key(key, "claude-sonnet-4-5-20250929")
    assert cw._norm_model_id(cw.claude_actual_model_for_key(key)) \
        == cw._norm_model_id(cw.claude_model_for_key(key))
    print("ok: normalizacao evita falsa divergencia")


def test_estimate_cost_from_tokens():
    """Custo estimado por tokens × preço do modelo real (#2)."""
    cw = _load_module()
    # haiku: input 1.0 / output 5.0 por MTok
    est = cw._estimate_cost("claude-haiku-4-5",
                            {"input_tokens": 1_000_000, "output_tokens": 1_000_000})
    assert abs(est - (1.0 + 5.0)) < 1e-9, f"estimativa errada: {est}"
    # id datado também resolve preço
    est2 = cw._estimate_cost("claude-haiku-4-5-20250101", {"output_tokens": 1_000_000})
    assert abs(est2 - 5.0) < 1e-9
    # modelo desconhecido -> None
    assert cw._estimate_cost("modelo-inexistente", {"output_tokens": 10}) is None
    print("ok: estimativa de custo por tokens")


def test_confirmed_flag():
    """actualConfirmed vira True só após init/result (#9)."""
    cw = _load_module()
    _setup(cw)
    cw._ACTUAL_CONFIRMED.clear()
    key = "proj::sess_conf"
    cw.S.session_meta[key] = {"claude_model": "claude-sonnet-4-5"}
    assert cw.claude_actual_confirmed(key) is False
    cw.set_claude_actual_model_for_key(key, "claude-opus-5")
    assert cw.claude_actual_confirmed(key) is True
    print("ok: flag de confirmacao (sessao retomada)")


if __name__ == "__main__":
    test_init_event_captures_real_model()
    test_manual_match_no_false_divergence()
    test_auto_mode_fallback()
    test_handle_init_message_shape()
    test_models_list_has_pricing()
    test_normalize_model_id_avoids_false_divergence()
    test_estimate_cost_from_tokens()
    test_confirmed_flag()
    print("\nTODOS OS TESTES PASSARAM [OK]")
