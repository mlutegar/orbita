# Órbita — Arquitetura técnica (P0)

Legenda: [C] confirmado · [H] hipótese · [?] não verificado. Base: `master` @ `a7b68ec`, `0.2.0-rc15`.

## 1. Stack [C]
- **Backend:** Python 3.12, Starlette + uvicorn + sse-starlette. `claude_web.py` monolítico (**12.877 linhas, ~557 KB**), `claude_web_db.py` (Postgres/asyncpg), `claude_web_db_sqlite.py` (SQLite stdlib), `bg_tasks.py`, pacote `cw/`.
- **IA:** `claude-agent-sdk>=0.1` (ClaudeSDKClient), CLI `claude` (`@anthropic-ai/claude-code` no Docker), `openai-codex>=0.147` (Codex CLI), Gemini por API (opcional). `anthropic` (opcional, "melhorar prompt").
- **Frontend:** React 18.3, Vite 5.4, Tailwind 4.3, react-markdown, pdfjs-dist 4, lucide. Estado em `AppContext`/`AuthContext`/`UiActionsContext`. Build → `static/` (versionado no git).
- **Banco:** PostgreSQL 16 + pgvector (Docker/servidor) **ou** SQLite embutido (app instalado). Tabelas `users`, `user_sessions`, `messages` (+embedding), preferências por usuário. Migração idempotente no startup, sem ferramenta versionada.
- **Estado em arquivos:** `claude_web_*.json` (abas, grupos, tags, filas, rascunhos, histórico de prompts ~7,9 MB, pipeline ~4,5 MB, config…) — **ignorados pelo git** (`.gitignore` linhas 50–51) [C].
- **Empacotamento:** PyInstaller (`build/orbita.spec`), Inno Setup (Windows), create-dmg (Mac). Scripts `scripts/install-*.{ps1,sh}`.

## 2. Árvore (principais diretórios)
```
/                      claude_web.py (servidor+rotas+IA), claude_web_db*.py, bg_tasks.py, test_*.py (~50), Dockerfile, docker-compose.yml,
                       deploy-orbita.ps1, README/CHANGELOG*, VERSION, requirements*.txt/.lock
cw/                    módulos extraídos: claude_locator (acha/valida o CLI, auth_status), orbita_gateway + gateway_models (cliente/modelos do gateway),
                       telegram_bot/agent/memory, updater (atualização assinada), lifecycle, tray, appwindow (janela), pairing (QR), client_ip,
                       folders, gitclone, projectfiles, procutils, netutils, nowindow, quickprompts, staticmime, version
frontend/src/          components/ (chat/, settings/, AccountPanel, AdminPanels…), context/, hooks/, utils/, config/, api.js, App.jsx
frontend/e2e/          verificações e2e por prompt (p38…p62; Python/CDP + prints)
static/                bundle de produção servido pelo Starlette (+PWA/service worker)
build/                 spec PyInstaller, installer.iss, scripts de build win/mac, ícones
scripts/               instaladores, p46_eval, p47_prompt_size, p48_*, p63_compare
.github/workflows/     release.yml (build/publicação), install-scripts.yml
docs/                  CONTEXTO_ORBITA.md (antigo), ORBITA_GATEWAY.md, PUBLICAR_VERSAO.md, TESTE_MANUAL_INSTALADOR.md, pNN-prints/, brain/ (NOVO)
obsidian-orbita/, obsidian-gerenciar_claude_no_iphone/   notas internas (versionadas)
claude_web_attachments/, claude_web_history/(+_archive)  dados de runtime locais (não versionados)
```

## 3. Backend e rotas [C]
Rotas registradas ao fim de `claude_web.py` (~L12300+): auth (`/api/auth/*`, `/api/users*`), projetos/abas, chat/IA (`send`, `ask`, `ask/stream`, `ask-image`, `interrupt`, `permission`, `switch_model`, `tab_model`, `models`, `plan`, `auto`), fila/rascunho/histórico/sessões, terminal (`term/*`), arquivos/anexos, portas/proxy, sistema (`events` SSE, `config`, `usage`, `usage_plan`, `restart`, `claude-login/*`, `codex-login/*`), pareamento, atualização. Middleware `auth_middleware` central + função `authed(request)` por rota.

## 4. Workers / filas [C]
Sem broker externo. Tarefas asyncio em processo: `_autosave_loop`, `_idle_suspend_loop` (suspende abas ociosas → `SuspendedClaude`), `_flush_transcripts_loop`, `_frontend_watch_loop`; fila de prompts por aba (`asyncio.Queue`); `bg_tasks.py` para tarefas em segundo plano das abas; bot do Telegram (long polling).

## 5. Agentes de IA e provedores
Ver §IA abaixo e ORBITA_STATUS. Resumo: **Claude Code via SDK** (principal); **gateway** `/api/ask*` (texto via Anthropic API/CLI, imagem via CLI); **Telegram** (`claude -p --model haiku` com fallback na API se houver key; ou gateway); **Codex** (CLI openai-codex); **Gemini** (API key, opcional).

## 6. Autenticação do app (usuário → Órbita) [C]
Login e-mail+senha (bcrypt, 8–72 bytes), cookie `auth_sid` HttpOnly (Secure só em https, P54), sessões 30 d, rate limit 5 falhas/5 min, token de acesso `?t=` (env `CLAUDE_WEB_TOKEN` ou gerado em `claude_web_token.txt`), registro controlado por `ALLOW_REGISTER`, reset de senha por `ALLOW_RESET_PASSWORD`/localhost, pareamento por QR (código 10 min, uso único), admin só criado localmente. IP real via `CF-Connecting-IP` de proxy confiável.
(Autenticação **Anthropic** → ver `ORBITA_STATUS.md` §3 e a seção abaixo.)

