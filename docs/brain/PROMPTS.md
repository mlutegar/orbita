# Índice de desenvolvimento do Órbita (repositório)

**Este é o índice do REPOSITÓRIO** (prompts de desenvolvimento do próprio Órbita). Não confundir com os `PROMPTS.md` **por projeto na base de conhecimento** (`projects/<id>/PROMPTS.md`), que o Brain grava sozinho ao gerar/revisar/enviar cada prompt de um projeto do usuário (`cw/obrain/prompt_register.py`, `register_prompt`) e que nunca vêm para cá.

- Histórico e detalhes: `ORBITA_PROMPT_CONTROL.md` (fonte única; nada aqui o substitui).
- Texto integral de cada prompt: `prompts/<código>.prompt.md`.
- Pendências abertas e backlog: `ORBITA_BACKLOG.md`. Uma linha por prompt; ao integrar, mesclar sem apagar linhas de outras frentes.

| Prompt | Objetivo | Status | Commit | Pendência |
|---|---|---|---|---|
| P10.1.13.2/13.3 | Groq: seção Áudio e transcrição, chave só no `.env` privado, parâmetros reais, arquivos de áudio, cancelamento | integrado na P10.1.29 | `5452204`..`250038b` (origem `7e9ef01`..`3db97f9`) | homologação com Groq real e áudio real (M4A/ffmpeg) |
| P10.1.15 | Auditoria das instruções e funcionalidades do Brain (doc) | integrado na P10.1.29 | `d5d1073` (origem `5d490c8`) | — |
| P10.1.15.1 | Regras operacionais, truncamento explícito, registro `.prompt.md`/`PROMPTS.md` | integrado; registro automático ao gerar corrigido na P10.1.29 | `34b354a`, `e48db4d` (origem `b5731d2`, `f503ca7`) | homologação no app |
| P10.1.15.2 | Central de Evidências e autorização de prints (privada, fora do Git) | integrado na P10.1.29 | `e44f534` (origem `208883e`) | backup privado → P10.1.28; consulta visual → P10.1.15.3 |
| P10.1.20.1 | Orquestração inteligente dos agentes (opt-in, revogável, anti-loop) | integrado na P10.1.29; automático só com o painel aberto | `112b103` (origem `70c2bc7`) | backend independente do painel → P10.1.20.2 |
| P10.1.27 / 27.1 | Central de mensagens do Brain (`MENSAGENS.md`, privada, fora do Git) | integrado na P10.1.29 | `bed088a`, `ec0df0e` (origem `81d04d5e`, `7b5c6dec`) | backup privado → P10.1.28 (absorve P10.1.27.2) |
| P10.1.29 | Integração consolidada do Brain (este índice; registro automático de prompts) | publicado na 0.2.0-rc35 (Teste) | `8604916`, tag `v0.2.0-rc35` | homologação no app instalado (`P10_1_29_INTEGRACAO_rc35.md`) |
| P10.1.20.2 | Orquestração em backend independente do painel aberto | **reservado, não iniciado** | — | definir escopo; sem automação em segundo plano até lá |
| P10.1.15.3 | Consulta visual autorizada de evidências pelo Brain (enviar imagem ao modelo) | **reservado, não iniciado** | — | exige autorização por escopo |
| P10.1.28 | Backup privado (MENSAGENS.md, evidências); absorve P10.1.27.2 | **reservado, não iniciado** | — | sem sincronizar via Git |
| P10.1.26 | Estabilidade crítica: fila e envio (sem “Na fila” silencioso) | publicado na 0.2.0-rc36 (Teste) | `6701dd4`, tag `v0.2.0-rc36` | homologação no app instalado (`P10_1_26_ESTABILIDADE_rc36.md`); fila do servidor ainda drena pelo navegador → P10.1.20.2 |
| P10.1.26.1 | Envio real lento/preso, diagnóstico leve e abrir aba sem resposta (conexões do navegador esgotadas; gravação síncrona no event loop) | implementado e validado com servidor e Chromium reais e executor simulado; publicado na 0.2.0-rc37 (Teste), ver `P10_1_26_1_ENVIO_REAL.md` | `22e6b5d`, tag `v0.2.0-rc37` | homologação no app instalado e com Claude real; pico de CPU de 17:11 sem causa fechada |
| P10.1.13.5 | HTTPS privado (Tailscale Serve) e microfone remoto no Brain e nas abas; botão "Abrir em HTTPS" validado; Serve nunca alterado pelo app | implementado e validado com Chromium/backend reais e proxy TLS simulando o Serve; **não homologado no iPhone/Safari nem com a tailnet real** | branch `feat/p10.1.13.5-https-microfone` | usuário aplica a configuração assistida (`P10_1_13_5_HTTPS_MICROFONE.md`) e testa no iPhone |
| P10.1.27.3 | (v2) Captura de mensagens e acompanhamento de respostas: ciclo de estados, papel, resposta em thread, “Analisar com o Brain”, resumo de pendências, versões, exclusão, backup | **publicado na 0.2.0-rc39 (Teste)**: commit da master `e55992c`, tag `v0.2.0-rc39`, run `51875854268` (dry-run `51872433162`) | merge `8ebcfa4` (ponta `c39aef9`) | homologar com Claude real e no app instalado; restauração guiada → backlog; `RC39_INTEGRACAO.md` |
| P10.1.27.3 (v1) | Captura inteligente de mensagens (instrução reforçada, cartão com registro confirmado, revisão sem duplicar, “Salvar como mensagem”) | implementado na branch `feat/p10.1.27.3-captura-mensagens`, não integrado | HASH | integrar e publicar no Teste (integrador); homologar com IA real |
| P10.1.25 (parte A) | Tela inicial e modos Abas/Brain (Home, alternador, preferência de abertura, links diretos) | **publicado na 0.2.0-rc39 (Teste)**: commit da master `e55992c`, tag `v0.2.0-rc39`, run `51875854268` | merge `ebe6dc0` (ponta `2a9f7f5`) | homologar no iPhone/PWA reais; `P10_1_25_HOME_MODOS.md`, `RC39_INTEGRACAO.md` |
| P10.1.25 (parte B) | Restante do P10.1.25: comandos naturais e voz; sub-IDs P10.1.25.x preservados sem renumerar; preferência de abertura sincronizada pelo servidor | **pendente, não iniciado** | — | ver `ORBITA_BACKLOG.md`; P10.1.21 e P10.1.16 seguem fora |
| P10.1.30 | Catálogo dinâmico de modelos Claude (descoberta pelo `initialize` do CLI, ID personalizado, aviso de versão mínima, sem inferência) | **publicado na 0.2.0-rc40 (Teste)** | merge `d6673d1` (ponta `6114412`) | acesso real da conta ao 5.6 (roteiro manual de 3 passos); `P10_1_30_MODELOS_DINAMICOS.md`, `RC40_INTEGRACAO.md` |


