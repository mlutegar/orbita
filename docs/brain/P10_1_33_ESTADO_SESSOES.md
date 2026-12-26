# P10.1.33 — Estado real e recuperação de sessões dos prompts

**Branch:** `feat/p10.1.33-estado-sessoes`, criada **a partir de** `feat/p10.1.32-encerrar-sessoes` (`376e075`, já com push), para incorporar o estado "Sessão encerrada". A P10.1.32 está sobre a rc38 (`8038101`); a origin/master já está na **rc39** (`e55992c`, tag `v0.2.0-rc39`), que a integração posterior deve absorver. **Sem merge, tag, release, deploy nem atualização da instalação principal.**

Legenda: **[C]** comprovado (lido no código e/ou reproduzido em teste) · **[H]** hipótese/inferência.

## 1. Diagnóstico
| # | Achado | Tipo |
|---|---|---|
| 1 | O vínculo projeto/prompt/execução **já existia** em `prompt_runs` (SQLite do Brain): projeto, código, revisão, tentativa, `cwd`, `tab_key`, `claude_session_id`, `run_msg_id`. Gravado em 3 passos: `exec_prepare` (antes de abrir aba) → `exec_opened` (aba, **antes de enviar**) → `exec_sent`. | [C] |
| 2 | O **ID da sessão do Claude só era copiado para o banco por preguiça** (`_fill_sid`, ao *listar* execuções na interface). Queda antes de alguém listar = vínculo sem sessão. | [C] |
| 3 | O estado vivo da execução (`RunTracker`/`RUNS`) é **só memória**. No reinício, `reconcile_exec_runs` marcava as órfãs com `outcome='unknown'` (sem motivo, sem tentar achar a sessão). | [C] |
| 4 | **Duas fontes de estado.** Cartão/painel (`execState.js`) lia `outcome` → `unknown` = "Interrompido / desconhecido". O inventário (`orch_inventory._life`) só testava `failed/cancelled`, `prepared`, `outcome is None`; **`outcome='unknown'` caía em "done"** ("concluído"). Reproduzido em `test_unknown_outcome_inventory_is_not_done_regression`. | [C] |
| 5 | **"aba missing"** vem de `_obrain_tab_state`: `open` se a chave está em `S.paths`; `closed` se em `S.closed_tabs`; **senão `missing`**. Após queda do PC, a aba não está em nenhum dos dois (só no `session_meta`). Já tratado na rótulo pela P10.1.32 ("Sessão encerrada · Reabrir"); aqui deixa de ser estado visível. | [C] |
| 6 | **Bug adicional:** `build_routes` fazia `svc.tab_state_fn = tab_state` sobre o *proxy* `_Lazy` (sem `__setattr__`): o serviço real nunca recebia a função e o **contexto do Brain mostrava "aba missing" para todas as abas**. Corrigido por `set_session_env` (chamado também em `_obrain_service()`). | [C] (leitura do código; coberto indiretamente pelo teste de coerência do bloco do Brain) |
| 7 | Retomada manual (resume fora do fluxo): nada religava; a execução ficava "desconhecida" e a sessão retomada, ao concluir, não era registrada (o desfecho só era gravado quando `msg_id` casava `run_<hex16>`). | [C] |
| 8 | Janela entre `/api/send` aceito e `exec/sent`: estado `opened` com processo já rodando. Uma queda ali mostraria "preparado, nada rodou". Tratado em `derive` (sessão/transcrição/atividade ⇒ conta como enviada). | [C] |
| H1 | Em máquina real, parte das abas pode ter sido gravada em `open_tabs` antes da queda e reaparecer aberta no reinício; o resultado é o mesmo ("interrompido", aba aberta ociosa). Não reproduzido com Claude real. | [H] |

## 2. Modelo de estados (fonte única: `cw/obrain/session_state.py::derive`)
| Estado | Rótulo | Quando |
|---|---|---|
| `running` | Executando | aba aberta com processo ativo; ou transcrição mexida há < 90 s sem aba (retomada fora do Órbita) |
| `waiting` | Aguardando resposta | autorização nativa/pergunta pendente |
| `stopped` | Parado | sessão existe, sem processo, sem evento terminal, sem falha (suspensa; ou **retomada e aguardando você**; ou terminou sem relatório) |
| `interrupted` | Interrompido · recuperável | desfecho `unknown`/abrupto com sessão existente (aba, `session_meta` ou transcrição) |
| `completed` | Concluído com relatório | `outcome=done` **e** relatório. Variantes: "· sessão encerrada", "· recuperado (pode estar incompleto)" |
| `deleted` | Excluído | prompt excluído ou sessão encerrada pela exclusão |
| `unknown` | Desconhecido | sem evidência (sem sessão vinculada/achada) |
| extras honestos | Falhou · Cancelado · Preparado (não enviado) | já distinguidos pelo Órbita; não são "concluído" |

