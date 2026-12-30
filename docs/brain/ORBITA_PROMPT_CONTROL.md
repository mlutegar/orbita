# Órbita — Controle de prompts (Órbita Brain)

Registro sequencial de prompts. Campos: Identificador · Objetivo · Data · Status · Arquivos · Decisões · Testes · Evidências · Commit · Pendências · Próximo passo.
Convenção: o P0 passa a registrar prompts a partir daqui. **Prompts anteriores (P08–P64)** não tinham controle central; a tabela "Histórico anterior" foi reconstruída do `git log` e do `CHANGELOG.md` (fonte: commits; datas = data do commit). Nada aqui foi inventado: quando o commit não existe, o campo diz "—".

## Registro Órbita Brain

### P0 — Contextualização completa
- **Objetivo:** levantar produto, arquitetura, IA, autenticação Anthropic, estado do repo; criar `docs/brain/*`. Sem alterar comportamento.
- **Data:** 2026-12-07
- **Status:** Concluído (documentação). Código da aplicação **não alterado**.
- **Arquivos alterados:** novos — `docs/brain/ORBITA_CONTEXT.md`, `ORBITA_ARCHITECTURE.md`, `ORBITA_STATUS.md`, `ORBITA_BACKLOG.md`, `ORBITA_PROMPT_CONTROL.md`. Nenhum arquivo preexistente foi modificado (`docs/CONTEXTO_ORBITA.md` preservado).
- **Decisões técnicas:** docs em pasta nova `docs/brain/` sem sobrescrever os existentes; fatos marcados [C]/[H]/[?]; nenhum segredo lido ou registrado (só nomes de variáveis/arquivos); testes rodados com `CLAUDE_WEB_DATA_DIR` temporário.
- **Testes:** `pytest -q` → 883 passed, 2 skipped, **5 failed** (ver ORBITA_STATUS §2). E2E, `npm audit`, `pip-audit`, build do frontend: **não executados**.
- **Evidências:** `git status` limpo antes; `git log -15`; leitura de `claude_web.py` L11144–11380, `cw/claude_locator.py::auth_status`, `ClaudeLoginPanel.jsx`; saída do pytest.
- **Commit:** — (não commitado; aguardando autorização). Sem push.
- **Pendências:** corrigir 5 testes; confirmar hipóteses [H] da autenticação (precedência API key × OAuth, `--console`, binário SDK × CLI).
- **Próximo passo:** **P1 — correção da autenticação Anthropic** (ver ORBITA_BACKLOG, seção Autenticação).

### Órbita P1 — Correção definitiva da autenticação Anthropic
(identificador `Órbita P1`; não confundir com a numeração P08–P64 do repositório)
- **Objetivo:** configurar/trocar a conta Anthropic pela interface (assinatura ou API key), sem fallback faturado calado, com fonte única de verdade, autorização server-side e testes.
- **Data:** 2026-12-07
- **Status:** **Implementado em desenvolvimento; homologação com conta real PENDENTE** (proprietário). Não commitado, sem push/deploy.
- **Arquivos:** novos `cw/anthropic_auth.py`, `test_p1_anthropic_auth.py`, `frontend/e2e/brain-p1/check.py`, `docs/brain/P1_ANTHROPIC_AUTH.md`, `docs/brain/P1_AUTH_TEST_MATRIX.md`, `docs/brain/p1-prints/*`; alterados `claude_web.py`, `cw/claude_locator.py` (aditivo), `cw/telegram_bot.py`, `frontend/src/components/chat/ClaudeLoginPanel.jsx`, `static/index.html`, `test_claude_locator.py` (+2 linhas intencionais), e as seções "Atualização Órbita P1" dos 5 docs `docs/brain/ORBITA_*`.
- **Decisões:** `--claudeai` no lugar de `--console`; overrides de env em vez de mutar `os.environ`; DPAPI (Windows) / 0600; admin = `is_admin` (token único = admin sintético, como já era); reautenticar sem logout prévio; isolamento de perfil adiado; sem dependências novas; sem refatoração geral de `claude_web.py`.
- **Testes:** 978 passed / 3 skipped / 5 failed (mesmos 5 do P0) vs. baseline 883/2/5; build OK; e2e de UI OK.
- **Evidências:** `docs/brain/p1-prints/` (14 prints), medições do CLI (precedência), `P1_AUTH_TEST_MATRIX.md`.
- **Commit:** — (aguardando autorização explícita).
- **Pendências:** homologação real (§12 do P1_ANTHROPIC_AUTH); itens "Novos" do backlog.
- **Próximo passo:** P2 — homologar + isolamento opcional de perfil + Codex login + auditoria de rotas globais.

### Órbita P1a — Erro "limite de uso" na integração do WhatsApp
- **Objetivo:** descobrir por que a "API" falhava com a interface web funcionando; corrigir o gateway.
- **Data:** 2026-12-08
- **Status:** **Diagnóstico concluído; correção em dev; deploy aguardando autorização; erro original [?] aguardando chamada de teste autorizada.**
- **Achado principal:** a mensagem é do eng-iazan (motor `claude -p` próprio), não do Órbita; o gateway do Órbita não foi chamado.
- **Arquivos:** `claude_web.py`; novos `cw/gateway_errors.py`, `test_p1a_gateway_errors.py`, `docs/brain/P1A_GATEWAY_AUTH.md`; seções P1a nos docs ORBITA_*.
- **Decisões:** só leituras em produção; nenhum push/deploy/restart; eng-iazan não alterado; sem retry; categorias estáveis com mensagem fixa; CLI do gateway = CLI das sessões.
- **Testes:** 1031 passed / 3 skipped / 5 failed (mesmos 5 preexistentes) vs. 978/3/5.
- **Commit:** — (aguardando autorização).
- **Próximo passo:** autorizar (1) chamada de teste do motor e (2) commit+deploy do P1a.

## Histórico anterior (reconstruído do git)
| Id | Objetivo (resumo) | Data | Commit | Status |
|---|---|---|---|---|
| P08/P12/P15 | Abas fechadas; deploy não-root/hardening/CLI admin; deploy via git/segredos | 2026-11-26 | 1d2dd9c, 0841e19, f43a8e0, 4893230 | Concluído |
| P32 | Nome ao duplicar aba, modal no celular, modelo padrão | 2026-12-01 | a3e4a95 | Concluído |
| P33 | Modelo indisponível com troca/reenvio; tarefas em 2º plano visíveis | 2026-12-01 | f3ad2b7 | Concluído |
| P34 | Sem console, abas sob demanda, renomear projeto, ícone | 2026-12-01 | 168029c | Concluído |
| P35 | Header estreito, voltar na Visão Geral, drawer, criar pasta | 2026-12-01 | 7fce79d | Concluído (teste `test_p35` hoje vermelho) |
| P36/P37 | Instalação Mac sem assinatura; scripts de instalação, rc7 | 2026-12-01 | faa771d, 2f7aa6d, f992fa1 | Concluído |
| P38 | Sair no Mac, instância única, tela Modelo, PWA, modo claro (rc8) | 2026-12-01 | c3ed90b | Concluído |
| P39 | Tarefas em 2º plano na sidebar, aviso ao terminar (rc9) | 2026-12-01 | 41d1712 | Concluído |
| P40 | Painel 2º plano compacto, Configurações em seções, Usuários (rc9/10) | 2026-12-01 | 683a4ea | Concluído |
| P41 | Ícones lucide no lugar de emojis (rc10) | 2026-12-02 | 3adba39 | Concluído |
| P42 | Agente do Telegram por texto/áudio (rc10) | 2026-12-01 | 293abe5 | Concluído |
| P43 | Atualizador cruza releases e tags (rc11) | 2026-12-02 | 19a24aa | Concluído |
| P44 | Emojis→Icon, Quick Prompts, editar mensagem, agrupar abas (rc11) | 2026-12-02 | a0ce9ce | Concluído |
| P45 | Aba Arquivos por projeto, visualizadores (rc12) | 2026-12-02 | 6ae3131 | Concluído |
| P46 | Bot do Telegram inteligente com gateway (rc13) | 2026-12-02 | 108d660 | Concluído |
| P47 | Memória persistente do bot (rc13) | 2026-12-02 | 28b5a31 | Concluído |
| P48 | Atualizar pelo botão; versão única (rc14) | 2026-12-03 | 1f382b3 | Concluído |
| P49 | Redesign do login (rc14) | 2026-12-03 | efc69ed | Concluído |
| P54 | Login atrás do túnel (cookie Secure, IP real, 401) | 2026-12-03 | 1f9ddae | Concluído |
| P55 | Sem Modo Normal/Linha de Produção | 2026-12-03 | 76efeba | Concluído |
| P56 | Administração dentro de Configurações | 2026-12-03 | e770d2b | Concluído |
| P57 | Grupos de abas não voltam sozinhos | 2026-12-03 | 813810f | Concluído |
| P59 | Operações/tarefas em 2º plano recolhidas; regra CLAUDE.md (sem worktree+junção) | 2026-12-03 | 22b2bb3, 09fe955 | Concluído |
| P60 | Git/gh/ssh na imagem do kvm8; Node 24 | 2026-12-03 | a2972b7, 2f3b19e | Concluído |
| P61 | Abas fantasma; barra legível; clonar Git | 2026-12-03 | e5f190f | Concluído |
| P62 | Projetos em volume; aba com pasta sumida | 2026-12-03 | 92bc886 | Concluído |
| P63 | Gateway no Sonnet 5.5, apelidos, bot haiku+fallback | 2026-12-04 | c03059f, b04cbcb | Concluído (deploy kvm8 junto com fechamento rc15 — execução [?]) |
| P64 | PDF no app instalado (.mjs) | 2026-12-04 | aa93a54 | Concluído |

Lacunas: P50–P53 e P58 não aparecem como prefixo de commit (podem ter sido absorvidos por outros commits ou não commitados) [?]. P01–P07, P09–P11, P13–P14, P16–P31 pertencem a fases anteriores; só P08/P12/P15 e P32+ têm menção explícita no `git log` consultado.

## Órbita P1a.1 — Restabelecimento do agente IAZAN e homologação (08/12/2026)
- **Causa raiz confirmada:** limite semanal real da assinatura (429; renova 09/12 13:00 BRT). A origem da mensagem é o eng-iazan, não a API do Órbita.
- **Agente voltou?** Não — incidente aberto. Correção do eng-iazan em branch local separada (ver PROMPTS.md do eng-iazan).
- **Órbita P1a:** commit preparado localmente; deploy NÃO realizado (exige autorização específica). Plano: tag `orbita-claude-web:pre-brain-p1a`, `.\deploy-orbita.ps1 -UseCache`, verificar ping/auth/claude-home; rollback via `git revert` + imagem pre-brain-p1a.
- **Homologação:** web/gateway com mensagens sintéticas; motor e WhatsApp real só após o reset.

## Órbita P1b — Órbita Agent Gateway (08/12/2026)
- **Pedido:** API de agentes com ferramentas MCP para o IAZAN Assistente (reutilizável).
- **Entrega:** `cw/agent_gateway.py`, rotas `/api/v1/agents/*`, `scripts/agent_integration.py`, 39 testes, `docs/ORBITA_AGENT_API.md`, `docs/brain/P1B_AGENT_GATEWAY.md`. Arquitetura: tool use executado pelo consumidor + MCP in-process (sem URL de MCP, sem SSRF).
- **Suíte:** 1070 passed / 3 skipped / 5 failed (mesmas 5 pré-existentes).
- **Pendências:** decisão de conformidade da autenticação (assinatura vs API key); homologação real; deploy (não autorizado).

