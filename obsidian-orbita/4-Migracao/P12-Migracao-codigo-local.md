# P12 · Migração Órbita kvm2 → kvm8 com o código local

Painel: [[0-Painel/README|🏠 Painel]] · Anterior: [[4-Migracao/P09-Migracao-kvm2-kvm8|P09]] · Auth: [[1-Autenticacao/Autenticacao|📝 Autenticação]] · Banco: [[2-Banco-de-Dados/Banco-de-Dados|🗄️ Banco]]

## Status (2026-11-26)

- [x] Fase 0 · Segurança do kvm2 (somente leitura)
- [x] Fase 1 · Inventário do kvm2
- [x] Fase 2 · Diferença de código
- [x] Fase 3 · kvm8 preparado (`/root/orbita`, compose, não-root, 127.0.0.1)
- [x] Fase 4 · Cópia (código, `data/`, `~/.claude/projects`)
- [x] Fase 5 · Segurança por ambiente
- [x] Fase 6 · Teste em paralelo (API/terminal/proxy). **Pendente de você**: login real no navegador, claude-login e resume
- [x] Fase 7 · Domínio (só investigado)
- [ ] P13 · Corte (ver [[#Passo a passo do corte (P13)]])

## Fase 0 · exposição do kvm2

- Sem Cloudflare Access: `/` responde `Acesso negado ... ?t=` (gate do próprio Órbita).
- `register` público (503 `banco indisponível`); `reset-password` 404 (rota nem existe no código antigo).
- Token legado do repo (default em `claude_web.py`) está **no git** e no log do container do kvm2 → tratar como vazado; o kvm8 usa token novo.
- Container do kvm2 roda como root, 8765 e 5432 publicadas em `0.0.0.0`.

## Fase 1 · inventário kvm2

| Item | Valor |
|---|---|
| Execução | docker compose em `/root/claude-web` (`claude-web` + `claude-web-db` pgvector:pg16), root |
| Túnel | `cloudflared.service` (token-file), tunnel `bbf16cfd…` ("emme"), conta `c8cd8731…` |
| Código | idêntico ao commit `8288380` (14/set) + 3 diferenças (abaixo) |
| `data/` (`CLAUDE_WEB_DATA_DIR=/app/data`) | 60K, 16 arquivos (config só com `open_tabs`, 6 grupos, 2 recentes) |
| `~/.claude/projects` | 74M (`-app` 74M, `-root-plataforma` 72K, `-tmp-claude-web-uploads`) |
| Pastas de projeto | `/app` (o próprio código) e `/root/plataforma` (vazia, só na camada do container) |
| `.env` (nomes) | `HOST_PORT`, `DB_PASSWORD`, `DATABASE_URL` |
| Postgres | **0 tabelas, só `plpgsql`** |

**Por que `db_enabled()` era falso:** o código do kvm2 faz `CREATE EXTENSION pgvector` (nome errado, o certo é `vector`). Falha → pool nulo → modo token. **Não existem usuários a migrar.** O código local já usa `vector` (`claude_web_db.py:123`).

## Fase 2 · diferenças só no kvm2

1. `Dockerfile`: `claude-code@2.1.270` fixado → **preservado** (`ARG CLAUDE_CODE_VERSION`).
2. `TerminalScreen.jsx`: `{'//'}` → o local já tem.
3. `openapi.json`: doc do `/api/ask-image` → o local já tem.

## Código alterado (repo local)

- `claude_web.py`: `ALLOW_REGISTER`, `ALLOW_RESET_PASSWORD`, `COOKIE_SECURE`, `CLAUDE_WEB_TOKEN` (vence o config), `CLAUDE_WEB_HIDE_TOKEN`. Defaults = comportamento antigo.
- `create_admin.py` (novo), `test_auth_hardening.py` (novo, 9 testes), `test_ask_image.py` (403→401: o `auth_middleware` responde 401 em rota não pública).
- `Dockerfile` (usuário `orbita` uid 1000, `/root/plataforma`, pin do CLI), `docker-compose.yml` (127.0.0.1, DB sem porta, volumes `${ORBITA_DIR}`).

## kvm8

- `/root/orbita/{app,data,claude-home,workspace,pgdata}`; app em `127.0.0.1:8765`; DB só na rede interna do compose; sem `docker.sock`; uid 1000.
- Workspace montado em `/root/plataforma` (mesmo caminho do kvm2); `~/.claude` em `/home/orbita/.claude`.
- `.env` (600) gerado no servidor: `DB_PASSWORD`, `CLAUDE_WEB_TOKEN` novos. Ver valor: `grep CLAUDE_WEB_TOKEN /root/orbita/app/.env`.
- Banco: extensões `plpgsql`, `vector`; tabelas `users`, `user_sessions`, `messages`.
- Libs resolvidas na imagem (mais novas que as do PC): starlette 1.10, uvicorn 0.54, claude-agent-sdk 0.2.189. **92 testes passam dentro da imagem.**

## Testes (kvm8, curl local)

Registro fechado depois do 1º usuário (403), reset desativado (403), cookie `auth_sid` HttpOnly+Secure atrás de `X-Forwarded-Proto: https`, token novo 200 / antigo 401, `/api/closed` 401 sem login, terminal (`pwd` = `/app`, user `orbita`), proxy (porta registrada passa, não registrada 403, sem login 401), `/api/sessions?path=/app` lê as sessões copiadas. Usuário temporário criado e removido (users=0). TaskFlow, mrender, Traefik, luma, iazan-pg18 sem reinício.

Fechadas recentemente: vazio (o kvm2 antigo não tinha `closed_tabs.json`).

## Fase 7 · domínio

- Túnel `cloudflared.service` do kvm8 (`f4174bf2…`) está na conta `c8cd8731…`, a **mesma** do "emme" → a zona `mlutegar.com` (que já serve o emme) está na mesma conta → dá para mover `orbita.mlutegar.com` e manter a URL (PWA, cookies e favoritos intactos).
- `cloudflared-iazan-corp` é de outra conta (`55b12830…`): não usar.

## Pendências suas

1. `docker exec -it claude-web python create_admin.py` (cria o admin, senha sem eco).
2. `claude-login` no kvm8 (credenciais não foram copiadas).
3. Testar no navegador por `ssh -L 8765:127.0.0.1:8765 kvm8`.

## Passo a passo do corte (P13)

1. Pré-requisitos: admin criado, claude-login feito, abas/histórico/resume conferidos no túnel SSH.
2. Opcional: `COOKIE_SECURE=true` no `.env` do kvm8 e `docker compose up -d`.
3. Delta final: repetir o rsync de `data/` e `projects/` do kvm2 (chave temporária removida ao fim), `chown -R 1000:1000`.
4. Cloudflare: no túnel `f4174bf2` criar o hostname `orbita.mlutegar.com → http://localhost:8765`; antes remover o hostname do túnel emme (o CNAME passa a apontar ao novo túnel).
5. Validar `https://orbita.mlutegar.com` (login, abas, terminal). Sessões de login do kvm2 não existem (modo token) → login novo.
6. Rollback: devolver o hostname ao túnel emme (kvm2 intacto).
7. Depois de alguns dias: parar (não apagar) `claude-web`/`claude-web-db` do kvm2 e rotacionar o token antigo.