## P10.1.32 — Sugestão de encerramento de sessões concluídas
Prompt de origem: pedido do proprietário (modo Sugerir, sem fechamento automático). Relatório e critérios: `P10_1_32_ENCERRAR_SESSOES.md`. Branch `feat/p10.1.32-encerrar-sessoes`. Próxima candidata livre: **P10.1.33**.

## P10.1.33 — Estado real e recuperação de sessões dos prompts
Prompt de origem: pedido do proprietário (caso real: PC desligou durante a execução; sessão retomada manualmente; cartão "Interrompido / desconhecido" × inventário "concluído | aba missing"). Relatório: `P10_1_33_ESTADO_SESSOES.md`. Branch `feat/p10.1.33-estado-sessoes` (base: P10.1.32). Próxima candidata livre: P10.1.35.
| P10.1.34 | Erro interno no Brain (diagnóstico com código e "Copiar diagnóstico", contexto opcional que degrada) e **Reiniciar sessão do Brain** sem perda de histórico, relatórios ou vínculos | **publicado na 0.2.0-rc40 (Teste)**; causa exata do ValueError real não provada | merge `98662cf` (ponta `eb06b30`; migração renumerada para **14**) | ver `P10_1_34_BRAIN_ERRO_SESSAO.md` |

## Estado após a rc40 (integração `RC40_INTEGRACAO.md`)
| Prompt | Descrição | Estado | Commit/merge | Pendência |
|---|---|---|---|---|
| P10.1.32 | Sugestão de encerramento de sessões concluídas (Sugerir/Manter aberta/lote/Reabrir) | **publicado na 0.2.0-rc40 (Teste)** | incluído no merge `45c66ba` (ponta da P10.1.33 `868a80c`; P10.1.32 `376e075`) | aviso «N sessões concluídas…» só na central de prompts (Home → backlog) |
| P10.1.33 | Estado real e recuperação de sessões dos prompts (migração **13**) | **publicado na 0.2.0-rc40 (Teste)** | merge `45c66ba` | teste com Claude real do cenário de aceite |
| Porta/loopback | `cw/porta.py`: reserva 127.0.0.1 e 0.0.0.0 no Windows (outro programa não sequestra a página da janela) | **publicado na 0.2.0-rc40 (Teste)** | merge `6476053` (ponta `3e976f7`) | homologar a janela/bandeja com porta local diferente no app instalado |
| P10.1.32.1 | Fechamento automático (opcional, com desfazer) | **pendente, não iniciado** | — | exige decisão do proprietário |
| P10.1.35 | Enviar ao Brain | **pendente, não iniciado** | — | — |
| P10.1.36 | Barra lateral por modo (Início \| Abas \| Brain), pendências gerais no Início, lote de sessões concluídas no Início | **implementado e validado na branch `feat/p10.1.36-sidebar-por-modo`; não integrado na master, sem tag/release** | código `570fe06` na branch (ver `P10_1_36_SIDEBAR_POR_MODO.md`) | só front; homologar no app instalado e no iPhone; teclado virtual real; ver desvios (sem "Nova conversa": o Brain tem uma conversa permanente) |
| P10.1.25 (parte B) | Comandos naturais e voz; preferência de abertura sincronizada pelo servidor | **pendente, não iniciado** | — | ver `ORBITA_BACKLOG.md` |
| P10.1.20.2 | Fila com dependências / orquestração em backend independente do painel | **pendente (reservado)** | — | definir escopo |

