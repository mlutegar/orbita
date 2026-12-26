# P10.1.32 — Sugestão de encerramento de sessões concluídas

**Branch:** `feat/p10.1.32-encerrar-sessoes` (worktree `orbita-wt-p10132`, sobre a master `8038101` = rc38). **Sem merge, tag, release ou deploy** (integração posterior, junto com P10.1.30 e porta/loopback).
Prompt integral: `prompts/P10.1.32.prompt.md` (a registrar pelo integrador, se desejado).

## O que é
O Brain gera prompts, cada execução abre uma aba técnica (P10.1.12). Com vários em paralelo as abas concluídas se acumulam. O Órbita agora **sugere** fechar a sessão que cumpriu a função. **Nunca fecha sozinho**: só um clique do usuário fecha. Modo padrão: *Sugerir*. Não existe modo automático nesta entrega (backlog: P10.1.32.1).

## Diagnóstico do "aba missing" [C — lido no código e reproduzido em teste]
- O texto vinha de `OrchestrationPanel.jsx` (`aba {tab.state}`) e de `orch_brain_block` (contexto do Brain), alimentados por `_obrain_tab_state` (`claude_web.py`): `open` se a chave está em `S.paths`; `closed` se está em `S.closed_tabs`; **senão `missing`**.
- `missing` aparece quando a aba foi fechada **sem registro reabrível**: `_snapshot_closed_tab` não grava snapshot de aba sem mensagem de usuário e sem sessão do SDK (só com `force=True`), ou o registro foi excluído em definitivo. A interface mostrava a palavra crua "missing" mesmo quando o estado era o legítimo "fechada".
- Correção: (1) rótulo novo `Sessão encerrada · Reabrir` para `closed` e "aba sem registro para reabrir" para `missing`; (2) o fechamento da sugestão **força o snapshot**, então uma sessão fechada por aqui nunca vira `missing`; (3) `_close_tab_state` ficou idempotente (fechar uma aba já fechada não apaga mais o transcript em memória).
- Limite [C]: abas vazias fechadas à mão por outros caminhos continuam sem registro (comportamento antigo, intencional para não poluir o histórico).

## Critérios (todos) e bloqueios — `cw/obrain/session_wrap.py`
| # | Critério | Sinal (local, sem modelo) |
|---|---|---|
| 1 | Evento terminal de **conclusão** | `prompt_runs.outcome == "done"` (falha/cancelamento/interrupção/`unknown` bloqueiam) |
| 2 | Relatório final capturado e completo no Brain | `report_text` presente, `report_complete`, e `report_state` fora de `queued/forwarding` (em trânsito) |
| 3 | Sem tarefa em segundo plano | `BG.active(key)` |
| 4 | Sem autorização nativa/pergunta pendente | `S.pending_info` da aba; e pergunta do agente sem resposta (`life == "question"` do inventário) |
| 5 | Sem atividade nova depois da conclusão | aba não ocupada (`S.busy`) e `last_activity` (última mensagem enviada: `session_meta.last_active` e `RUNS`) ≤ `finished_at` + 2 s |

Bloqueio adicional: **alterações não commitadas** — `git status --porcelain` somente leitura, timeout 6 s, **uma vez por execução** (cache em memória; só roda quando todos os outros critérios já passaram; sem polling). Não é repositório / git ausente / erro / timeout → **sugere com o aviso "alterações não verificáveis"**. Se houver alterações, a faixa mostra o motivo e "Verificar de novo" (ação explícita do usuário).
A sugestão só vale para a execução **mais recente da aba** (original ou continuação) e só enquanto a aba está aberta.

## Fluxo
1. Backend `GET /api/obrain/session-wrap?project=` calcula os itens (`eligible`, `suggest`, `blockers`, `warn`, `git`). Modo *Manual* devolve lista vazia.
2. Interface (`SessionWrap.jsx`, `wrapStore.js`): faixa compacta **"Função concluída — fechar sessão?"** com **Fechar** e **Manter aberta** (a) no bloco do prompt (`ExecRunPanel`) e (b) na aba técnica (`ExecTabBanner`); lote discreto **"N sessões concluídas podem ser fechadas"** (N ≥ 2) na central de prompts, com lista e confirmação; **"Sessão encerrada · Reabrir"** no bloco do prompt e no inventário.
3. Atualização por evento (exec_update, reconexão, aba aberta/fechada, janela visível) — sem polling. Aba que volta a ocupar/pedir autorização esconde a sugestão na hora (cliente) e o servidor revalida.
4. **Fechar** → `POST /session-wrap/close {project, run_ids}`: o backend **reavalia cada execução agora** (não confia na tela), e fecha pelo **mecanismo existente** `_close_tab_state(key, force_snapshot=True)`: encerra só o cliente daquela aba (nunca por nome de processo), remove a aba, mantém o snapshot em "Abas fechadas" com `session_id` (resume). Não toca em conversa, relatório, anexos, vínculo nem estado do prompt (não é o "Encerrar prompt" do P10.1.24).
5. **Idempotência entre janelas:** trava por aba (`_wrap_closing`) + `_close_tab_state` idempotente: N cliques simultâneos → 1 fechamento; os demais voltam `already_closed`.
6. **Manter aberta** → `POST /session-wrap/dismiss`, gravado no banco do Brain (`user_instructions`, escopo `wrap`, por execução): persistente; uma nova execução volta a poder sugerir.
7. **Reabrir** → `useClosedTabs().reopen(key)` → `/api/closed/reopen` (resume da mesma sessão do Claude). Não reenvia o prompt nem cria execução.

