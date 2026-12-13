# Órbita — P1.3 · Estabilidade e desempenho

Data: 2026-12-13 · Base: rc20 (`4ad09d4`, publicada) · Alvo: **0.2.0-rc21** · Sem novas funcionalidades.

## 1. Sincronização
- Computador de desenvolvimento (não é o de casa). `master` limpa e igual a `origin/master` (`4ad09d4`); `git pull --ff-only` = já atualizado. Última versão publicada: rc20. Não havia trabalho pendente de P1.2.1/P3.4/P1.3.
- P1.2.1 publicada na rc20. P3.4: homologação real da instalação remota **continua pendente**.
- Ambiente: Python 3.13 (venv fora do repo), Node 22 portátil (fora do repo). Sem `gh` neste PC.

## 2. Baseline de testes (HEAD, antes das correções)
`pytest`: 5 falhas históricas continuam (`test_p34`, `test_p35`, `test_queue`, 2× `test_sessions`; as de `test_queue`/`test_sessions` dependem da ordem). Neste Windows há ainda falhas **de ambiente**, também no HEAD: `test_p45` (symlink exige privilégio) e `test_p44` (7 erros, caminho temporário longo). Node: 36/36 (as falhas antigas de `bgTasks` já tinham sido resolvidas no P1.2.1).

## 3. Causas (todas medidas; nenhuma atribuída ao Tailscale por suposição)
Hipótese central: o **event loop do backend era bloqueado por trabalho síncrono**. Com o loop parado, nada responde (inclusive `/api/ping`, abas, prompts e o SSE), que é exatamente o "para do nada; só reiniciando volta".

| # | Causa | Evidência |
|---|---|---|
| 1 | `hello` do SSE decodificava o JSONL **inteiro** de cada aba (tail + contagem), no loop, a cada (re)conexão | 20 abas × 5 000 itens: 3,4 s (in-process); e2e 2,1 s p50 / 6,4 s com 3 clientes |
| 2 | `tailscale ip -4` síncrono no loop a cada conexão SSE (até 4 s se o daemon estiver doente) | `_refresh_ips` 108 ms com Tailscale saudável; limite 4 s por tentativa |
| 3 | Rotas `/api/ports*` rodavam netstat + PowerShell/CIM (≈1,3–2 s de CPU) no loop | `/api/ping` p50 929 ms durante `/api/ports` |
| 4 | `OWN.plan` (P1.2.1) listava **todos** os processos via PowerShell só para saber quem escuta portas; chamado pelo monitor a cada 15 s por aba ocupada e pelo painel de saúde (1,5–5 s) | 1,3 s por chamada |
| 5 | Flush de transcripts a cada 2 s no loop (JSON de todas as abas + fsync + cópia `.bak`) | 120 ms (5 abas) → ~500 ms (20 abas); lag máx. do loop 700 ms |
| 6 | `record_prompt`, rascunhos, fila, uso e `save_open_tabs` gravavam JSON+fsync no handler | prompt: 45–330 ms no loop; abrir/fechar aba: 70–470 ms |
| 7 | Fechar aba esperava `client.disconnect()` sem prazo; `taskkill /T` no loop | aba "não fecha" |
| 8 | "Aguardando ferramenta": o estado só voltava a "running" no próximo texto; `current_tool` ficava preenchido (e contava no atualizador) | teste de ciclo de vida |
| 9 | Assinante SSE lento era removido do `broadcast`, mas o stream seguia aberto só com `ping`: tela "conectada" e congelada | leitura de código + teste |
| 10 | Conexão SSE "meio aberta" (rede móvel/Tailscale) nunca dispara `onerror` | sem watchdog no cliente |
| 11 | `_strict_local` (netstat+tasklist) síncrono em rotas async | polls de 1–2,5 s |

Regressão por versão: o custo 4 veio do P1.2.1 (rc20); 1, 3, 5, 6, 7 e 11 são anteriores (a lentidão cresce com nº de abas e tamanho do histórico, por isso "antes era rápido"). Não foi feito `git bisect` com builds de rc15–rc19 (o sintoma depende de dados do usuário; as medições acima isolam as causas no HEAD).

## 4. Correções
`cw/procutils.py` (netstat sem listar processos; cache curto só para a tela de portas; single-flight), `cw/exec_recovery.py` (listeners sempre frescos — decisão de segurança), rotas em `asyncio.to_thread`, `flush_transcripts_async` (retrato barato + thread, re-marca "sujo" se falhar), leitura do fim do JSONL (`_history_tail_fast`, `_history_last_seq_fast`, contagem por blocos com cache), `_refresh_ips_async` (thread + cache + prazo 1,5 s), `_CoalescedSaver` (rascunhos, fila, prompts, uso) e `save_open_tabs` em thread com coalescência, `_final_flush` antes de todo `os._exit`, fechamento de aba com prazo de 4 s (o encerramento termina em segundo plano, nunca é abandonado), ferramentas abertas por turno (`open_tools`), SSE: assinante lento encerra o stream (reconecta com replay) + watchdog de 70 s no cliente, vigia do loop (`cw/loop_monitor.py`, `/api/health/loop`, evidência em `<dados>/diag/`, **nunca reinicia nada**).
Não alterado de propósito: cache da prova de "local" (`_strict_local`, segurança do P3.2) e qualquer timeout de execução (nenhuma operação legítima é encerrada).

## 5. Benchmarks (mesma máquina, dados sintéticos, nenhuma chamada a modelo)
Servidor real com `LAZY_START`, 20 abas × 5 000 itens (`bench_e2e`, amostras pequenas — indicam ordem de grandeza):