## 7. Armazenamento [C]
Dados do app: `%APPDATA%\Orbita` / `~/Library/Application Support/Orbita` (instalado) · `/app/data` (Docker) · raiz do repo (modo código). Chaves de API opcionais em `<STATE_DIR>/.anthropic_api_key` e `.openai_api_key` (**texto puro**). Credenciais do Claude CLI em `~/.claude` (`CLAUDE_CONFIG_DIR=/home/orbita/.claude` no Docker, volume `claude-home`). Anexos em `<projeto>/.orbita/attachments/<sessão>/`.

## 8. Infra, ambientes, build e deploy
- **Dev:** `python claude_web.py [--reload]`, `npm --prefix frontend run dev` (proxy → 8765). `npm run build` roda lint antes do vite.
- **Instalado (desktop):** servidor local + bandeja + janela; SQLite.
- **Servidor "kvm8"** [C pelo CHANGELOG/compose]: Docker compose (`db` pgvector + `claude-web`), usuário 1000:1000, bind em 127.0.0.1 por padrão, publicado atrás de Cloudflare Tunnel (`orbita.mlutegar.com`) [C: CF-Connecting-IP, ORBITA_GATEWAY.md]. Volumes: data, claude-home, workspace, projetos, dev-home/{ssh,gh,git,codex}. Script `deploy-orbita.ps1` [H: deploy remoto; **não executado**].
- **CI/CD:** `.github/workflows/release.yml` (build + Release com manifesto assinado) e `install-scripts.yml`. Releases por tag `v0.2.0-rcN` (ver `docs/PUBLICAR_VERSAO.md`). [C existe; execução recente [?]]
- **Dependências críticas:** claude-agent-sdk, Claude CLI, starlette/uvicorn, asyncpg/bcrypt, pywebview/pystray (desktop), cryptography (assinatura de updates), pdfjs-dist.

## 9. Fluxo de uma mensagem
SPA → `POST /api/send` → fila da aba → `ClaudeSDKClient.query` (processo `claude` filho, `cwd` do projeto) → mensagens do SDK → `emit()` → SSE `/api/events` → SPA; transcritos em memória + flush periódico para JSON; `claude_session_id` guardado em `session_meta` para `resume`.

---
## Atualização Órbita P1 — módulo `cw/anthropic_auth.py` (substitui, nesta área, o §7 "chaves em texto puro" e o login por globais)
- **Fonte única de verdade** da autenticação Anthropic: método configurado (`anthropic_auth.json` em `DATA_DIR`), armazenamento da API key (**DPAPI no Windows**, arquivo 0600 nos demais; legado `.anthropic_api_key` só lido), política de ambiente (`build_env` / `env_overrides`), resolução de estado (`AnthropicAuth.resolve`) e `LoginManager` (uma sessão por vez, dona, timeout, verificação por `auth status`).
- **Consumidores** passam a usar o ambiente decidido: SDK (`_sdk_kwargs()` → `ClaudeAgentOptions.env`), subprocessos `claude --print` do gateway/melhorar prompt/`/usage` (`env=_claude_env()`), Telegram (`ClaudeInterpreter(env_fn=…)`), `/api/models` (usa a chave só no método API key), diagnóstico e painel (`_session_cli()` = mesmo CLI das sessões). O `lifespan` **não** despeja mais a chave em `os.environ`.
- **Rotas** `/api/claude-login/*` ficaram finas em `claude_web.py` (autorização `_admin_gate` + `_same_origin` + ligação ao CLI): `check`, `state` (alias `status`), `start`, `submit-code`, `cancel`, `logout`, `set-method`, `set-key`, `remove-key`, `probe`.
- **Docker:** `_STATE_DIR` é `/app` (efêmero); config/chave novas vão para `DATA_DIR=/app/data` (volume). Perfil do Claude em `/home/orbita/.claude` (volume `claude-home`).
- Frontend: `ClaudeLoginPanel.jsx` reescrito (estados, confirmações via `ConfirmDialog`, polling em vez de SSE com token na URL).
Diagramas antes/depois: `P1_ANTHROPIC_AUTH.md` §2–3.

---
## Atualização Órbita P1a — gateway
- `cw/gateway_errors.py`: `classify()` (código de saída + stdout/stderr + timeout → categoria estável), `error_body()`, `redact()`, `log_detail()`. Usado por `/api/ask`, `/api/ask/stream`, `/api/ask-image` via `_gw_fail`/`_gw_log` (log estruturado com `req`, `auth`, `code`, `origem`).
- `get_claude_cmd()` e `_tg_cli_path()` usam `_session_cli()` (CLI embutido do SDK = sessões web).
- **Fora do Órbita:** o agente do WhatsApp (eng-iazan, PM2 no host) tem **motor próprio** (`claude -p` + `CLAUDE_CODE_OAUTH_TOKEN`) e não passa pelo gateway. Tabela comparativa A/B/C/D em `P1A_GATEWAY_AUTH.md` §3.

## Órbita P1b — Gateway de agentes
`cw/agent_gateway.py` + `/api/v1/agents/*`: integrações cadastradas (chave `orb_agt_` própria, hash em `data/agent_integrations.json`), catálogo de ferramentas por integração, agente via Claude Agent SDK com MCP in-process (`mcp__tools__*`), sem ferramentas nativas, cwd vazio, `setting_sources=[]`; pausa em `requires_action` e retomada por `tool-results`. Sessões por (integração, usuário, conversa) em `data/agent_sessions.json`. Detalhes: `P1B_AGENT_GATEWAY.md`.

