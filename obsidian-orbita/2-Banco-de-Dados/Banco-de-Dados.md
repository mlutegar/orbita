# Banco de Dados - Órbita

## Visão Geral

O Órbita usa **PostgreSQL** com extensão **pgvector** para armazenamento de:
- Contas de usuários (autenticação)
- Sessões de login
- Histórico de mensagens com embeddings vetoriais (busca semântica)

## Conexão

### Variável de Ambiente

```bash
DATABASE_URL=postgresql://claude:claudeweb_secret@localhost:5432/claudeweb
```

Definida em `.env` (raiz do projeto).

### Pool de Conexões

- **Biblioteca:** `asyncpg` (async nativo, sem ORM)
- **Pool:** Criado no startup via `_db.init_db()`
- **Cleanup:** Sessões expiradas limpas a cada startup

## Schemas

### Tabela: `users`

Armazena contas de usuários.

```sql
CREATE TABLE users (
    id            SERIAL PRIMARY KEY,
    email         TEXT UNIQUE NOT NULL,
    name          TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    is_admin      BOOLEAN NOT NULL DEFAULT false,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ
);
```

**Campos:**
- `id`: Identificador único (auto-incremento)
- `email`: E-mail único (normalizado em lowercase)
- `name`: Nome do usuário
- `password_hash`: Hash bcrypt da senha (máx 72 bytes)
- `is_admin`: Primeiro usuário criado = `true`, demais = `false`
- `created_at`: Timestamp de criação
- `last_login_at`: Última vez que fez login (auditoria)

**Índices:**
- `PRIMARY KEY (id)`
- `UNIQUE (email)`

---

### Tabela: `user_sessions`

Armazena sessões de autenticação (UUID).

```sql
CREATE TABLE user_sessions (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    user_agent TEXT,
    ip         TEXT
);

CREATE INDEX user_sessions_user_id_idx ON user_sessions(user_id);
```

**Campos:**
- `id`: UUID da sessão (chave primária)
- `user_id`: Referência ao usuário (FK com CASCADE)
- `created_at`: Quando a sessão foi criada
- `expires_at`: Quando expira (TTL padrão: 30 dias)
- `user_agent`: User-Agent do navegador (auditoria)
- `ip`: IP do cliente (auditoria)

**Índices:**
- `PRIMARY KEY (id)`
- `INDEX (user_id)` - Busca rápida por usuário

---

### Tabela: `messages`

Histórico de mensagens com embeddings vetoriais para busca semântica.

```sql
CREATE TABLE messages (
    id          BIGSERIAL PRIMARY KEY,
    session_key TEXT NOT NULL,
    user_id     INT REFERENCES users(id) ON DELETE SET NULL,
    type        TEXT NOT NULL,
    text        TEXT NOT NULL,
    ts          DOUBLE PRECISION,
    embedding   vector(1536),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX messages_session_key_idx ON messages(session_key);
CREATE INDEX messages_embedding_idx ON messages 
    USING ivfflat (embedding vector_cosine_ops);
```

**Campos:**
- `id`: ID único da mensagem
- `session_key`: Chave da sessão (formato: `path::session_id`)
- `user_id`: Usuário dono da mensagem (opcional, SET NULL ao deletar)
- `type`: Tipo (`user`, `assistant`, `system`, `error`, `tool`, etc.)
- `text`: Conteúdo da mensagem
- `ts`: Timestamp customizado
- `embedding`: Vetor de 1536 dimensões (text-embedding-3-small)
- `created_at`: Quando foi inserida

**Índices:**
- `PRIMARY KEY (id)`
- `INDEX (session_key)` - Busca por sessão
- `INDEX (embedding) USING ivfflat` - Busca vetorial por similaridade cosseno

**Busca Semântica:**

```python
# Buscar mensagens semanticamente similares
results = await _db.search_messages_semantic(
    query="como fazer login",
    session_key="C:/projeto::abc123",
    limit=10
)
```

## Migrações

### Sistema de Migração

O Órbita usa **migrações idempotentes** no código:

- `CREATE TABLE IF NOT EXISTS`
- `CREATE INDEX IF NOT EXISTS`
- Executadas automaticamente no startup via `_create_tables()`

**Arquivo:** `claude_web_db.py`, linhas 118-184

### Criar Nova Migração