## Órbita P1b.1 — Autorização e homologação (08/12/2026)
- **Decisão registrada:** o Órbita e o IAZAN Assistente são de **uso pessoal**. Decide-se usar o **Claude Code já autenticado na VPS (assinatura Claude Max, `claude.ai`)** pelo mecanismo oficial. **Sem API Key faturada, sem fallback automático**, sem troca de conta. Ressalva: uso restrito ao titular; proibido oferecer a terceiros.
- **Autorizado e feito:** commit; push; deploy `799fbaa -> 71e30b3` (P1a + P1b) com `deploy-orbita.ps1 -UseCache`; chamadas reais mínimas (haiku) com MCP sintético; integração `iazan-assistente` criada (catálogo vazio, aguarda o ERP).
- **Evidências:** `docs/brain/P1B_AGENT_GATEWAY.md` §8.

## Órbita P1c — Órbita Telegram Long Prompts (09/12/2026)

- **Incidente:** prompt P0 do CharloteRio (3937 + 4000 + 1285 caracteres) enviado ao bot virou 3 `send_prompt` separados; a parte 1 executou sozinha, as partes 2 e 3 interromperam o trabalho e geraram avisos "terminou" duplicados com a mesma fala inicial.
- **Entrega:** modo prompt longo (`/longo`, botões Prompt longo / Executar / Visualizar / Limpar / Cancelar), segura mensagens grandes (>= 3500) como possível texto dividido, aceita `.md`/`.txt` como prompt, uma execução por prompt, aviso terminal único por execução, respostas longas completas (.md/.txt).
- **Documento:** `docs/brain/P1C_TELEGRAM_LONG_PROMPTS.md`. Código: `cw/telegram_longprompt.py`, integração em `cw/telegram_bot.py`, backend em `claude_web.py`. Testes: `test_p1c_longprompt.py` (34).
- **Sem push/deploy** até autorização. Autenticação Anthropic e Agent Gateway não foram alterados.

## Órbita P2 — Órbita Brain Connect (09/12/2026)

> **Numeração:** executado originalmente sob o identificador **P1d**; o Brain o oficializou como **P2** (P2.1 = revisão/estabilização). Código, testes e documento usam P2; o histórico (conversa/relatório inicial) cita P1d. **P3 está reservado para o Tailscale Connect** (não iniciado).

- **Objetivo:** associar cada projeto a uma conversa existente do ChatGPT (o Brain) e transferir prompts (Brain → sessão) e relatórios (sessão → Brain) com confirmação explícita.
- **Investigação:** o ChatGPT responde `frame-ancestors 'self' chrome-extension://…` → **não pode ser embutido**; sem API oficial para conversas existentes; sem proxy/cookies/tokens. Arquitetura: Opção C (janela externa `noopener` + transferência assistida) com painel Brain à direita.
- **Entrega (P2):** `cw/brain_connect.py`, 8 rotas `/api/brain-connect/*`, `frontend/src/components/brain/*`, seção "Brain Connect" por projeto, importação (colar/.md → confirmar, idempotente), relatório (5 modos, copiar + abrir), sugestão de nome `Projeto — Pn`, vínculos projeto↔Brain↔sessão↔prompt↔relatório (só metadados).
- **P2.1 (estabilização):** validação da URL real (projeto do ChatGPT), restrição das rotas ao administrador, `report-sent` com mesma origem, chmod 0600, prompt importado como **rascunho** na sessão (execução só com confirmação), colar em 1 clique, atalho "copiar última resposta e abrir Brain", tratamento de pop-up bloqueado e de área de transferência negada, CRLF→LF no colar.
- **Documento:** `docs/brain/P2_BRAIN_CONNECT.md`. Testes: `test_p2_brain_connect.py` + `frontend/e2e/brain-p2/check.py`. Capturas: `docs/brain/p2-prints/`.
- **Não alterados:** Claude Code/Codex/Gemini, Telegram e prompts longos (P1c), gateways, autenticação Anthropic, IAZAN Assistente.
- **Git:** commits locais separados (P1c, P2, P2.1). Sem push/deploy até autorização. URL real **não** versionada.

## Órbita P2.2 — Deploy e homologação (2026-12-09)
- Entrega: deploy de `cf64de7`, `82ef95c`, `6251b22` (produção `251cb96` → `6251b22`), rollback `orbita-claude-web:pre-brain-p2`, homologação P1c (20/21) e Brain Connect no servidor (25/25), uma única chamada real mínima por cenário necessário. Pendente: testes pessoais (conversa real do ChatGPT, Telegram real, celular). Detalhes em `P2_BRAIN_CONNECT.md` §16 e `P1C_TELEGRAM_LONG_PROMPTS.md`.

## Órbita P2.3 — Publicação da nova versão (2026-12-09)
- A última release (v0.2.0-rc15, 2026-12-04) **não** incluía P1c, P2 e P2.1. Versão elevada para `0.2.0-rc16` (VERSION + CHANGELOG); tag `v0.2.0-rc16` dispara `release.yml` (Windows + .dmg arm64/Intel, latest.json assinado). Dados e sessões preservados (o instalador/atualizador não toca `DATA_DIR`). P3 não iniciado.

## Órbita P3 — Tailscale Connect (2026-12-09)
- Entrega: integração local com a CLI oficial do Tailscale, guia, dispositivos e diagnóstico (`P3_TAILSCALE_CONNECT.md`). Sem commit/push/deploy/release. Regras seguidas: sem comandos na VPS, sem execução arbitrária, `up` sem flags e só por clique, sem credenciais.

## Órbita P1.1 — Runtime do Claude Code, estados de mensagem e recuperação (2026-12-09)
- **Incidente:** Marina (Mac, `lavmac-sistema`, Opus 5.5): `Prompt is too long · automatic compaction failed ... Claude Code 2.1.251 does not support this model; version 2.1.280 or newer is required`. Causa: o app instalado **não embute** o Claude Code e usa o do computador (2.1.251); Opus 5.5 exige ≥ 2.1.280; a compactação falhou pelo mesmo 400.
- **Entrega:** verificação de compatibilidade CLI×modelo antes de enviar/retomar (só requisito confirmado bloqueia; mínimo aprendido da API), classificação de erros em português, `msg_id`/`run_id` + envio idempotente, 404 explícito (antes `ok:true` silencioso), estados reais de mensagem, sem reexecução automática após ferramentas, painel **Motor Claude**, **Recuperar sessão**, **Copiar diagnóstico da sessão**, checagem do pacote no CI (`scripts/check_runtime_package.py`).
- **Documento:** `docs/brain/P1_1_CLAUDE_RUNTIME_RECOVERY.md`. Código: `cw/claude_runtime.py`, `cw/run_tracker.py`, `claude_web.py`. Testes: `test_p1_1_runtime.py` (45) + `frontend/e2e/p1-1/check.py`. Capturas: `docs/brain/p1-1-prints/`.
- **Sem commit/push/deploy/release.** Autenticação, Brain Connect, Telegram P1c, Tailscale, gateways e atualizador não foram alterados em comportamento.

## Órbita P1.1.1 — Revisão e publicação da versão corretiva (2026-12-09)
- **Nomenclatura:** o projeto se chama **Órbita**. Os prompts antes identificados como `Brain-Pn` passam a ser `Órbita Pn` (numeração e histórico preservados; "Brain Connect" continua sendo o nome do recurso). Código antigo mantém comentários históricos `Brain-P…`.
- **Escopo:** a release `v0.2.0-rc17` contém **somente** o P1.1 sobre a rc16 (ramo `release/p1.1.1`). Ficaram **fora**, preservados na árvore de trabalho: P1c.1 (comandos de gerenciamento pelo Telegram), P3 (Tailscale Connect) e P3.1 (homologação do Tailscale). Tailscale Connect fica para a rc18.
- **Revisão técnica:** atualização do Claude Code agora exige requisição **local** (loopback, nunca em servidor/VPS), administrador, confirmação explícita e nenhuma sessão ativa, e bloqueia novos envios enquanto roda; reconciliação do navegador não marca "desconhecido" uma requisição ainda em andamento; CI lê o PYZ do pacote compilado e exige os módulos de recuperação.
- **Documento:** `docs/brain/P1_1_CLAUDE_RUNTIME_RECOVERY.md` (seção "P1.1.1"). Resultados de testes e do workflow: ver o documento e o Release.

## Órbita P1c.1 — Roteamento de comandos pelo Telegram (desenvolvimento)
- Comandos de gerenciamento em português (criar aba, mandar para projeto/aba, continuar, listar, cancelar) são separados do prompt técnico por um roteador determinístico; só o prompt segue ao Claude, íntegro, após confirmação. Documento: `docs/brain/P1C1_TELEGRAM_COMMAND_ROUTING.md`. Não publicado.

## Órbita — P3.1 · Homologação do Tailscale Connect e preparação da rc18 (2026-12-10)
Feito: revisão/ajustes de segurança do P3, fechamento do roteamento do Telegram (P1c.2), e2e visual com 40 capturas, leituras reais do Tailscale (sem alterar nada), regressão completa, `VERSION`/`CHANGELOG` da `v0.2.0-rc18`, commits locais. **Não iniciado:** P4. **Não feito:** push, tag, release, deploy, VPS.
Plano de publicação da rc18 (só com autorização): 1) homologação manual pendente (P3 §13, P1C1 §9); 2) `git push origin master`; 3) `git tag v0.2.0-rc18 && git push origin v0.2.0-rc18` → `release.yml` (Windows + 2 .dmg, selftest, manifesto assinado com `UPDATE_SIGNING_KEY`); 4) conferir Release, SHA256 e manifesto; 5) atualizar o Órbita instalado pelo atualizador interno (o bot do Telegram passa a usar o roteador); 6) VPS: deploy opcional (`deploy-orbita.ps1` com imagem de rollback), pois o Tailscale Connect é inerte lá. Rollback: `git revert` dos commits P1c.1/P1c.2/P3/P3.1 e nova tag corretiva.

## Órbita — P3.2 · Publicação da rc18 e homologação assistida (2026-12-10)
Verificações pré-publicação, correção da prova de "local" (proxy/túnel), CI sem publicação em branch, depois push, tag `v0.2.0-rc18` e conferência do Release (hashes e assinatura). Atualização do PC do usuário e homologações reais ficam sob autorização/execução dele. VPS não tocada. P4 não iniciado.
**Resultado P3.2:** rc18 publicada em https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc18 (pré-lançamento). Próximo passo do usuário: autorizar a atualização do PC e executar os roteiros (P1C1 §10, P3 §15). P4 não iniciado.

## Órbita — P3.3 · Atualização remota pelo celular (2026-12-10)
Feito: diagnóstico da limitação e da “rc16”, coordenador de atualização remota sobre o atualizador existente, autorização local única/revogável + senha/ticket/CSRF/replay/idempotência/auditoria, porta atômica contra execuções novas, espera persistida, reconciliação após reinício, painel desktop/celular com progresso real e reconexão automática, VPS/Docker/código-fonte bloqueados, documentação `P3_3_REMOTE_UPDATE.md`, capturas em `p3-3-prints/`, `VERSION` 0.2.0-rc19 e `CHANGELOG`. **Não feito:** commit, push, tag, deploy, publicação, reinício do Órbita em uso, instalação real, atualização da VPS. P4 não iniciado.
Plano de publicação da rc19 (só com autorização): 1) revisar diff e rodar suíte/build; 2) commit local; 3) CI de ensaio em branch (`ci/rc19-dryrun`); 4) `git push origin master`, `git tag v0.2.0-rc19`, `git push origin v0.2.0-rc19` → `release.yml`; 5) conferir manifesto/assinatura/SHA do Release; 6) atualizar **este PC pela tela local** e habilitar a permissão remota; 7) homologar pelo celular (roteiro em `P3_3_REMOTE_UPDATE.md` §10). Rollback: reinstalar o `.exe`/`.dmg` da rc18 (dados preservados).

