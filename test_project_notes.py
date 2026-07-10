"""Testes de observacoes + atalhos por projeto.

Rodar:  python -m pytest test_project_notes.py -q
(ou simplesmente: python test_project_notes.py)
"""
import claude_web as cw


# ── sanitizacao de atalhos ───────────────────────────────────────────────────

def test_sanitize_shortcuts_valido():
    out = cw._sanitize_shortcuts([{"name": "Subir", "cmd": "npm run dev"}])
    assert out == [{"name": "Subir", "cmd": "npm run dev", "confirm": False}]


def test_sanitize_shortcuts_confirm_e_trim():
    out = cw._sanitize_shortcuts([{"name": "  Deploy  ", "cmd": "  git push  ", "confirm": 1}])
    assert out == [{"name": "Deploy", "cmd": "git push", "confirm": True}]


def test_sanitize_shortcuts_descarta_invalidos():
    raw = [
        {"name": "", "cmd": "x"},        # sem nome
        {"name": "y", "cmd": ""},        # sem comando
        "nao-dict",                        # tipo errado
        {"name": "ok", "cmd": "ls"},
    ]
    out = cw._sanitize_shortcuts(raw)
    assert out == [{"name": "ok", "cmd": "ls", "confirm": False}]


def test_sanitize_shortcuts_limita_tamanho():
    raw = [{"name": "a" * 200, "cmd": "b" * 5000}]
    out = cw._sanitize_shortcuts(raw)
    assert len(out[0]["name"]) == 60
    assert len(out[0]["cmd"]) == 2000


def test_sanitize_shortcuts_limita_quantidade():
    raw = [{"name": f"n{i}", "cmd": "c"} for i in range(80)]
    assert len(cw._sanitize_shortcuts(raw)) == 50


# ── chave de armazenamento ───────────────────────────────────────────────────

def test_notes_key_global():
    assert cw._notes_key(cw.GLOBAL_NOTES_KEY) == cw.GLOBAL_NOTES_KEY


def test_notes_key_projeto_normaliza():
    # norm() = normcase(abspath); reproduzivel via a propria funcao
    p = "C:/temp/Foo" if cw.os.name == "nt" else "/tmp/Foo"
    assert cw._notes_key(p) == cw.norm(p)


if __name__ == "__main__":
    import sys
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as e:
            fails += 1
            print(f"FAIL {fn.__name__}: {e!r}")
    print(f"\n{len(fns) - fails}/{len(fns)} passaram")
    sys.exit(1 if fails else 0)
