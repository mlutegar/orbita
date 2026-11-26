#!/usr/bin/env python3
"""Cria o primeiro admin do Órbita sem expor senha em linha de comando ou log.

Uso (no servidor, dentro do container, com TTY):
    docker exec -it claude-web python create_admin.py

E-mail e nome são perguntados; a senha é lida com getpass (sem eco) e nunca é
impressa. Útil com ALLOW_REGISTER=false. Não cria nada se já existir usuário
(use reset_password.py para trocar senha).
"""
import asyncio
import getpass
import sys

import claude_web_db as db


async def main() -> int:
    if not await db.init_db():
        print("Erro: não consegui conectar ao banco (DATABASE_URL?).")
        return 1
    try:
        n = await db.count_users()
        if n > 0:
            print(f"Já existem {n} usuário(s). Nada a fazer "
                  "(para trocar senha use reset_password.py).")
            return 2
        email = input("E-mail do admin: ").strip().lower()
        if "@" not in email:
            print("E-mail inválido.")
            return 1
        name = input(f"Nome [{email.split('@')[0]}]: ").strip() or email.split("@")[0]
        pw = getpass.getpass("Senha: ")
        if pw != getpass.getpass("Repita a senha: "):
            print("As senhas não conferem.")
            return 1
        err = db.validate_password(pw)
        if err:
            print(f"Senha inválida: {err}")
            return 1
        user = await db.create_user(email, name, pw, is_admin=True)
        if not user:
            print("Erro ao criar o usuário.")
            return 1
        print(f"Admin criado: {user['email']} (id {user['id']}).")
        return 0
    finally:
        await db.close_db()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
