# P10.1.12 — Execução integrada, acompanhamento ao vivo e retorno de relatórios ao Brain

Branch `p10.1.12-brain-execution-loop` (a partir da master `dc6ad09`, rc28). Versão preparada: `0.2.0-rc29`. O Brain continua planejador (sem ferramentas); o Claude Code continua executor (aba normal, mesmo `/api/open` + `/api/send`). **Não existe segundo executor.**

## 1. Diagnóstico: por que o botão de devolver o resultado não aparecia

Causas **comprovadas por leitura do código e reproduzidas com dados sintéticos** (execução simulada pelo `run_send` real):

1. **A única ação "Enviar relatório ao Brain" ficava na aba Prompts** (`ObrainPrompts.jsx`), dentro da lista de execuções do prompt. O bloco do prompt na conversa (`PromptDraftBlock`) não recebia as execuções e a aba técnica não tinha nenhuma ação. Quem executava pela conversa era levado à aba técnica e não via mais o caminho.
2. **O botão só existia com `run.state === 'sent'`.** O servidor nunca registrava o fim da execução: `prompt_runs` ficava em `sent` para sempre (ou em `opened` se `exec/sent` não chegasse, p. ex. envio com retentativa interrompida), sem desfecho, sem relatório e sem duração.
3. **O relatório era "a última resposta da aba"** lida do histórico no momento do clique, não a resposta final do executor; execuções canceladas/falhas/desconhecidas não tinham caminho nenhum.
4. Reinício do Órbita: o `RunTracker` é em memória; o estado final se perdia e nada reconciliava a execução.

*Hipótese não comprovada:* falhas pontuais de rede entre o envio e `exec/sent` (deixam a execução em `opened`) — o código as tornava invisíveis; agora o desfecho vem do executor e não depende de `exec/sent`.

## 2. Arquitetura (reaproveitada e acrescentada)

* Reaproveitado: `prompt_runs`, `/api/open`, `/api/send` (`msg_id` = id da execução), `RunTracker`/`msg_state` (SSE), `/api/runs`, `/api/exec/cancel`, `UpdateGate`, controle de permissões da aba, `start_run` do Brain, redação de segredos (`access.redact`).
* **Gancho do executor** (`claude_web._obrain_exec_done`, chamado no `finally` de `_run_send_locked`): quando o `msg_id` é o de uma execução do Brain (`run_<16 hex>`), grava o desfecho real (`done|failed|cancelled|unknown`), duração, modelo, nº de ferramentas e o **relatório final**. A resposta final vem de `ResultMessage.result` (metadado do executor, `source=result_message`, completo). Sem ele, usa o último trecho do assistente (`last_assistant_text`) e marca **incompleto**; sem texto algum, **não fabrica relatório**.
* **`cw/obrain/exec_loop.py`** (mixin do `BrainService`): máquina de estados do relatório com comparação-e-troca atômica no SQLite, fila durável, preferência, reconciliação.
* Frontend: `execStore.js` (espelho por evento SSE `obrain/exec_update` + reconciliação ao reconectar/voltar à janela; **sem polling por prompt**), `execState.js` (estado derivado, testado), `ExecRunPanel.jsx` (painel + relatório), `ExecTabBanner.jsx` (faixa "Voltar ao Brain" na aba técnica), `PendingResults` (resultados aguardando confirmação no fim da conversa, em ordem de chegada).
* O acompanhamento **não chama o Brain** e não gera chamadas extras: a saída vem da própria aba (itens já armazenados/paginados no servidor); o painel mostra no máximo 60 eventos.

## 3. Estados

Execução (derivado: desfecho persistido > evento ao vivo > aba): Aguardando · Iniciando · Executando · Aguardando ferramenta · Aguardando autorização · Interrompendo · **Processo concluído** · Falhou · Cancelado · Interrompido/desconhecido · (Conexão perdida — verificando). Não há porcentagem. "Concluído" é do **processo**; sucesso funcional é decisão do usuário/Brain (a mensagem ao Brain diz isso explicitamente).

