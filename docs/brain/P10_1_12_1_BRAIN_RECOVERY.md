# P10.1.12.1 — Estabilidade, desempenho e recuperação da execução integrada (rc30)

Branch `p10.1.12.1-brain-recovery` (da master `50b2090`, rc29). Preserva o acompanhamento dentro do Brain, o composer fixo, o retorno de relatórios e tudo anterior. Não avança para áudio (P10.1.13) nem Brains avulsos (P10.1.14).

## 1. Reanálise e recuperação de relatórios

**Problema (rc29):** quando a resposta do Brain a um relatório falhava (limite de uso, rede, cancelamento, reinício), o relatório ficava como `forwarded` ("encaminhado") para sempre, sem erro claro e sem como tentar de novo.

**Modelo novo — execução técnica ≠ entrega/análise do relatório:**
* `outcome`/`state` (execução técnica) nunca mudam por causa da análise.
* `report_state` ganhou `analysis_failed`, `analysis_cancelled`, `analysis_uncertain` (além de `pending_review`, `queued`, `forwarding`, `forwarded`, `analyzed`, `dismissed`, `available`). Na tela: Disponível · Aguardando confirmação · Na fila · Enviando · Analisando · Analisado · Falha ao analisar · Análise cancelada · Resultado da análise incerto.
* Tabela `report_attempts` (migração v9): uma linha por tentativa (projeto, execução, conversa, nº, `client_msg_id`, `brain_run_id`, estado, código/erro, sha do relatório). Histórico nunca apagado. `prompt_runs` ganhou `analysis_attempts`, `analysis_code`, `analysis_error`.
* O fim REAL da resposta do Brain decide o estado: ok → `analyzed`; `cancelled` → `analysis_cancelled` (resposta parcial preservada); `usage_limit`, `network_error`, `timeout`, `auth`… → `analysis_failed` com mensagem; `interrupted`/reinício → `analysis_uncertain`.
* **Reanálise** (`POST …/report/retry`, botão "Tentar analisar novamente"): nova tentativa com `client_msg_id` próprio (`…r<n>`), CAS atômico (uma análise ativa por relatório; cliques/janelas simultâneos → 1 envio, os demais `duplicate`), sem reexecutar o prompt técnico, sem duplicar relatório. Pode editar o texto antes (original preservado). Estado `uncertain` exige confirmação explícita (`confirm_uncertain`); **nunca há reenvio automático** quando o resultado é incerto, nem após falha. Análise automática (opção do usuário) não repete sozinha.
* Reinício: `reconcile_exec_runs` resolve `forwarding` preso (confere o `client_msg_id` no Brain) e `forwarded` cuja resposta já terminou ou foi interrompida; nunca reenvia.
* Falha ao iniciar a análise devolve a tentativa (contador) e o estado anterior; fila durável FIFO segue andando mesmo se uma análise falhar.
* Eventos terminais da mesma execução entram em fila (lock por execução) — corrigiu um teste intermitente (duplicado vencendo o primeiro).

## 2. Desempenho (SQLite sob carga)

Instrumento: `scripts/p101121_perf.py` (em processo, mesmo código do app, dados sintéticos, EXPLAIN QUERY PLAN com `--plan`). Perfis: **representativo** (5 projetos × 150 prompts × 2 execuções, 6 escritores + 6 leitores, pausa média 0,1 s) e **extremo** (1 projeto, 1.500 prompts, 3.000 execuções, sem pausa). Mesma configuração antes/depois (antes = commit `dd67bcf`, rc29). Máquina: 12 CPUs, Windows 11.

**Causas demonstradas:**
1. `SELECT *` em listas trazia o corpo do prompt e o texto/relatório das execuções (centenas de KB por chamada) — `list_prompt_runs(project)` p50 5,9 s no extremo.
2. A rota de execuções fazia 1 ida ao pool de threads **por execução** (`_fill_sid`) — fila no pool.
3. `create_prompt` listava todos os prompts completos só para calcular códigos; `prompt_conflicts` idem.
4. Escritores concorrentes disputavam o lock do SQLite por polling do `busy_timeout` (não justo): um escritor chegou a esperar 3–32 s.
5. Leituras pesadas em paralelo privavam de CPU/GIL as escritas interativas.
6. `PRAGMA journal_mode=WAL` repetido em cada conexão.

