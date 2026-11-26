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
