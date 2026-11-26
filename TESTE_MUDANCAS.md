# Teste das Mudanças de Autenticação

## ✅ Mudanças Implementadas

### Back-end (Python)

1. **`claude_web_db.py`**
   - ✅ `get_user_by_email()` - Busca usuário por email
   - ✅ `reset_user_password()` - Redefine senha via email
   - ✅ `logout_all_user_sessions_by_email()` - Invalida sessões via email

2. **`claude_web.py`**
   - ✅ Cookie mudado de `samesite="strict"` → `samesite="lax"` (linha 3593)
   - ✅ Endpoint `api_auth_register` permite múltiplas contas (linha 3667-3727)
   - ✅ Endpoint `api_auth_reset_password` adicionado (linha 3760-3809)
   - ✅ Rota `/api/auth/reset-password` adicionada (linha 8820)
   - ✅ Path público `/api/auth/reset-password` adicionado (linha 3478)

3. **`reset_password.py`**
   - ✅ Novo script CLI para redefinir senha

### Front-end (React)

4. **`frontend/src/components/screens/LoginScreen.jsx`**
   - ✅ Estado `mode` suporta 'login', 'register' e 'reset'
   - ✅ Toggle de mostrar/ocultar senha
   - ✅ Tela de reset de senha com aviso sobre localhost
   - ✅ Mensagem amigável para email duplicado (status 409)
   - ✅ Link "Esqueci minha senha" no modo login
   - ✅ Link "Lembrou a senha? Entrar" no modo reset

### Documentação

5. **Obsidian**
   - ✅ `obsidian-orbita/0-Painel/README.md`
   - ✅ `obsidian-orbita/1-Autenticacao/Autenticacao.md`
   - ✅ `obsidian-orbita/2-Banco-de-Dados/Banco-de-Dados.md`

---

## 🔧 Como Aplicar as Mudanças

### 1. Parar o Servidor

```powershell
# Encontrar o processo
Get-Process | Where-Object {$_.ProcessName -eq 'python'}

# Matar o processo (substitua PID pelo número encontrado)
Stop-Process -Id 56768 -Force
```

### 2. Rebuildar o Frontend (se necessário)

```bash
cd frontend
npm run build
cd ..
```

### 3. Reiniciar o Servidor

```bash
python claude_web.py
```

---

## ✅ Checklist de Testes

### Teste 1: Criar Segunda Conta

```bash
python test_register_simple.py
```

**Resultado esperado:**
- ✅ Status 200
- ✅ `"ok": true`
- ✅ `"is_admin": false` (não é admin)

**Resultado atual (antes de reiniciar):**
- ❌ Status 403
- ❌ "registro desativado — use a conta existente"

---

### Teste 2: Email Duplicado

```bash
# O mesmo script testa email duplicado
python test_register_simple.py
```

**Resultado esperado:**
- ✅ Status 409
- ✅ Mensagem: "Já existe uma conta com este e-mail. Deseja entrar?"

---

### Teste 3: Reset de Senha (CLI)

```bash
python reset_password.py
```

**Passos:**
1. Informar email: `teste@example.com`
2. Informar nova senha (mínimo 8 caracteres)
3. Confirmar senha

**Resultado esperado:**
- ✅ Senha redefinida com sucesso
- ✅ Sessões invalidadas
- ✅ Pode logar com a nova senha

---

### Teste 4: Login com Email em Maiúsculas

```python
# Criar script de teste
import requests

resp = requests.post('http://localhost:8765/api/auth/login', json={
    "email": "  TESTE@EXAMPLE.COM  ",  # Maiúsculas + espaços
    "password": "senha12345"
})
print(resp.status_code, resp.json())
```

**Resultado esperado:**
- ✅ Status 200 (normalização funciona)

---

### Teste 5: Cookie SameSite=Lax (Manual)

**Teste no navegador:**

1. Acessar `http://localhost:8765/` e fazer login
2. Abrir DevTools → Application → Cookies
3. Verificar cookie `auth_sid`:
   - ✅ `SameSite`: `Lax` (não `Strict`)
   - ✅ `HttpOnly`: `true`
   - ✅ `Secure`: `true` (se HTTPS) ou `false` (se HTTP)

