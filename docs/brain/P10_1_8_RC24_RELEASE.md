# P10.1.8 — Validação final, integração e publicação da rc24

Consolida **P10.1.6** (anexos multimodais no Brain) e **P10.1.7** (interface unificada, instruções personalizadas, execução integrada de prompts, retorno de relatórios) na versão `0.2.0-rc24`, canal **Teste** (pré-lançamento).

## 1. Estado de partida
Master `97c0e7b` (= rc23, tag `v0.2.0-rc23` → commit `471d3d7`), P10.1.6 `3dea49c` (descendente da master), P10.1.7 `f56066c` (descendente do P10.1.6; 16 commits à frente da master). A rc24 não tinha tag nem release.

## 2. Revisão crítica da execução integrada (achado real)
O P10.1.7 testou a execução com abas **simuladas**. Ao ligar o fluxo ao Claude Code **real** (servidor descartável, `scripts/p1018_real_server.py`), apareceu uma falha que a simulação escondia:

* **Achado:** `/api/open` abre a sessão de forma *lazy*; ao confirmar a aba (`exec/opened`) ela ainda não estava registrada no servidor e a verificação de projeto respondia `wrong_project` (fatal). A trava funcionou como projetada — **nada foi enviado** e a execução ficou `failed` — mas o fluxo real não completava.
* **Correção:** aba ainda não registrada → erro recuperável `tab_not_ready` (409); a execução continua `prepared`; o cliente repete a confirmação por até ~15 s e só então envia. Aba de **outro** projeto continua sendo recusada (`wrong_project`).
* **Rastreio:** `claude_session_id` só existe depois da primeira resposta; passa a ser completado ao listar execuções enviadas e ao encaminhar o relatório (a referência no relatório deixa de mostrar `-` quando o id existir). *Não verificado com o Claude real após a correção* (o orçamento da interação real foi usado; ver §3).

Matriz de falhas (testes `test_p10_1_7_unified.py`, `test_p10_1_8_migration.py`):

| Ponto de falha | Comportamento |
|---|---|
| Aba não abre | cliente marca `failed`; nada enviado; nova tentativa permitida |
| Aba abre, falha antes do envio | execução fica `opened`; novo clique devolve a existente (sem execução nova); nova tentativa só com confirmação |
| Envio aceito, confirmação perdida (queda/reconexão) | idem; `/api/send` é idempotente por `msg_id = id da execução` (duplicata devolvida como `duplicate`), nunca reenvio silencioso |
| Reinício do Órbita | tentativa viva permanece (SQLite); nada é reenviado sozinho |
| Clique duplo | uma tentativa viva por prompt (transação `IMMEDIATE`) |
| Cancelamento | `cancelled` libera nova tentativa |
| Aba de outro projeto | `wrong_project`; nada enviado |
| Atualização em curso (UpdateGate) | `run_send` é recusado pelo gate; o cliente não reenvia; a execução fica `opened` e é resolvida pelo usuário |

Limitação conhecida: o estado `opened` é ambíguo (a mensagem pode ter sido aceita); por isso o fluxo nunca reenvia sozinho e sempre pede confirmação explícita para uma nova tentativa.

## 3. Interação real autorizada (única, sintética)
Servidor descartável (porta 8818, dados e projeto em `C:\tmp`, `ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN` removidos do ambiente: **assinatura, sem API paga e sem fallback**). Prompt só textual: *"Responda SOMENTE com a frase exata: ORBITA-P1018-OK. Não use nenhuma ferramenta…"*. Fluxo executado pela interface: Brain → prompt P0 → diálogo de revisão → **um** clique em "Executar no Claude Code" → aba real **P0** → resposta real `ORBITA-P1018-OK` → "Enviar relatório ao Brain" → resposta real do Brain tratando o relatório como dado não verificado.

* Resultado: execução `sent`, `report_sent_at` preenchido, 0 erros de JavaScript, nenhum arquivo alterado. Evidência: `p10-1-8-evidencias/real_result.json` e prints `real-01…04`.
* Consumo: a primeira tentativa foi **bloqueada pela trava antes de qualquer envio** (o achado acima, 0 chamadas ao Claude); a segunda consumiu **1 turno do Claude Code (aba) + 1 turno do Claude (Brain, retorno do relatório)** — o mesmo fluxo único autorizado.
* Não é homologação pessoal: foi projeto descartável, Windows, sessão do desenvolvedor.