## Órbita — P3.4 · Homologação e publicação da atualização remota (2026-12-10)
Feito: autorização por aparelho, revisão de segurança (transporte, escopo, estado persistido, saúde pós-boot), porta de execução em todos os caminhos, coordenação local/remoto, recuperação, UI de dispositivos/histórico/cancelar, 47 testes novos, suíte 1471/5/5, e2e 0 falhas, docs. **Homologação real NÃO realizada** (somente testes automatizados). Publicação rc19 (canal Teste) conforme autorização do prompt. P4 não iniciado.

**Resultado P3.4:** v0.2.0-rc19 publicada (pré-lançamento, canal Teste): https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc19. latest.json verificado com a chave embutida; SHA256 e tamanhos conferidos (exe, dmg arm64, dmg intel). Homologação real da instalação remota pendente. P4 não iniciado.

## Órbita P1.2 — Execuções travadas, cancelamento e recuperação (11/12/2026)
- Incidente de execução presa em projeto de cliente (sessão ~8 h "carregando", Parar sem efeito). Estado vivo perdido no reinício do Órbita; causa raiz **reproduzida** no código rc19: interrupt pendurado + `send_lock` e `UPDATE_GATE.admitted` presos + `busy` zerado sem encerrar a execução. Detalhes: `P1_2_EXECUTION_RECOVERY.md`.
- Entregue: cancelamento com estados/prazos e operação única, encerramento forçado com prova de posse, monitor de saúde, tarefas órfãs, Recuperar sessão ampliada, fila retida, atualizador que distingue ativa/travada/morta/desconhecida (UpdateGate intacto), diagnóstico ampliado.
- Preparado como 0.2.0-rc20 (rc19 já publicada). **Nada commitado, publicado ou reiniciado** sem autorização.

**Resultado P1.2.1:** revisão de segurança do encerramento forçado concluída (posse comprovada, reúso de PID, serviços preservados, autorização sem Telegram), diário persistente de execuções, histórico de incidentes em Configurações > Diagnóstico, tarefas em segundo plano honestas, fila retida, matrizes por provedor e plataforma, integração com atualização local/remota (UpdateGate inalterado). Preparado para publicar como v0.2.0-rc20 (canal Teste) condicionado às verificações; P3.4 (homologação real da instalação remota) segue pendente; P4 não iniciado. Detalhes: `P1_2_EXECUTION_RECOVERY.md` seção 5.

**Publicação da rc20 (P1.2.1):** v0.2.0-rc20 publicada (pré-lançamento, canal Teste): https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc20. Workflow `release` verde (Windows, macOS arm64 e macOS Intel + verificação do Claude Code no pacote + selftest dos .dmg). Arquivos: `Orbita-Setup-0.2.0-rc20.exe` (27.080.419 B), `Orbita-0.2.0-rc20-arm64.dmg` (30.279.089 B), `Orbita-0.2.0-rc20-intel.dmg` (31.409.949 B), `latest.json`, `latest.json.sig`, scripts de instalação. Conferidos depois de baixar: SHA256 e tamanho de cada instalador iguais ao manifesto; assinatura ed25519 do `latest.json` válida com a chave pública embutida; manifesto adulterado é recusado; versão maior que rc18/rc19. Dry-run em branch de CI feito antes (release + `p12-process-safety` verdes nas 4 plataformas). O workflow `runtime-compat` já falhava antes (pasta `static/assets` inexistente no runner) e foi corrigido.

## Órbita — P1.3 · Auditoria de estabilidade e desempenho (2026-12-13)
Suspensas novas funcionalidades. Corrigidos 11 gargalos medidos (ver `P1_3_STABILITY_PERFORMANCE.md`): backend deixou de fazer trabalho pesado no event loop; gravações em thread coalescidas com flush antes de `os._exit`; fechamento de aba com prazo; "Aguardando ferramenta" volta a "Em execução"; SSE com saída de assinante lento e watchdog; vigia leve do loop (`/api/health/loop`, `diag/`). VERSION = 0.2.0-rc21. Publicação condicionada ao CI de ensaio. Homologação em casa pendente. P4+ não iniciados.

## Órbita — P1.4 · Múltiplas janelas nativas (2026-12-16)
Branch `p1.4-multi-window` (a partir da v0.2.0-rc21 publicada). Várias janelas nativas do app desktop sobre **um único backend**: "Nova janela" (menu ☰, Ctrl/Cmd+N), "Abrir em nova janela" / "Mover para nova janela" (menu da aba e da conversa), painel "Janelas" (listar, alternar, fechar) e restauração opcional. Estado visual por janela; sessões, execuções, fila, Telegram, Gateway, atualizador e acesso por celular/Tailscale são os mesmos. Fechar janela ≠ encerrar o Órbita. Janelas só controláveis pelo app local (loopback + Origin + autenticação); teto de 5 janelas (limite de 6 conexões por host do Chromium × 1 SSE por janela). VERSION preparada como 0.2.0-rc22, **não publicada**. Testes: `test_p14.py` (49) + E2E real `scripts/p14_e2e.py` (49 verificações) + benchmark e soak de 60 min. Detalhes, medições, limitações e rollback: `P1_4_MULTI_WINDOW.md`. Homologação em macOS Apple Silicon/Intel, Linux e vários monitores **pendente** (sem hardware nesta máquina). P4+ não iniciados.

### Órbita — P10.1 — Órbita Brain e integração com Adapt Brain
- **Objetivo:** conversa master permanente por projeto (Brain) + Brain global, memória local (SQLite), base de conhecimento externa (Adapt Brain, Git privado), numeração de prompts por projeto, Git básico seguro, sem executar nada no sistema.
- **Data:** 2026-12-17
- **Status:** Implementado e testado com **motor MOCK**; **homologação com Claude real PENDENTE** (proprietário). Sem release, sem VPS, sem dados corporativos reais.
- **Branch:** `p10.1-orbita-brain` (a partir de `p1.4-multi-window`; a `master` ainda não tem o P1.4).
- **Arquivos:** novos `cw/obrain/*` (kb, store, prompt_ids, context, engine, git, service, routes), `test_p10_1_brain.py`, `frontend/src/components/obrain/*`, `screens/ObrainScreen.jsx`, `scripts/p101_{server,e2e,bench}.py|p101_run.ps1`, `docs/brain/{P10_1_ORBITA_BRAIN,ADAPT_BRAIN_FORMAT,ORBITA_BRAIN_GUIA}.md`, `docs/brain/adapt-brain-template/`, `docs/brain/p10-1-prints/`; alterados `claude_web.py` (cola), `.gitignore`, `App.jsx`, `GlobalMenu.jsx`, `SettingsScreen.jsx`, `Sidebar.jsx`, `test_p3_4_remote_update.py` (classifica o novo caminho de execução), docs de controle, `CHANGELOG.md`.
- **Decisões:** módulo isolado sem dependências novas; motor Claude CLI sem ferramentas; propostas do modelo nunca viram fato; promoção ao global com revisão; Git só ff-only/commit seletivo/push confirmado; conversas nunca no Git; sem SSE novo.
- **Testes:** `test_p10_1_brain.py` 46/46; E2E de navegador 38/38 (backend real, motor mock); suíte completa e build — ver `P10_1_ORBITA_BRAIN.md` §11.
- **Evidências:** `docs/brain/p10-1-prints/` (17 capturas), benchmark §12.
- **Pendências:** homologação real; anexos; FTS/embeddings; P10.2 (colaboração), P10.3 (execução integrada), P10.4 (motores).

### Órbita — P10.1.1 — Brain persistente, Claude Code e integração com Adapt Brain
- **Objetivo:** transformar o Brain numa conversa permanente por projeto com Claude Code como motor (sessão retomável), Adapt Brain como memória independente e versionável, streaming, recuperação, checkpoints, várias janelas, assistente de pasta e backup criptografado; remover o Brain Connect.
- **Data:** 2026-12-17
- **Status:** Implementado, testado (CLI falso + 6 interações reais) e com soak de 60 min. Sem release, sem VPS, sem merge.
- **Branch:** `p10.1.1-brain-persistent` (de `p10.1-orbita-brain` @`0b2941d`).
- **Arquivos:** novos `cw/obrain/claude_cli.py`, `test_p10_1_1_persistent.py`, `scripts/{fake_claude,p1011_server,p1011_e2e,p1011_soak,p1011_real}.py`, `scripts/p1011_run.ps1`, `frontend/src/components/obrain/ObrainSession.jsx`, `docs/brain/{P10_1_1_PERSISTENT_BRAIN,ADAPT_BRAIN_CONFIG_GUIDE,OBSIDIAN_GUIA,SESSION_RECOVERY_GUIA,BACKUP_RESTORE_GUIA}.md`, `docs/brain/p10-1-1-{prints,evidencias}/`; alterados `cw/obrain/{service,store,routes,kb,context,engine}.py`, `claude_web.py`, `useSSE.js`, `ObrainChat/ObrainSettings/ObrainScreen`, `FolderBrowserModal`, `ChatScreen`, `App.jsx`; removidos `cw/brain_connect.py`, `components/brain/*`, `test_p2_brain_connect.py`, rotas `/api/brain-connect*`.
- **Decisões:** CLI por turno + `--resume`; SQLite = verdade do histórico; recuperação automática só com "sessão ausente" sem saída; deltas fora do ring SSE; esquema do registro continua 1; backup Fernet+scrypt; sem API paga/fallback.
- **Testes:** ver `docs/brain/p10-1-1-evidencias/RESULTADOS.md`.
- **Evidências:** `p10-1-1-prints/` (8 capturas), `p10-1-1-evidencias/` (soak, homologação real).
- **Pendências:** compactação/limite reais, macOS/Linux, GitHub/Tailscale/Telegram reais; P10.2–P10.4 inalterados.

### Órbita — P10.1.2 — Integração, revisão final e preparação da rc22
- **Objetivo:** consolidar P1.4 + P10.1 + P10.1.1 num candidato estável (sem features novas).
- **Data:** 2026-12-17
- **Status:** Validado (CLI falso + E2E + dry-run de empacotamento). **Sem merge, tag, release, instalação principal ou VPS.** Aguarda autorização do usuário.
- **Branch:** `p10.1.2-rc22-validation` (linear sobre `p10.1.1-brain-persistent` @`d56058a`; `master` @`0827806`).
- **Entregue:** correção de checkpoint com sessão perdida (causa dos 26 HTTP 5xx do soak), 409 para conflito, códigos explícitos 502/503, `--permission-mode dontAsk` + env endurecido, `rekey-project` (troca de máquina), isolamento de 2 testes históricos, fake CLI sem injeção por histórico, testes de troca de máquina/reabertura/fluxo 12 passos.
- **Auditoria:** 1674 − 103 (Brain Connect) + 24 = 1595 testes; nenhuma asserção enfraquecida.
- **Documento:** `docs/brain/P10_1_2_RC22_VALIDATION.md`; evidências em `docs/brain/p10-1-2-evidencias/`.
- **Fora de escopo:** P10.2–P10.4, P11, P12.

### Órbita — P10.1.3 — Publicação da rc22 e preparação da homologação pessoal
- **Objetivo:** publicar `v0.2.0-rc22` (canal Teste, pré-lançamento) a partir do candidato validado na P10.1.2.
- **Data:** 2026-12-17
- **Autorizado:** merge fast-forward na master, push, tag e release. Não autorizado: instalar no computador principal, VPS/gateways/Telegram/Tailscale, P10.2–P10.4, P11, P12.
- **Documentos:** `docs/brain/P10_1_3_RC22_RELEASE.md` (+ `_REGISTRO.md` pós-publicação). Controle canônico = este arquivo (não há `PROMPTS.md`).

