"""Testes das melhorias de persistencia/resume de sessao.

Rodar:  python -m pytest test_sessions.py -q
(ou simplesmente: python test_sessions.py)
"""
import json
import os
import tempfile

import claude_web as cw


# ── set_claude_session_id ────────────────────────────────────────────────────

def _fresh_meta(monkeypatch):
    """Isola S.session_meta e evita escrita em disco real."""
    calls = {"n": 0}
    cw.S.session_meta.clear()
    monkeypatch.setattr(cw, "save_session_meta", lambda m: calls.__setitem__("n", calls["n"] + 1))
    return calls


def test_set_claude_session_id_grava_novo(monkeypatch):
    calls = _fresh_meta(monkeypatch)
    key = "c::a"
    cw.S.session_meta[key] = {"path": "c", "name": "x"}
    cw.set_claude_session_id(key, "uuid-1")
    assert cw.S.session_meta[key]["claude_session_id"] == "uuid-1"
    assert calls["n"] == 1


def test_set_claude_session_id_ignora_repetido(monkeypatch):
    calls = _fresh_meta(monkeypatch)
    key = "c::a"
    cw.S.session_meta[key] = {"claude_session_id": "uuid-1"}
    cw.set_claude_session_id(key, "uuid-1")
    assert calls["n"] == 0  # nao regrava


def test_set_claude_session_id_ignora_none_e_key_inexistente(monkeypatch):
    calls = _fresh_meta(monkeypatch)
    cw.S.session_meta["c::a"] = {}
    cw.set_claude_session_id("c::a", None)      # None -> ignora
    cw.set_claude_session_id("nao::existe", "u")  # key ausente -> nao quebra
    assert calls["n"] == 0


def test_set_codex_thread_id_persiste_separado(monkeypatch):
    calls = _fresh_meta(monkeypatch)
    key = "c::codex"
    cw.S.session_meta[key] = {"claude_session_id": "claude-1"}
    cw.set_codex_thread_id(key, "thr-1")
    assert cw.S.session_meta[key]["claude_session_id"] == "claude-1"
    assert cw.S.session_meta[key]["codex_thread_id"] == "thr-1"
    assert calls["n"] == 1


def test_provider_for_key_e_independente_por_aba(monkeypatch):
    _fresh_meta(monkeypatch)
    cw.S.providers.clear()
    cw.S.session_meta["c::a"] = {"provider": "claude"}
    cw.S.session_meta["c::b"] = {"provider": "codex"}
    assert cw.provider_for_key("c::a") == "claude"
    assert cw.provider_for_key("c::b") == "codex"


# ── escrita atomica ──────────────────────────────────────────────────────────

def test_atomic_write_json_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.json")
        cw._atomic_write_json(p, {"a": 1, "ç": "áéí"})
        with open(p, encoding="utf-8") as f:
            assert json.load(f) == {"a": 1, "ç": "áéí"}
        # nao deixa .tmp pra tras
        assert not any(n.endswith(".tmp") for n in os.listdir(d))


def test_atomic_write_json_nao_corrompe_no_erro():
    """Se a serializacao falhar, o arquivo antigo continua intacto."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.json")
        cw._atomic_write_json(p, {"ok": True})
        try:
            cw._atomic_write_json(p, {"bad": object()})  # nao serializavel
        except TypeError:
            pass
        with open(p, encoding="utf-8") as f:
            assert json.load(f) == {"ok": True}  # preservado


# ── debounce de transcripts ──────────────────────────────────────────────────

def test_flush_transcripts_debounce(monkeypatch):
    saved = {"n": 0}
    monkeypatch.setattr(cw, "save_transcripts", lambda t: saved.__setitem__("n", saved["n"] + 1))
    cw._transcripts_dirty = False

    cw.flush_transcripts()          # nada sujo -> nao salva
    assert saved["n"] == 0

    cw.mark_transcripts_dirty()
    cw.mark_transcripts_dirty()     # varias marcacoes...
    cw.flush_transcripts()          # ...viram 1 escrita
    assert saved["n"] == 1

    cw.flush_transcripts()          # ja limpo -> nao salva de novo
    assert saved["n"] == 1

    cw.flush_transcripts(force=True)  # force salva mesmo limpo
    assert saved["n"] == 2


if __name__ == "__main__":
    import sys

    class _MP:
        def __init__(self): self._u = []
        def setattr(self, o, n, v): self._u.append((o, n, getattr(o, n))); setattr(o, n, v)
        def undo(self):
            for o, n, v in reversed(self._u): setattr(o, n, v)

    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        mp = _MP()
        try:
            fn(mp) if fn.__code__.co_argcount else fn()
            print(f"PASS {fn.__name__}")
        except Exception as e:
            fails += 1
            print(f"FAIL {fn.__name__}: {e!r}")
        finally:
            mp.undo()
    print(f"\n{len(fns) - fails}/{len(fns)} passaram")
    sys.exit(1 if fails else 0)