---
## Atualização Órbita P2 — Brain Connect (executado originalmente como P1d; renumerado P2)
- `cw/brain_connect.py` (puro, sem rede): validação estrita de URL do ChatGPT (conversa comum, de projeto `/g/g-p-…/c/<uuid>` ou de GPT), store por projeto (`DATA_DIR/claude_web_brain.json`, atômico, 0600, ignorado pelo git), análise de prompt (tamanho, `Pn`, nome sugerido, sensíveis), vínculos (só metadados), relatório do transcript.
- 8 rotas em `claude_web.py`: `GET/POST /api/brain-connect`, `/remove`, `/analyze`, `/confirm-import` (idempotente por `import_id`; o envio continua sendo `/api/send`), `GET /report`, `POST /report-sent`, `GET /links`. Autorização: `authed` + **administrador** (`_is_admin_req`) + projeto conhecido/dentro das pastas permitidas; mutações com `_same_origin`.
- Frontend: layout `.brain-split` (screens | painel Brain) em `App.jsx`; estado de UI em `brainStore.js`; `useBrain` segue o projeto ativo; o prompt importado vira **rascunho** do `InputBar` via evento `orbita-draft-insert` (acrescenta, nunca envia).
- Decisão: **sem iframe/proxy** (CSP `frame-ancestors` do ChatGPT). O ChatGPT abre em janela/aba externa com `noopener,noreferrer`. Detalhes: `P2_BRAIN_CONNECT.md`.

---
## Atualização Órbita P3 — Tailscale Connect
- `cw/tailscale_connect.py` (puro, runner injetável): localiza a CLI em caminhos oficiais, `version`/`status --json` (lista branca de campos), `ConnectJob` (`tailscale up` sem flags, 1 por vez, 120 s), ping/sonda só para pares listados pelo status, diagnóstico por passos.
- 6 rotas `/api/tailscale/{status,connect,connect/cancel,open-app,ping,diagnose}`; gate `_ts_gate` = admin + (ações) mesma origem + **máquina local** (`loopback` + Host local + não-servidor). A VPS nunca executa Tailscale.
- Frontend: `TailscaleConnect.jsx` na seção “Tailscale Connect” de Configurações. Convive com Cloudflare Tunnel e pareamento QR (inalterados).

## Órbita P3.1 — decisões de arquitetura
- **"Local" para o Tailscale Connect** (`_ts_is_local`): par TCP em loopback **e** Host local **e** sem cabeçalhos de proxy/túnel **e** Origin==Host **e** não ser instância de servidor. Loopback sozinho não prova que o navegador está no mesmo PC (cloudflared/ngrok/`tailscale serve`/nginx chegam por 127.0.0.1).
- Diagnóstico/ping serializados (`_TS_PROBE_LOCK`), porta sempre a do Órbita, alvo só entre pares listados pelo próprio Tailscale.
- Telegram: rascunho guarda `final`+`final_fp`; qualquer parte nova invalida `final`/`route`/`routed`; `_exec` revalida a impressão digital antes de enviar.

## Órbita P3.3 — decisões de arquitetura (atualização remota)
- **Um atualizador só.** `cw/updater.py` continua executando consulta/validação/download/instalação; `cw/remote_update.py` só autoriza, coordena e persiste (`Store`, `UpdateGate`, `Coordinator`, `reconcile`). `Updater.install` ganhou `expect_version/expect_sha256` e recusa downgrade; `Updater.target()` expõe o alvo ao servidor (o SHA256 não vai ao navegador).
- **Autorização:** opt-in local único (gate `_strict_local` do P3.2) com `epoch`; remoto = sessão real de administrador + senha na hora ⇒ ticket HMAC de uso único preso a sessão/versão/SHA256/computador + CSRF HMAC + nonce + idempotência. Tailscale/IP nunca autorizam. Rotas locais antigas `/api/update/{check,settings,install}` inalteradas.
- **Porta atômica:** `UPDATE_GATE.admit()/release()` em `run_send`, `run_send_codex`, `run_send_antigravity` (wrappers das `_run_send*_impl`) e `_GatedSem` nos one-shots `/api/ask*`; `try_freeze()` consulta a atividade e congela sob o mesmo lock. Atividade desconhecida ⇒ não congela.
- **Operação persistida** (`orbita_remote_update.json`): estado gravado antes do `quit`; no processo novo `reconcile()` conclui (`done` só com versão em execução == alvo). Espera `when_idle` vive no servidor (thread) e é retomada na subida.
- **Front:** `__APP_VERSION__` (Vite, do `VERSION`) permite detectar interface ≠ servidor; reconexão com recuo e limpeza de caches da PWA (`utils/remoteUpdate.js`, `hooks/useRemoteUpdate.js`, `RemoteUpdatePanel.jsx`).
- **Instância:** `instance_kind` = `desktop` | `server` (Docker/VPS) | `source` | `unsupported_platform`; só `desktop` instala.

## Órbita P3.4 — decisões de arquitetura
- Identidade do aparelho = sessão de dispositivo pareado (hash SHA-256; ref pública de 10 hex); autorização guardada no `Store` da atualização remota, sem novo pareamento.
- `UpdateGate` (admit/release/try_freeze atômico) em todos os pontos que executam trabalho; o atualizador local usa `Coordinator.local_install`.
- Transporte sensível: https, proxy confiável com https, Tailscale ou loopback.
- `reconcile_on_boot(healthy)`: DONE exige versão esperada e backend saudável; `validate_request` cancela estado incoerente.

