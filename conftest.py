"""Configuração do pytest do Órbita.

Os scripts abaixo são utilitários MANUAIS (precisam de servidor/Postgres locais
no ar e têm entrada interativa); não são testes automatizados e ficam fora da
coleta. Também estão no .gitignore (não versionados).
"""
collect_ignore = [
    "check_users.py",
    "test_login.py",
    "test_register_api.py",
    "test_register_simple.py",
]


import sys as _sys

import pytest as _pytest


@_pytest.fixture(autouse=True)
def _journal_isolado(tmp_path, monkeypatch):
    """P1.2.1: os testes nunca gravam no diário de execuções REAL (DATA_DIR)."""
    cw = _sys.modules.get("claude_web")
    if cw is not None and hasattr(cw, "JOURNAL"):
        from cw.exec_journal import Journal
        monkeypatch.setattr(cw, "JOURNAL", Journal(str(tmp_path / "journal")))
    yield