### Órbita — P10.1.4 — Onboarding, usabilidade do Brain e sincronização inteligente (rc23)
- **Objetivo:** tornar o Brain utilizável por quem nunca usou Git/Obsidian (assistente, base padrão, pasta padrão, Markdown, sincronização em um clique, conflitos assistidos) e agrupar abas por projeto por padrão.
- **Data:** 2026-12-17
- **Status:** Implementado e testado (CLI falso, remotes locais). **Sem merge na master, tag, release ou deploy.**
- **Branch:** `p10.1.4-brain-onboarding` (de `master` @`5ad7c4f`).
- **Documento:** `docs/brain/P10_1_4_BRAIN_ONBOARDING.md`; evidências em `docs/brain/p10-1-4-evidencias/`.
- **Causa do aviso de associação:** cadastrar base ≠ associar projeto + tela sem atualização (ver documento).
- **Fora de escopo:** NTFY/Telegram, indicadores de custo, menu de criação de abas, orquestração, novos provedores, colaboração corporativa.

### Órbita — P10.1.5 — Publicação da rc23 e homologação do Brain
- **Objetivo:** publicar `v0.2.0-rc23` (pré-lançamento, canal Teste) a partir de `p10.1.4-brain-onboarding`, com revisão de segurança da sincronização Git.
- **Data:** 2026-12-17
- **Autorizado:** merge fast-forward na master, push, tag e release. Não autorizado: instalar no computador principal; VPS/gateways/Telegram/Tailscale; repositório IazanBrain; iniciar P10.2+.
- **Documentos:** `docs/brain/P10_1_5_RC23_RELEASE.md` (+ `_REGISTRO.md` pós-publicação).
- **Roteiro futuro:** P10.2 colaboração corporativa; P10.3 orquestração automática; P10.4 múltiplos motores; P11 remoção do NTFY e notificações só de conclusão; P12 organização visual dos projetos, indicadores discretos e menu contextual de nova aba (agrupamento por projeto antecipado no P10.1.4); P13 visualizador integrado de arquivos/pastas clicáveis nas conversas, incluindo acesso autorizado pelo celular/Tailscale.

### Órbita — P10.1.6 — Anexos, imagens e documentos no Brain (rc24)
- **Objetivo:** permitir anexar arquivos às conversas do Brain (botão, vários arquivos, arrastar/soltar, colar, câmera/galeria no celular), com análise real pelo Claude Code, armazenamento permanente por projeto, histórico, reuso, recuperação seletiva, integração opcional com a base (Adapt Brain/Obsidian) e backup criptografado v2.
- **Data:** 2026-12-17
- **Status:** Implementado, testado e **homologado com o Claude real em 6 interações sintéticas** (imagem, PDF textual, Markdown com injeção, PDF digitalizado, referência ambígua, recuperação após perda de sessão). **Sem merge na master, tag, release ou deploy.**
- **Branch:** `p10.1.6-brain-attachments` (de `master` @`97c0e7b`). `VERSION` = `0.2.0-rc24` (candidata, não publicada).
- **Mecanismo:** `claude --print --input-format stream-json` com blocos `image`/`document` (base64) — continua `--tools ""`, `dontAsk`, sem MCP, sem API paga, sem fallback.
- **Documento:** `docs/brain/P10_1_6_BRAIN_ATTACHMENTS.md`; evidências em `docs/brain/p10-1-6-evidencias/`.
- **Fora de escopo (preservado):** colaboração corporativa (P10.2), orquestração (P10.3), novos provedores (P10.4), NTFY/notificações (P11), organização visual (P12), visualizador de caminhos dos agentes (P13).

### Órbita — P10.1.7 — Interface unificada, instruções personalizadas e execução integrada de prompts (rc24)
- **Objetivo:** eliminar a segunda barra lateral do Brain (seção BRAINS na barra principal), tornar os Brains independentes das abas abertas, editar instruções globais/do projeto, exibir prompts em cartões legíveis e **executar no Claude Code por clique** (aba nomeada com o identificador), com rastreabilidade e retorno do relatório ao Brain.
- **Data:** 2026-12-18
- **Status:** Implementado e testado (CLI falso + abas simuladas; **nenhuma nova interação real com o Claude**). **Sem merge na master, tag, release ou deploy.**
- **Branch:** `p10.1.7-brain-unified-ui` (de `p10.1.6-brain-attachments` @`3dea49c`, que contém os anexos). `VERSION` = `0.2.0-rc24` (candidata, não publicada; P10.1.6 + P10.1.7 saem juntos).
- **Documento:** `docs/brain/P10_1_7_BRAIN_UNIFIED_UI.md`; evidências em `docs/brain/p10-1-7-evidencias/`; prints em `docs/brain/p10-1-7-prints/`.
- **Também corrigido:** compartilhamento autorizado de anexo agora vai a `documentos-compartilhados/` (versionável só por commit explícito; `attachments/` privada segue ignorada); gravação concorrente do `config.json` no Windows.
- **Fora de escopo (preservado):** colaboração corporativa (P10.2), orquestração autônoma (P10.3), novos motores (P10.4), NTFY/notificações (P11), organização visual/custos (P12), visualizador de caminhos (P13).


## P10.1.8 — validação final e publicação da rc24 (canal Teste)
* Candidata: P10.1.7 + correções do P10.1.8. Fluxo de execução validado com **uma** interação real sintética (projeto descartável, assinatura, sem API paga): achado e correção de `tab_not_ready` (aba lazy), rastreio da sessão Claude completado depois da 1ª resposta.
* Banco: rc23 (v3) → rc24 (v5) com backup prévio; **rollback = restaurar o backup** com `scripts/p1018_rollback_db.py` (preserva cópia integral dos dados novos); reinstalar a rc23 sozinha não abre o banco v5 (`db_too_new`).
* Soak final 60,2 min + 30,2 min: 0 5xx, 0 duplicidades, 0 execuções presas; 1 travamento isolado de 8,5 s não classificado (ver `p10-1-8-evidencias/RESULTADOS_P1018.md`).
* Publicação: ver `P10_1_8_RC24_RELEASE.md`. Homologação pessoal **não concluída** (guia no mesmo documento).


## P10.1.9 — Suporte a arquivos ZIP no Brain (candidata rc25)
- **Status:** Implementado e testado (CLI falso; **nenhuma interação real com o Claude consumida**). **Sem merge na master, tag, release ou deploy.**
- **Branch:** `p10.1.9-brain-zip-attachments` (de `master` @`6c05b33`, que contém a rc24 publicada). `VERSION` = `0.2.0-rc25` (candidata, não publicada).
- **Causa:** `.zip` estava em `BLOCKED_EXT` ("Tipo .zip não é aceito (executável ou arquivo compactado)") desde o P10.1.6, por falta de extração segura.
- **Entrega:** ZIP como anexo normal; extração segura (`cw/obrain/att_zip.py`) para área temporária privada, arquivos aceitos viram anexos filhos (blob por hash, dedupe, texto extraído, backup, recuperação seletiva); manifesto com estado/motivo por arquivo; interface com árvore, visualizador, cancelamento, remoção, download; incorporação à base só por confirmação, sem sobrescrever, sem commit/push.
- **Segurança:** Zip Slip, absolutos, symlinks, executáveis (por extensão e conteúdo), aninhados, criptografados, bombas (conferido pelos bytes lidos), limites de entradas/tamanho/razão, prompt injection (dado cercado). Migração v5→v6 com cópia prévia.
- **Documento:** `docs/brain/P10_1_9_BRAIN_ZIP_ATTACHMENTS.md`; evidências em `docs/brain/p10-1-9-evidencias/`; prints em `docs/brain/p10-1-9-prints/`.
- **Achado do E2E corrigido:** cancelar o envio depois de o upload terminar (durante a extração) deixava um ZIP pendente no servidor; agora a desconexão interrompe a extração e remove o que já foi gravado.
- **Fora de escopo (preservado):** colaboração corporativa (P10.2), orquestração (P10.3), novos motores (P10.4), notificações (P11), custos (P12), visualizador de caminhos (P13), OCR.

### Órbita — P10.1.10 — Experiência de conversa, memória automática e instruções do Brain (candidata rc26)
- **Objetivo:** tirar a burocracia do Brain: memória e prompts registrados automaticamente, conversa com aparência natural, instruções em quatro níveis (Sistema, Corporativo, Pessoal, Projeto) com editor simples e preferências pessoais fora do código.
- **Data:** 2026-12-18
- **Status:** Implementado e testado (motor MOCK / CLI falso; **nenhuma interação real com o Claude**). **Sem merge na master, tag, release, deploy, VPS ou atualização da instalação principal.**
- **Branch:** `p10.1.10-brain-experience` (de `p10.1.9-brain-zip-attachments` @`26dcd0e`). Publicada: rc24 (tag `v0.2.0-rc24`); rc25 (P10.1.9) é candidata não publicada; esta é a **rc26**.
- **Documento:** `docs/brain/P10_1_10_BRAIN_EXPERIENCE.md`; evidências em `docs/brain/p10-1-10-evidencias/`; prints em `docs/brain/p10-1-10-prints/`.
- **Banco:** migração v6→v7 com backup prévio (`memory`: origin/conv_id/dedup; `prompts`: conv_id/title/origin; `prompt_versions`, `msg_prompts`, `user_instructions`).
- **Preservado:** P1.3 (estabilidade), sidebar unificada (P10.1.7), anexos/ZIP (P10.1.6/9), execução integrada, isolamento, sem API paga/fallback.
- **Demandas futuras registradas (não implementadas):** P10.1.11 (conhecimento entre projetos), P10.1.12 (retorno automático de relatórios + acesso ao Brain por menu/abas), P10.1.13 (áudio e transcrição a partir do IAZAN Assistente), P10.1.14 (Brains avulsos).



## P10.1.11 — Brain com acesso inteligente a arquivos e conhecimento entre projetos (rc27)
- **Data:** 2026-12-18 · **Status:** implementado, testado e homologado com Claude real sintético (6 interações; ver `P10_1_11_BRAIN_FILE_ACCESS.md` e `p10-1-11-evidencias/`). Publicação: ver `P10_1_11_RC27_RELEASE.md`.
- **Entrega:** abordagem B (serviço de leitura no backend; o motor segue com `--tools ""`); operações `find/grep/read/list/kb/project`; pastas autorizadas e extras com revogação; consulta entre Brains só com autorização; redação de segredos; auditoria sanitizada; orçamento/cache; UI discreta; sem ferramentas genéricas.
- **Primeira entrega do prompt:** publicação da **rc26** (rc25 absorvida) — ver `P10_1_11_RC26_RELEASE.md`.
- **Política permanente de publicação (autorizada pelo proprietário neste prompt):** novas versões do Órbita desktop podem ser integradas e publicadas **no canal Teste** após cada implementação concluída e validada, sem autorização separada por release (commit, push, master sem force push, nova tag, pré-lançamento, instaladores, manifesto assinado), condicionada aos critérios técnicos e de segurança. **Não contempla:** deploy na VPS, infraestrutura externa, reinício forçado do app instalado, interrupção de sessões ativas, projetos de clientes, operações destrutivas, canal estável. Registrada também em `CLAUDE.md` e `docs/PUBLICAR_VERSAO.md`.
- **Pendências:** papéis corporativos granulares (P10.2); homologação em macOS/celular reais; demais demandas futuras preservadas (P10.1.12–P10.1.14, P10.3, P10.4, P11–P14).


## P10.1.11.1 — Acesso rápido ao Brain e composer fixo (rc28)
- **Data:** 2026-12-19 · **Status:** implementado e testado (Chromium emulado, motor MOCK); **Safari/iOS físico e Tailscale não homologados**. Ver `P10_1_11_1_BRAIN_COMPOSER_MOBILE.md` e `p10-1-11-1-evidencias/`.
- **Entrega:** item principal **Brain** na barra lateral (último Brain usado / seleção na primeira vez, sem aba de execução, BRAINS preservada); composer fixo e arredondado (+ com menu de anexos, texto com crescimento automático, envio/cancelamento compactos); histórico como única área rolável; safe areas/teclado/orientação; rolagem inteligente com "ir ao final".
- **Não alterado:** motor Claude, permissões, autenticação por assinatura, gateways, backend, anexos/ZIP, memória, leitura de arquivos, execução integrada. Sem API paga/fallback.
- **Fora de escopo (preservado no backlog):** P10.1.12 retorno automático de relatórios, P10.1.13 áudio (sem microfone inoperante), P10.1.14 Brains avulsos, dashboard.
- **Política permanente de publicação (P10.1.11):** vigente; rc28 publicada no canal Teste conforme a política, sem autorização separada.


