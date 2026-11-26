# CONTEXTO ORBITA

Mapeamento somente-leitura. Itens sem evidência direta estão marcados "não confirmado". Nenhum valor de segredo é registrado, apenas nomes.
Notas do Obsidian: `obsidian-orbita/` (0-Painel, 1-Autenticacao, 2-Banco-de-Dados, 3-Frontend) e `obsidian-gerenciar_claude_no_iphone/`.

## 1. Visão geral
- **O que é:** interface web/mobile (PWA) para controlar o Claude Code remotamente (celular/Tailscale/LAN). Repositório: `gerenciar_claude_no_iphone`.
- **Fluxos principais:** login por e-mail+senha → escolher projeto/pasta → abas de chat com streaming (SSE) → anexos/imagens → terminal remoto → gerenciar portas/proxy → fila de prompts, rascunhos sincronizados, pipeline, histórico/sessões, geração de imagem.
- **Pronto:** chat, abas/grupos/tags, auth DB (e-mail+senha, sessões, rate-limit), SSE, terminal, upload, build de instalador (Windows/Mac).
- **Pela metade (indício):** pipeline, histórico paginado/migração de histórico, compactação de contexto, Codex/Gemini (opcionais).
- **Abandonado:** não confirmado. Há um arquivo `claude-web-frontend@0.1.0` vazio na raiz (provável acidente de shell).

## 2. Stack e arquitetura
- **Backend:** Python (Docker usa 3.12), Starlette + uvicorn + sse-starlette, Claude Agent SDK, openai-codex (opcional). `claude_web.py` (~9380 linhas, 396 KB, monolítico), `claude_web_db.py` (asyncpg), `cw/` (procutils, netutils).
- **Frontend:** React 18.3.1, Vite 5.4.1, Tailwind 4.3.3, lucide-react, react-markdown, react-syntax-highlighter. Estado: `AppContext` (reducer grande), `AuthContext`, `UiActionsContext`; ~20 hooks; telas lazy. Build vai para `static/`.
- **Gerenciadores:** pip (`requirements.txt`, `requirements-build.txt`), npm (frontend).
- **Árvore (3 níveis, resumida):**
  - `/` claude_web.py, claude_web_db.py, Dockerfile, docker-compose.yml, README.md, CHANGELOG_AUTH.md, test_*.py, check_users.py, muitos `claude_web_*.json` de estado
  - `cw/` utilitários · `static/` bundle + PWA · `build/` scripts de empacotamento
  - `frontend/src/{components,context,hooks,utils}` · `claude_web_attachments/`, `claude_web_history/`
  - `obsidian-orbita/`, `obsidian-gerenciar_claude_no_iphone/`
- **Arquitetura:** SPA ↔ API REST + SSE (`/api/events`) ↔ Starlette (auth_middleware central) ↔ Claude SDK/CLI, PostgreSQL (auth e histórico semântico) e arquivos JSON/JSONL locais (estado de runtime).
- **Integrações:** Anthropic/Claude (SDK/CLI), Codex (opcional), Gemini (opcional, não confirmado em código), OpenAI (chave), ntfy.sh (não confirmado), Whisper (`/api/transcribe`, opcional), Tailscale (detecção de IP). Pagamentos: nenhum.

## 3. Dados
- **Banco:** PostgreSQL 16 + pgvector (docker `pgvector/pgvector:pg16`). Sem ORM, asyncpg com SQL parametrizado, pool 2–10.
- **Tabelas:** `users` (email único, bcrypt, is_admin, last_login_at), `user_sessions` (UUID, FK→users CASCADE, expires_at, ip, user_agent; TTL 30d), `messages` (session_key, user_id FK SET NULL, text, embedding vector(1536), índice IVFFLAT).
- **Migrations:** idempotentes no startup (`_create_tables()` em `claude_web_db.py`: CREATE IF NOT EXISTS / ADD COLUMN IF NOT EXISTS). Sem ferramenta de migração versionada. **Seeds:** nenhum; 1º registro vira admin.
- **Estado em arquivos:** `claude_web_*.json` (transcripts, pipeline, groups, tags, prompt_history ~9,5 MB, session_meta, etc.).

## 4. Funcionalidades (rotas em `claude_web.py` ~L8812–8937)
- **Auth:** `/api/auth/{me,login,logout,logout-all,register,change-password,reset-password}` · `/api/users` (GET/POST), `/api/users/delete`.
- **Projetos/abas:** `/api/projects`, `open`, `open_folder`, `create_folder`, `close`, `rename`, `groups`, `tag`, `theme`, `weburl`, `save_state`, `last_saved`.
- **Chat/IA:** `/api/send`, `ask`, `ask/stream`, `ask-image`, `interrupt`, `agent/cancel`, `improve_prompt`, `plan`, `auto`, `permission`, `provider`, `switch_model`, `tab_model`, `models`, `image/generate`, `transcribe`.
- **Fila/rascunho/histórico:** `queue/*`, `draft`, `history`, `history/migration`, `prompt_history`, `sessions/*` (preview, open, fork, delete, export), `search_transcripts`, `pipeline`, `pipeline/history`.
- **Terminal:** `term/{run,stop,clear,output,history}`.
- **Contexto/notas:** `project-notes`, `contexts*`, `fixed-context-preview`.
- **Arquivos:** `upload`, `paste`, `fetch_url`, `file_content`, `file_exists`, `export`, `download*`, `upload_view`, `attachment_*`, `attachments_*`, `open_vscode`, `add_scan_root`.
- **Portas/proxy:** `ports*` (kill, cleanup, health, detect, conflict_info...), `/proxy/{port}/{path}`.
- **Sistema:** `events` (SSE), `config`, `usage`, `usage_plan`, `ping`, `restart`, `shutdown`, `claude-login/*`, `codex-login/*`, `/openapi.json`, `/docs`.
- **Regras de negócio:** senha 8–72 bytes (bcrypt); rate-limit de 5 falhas/5 min no login; verificação de hash mesmo com e-mail inexistente (anti-timing); sessão 30 dias; `reset-password` só de localhost (checa `request.client.host`); cookie `auth_sid` HttpOnly; histórico durável + busca semântica.