## P10.1.35 — Enviar ao Brain a partir da aba técnica
Prompt de origem: pedido do proprietário (o usuário copiava e colava relatórios na conversa do Brain, e as execuções ficavam «Interrompido · recuperável» porque o relatório não ficava vinculado à execução). Relatório: `P10_1_35_ENVIAR_AO_BRAIN.md`. Branch `feat/p10.1.35-enviar-ao-brain` (base: master `51228b5`, rc40). Próxima candidata livre: P10.1.37 (a P10.1.36, barra lateral por modo, corre em paralelo).
| P10.1.35 | Enviar ao Brain a partir da aba (resposta/trecho; vínculo com a execução; «Resultado recebido» sem vínculo; redação de segredos; idempotente; migração **15**) | **implementado e validado (não integrado)** | branch `feat/p10.1.35-enviar-ao-brain` | teste com Claude real; homologação no app instalado e no iPhone |

## Órbita — Integrador rc41
Integra P10.1.37 (composer/rolagem), P10.1.35 (Enviar ao Brain, migração 15) e P10.1.36 (barra lateral por modo) em `integ/rc41`; publica `v0.2.0-rc41` no canal Teste se todos os critérios passarem. Relatório: `RC41_INTEGRACAO.md`.

| P10.1.38 | Ordenar a lista de Brains na barra do modo Brain (Ativos primeiro/Recentes/A–Z; `last_used`; «Configurações») | **publicado na rc42** | branch `feat/p10.1.38-ordem-brains` (`d40cf6c`) → merge `34f3347` em `integ/rc42` | homologação no app instalado e no iPhone |

## Órbita — Publicação rc42
Integra P10.1.38 em `integ/rc42`, valida (suíte completa, teste de `last_used`, Node, E2E) e publica `v0.2.0-rc42` no canal Teste pela política permanente. Relatório: `RC42_INTEGRACAO.md`.

## Órbita — Integrador rc44
Integra P10.1.43, P10.1.44 e P10.1.46 em `integ/rc44`, valida com testes direcionados e publica `v0.2.0-rc44` no canal Teste. Relatório: `RC44_INTEGRACAO.md`.