## Órbita P1.2 — decisões de arquitetura (execuções)
- **Execução ≠ interface.** `busy` só é liberado pelo fim real da execução, por recuperação explícita ou pelo monitor quando o processo comprovadamente não existe; nunca por um pedido de cancelamento.
- **Cancelamento = operação** (`cw/exec_recovery.CancelOps`): uma por aba, prazos explícitos, estados públicos, idempotente.
- **Encerramento forçado só com prova de posse** (`Ownership`): descendência viva do `claude` da aba ou órfão registrado com token de início igual. Sem prova, não mata. Nunca por nome de processo.
- **Receive em tarefa própria** (`_await_drive`) com vigia do processo: libera lock e `UPDATE_GATE` mesmo sem evento final.
- **Tarefas em segundo plano** sincronizadas com o processo real (`lost`).
- **Fila retida** após resultado desconhecido: nada reexecuta sozinho. UpdateGate e remote_update inalterados; só a leitura de atividade (`_ru_activity`) distingue estados.

## Órbita P1.2.1 — decisões de arquitetura (diagnóstico e segurança)
- **Posse de processo é prova, não heurística:** token de início + cadeia de pais + registro do monitor; reconferência no instante do encerramento (handle no Windows, `pidfd` no Linux). Falha na prova ⇒ não encerra (falha segura).
- **Autoteste por plataforma** (`force_capability`) liga/desliga o encerramento forçado; nenhuma plataforma é "homologada" por mock.
- **Diário JSONL** (`cw/exec_journal.py`): lista fechada de campos, rotação e retenção, quarentena de corrupção; o reinício nunca presume sucesso e nunca reexecuta. Fonte do histórico de incidentes e do diagnóstico copiável.
- **`_destructive_gate`:** ações destrutivas exigem admin + confirmação + Origin válida; o cliente interno do Telegram é recusado por cabeçalho.
- **UpdateGate intocado:** apenas a classificação de atividade (`_ru_activity`) distingue vivo, morto, desconhecido e travado.

## Regra de arquitetura (P1.3): o event loop não faz I/O pesado
- Rotas `async` nunca chamam `subprocess`, PowerShell, `netstat`, varredura de JSONL ou gravação com fsync diretamente: usam `asyncio.to_thread`.
- Gravações de estado: `flush_transcripts_async` (retrato + thread), `_CoalescedSaver` (rascunhos, fila, prompts, uso), `save_open_tabs` (thread coalescida). Antes de `os._exit`, `_final_flush` (registrado em `lifecycle.register_pre_exit`).
- Histórico: leitura do fim do JSONL (`_history_tail_fast`, `_history_last_seq_fast`, `_history_count` por blocos).
- Segurança de encerramento: `procutils.list_listeners()` é sempre fresco e nunca lista todos os processos; a prova de "local" (`_strict_local`) não tem cache.
- `cw/loop_monitor.py`: vigia independente (thread) que só observa e guarda pilhas em `<dados>/diag/`.
- Auditoria: `python scripts/p13_soak.py` (soak) e o teste `test_p13.py` (regressão de cada causa).

## Regra de arquitetura (P1.4): uma janela é só uma visualização
- **Uma instância do backend.** Janelas extras = `webview.create_window` no **mesmo processo**, apontando para `127.0.0.1:<porta>`. Proibido iniciar outro servidor, bot, gateway, atualizador, processo principal ou processo Claude por causa de uma janela (`cw/winmgr.py` não tem nenhum desses caminhos).
- **Registro de janelas** (`winmgr.Registry`, thread-safe): id (`main` = principal; `w<8hex>`), conversa selecionada (só a chave), `hidden`. Teto `MAX_WINDOWS = 5`: cada janela mantém 1 SSE e o Chromium limita 6 conexões HTTP/1.1 por host por perfil (compartilhado entre janelas).
- **Fechar:** secundária destrói; principal só esconde (a bandeja segue). Encerrar = Sair/Encerrar aplicação/Cmd+Q/atualização. `quit()` e `_final_flush` fotografam as janelas antes de sair.
- **Estado visual por janela:** `windowScope.js` prefixa (`w:<id>:`) as chaves visuais do `localStorage` nas janelas `?w=<id>`; principal/navegador/celular inalterados.
- **API de janelas é local e fechada:** loopback + autenticação + Origin == Host + só o id/chave de conversa existente; a URL é montada no servidor. O `js_api` do pywebview não ganha métodos de janela.
- **Restauração** (`orbita_windows.json`, desligada por padrão): só visualização (ids, chaves, geometria sanitizada); nunca texto, prompt ou execução.

## Atualização P10.1 — Órbita Brain [C]
Pacote `cw/obrain/` (módulos puros): `kb` (formato `orbita-brain-kb` v1, `safe_join`), `store` (SQLite WAL em `DATA_DIR/orbita_brain/brain.sqlite3`, fora do Git), `context` (recuperação seletiva com origem), `engine` (interface de motores), `git` (subprocessos assíncronos sem shell), `service`, `routes` (`/api/obrain/*`). `claude_web.py` só injeta o motor Claude (`claude --print --tools ""`, atrás da porta de atualização `_OB_GATE`), a lista de projetos e as rotas. Frontend: `components/obrain/*` e `screens/ObrainScreen.jsx` (lazy). Conversas = locais; conhecimento = base externa (Git privado). Detalhes: `P10_1_ORBITA_BRAIN.md`.

