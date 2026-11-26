#!/usr/bin/env python3
"""
Comando CLI para redefinir senha de usuário do Órbita.

Uso:
    python reset_password.py

Este comando conecta diretamente ao banco PostgreSQL e permite redefinir
a senha de qualquer conta, mesmo remotamente (via SSH/acesso ao servidor).
"""

import asyncio
import asyncpg
import getpass
import sys
import os

# Tenta importar bcrypt
try:
    import bcrypt
    HAS_BCRYPT = True
except ImportError:
    print("❌ Erro: bcrypt não instalado")
    print("Instale com: pip install bcrypt")
    sys.exit(1)


# Constantes
PASSWORD_MIN_LEN = 8
BCRYPT_MAX = 72


def hash_password(password: str) -> str:
    """Hash de senha com bcrypt."""
    pw_bytes = password.encode('utf-8')[:BCRYPT_MAX]
    salt = bcrypt.gensalt()
    hash_bytes = bcrypt.hashpw(pw_bytes, salt)
    return hash_bytes.decode('utf-8')


async def main():
    print("=" * 60)
    print("ÓRBITA - REDEFINIÇÃO DE SENHA")
    print("=" * 60)

    # DATABASE_URL do ambiente (no container já vem definida). Sem senha padrão.
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        print("\n❌ DATABASE_URL não definida. Rode dentro do container:")
        print("   docker exec -it claude-web python reset_password.py")
        sys.exit(1)

    email = input("\nE-mail da conta: ").strip()

    if not email or "@" not in email:
        print("\n❌ E-mail inválido")
        sys.exit(1)

    # Conecta ao banco
    try:
        conn = await asyncpg.connect(database_url)
    except Exception as e:
        print(f"\n❌ Erro ao conectar ao banco de dados: {e}", file=sys.stderr)
        print(f"\nDATABASE_URL tentado: {database_url}")
        print("\nVerifique se:")
        print("  1. PostgreSQL está rodando")
        print("  2. DATABASE_URL está correto")
        print("  3. Credenciais estão corretas")
        sys.exit(1)

    # Verifica se usuário existe
    user = await conn.fetchrow(
        'SELECT id, email, name, is_admin FROM users WHERE email = $1',
        email.lower()
    )

    if not user:
        print(f"\n❌ Nenhuma conta encontrada com o e-mail: {email}")
        await conn.close()
        sys.exit(1)

    print(f"\n✅ Conta encontrada:")
    print(f"   Nome: {user['name']}")
    print(f"   Email: {user['email']}")
    print(f"   Admin: {'Sim' if user['is_admin'] else 'Não'}")

    # Solicita nova senha (com confirmação)
    print(f"\n⚠️  A senha deve ter no mínimo {PASSWORD_MIN_LEN} caracteres")

    while True:
        password = getpass.getpass("\nNova senha: ")

        if len(password) < PASSWORD_MIN_LEN:
            print(f"❌ Senha muito curta. Mínimo {PASSWORD_MIN_LEN} caracteres.")
            continue

        if len(password.encode('utf-8')) > BCRYPT_MAX:
            print(f"❌ Senha muito longa. Máximo {BCRYPT_MAX} bytes.")
            continue

        confirm = getpass.getpass("Confirme a nova senha: ")

        if password != confirm:
            print("❌ As senhas não conferem. Tente novamente.")
            continue

        break

    # Hash da senha com bcrypt
    print("\n🔒 Gerando hash da senha...")
    password_hash = hash_password(password)

    # Atualiza no banco
    print("💾 Atualizando no banco de dados...")
    await conn.execute(
        'UPDATE users SET password_hash = $1 WHERE id = $2',
        password_hash, user['id']
    )

    # Invalida todas as sessões (força novo login)
    print("🔐 Invalidando todas as sessões...")
    result = await conn.fetchval(
        'DELETE FROM user_sessions WHERE user_id = $1 RETURNING COUNT(*)',
        user['id']
    )
    deleted_sessions = result if result else 0

    print(f"\n✅ Senha redefinida com sucesso!")
    print(f"✅ {deleted_sessions} sessão(ões) invalidada(s)")
    print(f"\n🎉 Você pode fazer login agora com a nova senha.\n")

    await conn.close()


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Operação cancelada pelo usuário.")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Erro inesperado: {e}", file=sys.stderr)
        sys.exit(1)
