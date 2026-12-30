# Órbita — Estado atual (P0, 2026-12-07)

Legenda: [C] confirmado · [H] hipótese · [?] não verificado.

## 1. Repositório [C]
- Remoto: `https://github.com/mlutegar/orbita.git` · Branch: `master` · Versão: `0.2.0-rc15`
- Último commit: `a7b68ec` — "chore(rc15): index.html do build final" (2026-12-04 16:13 -0300). 144 commits no total.
- Working tree **limpo** no início do P0 (`git status --short` = 0 linhas). Sem push realizado.
- Histórico recente (mais novo → antigo): rc15 index.html · testes desatualizados/`~/.codex` volume · **P63** gateway Sonnet 5.5 + apelidos + bot haiku · **P64** PDF/.mjs · **P62** projetos em volume · **P61** abas fantasma/clonar Git · P60 Dockerfile com git/gh/ssh · P59 BG tasks · P57 grupos · P56 Administração em Configurações · P55 sem modo Normal/Linha de Produção · P54 login atrás de túnel · fix gateway 403.

## 2. Testes [C]
- `python -m pytest -q` (com `CLAUDE_WEB_DATA_DIR` temporário): **883 passed, 2 skipped, 5 failed** em 117 s. Não alterou o working tree.
- Falhas:
  | Teste | Causa |
  |---|---|
  | `test_p34::test_no_subprocess_call_without_no_window` | `scripts/p63_compare.py:34` usa `subprocess.run` sem `**NOWIN` (teste "lint" do repo) — [C] real |
  | `test_p35::test_duplicar_nunca_fecha_a_aba_original` | regex procura ausência de `closeTab`; o código atual (rc5, "duplicar pergunta o nome") tem `closeTab(...)` — teste desatualizado [C] |
  | `test_queue::test_add_remove_reorder_sync_between_devices` | passa isolado, falha na suíte completa → dependência de ordem/estado global [C/H] |
  | `test_sessions::test_set_claude_session_id_grava_novo` | idem (passa/falha conforme ordem; `provider_for_key` também) [C/H] |
  | `test_sessions::test_provider_for_key_e_independente_por_aba` | idem |
- Sem testes unitários de frontend além de `utils/tabOrder.test.mjs`; e2e em `frontend/e2e/pNN/check.py` (não executados no P0: exigem vite/servidor).
- Cobertura não medida. `conftest.py` ignora 4 scripts manuais.
- O commit b04cbcb afirma ter corrigido "testes desatualizados"; restam estes 5.

## 3. Autenticação Anthropic — diagnóstico preliminar (somente leitura)
**Arquivos:** `frontend/src/components/chat/ClaudeLoginPanel.jsx` (UI "Autenticação Anthropic"), `claude_web.py` L11144–11380 (rotas `/api/claude-login/{check,start,submit-code,status,cancel,set-key}`), `cw/claude_locator.py` (`find_claude`, `auth_status`), `claude_web.py` `claude_cli_effective/_cli_kwargs/get_claude_cmd` (~L244, L9861–9889), `lifespan` (~L12565, carrega chave persistida).

**Login [C]:** dois modos. (a) OAuth: `claude auth login --console` em subprocesso, URL extraída do stdout por regex, usuário cola o código → escrito no stdin; progresso por SSE. (b) API key: valida só o prefixo `sk-`, grava em `os.environ["ANTHROPIC_API_KEY"]` e em `<STATE_DIR>/.anthropic_api_key` (texto puro), recarregada no `lifespan`.

**Status "Logado" [C]:** `GET /api/claude-login/check` → `claude_cli_effective()` acha o CLI → `claude auth status --json` (`auth_status`, retries) → `loggedIn` true/false; `None` se não deu para saber (vira "Não foi possível verificar"). Badge Logado = `loggedIn === true`. Também há `setLoggedIn(true)` otimista na UI após sucesso do SSE ou do set-key.

**"Verificar status" [C]:** só chama `checkAuth()` (repete `/check`). Não testa uma chamada real ao modelo.

**"Trocar conta" [C]:** aparece se `loggedIn || status==='error'`, mas o handler apenas faz `setMode(null); setStatus('idle'); setErrMsg(null)` — **não executa logout, não limpa credenciais, não inicia novo login**. Com `loggedIn===true`, o seletor de modo continua oculto (`!loggedIn`). Ou seja, o botão é efetivamente um **no-op**. Não existe rota `/api/claude-login/logout`.

**Onde ficam as credenciais (sem valores) [C]:** OAuth → gerenciado pelo CLI em `~/.claude` (ou `$CLAUDE_CONFIG_DIR`; Docker: `/home/orbita/.claude`, volume `claude-home`) — o arquivo exato/keychain varia por SO [?]. API key → `<STATE_DIR>/.anthropic_api_key` + variável de ambiente do processo.

**UI = processo de IA? [parcialmente]**
- A sessão de chat usa `ClaudeSDKClient` com `cli_path=_cli_kwargs()`: se nada está configurado e o SDK traz CLI embutido (modo código), usa o **CLI embutido do SDK**; senão usa o CLI localizado. O check da UI usa **sempre `claude_cli_effective()`** (CLI localizado). Podem ser **binários diferentes** [C]; compartilham `~/.claude`, então divergem principalmente por versão/env [H].
- `ANTHROPIC_API_KEY` no ambiente do Órbita é herdada pelo processo filho do SDK [H: comportamento padrão do SDK/subprocess] e, no CLI, **tem precedência sobre o login OAuth** [H: conhecimento do CLI, não verificado aqui]. Logo, "Logado" pode significar "tem API key" (cobrança por API) enquanto o usuário acha que usa a assinatura, e o `method` só aparece em texto pequeno.
- Tempo de vida: o status é um retrato no momento do clique; sessões já abertas (processo `claude` vivo) **não** são reiniciadas ao trocar a chave/login [H].
- `/api/usage_plan` e Telegram (`claude -p`) usam `get_claude_cmd()` — mesma lógica do check.