**Correções (sem aumentar timeouts, sem cache, durabilidade intacta — `synchronous` não foi alterado; experimento com NORMAL não mudou nada e foi descartado):**
fila FIFO de escritores por processo (`_FifoLock`); colunas leves (`list_prompt_runs_light`, `list_prompts(light)`, só tamanhos do relatório calculados em SQL); uma única ida ao pool; limite de 300 execuções na lista + tudo que exige ação (vivas, pendentes, em análise/falha); `prompt_codes`/`prompt_shas`; detalhe de UM prompt por consulta própria (`?code=`); anteparo (`read_heavy`, 2 leituras pesadas simultâneas, espera em asyncio); WAL uma vez; migração v10 com índices `idx_prompts_sha`, `idx_pr_live` (parcial), `idx_pr_proj_created`.

**Resultados (ms; p50 / p95 / p99 / max):**

| Operação | Representativo antes | Representativo depois | Extremo antes | Extremo depois |
|---|---|---|---|---|
| list_prompts | 17,6 / 96,9 / 157 / 193 | 13,9 / 34,0 / 47 / 78 | 1299 / 1452 / 1460 / 1460 | 455 / 643 / 719 / 794 |
| runs do projeto | 57 / 338 / 460 / 504 | 30 / 51 / 67 / 75 | 5975 / 6205 / 6237 / 6237 | 384 / 520 / 557 / 584 |
| prompt_create | 31,5 / 187 / 321 / 455 | 19,2 / 38,6 / 53 / 73 | 4898 / 28344 / 32342 / 32342 | 233 / 1835 / 2850 / 3012 |
| exec_prepare | 11,3 / 53 / 103 / 215 | 8,8 / 25 / 35 / 54 | 19,5 / 1264 / 3213 / 3213 | 60,8 / 169 / 207 / 258 |
| report_cas | 11,8 / 57 / 102 / 120 | 7,4 / 24 / 42 / 49 | 11,8 / 3005 / 3005 / 3005 | 55,7 / 165 / 197 / 245 |
| vazão total (ops/s) | 127,6 | 148,5 | 6,1 | 58,4 |

CPU do processo no representativo: 154% → 83% de um núcleo. Event loop: p95 ≈ 16 ms e 0 travas >250 ms em todas as rodadas. Zero erros, `integrity_check` ok.

**Resultados negativos / limitações (honestos):**
* No extremo, p50 de escritas **piorou** (ex.: exec_prepare 19→61 ms) porque a fila justa serializa: a cauda (p95/p99/max) caiu de 3,2–32 s para 0,2–3 s e a vazão subiu ~10×. Troca deliberada: previsibilidade em vez de injustiça.
* `create_prompt` no extremo ainda tem p99 ≈ 2,8 s (varredura de arquivos da base de conhecimento + ordenação de 1.500 códigos); não resolvido.
* `list_prompts` com 1.500 prompts ainda ≈ 0,5 s (JSON grande, sem paginação na interface). Paginação fica como pendência.
* RSS não medido no harness de comparação (instrumentado só depois); RSS do soak vem do `psutil` do soak.

## 3. Correções de regressões E2E conhecidas

* **ZIP pendente após recarregar (p1019_e2e):** causa real — o navegador não fecha a conexão ao cancelar um upload em rede lenta; o servidor concluía e deixava o anexo pendente. Correção: cancelamento explícito por id (`POST attachments/cancel`, `uid` no upload; remove o pendente concluído ou descarta o que ainda chega; idempotente; restrito à conversa) + checagem final de desconexão. Teste novo e E2E ok (18/18, 2×).
* **p1011_e2e "diretrizes: salvas":** o teste lia o campo `global`; desde P10.1.10 a diretriz "global" local é gravada como `personal`. Asserção ajustada ao contrato atual (não enfraquecida).
* **p1017_e2e "execução rastreada":** o botão antigo `ob-run-report` foi substituído pelo painel (P10.1.12); o teste legado usa agora a rota de relatório e confere o texto recuperado da aba e o envio.
* `test_eventos_sse_chegam…` dependia do tamanho do ring de SSE (deque 300 cheio em suíte completa); filtra pela conversa do teste.

## 4. Homologação real (Claude Code real, assinatura existente, dados sintéticos)

`scripts/p101121_real_server.py` + `p101121_claude_wrap.py` + `p101121_real.py`; porta 8841, dados em `C:\tmp\p101121real`, projeto `SinteticoP101121`, sem API paga/fallback (variáveis de API removidas). O invólucro repassa tudo ao CLI real, exceto sinais de falha **simulada** (limite de uso e queda de transporte: não chamam o motor, não gastam assinatura) e registra cada chamada.