## P10.1.12 — Execução integrada, acompanhamento ao vivo e retorno de relatórios (rc29)
- **Data:** 2026-12-19 · **Status:** implementado e testado (executor simulado pelo `run_send` real, CLI falso do Brain; **sem interação real com o Claude**; iPhone/macOS/Tailscale não homologados). Ver `P10_1_12_BRAIN_EXECUTION_LOOP.md`.
- **Entrega:** painel de execução na conversa (permanece no Brain), desfecho/relatório final gravados a partir do executor (ResultMessage), retorno Manual e Automático com revisão (confirmação única), análise automática opcional desligada, fila durável, migração v8, faixa Voltar ao Brain na aba técnica.
- **Causa do botão ausente:** botão só na aba Prompts, só com `state==='sent'`, sem registro de fim da execução (ver doc).
- **Instruções ao Brain após receber o relatório (inalteradas):** comparar escopo, testes, commit, push, bloqueios e homologação; atualizar este controle; sugerir próximos passos; **nenhum novo prompt é executado sem confirmação do usuário**.
- **Preservado, não implementado:** P10.1.13 (áudio), P10.1.14 (Brains avulsos), P10.3, P10.4, P11–P14.


## P10.1.12.1 — Estabilidade, desempenho e recuperação da execução integrada (rc30)
- **Data:** 2026-12-20 · **Status:** implementado, testado (suíte, E2E, soak) e **homologado com Claude real sintético** (3 interações reais; falhas de limite e transporte simuladas). Ver `P10_1_12_1_BRAIN_RECOVERY.md` e `p10-1-12-1-evidencias/`. iPhone/Safari físico, macOS e Tailscale **não** homologados.
- **Entrega:** reanálise de relatórios sem reexecutar o prompt técnico, estados claros de análise, tentativas persistidas, reconciliação no reinício; desempenho do SQLite com baseline antes/depois; cancelamento explícito de upload; regressões E2E investigadas.
- **Banco:** migrações v9 (`report_attempts`) e v10 (índices), com backup prévio.
- **Preservado, não implementado:** P10.1.13 (áudio), P10.1.14 (Brains avulsos), P10.3, P10.4, P11–P14.


## P10.1.12.2 + P10.1.13 + P10.1.13.1 — Desempenho, paginação e ditado universal (rc31)
- **Data:** 2026-12-21 · **Status:** implementado, testado e integrado; Whisper local homologado também no executável empacotado (voz sintética). Ver `P10_1_12_2_13_INTEGRACAO_rc31.md`, `P10_1_12_2_PERFORMANCE.md`, `P10_1_13_AUDIO.md`.
- **Entrega:** ntfy fora do pool de threads (causa da cauda de latência), numeração atômica de prompts, paginação de prompts (50/página, busca e filtro globais), cache da base de conhecimento; microfone no Brain e nas abas normais com Whisper local (rascunho editável, nunca envia); Whisper no app empacotado via Python configurado.
- **Banco:** sem migration (v10).
- **Pendente de homologação física:** iPhone/Safari, macOS, Tailscale, fala humana real, instalador em máquina limpa.
- **Futuro, NÃO implementado:** P10.1.13.2 (instalação/gerenciamento automático do Whisper), P10.1.14 (Brains avulsos), P10.3, P10.4, P11–P14.

## RC32 — Integração de cancelamento, instância única, preservação do Brain, modais mobile, Groq e voz (0.2.0-rc32)
- **Status:** integrado em `integration/rc32` (base rc31 `35efd1d`); publicação conforme política do canal Teste. Ver `P10_1_RC32_INTEGRACAO.md`.
- **Prompts:** P10.1.17/18 (cancelamento por identidade + mutex Windows), P10.1.19 (preservação de respostas do Brain), P10.1.22 (modais mobile), P10.1.13.2 (Groq, **sem homologação real**), P10.1.23.3 (resposta falada edge-tts).
- **Banco:** sem migração (v10).
- **Pendente de homologação física:** Groq real, iPhone/Safari, macOS, Tailscale, WebView2, reprodução de áudio, instalador em máquina limpa.

## P10.1.23.3.1 — Correção da leitura em voz alta (0.2.0-rc33)
- **Causa:** o edge-tts sintetiza ~em tempo real (600 caracteres = 15 s; 2.900 = >30 s no exe instalado rc32). O endpoint só devolvia o MP3 depois de sintetizar a resposta inteira: respostas longas estouravam o prazo de 30 s (HTTP 504) e o botão ficava em "Parar (preparando…)"; o estouro do prazo do cliente (AbortError) ainda era engolido em silêncio. Empacotamento OK: `edge_tts`, `aiohttp` e `certifi/cacert.pem` presentes no exe; modal de consentimento com botões acessíveis; MP3 curto gerado em 2,7 s pelo exe instalado.
- **Correção (mesmo motor):** `cw/tts.py` divide o texto higienizado em trechos de ≤300 caracteres (`part`, cabeçalho `X-Tts-Parts`); `frontend/src/utils/tts.js` toca o trecho 0, pré-busca o seguinte durante a reprodução, mostra erros compreensíveis (prazo, rede, áudio bloqueado) e nunca fica em preparação além de 45 s por trecho. Vozes pt-BR, leitura automática, consentimento e Esc preservados. Groq/Whisper intocados.
- **Testes:** pytest `test_p10_1_23_3_tts.py` (6 ok), `tts_controller.test.mjs` (multi-trecho + timeout), síntese real em trechos (6–8 s por trecho de 300 caracteres), Chromium contra o exe instalado (modal, aceite, requisição, MP3). Ver relatório de publicação abaixo/pendências.
- **Verificação no app empacotado (exe PyInstaller do commit `e16c269`, porta/dados isolados):** `available=true`; resposta de ~1.100 caracteres em 5 trechos (`X-Tts-Parts: 5`), primeiro áudio avançando em 5,1 s, trechos tocados em sequência (≈17 s cada) sem lacuna, Esc → "Ouvir" e nenhuma requisição nova (só `/cancel`). Dry-run oficial `51132452235` verde.
- **Publicação:** tag `v0.2.0-rc33` (commit `e16c269`, master), pré-lançamento, run `51146770538` verde. SHA256: `Orbita-0.2.0-rc33-arm64.dmg` 98beaf4851861853bce68d66ceefd8ce438ce131f2c0f83ad203c882a259b701; `Orbita-0.2.0-rc33-intel.dmg` 51abae565a2a6a9df9e993f31f5d26e6ab96c92fb44a708b03e3eb16bc3ad06a; `Orbita-Setup-0.2.0-rc33.exe` b75c5b8ce8cb5317578e012bfdc6c8b3d8a43e88d554bfe4400a0d33971493c5. Tamanhos/SHA256 conferidos contra `latest.json`, assinatura Ed25519 válida, `is_newer(rc33, rc32)` verdadeiro. **Rollback:** reinstalar o `Orbita-Setup-0.2.0-rc32.exe` (tag `v0.2.0-rc32` intacta).
- **Pendências:** reprodução audível no WebView2 do app instalado (testado em Chromium contra o exe empacotado; WebView2 não automatizado) e instalação da rc33, que não foi feita automaticamente.

## P10.1.13.3 — Transparência e transcrição de arquivos
- **Data:** 2026-12-22 · **Branch:** feat/rc32-groq-voice · **Status:** implementado; verificado (motor/parâmetros, arquivo, cancelamento) com motor simulado; suíte completa não executada.
- **Entrega:** motor real (Groq ou Whisper local) exibido durante a transcrição; detalhes expansíveis (provedor, modelo, parâmetros enviados, idioma, temperatura, formato, duração, tamanho, tempo; prompt mascarado por `redact`); cartão em Configurações → Órbita Brain para escolher motor e ver disponibilidade/modelo/parâmetros; item "Transcrever áudio" no menu "+" do Brain e botão "áudio" nas abas; arrastar áudio para o campo; resultado só no rascunho. Sem troca silenciosa de motor; temporários apagados em sucesso, erro e cancelamento.
- **Pendente:** teste manual com áudio real (MP3/M4A/OGG/FLAC) no app; sem testes automatizados novos (não autorizados).

## P10.1.24 — Central de gestão dos prompts e encerramento de execuções
- **Data:** 2026-12-23 · **Status:** implementado, integrado e publicado na 0.2.0-rc34 (P10.1.24.1); verificado: ciclo de execução, encerramento/reabertura e persistência (store + E2E no frontend real) + lint/build.
- **Entrega:** "Encerrar prompt"/"Reabrir prompt" no cartão da conversa, no cartão da aba Prompts e em cada linha da central. Encerrar marca `closed_at` na execução e fecha só a aba técnica (`/api/close`); sessão, histórico, relatórios e versões ficam preservados. Execução ativa, autorização ou fila pendente pedem confirmação antes de interromper. Reabrir retoma a sessão (`/api/closed/reopen`) e nunca reexecuta.
- **Central:** estados derivados de dados persistidos + eventos `exec_update` existentes (rascunho, enviado, executando, aguardando você, relatório recebido, processo concluído, analisando, analisado, falhou, cancelado, encerrado); contadores e filtros (atenção primeiro); duração, modelo, última atualização e pendências reais; ações de abrir conversa/aba/relatório, responder, encerrar e reabrir.
- **Banco:** migration v12 (`closed_at`, `closed_reason`), com backup prévio automático (modo completo). Encadeia na v11 (continuidade, P10.1.20).

