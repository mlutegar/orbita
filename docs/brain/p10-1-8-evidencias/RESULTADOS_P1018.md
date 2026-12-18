# Órbita — P10.1.8 | Resultados da validação final da rc24

Código validado: P10.1.7 `f56066c` + correções do P10.1.8 (commit de código `1f0d822`; commits seguintes só alteram scripts de teste, CHANGELOG e documentação). Máquina: Windows 11, desenvolvedor usando o computador em paralelo nas primeiras execuções.

## 1. Testes
| Item | Resultado |
|---|---|
| Suíte Python completa | **1713 passed, 3 skipped, 1 failed** (546 s). A falha, `test_p3_4_remote_update::test_falha_local_descongela`, é **intermitente sob carga** (passou 47/47 em 6 execuções isoladas do arquivo); o código do atualizador não foi tocado. Contando a repetição, **1714 passed / 3 skipped / 0 failed** (baseline P10.1.7: 1708/3/0; +6 testes novos) |
| Outra intermitência | `test_p1_2_1::test_force_kill_so_orfaos_nao_derruba_a_raiz` falha em ~5/8 execuções isoladas **também na master/rc23** (testado em cópia limpa da master, 3/8 falhas): é pré-existente (processos-filho do launcher do venv no Windows), não regressão. Asserções **não** foram enfraquecidas |
| Novos testes | `test_p10_1_8_migration.py` (5: migração v3→v5 linha a linha, falha atômica + recuperação, processo encerrado no meio, versão antiga recusa banco novo + rollback seguro, argv do motor/ambiente sem API paga) e +1 em `test_p10_1_7_unified.py` (matriz de falhas da execução; `tab_not_ready`) |
| Testes removidos | nenhum |
| Lint / build | `eslint` limpo (regras do release); `vite build` ok |
| E2E (Playwright, backend real + CLI falso + abas simuladas) | P10.1.7 **26/26** (+prints), anexos P10.1.6 **26/26**, `p101` **39/39**, `p1011` **27/27**, `p1014` **26/26** — os três últimos tiveram os seletores adaptados à barra única (seletor móvel antigo `ob-select`, botão "Brain global" da 2ª barra); o clique num Brain da barra abre o chat (a aba escolhida continua persistindo após recarregar) |
| Múltiplas janelas | cobertas nos E2E (2ª janela vê execução em andamento, cancelamento, reconexão) e no soak (SSE reconectando) |
| Interação real | ver `real_result.json` e a seção 3 de `P10_1_8_RC24_RELEASE.md` |

## 2. Migração (resumo)
Ver `migracao_rc23_real.txt` (código REAL da rc23 extraído da tag): rc23 cria v3 → rc24 migra para v5 (backup `brain-v3-*` criado) → rc23 recusa o v5 (`db_too_new`) → restauração segura (cópia integral preservada) → rc23 reabre vendo apenas o que existia antes (o prompt criado na rc24 some do histórico ativo e fica na cópia preservada).
Achado: no Windows o script de restauração não consegue apagar o banco se outro processo o mantém aberto; passou a falhar com mensagem clara (depois de preservar a cópia, sem restaurar nada).

## 3. Soak final
Três execuções no código candidato (o harness `p1017_soak.py`, 8 agentes, Brains globais e de 7 projetos, anexos, execuções simuladas com duplo clique/nova tentativa/cancelamento/relatório, instruções locais e na base com conflito, sincronização Git, backups, SSE reconectando, edição externa do Obsidian, perdas de sessão):

| | Execução A (interrompida) | Execução B — 60,2 min | Execução C — 30,2 min |
|---|---|---|---|
| Requisições | — | **74.687** | **45.395** |
| `bad` / 5xx inesperados | — | **0 / 0** | **0 / 0** |
| Execuções de prompt (enviadas = registradas na aba) | — | 658 = 658 (741 tentativas; cliques duplos 228; novas tentativas 88; cancelamentos 83; relatórios 257) | 358 = 358 (113 / 51 / 46 / 135) |
| Execuções vivas duplicadas, mensagens duplicadas, execuções presas, `streaming` residual | — | **0 / 0 / 0 / 0** | **0 / 0 / 0 / 0** |
| Instruções salvas / conflitos (esperados) | — | 2190 / 421 | 1187 / 220 |
| Consultas ao cadastro / Brains duplicados | — | 5161 / 0 (7 Brains) | 2755 / 0 (7 Brains) |
| Uploads / anexos verificados | — | 7443 (1,77 GB) / 1358 ok, 0 corrompidos, 0 temporários | — / 1216 ok, 0 corrompidos, 0 temporários |
| RSS (início → fim; máx.) | — | 253 → 228 MB; 273 | 243 → 258 MB; 264 |
| Threads / handles (fim) | — | 20 / 466 (máx. 27 / 496) | 20 / 459 (máx. 27 / 475) |
| Processos-filho no fim | — | 4 (fim do teste; sem órfãos) | 1 |
| Atraso do laço de eventos | — | p95 47 ms; **1 travamento > 5 s (8,5 s)** | p95 16 ms; máx. 609 ms; **0 travamentos** |

Classificação dos eventos:
* **Execução A (~18,5 min):** servidor e harness desapareceram sem traceback e sem registro de crash (`claude_web_crashes.log` vazio, `server.log` vazio). Causa **não determinada** (morte externa do processo; a máquina estava em uso). O harness também tinha um defeito próprio (comparação `str >= int` na thread de sincronização, exposto quando o servidor sumiu) — **corrigido**. Repetida do zero.
* **Execução B — 1 travamento de 8,5 s (por volta de 29,6 min):** **não classificado**. O arquivo de diagnóstico do laço foi apagado com a pasta temporária do soak (harness corrigido para preservar `diag/`). Hipóteses testadas e descartadas: o `hello` do SSE com muitas sessões não reproduz (1200 sessões simuladas: `hello` < 0,3 s, atraso < 0,3 s). Não reproduziu em 30 min com a máquina ociosa (execução C). Latências altas da execução B (p95 `run` 623 ms, `send` 592 ms, `turn` 8,3 s) ocorreram com a máquina em uso; na execução C: `run` p95 157 ms, `send` 133 ms. Sem 5xx, sem perda de dados, sem duplicidade — **não considerado regressão crítica**, mas fica registrado como pendência de observação.
* **`hello` do SSE com ~100 abas abertas (problema histórico, pré-existente, fora do escopo):** continua registrado no backlog; nenhuma refatoração do SSE foi feita.
* **Correções do P10.1.7 reexercitadas** (cfg sem bloqueio do laço; `PermissionError` no `os.replace` — 2190 gravações concorrentes de instrução com leituras, 0 respostas 500; varredura de histórico fora do laço): sem recorrência.

## 4. Benchmark
Mantido o de P10.1.7 (`p10-1-7-evidencias/bench_*.json`); a execução de prompt agora aguarda o registro da aba (até ~15 s no pior caso, ~0,5 s no caso normal).
