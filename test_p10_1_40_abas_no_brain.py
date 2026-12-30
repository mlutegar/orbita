"""P10.1.40 — checagem antes de fechar (lista de abas do Brain) e fechamento idempotente/reabrível.

Rodar:  python -m pytest test_p10_1_40_abas_no_brain.py -q
"""
import subprocess

import claude_web as cw
from test_closed_tabs import _Req, _body, _env, _run


def _only_key():
    return next(iter(cw.S.paths))


def test_checagem_ociosa_ocupada_e_nao_commitado(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path)
    monkeypatch.setattr(cw.S, "busy", {})
    monkeypatch.setattr(cw.S, "pending_info", {})
    key = _only_key()
    repo = cw.S.paths[key]
    subprocess.run(["git", "init", "-q", repo], check=True)

    def check():
        return _body(_run(cw.api_close_check(_Req(qs={"key": key}))))

    r = check()
    assert (r["open"], r["busy"], r["pending"], r["git"]["state"]) == (True, False, False, "clean")
    cw.S.busy[key] = True
    assert check()["busy"] is True
    cw.S.busy[key] = False
    (tmp_path / "proj" / "novo.txt").write_text("x")
    assert check()["git"] == {"state": "dirty", "count": 1, "timed_out": False}
    assert key in cw.S.paths                       # a checagem nunca fecha
    assert _body(_run(cw.api_close_check(_Req(qs={"key": "nao-existe"})))) == {"ok": True, "open": False}


def test_fechar_aba_vazia_com_keep_fica_reabrivel_e_e_idempotente(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path)
    key = _only_key()
    cw.S.session_meta[key].pop("claude_session_id")
    cw.S.transcripts.pop(key, None)
    for _ in range(2):                             # duplo toque / duas janelas
        assert _body(_run(cw.api_close(_Req({"key": key, "keep": True})))) == {"ok": True, "recoverable": True}
    assert key not in cw.S.paths and key in cw.S.closed_tabs