Resultado (`p10-1-12-1-evidencias/homologacao_real.json`): **16/16 verificações OK**. **3 interações reais ao Claude** (Brain gera o prompt; executor na aba técnica; reanálise real) — 2 de Brain e 1 de executor; as tentativas 1 e 2 foram falhas simuladas (0 chamadas reais). Brain gerou o prompt em 8,5 s; execução em aba técnica isolada, permaneceu no Brain, estado `completed`, relatório completo (`result_message`) = `ORBITA-P101121-OK`, modelo `claude-sonnet-5-5`; falha de limite → "Falha ao analisar" (`usage_limit`); falha de transporte → `network_error`; reanálise real → "Analisado"; execução técnica **não repetida** (1 execução); histórico 3 tentativas (failed, failed, analyzed); persiste após recarregar. Uso do plano na ocasião ≈ 89% semanal (aviso do CLI); nada foi esgotado.
Primeira tentativa: o invólucro com `CREATE_NO_WINDOW` travou o CLI real (sem console) por 240 s e foi interrompida sem repetição; corrigido (`creationflags=0`) e rodada nova. Isso contou 1 chamada real extra inócua (Brain sem resposta).

## 5. Interface e regressão

`scripts/p101121_e2e.py` (Chromium emulado): falha de análise, persistência ao recarregar, **320/390/430/768/1280 px × tema claro/escuro** (sem rolagem horizontal, composer dentro da tela, botão de nova análise tocável), teclado virtual simulado (viewport baixo), histórico longo com composer fixo, duas janelas clicando em retry ao mesmo tempo (1 reanálise), histórico de tentativas, original preservado. E2E anteriores: ver resultados. iPhone/Safari físico, macOS e Tailscale **não** testados (indisponíveis) — emulação ≠ homologação real.

## 6. Rollback

Reinstalar a rc29. O banco v10 não abre na rc29 (`db_too_new`): restaurar `backups/pre-migracao/brain-v8-*` (ou v9) — gerado automaticamente antes de cada migração (v9 e v10 testadas, com backup e leitura do backup). Tag `v0.2.0-rc29` intocada.

## 7. Decisões sem orientação explícita

* Fila FIFO de escritores no `Store` (por processo) em vez de mudar o motor de armazenamento.
* Lista de execuções limitada a 300 + itens que exigem ação (`truncated` informado).
* Estado `analysis_uncertain` exige confirmação; falhas simples reanalisam com um clique.
* Corrigir E2E legados alterando o contrato testado (não a asserção para "verde"), documentado acima.

## 8. Soak de 60 min (adendo pós-publicação)
`scripts/p101121_soak.py`: 6 agentes, 3 leitores concorrentes, 2 janelas SSE com reconexão, "limite de uso" simulado (CLI falso, 15 s a cada 60 s), reanálises com 3 cliques simultâneos. Rodou **60 min completos**, iniciado em paralelo ao dry-run; a rc30 foi publicada com o soak em ~35 min por decisão do proprietário. Resultado final em `p10-1-12-1-evidencias/soak60_resultado.json`.

**Invariantes (todos 0):** envios duplicados, execuções presas, desfecho errado, falha marcada como sucesso, relatório duplicado ou no Brain errado, reanálise duplicada (184 reanálises, 552 cliques concorrentes), execução com mais mensagens que tentativas, "análise nº N" repetida, relatório preso em forwarding/fila, erros internos dos agentes. Volume: 1.043 execuções (832 done, 84 failed, 127 cancelled), 741 relatórios enviados (275 via fila), 557 análises concluídas, 149 reconexões SSE. Final: 403 analisados, 43 em falha de análise (recuperáveis), 172 dispensados. `integrity_check` ok.

**Ressalvas honestas (não resolvidas):**
* **Cauda de latência ainda ruim sob esta carga:** `runs_list` p50 57 ms / p95 12,3 s / máx 60 s; `prompt_create` p95 5,0 s; `report_forward` p95 21 s; `report_retry` p50 8 s. (rc29, mesmo tipo de soak: `runs_list` p50 5,5 s / p95 24 s.) Melhorou, mas a rc30 **não elimina** a lentidão em carga extrema; a causa restante (fila de escritores serializada + 6 agentes sem pausa + dados crescentes) não foi aprofundada.
* **6 erros HTTP (status 0 = timeout de 60 s do cliente):** 2 em `/api/obrain/config`, 2 em `R prompts_list`, 2 em `runs_list`. Nenhum 5xx; nenhum efeito nos invariantes. Critério "zero erros inesperados de servidor" cumprido para 5xx; os timeouts ficam registrados como exceção.
* **RSS:** 136 MB → pico 473 MB → 178 MB ao fim (sem vazamento; pico transitório não investigado). Threads finais 1 (processo do servidor). `msg_state` SSE repetido (13.901) é comportamento anterior (cliente idempotente).
* Sem soak-baseline pareado na mesma configuração (apenas o benchmark em processo da seção 2).
