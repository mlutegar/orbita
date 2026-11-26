# Changelog - Correção de Autenticação Multi-Usuário

**Data:** 2026-10-11  
**Versão:** 1.1.0

---

## 🎯 Objetivo

Corrigir os problemas de autenticação do Órbita:

1. ❌ **Registro bloqueado** após primeira conta → ✅ Permite múltiplas contas
2. ❌ **Login falha via Tailscale** (cookie `samesite=strict`) → ✅ Cookie `samesite=lax`
3. ❌ **Sem recuperação de senha** → ✅ Reset via web (localhost) + CLI

---

## 📦 Mudanças Implementadas

### Back-end (Python)

#### `claude_web_db.py`

**Novas funções:**

```python
async def get_user_by_email(email: str) -> Optional[dict]
    """Busca usuário por email (sem password_hash)"""

async def reset_user_password(email: str, new_password: str) -> bool
    """Redefine senha via email. Retorna True se sucesso."""

async def logout_all_user_sessions_by_email(email: str)
    """Invalida todas as sessões de um usuário via email"""
```

**Localização:** Linhas 314-361

---

#### `claude_web.py`

**1. Cookie SameSite: Strict → Lax**

```python
# ANTES (linha 3588):
resp.set_cookie(
    "auth_sid", session_id,
    httponly=True, samesite="strict", secure=secure,
    max_age=_db.SESSION_TTL_DAYS * 86400,
)

# DEPOIS (linha 3593):
resp.set_cookie(
    "auth_sid", session_id,
    httponly=True, samesite="lax", secure=secure,
    max_age=_db.SESSION_TTL_DAYS * 86400,
)
```

**Motivo:** `strict` bloqueia cookies quando origem muda (localhost → Tailscale IP). `lax` permite navegações top-level mas ainda protege contra CSRF.

---

**2. Endpoint de Registro: Permite Múltiplas Contas**

```python
# ANTES (linhas 3667-3680):
async def api_auth_register(request):
    """POST /api/auth/register — cria o primeiro usuário (admin).
    Após o primeiro usuário criado, este endpoint fica desativado."""
    
    n = await _db.count_users()
    if n > 0:
        return JSONResponse(
            {"error": "registro desativado — use a conta existente"},
            status_code=403
        )
    # ... cria usuário com is_admin=True

# DEPOIS (linhas 3667-3727):
async def api_auth_register(request):
    """POST /api/auth/register — cria um novo usuário.
    O primeiro usuário criado é admin. Usuários subsequentes são contas normais."""
    
    # Verifica se email já existe
    existing = await _db.get_user_by_email(email)
    if existing:
        return JSONResponse(
            {"error": "Já existe uma conta com este e-mail. Deseja entrar?"},
            status_code=409
        )
    
    # Determina se é admin (primeiro usuário)
    count = await _db.count_users()
    is_admin = (count == 0)
    
    # Cria o usuário
    user = await _db.create_user(email, name, password, is_admin=is_admin)
```

**Mudanças:**
- ❌ Removido bloqueio `if n > 0`
- ✅ Primeiro usuário: `is_admin=True`
- ✅ Usuários subsequentes: `is_admin=False`
- ✅ Verifica email duplicado (status 409)

---

**3. Novo Endpoint: Reset de Senha**

```python
async def api_auth_reset_password(request):
    """
    POST /api/auth/reset-password — redefine senha (apenas de localhost).
    """
    # Restrição: apenas localhost
    client_host = request.client.host if request.client else ""
    if client_host not in ["127.0.0.1", "::1", "localhost"]:
        return JSONResponse(
            {"error": "redefinição de senha só permitida via localhost ou comando CLI"},
            status_code=403
        )
    
    # ... valida email e nova senha ...
    
    success = await _db.reset_user_password(email, new_password)
    if not success:
        return JSONResponse({"error": "e-mail não encontrado"}, status_code=404)
    
    # Invalida todas as sessões
    await _db.logout_all_user_sessions_by_email(email)
    
    return JSONResponse({"ok": True, "message": "senha redefinida com sucesso"})
```

**Localização:** Linhas 3760-3809