**Inconsistências/riscos encontrados**
1. "Trocar conta" é no-op e não há logout [C].
2. `set-key`: `except Exception: logged_in = True` ("assume ok") e retorna `ok:true` mesmo se o CLI disser `loggedIn:false`; não valida a chave contra a API [C]. A UI então marca "Logado" otimisticamente.
3. `set-key` altera `os.environ` do processo **global e multiusuário**: qualquer usuário autenticado do Órbita troca a credencial usada por todos; sem checagem de admin [C/H: depende de `authed()`].
4. Chave em texto puro em disco (sem `chmod 600` explícito) [C].
5. Detecção de sucesso do OAuth por palavras-chave no stdout (`"authenticated"` casaria com "not authenticated"/"unauthenticated") [C código; efeito real [H]]. Redundante com `_poll_auth_until_done`.
6. `--console` autentica conta Console (cobrança API), não assinatura Claude.ai (Pro/Max) [H — verificar `claude auth login --help`]; o texto da UI diz "conta Anthropic".
7. SSE de status lê globais compartilhados (`_login_lines`, `_login_done`): login simultâneo por dois usuários colide [C].
8. Estado `loggedIn` só é checado ao abrir o painel; não há status global/alerta quando o token expira no meio de uma sessão [C].

## 4. Reais x mocks/placeholders
- **Reais:** tudo listado como "reais" em ORBITA_CONTEXT §4.
- **Simulado/placeholder:** não encontrei mocks de produção no caminho principal. `scripts/p46_eval.py`, `p63_compare.py` são scripts de avaliação manual com chamadas reais [H]. Preços Gemini e custos estimados quando o SDK não devolve `total_cost_usd` são **estimativas** em código (L~3294) [C].
- **Experimental/incompleto [H]:** Antigravity/Gemini (modelo `gemini-2.0-flash`, datado), pipeline, compactação, busca semântica.

## 5. Dívidas técnicas [C salvo indicação]
- `claude_web.py` com 12,9 mil linhas (cresceu de 9,4 mil desde out/2026); `claude_web.py` concentra rotas, IA, estado, login.
- Estado global mutável (`S`, `_login_*`, `_codex_*`) → testes dependentes de ordem.
- Frontend: `index.css` ~194 KB; reducer grande; `document.body.innerHTML` em `useAppLifecycle.js`; vários `eslint-disable` (do mapeamento anterior [?] reconferir).
- `static/index.html` e bundle versionados → ruído nos diffs.
- Pastas de runtime (`claude_web_history/`, `claude_web_attachments/`, `claude_web_history_archive/`) **não** estão no git [C: `git ls-files` vazio], mas existem localmente e podem conter conversas/anexos; manter fora do repo.
- Logs/arquivos grandes locais (`claude_web.log*` 18 MB, `.tmp`, `.bak`) na raiz — ignorados pelo git, mas poluem a pasta.
- Arquivo `docs/CONTEXTO_ORBITA.md` desatualizado; documentos soltos (`TESTE_MUDANCAS.md`, `CHANGELOG_AUTH.md`).
- Sem migrações versionadas de banco.
- `docker`: Node 20 no estágio de build vs Node 24 no runtime (inconsistência menor).

## 6. Segurança (achados do P0; nenhuma exploração tentada) [H salvo indicação]
- Rotas de alto poder (`/api/term/run`, `/proxy/*`, `open_vscode`, `file_content`, `download_path`, `claude-login/set-key`, `restart`, `shutdown`) dependem de `authed()`; **sem separação admin × usuário confirmada** — verificar no P2.
- Token `?t=` em URL (gateway e SSE de login): vaza em logs de proxy; existe mascaramento `t=` nos logs do app [C].
- Chaves de API em texto puro no data dir.
- Execução de comandos/arquivos por design (é o produto): o isolamento depende de TLS/Tailscale/Tunnel + autenticação.
- `reset-password` só localhost; atrás de proxy/túnel depende de `client_ip.py` (P54 tratou) [C].
- Não rodei scanners (pip-audit/npm audit) — **não executado**.

## 7. Documentação existente (preservada)
`docs/CONTEXTO_ORBITA.md` (out/2026; afirma "CI/CD: nenhum", "12 arquivos de teste", "9380 linhas" — hoje há workflows, ~50 testes e 12,9 mil linhas), `docs/ORBITA_GATEWAY.md`, `PUBLICAR_VERSAO.md`, `TESTE_MANUAL_INSTALADOR.md`, `CHANGELOG.md` (rc1→rc15, P61–P64 no fim), `CHANGELOG_AUTH.md`, `obsidian-*`.

---
## Atualização Órbita P1 (2026-12-07)
**Resultado:** implementado em desenvolvimento, **não commitado**, sem push/deploy. **Homologação definitiva pendente** (exige autenticação real do proprietário; só mocks + leituras só-leitura do CLI foram usados).

- **Testes [C]:** `pytest -q` → **978 passed, 3 skipped, 5 failed** (baseline 883/2/5). Os 5 são **os mesmos** do §2; os +95 passed são do P1 (`test_p1_anthropic_auth.py`); +1 skipped (modo 0600, só POSIX). Build do frontend (eslint+vite) OK. E2E de interface `frontend/e2e/brain-p1/check.py` OK (prints em `docs/brain/p1-prints/`). Detalhe: `P1_AUTH_TEST_MATRIX.md`.
- **§3 (diagnóstico preliminar) — hipóteses resolvidas [C]:** precedência medida (`ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN` **vencem** a assinatura; vazio = ausente; `CLAUDE_CONFIG_DIR` isola); SDK usa `_bundled/claude.exe` v2.1.165 enquanto o painel usava o do PATH v2.1.337; o login antigo usava `--console` (API) — **causa raiz principal**; `auth status` não valida chave.
- **Resolvido:** troca de conta real, rota de logout, seletor sempre acessível, mesma fonte de verdade UI×SDK×gateway×Telegram, `set-key` sem falhar em aberto, admin-only + Origin, login sem globais e sem URL/código em log, sucesso por exit 0 + `auth status`, chave sem texto puro (Windows).
- **Não resolvido / [?]:** troca para uma 2ª conta real; validação da chave contra a API real; "sessão expirada" real; armazenamento seguro no Linux/macOS além de 0600; isolamento de perfil por instância (CLAUDE_CONFIG_DIR) — ver backlog.
- **Git:** alterados `claude_web.py`, `cw/claude_locator.py` (aditivo), `cw/telegram_bot.py`, `ClaudeLoginPanel.jsx`, `static/index.html` (build), `test_claude_locator.py` (+2 linhas); novos `cw/anthropic_auth.py`, `test_p1_anthropic_auth.py`, `frontend/e2e/brain-p1/`, `docs/brain/P1_*.md`, `docs/brain/p1-prints/`. Os docs do P0 (`docs/brain/*`) seguem **não rastreados** (não commitados) e as seções P1 estão sob "Atualização Órbita P1".