---

### Teste 6: Login via Tailscale (Manual)

**Pré-requisito:** Tailscale configurado e rodando

1. Acessar via celular: `http://<tailscale-ip>:8765/`
2. Fazer login com `mlutegar@gmail.com`
3. Fechar navegador
4. Reabrir e acessar a mesma URL
5. ✅ **Resultado esperado:** Continua logado (cookie mantido)

**Diagnóstico anterior:** Cookie com `samesite=strict` não era enviado

---

### Teste 7: Reset de Senha (Web - Localhost)

1. Acessar `http://localhost:8765/`
2. Clicar "Esqueci minha senha"
3. Informar email `teste@example.com`
4. Informar nova senha
5. ✅ **Resultado esperado:** "Senha redefinida! Você pode fazer login agora."
6. Fazer login com a nova senha

---

### Teste 8: Reset de Senha (Web - Remoto - Deve Falhar)

1. Acessar via Tailscale: `http://<tailscale-ip>:8765/`
2. Clicar "Esqueci minha senha"
3. Tentar redefinir senha
4. ✅ **Resultado esperado:** Erro 403 "redefinição de senha só permitida via localhost ou comando CLI"
5. Aviso na tela orienta usar `python reset_password.py` no computador

---

### Teste 9: Verificar Contas no Banco

```bash
python check_users.py
```

**Resultado esperado:**
- ✅ Mostra todas as contas criadas
- ✅ Primeira conta: `is_admin = True`
- ✅ Contas subsequentes: `is_admin = False`

---

### Teste 10: Isolamento de Dados (Futuro)

**Nota:** Atualmente os dados (grupos, tags) são globais. Para implementar isolamento completo:

1. Adicionar `user_id` aos metadados de sessão
2. Filtrar grupos/tags por `user_id`
3. UI mostrar apenas dados do usuário logado

---

## 🐛 Troubleshooting

### Servidor Não Inicia

```
Address already in use: 0.0.0.0:8765
```

**Solução:**
```powershell
# Matar processo na porta 8765
$proc = Get-NetTCPConnection -LocalPort 8765 | Select-Object -ExpandProperty OwningProcess -Unique
Stop-Process -Id $proc -Force
```

### Erro de Importação

```
ModuleNotFoundError: No module named 'bcrypt'
```

**Solução:**
```bash
pip install bcrypt asyncpg psycopg2-binary
```

### Cookie Não Funciona

**Debug no navegador:**
1. DevTools → Network → Filtrar por `/api/auth/login`
2. Ver Response Headers:
   - `Set-Cookie: auth_sid=<uuid>; SameSite=Lax; HttpOnly; Secure`
3. Ver Cookies armazenados:
   - Application → Cookies → `auth_sid` deve estar presente

---

## 📊 Status Atual

| Item | Status | Observação |
|------|--------|------------|
| Back-end atualizado | ✅ | Código modificado |
| Front-end atualizado | ✅ | LoginScreen.jsx modificado |
| Servidor reiniciado | ⏳ | **PRECISA REINICIAR** |
| Testes executados | ⏳ | Executar após reiniciar |
| Documentação | ✅ | Obsidian criado |

---

## 🚀 Próximos Passos

1. **Reiniciar o servidor** para aplicar as mudanças
2. **Executar os testes** acima
3. **Testar via celular** (Tailscale) para confirmar que o cookie funciona
4. **Opcional:** Implementar isolamento completo de dados por usuário

---

## 📝 Arquivos Modificados

```
backend:
  claude_web.py        (3 mudanças: cookie, registro, reset)
  claude_web_db.py     (3 funções novas)
  reset_password.py    (novo arquivo)

frontend:
  src/components/screens/LoginScreen.jsx  (modo reset + toggle senha)

docs:
  obsidian-orbita/     (nova estrutura)
  TESTE_MUDANCAS.md    (este arquivo)

testes:
  check_users.py       (existente)
  test_login.py        (existente)
  test_register_simple.py  (novo)
```