## Atualização P10.1.1 — Brain persistente [C]
`cw/obrain/claude_cli.py` (`ClaudeCliSessionEngine`): um `claude --print --output-format stream-json --resume|--session-id` por turno, `--tools ""`, `--strict-mcp-config`, `--setting-sources ""`, `--disable-slash-commands`, prompt de sistema em arquivo, cwd estável por conversa, restrição verificada no evento `init`, `taskkill /T` no cancelamento, spawn atrás de `_OB_GATE`/`UpdateFrozen`. `store.py` v3: `sessions`, `checkpoints`, `runs` (uma execução por conversa; idempotência por `client_msg_id`; `recover_interrupted` no boot). `service.py`: `start_run`/`_execute`/`_do_turn` (retomada, bootstrap de recuperação, 1 retry só em "sessão ausente"), `cancel_run`, checkpoints, backup criptografado, `kb_inspect/kb_upgrade`. Eventos `{"type":"obrain"}` pelo SSE existente (deltas fora do ring). Frontend: `ObrainChat` (streaming/epoch/polling), `ObrainSession`, `ObrainSettings` (assistente de pasta). Brain Connect removido. Detalhes: `P10_1_1_PERSISTENT_BRAIN.md`.

## Atualização P10.1.2 — Brain
Argv do motor ganhou `--permission-mode dontAsk`; o processo roda com `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` (`_safe_env`). `--bare` não é usado (desliga OAuth/assinatura). Checkpoints: sessão perdida → fallback pelo histórico SQLite; erros de motor viram 502/503 com `code`/`retryable`; conflito → 409. Portabilidade: `Store.rekey_project` / `BrainService.rekey_project` / `POST /api/obrain/rekey-project`. Associações e bases (`config.json`) são por máquina e não entram no backup.

## Atualização P10.1.4 — Onboarding e sincronização
Novos módulos em `cw/obrain/`: `paths.py` (pasta padrão/validação de destino), `sync.py` (plano/sincronização/conflitos sobre `git.py`), `onboarding.py` (`OnboardingMixin` do `BrainService`: assistente, base padrão, sync com lock por base, conflitos assistidos por sessão isolada sem ferramentas). Rotas: `setup/defaults`, `setup/apply`, `bases/default`, `sync/plan`, `sync/run`, `git/init|remote|history`, `conflicts[/assist|apply|abort]`. Evento SSE `{"type":"obrain","event":"config"|"sync"}`. `config.json`: `default_base_id`, `last_sync`. Frontend: `ObrainSetup`, `SyncPanel`, `BrainMarkdown`; preferência `group-by-project` com migração única.

## Atualização P10.1.5
`paths.check_target` ganhou `synced_folder` (OneDrive/Dropbox/iCloud/Google Drive: só aviso; nada é movido). Sem outras mudanças de arquitetura.

## Atualização P10.1.6 — Anexos do Brain
Novos módulos em `cw/obrain/`: `attachments.py` (puro: limites, validação por extensão/MIME/assinatura, extração de texto de texto/Office com ZIP/XML seguros, Pillow para imagens/miniaturas, caminhos seguros), `att_service.py` (`AttachmentsMixin` do `BrainService`: upload em fluxo, deduplicação por projeto com trava, recuperação seletiva, preparo dos blocos do turno, ações explícitas, integridade), `att_backup.py` (backup criptografado v2 em fluxo com manifesto SHA-256). `store.py` v4: tabela `attachments` (+cópia do banco antes de migrar). `claude_cli.py`: `stream_turn(blocks=…)` usa `--input-format stream-json` (blocos `image`/`document`), mantendo `--tools ""`. `routes.py`: `/api/obrain/attachments/{upload,pending,delete,info,file,thumb,text,action,verify}` e listagem por projeto. Frontend: `ObrainAttachments.jsx` (rascunho no servidor por conversa, chips, visualizador). Regra: **anexo é dado não confiável**, o motor segue sem ferramentas e o conteúdo privado nunca fica dentro da base de conhecimento.

## Atualização P10.1.7 — Brain unificado
Novo `cw/obrain/ui_service.py` (`UnifiedMixin` do `BrainService`): cadastro persistente de projetos (`config.json["projects"]`, chave estável + apelidos de caminho, `sync_projects`/`locate_project`), instruções em camadas (`instr_get/save/migrate/effective`; `_guidelines` relê `BRAIN.md` e `projects/<id>/INSTRUCOES.md` a cada mensagem) e execução de prompts (`exec_prepare/opened/sent/fail`, `exec_report_text`). Esquema SQLite v5: tabela `prompt_runs` (precedida de cópia em `backups/pre-migracao/`). `context.py`: regra 8 (execução só por clique; relatório é dado) e `PRECEDENCE`. `routes.py`: `/instr*`, `/projects/locate`, `/prompts/exec*`, `/prompts/runs`; `/config` devolve o cadastro com `available/open_tab/active`. `claude_web.py` injeta `tab_info`/histórico de sessões. Fluxo de execução: servidor valida e registra → cliente usa `/api/open` e `/api/send` existentes (idempotentes por `request_id`/`msg_id`) → servidor confere projeto da aba. Frontend: `SidebarBrains.jsx`, `obrainStore.js` (cadastro compartilhado), `ObrainInstructions.jsx`, `PromptCard.jsx`, `promptExec.js`; `ObrainScreen` sem segunda barra. `att_service.py`: `documentos-compartilhados/` + `git check-ignore`. `config.json`: `RLock` + repetição de `os.replace` no Windows.


## P10.1.8 — ajustes de arquitetura
* `exec/opened` distingue **aba ainda não registrada** (`tab_not_ready`, recuperável, 409) de **aba de outro projeto** (`wrong_project`, fatal). O cliente repete a confirmação por ~15 s antes de enviar; o envio continua idempotente (`msg_id` = id da execução).
* `claude_session_id` da execução é completado sob demanda (listagem/relatório) a partir da aba.
* Migração do banco: transação única, backup prévio (`backups/pre-migracao`), restauração por `scripts/p1018_rollback_db.py`.