---
## Atualização Órbita P1a (2026-12-08) — erro "limite de uso" no WhatsApp
- **Causa [C]:** a frase vem do **eng-iazan** (`motor-claude-code.ts`, `claude -p` no host com `CLAUDE_CODE_OAUTH_TOKEN`), **não** do Órbita. O gateway do Órbita registrou 0 requisições desde 07/12 22:09 UTC. O motor do eng-iazan falha (`codigo 1`) em todas as execuções desde 07/12 11:27 UTC (antes do deploy do P1); a última com sucesso foi 04/12. **Erro original: não registrado [?]** — exige 1 chamada de teste autorizada (`P1A_GATEWAY_AUTH.md` §6).
- **Órbita em produção [C]:** `799fbaa`, container `Up`, `claude.ai` (max) autenticado; login concluído pelo fluxo P1 às 22:35 UTC de 07/12 (primeira evidência real do P1). Porta 8765, `.env`, volumes e outros containers intactos.
- **Defeitos reais corrigidos em dev (não implantados):** gateway ignorava `returncode` (falha virava `ok:true`), erros sem categoria, timeout sem matar o processo, sem log por requisição, **CLI do gateway (2.1.270) ≠ CLI das sessões (2.1.337)**.
- **Testes [C]:** `pytest -q` → **1031 passed, 3 skipped, 5 failed** (baseline pós-P1: 978/3/5; +53 do P1a em `test_p1a_gateway_errors.py`). Os 5 falhos são os mesmos preexistentes.
- **Git:** não commitado. Alterados `claude_web.py`; novos `cw/gateway_errors.py`, `test_p1a_gateway_errors.py`, `docs/brain/P1A_GATEWAY_AUTH.md`.

## Órbita P1b (08/12/2026)
Gateway de agentes implementado em desenvolvimento, testado com cliente falso (39 testes; suíte 1070/3/5). Não implantado, não homologado com modelo/ERP reais. Bloqueio de decisão: conformidade de usar assinatura claude.ai para gateway compartilhado. Commits P1a (`f3e30a9`) e P1b ainda locais.

## Órbita P1c (09/12/2026) — prompts longos pelo Telegram

- Causa raiz confirmada (log de auditoria + transcript da aba): cada mensagem do Telegram era uma execução independente; a parte 1 rodava sozinha; as partes seguintes interrompiam o turno ("⏹ Interrompido") e cada fim de turno gerava um aviso "terminou" lendo a *última* fala da aba (a intermediária "Vou começar a imersão...").
- Corrigido em desenvolvimento (não publicado). Suíte: 1104 passed; as mesmas 5 falhas pré-existentes (test_p34, test_p35, test_queue, 2x test_sessions) ocorrem sem as mudanças.
- Pendente: homologação com sessão real descartável e teste real de 50 mil+ caracteres no motor (ver P1C_TELEGRAM_LONG_PROMPTS.md §Limites).

## Órbita P2 / P2.1 (09/12/2026) — Brain Connect (executado originalmente como P1d)
- Implementado e **commitado localmente** (sem push/deploy). O ChatGPT **não** pode ser embutido (CSP `frame-ancestors`); usados painel Brain + janela externa + transferência assistida (prompt vira rascunho; relatório é copiado).
- P2.1: validador conferido com a URL real do dono (aceita `/g/g-p-…/c/<uuid>`); revisão de segurança (rotas só para administrador, `report-sent` com mesma origem, arquivo 0600); UX (rascunho, colar em 1 clique, copiar última resposta e abrir Brain, pop-up/área de transferência).
- Testes finais: ver `P2_BRAIN_CONNECT.md` §10. Suíte completa: 5 falhas, todas pré-existentes (test_p34, test_p35, test_queue, 2× test_sessions).
- **Não verificado:** fluxo com a conversa real, app instalado, PWA, macOS/Linux, Android/iPhone reais, VPS.

## Órbita P2.2 — Deploy e homologação (2026-12-09)
- Produção em `6251b22` (P1c + P2 + P2.1). Serviço no ar, `/api/ping` OK, Claude Max logado, gateways e Agent Gateway inalterados.
- Rollback: imagem `orbita-claude-web:pre-brain-p2` + backups em `/root/orbita/backups`; código por `git revert` (sem `reset --hard`).
- Homologado: P1c (20/21, a restante por desenho) e Brain Connect no servidor (25/25). **Não homologado (pessoal):** conversa real do ChatGPT, Telegram real, app instalado/PWA, Android/iPhone reais.
- Compatibilidade: **real** = API/servidor na VPS; **emulado** = Chromium desktop e viewport móvel (Playwright, API simulada); **não verificado** = navegador desktop real do usuário, acesso remoto à VPS pelo navegador, PWA, app instalado, Android, iPhone, macOS/Linux.

## Órbita P3 — Tailscale Connect (desenvolvimento, não publicado)
- Configurações → **Tailscale Connect**: status/versão/IP/dispositivos, conectar (`tailscale up` sem flags, por clique), abrir app, ping/diagnóstico de dispositivo escolhido, guia integrado. Só no computador local; VPS/PWA/navegador remoto recebem guia. Detalhes: `P3_TAILSCALE_CONNECT.md`.
- Testes: `test_p3_tailscale.py` 35/35; suíte 1239 passed, 5 skipped, 6 failed (5 pré-existentes + 1 intermitente `test_appwindow`). Build do frontend OK. **Não validado** em Windows/macOS/Linux reais nem com capturas de tela.

## Órbita P1.1 — Runtime Claude e recuperação de sessão (desenvolvimento, não publicado)
- Causa do erro da Marina identificada e corrigida em código (CLI externo 2.1.251 < 2.1.280 exigido pelo Opus 5.5; app instalado não embute o CLI). Verificação pré-envio, erros classificados, estados reais de mensagem, recuperação de sessão, painel Motor Claude, diagnóstico sem dados sensíveis, checagem do pacote no CI.
- Testes: `test_p1_1_runtime.py` 45/45; e2e de interface 11/11; build do frontend OK; suíte completa: apenas falhas pré-existentes (test_p34/p63_compare, test_p35, test_queue, 2× test_sessions).
- **Não homologado:** Windows instalado novo, macOS Apple Silicon/Intel, VPS, computador da Marina. Release corretiva separada recomendada (ver o documento §11).

## Órbita P1c.1 — Roteamento inteligente de comandos pelo Telegram (desenvolvimento, não publicado)
- Implementado em `cw/telegram_router.py`; `test_p1c1_routing.py` 45/45; regressões P1c/Telegram verdes. Candidato a rc18 com Tailscale Connect. Falta homologar com Telegram real.