| Medida | Antes (rc20) | Depois |
|---|---|---|
| SSE conectar→hello (n=6) p50 / p95 | 2 135 / 2 587 ms | 176 / 630 ms |
| SSE ×3 simultâneos | 6 385 ms | 540 ms |
| `/api/ping` durante reconexões SSE p50 | 2 088 ms | 120 ms |
| `/api/ping` durante `/api/ports` p50 / p95 | 929 / 2 034 ms | 5,8 / 102 ms |
| `/api/ports` p50 | 976 ms (bloqueia o loop) | 7 ms (cache) / ~2 s no 1º (thread) |
| `record_prompt` no loop (20 proj × 300) | 323 ms | < 1 ms |
| Lag máx. do loop com flush (20 abas, 15 s) | 700 ms | 37 ms |
| Abrir aba p50 / p95 | 22 / 617 ms | 26 / 402 ms |
| Fechar aba p50 / p95 | 200 / 475 ms | 127 / 932 ms (n=10; ruído de antivírus, ver §7) |

## 6. Soak — `scripts/p13_soak.py` (descartável, sem chamar modelos)
Servidor real com dados/projetos temporários; simulador no processo (streaming, histórico de 3 000 itens por aba, "ferramentas", subprocessos reais); cliente com abre/fecha de abas, 4 clientes SSE (steady, reconectando a cada 60 s, um que **para de ler**), polls de saúde/portas/atualização e `/api/ping`. Abas 5 → 10 → 20 por terços do tempo. Evidência bruta fora do repo (só números).

| | rc20 (15 min) | rc21 (60 min) |
|---|---|---|
| Requisições / falhas | 2 223 / 0 | 10 424 / 0 |
| `/api/ping` p50 / p95 / máx | 5,1 / **619** / 2 917 ms | 17 / **19,5** / 316 ms |
| Abrir aba p95 | 583 ms | 28 ms |
| Fechar aba p50 / p95 | 887 / 1 610 ms | 726 / 876 ms (encerramento do CLI ≈ 0,7 s, igual nas duas) |
| `/api/exec/health` p95 | 1 903 ms | 146 ms |
| `/api/ports/detect` p95 | 1 061 ms | 733 ms (thread; não bloqueia o loop) |
| SSE conectar→hello p95 | 2 811 ms | 488 ms |
| `/api/ru/status` p95 | 86 ms (máx 2,7 s) | 27 ms |
| CPU média fim | 26 % | 14 % |
| RSS início → fim | 132 → 142 MB | 134 → 140 MB (estável) |
| Threads / handles / conexões | 9–14 / 373→447 / 8 | 11–20 / 386→418 / 8 (estáveis) |
| Atraso do loop (vigia) | n/d | p50 8,5 / p95 23 / máx 274 ms; 0 travamentos |

Sem degradação progressiva na rc21 (p95 do ping por terço: 18,8 / 19,0 / 22,3 ms). Filhos acompanham o nº de abas (cada aba = `claude.exe` + `conhost`).
Observação honesta: um **primeiro** soak de 60 min falhou (52 % de falhas, travadas de 30–60 s). Era defeito do harness: ele abria abas reais mais depressa do que fechava, vazando >250 processos e saturando o PC; o teste isolado confirmou que fechar encerra os `claude.exe` (0 vivos após fechar, rc20 e rc21 iguais). O harness foi corrigido (abre→espera→fecha, tempo maior, mata a árvore de processos, vigia do loop amostrado) e o soak refeito. Não há evidência de que o servidor tivesse travado por causa própria, mas também não foi possível provar o contrário daquele primeiro run.

## 7. Limitações
- Tailscale real, celular e a instalação de casa **não** foram testados: tudo é local. Conclusões que dependem de homologação em casa: fim das quedas de acesso remoto, efeito com sessões Claude reais, atualização rc20→rc21.
- Prompt "aceito" medido só em micro-benchmark (`record_prompt`); `/api/send` real chama o Claude e não foi exercitado para não gastar assinatura.
- Frontend: auditoria de leitura (polls: painel de saúde 1,5/5 s só quando aberto; badges 15 s). Sem profiling de renderização em navegador; nenhuma otimização especulativa foi feita.
- Fechar aba tem p95 ruidoso (arquivos recém-criados lentos por antivírus: `open()` ≈ 5–12 ms medido).
- Cancelamento/encerramento forçado (P1.2/P1.2.1) foi revisado e coberto pelos testes existentes; **não foi alterado**.

## 8. Resultados finais
- Python (pós-correção): ver `ORBITA_STATUS.md`; as únicas falhas são as 5 históricas e as 2 de ambiente Windows (`test_p45`, `test_p44`) — as mesmas do HEAD. Novos: `test_p13.py` (26). Node 36/36; eslint+vite OK.
- Segurança: nenhuma mudança em autenticação/`_strict_local` (cache da prova **revertido** após `test_p3_tailscale` apontar o risco); `list_listeners` sempre fresco (um cache de 3 s fez `test_p1_2_1` reprovar um serviço em escuta: corrigido). Rota nova `/api/health/loop` exige autenticação e só devolve números.
- Dois erros meus no caminho, ambos pegos por testes existentes e corrigidos antes de qualquer commit (cache de listeners e cache de prova local).


## 9. Rollback
Voltar à rc20 instalando o instalador da rc20 (Release `v0.2.0-rc20`); os dados (JSON/JSONL/SQLite) não mudaram de formato — `claude_web_transcripts.json` e `session_meta` passaram a ser gravados compactos (JSON válido, lido igual pela rc20). Nunca mover tags; correção = nova versão.
