# Órbita - Painel de Controle

## Visão Geral

O Órbita é um programa LOCAL que permite gerenciar conversas do Claude diretamente no iPhone/dispositivos móveis via Tailscale.

## Estrutura da Documentação

- [[1-Autenticacao/Autenticacao|📝 Autenticação]] - Sistema de login, registro e sessões
- [[2-Banco-de-Dados/Banco-de-Dados|🗄️ Banco de Dados]] - PostgreSQL, schemas e migrações
- [[3-Frontend/Frontend|🎨 Frontend]] - React, componentes e UI
- [[3-Frontend/Abas-Fechadas|🗂 Abas fechadas (P08)]] - Recuperar abas, histórico e importação
- [[4-Migracao/P09-Migracao-kvm2-kvm8|🚚 Migração kvm2 → kvm8 (P09)]] - Inventário, cópia e teste paralelo
- [[4-Migracao/P12-Migracao-codigo-local|🚚 Migração com o código local (P12)]] - Cópia, segurança, testes e passo a passo do corte
- [[4-Migracao/P15-Deploy-via-git|🚀 Deploy via git (P15)]] - deploy-orbita.ps1, deploy key e pendências de segurança

## Últimas Mudanças

### 2026-10-11 - Correção de Autenticação Multi-Usuário

**Problemas Corrigidos:**
- ✅ Cookie `samesite=strict` bloqueando acesso via Tailscale → mudado para `lax`
- ✅ Registro bloqueado após primeira conta → agora permite múltiplas contas
- ✅ Sem opção de recuperação de senha → implementado reset via web + CLI

**Arquivos Modificados:**
- `claude_web.py` - Cookie, registro e reset de senha
- `claude_web_db.py` - Funções de reset e validação
- `frontend/src/components/screens/LoginScreen.jsx` - UI melhorada
- `reset_password.py` - Novo comando CLI

## Arquitetura

```
┌─────────────────────────────────────────────────────────┐
│  ÓRBITA - Arquitetura                                   │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  Frontend (React)                                        │
│  ├─ LoginScreen.jsx                                      │
│  ├─ AuthContext.jsx                                      │
│  └─ useAuth.js                                          │
│                                                          │
│  Backend (Python/Starlette)                              │
│  ├─ claude_web.py (servidor + rotas)                    │
│  └─ claude_web_db.py (PostgreSQL + sessões)             │
│                                                          │
│  Banco de Dados (PostgreSQL)                             │
│  ├─ users (contas)                                       │
│  ├─ user_sessions (sessões)                             │
│  └─ messages (histórico com embeddings)                 │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

## Acesso

- **Local:** http://localhost:8765/
- **Tailscale:** http://100.x.x.x:8765/ (IP do Tailscale)
- **LAN:** http://192.168.x.x:8765/ (IP local)

## Comandos Úteis

```bash
# Iniciar servidor
python claude_web.py

# Listar contas
python check_users.py

# Testar login
python test_login.py

# Redefinir senha
python reset_password.py
```