## P10.1.20 (complemento) — Reenviar instruções de continuidade para abas existentes
- **Data:** 2026-12-23 · **Status:** implementado, integrado e publicado na 0.2.0-rc34 (P10.1.24.1); verificado: 12 testes novos (`test_p10_1_20_followup.py`: serviço + HTTP), regressão `test_p10_1_*` (exceto voz, ver pendência), teste de estado do front (`followupState.test.mjs`), lint e build do front (saída em pasta temporária).
- **Fluxo:** o Brain escreve um bloco ` ```orbita-continuacao ` (`Prompt: P3`, opcional `Execução: run_…`, linha `---`, texto). O chat mostra um cartão com o texto e a aba de destino e os botões **Enviar para aba**, **Editar e enviar** e **Copiar**. Nada é enviado sem o clique.
- **Destino por ID real:** o servidor resolve projeto + execução (`prompt_runs.id`) + aba (`tab_key`) + sessão Claude (`claude_session_id`); a numeração exibida (P3) só localiza a execução mais recente quando não há `run_id`. Ao enviar, `followup_opened` confere aba, pasta e sessão: qualquer divergência recusa o envio.
- **Mesma sessão:** a mensagem vai por `/api/send` para a aba existente (contexto preservado); não abre aba, não reexecuta o prompt original. Aba fechada → reaberta na mesma sessão (`/api/closed/reopen`); aba executando → o cartão avisa e o usuário decide (se enviar, entra na fila da própria aba, sem interromper); aba inexistente → só "Copiar".
- **Estados reais:** registro em `prompt_runs` (`kind='followup'`, `parent_run_id`), com `msg_id` = id do registro: enviando (prepared/opened) → enviado → na fila da aba → executando → resposta recebida / falha, derivados de `state`, `outcome` e do evento `msg_state`. Idempotente (mesmo texto + origem vivo devolve o mesmo registro; trava de clique duplo no cliente); falha preserva o texto e permite tentar de novo.
- **Retorno ao Brain:** a resposta final do agente volta pelo ciclo do P10.1.12 (modo `review`: aparece na conversa para confirmação; análise automática só se a preferência do usuário estiver ligada), com cabeçalho próprio de continuação.
- **Central (P10.1.24):** continuações são execuções do mesmo prompt (`kind='followup'`) e aparecem na central, no cartão do prompt e no painel de execuções (“Continuação de P3”).
- **Banco:** migration v11 (`kind`, `parent_run_id`, índice). Rotas: `POST /api/obrain/followups/lookup` (somente leitura) e `POST /api/obrain/followups`; `opened`/`sent`/`fail` reaproveitam `/prompts/exec/*`.
- **Pendente:** homologação manual no app (reabrir aba fechada e enviar; aba ocupada; celular). `test_p10_1_13_voice.py::test_resample_estereo_44k` falhava só por falta do `numpy` no ambiente de teste (módulo opcional de áudio, fora de `requirements.txt`); com numpy instalado os 32 testes de voz passam. Sem relação com esta entrega.

## P10.1.24.1 — Integração P10.1.20 + P10.1.24 (0.2.0-rc34)
- **Data:** 2026-12-23 · **Branch:** `feat/p10.1.20-24-brain-execution-management` (sobre a master na rc33) · **Status:** integrado, validado e publicado no canal Teste. Ver `P10_1_24_1_INTEGRACAO_rc34.md`.
- **Integração:** os dois trabalhos estavam no mesmo working tree, sem commit; foram commitados juntos (só arquivos das duas demandas e o trecho `tab_state` de `claude_web.py`; fora ficaram porta/loopback, `static/` gerado e logs) e reaplicados sobre a master. Sem reimplementação.
- **Banco:** v10→v11→v12 e v11→v12 validadas em bancos temporários com dados sintéticos (dados idênticos, integridade ok, backup prévio `backups/pre-migracao/`).
- **Validação:** 153 testes de Brain/execução/migração + regressão relevante, lint e build, E2E no frontend real (continuidade, aba ocupada/fechada, clique duplicado, encerramento ativo e inativo, reabertura sem reexecutar, persistência após reiniciar, mobile 390 px, isolamento entre projetos).
- **Pendente (manual):** homologação com Claude Code real no app instalado (iPhone/desktop), retorno automático ao Brain com análise automática ligada.


## P10.1.13.2 — Configuração da Groq (branch feat/p10.1.13.2-groq-config, base rc33)
- Seção Configurações > "Áudio e transcrição" (frontend/src/components/AudioPanel.jsx): motor Groq (preferencial)/Whisper local/desligado, cadastrar/substituir/remover GROQ_API_KEY, autorizar envio, "Testar conexão" (GET /models, sem custo) e "Testar transcrição" (1 s de silêncio, exige confirmação de custo), estado configurado/disponível/erro.
- Chave só em DATA_DIR/.env (atômico, 0600), nunca devolvida/logada. Rotas: /api/voice/groq/key, /api/voice/groq/test, /api/voice/config (engine). Mesmo serviço para Brain e abas; sem fallback silencioso.
- Verificado com mock (config segura, transcrição, persistência). NÃO homologado com chamada real à Groq; ESLint/build e UI no navegador não rodados (worktree sem node_modules); test_p10_1_13_voice.py não coletou aqui (falta claude_agent_sdk no Python local). Sem publicação individual.
- **Validação final (continuação):** ESLint + build ok (npm ci próprio), `test_p10_1_13_voice.py` + `test_p10_1_23_3_tts.py` 38 ok (Python 3.12), mock: cadastro/substituição/remoção da chave (.env preservado, `os.environ` sincronizado), chave ausente de status/respostas. Correção: `/api/voice/groq/key` agora exige administrador (commit aa98bb4). **Pendente:** chamada real à Groq (sem autorização de custo/credencial nesta etapa) e teste manual da seção na UI.

## P10.1.13.3 — Transparência e transcrição de arquivos (mesma branch, commit separado)
- Servidor: cada transcrição devolve `params` reais (modelo, idioma, temperatura, formato, prompt/contexto), `input` (formato/bytes), duração e tempo; `status.effective` informa o motor que será usado. Ajustes persistidos em voice.json: idioma (inclui auto), temperatura 0–1, contexto (≤800), modelo Groq (large-v3 / turbo); o Whisper local só aceita idioma/temperatura/contexto (modelo vem da instalação). Mesmos valores montam a requisição e a tela (`engine.params`). Chave/cabeçalhos nunca aparecem.
- Frontend (`useVoiceInput`/`VoiceStrip`, Brain e abas): item "Transcrever áudio" e "Ajustes de transcrição" no menu "+" (Brain: AttachButtons; abas: novo menu "+" na barra de ações); áudio arrastado (MP3/OGG/WAV/M4A/WebM/FLAC) é transcrito em vez de anexado; durante a transcrição mostra motor efetivo, tempo decorrido, cancelar e "Parâmetros previstos"; depois, "Parâmetros usados" expansível. Resultado vai ao rascunho (sem envio automático); temporários apagados em sucesso/erro/cancelamento.
- Verificado (mock da Groq com captura do multipart): modelo/idioma/temperatura/prompt enviados = exibidos; transcrição de WAV; cancelamento apaga temporários; valores inválidos rejeitados. ESLint/build ok. Não testado: Groq real, ffmpeg/decodificação de M4A/MP3 no navegador, UI manual. Sem publicação individual.
- **Continuação (P10.1.13.2 → 13.3):** remoção da chave Groq agora grava `GROQ_API_KEY=` vazio no `.env` privado de DATA_DIR (carregado com override), então outro `.env` (projeto/instalação) não a repõe após reiniciar; arquivos de outros projetos nunca são editados (commit d6acdc7, validado com dois .env sem expor valores). Status mostra o motor efetivo mesmo antes do aceite (`needs_consent`); o painel de ajustes mostra o arquivo original (formato/tamanho) além do WAV enviado.
- **Validação real em Chromium (Playwright, `scripts/p1011133_server.py` + `p1011133_e2e.py`, porta 8871, Groq simulada, chave fictícia, sem chamadas pagas): 96 verificações ok** em Brain e aba normal, 1280 e 390 px — menu "+" (Transcrever áudio / Ajustes), ajustes persistentes, motor/tempo/cancelar durante a transcrição, parâmetros exibidos = enviados, MP3/WAV/OGG/FLAC/WebM/M4A, arrastar e soltar, cancelamento, erro com rascunho intacto, temporários apagados. ESLint ok; pytest 38 ok (Python 3.12). Pendente: chamada real à Groq (precisa de chave e autorização de custo).

## P10.1.15.1 — Regras operacionais do Brain
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.15.1-regras-brain` · **Status:** implementado e testado localmente (114 testes do Brain passam); **não integrado, não publicado**. Prompt integral: `docs/brain/prompts/P10.1.15.1.prompt.md`. Auditoria de origem: P10.1.15 (`5d490c8`).
- **Entrega:** bloco `OPERATING` no contexto (modos RÁPIDO/COMPLETO etc.), aviso de truncamento por nível, `TEMPLATE` corrigido, `prompt_register.py` (`.prompt.md` + linha no PROMPTS.md via `publish_prompt`).
- **Pendências:** registro automático ao gerar o prompt (hoje só ao publicar); P10.1.15.2 (prints/evidências); P10.1.20.1; P10.1.27 edita os mesmos arquivos (`context.py`, `service.py`, este controle): conflito de merge a resolver pelo integrador.

## P10.1.15.2 — Central de Evidências e autorização de prints
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.15.2-evidencias` (sobre master `ea535aa`) · **Modo:** COMPLETO · **Status:** implementado e testado localmente (16 testes + E2E de 26 checagens desktop/mobile, lint e build ok); **não integrado, não publicado**. Prompt: `docs/brain/prompts/P10.1.15.2.prompt.md`. Detalhes: `P10_1_15_2_EVIDENCIAS.md`.
- **Entrega:** aba Evidências, autorização de prints por escopo (desligada por padrão, revogável), importação, registro por agente (token, só local), consulta do Brain só a metadados liberados, `EVIDENCIAS.md` derivado, armazenamento privado.
- **Pendências:** incluir `orbita_brain/evidence/` no backup criptografado; enviar imagem ao modelo; captura de tela pessoal (exigiria autorização específica); conflitos de merge esperados com P10.1.27/P10.1.15.1/P10.1.20.1 (aditivos, em `service.py`, `routes.py`, `ObrainScreen.jsx`, `obrain.css`); sem `PROMPTS.md` do Órbita no repositório para registrar a linha.

## P10.1.27 — Central de mensagens do Brain
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.27-brain-mensagens` (sobre a master) · **Status:** implementado e verificado; **não integrado nem publicado**. Prompt em `docs/brain/prompts/P10.1.27.prompt.md`.
- **O quê:** aba Mensagens por Brain (`MENSAGENS.md` em `projects/<id>/`, ou `global/`), protocolo `orbita-mensagem`, cartão no chat, consulta rotulada pelo Brain (sugestão não enviada × enviada × resposta recebida). Módulos novos: `cw/obrain/messages.py`, `messages_service.py`, `ObrainMensagens.jsx`, `MensagemCard.jsx`; ganchos mínimos em `service.py`, `routes.py`, `context.py`, `kb.py`, `ObrainScreen.jsx`, `BrainMarkdown.jsx`.
- **Privacidade:** `**/MENSAGENS.md` acrescentado ao `.gitignore` da base (só acrescenta); sem sync remoto automático.

## P10.1.27.1 — Ajustes da Central de Mensagens
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.27-brain-mensagens` · **Status:** verificado; não integrado nem publicado. Índice: `PROMPTS.md`; prompt: `prompts/P10.1.27.1.prompt.md`.
- **Privacidade cross-project:** `access_kb_chunks(target=True)` não devolve mensagens; `MENSAGENS.md` virou arquivo sensível por nome (`is_sensitive_rel`) para leitura/grep em raízes autorizadas. Consulta do próprio Brain preservada (trechos rotulados).
- **Protocolo:** extração por varredura de cercas (cerca externa maior recomendada; com 3 crases, cerca interna com linguagem é tolerada); corpo íntegro (código, indentação, linhas em branco); deduplicação ignora só espaços no fim das linhas.
- **Lacuna registrada:** o backup criptografado existente (`att_backup`: banco + anexos) **não** inclui `MENSAGENS.md`, e o arquivo é ignorado pelo Git de propósito; logo ele não é copiado nem sincronizado entre computadores. Decisão pendente (não implementada): incluir no backup privado ou exportação manual. **Resolvido no P10.1.27.3 (v2):** `MENSAGENS.md` entra no backup criptografado existente.