## Órbita P3.1 — Homologação (2026-12-10, desenvolvimento; rc18 preparada, não publicada)
- Suíte completa: **1378 passed, 5 skipped, 5 failed** (baseline 1356/5/5; as 5 falhas são as pré-existentes). `test_p3_tailscale.py` 50, `test_p1c1_routing.py` 50; build do frontend (eslint+vite) OK; e2e visual do Tailscale: 104 verificações, 40 capturas em `p3-prints/`.
- Segurança: loopback via proxy/túnel deixou de contar como local; porta do diagnóstico fixa; 1 ping/diagnóstico por vez. Telegram: texto congelado (`final`) não é mais enviado depois de nova parte.
- Máquina real (Windows 11, Tailscale 1.104.5): leitura confirmada; nada alterado. macOS/Linux não testados. Telegram real e celular real: pendentes de você. `VERSION` = `0.2.0-rc18`, `CHANGELOG` atualizado; **sem tag, push, release nem deploy**.

## Órbita P3.2 — Segurança final e publicação da rc18 (2026-12-10)
- Falha bloqueante corrigida antes de publicar: proxy/túnel local que limpa cabeçalhos passava como "local" (Tailscale **e** atualização do Claude Code). Agora `_strict_local` + `cw/local_proof.py` (prova do processo dono do socket; falha fechada). Detalhes em `P3_TAILSCALE_CONNECT.md` §14.
- Dados privados removidos de docs/mocks/capturas (repo público). Roteiros de homologação (Telegram, iPhone) e rollback documentados. Resultado dos workflows e da publicação: ver relatório final do P3.2.
- Homologação em dispositivo real (Telegram, iPhone) **pendente de execução do usuário**.
- **rc18 publicada (pré-lançamento, canal rc):** tag `v0.2.0-rc18` em `7d8bfb2`; run de release 48474033371 (Windows, macOS arm64, macOS Intel e job de publicação: success); CI de ensaio 48473137495 na branch `ci/rc18-dryrun` também success. Release com `Orbita-Setup-0.2.0-rc18.exe`, `Orbita-0.2.0-rc18-arm64.dmg`, `Orbita-0.2.0-rc18-intel.dmg`, `latest.json`, `latest.json.sig`, `install-mac.sh`, `install-windows.ps1`. `latest.json` verificado com a chave pública embutida no app; SHA256 e tamanhos dos 3 instaladores conferem com o manifesto; rc18 é mais nova que rc17 para o atualizador.
- **Pendente:** atualização do PC do usuário (aguarda autorização; a instância instalada não respondeu à consulta de sessões ativas), homologação real Telegram/iPhone. VPS não alterada.

## Órbita P3.3 — Atualização remota pelo celular (2026-12-10, desenvolvimento; rc19 preparada, **não publicada**)
- Configurações → Atualizações no celular/PWA identifica o computador (host, SO, versão do servidor, versão da interface, forma de acesso), busca, mostra changelog e permite **Atualizar agora** ou **quando as execuções terminarem**, com progresso real (sem % simulado) e reconexão automática; sucesso só com a versão confirmada pelo servidor. Reaproveita `cw/updater.py` (manifesto assinado, SHA256, plataforma/arquitetura/canal); camada nova em `cw/remote_update.py`. Documento: `P3_3_REMOTE_UPDATE.md`.
- Diagnóstico: o celular via só a versão porque 3 camadas exigiam “local” (rotas 403, `UpdatePanel` sem ações, atualizador sem suporte remoto). **A rc16 no celular**: o log do atualizador mostra que este PC era rc16 até 08:35 de hoje (rc16→rc18; a rc17 nunca foi instalada aqui) — estado antigo congelado na PWA **ou** outra instância (VPS). Não distinguível daqui; o painel novo passa a mostrar a instância e detectar interface ≠ servidor.
- Segurança: permissão **local única e revogável**, conta de administrador real, senha na hora ⇒ ticket de uso único, confirmação de computador/versão, CSRF, nonce, idempotência, auditoria; Tailscale/IP não autorizam; P3.2 intacto.
- Porta atômica `UpdateGate` em `run_send*` e `/api/ask*`: nenhuma execução nasce durante a instalação; estado desconhecido nunca instala.
- Testes: `test_p3_3_remote_update.py` 42/42; suíte completa **1424 passed, 5 skipped, 5 failed** (as 5 pré-existentes; baseline 1382/5/5); build do frontend OK; e2e visual `frontend/e2e/p3-3/check.py` 142 verificações OK; 52 capturas em `docs/brain/p3-3-prints/`.
- **Não verificado:** instalação real (Windows/macOS), Safari/iPhone/Android reais, Telegram real, VPS. `VERSION` = `0.2.0-rc19`, `CHANGELOG` atualizado; **sem commit, tag, push, deploy nem reinício do Órbita em uso**.

## Órbita P3.4 — Homologação e publicação da atualização remota (2026-12-10)
- Autorização individual por aparelho (sessão pareada), transporte protegido para senha/ticket, UpdateGate em todos os caminhos de execução, atualizador local coordenado com o remoto, estado persistido validado, sucesso = versão + backend saudável. Detalhes: `P3_3_REMOTE_UPDATE.md` (seções A–J).
- Testes: +47 (`test_p3_4_remote_update.py`); suíte 1471 passed / 5 skipped / 5 failed (mesmas 5 pré-existentes); e2e 0 falhas; 60 capturas.
- **Homologação real da instalação remota NÃO feita** (sem Inno Setup/VM descartável; Órbita em uso não tocado). Só mocks/testes automatizados. Versão publicada: rc19 (canal Teste).

## Órbita P1.2 — Execuções travadas e recuperação (2026-12-11)
- Base: rc19 publicada; este trabalho está **não commitado** e preparado como 0.2.0-rc20 (VERSION e CHANGELOG atualizados).
- Testes: 32 novos Python (processos reais) + 1 Node + E2E visual (desktop/390 px); suíte completa 1503 ok, 5 falhas pré-existentes idênticas ao HEAD (`test_p34` p63_compare, `test_p35`, `test_queue`, 2× `test_sessions`).
- Pendente: validação em macOS/Linux e homologação real com uma sessão Claude presa de verdade; publicação aguarda autorização.
- Sessão atual presa: procedimento em `P1_2_EXECUTION_RECOVERY.md` (seção de entrega) e abaixo no relatório final.

