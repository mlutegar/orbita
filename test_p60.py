"""P60: dica de ferramentas do container no system_prompt (só com ORBITA_TOOLS_HINT=1)."""
import claude_web as cw

KEY = "p60-tab"


def test_sem_container_nada_muda(monkeypatch):
    monkeypatch.delenv("ORBITA_TOOLS_HINT", raising=False)
    monkeypatch.setattr(cw, "avoid_bg_for_key", lambda k: False)
    assert cw._prompt_kwargs(KEY) == {}


def test_no_container_manda_para_a_imagem(monkeypatch):
    monkeypatch.setenv("ORBITA_TOOLS_HINT", "1")
    monkeypatch.setattr(cw, "avoid_bg_for_key", lambda k: False)
    p = cw._prompt_kwargs(KEY)["system_prompt"]
    assert "P60" in p and "imagem" in p and "apt" in p


def test_junta_com_avoid_bg(monkeypatch):
    monkeypatch.setenv("ORBITA_TOOLS_HINT", "1")
    monkeypatch.setattr(cw, "avoid_bg_for_key", lambda k: True)
    p = cw._prompt_kwargs(KEY)["system_prompt"]
    assert "PRIMEIRO PLANO" in p and "P60" in p