Relatório (`report_state`): `none → available | pending_review → queued → forwarding → forwarded → analyzed`, e `dismissed` (reversível: o retorno manual continua possível). Estados separados na interface: disponível, aguardando confirmação, na fila, encaminhado, analisado.

## 4. Preferências e modos

* **Retorno automático de relatórios** (Configurações → Órbita Brain, e no diálogo de execução, por tentativa, com "Salvar como minha preferência"): **Manual** (padrão para instalações existentes) ou **Automático com revisão** (ao concluir com relatório completo o resultado aparece na conversa; **Confirmar e analisar** envia ao Brain **uma única vez**; também editar/dispensar).
* **Analisar automaticamente, sem confirmação**: opção separada, **desligada por padrão**, só com "Automático com revisão", explica que consome uma interação adicional do Brain. Nunca dispara para falha, cancelamento, desconhecido ou relatório incompleto.
* Edição: o original é preservado (`report_text`), a versão editada vai em `report_edited` e é identificada; após o envio a versão enviada não muda.
* Falha/cancelamento/interrupção: estado fiel, resultado parcial disponível (marcado incompleto), nunca "sucesso", nunca gera novo prompt.
* Brain respondendo: o relatório fica `queued` (FIFO, durável em SQLite) e é enviado quando a resposta termina (ou ao listar após reinício). Depois da resposta do Brain → `analyzed`. Se a resposta do Brain falhar, o relatório fica `forwarded` (entregue, sem análise).

## 5. Persistência, migração, compatibilidade e rollback

* Migração **v8** (transacional, com backup automático `backups/pre-migracao/brain-v7-*.sqlite3`): só **acrescenta** colunas a `prompt_runs` (+ índice). Dados v7 intactos (testado com execução antiga).
* Nunca reexecuta: execução sem desfecho criada antes deste processo vira `unknown` na primeira consulta; um desfecho concreto tardio corrige `unknown`.
* **Rollback:** a rc28 recusa banco v8 (`db_too_new`). Para voltar: reinstalar rc28 e restaurar `brain-v7-*.sqlite3` (perde apenas desfechos/relatórios gravados na v8; o banco v8 deve ser preservado antes). Nenhuma perda silenciosa: nada é apagado.
* Metadados sanitizados (início, fim, duração, modelo, projeto, tentativa) ficam em `prompt_runs` para o futuro P14; **sem dashboard**, sem confundir duração de agente com horas humanas.

## 6. Segurança

Rotas novas: autenticação + administrador + mesma origem nas mutações; a execução precisa pertencer a projeto permitido (403 caso contrário); o relatório vai ao Brain **do projeto de origem** (`project_key` da execução, nunca por nome); idempotência por `client_msg_id` determinístico + CAS; relatório é dado cercado (cerca maior que qualquer cerca interna), segredos mascarados (`access.redact`), Markdown sem HTML cru e sem imagens (XSS); ferramentas aparecem só pelo nome (comandos/argumentos não são exibidos); permissões nunca são aprovadas automaticamente (o painel só abre a aba técnica). Sem API paga, sem mudança de autenticação, sem ferramentas/shell para o Brain, sem VPS.

## 7. Uso

1. No Brain, **Executar no Claude Code** → escolha o retorno (Manual / Automático com revisão) → o usuário **permanece no Brain**; a aba técnica (nome = identificador) é criada normalmente.
2. Acompanhe no bloco do prompt (Detalhes expande a saída visível; Cancelar usa a infraestrutura existente; Abrir aba técnica / Voltar ao Brain).
3. Ao terminar: revise em **Revisar e confirmar**, edite se quiser, **Confirmar e analisar**. No modo Manual use **Ver relatório → Enviar ao Brain** (também na aba Prompts, depois de reconectar).

## 8. Limitações

* Streaming exibido vem dos itens da aba (texto/ferramentas permitidos); não há paginação própria do painel (limite de 60 eventos recentes; histórico completo na aba técnica).
* Execuções anteriores ao P10.1.12 usam a última resposta da aba (marcada incompleta).
* Homologação com motor real, iPhone/macOS e Tailscale **não** feitos (ver relatório de testes abaixo).

