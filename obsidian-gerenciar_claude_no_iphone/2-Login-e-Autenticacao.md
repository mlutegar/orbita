# 2 - Login e Autenticação

[[0-Painel]]

Login real (e-mail + senha) do **Órbita**, por cima do antigo acesso só-por-token.

## Dois modos de acesso (coexistem)
1. **Token legado** `?t=<TOKEN>` na URL (ou cookie `sid`) → usuário sintético admin.
   Continua funcionando como atalho rápido do PC. Token em `claude_web_url.txt`.
2. **Login DB** (e-mail + senha) → sessão com cookie `auth_sid` (HttpOnly, 30 dias),
   usuários no PostgreSQL com hash **bcrypt**.

Se o Postgres não estiver no ar, `db_enabled()` é `False` e o app cai no modo
só-token (sem tela de login).

## Como ligar
1. `docker compose up -d db` (serviço `db` = imagem `pgvector/pgvector:pg16`, porta 5432).
2. Reiniciar o Órbita → log `✅ Banco de dados PostgreSQL conectado.`
3. Abrir UI sem `?t=` → tela de login. 1º acesso = registro do admin (senha ≥ 8).

## Peças no código
- **Backend** `claude_web.py`:
  - `get_request_user()` — resolve o usuário (token OU sessão DB, valida no banco).
  - `auth_middleware()` + `_PUBLIC_PATHS` — **barreira central**: valida auth antes
    de todo endpoint, guarda o user em `request.state.user`, retorna 401 se não autenticado.
    Registrado em `Starlette(..., middleware=[...])`.
  - Endpoints `/api/auth/{me,login,logout,register}`.
- **Banco** `claude_web_db.py`: tabelas `users`, `user_sessions`, `messages`.
  Hash via lib `bcrypt` direto (`_pw_hash`/`_pw_verify`).
- **Frontend**: `LoginScreen.jsx`, `useAuth.js`, `AuthGate` (App.jsx),
  `AuthContext.jsx` (expõe user/logout), botão **Sair** no `GlobalMenu.jsx`.

## Bugs corrigidos ao ativar
1. **Furo de segurança**: `authed()` aceitava *qualquer* cookie `auth_sid` sem
   validar → bypass. Corrigido com o `auth_middleware` validando a sessão no DB;
   `authed()` agora só confia no token legado + `request.state.user`.
2. **Extensão pgvector**: o código criava `CREATE EXTENSION pgvector` (nome errado);
   o correto é `vector` → o DB nunca conectava.
3. **passlib incompatível**: `passlib` 1.7.4 quebra com `bcrypt` ≥ 4.1 (sondagem de
   versão + senha > 72 bytes). Trocado por uso direto da lib `bcrypt`.
4. **register 500**: retornava `created_at` (datetime) não serializável no JSON.
   Agora monta o dict do usuário manualmente (igual ao login).

## Verificação (testada)
- Login senha certa → 200 + cookie; senha errada → 401.
- Endpoint protegido com sessão → 200; sem auth / cookie forjado → **401**.
- `/api/auth/me` reflete o usuário logado.
- Logout invalida a sessão (401 depois).
- Token legado `?t=` → 200 (ainda funciona).

## Melhorias (pacote completo)
Implementado por cima da ativação inicial:

1. **Rate limiting anti brute-force** no login (em memória): 5 falhas por
   `ip+e-mail` em 5 min → bloqueio de 5 min (HTTP 429). `_LOGIN_*` em `claude_web.py`.
2. **Limpeza de sessões expiradas agendada**: `_session_cleanup_loop` roda
   `cleanup_expired_sessions()` 1x/dia (antes a função existia mas nunca rodava).
3. **Cookie `Secure` automático** quando a conexão é HTTPS (`_set_auth_cookie`,
   olha `request.url.scheme` / `x-forwarded-proto`).
4. **/docs e /openapi.json protegidos** (saíram da allowlist pública).
5. **Trocar senha pela UI**: `POST /api/auth/change-password` (confere a senha
   atual, valida a nova, e **encerra as outras sessões**). UI em `AccountPanel.jsx`.
6. **Gestão de usuários (admin)**: `GET/POST /api/users`, `POST /api/users/delete`
   — listar (com último login + sessões ativas), criar e remover. Trava: não
   remove a si mesmo nem o último usuário. UI no `AccountPanel`.
7. **Sair de todos os dispositivos**: `POST /api/auth/logout-all`
   (`delete_all_user_sessions`).
8. **Política de senha centralizada**: `validate_password()` em `claude_web_db.py`
   (mín. 8, máx. 72 bytes), usada em registro/criação/troca.
9. **Isolamento por usuário (multi-tenant)**: *não implementado de propósito* —
   abas/projetos/configs são globais; o uso é pessoal (poucos usuários de
   confiança). A tabela `messages` já tem `user_id` se um dia for necessário.
10. **Auditoria de login**: coluna `users.last_login_at` (migração idempotente) +
    `touch_last_login()`; exposta na lista de usuários do painel admin.

### Peças novas no código
- `claude_web_db.py`: `validate_password`, `touch_last_login`, `list_users`,
  `delete_user`, `delete_all_user_sessions`; coluna `last_login_at`.
- `claude_web.py`: rate limit, `_set_auth_cookie`, `_session_cleanup_loop`,
  endpoints change-password / logout-all / users (list/create/delete).
- Frontend: `AccountPanel.jsx` (painel de conta nas Configurações).
