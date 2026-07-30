"""Testes do parser de saida do terminal (TermLineBuffer).

Cobre o bug do CRLF do Windows: cada '\\r\\n' deve virar UMA linha com o texto,
e o '\\r' sozinho (barras de progresso) deve reescrever a linha corrente.
"""
import claude_web
from claude_web import TermLineBuffer


def _lines(*chunks):
    """Alimenta os chunks no parser e retorna a lista de textos emitidos,
    aplicando a semantica de replace (sobrescreve a ultima linha)."""
    p = TermLineBuffer()
    out = []
    for c in chunks:
        for text, replace in p.feed(c):
            if replace and out:
                out[-1] = text
            else:
                out.append(text)
    return out


def test_crlf_windows_mantem_texto():
    # Regressao do bug: antes toda linha CRLF virava vazia.
    assert _lines("ola\r\nmundo\r\n") == ["ola", "mundo"]


def test_lf_unix():
    assert _lines("a\nb\nc\n") == ["a", "b", "c"]


def test_linha_sem_quebra_final():
    assert _lines("sem newline no fim") == ["sem newline no fim"]


def test_barra_de_progresso_cr_sozinho():
    # '\r' sem '\n' reescreve a linha: so a ultima porcentagem sobra.
    assert _lines("10%\r50%\r100%") == ["100%"]


def test_progresso_seguido_de_linha_final():
    assert _lines("baixando 10%\rbaixando 100%\rpronto\n") == ["pronto"]


def test_crlf_partido_entre_chunks():
    # '\r' no fim de um chunk e '\n' no inicio do proximo: uma linha so.
    assert _lines("linha1\r", "\nlinha2\r\n") == ["linha1", "linha2"]


def test_linha_ao_vivo_depois_completada():
    # Parcial emitida, depois o '\n' fecha a mesma linha (sem duplicar).
    assert _lines("carreg", "ando...\n") == ["carregando..."]


def test_vazio():
    assert _lines("") == []
    assert _lines("\n") == [""]