## Preferência
Configurações → Órbita Brain → **Sessões concluídas**: *Sugerir fechamento* (padrão) ou *Manual*. Persistida no `config.json` do Brain (`session_wrap.mode`), como as demais preferências pessoais do Brain — o Órbita tem um proprietário por instalação, portanto "por usuário" = por instalação [C]. Rotas: `GET/POST /api/obrain/session-wrap/pref`.

## Arquivos
Novos: `cw/obrain/session_wrap.py`, `frontend/src/components/obrain/{SessionWrap.jsx,wrapStore.js}`, `test_p10_1_32_encerrar_sessoes.py`, `frontend/e2e/p10-1-32/`, este documento.
Alterados: `claude_web.py` (`_obrain_tab_signals`, `_obrain_close_tab`, idempotência de `_close_tab_state`, 2 argumentos em `build_routes`), `cw/obrain/routes.py`, `cw/obrain/service.py` (mixin), `ExecRunPanel.jsx`, `ExecTabBanner.jsx`, `OrchestrationPanel.jsx`, `ObrainPrompts.jsx`, `ObrainSettings.jsx`, `obrain.css` (bloco no fim).
Sem migration de banco. Nenhum executor, fila, envio ou autenticação foi alterado.

## Testes
- `test_p10_1_32_encerrar_sessoes.py` — **29 testes** (service + HTTP + servidor real com abas simuladas): matriz com cada critério falhando isoladamente (falha, cancelado, interrompido, rodando, sem relatório, relatório incompleto, em trânsito, tarefa em segundo plano, autorização/pergunta pendente, ocupada, atividade após conclusão, pergunta do agente), git limpo/sujo (1 execução do git; reverificação explícita)/não-Git/erro/timeout, "Manter aberta" persistente e por execução, preferência (sem modo automático), fechamento só do elegível e revalidado no servidor, idempotência com 3 fechamentos concorrentes, fechar→`closed` (não `missing`)→reabrir com resume sem reenviar, aba sem conversa fechada pelo fluxo da sugestão continua reabrível.
- E2E de navegador `frontend/e2e/p10-1-32/check.py`: componentes reais num harness com API simulada; desktop+mobile × claro+escuro (faixa na aba, bloco do prompt, lote com confirmação, sessão encerrada, inventário, configuração); capturas em `p10-1-32-evidencias/`.

## Limitações
- A faixa **dentro da aba técnica** depende de o cliente conhecer a execução (`execStore`, carregado ao abrir o Brain/continuação); após recarregar a página ela só aparece depois que o Brain do projeto é aberto uma vez. É a mesma limitação do banner "Voltar ao Brain" (P10.1.12).
- O lote aparece na central de prompts do projeto. A integração com a **Home** (P10.1.25-A) depende da rc39 estar na master: ver "Integração".
- Detecção de pergunta do agente usa a heurística existente (`detect_question`); "atividade" considera mensagens enviadas à aba (não digitação no terminal).
- "Por usuário" = por instalação (um proprietário).
- Não homologado com Claude real nem iPhone/macOS; executor simulado.

## Integração (para o integrador)
Conflitos prováveis: `frontend/src/components/obrain/obrain.css` (bloco no fim; a rc39 também altera), `ObrainSettings.jsx`, `claude_web.py` (junto a `_obrain_tab_state`/`build_routes`; porta/loopback mexe em outro trecho), `docs/brain/PROMPTS.md` (P10.1.30), `static/index.html` (artefato de build — **não** foi commitado aqui; reconstruir na integração). P10.1.30 (modelos) não toca nos arquivos Python do Brain.

## Rollback
`git revert` dos commits do P10.1.32 (sem migration). Resíduos inofensivos: `session_wrap` no `config.json` e linhas `scope='wrap'` em `user_instructions`. O fechamento só usa o fluxo existente: abas fechadas continuam reabríveis por "Abas fechadas".

## Dry-run oficial dos instaladores
`gh workflow run release.yml --ref feat/p10.1.32-encerrar-sessoes` no commit `a7e4e76`: run **51877622649**, conclusão **success** — Windows, macOS ARM64 e macOS Intel (3 jobs executados no CI, só geram artefatos; nada publicado). Não houve instalação nem execução dos instaladores em máquina real.
