# P10.1.45 — não concluir nem fechar sessão com trabalho pendente

## Diagnóstico

### Comprovado
- **Relatório intermediário (P15, P23, P24 #2).** `_claude_handle_msg` guardava o `ResultMessage` e `_obrain_exec_done` gravava o desfecho `done` no fim do **primeiro turno**. O turno automático que vem depois do `task_notification` passava por `_idle_listen`, que **nunca** chamava `_obrain_exec_done`; e `finalize_prompt_run` faz o primeiro desfecho concreto vencer. Nos registros locais, `run_39e7aea5…` (P24) terminou com "…a suíte ainda está rodando" às 14:31:08, o mesmo instante em que o diário mostra `bg_running=1`. Reproduzido com motor simulado na origin/master (rc43): depois da resposta final, o relatório continuava "Aguardo a suíte…".
- **P27 #1 (`run_5765d6cd612b4790`).** Criada às 18:04:59 e parada em `state=prepared`, sem `tab_key`, sem sessão e sem `run_msg_id`: o fluxo parou **entre `POST prompts/exec` e `POST prompts/exec/opened`**, etapa que só o navegador executa (abrir a aba e confirmar). Nenhum erro foi registrado porque o servidor não tinha prazo para essa etapa nem registrava a falha dela.
- **"Iniciando" × "Preparado · não enviado".** `execState.deriveExecState` convertia `run.state` `prepared`/`opened` em `starting`, ignorando o estado do servidor; o inventário usa `session_state.derive`.
- **Envio que falha depois do aceite** (`no_client`, `wake_failed`, preflight): `_run_state(..., 'failed')` mudava só a mensagem, não a execução, que ficava `sent` sem desfecho. E `sendWithRetry` sem confirmação não chamava `exec/fail`.

### Não comprovado (inferência)
- **Por que o navegador não concluiu o P27 #1:** o disparo foi do iPhone por Tailscale; a hipótese é o Safari suspender/recarregar a página, ou a rede cair, no meio da abertura. Não há log do cliente.
- **Quem fechou a sessão do "outro projeto":** os registros não permitem apontar. O fechamento de aba não era registrado no log, e nenhuma aba fechada com tarefa aberta termina sem relatório. Há evidência de **reinícios do Órbita** no meio de trabalho em andamento, inclusive suítes em execução (26/12 01:35 e 22:19, 27/12 21:46, com o aviso "O Órbita reiniciou durante uma execução" nas transcrições) e de três execuções que terminaram por falha de rede (28/12 15:16–15:20). Agora todo fechamento grava `fechando aba … (trabalho pendente: sim/não)`.
- **P18 "falhou antes de abrir a aba":** os registros de P18 ainda no banco têm aba e terminaram de outra forma; não dá para identificar a ocorrência citada.

## Regras

**Conclusão real** exige: fim de turno, nenhuma tarefa em segundo plano ativa na aba, nenhuma notificação pendente e nenhuma autorização/pergunta pendente. Se o turno viu qualquer tarefa em segundo plano, a escuta pós-turno espera a reação do agente por uma carência (30 s, `ORBITA_WORK_GRACE_S`) antes de concluir.

| Estado | Quando |
|---|---|
| Aguardando tarefa em segundo plano (`waiting_bg`) | turno encerrado com trabalho pendente; mostra a tarefa |
| Interrompido · incompleto | processo morto, Órbita reiniciado ou aba fechada com trabalho pendente; oferece "Retomar sessão" |
| Falhou antes de começar | não enviada no prazo ou recusada antes de o executor iniciar; mostra a causa, "Tentar de novo" e "Ver detalhes" |
| Preparado · não enviado | dentro do prazo (sem cronômetro, nunca "Iniciando") |

**Relatório.** É sempre a última resposta final. Se a sessão continuar depois de uma captura (turno automático), a nova resposta substitui a anterior, que fica em `report_versions` como "substituída"; o Brain mostra "relatório atualizado" uma vez por conteúdo e **não reanalisa sozinho**. Conversa manual depois da conclusão não altera o relatório. Continuação enviada durante a espera: a execução anterior fica com o que tinha, marcada incompleta.

**Fechamento e suspensão.** Sugestão de encerramento, "Fechar concluídas" e suspensão por ociosidade nunca agem com trabalho pendente. `POST /api/close` responde `409 work_pending` sem `force: true`; a interface pede confirmação.

**Envio com prazo.** 45 s (`send_deadline_seconds` na configuração, 10–600, ou `ORBITA_SEND_DEADLINE_S`) a partir da última mudança de estado. Mensagem já recebida pelo servidor conta como enviada. Só execuções criadas pelo processo atual são avaliadas; as antigas não são reclassificadas. "Tentar de novo" (`POST prompts/exec/retry`) cria no máximo uma execução ativa por prompt e reaproveita a aba preparada se ela estiver livre.

**Execuções antigas.** Nada é reclassificado. "Recuperar relatório" aparece também nas concluídas e usa a última resposta final da transcrição daquela execução.

## Limitações
- Tarefa que não termina sozinha (servidor de desenvolvimento deixado em segundo plano) mantém a execução em "Aguardando" até ser parada na barra "Em segundo plano".
- Só o que o SDK anuncia como tarefa (`task_started`) conta. Processo solto com `&`/`nohup` e agendamentos do próprio CLI não são vistos.
- Reação que chegue depois da carência só é lida no próximo envio (comportamento anterior).
- Sessão retomada depois de "Interrompido" volta ao fluxo normal de desfecho.

## Testes
- `test_p10_1_45_conclusao_real.py` (motor simulado).
- `scripts/p10145_server.py` + `scripts/p10145_e2e.py` (duas janelas, uma 390×844).

## Migração e rollback
Banco do Brain **v16 → v17**: colunas `prompt_runs.pending_task` e `report_updated_at`, tabela `report_versions`. A cópia `backups/pre-migracao/brain-v16-*` é criada antes. Um Órbita anterior **recusa** o banco v17 (`db_too_new`): para voltar, instale a versão anterior com o Órbita fechado e restaure essa cópia como `orbita_brain/brain.sqlite3` (o que foi registrado no Brain depois da atualização se perde).