Regras: nunca "concluído" sem evento terminal **e** relatório; processo terminado sem relatório = `stopped` com motivo; o motivo da parada vem de `stop_reason` (`orbita_restart`, `process_died`, …). A mesma função alimenta: cartão/painel (`run.real` em `run_view`, listas, eventos `exec_update`), inventário (`item.real`, `life=interrupted`), bloco de contexto do Brain e a consulta `exec`. No cliente, `execState.js` usa `run.real` (atividade ao vivo desta tela tem prioridade).

## 3. Vínculo persistente
SQLite existente, **migração 13** incremental em `prompt_runs`: `stop_reason, last_activity_at, link_source, resumed_at, resume_count, recovered_at`; em `prompts`: `deleted_at, deleted_session`; índices por sessão e aba.
- Gravado antes do processo: projeto, prompt (código+revisão), tentativa, run, `cwd` (prepare) e aba (opened, antes do envio).
- **ID da sessão**: `set_claude_session_id` → `_obrain_link_session` → `session_link_event` (thread, uma vez por aba/sessão) grava assim que o Claude Code emite o ID (init/Result).
- Todas as escritas são transações SQLite (`tx`, `BEGIN IMMEDIATE`); `rebind_run`/`bind_session_to_tab`/`recover_report` são idempotentes.

## 4. Reconciliação (`reconcile_sessions`)
Ao iniciar (tarefa em segundo plano 3 s após o boot, só se o Brain já existe) e por evento (listagem de execuções; ID emitido). Para cada execução sem desfecho concreto: (a) completa o ID pelo registro de abas (`session_meta`/abas fechadas); (b) sem ID: procura a transcrição da pasta do projeto cuja 1ª fala humana é o prompt (≤ 30 arquivos recentes, só o início); (c) se há **outra aba aberta com o mesmo ID** (retomada manual) → `rebind_run` na **mesma execução** (`link_source=manual_resume`); (d) atualiza última atividade pelo `mtime` da transcrição. Limites: ≤ 2,5 s por rodada, mínimo 20 s entre rodadas por projeto, cache de leitura por `(arquivo, mtime, tamanho)`, só o último 512 KB de cada transcrição. A conclusão de uma sessão retomada (`run_for_resumed_tab`) grava desfecho e relatório **na mesma execução**.
Transcrições do Claude Code (`~/.claude/projects`) são abertas **somente para leitura** (`open(...,'rb')`; teste confere hash/mtime inalterados).

## 5. Ações
- **Retomar sessão** (`POST /api/obrain/prompts/runs/resume`): só em `interrupted`/`stopped`; reabre a aba pelo mecanismo existente (`_closed_reopen_core`, extraído de `api_closed_reopen`), `resume` da mesma sessão; **não reenvia o prompt nem cria execução**; trava por execução + aba já aberta ⇒ duplo clique/duas janelas = 1 retomada.
- **Recuperar relatório** (`POST …/recover-report`, `forward` opcional): última resposta final do agente da transcrição (última mensagem; blocos de mesmo `message.id`), redigida; marcada `report_source=transcript_recovered`, `report_complete=0`. Se a transcrição prova término (`stop_reason=end_turn`) o desfecho vira `done` ("Concluído com relatório · recuperado (pode estar incompleto)"); senão continua `interrupted` com relatório parcial. Sem resposta final ⇒ recusa (`no_final_answer`), nunca fabrica. Entrega ao Brain pelo `report_forward` existente (cabeçalho "RECUPERADO da transcrição local").
- Nada é reexecutado automaticamente.

## 6. Consulta do Brain (somente leitura, só do próprio projeto)
Mecanismo existente `orbita-consulta`: nova operação `{"op":"exec","run":"P3"}` (sem `run` = lista). O projeto é sempre o do Brain que perguntou (parâmetros de projeto são ignorados; id/código de outro projeto ⇒ `nao_encontrado`). Devolve estado, última atividade, motivo, ≤ 6 últimas mensagens (320 car.), relatório (≤ 3000), total ≤ 7000 car. Redação de segredos (`access.redact` + cabeçalhos Authorization/Cookie + linhas de `.env`) antes de sair; resultado cercado com a tag de dado não confiável e nota explícita. Sem chamada extra ao modelo. O bloco de inventário do Brain também usa os rótulos reais.

## 7. Exclusão segura
`GET prompts/delete-preview` e `POST prompts/delete {session: keep|close, confirm}`. Padrão **manter a sessão** (continua no histórico de abas); **encerrar também** exige `confirm` (fecha a aba pelo mecanismo existente, reabrível). Marca `deleted_at`; **nunca apaga transcrições, execuções, relatórios nem versões**. Código excluído fica reservado.