## 9. Testes e resultados (números reais)

* **Suíte Python completa:** 1862 passed, 3 skipped, **1 failed** (`test_p1_2_1.py::test_force_kill_so_orfaos_nao_derruba_a_raiz`, teste de árvore de processos do Windows, **não relacionado** a esta entrega): falhou em 2 de 3 execuções completas e passa isolado (`test_p1_2_1.py`: 40 passed). Rodada anterior da suíte completa: 1853 passed / 3 skipped / 0 failed. Baseline relatada: 1831/3. Novos: 34 testes (`test_p10_1_12_exec_loop.py` 22, `test_p10_1_12_integration.py` 8 com o `run_send` real e cliente Claude falso, + 4 HTTP/gancho). Testes antigos ajustados apenas para a versão do esquema (v7→v8).
* **Node:** `execState.test.mjs` ok. **Lint/build:** limpos (4 avisos de CSS já existiam antes).
* **E2E Playwright** (backend real + executor simulado pelo `run_send` real): **45/45** — execução mantém o Brain, painel/estados, streaming sem comandos de ferramenta, autorização sem aprovação automática, faixa Voltar ao Brain, relatório com Markdown/Unicode/segredo mascarado/XSS inerte, edição preserva original, clique duplo = 1 envio, análise, 2ª janela, reabertura sem reexecutar, cancelamento, falha, modo manual após reconexão, mobile 390 px (sem rolagem horizontal, toque ≥ 40 px, composer preservado). Log: `p10-1-12-evidencias/e2e.log`. Não cobertos: 320/430 px, tema claro/escuro e teclado virtual (não executados nesta rodada).
* **Soak 60 min** (6 agentes + 2 janelas SSE, executor simulado): 945 execuções (737 concluídas, 79 falhas, 129 canceladas), 686 relatórios enviados ao Brain (408 passaram pela fila/ocupado), 259 dispensados, 291 cliques duplos, 153 reconexões SSE. **Invariantes: 0 envios duplicados, 0 execuções presas, 0 desfechos errados, 0 falha marcada como sucesso, 0 relatório duplicado ou no Brain errado, 0 erros internos.** Atraso do loop p50 15 ms / p95 16 ms, máx 1,2 s, 0 travamentos. RSS 137→142 MB (pico 214 MB), 24 threads no fim. `resultado.json` em `p10-1-12-evidencias/`.
* **Achado (não corrigido):** sob carga extrema (centenas de prompts/relatórios no mesmo projeto, 6 agentes sem pausa) as latências de endpoints que usam o SQLite do Brain chegam a segundos (`runs_list` p50 5,5 s / p95 24 s; `prompt_create` p95 6,9 s) com o loop saudável (trabalho em threads/contenção de escrita). **Baseline:** a master, com o mesmo fluxo antigo (sem desfecho), alcançou ~16 execuções/min contra 16/min do novo — vazão equivalente; porém o baseline foi interrompido antes de gravar as latências, então **não há comparação percentil a percentil**. Investigar o custo de `list_prompts`/`prompt_conflicts` e do `UPDATE` por chamada é pendência.
* **SSE:** 12.614 repetições de `msg_state` (o mesmo estado reemitido por bloco de texto, comportamento já existente); o cliente é idempotente.
* **Não feito:** homologação com motor real (consome interações; sem autorização), iPhone/macOS/Tailscale, capturas de tela para cliente (exigem autorização específica).

## 10. Decisões tomadas sem orientação explícita

* "Confirmar e analisar" = o envio ao Brain (uma interação); a "análise automática" apenas remove a confirmação.
* Resultados aguardando confirmação aparecem ao fim da conversa (ordem de chegada), não como mensagem gravada no histórico do Brain.
* Autorização pendente: o painel só abre a aba técnica (nunca aprova).
* `unknown` é marcado uma vez por processo (primeira listagem), por segurança contra reexecução.