## Órbita P1.2.1 — Revisão de segurança, diagnóstico persistente e rc20 (2026-12-11)
- Revisão do encerramento forçado (posse comprovada, reúso de PID, serviços preservados, autorização/Telegram), diário persistente (`cw/exec_journal.py`), histórico de incidentes (Configurações > Diagnóstico), tarefas em segundo plano sem enganar, fila retida, provedores e plataformas. Detalhes e resultados: `P1_2_EXECUTION_RECOVERY.md` seção 5.
- Testes: ~35 novos (`test_p1_2_1.py`) com processos reais; suíte Python 1542 ok + 5 falhas pré-existentes idênticas; Node 36/36 (as 2 falhas de `bgTasks.test.mjs` eram testes desatualizados, corrigidos sem afrouxar); E2E 25 checagens (desktop e 390 px); lint e build ok.
- Validação por plataforma: workflow `p12-process-safety` (Windows, Linux, macOS arm64 e Intel). P3.4: homologação real da instalação remota **ainda pendente**. P4 não iniciado.

**Publicação da rc20 (P1.2.1):** v0.2.0-rc20 publicada (pré-lançamento, canal Teste): https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc20. Workflow `release` verde (Windows, macOS arm64 e macOS Intel + verificação do Claude Code no pacote + selftest dos .dmg). Arquivos: `Orbita-Setup-0.2.0-rc20.exe` (27.080.419 B), `Orbita-0.2.0-rc20-arm64.dmg` (30.279.089 B), `Orbita-0.2.0-rc20-intel.dmg` (31.409.949 B), `latest.json`, `latest.json.sig`, scripts de instalação. Conferidos depois de baixar: SHA256 e tamanho de cada instalador iguais ao manifesto; assinatura ed25519 do `latest.json` válida com a chave pública embutida; manifesto adulterado é recusado; versão maior que rc18/rc19. Dry-run em branch de CI feito antes (release + `p12-process-safety` verdes nas 4 plataformas). O workflow `runtime-compat` já falhava antes (pasta `static/assets` inexistente no runner) e foi corrigido.

## Órbita P1.3 — Estabilidade e desempenho (2026-12-13; rc21 preparada, **não publicada**)
- Causa: trabalho síncrono no event loop (hello do SSE relendo todo o histórico, `tailscale ip` e PowerShell no loop, flush/fsync de JSON, plano de encerramento listando todos os processos). Detalhe e medições: `P1_3_STABILITY_PERFORMANCE.md`.
- Soak 60 min (5→10→20 abas): 0 falhas em 10 424 requisições, ping p95 19,5 ms (rc20: 619 ms), sem crescimento de memória/threads/handles, 0 travamentos do loop. Reconexão do SSE com 20 abas longas: 2,1 s → 0,18 s.
- Não verificado: Tailscale real, celular, computador de casa, `/api/send` com modelo real, renderização do frontend em navegador. **O incidente de casa não é dado como resolvido** até uso real.
- Falhas preexistentes: as 5 históricas + `test_p45` (symlink) e `test_p44` (caminho longo) só neste Windows.

## Atualização P1.4 — Múltiplas janelas nativas (2026-12-16) [C]
- Repositório: branch `p1.4-multi-window` a partir de `master` = `0827806` (v0.2.0-rc21, última publicada, pré-lançamento de 13/12). VERSION preparada como `0.2.0-rc22` (**não publicada**).
- Entregue: `cw/winmgr.py` (registro de janelas, validação, restauração), `AppController` com `new_window/focus_window/close_window/report_window`, rotas `/api/app/windows*` (somente app local), estado visual por janela (`windowScope.js`), painel "Janelas", itens de menu, Ctrl/Cmd+N.
- Testes [C]: `test_p14.py` (49 testes, sem GUI) + `test_appwindow.py` (existentes, intactos) passam; E2E com **janelas WebView2 reais** (`scripts/p14_e2e.py`): 49/49; resultados de desempenho e do soak de 60 min em `P1_4_MULTI_WINDOW.md`.
- Limite conhecido [C]: no máximo 5 janelas (Chromium: 6 conexões HTTP/1.1 por host compartilhadas pelo perfil; cada janela mantém 1 SSE).
- **Não verificado [?]:** macOS (Apple Silicon e Intel), Linux (não há janela nativa no Linux nesta arquitetura), múltiplos monitores reais, DPI diferentes, instalador/atualizador real com várias janelas. Só simulação (geometria) e Windows 11 real.

## Atualização P10.1 — Órbita Brain (2026-12-17) [C]
- Branch `p10.1-orbita-brain` sobre `p1.4-multi-window` (P1.4 completo; `master` não o contém). VERSION **não alterada** (0.2.0-rc22); sem release.
- Entregue: `cw/obrain/*` + rotas `/api/obrain/*` (admin, mesma origem), UI (Configurações → Órbita Brain; tela Órbita Brain; atalho na barra lateral), modelo `adapt-brain-template/`, documentação em `docs/brain/`.
- Testes [C]: `test_p10_1_brain.py` 46/46 (Git real em repositórios descartáveis); E2E Playwright 38/38 (backend real + **motor MOCK**); eslint/vite OK. Suíte completa: 1663 passam; falham as 5 históricas + `test_pairing` (intermitente, passa isolado).
- **Não verificado [?]:** resposta real do Claude pelo Brain (flag `--tools ""` conferida só no `--help`), celular físico/Tailscale, soak longo, macOS/Linux, repositório GitHub real.
- Brain Connect (P2) inalterado.

## Atualização P10.1.1 — Brain persistente (2026-12-17) [C]
- Branch `p10.1.1-brain-persistent` sobre `p10.1-orbita-brain` (@`0b2941d`) ← `p1.4-multi-window` (@`866224c`). VERSION **não alterada** (0.2.0-rc22); sem merge, release ou deploy.
- Entregue: conversa lógica permanente (SQLite = verdade) + sessão do Claude Code retomável (`claude --print --resume`, um processo por turno), streaming/cancelar/reconexão, recuperação de sessão perdida (única tentativa, só quando o CLI falha por "sessão inexistente" sem processar nada), checkpoints (propostos → validados → publicáveis), diretrizes permanentes, várias janelas sincronizadas por SSE (+ polling), assistente da pasta da base, base compatível com Obsidian, backup criptografado, **Brain Connect removido** (config antiga preservada).
- Testes [C]: `test_p10_1_brain.py` 46, `test_p10_1_1_persistent.py` 24 (CLI falso, HTTP, SSE, segurança); E2E Playwright do P10.1 (todas as verificações passaram, com o novo fluxo assíncrono) e do P10.1.1 (28 verificações, 0 falhas); P1.4 com janelas reais 49/49; **soak 60 min com 8 agentes simulados** sem vazamento (RSS 231→217 MB, threads 27→26, 0 execuções presas, 0 mensagens duplicadas); suíte completa e build — ver `p10-1-1-evidencias/RESULTADOS.md`.
- **Homologação real (6 interações, assinatura local, dados sintéticos):** sessão nova + streaming, retomada lembrou o dado, recuperação de conhecimento, pedido de executar comando recusado, sessão indisponível recriada com contexto restaurado. Compactação real do provedor, troca de conta real e limite de uso real **não** foram exercitados (simulados).
- **Não verificado [?]:** macOS/Linux, Tailscale/Telegram reais, atualização real, repositório GitHub real, celular físico.
- `test_pairing` intermitente: reproduzido 1× em 40 sob carga de CPU; hipótese (CP não lido → RST no servidor falso do teste) **não comprovada**; helper do teste passou a consumir o corpo. Falhas históricas reduzidas a 2 (`test_p35` TabNameHost, `test_sessions::provider_for_key`); as outras foram poluição de estado entre testes (corrigida).