## 8. Migração e rollback
Migração 13 com **backup automático** (`<dados>/orbita_brain/backups/pre-migracao/brain-v12-<data>.sqlite3`, API de backup do SQLite) antes de alterar; idempotente (reabrir não migra nem refaz backup). Execuções antigas: `unknown` sem sessão ⇒ **Desconhecido**; `done` com relatório ⇒ Concluído (há evidência); nenhuma vira "concluída" por padrão.
**Rollback:** `git revert` dos commits P10.1.33 **e** restaurar o backup (copiar o arquivo de `pre-migracao` sobre `brain.sqlite3` com o Órbita fechado — testado em `test_migration_rollback_restores_backup`). As colunas novas são aditivas e inofensivas para versões anteriores *somente se* o `user_version` for devolvido a 12 (a versão antiga recusa banco mais novo: `db_too_new`).

## 9. Testes
- `test_p10_1_33_estado_sessoes.py` — **43 testes** (serviço, motor/executor simulados): vínculo antes do início e ID; queda antes do ID / durante streaming / após conclusão / terminado sem relatório; reconciliação (viva, parada, inexistente, retomada manual, conclusão na mesma execução, limites); fonte única em 8 estados + inventário + bloco do Brain; "nunca concluído sem evidência"; recuperar (completa, parcial, sem resposta, idempotente em paralelo, redação, entrega ao Brain correto uma vez); retomar sem reenviar e idempotência; consulta (isolamento entre 2 projetos, segredos plantados, limite, injeção como dado, despacho `orbita-consulta`, sem chamada ao modelo); exclusão (manter/encerrar/confirmar, transcrição intacta); migração v12→v13 com backup, idempotência e rollback; leitura somente leitura; arquivo grande.
- `scripts/p101233_accept.py` + `scripts/p101233_server.py` — **cenário de aceite em instância isolada** (porta 8831, dados/perfil temporários, executor simulado, só PIDs iniciados pelo script): 26 verificações OK (queda forçada → "Interrompido · recuperável" → Retomar → conclusão → relatório no Brain correto, sem vazar para outro → 1 única execução, prompt enviado 1 vez; 2º cenário: recuperar relatório da transcrição).
- `execState.test.mjs` estendido (fonte única no cliente).

## 10. Limitações
- Sem Claude real (não autorizado). Formato de transcrição assumido pelo código atual do Claude Code (`type`, `message.content[]`, `stop_reason`, `message.id`); mudança de formato degrada para "sem resposta final" (nunca inventa).
- Retomada manual **por fora do Órbita** (terminal) só é vista como "ativa fora do Órbita" (mtime < 90 s); o religamento de aba só ocorre quando a sessão é aberta num Órbita.
- Execução que concluiu e cujo `ResultMessage` se perdeu só fica "Concluída" após **Recuperar relatório** (ação do usuário, de propósito).
- Relatório recuperado nunca dispara análise automática (incompleto).
- Código de prompt excluído fica reservado. Excluir com a execução rodando mantém o processo (opção "manter").

## 11. Roteiro manual para o usuário (teste com Claude real — NÃO executado)
1. Em pasta temporária sem dados reais, peça ao Brain um prompt mínimo ("crie um arquivo a.txt com 'oi'") e clique **Executar no Claude Code**.
2. Com o Claude trabalhando, encerre o Órbita à força (Gerenciador de Tarefas, só o `Órbita`/python dele) ou desligue.
3. Reabra o Órbita: o cartão deve mostrar **Interrompido · recuperável** com o motivo; o inventário idem (nunca "concluído"/"aba missing").
4. Clique **Retomar sessão** (não deve reenviar o prompt); depois digite "continue".
5. Ao terminar, o cartão vira **Concluído com relatório** (mesma execução; uma só no histórico) e o relatório aparece para envio ao Brain do projeto.
6. Repita 1–3 e use **Recuperar relatório** em vez de retomar: deve marcar "recuperado (pode estar incompleto)". Máx. ~3 interações.

## 12. Integração (para o integrador)
Conflitos prováveis: `claude_web.py` (`_obrain_*`, `set_claude_session_id`, `api_closed_reopen`), `cw/obrain/{store,routes,orchestration,exec_loop}.py`, `execState.js`, `obrain.css` (sem alteração aqui), `static/index.html` (artefato de build — não commitado). Migração 13 coexiste com P10.1.30 (sem migração de banco) e porta/loopback. Candidata livre seguinte: **P10.1.35** (P10.1.34 já tem worktree `fix/p10.1.34-brain-erro-sessao`).
