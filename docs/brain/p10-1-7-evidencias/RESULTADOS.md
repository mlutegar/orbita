# Órbita — P10.1.7 | Resultados (rc24 candidata)

## Testes automatizados
* Suíte completa no commit final: **1708 passed, 3 skipped, 0 failed** (baseline P10.1.6: 1686/3/0; +22 testes em `test_p10_1_7_unified.py`). Front: eslint limpo e `vite build` OK.
* Uma rodada anterior da suíte (com a máquina muito carregada: 19 min contra ~10) teve 2 falhas de temporização em testes de processo/janela sem relação com o código alterado (`test_appwindow::activate_existing`, `test_p1_2_1::force_kill`): ambos passaram isolados e em reexecução (`test_p1_2_1.py` 40/40, `test_appwindow.py` ok) e as rodadas finais (máquina quieta) passaram integralmente. Registrado como intermitência sob carga.
* E2E Playwright (backend real + CLI falso + **abas simuladas**): P10.1.7 **27/27**; E2E de anexos do P10.1.6 reexecutado na nova interface **26/26** (anexos preservados).
* Os testes do P10.1.6 que dependiam do local do compartilhamento foram atualizados (`documentos-compartilhados/`).

## Soak
* **60,2 min** (último código antes de dois ajustes pontuais): 53.324 requisições; 4.124 turnos; 4.975 uploads; **560 execuções de prompt** (189 cliques duplos barrados, 78 novas tentativas confirmadas, 71 cancelamentos, 221 relatórios); 1.766 gravações de instruções (352 conflitos esperados); 4.419 consultas ao cadastro (0 Brains duplicados; 7 listados ao fim). Invariantes: execuções presas 0, mensagens em streaming 0, mensagens duplicadas 0, **execuções "enviadas" = envios registrados na aba (560 = 560)**, execuções vivas duplicadas 0, verificação final dos anexos 957/957, temporários 0. RSS 234→241 MB (máx. 257), threads 27→26, handles 527→521, sem processos órfãos (1 filho ao fim).
* **Achados reais do soak (corrigidos):** (1) leitura do `config.json` no event loop ficava bloqueada atrás de gravação (stall de 5,2 s) → leitura sem lock, com cache por (mtime, tamanho) e sem manter o arquivo aberto; (2) no Windows, `os.replace` de `BRAIN.md`/`INSTRUCOES.md` (e do `config.json`) falhava com `PermissionError` quando lido/escaneado ao mesmo tempo → repetição curta na gravação (8 respostas 500 `internal_error` em rotas de instruções); (3) o histórico de projetos era varrido no event loop → thread + cache de 5 s. Cada um tem teste de regressão. Uma primeira rodada (110 abas abertas pelo agente de execução) acusou outra pausa de 5,5 s, dentro de código antigo (`_hello_history_meta`, no *hello* do SSE com muitas abas); o agente passou a fechar abas antigas (uso realista) — **limitação pré-existente com ~100 abas abertas, anotada no backlog**.
* **Soak confirmatório de 15,1 min no código final**: 21.118 requisições; 171 execuções (54 cliques duplos barrados, 22 novas tentativas); `bad`=1 (erro de transporte do cliente em ping, `ERR:OSError`), **0 respostas 5xx do servidor**; verify 463/463; loop p95 15 ms, **0 travamentos**; invariantes todas zeradas.
* Ressalva: o soak de 60 min não foi repetido por inteiro depois dos dois últimos ajustes (config sem lock com cache, repetição na gravação da base); eles foram cobertos pelo soak confirmatório de 15 min e por testes de concorrência. Nas rodadas de 60 min a máquina tinha outras cargas do usuário (p95 do loop 150–500 ms, contra 15–31 ms na máquina quieta).

## Desempenho antes × depois (sequencial, mesma máquina; P10.1.6 @3dea49c × P10.1.7)
| Operação | antes p50 / p95 (ms) | depois p50 / p95 (ms) |
|---|---|---|
| Listar Brains (`/config`) | 7,9 / 35 | 20,5 / 90 (7 projetos em vez de 3; cadastro persistente + thread) |
| Abrir Brain (conversa) | 61 / 136 | 62 / 132 |
| Trocar de projeto (mensagens) | 13,9 / 34 | 19,6 / 49 |
| Turno completo (CLI falso) | 751 / 1243 | 852 / 1615 (ruído do CLI falso; mesmo caminho) |
| Upload 480 KB | 32 / 102 | 30 / 112 |
| Executar prompt (preparar→aba→enviado) | — | 140 / 497 |

## Integração com o Claude real
**Nenhuma nova interação real** foi feita nesta etapa (não autorizada). Execução de ponta a ponta com o Claude Code real a partir do Brain: **não homologada** (pendente, no backlog).

## CI / dry-run
Ver `P10_1_7_BRAIN_UNIFIED_UI.md` e o relatório final (ids dos runs registrados lá). CI não equivale a homologação em SO real.