## P10.1.27.3 (v2) — Captura de mensagens e acompanhamento de respostas
- **Data:** 2026-12-25 · **Branch:** `feat/p10.1.27.3-mensagens-v2` (sobre a `origin/master` `8038101`, rc38) · **Status:** implementado e validado; **não integrado, sem tag, sem release**. Detalhes: `P10_1_27_3_MENSAGENS.md`; prompt: `prompts/P10.1.27.3-v2.prompt.md`.
- **Decisão:** reaplicado o único commit útil da branch antiga (`1629160`, cherry-pick limpo) e estendido sobre o `MENSAGENS.md`/protocolo/rotas existentes (sem segundo sistema).
- **Entregue (4.1–4.4):** captura automática e manual (inclusive trecho selecionado) com papel/conversa/origem; ciclo rascunho→enviada→aguardando→respondida→encerrada/cancelada com data/hora de cada transição e tabela de transições; thread de respostas com “Analisar com o Brain” (só preenche o campo; envio é do usuário); resumo compacto de “aguardando” no contexto do Brain (≤900 caracteres, sem texto); filtros por estado/destinatário/papel, destaque de dias aguardando, edição, exclusão confirmada, versões do texto.
- **Persistência:** `MENSAGENS.md` com campos novos retrocompatíveis; migração idempotente (`arquivada`→`encerrada`) com cópia prévia em `backups/mensagens/`. Mensagens agora entram no **backup criptografado** existente; a restauração as grava em `backups/restored-mensagens/` sem sobrescrever o arquivo vivo.
- **P10.1.27.4:** não criado (4.3/4.4 couberam); itens residuais (restauração guiada, lembrete ativo, paginação) no `ORBITA_BACKLOG.md`.
- **Testes:** 13 novos + 9 do P27 (22 aprovados); suíte completa por arquivo: 82 arquivos, 2051 aprovados, 5 skips, 0 falhas; E2E Chromium real (motor simulado) desktop claro e mobile escuro, 17/17 cada, e o E2E da branch antiga fases 1 e 2 verdes; `npm run build` (lint + vite) verde.
- **Dry-run oficial** (`gh workflow run release.yml --ref feat/p10.1.27.3-mensagens-v2`, run `51845903403`, commit `b50ced1`): jobs `windows`, `mac (arm64)` e `mac (x86_64)` concluídos com sucesso (build, varredura, selftest do .dmg); job `release` pulado (sem `release_tag`). Executado de fato no GitHub Actions; nenhum instalador foi instalado ou aberto localmente.
- **Pendente (manual):** homologação com Claude real e no app instalado; revisão visual do usuário (capturas em `p10-1-27-3-evidencias/`).

## P10.1.20.1 — Orquestração inteligente dos agentes
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.20.1-orquestracao` (sobre `ff71681`, rc34) · **Status:** implementado e validado em teste; **não publicado** (sem merge, tag, release ou deploy). Prompt: `prompts/P10.1.20.1.prompt.md`.
- **Reuso:** `prompts`, `prompt_runs` (P10.1.7/12/20/24), `followup_prepare` (continuação na mesma aba/sessão) e `exec_close`/`exec_reopen`. Sem tabela nova e **sem migration**: o estado próprio (opções, dependências, decisões, orçamento por cadeia) fica em `user_instructions(scope='orch', key=<projeto>)` como JSON com revisão.
- **Inventário** (`GET /api/obrain/orchestration`): por prompt, execução (abertas, fechadas, na fila), aba/sessão, relatório, pergunta pendente, dependências (CONFIRMADA × hipótese) e motivo da espera. Bloco limitado (~3,6 mil caracteres, só do projeto) é injetado nas decisões do Brain, rotulado como dado do Órbita.
- **Decisões** (`/orchestration/decide|apply|dismiss`): responder / perguntar ao usuário / aguardar dependência, com motivo e ação proposta; ID determinístico por projeto+execução+pergunta. Resposta só **prepara** a continuação com vínculo exato (projeto/run/aba/sessão); o envio é do cliente. Automático: opção explícita + autorização vigente (expira, máx. 8 h) + não pausado + elegível + orçamento (3/cadeia); temas sensíveis (custo, dados reais, deploy, merge, destrutivo, escopo, credenciais, autorização, migração) nunca são automáticos.
- **Encerrar** (`/orchestration/close`): só com evidência (concluído, relatório completo e analisado, sem pergunta/continuação/decisão aberta, aba ociosa); reabrir = `exec_reopen`, sem rerun.
- **Dependências** (`/orchestration/dep|validate`): confirmada bloqueia `exec_prepare` até resultado validado (`blocked_by_dependency`); hipótese só informa; ciclos rejeitados. **Paralelo**: só sugestão (arquivos disjuntos, sem dependência) + autorização registrada; não inicia nada.
- **Loops:** 2 tentativas sem progresso (mesma pergunta) → pausa da cadeia e escalonamento; restart/reconexão não duplica decisões.
- **UI:** painel “Orquestração dos agentes” dentro da central de prompts existente (`OrchestrationPanel.jsx`): pausar/assumir controle, autorizar/revogar, perguntas com decisão, inventário, dependências, paralelo.
- **Pendente (manual):** homologação com Claude Code real no app (resposta e envio na aba real, modo automático, aba fechada) e conflito textual esperado com P10.1.27 em `context.py`/`service.py`/`routes.py`/`ObrainScreen.jsx` (trechos distintos) e neste arquivo.

## P10.1.29 — Integração consolidada do Brain
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.29-integracao-brain` (sobre a master `ea535aa`, rc34 já publicada; P10.1.20/24 já presentes, `fccd281`/`ff71681` não foram reaplicados) · **Modo:** COMPLETO · Prompt integral: `prompts/P10.1.29.prompt.md`.
- **Reaplicados (13 commits, sem trazer mudanças alheias):** áudio `5452204`,`8641324`,`5b745b0`,`f019611`,`583a777`,`250038b`; auditoria `d5d1073`; regras `34b354a`,`e48db4d`; evidências `e44f534`; mensagens `bed088a`,`ec0df0e`; orquestração `112b103`.
- **Conflitos resolvidos:** `ORBITA_PROMPT_CONTROL.md` (seções mantidas das duas frentes), `service.py` (herança `BrainService(OrchestrationMixin, MessagesMixin, EvidenceMixin, …)`), `ObrainScreen.jsx` (abas Mensagens e Evidências e suas rotas de render), `obrain.css` (blocos das duas frentes). `context.py`, `routes.py`, `claude_web.py` e controles mesclaram sem conflito textual. Porta/loopback, `static/` gerado e logs do clone principal não foram tocados.
- **Registro de prompts (correção):** `BrainService.register_prompt` grava `<código>.prompt.md` (texto integral, revisão e estado) e a linha do `PROMPTS.md` do projeto assim que o rascunho é gerado/revisado e quando o estado muda (envio/execução, edição). Idempotente por projeto/código; revisão atualiza no lugar (sha de revisão anterior nossa); arquivo legado `<código>.md` é atualizado no próprio arquivo; arquivo de outra origem nunca é sobrescrito; texto com segredo não é gravado; sem base associada não faz nada. Nada histórico foi inventado (sem backfill). Teste: `test_p10_1_29_registro_prompts.py`.
- **Índices:** `docs/brain/PROMPTS.md` é o índice de desenvolvimento do repositório (unificou o antigo `prompts/PROMPTS.md`); os `PROMPTS.md` por projeto vivem na base de conhecimento.
- **Orquestração:** automático continua opt-in, revogável, anti-loop; **só age com o painel aberto** (texto na UI); backend independente → P10.1.20.2.
- **Backlog registrado (não implementado aqui):** P10.1.20.2, P10.1.15.3, P10.1.28 (absorve P10.1.27.2), P10.1.26, P10.1.25. Ver `ORBITA_BACKLOG.md`.
- **Validação e publicação:** ver `P10_1_29_INTEGRACAO_rc35.md` (publicado na `v0.2.0-rc35`, commit `8604916`).