---

**4. Nova Rota**

```python
# Linha 8820:
Route("/api/auth/reset-password", api_auth_reset_password, methods=["POST"]),

# Linha 3478 (paths públicos):
_PUBLIC_PATHS = {
    "/",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/reset-password",  # ← Nova
    "/api/auth/me",
    "/api/ping",
}
```

---

#### `reset_password.py` (Novo arquivo)

Comando CLI para redefinir senha:

```bash
python reset_password.py
```

**Funcionalidades:**
- ✅ Conecta ao PostgreSQL diretamente
- ✅ Busca usuário por email
- ✅ Solicita nova senha (com confirmação, sem ecoar)
- ✅ Gera hash bcrypt
- ✅ Atualiza no banco
- ✅ Invalida todas as sessões (força novo login)

**Uso:**
```
$ python reset_password.py

============================================================
ÓRBITA - REDEFINIÇÃO DE SENHA
============================================================

E-mail da conta: mlutegar@gmail.com

✅ Conta encontrada:
   Nome: Mlutegar
   Email: mlutegar@gmail.com
   Admin: Sim

⚠️  A senha deve ter no mínimo 8 caracteres

Nova senha: ********
Confirme a nova senha: ********

🔒 Gerando hash da senha...
💾 Atualizando no banco de dados...
🔐 Invalidando todas as sessões...

✅ Senha redefinida com sucesso!
✅ 2 sessão(ões) invalidada(s)

🎉 Você pode fazer login agora com a nova senha.
```

---

### Front-end (React)

#### `frontend/src/components/screens/LoginScreen.jsx`

**1. Estados Adicionados**

```jsx
const [mode, setMode] = useState('login')   // 'login' | 'register' | 'reset'
const [newPassword, setNewPassword] = useState('')
const [showPassword, setShowPassword] = useState(false)
const [success, setSuccess] = useState('')
```

---

**2. Função `submit()` - Suporte a Reset**

```jsx
async function submit(e) {
  e.preventDefault()
  setError('')
  setSuccess('')
  setLoading(true)
  
  try {
    // Reset de senha
    if (mode === 'reset') {
      const res = await fetch('/api/auth/reset-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, new_password: newPassword }),
      })
      const data = await res.json()
      if (!res.ok) {
        setError(data.error || 'Erro ao redefinir senha')
        return
      }
      setSuccess('Senha redefinida! Você pode fazer login agora.')
      setMode('login')
      setPassword('')
      setNewPassword('')
      return
    }
    
    // ... resto do código (login/register)
    
    // Mensagem amigável para email duplicado
    if (res.status === 409) {
      setError(data.error || 'E-mail já cadastrado')
    }
  } catch (err) {
    setError('Erro de conexão com o servidor')
  } finally {
    setLoading(false)
  }
}
```

---

**3. Campo de Senha com Toggle**

```jsx
{/* Senha (login e registro) */}
{mode !== 'reset' && (
  <div style={{ marginBottom: '20px', position: 'relative' }}>
    <label style={labelStyle}>Senha</label>
    <input
      type={showPassword ? 'text' : 'password'}
      value={password}
      onChange={e => setPassword(e.target.value)}
      placeholder={mode === 'register' ? 'Mínimo 8 caracteres' : '••••••••'}
      required
      minLength={mode === 'register' ? 8 : undefined}
      style={{ ...inputStyle, paddingRight: '40px' }}
      autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
    />
    <button
      type="button"
      onClick={() => setShowPassword(!showPassword)}
      style={{
        position: 'absolute',
        right: '8px',
        top: '32px',
        background: 'none',
        border: 'none',
        cursor: 'pointer',
        fontSize: '18px',
        padding: '4px 8px',
      }}
      title={showPassword ? 'Ocultar senha' : 'Mostrar senha'}
    >
      {showPassword ? '👁️' : '👁️‍🗨️'}
    </button>
  </div>
)}
```

---

**4. Campo Nova Senha (modo reset)**