## Atualização P10.1.2 — Integração e candidato rc22 (2026-12-17) [C]
- Branch `p10.1.2-rc22-validation` (cadeia linear master → p1.4 → p10.1 → p10.1.1 → p10.1.2). `VERSION` = `0.2.0-rc22`; **sem merge/tag/release**.
- Testes [C]: suíte completa verde (ver `p10-1-2-evidencias/RESULTADOS.md`); P1.4 janelas reais 49/49; E2E Brain (P10.1 e P10.1.1) sem falhas; soak 61 min (46 mil requisições, RSS 228→213 MB, 0 presas, 0 duplicadas) e soak de confirmação de 10 min com 0 erros; dry-run de empacotamento (Windows, Mac arm64, Mac x86_64) ✔ sem criar Release.
- 26 HTTP 5xx do soak P10.1.1 = defeito real em checkpoint com sessão perdida (corrigido); no soak final os 2 erros restantes eram artefato do CLI falso (comando `[[...]]` vindo do histórico), corrigido e reconfirmado.
- **Não verificado [?]:** Claude real nesta fase, macOS/Linux reais, Tailscale/Telegram reais, assinatura/manifesto do updater (só no job de release), repositório corporativo real.

## Atualização P10.1.3 — Publicação da rc22 [C]
- Candidato = `p10.1.2-rc22-validation` + documentação; publicação conforme `P10_1_3_RC22_RELEASE_REGISTRO.md`. Homologação pessoal **pendente** (checklist em `P10_1_3_RC22_RELEASE.md`).

## Atualização P10.1.4 — Onboarding do Brain e sincronização (rc23) [C]
- Branch `p10.1.4-brain-onboarding`; `VERSION` = `0.2.0-rc23`; **não publicada** (aguarda autorização). Ver `P10_1_4_BRAIN_ONBOARDING.md` e `p10-1-4-evidencias/RESULTADOS.md`.
- **Não verificado [?]:** GitHub real/autenticação Git real, macOS real, proposta de conflito com o Claude real, repositório corporativo real, celular físico.

## Atualização P10.1.5 — rc23 [C]
- Revisão de segurança da sincronização (6 testes novos), aviso de pasta em serviço de sincronização (OneDrive etc.), publicação conforme `P10_1_5_RC23_RELEASE_REGISTRO.md`. Homologação pessoal **pendente** (guia em `P10_1_5_RC23_RELEASE.md`).

## Atualização P10.1.6 — Anexos do Brain (rc24 candidata) [C]
- Branch `p10.1.6-brain-attachments`; `VERSION` = `0.2.0-rc24`; **não publicada**. Ver `P10_1_6_BRAIN_ATTACHMENTS.md` e `p10-1-6-evidencias/RESULTADOS.md`.
- **Verificado [C]:** upload em fluxo/cancelável, validação por assinatura, extração local (Markdown/texto/código/DOCX/XLSX/PPTX), blocos nativos de imagem e PDF no Claude Code **real** (6 interações), reuso e recuperação de anexos, deduplicação por projeto, backup v2 com SHA-256, migração v4 com cópia prévia, segurança (traversal, symlink, zip-bomb, XXE, XSS, injeção, isolamento entre projetos), E2E (Playwright) e soak.
- **Não verificado [?]:** DOCX/XLSX/PPTX/BMP no Claude real, macOS/Linux reais (só CI), celular físico/Tailscale real, GitHub real com anexos compartilhados, HEIC (não interpretável).

## Atualização P10.1.7 — Brain unificado (rc24 candidata) [C]
- Branch `p10.1.7-brain-unified-ui`; `VERSION` = `0.2.0-rc24`; **não publicada**. Ver `P10_1_7_BRAIN_UNIFIED_UI.md` e `p10-1-7-evidencias/RESULTADOS.md`.
- **Verificado [C]:** seção BRAINS na barra única (Brain sem aba, busca, recolher persistente), cadastro persistente de projetos, instruções em 3 níveis (arquivos da base, edição externa, vale na próxima mensagem), cartão de prompt, execução por clique em aba **simulada** com nome = identificador, anti-duplicidade, relatório ao Brain, compartilhamento em pasta versionável, anexos do P10.1.6 intactos (E2E de 26 verificações), soak, CI.
- **Não verificado [?]:** execução de ponta a ponta com o Claude Code **real** a partir do Brain, macOS/Linux reais (só CI), celular físico/Tailscale real, GitHub real com documento compartilhado.


## P10.1.8 — rc24 (status)
rc24 = P10.1.6 + P10.1.7 + P10.1.8, publicada como pré-lançamento no canal Teste (ver `P10_1_8_RC24_RELEASE.md` para commit/tag/workflow/artefatos). Testes: 1714 passed/3 skipped (1 intermitente sob carga, reproduzível na master), E2E todos verdes, soak 60+30 min. Pendente: homologação pessoal do usuário e observação do travamento isolado de 8,5 s.


## P10.1.9 — ZIP no Brain (status)
Implementado na branch `p10.1.9-brain-zip-attachments`; candidata **rc25** (a rc24 já está publicada no canal Teste; tags existentes intactas). Pacotes `.zip` (≤25 MB compactados, ≤1 000 entradas, ≤200 MB descompactados, razão ≤100) são validados e extraídos com segurança; texto, Office, PDF e imagens do pacote ficam disponíveis ao Brain dentro do orçamento de contexto; executáveis, aninhados, criptografados e caminhos inseguros são bloqueados por arquivo, sem derrubar o pacote. Persistência/backup pela infraestrutura do P10.1.6. Pendente: homologação com o Claude real (não autorizada nesta etapa), celular físico/Tailscale/macOS reais, publicação da rc25.


