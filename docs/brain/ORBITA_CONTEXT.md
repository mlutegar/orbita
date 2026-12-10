# Órbita — Contexto do produto (Órbita Brain)

> Gerado no P0 (2026-12-07), a partir do código em `master` @ `a7b68ec` (versão `0.2.0-rc15`).
> Legenda: **[C]** confirmado no código/repositório · **[H]** hipótese/inferência · **[?]** não verificado.
> O documento anterior `docs/CONTEXTO_ORBITA.md` (out/2026) foi **preservado**; está desatualizado em vários pontos (ver ORBITA_STATUS §7).

## 1. O que é
Gerenciador web/PWA de sessões **Claude Code** (e, opcionalmente, Codex e Gemini/"Antigravity") que roda no PC (ou num servidor) e é controlado pelo navegador, inclusive do celular via Tailscale/QR code. Servidor Python/Starlette + frontend React, porta `8765`. [C] (README.md, `claude_web.py`)

Também funciona como **gateway de IA** (`/api/ask`, `/api/ask/stream`, `/api/ask-image`) consumido por outros projetos (ex.: Mnemo) e por um bot do Telegram com agente. [C] (`docs/ORBITA_GATEWAY.md`, `cw/orbita_gateway.py`, `cw/telegram_*.py`)

## 2. Problema e objetivo
Controlar agentes de código do PC (Claude Code) de qualquer lugar, sem terminal: abrir pastas de projeto, conversar, aprovar permissões, ver terminal, portas, anexos, histórico. Objetivo principal: "Claude Code no bolso" com app instalável (Windows/Mac) e deploy em servidor (Docker, "kvm8"). [C/H]

## 3. Público-alvo
Uso pessoal/profissional do autor (mlutegar) e usuários técnicos que já têm o Claude Code. Multiusuário com login e-mail+senha. [C: users/admin] · Público externo amplo: [?] (releases no GitHub, instaladores com assinatura ed25519, mas app sem assinatura Apple).

## 4. Funcionalidades
### Reais (código + testes) [C]
- Abas/sessões Claude Code (SDK), grupos, tags, abas fechadas reabríveis, duplicar aba, abas fantasma tratadas (P61), pasta sumida (P62), lazy-start de abas (P34).
- Chat com streaming SSE, anexos/imagens/PDF, fila de prompts, rascunhos sincronizados, histórico paginado, busca de transcrições, fork/export de sessão.
- Permissões por ferramenta (perguntar / edições / tudo / plano), notificação (ntfy).
- Terminal remoto, gerenciador de portas e proxy `/proxy/{port}`.
- Login e-mail+senha (PostgreSQL ou SQLite embutido), sessões 30 dias, pareamento por QR, dispositivos, rate limit, hardening (P54).
- Instalador Windows/Mac, atualizador assinado (ed25519), bandeja, janela própria (pywebview).
- Gateway `/api/ask*` com token, apelidos `sonnet/opus/haiku`, modelo padrão configurável (P63).
- Bot do Telegram + agente com memória e confirmação (P42/P46).
- Clonar repositório Git ao criar pasta (P61); projetos em volume (P62); PDF no app instalado (P64).
- Administração dentro de Configurações (P56).
### Parciais / experimentais [C/H]
- Codex (login device-auth, sessões) e Gemini/Antigravity (`open_session_antigravity`, preços Gemini fixos no código): opcionais, menos testados. [H]
- Pipeline (`/api/pipeline`, 4.5 MB de estado local) e compactação de contexto: existem; maturidade [?].
- Busca semântica (`messages` com embedding): tabela e busca existem; uso real [?].
- Transcrição de áudio (`/api/transcribe`, Whisper opcional), geração de imagem (`/api/image/generate`): dependem de libs/chaves opcionais [?].
### Planejadas
Não há roadmap formal no repo. Pendências conhecidas: ver ORBITA_BACKLOG.md. P1 (correção da autenticação Anthropic) já declarado pelo usuário.

## 5. Fluxos principais [C]
1. Instalar (script/instalador) → abrir app → criar admin local → configurar pastas de projetos.
2. Autenticar Claude Code (Configurações > Autenticação Anthropic) → abrir aba numa pasta → conversar/aprovar permissões.
3. Celular: "Abrir no celular" → QR → sessão 30 dias.
4. Servidor (kvm8): Docker compose, `.env` com token, login do CLI em volume `claude-home`.
5. Outros apps: `POST /api/ask?t=<token>`.

## 6. Diferenciais
Sessões reais do Claude Code (resume/fork, ferramentas, permissões) acessíveis do celular; app local sem depender de nuvem de terceiros; gateway multi-consumidor; atualização assinada; mobile-first. [C/H]

---
## Atualização Órbita P1 (2026-12-07) — Autenticação Anthropic
O Órbita agora configura e **troca a conta Anthropic pela própria interface** (Configurações → Geral → *Autenticação Anthropic*): conta Claude (assinatura, via fluxo oficial `claude auth login --claudeai`, link + código) **ou** API key (validada, cobrança por consumo). O método é **explícito** e nunca há fallback silencioso da assinatura para API faturada. Só o administrador altera; os demais usuários só leem o estado. Fluxos, precedência medida e limitações por ambiente: `P1_ANTHROPIC_AUTH.md`. Homologação com conta real **pendente do proprietário**.
Correção ao §5 deste documento (fluxo de login): o botão antigo usava `--console` (login do Console/API), não a assinatura.