```jsx
{/* Nova Senha (reset) */}
{mode === 'reset' && (
  <div style={{ marginBottom: '20px', position: 'relative' }}>
    <label style={labelStyle}>Nova Senha</label>
    <input
      type={showPassword ? 'text' : 'password'}
      value={newPassword}
      onChange={e => setNewPassword(e.target.value)}
      placeholder="Mínimo 8 caracteres"
      required
      minLength={8}
      style={{ ...inputStyle, paddingRight: '40px' }}
      autoComplete="new-password"
    />
    <button
      type="button"
      onClick={() => setShowPassword(!showPassword)}
      style={{ /* ... mesmo estilo ... */ }}
    >
      {showPassword ? '👁️' : '👁️‍🗨️'}
    </button>
  </div>
)}
```

---

**5. Aviso sobre Localhost (modo reset)**

```jsx
{/* Aviso reset (apenas localhost) */}
{mode === 'reset' && (
  <div style={{
    background: '#1e3a5f',
    border: '1px solid #3b82f6',
    borderRadius: '8px',
    padding: '12px 14px',
    marginBottom: '20px',
    fontSize: '12px',
    color: '#93c5fd',
    lineHeight: '1.5',
  }}>
    <strong>ℹ️ Importante:</strong> A redefinição de senha só funciona acessando de{' '}
    <code>localhost</code>. Se estiver acessando remotamente (Tailscale/IP externo),
    use o comando CLI no computador: <code>python reset_password.py</code>
  </div>
)}
```

---

**6. Mensagem de Sucesso**

```jsx
{/* Sucesso */}
{success && (
  <div style={{
    background: '#003b00',
    border: '1px solid #1d7f1d',
    borderRadius: '8px',
    padding: '10px 14px',
    marginBottom: '16px',
    fontSize: '13px',
    color: '#a5fca5',
  }}>
    {success}
  </div>
)}
```

---

**7. Link "Esqueci minha senha"**

```jsx
{/* Link "Esqueci minha senha" (apenas no modo login) */}
{mode === 'login' && (
  <div style={{
    marginTop: '12px',
    textAlign: 'center',
    fontSize: '13px',
  }}>
    <button
      onClick={() => { setMode('reset'); setError(''); setSuccess('') }}
      style={linkBtnStyle}
    >
      Esqueci minha senha
    </button>
  </div>
)}
```

---

**8. Alternar Modos**

```jsx
{/* Alternar modo */}
<div style={{
  marginTop: '20px',
  textAlign: 'center',
  fontSize: '13px',
  color: 'var(--muted, #888)',
}}>
  {mode === 'login' ? (
    <>
      Primeira vez?{' '}
      <button
        onClick={() => { setMode('register'); setError(''); setSuccess('') }}
        style={linkBtnStyle}
      >
        Criar conta
      </button>
    </>
  ) : mode === 'register' ? (
    <>
      Já tem conta?{' '}
      <button
        onClick={() => { setMode('login'); setError(''); setSuccess('') }}
        style={linkBtnStyle}
      >
        Entrar
      </button>
    </>
  ) : (
    <>
      Lembrou a senha?{' '}
      <button
        onClick={() => { setMode('login'); setError(''); setSuccess('') }}
        style={linkBtnStyle}
      >
        Entrar
      </button>
    </>
  )}
</div>
```

---

### Documentação (Obsidian)

**Nova estrutura:**

```
obsidian-orbita/
├── 0-Painel/
│   └── README.md              (Visão geral, arquitetura, comandos)
├── 1-Autenticacao/
│   └── Autenticacao.md        (Fluxo, endpoints, cookies, segurança)
├── 2-Banco-de-Dados/
│   └── Banco-de-Dados.md      (Schemas, migrações, funções, backup)
└── 3-Frontend/
    └── (a criar)
```

---

## 🔄 Fluxo de Autenticação Atualizado

