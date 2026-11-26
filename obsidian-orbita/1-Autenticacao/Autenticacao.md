# Autenticação no Órbita

## Visão Geral

O sistema de autenticação do Órbita usa:
- **PostgreSQL** para armazenar contas e sessões
- **bcrypt** para hash de senhas
- **Cookies HttpOnly** para sessões (UUID)
- **Rate limiting** contra brute-force

## Fluxo de Autenticação

```
┌─────────────────────────────────────────────────────────┐
│  REGISTRO                                                │
├─────────────────────────────────────────────────────────┤
│  POST /api/auth/register                                 │
│  ├─ Valida email + senha (mín. 8 chars)                 │
│  ├─ Verifica se email já existe (409 se sim)            │
│  ├─ Primeiro usuário = admin                            │
│  ├─ Hash bcrypt da senha                                │
│  ├─ Cria user + sessão UUID                             │
│  └─ Seta cookie auth_sid (HttpOnly, Lax, 30 dias)       │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│  LOGIN                                                   │
├─────────────────────────────────────────────────────────┤
│  POST /api/auth/login                                    │
│  ├─ Rate limit: 5 falhas/5min → bloqueio 5min           │
│  ├─ Normaliza email: .lower().strip()                   │
│  ├─ Verifica bcrypt.checkpw()                           │
│  ├─ Timing attack prevention (dummy hash)               │
│  ├─ Cria sessão UUID (TTL 30 dias)                      │
│  └─ Seta cookie auth_sid                                │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│  MIDDLEWARE (todas as requests)                          │
├─────────────────────────────────────────────────────────┤
│  auth_middleware()                                       │
│  ├─ Lê cookie auth_sid                                  │
│  ├─ JOIN user_sessions + users WHERE expires_at > now() │
│  ├─ request.state.user = {id, email, name, is_admin}    │
│  ├─ Paths públicos: /, /api/auth/*, /api/ping           │
│  └─ Outras paths: 401 se user is None                   │
└─────────────────────────────────────────────────────────┘
```

## Endpoints

| Método | Rota | Descrição | Auth |
|--------|------|-----------|------|
| POST | `/api/auth/register` | Criar conta | Não |
| POST | `/api/auth/login` | Entrar | Não |
| GET | `/api/auth/me` | Usuário atual | Não* |
| POST | `/api/auth/logout` | Sair | Sim |
| POST | `/api/auth/logout-all` | Sair de todos | Sim |
| POST | `/api/auth/change-password` | Mudar senha | Sim |
| POST | `/api/auth/reset-password` | Redefinir senha | Localhost |

\* Retorna 401 se não autenticado, mas o endpoint é público

## Cookies

### Cookie: `auth_sid`

```python
{
    "name": "auth_sid",
    "value": "<UUID da sessão>",
    "httponly": True,      # Não acessível via JS
    "samesite": "lax",     # Permite navegação top-level
    "secure": True,        # Apenas HTTPS (ou X-Forwarded-Proto)
    "max_age": 2592000     # 30 dias
}
```

**Por que `samesite=lax`?**

- `strict`: Cookie NÃO é enviado se navegação vem de origem diferente
  - ❌ Problema: Localhost e Tailscale são origens diferentes
  - ❌ Resultado: Login via Tailscale não funciona

- `lax`: Cookie É enviado em navegações top-level (links, favoritos)
  - ✅ Funciona com Tailscale
  - ✅ Ainda protege contra CSRF em requests cross-origin

- `none`: Cookie sempre enviado
  - ⚠️ Vulnerável a CSRF

## Rate Limiting

Proteção contra brute-force:

```python
# Chave: {IP}|{email}
# Limite: 5 falhas em 5 minutos
# Bloqueio: 5 minutos

_LOGIN_ATTEMPTS = {}  # {key: [timestamps]}
```

## Segurança de Senha

### Hash (bcrypt)

```python
import bcrypt

# Criar hash
password_hash = bcrypt.hashpw(
    password.encode('utf-8')[:72],  # Max 72 bytes
    bcrypt.gensalt()
).decode('utf-8')

# Verificar
valid = bcrypt.checkpw(
    password.encode('utf-8')[:72],
    password_hash.encode('utf-8')
)
```

### Validação

- **Mínimo:** 8 caracteres
- **Máximo:** 72 bytes UTF-8 (limite do bcrypt)
- **Normalização:** Nenhuma (preserva case e espaços)

### Proteção contra Timing Attack

```python
# Sempre verifica hash (mesmo se email não existir)
if not row:
    _pw_verify(password, _DUMMY_HASH)
    return None
```

## Recuperação de Senha

### Via Web (localhost apenas)

```bash
# Endpoint: POST /api/auth/reset-password
# Restrição: request.client.host in ["127.0.0.1", "::1"]
# Ação: Redefine senha + invalida todas as sessões
```

### Via CLI (qualquer local)

```bash
python reset_password.py
# Solicita: email + nova senha (com confirmação)
# Ação: Atualiza hash + invalida sessões
```

## Múltiplas Contas

O sistema agora permite **múltiplas contas** na mesma instalação:

- Primeira conta criada → `is_admin = True`
- Contas subsequentes → `is_admin = False`
- Cada conta tem seus próprios dados (grupos, tags, histórico)

## Arquivo de Referência

- [[2-Banco-de-Dados/Schemas|Schemas de BD]]
- `claude_web.py` - Linhas 3450-3750
- `claude_web_db.py` - Linhas 220-350
