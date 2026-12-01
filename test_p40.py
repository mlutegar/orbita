"""P40 - rotulo de comando sem heredoc e papel de admin (sqlite)."""
import bg_tasks


def test_command_label_corta_heredoc_e_usa_primeira_linha():
    assert bg_tasks.command_label("cat > /tmp/x.py <<'EOF'\nprint(1)\nEOF") == "cat > /tmp/x.py"
    assert bg_tasks.command_label("cat > a <<EOF print(1) EOF") == "cat > a"
    assert bg_tasks.command_label("pytest -q\nmais") == "pytest -q"
    assert bg_tasks.command_label("") == ""


def test_set_user_admin_existe():
    import claude_web_db_sqlite as sq
    assert callable(sq.set_user_admin)