```
┌─────────────────────────────────────────────────────────┐
│  REGISTRO (POST /api/auth/register)                     │
├─────────────────────────────────────────────────────────┤
│  ├─ Valida email + senha (mín. 8 chars)                 │
│  ├─ Verifica se email já existe → 409 se sim            │  ← NOVO
│  ├─ count_users() == 0 ? is_admin=True : False          │  ← MUDANÇA
│  ├─ Hash bcrypt da senha                                │
│  ├─ Cria user + sessão UUID                             │
│  └─ Seta cookie auth_sid (HttpOnly, Lax, 30 dias)       │  ← LAX
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│  RESET (POST /api/auth/reset-password)                  │  ← NOVO
├─────────────────────────────────────────────────────────┤
│  ├─ Verifica se é localhost → 403 se remoto             │
│  ├─ Valida email e nova senha (mín. 8 chars)            │
│  ├─ reset_user_password(email, new_password)            │
│  ├─ logout_all_user_sessions_by_email(email)            │
│  └─ Retorna sucesso                                     │
└─────────────────────────────────────────────────────────┘
```

---

## 📊 Compatibilidade

| Funcionalidade | Antes | Depois |
|----------------|-------|--------|
| Múltiplas contas | ❌ Bloqueado | ✅ Permitido |
| Login via Tailscale | ❌ Falha | ✅ Funciona |
| Recuperação de senha | ❌ Não existe | ✅ Web + CLI |
| Primeiro usuário admin | ✅ Sim | ✅ Sim |
| Usuários seguintes admin | N/A | ❌ Não (normal) |
| Cookie seguro | ✅ Sim (Strict) | ✅ Sim (Lax) |
| Proteção CSRF | ✅ Total | ✅ Parcial* |

\* `samesite=lax` ainda protege contra CSRF em requests cross-origin de terceiros, mas permite navegações top-level (links, favoritos, acesso direto).

---

## ⚠️ Breaking Changes

**Nenhum!** As mudanças são totalmente backward-compatible:

- ✅ Contas existentes continuam funcionando
- ✅ Sessões ativas não são invalidadas
- ✅ Primeiro usuário continua sendo admin
- ✅ API de login/logout inalterada

---

## 🚀 Para Aplicar

1. **Parar o servidor:**
   ```powershell
   Stop-Process -Id 56768 -Force
   ```

2. **(Opcional) Rebuildar frontend:**
   ```bash
   cd frontend
   npm run build
   cd ..
   ```

3. **Reiniciar servidor:**
   ```bash
   python claude_web.py
   ```

4. **Testar:**
   ```bash
   python test_register_simple.py
   python reset_password.py
   ```

---

## 📝 Arquivos Modificados

```
backend/
  ✏️ claude_web.py          (160 linhas modificadas)
  ✏️ claude_web_db.py       (47 linhas adicionadas)
  ➕ reset_password.py      (novo, 140 linhas)

frontend/
  ✏️ src/components/screens/LoginScreen.jsx  (120 linhas modificadas)

docs/
  ➕ obsidian-orbita/       (nova estrutura)
  ➕ TESTE_MUDANCAS.md      (checklist de testes)
  ➕ CHANGELOG_AUTH.md      (este arquivo)

testes/
  ➕ test_register_simple.py  (novo)
  ✏️ check_users.py          (existente, não modificado)
  ✏️ test_login.py           (existente, não modificado)
```

---

## ✅ Revisão de Código

- ✅ Todas as queries SQL usam parâmetros (proteção contra SQL injection)
- ✅ Senhas hasheadas com bcrypt (salt automático)
- ✅ Validação de entrada (email, senha mínima)
- ✅ Rate limiting mantido (5 falhas/5min)
- ✅ Timing attack prevention mantido (dummy hash)
- ✅ Sessões com TTL (30 dias)
- ✅ Cleanup automático de sessões expiradas
- ✅ Cookie HttpOnly (não acessível via JS)
- ✅ Cookie SameSite=Lax (CSRF parcial + Tailscale)
- ✅ Reset de senha apenas localhost (segurança)

---

## 📞 Suporte

**Problemas conhecidos:** Nenhum

**Se encontrar bugs:**
1. Verificar logs do servidor (`claude_web.py`)
2. Verificar console do navegador (DevTools)
3. Executar `python check_users.py` para debug do BD

**Reversão (se necessário):**
```bash
git stash  # Salva as mudanças
git checkout HEAD -- claude_web.py claude_web_db.py
# Reiniciar servidor
```