## 5. Infra e operação
- **Rodar local:**
  - `pip install -r requirements.txt`
  - `npm --prefix frontend install && npm --prefix frontend run build`
  - `python claude_web.py` (porta 8765; `--reload` opcional)
  - Frontend dev: `npm --prefix frontend run dev` (proxy `/api` → 8765)
  - Docker: `docker-compose up --build`
  - Windows: `powershell -ExecutionPolicy Bypass -File build\build_win.ps1` · Mac: `bash build/build_mac.sh`
- **Variáveis (nomes):** `ANTHROPIC_API_KEY`, `DATABASE_URL`, `DB_PASSWORD`, `HOST_PORT`, `CLAUDE_WEB_DATA_DIR`, `CLAUDE_WEB_RELOAD`, `CODEX_CLI_PATH`, `OPENAI_API_KEY`, `APPDATA`, `XDG_DATA_HOME`.
- **Deploy:** Dockerfile multi-stage (node20 → python 3.12 + Claude CLI), compose com `db` + app, instaladores PyInstaller/Inno Setup/create-dmg. **CI/CD:** nenhum (`.github/` não existe).
- **Testes:** 12 arquivos `test_*.py` na raiz (ask_image, attachments, history, login, model_source_of_truth, project_notes, queue, register_api, register_simple, sessions, tags, terminal). Sem testes de frontend (não confirmado). Cobertura: não medida; estimativa baixa frente a 9380 linhas.

## 6. Saúde do código (por impacto)
1. **Monólito** `claude_web.py` (9380 linhas) — manutenção, risco de regressão.
2. **Superfície de execução remota:** `/api/term/run`, `/proxy/*`, `/api/open_vscode`, `/api/file_content`, `/api/download_path` — todos dependem só do `auth_middleware`; sem autorização por papel (admin vs usuário) confirmada. Verificar path traversal e escopo.
3. **Dados de runtime e logs versionados:** `.env.example` está no git (ok), mas `claude_web.log.1/.2/.3` (5 MB cada) estão rastreados apesar de `*.log` no `.gitignore` (padrão `.log.N` não casa) e têm diff enorme (+232k/−247k linhas). Podem conter dados sensíveis — **não confirmado**, revisar.
4. **Working tree sujo:** 72 arquivos alterados/não rastreados no momento.
5. **Segredo padrão** de DB no exemplo (`DB_PASSWORD`) — trocar em produção.
6. **Rotas públicas:** `/api/auth/register` aberto (quem registra primeiro vira admin); `/api/auth/reset-password` público porém restrito por IP de origem (proxy reverso/Tailscale pode mascarar `client.host` — não confirmado).
7. **CORS/CSRF:** não confirmado (cookie SameSite=Lax).
8. **Frontend:** `document.body.innerHTML` em `useAppLifecycle.js`; ~15 `eslint-disable no-unused-vars`; reducer de ~1300 linhas.
9. **Código possivelmente morto:** `check_users.py`, `test_register_simple.py` vs `test_register_api.py` (duplicação), `claude_web_*.bak`, `.tmp` soltos; `claude-web-frontend@0.1.0` vazio.
10. **TODO/FIXME:** apenas 8 ocorrências (3 em `claude_web.py`, 1 em cada teste e em `AccountPanel.jsx`).

## 7. Git
- **Branch:** `master`.
- **Últimos 15 commits:**
  - 2026-10-03 `8c7fe6e` empacota Órbita como executável/instalador (Win+Mac)
  - 2026-10-02 `bfac553` melhorias de segurança e gestão de contas
  - 2026-10-02 `9d3072b` login por e-mail+senha (PostgreSQL) e correções de segurança
  - 2026-09-14 `8288380` endpoint `/api/ask-image`
  - 2026-08-22 `57a899c` buffer do SDK 16 MB · `57010b8` atualizações diversas · `c59d288` ContextModal dispatch · `686290d` qualidade e UX · `1f9440c` altura do painel de atalhos do terminal · `d3a4a11` seleção múltipla de abas · `0d157e2` docs: Mac não dormir · `7a879c0` index.html bundle atual · `82b2320` IP Tailscale no macOS · `1ba89ac` melhorias gerais
  - 2026-08-16 `51b142d` persistência de grupos
- **Mais alterados (últimos 60 commits):** `static/index.html` (32), `claude_web.py` (28), `frontend/src/index.css` (21), `AppContext.jsx` (20), `ChatScreen.jsx` (20), `TabBar.jsx` (17), `InputBar.jsx` (14), `App.jsx` (14), `.gitignore` (14).