## P10.1.10 — Experiência do Brain (status)
Implementado na branch `p10.1.10-brain-experience`; candidata **rc26** (rc24 publicada; rc25 = P10.1.9, candidata). Memória automática (`origin='auto'`, dedup, sensíveis só com confirmação, hipótese ≠ fato), prompts registrados sozinhos com versões, instruções em 4 níveis (pessoal em SQLite local, incluído no backup criptografado), conversa redesenhada (sem `pre-wrap` no Markdown, sem cartões, chips de anexo, bloco de prompt discreto). Banco **v7**. Pendências: homologação real (Claude, celular, macOS, Tailscale); P10.1.11–P10.1.14 no backlog.


## Atualização P10.1.11 — Acesso do Brain a arquivos e entre projetos (2026-12-18) [C]
- rc26 publicada (P10.1.9 ZIP + P10.1.10 experiência) e rc27 com o P10.1.11. O Brain lê, sob demanda e só para leitura, as pastas autorizadas do projeto, a base de conhecimento e pastas extras; consulta a base de **outro** projeto somente com autorização por projeto. Motor sem ferramentas preservado. Banco do Brain permanece v7 (sem migração nova; config.json ganha a chave `access`). Documento: `P10_1_11_BRAIN_FILE_ACCESS.md`.

## Atualização P10.1.11.1 — Brain no menu principal e composer fixo (2026-12-19) [C]
- rc28 (somente frontend): item **Brain** no menu principal, composer arredondado e fixo, histórico rolável isolado, ajustes de safe area/teclado/rolagem no celular. Validado em Chromium emulado (320/390/430/768/1280, claro/escuro, duas janelas) e suíte completa; **dispositivo iOS físico e Tailscale ainda sem homologação**. Ver `P10_1_11_1_BRAIN_COMPOSER_MOBILE.md`.

## Atualização P10.1.12 — Execução integrada e retorno de relatórios (2026-12-19) [C]
- rc29: painel de execução na conversa do Brain, desfecho real e relatório final persistidos (banco Brain v8), retorno Manual / Automático com revisão, fila durável, faixa Voltar ao Brain. Testes e soak: ver `P10_1_12_BRAIN_EXECUTION_LOOP.md` e `p10-1-12-evidencias/`. **Sem homologação com motor real, iPhone/macOS ou Tailscale.**

## Atualização P10.1.12.1 — Recuperação e desempenho (2026-12-20) [C]
- rc30: estados de análise separados da execução técnica (falha / cancelada / incerta), tabela `report_attempts` (banco v9), reanálise idempotente sem reexecutar o prompt, reconciliação no reinício; desempenho do SQLite (fila FIFO de escritas, listas leves, anteparo de leituras, índices v10); cancelamento explícito de upload; homologação real controlada (3 interações reais, 16/16). Doc: `P10_1_12_1_BRAIN_RECOVERY.md`. iPhone/Safari, macOS e Tailscale não homologados.


## rc31 — P10.1.12.2 + P10.1.13/13.1
Desempenho/paginação do Brain e ditado por voz (Brain + abas) com Whisper local; no app instalado exige Python com Whisper configurado. Homologação física pendente. P10.1.13.2 (instalador do Whisper) futuro. Ver `P10_1_12_2_13_INTEGRACAO_rc31.md`.

## P10.1.27.3 (v2) — Captura e acompanhamento de mensagens (2026-12-25)
- Branch `feat/p10.1.27.3-mensagens-v2` sobre a master `8038101` (rc38). Candidata **0.2.0-rc39**, não publicada. A funcionalidade **não** está na rc38 instalada (a branch antiga nunca foi integrada).
- Entregue: estados enviada/aguardando/respondida/encerrada/cancelada com histórico, papel do destinatário, versões do texto, exclusão confirmada, “Analisar com o Brain”, resumo de pendências no contexto, `MENSAGENS.md` no backup criptografado. Ver `P10_1_27_3_MENSAGENS.md`.
- Validação: 22 testes de mensagens, suíte completa sem falhas (2051 aprovados, 5 skips), E2E desktop/mobile, build. Não homologado com Claude real nem no app instalado.

## Atualização P10.1.25 (parte A) — Tela inicial e modos (2026-12-25) [C]
- Branch `feat/p10.1.25-home-modos` (não integrada). Tela inicial **Home** (padrão) com Abas/Brain, alternador de modo em todas as telas, preferência "Ao abrir o Órbita" e links diretos que pulam a Home. Só frontend; sem migração. Última release publicada continua a **v0.2.0-rc38**. Candidata prevista: **rc40** (rc39 já reservada pela branch da P10.1.27.3).
- [C] testes Node 65/65, E2E de navegador com API simulada 64/64, lint+build OK. [?] não validado em iPhone/PWA reais nem com servidor real. Ver `P10_1_25_HOME_MODOS.md`.

## Estado após a rc39 (2026-12-26)
- Última release publicada: **v0.2.0-rc39** (Teste), commit `e55992c`. Inclui P10.1.27.3 (mensagens v2) e P10.1.25-A (Home e modos). Estável: nenhuma publicação.
- Suíte integrada: 2057 aprovados, 0 falhas, 5 skips; Node 65/65; E2E das duas entregas e da execução integrada verdes; concorrência do `MENSAGENS.md` sem perda (6 testes novos). Ver `RC39_INTEGRACAO.md`.
- Backups criados na rc39 não abrem em versões anteriores. P10.1.30 foi integrada na rc40.

## P10.1.30 — Catálogo dinâmico de modelos (2026-12-25)
- Branch `feat/p10.1.30-modelos-dinamicos` sobre a master `8038101` (rc38); **não integrada**. Candidata **0.2.0-rc41**, não publicada (rc39/rc40 reservadas às branches P10.1.27.3/P10.1.25). A rc38 instalada continua sem o 5.6 no seletor.
- Claude Code instalado: 2.1.358; o `initialize` lista `claude-opus-5-6`, `claude-sonnet-5-6`, `claude-fable-5-2`. Mínimo do 5.6: 2.1.354 (doc oficial). Acesso da conta ao 5.6: **não verificado** (exige inferência).
- Ver `P10_1_30_MODELOS_DINAMICOS.md`.