## P10.1.9 — ZIP no Brain (arquitetura)
* `cw/obrain/att_zip.py` (puro): `analyze_zip` valida o contêiner e extrai entrada por entrada para `attachments/_tmp/zip-<uuid>/<n>.part` contando bytes reais; o caminho interno é só metadado (`clean_path`), nunca caminho de disco. Classifica cada entrada: `analyzed`/`stored`/`ignored`/`blocked`.
* `att_service._finalize_zip`: sob `_blob_lock`, grava o ZIP original e os arquivos aceitos como blobs por hash (`_put_blob`, dedupe por projeto, consultas em lote), e insere pai + filhos numa transação (`Store.add_attachment(a, children)`); rollback dos arquivos novos em qualquer falha; pasta temporária sempre removida.
* Modelo de dados (migração **v6**): `attachments.parent_id`, `attachments.zip_path`; filhos têm `status='child'` (não aparecem como anexos da mensagem, contam para blobs/cota/backup/verificação). O manifesto completo fica em `meta.entries` do pai (fora das respostas comuns; rota `GET /api/obrain/attachments/zip`).
* Turno: `_prepare_zip` (listagem + documentos-chave dentro de 12 000 caracteres + ≤3 nativos); perguntas seguintes: `retrieve_attachments` pontua também os filhos (`Store.project_children`). Reuso do pacote clona as linhas dos filhos.
* Cancelamento: `threading.Event` acionado por cancelamento da tarefa **ou** desconexão detectada (`request.is_disconnected`) durante a extração; o que já foi gravado é desfeito/removido.
* Ações: `zip_import` (só propõe), `save_zip_kb` (confirmação; um registro de fonte `unreviewed` por documento de texto; não sobrescreve; sem commit/push).


## Atualização P10.1.10 — memória/prompts automáticos e instruções em 4 níveis [C]
* **Pós-resposta** (`service.start_run` → após `update_message(... status='ok')`): `_auto_memory` e `_auto_prompts` rodam em `to_thread`, só para a resposta final. Registrar não executa nada (sem Git, sem `prompt_runs`, sem aba).
* **Esquema v7:** `memory(origin, conv_id, dedup)`, `prompts(conv_id, title, origin)`, `prompt_versions(project_key, code, rev, …)`, `msg_prompts(msg_id, idx → code)`, `user_instructions(scope, key, text, rev)`. Mensagens do assistente saem de `Store.messages*` com `prompt_refs` e `memory_refs` (`_with_refs`).
* **Contexto em 4 níveis** (`context.system_prompt`): SYSTEM → corporativo (BRAIN.md, cercado) → pessoal (SQLite) → projeto (local + INSTRUCOES.md, cercado) → PRECEDENCE. Relido a cada mensagem. `ui_service.instr_*` com escopos `corporate|personal|project` (`global` = alias de `corporate`); `PUBLIC_GUIDELINES` para o nível 1.
* **Front:** `BrainMarkdown` (chips de anexo, índice de blocos orbita-prompt por texto → `prompt_refs`, bloco de memória oculto), `PromptCard.PromptDraftBlock` (barra discreta), `ObrainChat.MemoryNote`, `ObrainInstructions` (4 níveis + efetivas).