1. Adicionar `ALTER TABLE` / `CREATE INDEX` em `_create_tables()`
2. Usar `IF NOT EXISTS` / `IF EXISTS` para idempotência
3. Testar com banco limpo e banco existente

**Exemplo:**

```python
async def _create_tables():
    # ... tabelas existentes ...
    
    # Nova coluna (idempotente)
    await conn.execute("""
        ALTER TABLE users 
        ADD COLUMN IF NOT EXISTS avatar_url TEXT
    """)
```

## Funções Principais

### Usuários

```python
# Criar usuário
user = await _db.create_user(email, name, password, is_admin=False)

# Buscar por email
user = await _db.get_user_by_email(email)

# Verificar senha
user = await _db.verify_password(email, password)

# Atualizar senha
success = await _db.update_user_password(user_id, new_password)

# Redefinir senha via email
success = await _db.reset_user_password(email, new_password)

# Listar todos
users = await _db.list_users()

# Deletar
success = await _db.delete_user(user_id)
```

### Sessões

```python
# Criar sessão
session_id = await _db.create_user_session(user_id, user_agent, ip)

# Buscar usuário via sessão
user = await _db.get_session_user(session_id)

# Deletar sessão
await _db.delete_user_session(session_id)

# Deletar todas do usuário
count = await _db.delete_all_user_sessions(user_id, keep_session_id=None)

# Deletar todas via email
await _db.logout_all_user_sessions_by_email(email)

# Cleanup expiradas
count = await _db.cleanup_expired_sessions()
```

### Mensagens

```python
# Inserir mensagem
await _db.insert_message(session_key, user_id, type, text, ts, embedding)

# Buscar por sessão
messages = await _db.get_messages(session_key, limit=100)

# Busca semântica
results = await _db.search_messages_semantic(query, session_key, limit=10)
```

## Backup e Restauração

### Backup

```bash
# Backup completo
pg_dump -h localhost -U claude -d claudeweb > backup.sql

# Apenas schema
pg_dump -h localhost -U claude -d claudeweb --schema-only > schema.sql

# Apenas dados
pg_dump -h localhost -U claude -d claudeweb --data-only > data.sql
```

### Restauração

```bash
# Restaurar completo
psql -h localhost -U claude -d claudeweb < backup.sql

# Restaurar dados
psql -h localhost -U claude -d claudeweb < data.sql
```

### Scripts Úteis

```bash
# Listar contas
python check_users.py

# Redefinir senha
python reset_password.py

# Console PostgreSQL
psql -h localhost -U claude -d claudeweb
```

## Segurança

### Senhas

- **Hash:** bcrypt com salt automático
- **Máx:** 72 bytes (limite do bcrypt)
- **Validação:** Mínimo 8 caracteres
- **Timing attack:** Dummy hash quando email não existe

### Sessões

- **UUID:** Gerado pelo PostgreSQL (`gen_random_uuid()`)
- **TTL:** 30 dias (configurável via `SESSION_TTL_DAYS`)
- **Cleanup:** Automático no startup
- **Invalidação:** Manual via logout ou reset de senha

### SQL Injection

- **Proteção:** Todas as queries usam parâmetros (`$1`, `$2`)
- **Biblioteca:** `asyncpg` escapa automaticamente

**Exemplo seguro:**

```python
# ✅ Seguro (parametrizado)
row = await conn.fetchrow(
    "SELECT * FROM users WHERE email = $1",
    email
)

# ❌ NUNCA fazer (vulnerável)
row = await conn.fetchrow(f"SELECT * FROM users WHERE email = '{email}'")
```

## Troubleshooting

### Conexão Recusada

```
asyncpg.exceptions.ConnectionRefusedError
```

**Soluções:**
1. Verificar se PostgreSQL está rodando: `pg_isready`
2. Verificar `DATABASE_URL` no `.env`
3. Verificar senha do banco

### Tabelas Não Existem

```
asyncpg.exceptions.UndefinedTableError: relation "users" does not exist
```

**Solução:** Rodar `_db.init_db()` (automático no startup do servidor)

### Sessões Expiradas

```
401 Unauthorized (mesmo logado)
```

**Soluções:**
1. Fazer login novamente
2. Verificar `expires_at` da sessão no banco
3. Aumentar `SESSION_TTL_DAYS` se necessário

## Links

- [[1-Autenticacao/Autenticacao|📝 Autenticação]]
- [[0-Painel/README|🏠 Painel]]
- `claude_web_db.py` - Código do módulo