## P10.1.32 — Sugestão de encerramento de sessões concluídas (2026-12-25)
- Branch `feat/p10.1.32-encerrar-sessoes` (worktree `orbita-wt-p10132`) sobre a master `8038101` (rc38). **Não integrada, sem tag/release.** A rc39 (`integration/rc39`) e a P10.1.30 (`feat/p10.1.30-modelos-dinamicos`) **não** estão na master.
- Implementado e validado com executor simulado e Chromium real (API simulada): critérios/bloqueios, git, "Manter aberta", lote, preferência, fechar/reabrir com resume, "Sessão encerrada · Reabrir". Sem homologação com Claude real, iPhone ou macOS. Detalhes: `P10_1_32_ENCERRAR_SESSOES.md`.

## Atualização Órbita P10.1.33 (estado real e recuperação de sessões)
Implementado e validado com executor/motor simulados (sem Claude real): fonte única de estado, vínculo persistente, reconciliação, Retomar sessão, Recuperar relatório, consulta `exec` do Brain, exclusão segura, migração 13. Ver `P10_1_33_ESTADO_SESSOES.md`. Não integrado (aguarda integrador com P10.1.30, P10.1.32 e porta/loopback).
## P10.1.34 — Erro interno no Brain e reinício de sessão sem perda (2026-12-25) [C]
- Branch `fix/p10.1.34-brain-erro-sessao` sobre a master `e55992c` (rc39). Candidata **0.2.0-rc40**, não publicada. Sem merge/tag/release/deploy.
- [C] defeito comprovado: o erro interno do Brain era engolido sem registro no log e a mensagem só trazia o nome do tipo. Reproduzido na master com dados sintéticos. [?] a linha exata do `ValueError` da ocorrência real **não** foi provada (o log não tem traceback).
- Entregue: diagnóstico redigido com código `BRN-…` + "Copiar diagnóstico"; contexto opcional que degrada sem derrubar a análise; **Reiniciar sessão do Brain** (atômico, idempotente, isolado por conversa, sem apagar nada, com contexto reconstruído e relatórios pendentes) e sugestão automática após falhas repetidas. Banco v13.
- Detalhes, testes, limitações e rollback: `P10_1_34_BRAIN_ERRO_SESSAO.md`.

## Estado após a rc40 (2026-12-26)
- **Versão publicada no canal Teste: 0.2.0-rc40** (tag `v0.2.0-rc40` no commit da master `4729d0b`, merges `d6673d1`, `45c66ba`, `98662cf` e `6476053`; dry-run `51944177577`; run da tag `51952242427`; https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc40.). Contém P10.1.30, P10.1.32, P10.1.33, P10.1.34 e a porta/loopback do Windows. Os trechos acima que dizem "branch / não integrada / candidata rc41" descrevem o estado de cada entrega **antes** da integração.
- Banco do Brain na **versão 14** (13 = P10.1.33, 14 = P10.1.34); versões anteriores não abrem o banco novo (cópia automática em `orbita_brain/backups/pre-migracao/`).
- `session_service.py` (P10.1.33, vínculo/estado das execuções) e `session_restart.py` (P10.1.34, sessão da conversa do Brain) coexistem; são independentes (teste `test_rc40_sessoes_independentes.py`).
- Pendentes: P10.1.32.1, P10.1.35, P10.1.36, P10.1.25-B, P10.1.20.2. Detalhes: `RC40_INTEGRACAO.md`.

## P10.1.35 — Enviar ao Brain a partir da aba técnica [C]
- Branch `feat/p10.1.35-enviar-ao-brain` sobre a master `51228b5` (rc40). **Não integrada; sem merge/tag/release/deploy.** Candidata para a próxima rc (número não fixado aqui).
- Diagnóstico: não havia envio na aba (só na tela do Brain, e só com relatório capturado); o texto colado à mão não vinculava a execução. Agora: ação na aba (cabeçalho/menu ⋯, cada resposta, trecho selecionado) com prévia editável, destino por IDs persistentes, redação de segredos, vínculo à execução pelo fluxo de relatório existente («Concluído com relatório» só com resposta final; parcial não conclui) e «Resultado recebido» sem vínculo (análise só por confirmação). Migração do banco do Brain para a **versão 15**.
- Validado com agente/Brain simulados (suíte, E2E desktop/mobile claro/escuro, aceite em instância isolada). Pendente: Claude real, app instalado, iPhone/PWA. Ver `P10_1_35_ENVIAR_AO_BRAIN.md`.

## P10.1.36 — Barra lateral por modo (branch, não integrada) [C]
- Barra própria para Início, Abas e Brain; cabeçalho e rodapé comuns; pendências gerais no Início (inclui o lote «N sessões concluídas podem ser fechadas» do P10.1.32). Só front; nenhuma alteração de backend, autenticação, execução ou relatórios.
- Branch `feat/p10.1.36-sidebar-por-modo` a partir da rc40 (`51228b5`). Sem merge, tag ou release. Detalhes: `P10_1_36_SIDEBAR_POR_MODO.md`.

## rc41 — P10.1.37 + P10.1.35 + P10.1.36 integradas [C]
- Branch `integ/rc41` (sobre a master `51228b5`, rc40): merges `766b978`, `cb20be1`, `0b8ac7e`; `SCHEMA_VERSION = 15`. Suíte 2209+34 passed, Node 81/81, E2E de cada entrega, cenário cruzado e migração v12/v14→v15 verdes. Detalhes, rollback e publicação: `RC41_INTEGRACAO.md`. Homologação do usuário pendente.

## rc42 — P10.1.38 (ordenação da lista de Brains) [C]
- Branch `integ/rc42` (sobre a master `777d52f`, docs pós-rc41): merge `34f3347` da `feat/p10.1.38-ordem-brains` (`d40cf6c`). Seletor «Ordenar» (Ativos primeiro / Recentes / A–Z) na barra do modo Brain; `last_used` em `/obrain/config` (de `conversations.updated_at`); rodapé «Configurações». Sem migração: `SCHEMA_VERSION` segue 15. Suíte 2245 passed (incl. 2 novos de `last_used`, 34 do onboarding), Node 83/83, E2E p10-1-38/36/37/35 verdes. Publicada no canal Teste como **0.2.0-rc42** (ver `RC42_INTEGRACAO.md`). Homologação do usuário pendente.

## rc44 — P10.1.43 + P10.1.44 + P10.1.46 [C]
- Branch `integ/rc44` (sobre a master `22155a3`, rc43): filtro de segredos nas rotas antigas, design das respostas do Brain e continuações na faixa «Pendentes». Sem migração: `SCHEMA_VERSION` segue 16. Testes direcionados e E2E verdes (suíte completa não rodada). Publicada no canal Teste como **0.2.0-rc44**, pacote varrido sem achados (ver `RC44_INTEGRACAO.md`). Homologação do usuário pendente.
