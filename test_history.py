"""BUG 1 — histórico durável. SEM chamadas ao Claude (respostas simuladas).

Rode com:  python test_history.py
"""
import os
import tempfile


def _cw():
    import claude_web as cw
    # Isola o store de histórico num diretório temporário.
    cw.HISTORY_DIR = tempfile.mkdtemp(prefix="orb_hist_")
    cw._history_seq.clear()
    cw.S.transcripts.clear()
    return cw


def test_100plus_messages_reach_first():
    cw = _cw()
    key = "proj::sess1"
    for i in range(120):
        t = "user" if i % 2 == 0 else "assistant"
        cw.emit(key, {"type": t, "text": f"msg {i}"})
    # Tudo preservado no durável, mesmo com S.transcripts truncado a 200 em memória.
    assert cw._history_count(key) == 120, cw._history_count(key)
    tail = cw._history_tail(key, cw.HELLO_ITEMS)
    assert len(tail) == cw.HELLO_ITEMS
    assert tail[-1]["text"] == "msg 119"
    # Paginação pra trás até o começo.
    seen = list(tail)
    cursor = tail[0]["seq"]
    guard = 0
    while cursor and cursor > 1 and guard < 100:
        older = cw._history_before(key, cursor, 40)
        assert older, "paginação parou antes do início"
        seen = older + seen
        cursor = older[0]["seq"]
        guard += 1
    assert seen[0]["text"] == "msg 0", "não chegou à primeira mensagem"
    print("ok: 100+ msgs — paginação chega até a primeira")


def test_compaction_preserves_history():
    cw = _cw()
    key = "proj::sess2"
    cw.emit(key, {"type": "user", "text": "pedido original"})
    cw.emit(key, {"type": "assistant", "text": "resposta 1"})
    cw.emit(key, {"type": "compacted", "text": "Contexto compactado aqui"})
    cw.emit(key, {"type": "user", "text": "depois da compactação"})
    items = list(cw._history_tail(key, 50))
    texts = [i["text"] for i in items]
    assert "pedido original" in texts, "msg anterior à compactação sumiu!"
    assert any(i["type"] == "compacted" for i in items), "marcador de compactação ausente"
    print("ok: compactação mantém o histórico e grava o marcador")


def test_user_saved_even_if_response_fails():
    cw = _cw()
    key = "proj::sess3"
    cw.emit(key, {"type": "user", "text": "pergunta sem resposta"})
    # (resposta falha / página recarrega antes do assistant) → nada mais é emitido
    tail = cw._history_tail(key, 10)
    assert tail and tail[-1]["text"] == "pergunta sem resposta"
    print("ok: msg do usuário persiste mesmo sem resposta")


def test_pinned_first_user():
    cw = _cw()
    key = "proj::sess4"
    cw.emit(key, {"type": "sys", "text": "boot"})
    cw.emit(key, {"type": "user", "text": "PEDIDO ORIGINAL"})
    cw.emit(key, {"type": "assistant", "text": "ok"})
    fu = cw._history_first_user(key)
    assert fu and fu["text"] == "PEDIDO ORIGINAL"
    meta = cw._hello_history_meta(key)
    assert meta["first_user"]["text"] == "PEDIDO ORIGINAL"
    print("ok: pedido original fixado correto")


def test_migration_no_duplicates_and_reports():
    cw = _cw()
    # remove marcador (store temp já está limpo) e simula transcripts legados
    legacy = {
        "p::a": [{"type": "user", "text": "u1"}, {"type": "assistant", "text": "a1"},
                 {"type": "tool", "text": "ignora"}],
        "p::b": [{"type": "user", "text": "b1"}],
    }
    archive = {"p::a": [{"type": "user", "text": "u0-antigo"}]}
    rep = cw.migrate_history(legacy, archive)
    assert rep["tabs"] == 2, rep
    # p::a = u0-antigo + u1 + a1 (tool ignorado) = 3
    assert cw._history_count("p::a") == 3, cw._history_count("p::a")
    assert cw._history_count("p::b") == 1
    first = cw._history_first_user("p::a")
    assert first["text"] == "u0-antigo", "ordem arquivo→ativo incorreta"
    # idempotente: 2ª chamada não duplica (marcador criado)
    rep2 = cw.migrate_history(legacy, archive)
    assert rep2["tabs"] == 0
    assert cw._history_count("p::a") == 3
    print("ok: migração importa sem duplicar e reporta contagens")


def test_vacuum_keeps_first_and_markers():
    cw = _cw()
    key = "proj::vac"
    cw.emit(key, {"type": "user", "text": "PEDIDO ORIGINAL"})
    for i in range(50):
        cw.emit(key, {"type": "assistant", "text": f"r{i}"})
    cw.emit(key, {"type": "compacted", "text": "marco"})
    for i in range(50):
        cw.emit(key, {"type": "user", "text": f"u{i}"})
    cw.flush_history()  # garante que tudo foi pro arquivo
    cw._vacuum_history(key, 20)
    items = list(cw._history_iter(key))
    texts = [i["text"] for i in items]
    assert "PEDIDO ORIGINAL" in texts, "vacuum apagou a 1ª mensagem!"
    assert any(i["type"] == "compacted" for i in items), "vacuum apagou o marcador"
    assert "u49" in texts, "vacuum não manteve os últimos itens"
    assert len(items) <= 25, len(items)
    print("ok: vacuum mantém pedido original + marcadores + últimos N")


def test_e2e_turn_flush_and_tail():
    cw = _cw()
    key = "proj::e2e"
    # turno completo simulado: user, tool(não persiste), assistant, result(não persiste)
    cw.emit(key, {"type": "user", "text": "faça X"})
    cw.emit(key, {"type": "tool", "name": "Bash", "summary": "ls"})      # não durável
    cw.emit(key, {"type": "assistant", "text": "feito"})
    cw.emit(key, {"type": "result_out", "text": "saida"})                # não durável
    cw.flush_history()
    items = list(cw._history_iter(key))
    types = [i["type"] for i in items]
    assert types == ["user", "assistant"], types
    # seq monotônico e sem buracos nos itens duráveis
    seqs = [i["seq"] for i in items]
    assert seqs == sorted(seqs) and len(set(seqs)) == len(seqs)
    print("ok: e2e turno — só itens duráveis no histórico, seq ok")


if __name__ == "__main__":
    test_100plus_messages_reach_first()
    test_compaction_preserves_history()
    test_user_saved_even_if_response_fails()
    test_pinned_first_user()
    test_migration_no_duplicates_and_reports()
    test_vacuum_keeps_first_and_markers()
    test_e2e_turn_flush_and_tail()
    print("\nTODOS OS TESTES DE HISTORICO PASSARAM [OK]")