## 4. Migração e rollback do banco
* rc23 = esquema **v3**; rc24 = **v5** (v4 anexos, v5 `prompt_runs`). A migração é uma transação única (`BEGIN IMMEDIATE`), precedida de cópia consistente (`backup`) em `orbita_brain/backups/pre-migracao/brain-v3-*.sqlite3`.
* `test_p10_1_8_migration.py`: v3→v5 preserva conversas, mensagens, memória, prompts, promoções, sessões, checkpoints, runs e changelog (comparação linha a linha); backup idêntico ao original; reabertura não migra de novo; **falha no meio é atômica** (volta a v3 inteiro, v4 também desfeito) e se recupera na abertura seguinte; **processo encerrado no meio** (`os._exit` antes do COMMIT) também; banco v5 aberto por código v3 → `db_too_new`.
* Validação com o **código real da rc23** (`git archive v0.2.0-rc23`): `p10-1-8-evidencias/migracao_rc23_real.txt` — rc23 cria/popula v3 → rc24 migra e grava → rc23 recusa o v5 (`db_too_new`) → restauração → rc23 reabre e vê só o que existia antes.
* **Reinstalar a rc23 não é rollback**: ela não abre o banco v5.

### Procedimento seguro de rollback (rc24 → rc23)
1. Encerre o Órbita (e confirme que nenhum processo usa `brain.sqlite3`). Não faça isso com sessões em andamento.
2. `python scripts/p1018_rollback_db.py --data <DATA_DIR>\orbita_brain` (mostra o plano; usa por padrão o backup **mais antigo** = estado anterior à 1ª migração).
3. `… --apply`: copia **integralmente** a pasta atual para `orbita_brain.preservado-<data>` (dados mais recentes), recusa se o banco estiver em uso, restaura o backup, apaga `-wal/-shm`, confere `integrity_check` e `user_version`.
4. Instale a rc23 (ou use o atualizador no canal anterior) e abra.
5. **Consequência:** conversas, prompts, execuções e anexos criados *depois* da atualização deixam de aparecer no histórico ativo (permanecem na cópia preservada; arquivos de anexos continuam em disco). Para recuperá-los, restaure a cópia preservada ao voltar para a rc24. Chaves novas do `config.json` (cadastro de projetos, instruções locais) são ignoradas pela rc23.
6. Backups criptografados v2 (anexos) continuam restauráveis; backups antigos também.
Não apague nem mova tags publicadas; rollback de código = reinstalar a tag anterior **depois** de restaurar o banco.

## 5. Segurança (revisão)
Isolamento por projeto (cadastro com chave estável; aba/diretório conferidos no servidor); rotas protegidas por autenticação, administrador e mesma origem nas operações que alteram estado; prompts só executam por clique explícito (o servidor não aceita execução originada de texto do Brain); relatório entra como dado a analisar; instruções editáveis entram cercadas como `<dados_nao_confiaveis>` subordinadas ao SYSTEM e **não alteram o argv do motor** (teste novo): `--tools ""`, `--permission-mode dontAsk`, MCP estrito, sem hooks/slash, evento `init` conferido; ambiente sem `ANTHROPIC_API_KEY`/`AUTH_TOKEN` (sem API paga/fallback); anexos privados sempre fora do Git, compartilhamento explícito em `documentos-compartilhados/` com dupla confirmação e varredura de arquivos sensíveis; varredura de segredos nas instruções. O IazanBrain real não foi acessado.

## 6. Resultados
Ver `p10-1-8-evidencias/RESULTADOS_P1018.md` (testes completos, E2E, soak final de 60 min, erros classificados).

## 7. Publicação
(Preenchido após a publicação: commit, tag, workflow, artefatos, SHA256, assinatura — ver `RESULTADOS_P1018.md`.)

## 8. Guia de homologação pessoal (não executado)
1. Gere um **backup criptografado** (Configurações → Órbita Brain → Backup). 2. Atualize pelo canal **Teste**. 3. Confira a seção **BRAINS** na barra lateral. 4. Abra um Brain **sem** abas de execução. 5. Associe a base **IazanBrain**, se necessário. 6. Confira o histórico existente. 7. Edite as **instruções globais** e 8. as **do projeto** (Instruções); envie uma mensagem e veja que valem já na próxima. 9. Anexe **imagem, PDF e Markdown**. 10. Peça um **prompt numerado**. 11. Use **Executar no Claude Code**, revise o diálogo e confirme. 12. Confira o **nome da aba** (ex.: P98). 13. **Envie o relatório ao Brain**. 14. **Sincronize o conhecimento**. 15. Teste **duas janelas**. 16. Teste pelo **celular**. Faça primeiro em um projeto de teste; nada disso foi feito nos seus projetos reais.

## 9. Pendências futuras (não implementadas)
Orquestração multiagente (P10.3); colaboração corporativa; novos motores; remoção do NTFY; retrabalho de notificações; indicadores de custo/execução; visualizador de caminhos (P13); escala do `hello` do SSE com ~100 abas (histórico, ver `RESULTADOS_P1018.md`); modelo/ambiente selecionáveis no diálogo de execução (hoje: padrão do Órbita); reconciliação do estado `opened` ambíguo; homologação com Claude real em macOS.