## P10.1.26 — Estabilidade crítica: fila e envio
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.26-estabilidade` (worktree `orbita-wt-p10126`, sobre a master `fd29df0`, rc35) · **Status:** implementado e validado em teste com executor simulado; publicação na rc36 (Teste) conforme política vigente. Prompt: `prompts/P10.1.26.prompt.md`.
- **Causas comprovadas (reprodução com executor simulado, `test_p10_1_26_envio.py`):** (R3) exceção no preparo do envio, antes do `try` de `_run_send_locked`, deixava a mensagem em `received` para sempre e sem erro visível; (R4) exceção em `api_send` depois de aceitar a mensagem deixava `received`, e o reenvio com o mesmo `msg_id` devolvia `duplicate` (nunca executava); (R5) etapa de preparo pendurada (retomar sessão, checar CLI, encerrar escuta) segurava a trava da aba: a mensagem seguinte ficava “Na fila” sem motivo e sem fim; (R6) `/api/queue/send` retirava o item da fila e, se o envio falhava SEM exceção (sem cliente, CLI incompatível), o texto sumia. **Não** era falta de RAM nem concorrência entre abas: aba livre inicia em ~10–50 ms mesmo com 6 abas ocupadas e 20 envios simultâneos (a trava é por aba; nenhum limite global de execuções existe no caminho de envio).
- **Mudança:** (1) qualquer falha antes de iniciar vira `failed` com motivo e erro acionável, libera a trava e a aba (`_run_send_impl`/`api_send`); (2) cada etapa de preparo tem nome e teto (`SEND_STAGE_TIMEOUT_S`=90 s, só para etapa que NÃO deveria demorar; execução do Claude não tem teto novo); (3) `queued` carrega o MOTIVO da espera (`wait`) no ack, no SSE (`msg_state`) e em `/api/runs`; (4) `POST /api/runs/cancel` cancela mensagem que ainda não iniciou e devolve o texto (nada se perde; item já iniciado → 409 e “Parar”); (5) fila do servidor com identidade por tentativa (`q_<item>_<n>`, clique repetido não duplica) e desfecho real: se não iniciou, o item volta ao topo e a fila fica RETIDA (decisão do usuário); (6) reaper no monitor fecha como falha execução `received/queued` sem tarefa viva (nunca reexecuta); (7) `GET /api/send/state`: diagnóstico leve só de memória (etapa, trava, fila, execuções, cancelável) usado pelo “Recuperar sessão” mesmo se a verificação completa não responder; (8) UI: faixa mostra motivo e há quanto tempo, “Cancelar envio” (texto volta ao campo), erro acionável.
- **Sem migration** (tudo em memória; a fila persistida ganha o campo opcional `attempts`).
- **Testes:** `test_p10_1_26_envio.py` (14), regressão completa, lint+build do frontend, E2E em navegador (Playwright, desktop e mobile) `frontend/e2e/p10-1-26/check.py` com API simulada; evidências em `docs/brain/p10-1-26-evidencias/`.
- **Lacunas:** o E2E de navegador usa API simulada (o contrato do backend é coberto por pytest com executor simulado; não foi feito E2E navegador+servidor real); a fila do servidor continua drenando pelo navegador (“Enviar fila inteira”, só na aba ativa com o app aberto): backend independente → P10.1.20.2; anexos de itens da fila seguem sem embutir o arquivo no texto (pré-existente, não tocado); restart durante um envio em andamento deixa o estado `unknown` (nunca reexecuta).
- **Homologação manual recomendada:** com Claude real (autorização do proprietário): duas abas, uma executando tarefa longa; enviar na outra (deve iniciar na hora); enviar 2 mensagens na ocupada e conferir o motivo; cancelar a pendente e ver o texto voltar; abrir “Recuperar sessão”.

## P10.1.26.1 — Envio real lento ou preso
- **Data:** 2026-12-24 · **Branch:** `feat/p10.1.26.1-envio-real` (worktree `orbita-wt-p101261`, sobre a master `0da1a9e`) · **Modo:** COMPLETO · Prompt integral (com os 2 complementos): `prompts/P10.1.26.1.prompt.md`. Relatório: `P10_1_26_1_ENVIO_REAL.md`.
- **Correção da conclusão do P10.1.26:** lá se registrou que não havia limite entre abas. Isso vale para o servidor; o limite existe no NAVEGADOR (6 conexões HTTP/1.1 por endereço, 1 SSE permanente por janela) e não aparecia porque o E2E da rc36 usava API simulada.
- **Mudança:** `utils/sseSlots.js` (no máximo 4 janelas ao vivo por navegador), `utils/connState.js` (motivo da falta de resposta), `openProject.js` (mesmo `request_id` na nova tentativa), `RecoverSessionModal.jsx`, `_flush_turn_end` em `claude_web.py`. Sem migration.
- **Pendências:** ver "Lacunas" no relatório.

## P10.1.25 (parte A) — Tela inicial e modos Abas/Brain
- **Data:** 2026-12-25 · **Branch:** `feat/p10.1.25-home-modos` (worktree `orbita-wt-p10125`, sobre a master `8038101`, rc38) · **Status:** implementado e validado; **sem merge, tag, release ou deploy**.
- **Escopo entregue:** Home (`screen: 'home'`) com escolha Abas/Brain, contagens e recentes; alternador Início | Abas | Brain (barra lateral no desktop, faixa fina no topo no celular); preferência "Ao abrir o Órbita" (4 opções, por usuário no aparelho); links diretos ignoram a Home; sem refatorar `ObrainScreen`, barra lateral ou composer.
- **Pendente (parte B, registrado):** comandos naturais e voz do P10.1.25, preservando os sub-IDs P10.1.25.x; preferência sincronizada pelo servidor. Fora: P10.1.21, P10.1.16.
- **Testes:** `startScreen.test.mjs` (11), 65 testes Node no total, E2E `frontend/e2e/p10-1-25/check.py` (64 verificações, desktop+iPhone, claro+escuro), lint+build. Evidências em `docs/brain/p10-1-25-evidencias/`.
- **Detalhes, decisões, limitações e rollback:** `docs/brain/P10_1_25_HOME_MODOS.md`.

## Publicação rc39 — P10.1.27.3 (v2) + P10.1.25 parte A
- **Publicados na `v0.2.0-rc39`** (canal Teste, pré-lançamento) em 2026-12-26: commit da master `e55992c`, merges `8ebcfa4` (P10.1.27.3, ponta `c39aef9`) e `ebe6dc0` (P10.1.25-A, ponta `2a9f7f5`). Dry-run `51872433162`; run da tag `51875854268` (Intel reexecutado após travar no Homebrew). Release: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc39. Detalhes, testes, concorrência do `MENSAGENS.md`, SHA256, assinatura e rollback: `RC39_INTEGRACAO.md`.
- **P10.1.25 parte B: pendente** (comandos naturais e voz; preferência de abertura sincronizada pelo servidor). **P10.1.30** (catálogo de modelos): **em andamento, fora da rc39**.
- **Releases que faltavam no controle:** `v0.2.0-rc37` — tag `1132ecf` sobre `22e6b5d` (P10.1.26.1, envio com várias janelas), 2026-12-24; `v0.2.0-rc38` — tag `15d7fe8` sobre `fdc46cc` (P10.1.13.5, HTTPS e microfone), 2026-12-24.
- **Homologação pendente:** app instalado, iPhone/PWA e Claude real.

## P10.1.30 — Catálogo dinâmico de modelos Claude
- **Data:** 2026-12-25 · **Branch:** `feat/p10.1.30-modelos-dinamicos` (worktree `orbita-wt-p10130`, sobre a master `8038101`) · Prompt integral: `prompts/P10.1.30.prompt.md`. Relatório: `P10_1_30_MODELOS_DINAMICOS.md`
- **Causa:** o seletor lia lista fixa no código; a consulta dinâmica só existia para chave de API (o Órbita usa assinatura). Opus/Sonnet 5.6 e Fable 5.2 não estavam na lista.
- **Mudança:** `cw/model_catalog.py` + `_probe_cli_models` (pedido `initialize` do próprio Claude Code, sem inferência), cache persistente, backoff, `POST /api/models/refresh`, ID personalizado validado, erro acionável "não suportado… Motor Claude", aviso de versão mínima (5.6 ≥ 2.1.354, doc oficial). Padrão e abas antigas intactos.
- **Pendências:** acesso real da conta ao 5.6 só se prova com uso (roteiro de 3 passos no relatório). **Publicado na rc40** (ver "Publicação rc40" abaixo).

## Órbita — P10.1.32 · Sugestão de encerramento de sessões concluídas
- **Branch** `feat/p10.1.32-encerrar-sessoes` (sobre a master `8038101`/rc38; **integrado na rc40**, junto da P10.1.33). Doc: `P10_1_32_ENCERRAR_SESSOES.md`.
- O que muda: o Órbita **sugere** (nunca fecha sozinho) fechar a aba de uma execução quando todos os critérios valem (conclusão `done`, relatório completo no Brain, sem tarefa em segundo plano, sem autorização/pergunta pendente, sem atividade depois da conclusão) e não há alterações não commitadas (`git status --porcelain`, uma vez por execução; não-Git/falha → aviso "alterações não verificáveis"). Fechar = mecanismo existente de fechar aba (só aquela aba, reabrível com resume); conversa, relatório, anexos, vínculo e estado do prompt não mudam.
- "Manter aberta" é persistente por execução; atividade nova retira a sugestão; lote com confirmação; preferência *Sugerir* (padrão) / *Manual*. Origem do "aba missing": aba fechada sem snapshot reabrível; agora «Sessão encerrada · Reabrir».
- Não confundir com **Encerrar prompt** (P10.1.24), que altera o estado do prompt.

## Órbita — P10.1.33 · Estado real e recuperação de sessões dos prompts
- **Branch** `feat/p10.1.33-estado-sessoes` (sobre a P10.1.32; **integrado e publicado na rc40**). Doc: `P10_1_33_ESTADO_SESSOES.md`.
- Uma **fonte única** de estado (`session_state.derive`) para cartão, painel, inventário e Brain: Executando · Aguardando resposta · Parado · **Interrompido · recuperável** · Concluído com relatório (evento terminal **e** relatório) · Excluído · Desconhecido. "aba missing" deixou de ser estado visível; `outcome=unknown` não aparece mais como "concluído" no inventário.
- Vínculo projeto/prompt/execução/aba/sessão gravado em disco (migração 13, backup automático); o ID da sessão é gravado quando o Claude o emite; reconciliação ao abrir e por evento (limitada); retomada manual religa a **mesma** execução.
- Ações **Retomar sessão** (resume, sem reenviar) e **Recuperar relatório** (da transcrição local, "pode estar incompleto"); consulta `exec` do Brain (só do próprio projeto, redigida); exclusão de prompt com "manter/encerrar sessão".
## P10.1.34 — Erro interno no Brain e reinício de sessão
- **Data:** 2026-12-25 · **Branch:** `fix/p10.1.34-brain-erro-sessao` (worktree `orbita-wt-p10134`, sobre a master `e55992c`, rc39) · **Status:** implementado e validado; **integrado e publicado na rc40** (migração renumerada para 14).
- **Escopo entregue:** diagnóstico seguro do "Erro interno (ValueError)" (código `BRN-…`, log com traceback redigido, "Copiar diagnóstico"), contexto opcional que degrada sem derrubar a análise do relatório, "Reiniciar sessão do Brain" sem perda (atômico, idempotente, isolado) e sugestão após falhas repetidas.
- **Não provado:** a linha exata do `ValueError` real (o log não tinha traceback). **Detalhes, testes, limitações e rollback:** `docs/brain/P10_1_34_BRAIN_ERRO_SESSAO.md`.

## Órbita — P10.1.35 · Enviar ao Brain a partir da aba técnica
- **Branch** `feat/p10.1.35-enviar-ao-brain` (sobre a master `51228b5`/rc40; **não integrada**). Doc: `P10_1_35_ENVIAR_AO_BRAIN.md`.
- Ação **«Enviar ao Brain»** no cabeçalho/menu ⋯ da aba, em cada resposta do Claude e no trecho selecionado (desktop e mobile), com **prévia editável**, origem e destino visíveis, redação de segredos e conteúdo como dado não confiável. Só texto de resposta do Claude (lido no servidor); nunca raciocínio, argumentos de ferramenta ou saída de comando.
- **Aba de prompt:** vincula o relatório à **execução** (IDs persistentes) pelo fluxo de retorno existente (`report_state`); «Concluído com relatório» **só** com evidência (resposta final, aba ociosa); trecho parcial é marcado parcial e **não conclui**. **Aba sem vínculo:** «Resultado recebido» no Brain do projeto da pasta (editável), com origem; análise só com confirmação. Idempotente; mesmo conteúdo pede confirmação. Nada é executado, aprovado ou analisado sozinho. Migração 15 (`received_results`).

## Publicação rc40 — P10.1.30 + P10.1.32/33 + P10.1.34 + porta/loopback
- **Publicados na `v0.2.0-rc40`** (canal Teste, pré-lançamento): tag `v0.2.0-rc40` no commit da master `4729d0b`, merges `d6673d1`, `45c66ba`, `98662cf` e `6476053`; dry-run `51944177577`; run da tag `51952242427`; https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc40. Detalhes, conflitos, renumeração das migrações (13 = P10.1.33, **14 = P10.1.34**), teste v12→v14, decisão sobre a porta/loopback, SHA256, assinatura e rollback: `RC40_INTEGRACAO.md`.
- **Publicados na rc40:** P10.1.30 (catálogo dinâmico de modelos), P10.1.32 (sugestão de encerramento de sessões), P10.1.33 (estado real e recuperação de sessões), P10.1.34 (erro interno no Brain + reiniciar sessão), porta/loopback (Windows).
- **Pendentes:** P10.1.32.1 (fechamento automático), P10.1.35 (Enviar ao Brain), P10.1.36 (barra lateral por modo), P10.1.25 parte B (comandos naturais e voz) e P10.1.20.2 (fila com dependências).
- **Homologação pendente:** app instalado, iPhone/PWA e Claude real. `p10112_e2e.py` etapa 6 já falha na master pura `c7f0000` (anterior à rc40).

## P10.1.36 — Barra lateral por modo (branch `feat/p10.1.36-sidebar-por-modo`, não integrada)
- **Feito (só front):** cada modo (Início, Abas, Brain) tem a sua barra lateral; cabeçalho (logo, alternador) e rodapé (Configurações, Menu, tema, celular) são comuns. **Início:** atalhos, pendências gerais clicáveis (aguardando você, relatórios aguardando análise, interrompidas · recuperáveis, **«N sessões concluídas podem ser fechadas»** com o lote do P10.1.32 e confirmação, mensagens aguardando resposta), recentes e aviso de atualização, com estado "Nada pendente". **Abas:** só abas. **Brain:** só Brains, com indicadores, e o bloco do Brain selecionado. Recolhida e gaveta do celular seguem o modo. Configurações mantém o modo de origem (`state.uiMode`).
- **Sem backend novo, sem polling novo:** as pendências reaproveitam `prompts/runs`, `session-wrap` e `mensagens` (uma leitura por Brain, com cache, depois por evento).
- **Desvio:** não existem várias conversas por Brain (há uma conversa permanente); a barra mostra "Conversa permanente" e "Nova sessão do Brain…" (leva à aba Sessão). Detalhes, tabela de destino, testes, desempenho, limitações e rollback: `P10_1_36_SIDEBAR_POR_MODO.md`.
- **Não verificado:** app instalado, iPhone/PWA, teclado virtual real, Claude real. Scripts `scripts/p10*_e2e.py` (servidor real) assumem a barra antiga e não foram atualizados.

## Integrador rc41
- **Data:** 2026-12-27 · **Branch:** `integ/rc41` (worktree `orbita-wt-rc41`, sobre a master `51228b5`) · Integra P10.1.37, P10.1.35 e P10.1.36 (a 37 e a 35 deixam de estar "não integradas"). Relatório: `RC41_INTEGRACAO.md`. Publicação no canal Teste conforme a política permanente; homologação do usuário pendente.

## Publicação rc42
- **Data:** 2026-12-28 · **Branch:** `integ/rc42` (worktree `orbita-wt-rc42`, sobre a master `777d52f`) · Integra o P10.1.38 (deixa de estar "não integrado"); publicado no canal Teste como 0.2.0-rc42 conforme a política permanente. Relatório: `RC42_INTEGRACAO.md`. Homologação do usuário pendente.

## Publicação rc44
- **Data:** 2026-12-30 · **Branch:** `integ/rc44` (worktree `orbita-wt-rc44`, sobre a master `22155a3`) · Integra P10.1.43, P10.1.44 e P10.1.46 (deixam de estar "não integrados"); publicado no canal Teste como 0.2.0-rc44 conforme a política permanente. Relatório: `RC44_INTEGRACAO.md`. Homologação do usuário pendente.