## Atualização P10.1.11 — Acesso controlado a arquivos e entre projetos [C]
Novos módulos `cw/obrain/access.py` (motor puro: validação de caminhos, redação, operações, orçamento, cache, auditoria) e `cw/obrain/access_service.py` (`AccessMixin`: raízes por projeto, permissões entre projetos, configuração, rodadas no turno). Fluxo no `_do_turn`: referências explícitas → leitura automática; resposta com bloco ` ```orbita-consulta ` → execução em thread → nova chamada na mesma sessão (até 2 rodadas). `ClaudeCliSessionEngine` inalterado (`--tools ""`, MCP estrito, `init` conferido). Rotas: `GET /api/obrain/access`, `/access/audit`, `POST /access/{enable,roots/add,roots/remove,cross,restrict,aliases}` (administrador, mesma origem). Configuração em `config.json["access"]`; auditoria em `orbita_brain/access_audit.jsonl`. Decisão A×B e limites: `P10_1_11_BRAIN_FILE_ACCESS.md`.

## Atualização P10.1.11.1 — Estrutura da tela de conversa do Brain [C]
`ObrainScreen` (`ob-content-chat`, sem rolagem) → `ObrainChat` (`ob-chat`, coluna flex) → `ob-scrollwrap/ob-scroll` (único elemento rolável, com `stick`/`ob-tobottom`) + `ob-dock/ob-composer` (pílula: `AttachButtons` menu **+**, textarea autoajustável, envio/cancelar). `obrainStore` ganhou `chosen` (último Brain usado) e `ObrainScreen` mostra `BrainPicker` quando não há Brain escolhido. Altura útil vem de `--app-height` (`useViewportHeight`, `visualViewport`) e `env(safe-area-inset-bottom)`. Sem mudanças no backend.

## Atualização P10.1.12 — Ciclo de execução do Brain [C]
`/api/send` (msg_id = id do `prompt_run`) → `run_send` → `_claude_handle_msg` (ResultMessage.result) → `finally`: `_obrain_exec_done` → `BrainService.exec_finalize_async` → `Store.finalize_prompt_run` (idempotente) → evento SSE `obrain/exec_update` → `execStore.js` → `ExecRunPanel`. Retorno: `report_forward` (CAS `report_state`) → `start_run` do Brain (ou `queued`) → `after_brain_run` (`analyzed`, drena a fila). Banco Brain v8 (colunas novas em `prompt_runs`). Sem executor novo; o Brain segue sem ferramentas.

## Atualização P10.1.12.1 — Análise de relatórios e escrita no SQLite
`report_state` separa a análise (`analysis_failed|cancelled|uncertain`) da execução técnica; `report_attempts` guarda cada tentativa; `after_brain_run(code)` grava o desfecho real; `report_forward(retry=True)` reanalisa por CAS. `Store.tx(write)` serializa escritores em ordem de chegada (`_FifoLock`); listas usam colunas leves; `BrainService.read_heavy` limita leituras pesadas. Banco v10.


## Voz (rc31)
`cw/obrain/voice.py`: `VoiceService` único (Brain `/api/obrain/voice/*`, abas `/api/voice/*`), motores `local_whisper` (em processo ou, no app empacotado/com `whisper_python`, subprocesso do Python configurado), `openai` (consentimento explícito, nunca fallback) e `fake`. Áudio temporário em `voice_tmp`, apagado sempre.

## Mensagens do Brain — ciclo de estados e acompanhamento (P10.1.27.3)
- `cw/obrain/messages.py`: formato de `MENSAGENS.md` (campos `Papel`, `Conversa`; seções `### Versões` e `### Histórico`), `TRANSITIONS`, `check_transition`, `push_version`, `log_transition`, `waiting_days`.
- `cw/obrain/messages_service.py`: `msg_action` (ações `sent`, `waiting`, `answered`, `close`, `cancel`, `restore`, `pending`, `copied`), `msg_delete` (`POST /mensagens/delete`, exige `confirm`), `msg_waiting_chunk` (resumo compacto injetado em `_retrieve`), `msg_backup_files`, `_msg_migrate` (idempotente, com cópia prévia).
- `cw/obrain/att_backup.py`: o backup v2 inclui `mensagens/<base>/<pasta>/MENSAGENS.md`; na restauração vão para `backups/restored-mensagens/<data>/` (nunca sobrescrevem o arquivo vivo; caminhos com `..` abortam).
- Frontend: `ObrainMensagens.jsx` (central), `MensagemCard.jsx` (cartão do chat e `SaveAsMessage`, com trecho selecionado), `obrainStore.prefill` + `ObrainChat.jsx` (“Analisar com o Brain” só preenche o campo).

## Atualização P10.1.25 (parte A) — Home e modos
Navegação do frontend: `state.screen` (sem roteador). Novo valor `'home'`; **modo** é derivado (`utils/startScreen.js::modeOfScreen`: `home` | `obrain`→Brain | demais→Abas). Todas as telas continuam montadas (`.scr`/`.on`), então a troca de modo não perde estado. Tela de abertura = `resolveStartScreen({pref, lastMode, search, hash, secondary})` aplicada no estado inicial do `AppProvider` (links diretos e janelas `?w=` mantêm o comportamento anterior); `state.bootHold` impede que a chegada das abas (SSE) troque Home/Brain pelo chat. `state.lastAbasScreen` guarda a última tela de Abas. Preferência: `localStorage` `orbita_start_pref:<usuário>` / `orbita_last_mode:<usuário>`, compartilhada entre janelas pelo evento `storage`. Sem mudanças no backend.

## Integração rc39
Mensagens (`cw/obrain/messages*.py`, `ObrainMensagens.jsx`) e Home/modos (`state.screen='home'`, `utils/startScreen.js`) são independentes e coexistem sem arquivo de código em comum alterado. Concorrência no `MENSAGENS.md`: trava por arquivo na thread + `.lock` entre processos + escrita atômica + `rev` otimista (409 `conflict`), validada por `test_p10_1_27_3_concorrencia.py`. Backup criptografado v2 inclui `MENSAGENS.md` (não abre em versões anteriores).

## Atualização P10.1.30 — Catálogo dinâmico de modelos
- Fonte única da lista de modelos Claude: `cw/model_catalog.py` + `claude_web._merged_claude_models`. Descoberta pelo pedido de controle `initialize` do Claude Code instalado (campo `models`), em segundo plano (`_model_catalog_loop`), cache em `claude_web_model_catalog.json`, backoff, sem inferência. `GET /api/models` entrega a lista mesclada (embutida/API + CLI + IDs personalizados) com `verified`/`is_new`/`cli_warning`; `POST /api/models/refresh` força a consulta. Front: `ModelCatalogBar` (atualizar, horário, ID personalizado) no menu Modelo e em Configurações → Modelos. Requisitos de versão: `cw/claude_runtime.MODEL_REQUIREMENTS`.

## Atualização P10.1.32 — Sessões concluídas
`cw/obrain/session_wrap.py` (`SessionWrapMixin`): decisão pura (`evaluate`) + `git_dirty` + estado persistido em `user_instructions` (escopo `wrap`: dispensadas/fechadas por execução). Sinais da aba vêm de `claude_web._obrain_tab_signals` e o fechamento de `_obrain_close_tab` (= `_close_tab_state(force_snapshot=True)`), injetados em `build_routes` por parâmetro (nunca por atributo do proxy `_Lazy`). Rotas `/api/obrain/session-wrap[/dismiss|/recheck|/close|/pref]`. O servidor revalida tudo ao fechar; fechar é idempotente (trava por aba). Sem segundo mecanismo de fechamento, sem chamada a modelo, sem migration.

## Atualização P10.1.33 — estado de execução e vínculo de sessão
`cw/obrain/session_state.py` (derivação pura + leitura somente leitura de transcrições) e `cw/obrain/session_service.py` (mixin: reconciliação, retomar, recuperar, consulta, exclusão). O estado vivo continua em memória (`RunTracker`); o **vínculo** e o motivo da parada ficam em `prompt_runs` (migração 13). Regra: toda tela e o Brain leem `derive()`; ninguém recalcula estado por conta própria. O ambiente (abas, transcrições, abrir sessão) é injetado por `set_session_env` — no serviço **real**, não no proxy de rotas.
## Diagnóstico de erro e reinício de sessão (P10.1.34)
- `cw/obrain/diagnostics.py`: `diagnose_exception` (código estável `BRN-<Tipo>-<hex4>`, etapa, `arquivo:linha`, tudo redigido), `friendly_internal_error`, `diagnostic_text`. O traceback redigido vai ao logger `orbita.brain`; o texto copiável fica em `brain_diagnostics` (banco v13) e sai por `GET /api/obrain/diagnostic?conv=&code=`.
- `service.py::_do_turn`: etapas opcionais (memória/base, anexos antigos, arquivos citados, registros automáticos pós-resposta) degradam com aviso; `acc["stage"]` informa a etapa em falhas essenciais. `claude_cli.stream_turn` também registra o erro.
- `cw/obrain/session_service.py` (`SessionRestartMixin`): `restart_brain_session`, `suggest_restart`, `previous_sessions`, `_pending_block`. `Store.restart_session` troca a sessão ativa de forma atômica (`status='restarted'`, id antigo preservado). Rota `POST /api/obrain/session/restart`. `session_info` ganhou `suggest_restart`, `previous`, `restarted`.
- Frontend: `SessionRestart.jsx` (`RestartSessionBox`, `RestartSuggestion`, `DiagnosticButton`), integrado em `ObrainChat.jsx` e `ObrainSession.jsx`.

## Atualização rc40 — integração
- **Mixins do Brain:** `BrainService(SessionStateMixin [session_service.py, P10.1.33], SessionRestartMixin [session_restart.py, P10.1.34], …)`. O arquivo da P10.1.34 foi renomeado na integração por colidir com o da P10.1.33 (mesmo nome, conteúdo diferente); nenhum método em comum.
- **Banco do Brain:** `SCHEMA_VERSION = 14`. v13 (P10.1.33): vínculo/retomada em `prompt_runs`, exclusão lógica em `prompts`. v14 (P10.1.34): `brain_diagnostics`. Migração transacional numa única passada, com backup automático pré-migração; o código anterior recusa v14 com `db_too_new`.
- **Porta (Windows):** `cw/porta.py` reserva `127.0.0.1:P` (exclusivo) e `0.0.0.0:P` antes de subir o servidor (uvicorn recebe os sockets); se o loopback já é de outro programa, a janela e as chamadas internas usam a porta local seguinte (`_LOCAL_PORT`) e a trava de instância guarda `port` (local) e `public`. Fora do Windows, comportamento anterior.
- **Catálogo de modelos (P10.1.30):** `cw/model_catalog.py` + tarefa de fundo `_model_catalog_loop` (nunca bloqueia), ao lado da `_obrain_startup_reconcile` (P10.1.33) no `lifespan`.

## Atualização P10.1.35 — Enviar ao Brain a partir da aba
- `cw/obrain/tab_send.py` (`TabSendMixin`, primeiro mixin de `BrainService`): `tab_send_preview`, `tab_send`, `received_*`. A origem vem do ambiente injetado `tab_messages(key)` (`claude_web._obrain_tab_messages`: só itens `assistant` do histórico durável JSONL + `busy`); o destino, de `Store.runs_for_tab` (`tab_key` **ou** `claude_session_id`) ou do cadastro de projetos do Brain (`_project_candidates`, filtrado por `authorize`).
- Com vínculo reaproveita `report_state`/`report_forward`/`report_edit`; `Store.attach_tab_report` (comparação-e-troca) é o único caminho novo de escrita em `prompt_runs`, e só conclui (`outcome=done`) com evidência de resposta final. `session_state.derive`: relatório parcial de aba (`tab_send_partial`) não conta como concluído.
- Sem vínculo: tabela `received_results` (**`SCHEMA_VERSION = 15`**, backup pré-migração; código anterior recusa v15 com `db_too_new`), estados próprios (`received → forwarding → forwarded → analyzed|analysis_*`), desfecho real da análise por `after_brain_run` e `reconcile_received` na subida. Evento SSE `received_update`.
- Frontend: `BrainSend.jsx` (janela, botão, chip de seleção; `brainSendStore.js` guarda o pedido aberto e as regras de texto), `ReceivedResults.jsx` (cartão no fim da conversa do Brain). Não altera navegação nem barra lateral.

## Barra lateral por modo (P10.1.36)
- **Modo da barra:** `state.uiMode` (`'home' | 'abas' | 'brain'`), calculado no reducer a partir da tela (`modeOfScreen`), exceto `settings`, que mantém o modo anterior (`utils/sidebarModes.js › nextUiMode`; leitura com fallback em `utils/startScreen.js › uiModeOf`). Não é persistido. `ModeSwitch` e `Sidebar` usam o mesmo valor.
- **`Sidebar.jsx`** monta cabeçalho comum + alternador, depois um corpo por modo e o rodapé comum: Início → `SidebarHome.jsx`; Abas → navegação de abas, busca, grupos, lista, Arquivos, Fechadas; Brain → `SidebarBrains full` (lista de Brains + bloco do Brain selecionado). A barra recolhida (rail) segue o modo (`RailHome`, botões de Brains, grupos/busca).
- **Pendências do Início:** `pendingItems` (puro) sobre `state.tabs`, `execStore` (`prompts/runs`), `wrapStore` (`session-wrap`, P10.1.32) e `msgWaitStore` (`mensagens.waiting`, novo). `useHomePending` lê cada Brain uma vez (cache dos stores) com atraso de 250 ms, só com a barra visível (no celular, só com a gaveta aberta); depois atualiza por evento. A tabela de destino dos itens da barra antiga vive em `SIDEBAR_INVENTORY`/`MODE_BLOCKS` e é conferida por teste.
- Sem rota, esquema de banco ou evento novos no backend.
