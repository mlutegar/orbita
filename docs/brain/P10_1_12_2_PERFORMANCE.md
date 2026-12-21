# P10.1.12.2 — Desempenho e paginação (Trilha A)

Branch `p10.1.12.2-brain-performance`, base `a4aa6b3` (master, rc30; tag `v0.2.0-rc30` = `b63207e`). Bancada isolada: porta **18731**, `DATA_DIR` `C:\Users\mlute\orbita-bench\performance\…`, token de teste próprio, CLI do Brain **falso**, executor **simulado**. Dados 100% sintéticos. Nenhuma IA real, nenhuma VPS/Tailscale/Telegram, nenhum dado real. Não alterei VERSION, CHANGELOG nem documentos de controle; não houve merge, tag, release ou deploy.

## 1. Resumo (o que mudou e o que ficou provado)

**A cauda de latência do soak da rc30 não era do SQLite.** Era saturação do pool de threads compartilhado (`asyncio.to_thread`, 16 threads nesta máquina): o push `ntfy` (HTTPS síncrono, `timeout=8`, 3 tentativas) rodava nesse pool; sem rota até o ntfy, 14–16 das 16 threads ficavam presas por 8–18 s, e **toda** rota assíncrona do app (listas, encaminhamento, reanálise) esperava na fila. Banco, WAL e fila de escritores estavam saudáveis (espera de lock p95 ≤ 0,2 s, retenção ≤ 0,12 s, 0 erros de lock).

Além disso, foram **medidos e corrigidos** quatro outros custos reais: colisões de numeração entre janelas (≈4 tentativas por criação de prompt), `prompt_conflicts` com base de conhecimento vinculada (3,3 s por chamada), consulta de modelos com rede síncrona dentro do event loop, e a lista inteira de prompts sem paginação (backend e interface).

| Meta | Resultado | Situação |
|---|---|---|
| Zero timeouts, 5xx, duplicidades, execuções presas, perda de dados | ver §6 (soak 60 min) | **atendida com ressalva** (0 timeouts, 0 duplicidades, 0 presas, 0 perdas; 2 erros HTTP: ver §6) |
| p95 representativo de listas ≤ 1 s | em processo: 39 ms (prompts) / 37 ms (execuções). HTTP no perfil **extremo**: 1,42 s / 0,87 s | **parcial**: o soak HTTP de 60 min foi no perfil extremo (prompts p95 1,42 s > 1 s); não houve soak HTTP separado do perfil representativo |
| Encaminhamento local ≤ 2 s (sem o motor) | p95 0,89 s (perfil extremo), p50 0,23 s | **atendida** |
| p95 extremo ≥ 50% menor que a rc30 nas duas operações críticas | `runs_list` p95 12,3 s → 0,62 s (−95%); `report_forward` p95 21,3 s → 0,89 s (−96%) | **atendida** |

## 2. Método e instrumentação

* **Baseline na base exata** (`a4aa6b3`): `scripts/p101121_soak.py` (perfil extremo original: 6 agentes sem pausa, 3 leitores, 2 janelas SSE com reconexão, limite de uso simulado, reanálises com 3 cliques simultâneos) contra o servidor de teste `scripts/p10112_server.py`, **mesma máquina, mesmos parâmetros** (12 CPUs, Windows 11; RAM livre baixa, 0,9–4 GB — outras bancadas ociosas).
* **Instrumentação só de bancada** (`scripts/p101222_trace.py`, ligada por `ORBITA_PERF_TRACE`; não entra no app instalado; não registra conteúdo nem segredos): por requisição — tempo total no servidor, **espera no pool de threads**, **espera na fila FIFO de escritores**, conexão, `BEGIN`, tempo segurando a transação, `COMMIT`, nº de transações, `database is locked`; global — atraso do event loop (p50/p95/p99/máx e travamentos > 250 ms **com a pilha da thread do loop**), CPU/RSS/threads/E-S, tamanho do banco e do WAL, requisições em andamento (para correlacionar timeouts do cliente com a operação) e, quando o pool enche, **quem o ocupa** (função, rota de origem, idade, pilha).
* Cliente × servidor separados: o soak mede o tempo ponta a ponta no cliente; o rastreador mede o tempo no servidor; a diferença é fila/rede local. Tempo do motor: simulado (≈0) — por isso "encaminhamento local" é o tempo sem o motor.
* **Benchmark em processo** (`scripts/p101222_perf.py`, derivado do `p101121_perf.py`): perfis representativo (5×150 prompts), extremo (1.500 prompts/3.000 execuções) e **milhares** (5.000 prompts/5.000 execuções), 6 escritores + 6 leitores; `--paged` troca a leitura pela lista paginada. `scripts/p101222_kb_bench.py`: custo com **base de conhecimento vinculada** (1.500 prompts publicados).
* Ambiente do servidor de teste **higienizado** (`p10112_server.py`): remove variáveis com `API_KEY/TOKEN/SECRET/PASSWORD` herdadas do usuário e neutraliza o tópico ntfy do proprietário (ver §8).

## 3. Causas demonstradas

### C1 — Push ntfy no pool compartilhado de threads (causa principal)
Evidência (`evidencias/soak12_antes_blackhole/`, `pool_saturacao_amostra.jsonl`):
```
busy=16  _ntfy_sync <- POST /api/send  [14 threads, 11,2 s]   pilha: socket.create_connection < http.client … < urllib.urlopen < claude_web._ntfy_sync
```
No soak pareado de 12 min (rc30, ntfy sem resposta): espera no pool p95 **0,98 s**, p99 2,5 s, máx 5,8 s (até **17,5 s** em rodadas de diagnóstico); `report/forward` p95 5,7 s e `GET /api/obrain/prompts` p95 4,6 s, dos quais a espera no pool é 3,8–7,7 s, contra **lock** p95 ≤ 0,11 s e **retenção** p95 ≤ 0,11 s. É o mesmo padrão do soak de 60 min da rc30 (p95 12–21 s, 6 timeouts de 60 s): cada `send` concluído dispara `notify()`, e cada `notify` ocupava uma thread por até 8 s × 3 tentativas.
Correção: `notify()` usa **executor próprio de 2 threads**, no máximo 20 notificações pendentes (excedente descartado com aviso no log) e **disjuntor** de 60 s após 3 falhas seguidas; nenhuma thread do pool compartilhado é usada. O comportamento com rede saudável é o mesmo (3 tentativas, 0/5/15 s).

### C2 — Colisão de numeração de prompts entre janelas
`BrainService.create_prompt` lia os códigos fora da transação, escolhia o próximo e **repetia** a cada `code_taken`. Medido com 6 janelas criando prompts: **4,03 tentativas por criação** (363 chamadas ao store para 90 criações), p95 **1,41 s**, máx 4,7 s; no benchmark de milhares de prompts, `prompt_create` p99 **14,3 s**. Correção: o código é escolhido **dentro** da transação `BEGIN IMMEDIATE` (`avoid_codes` carrega os códigos que só existem na base de conhecimento). Depois: **1,00 tentativa**, p95 **108 ms**, máx 116 ms (mesmo teste). Atomicidade e unicidade preservadas (teste com 6 janelas × 10 criações: 60 códigos distintos e contínuos).

### C3 — Base de conhecimento vinculada: conflitos e numeração
Com 1.500 prompts publicados, medido em processo e **sem concorrência**: `prompt_conflicts` **3,27 s** por chamada (lia cada arquivo inteiro com validação de caminho; roda em toda carga da lista) e `create_prompt` **223 ms** (3 chamadas de sistema por arquivo). Correção: leitura só do **cabeçalho** (512 bytes) de arquivos já enumerados, cache do sha por arquivo enquanto (`mtime_ns`, tamanho) não mudar, e `list_docs` com `os.scandir` (mesmo resultado e mesma ordem — teste de equivalência contra a implementação da rc30). Depois: `prompt_conflicts` **73 ms** (1ª chamada a frio 0,93 s), `create_prompt` **70 ms**.

### C4 — Rede síncrona dentro do event loop (`/api/models`)
A pilha do loop durante um travamento de 262 ms mostrou `urllib.urlopen` em `api_models` (função `async` que chamava a rede direto, `timeout=6` por provedor). Com rede ruim isso para o servidor inteiro por segundos. Correção: executor próprio (`_net_pool`). Teste: o loop não fica parado mais de 0,25 s enquanto a consulta demora 1 s.

### C5 — Lista inteira de prompts
`GET /api/obrain/prompts?light=1` devolvia todos os prompts do projeto e a interface os renderizava de uma vez (com 5.000 prompts: 1,8 s de p50 sob carga e centenas de KB por chamada). Resolvido por paginação (§4).

### Hipóteses investigadas e **descartadas** (com dado)
* **SQLite / lock / WAL:** 0 `database is locked` em todas as rodadas; lock p95 ≤ 0,19 s; retenção p95 ≤ 0,12 s; WAL ≤ 0,1 MB (checkpoint automático sem impacto visível).
* **N+1 e índices:** `EXPLAIN QUERY PLAN` das consultas novas e antigas usa índice (`idx_pr_proj_created`, `sqlite_autoindex_prompts_*`); só há `TEMP B-TREE` para desempate por `id` na página de execuções (≤ 51 linhas). **Nenhuma migration** foi necessária.
* **Event loop:** p95 de atraso 23–46 ms; travamentos > 200 ms: 7 em 5 min, todos explicados por GIL/`CreateProcess`/`api_models` (C4)/gravação de transcrições (ver limitações).
* **Serialização grande:** já tratada na P10.1.12.1 (colunas leves); a lista paginada reduz o restante.

## 4. Paginação (backend e interface)

**Contrato (aditivo; sem parâmetros a resposta é a da rc30):**
* `GET /api/obrain/prompts?project=…&limit=N&cursor=C&q=texto&status=S` → `{ok, items, prompts (=items), next_cursor, has_more, total, total_all, limit, conflicts, next, paged}`.
  * Ordem **natural** dos códigos (P1 < P1.1 < P2 < P10). `limit` padrão 50, máximo 200. `cursor` **opaco** = chave do último item entregue (não posição): inserir/editar durante a navegação **não duplica nem perde** o que já estava na lista. `q` busca (sem diferenciar maiúsculas/acentos de caixa, `casefold`) em código, objetivo, título e **texto** do prompt no **projeto inteiro**; `status` filtra o projeto inteiro; `total` = encontrados, `total_all` = projeto. `conflicts` (lê a base) só na 1ª página. Cursor inválido → 400 `bad_cursor`; limite/estado inválidos → 400.
* `GET /api/obrain/prompts/runs?project=…&limit=N&cursor=C[&report_state=S]` → histórico paginado, **mais recentes primeiro** (`created_at,id`), com `items`/`runs`/`next_cursor`/`total`. Sem `limit`/`cursor`: igual à rc30 (300 mais recentes + tudo que exige ação).
* Isolamento por projeto e autorização idênticos aos existentes (`pkey`, administrador, mesma origem).

**Interface (`ObrainPrompts.jsx`):** 50 por página; "Carregar mais" e carregamento automático ao chegar no fim da lista (`IntersectionObserver`); busca (300 ms de atraso, uma requisição por pausa) e filtro de status globais; contador "50 de 3.003 prompts / 1 de 1 encontrados (3.003 no projeto)"; estados **carregando, vazio (projeto vazio × busca sem resultado), erro com "Tentar de novo"** e erro de "carregar mais"; recarga (após criar/editar/publicar e na reconexão do SSE) mantém tudo que já estava carregado, mesclando por código; o prompt selecionado e seu detalhe sobrevivem a busca/filtro/novas páginas (detalhe por código). **Sem polling novo.** Composer, áudio e captura (Trilha B) não foram tocados; o retorno de relatório, a reanálise e o SSE seguem pelo `execStore` inalterado.

## 5. Resultados em processo (mesma máquina, 40 s por rodada)

Leitores = lista completa (antes) × lista paginada (depois); mesmos escritores. p50 / p95 (ms). Cliente sem pausa no extremo/milhares satura a CPU (190–210% de um núcleo): os números medem **fila**, não custo por operação; o custo isolado está em §3-C3 e na tabela seguinte.

| Operação | Representativo antes | Representativo depois | Extremo antes | Extremo depois | Milhares antes | Milhares depois |
|---|---|---|---|---|---|---|
| lista de prompts (completa → 1ª página) | 19 / 51 | 18 / 39 | 500 / 735 | 325 / 451 | 1825 / 2479 | 1166 / 1714 |
| execuções do projeto (300 → 50) | 40 / 73 | 17 / 37 | 445 / 598 | 244 / 364 | 1335 / 1744 | 785 / 1180 |
| busca (texto) | — | 25 / 46 | — | 449 / 589 | — | 1495 / 2031 |
| vazão total (ops/s) | 140 | 153 | 47,8 | 51,3 | 14,7 | 16,3 |

Custo **isolado** (1 cliente, 1.500 prompts, base vinculada): lista completa 31 ms, **1ª página 21 ms**; `create_prompt` 223 → **70 ms**; `prompt_conflicts` 3.271 → **73 ms**.

Zero erros e `integrity_check` ok em todas as rodadas. Resultado negativo honesto: **sob carga sem pausa com 5.000 prompts, a página ainda leva ~1,2 s (p50)** — a fila (CPU/GIL do processo único) domina; a paginação reduz o trabalho, não elimina a contenção. Em uso real (1 usuário, pausas) a 1ª página custa dezenas de ms.

## 6. Soak (HTTP, processo real do app)

Soak de **60 min** (perfil extremo original: 6 agentes, 3 leitores, 2 janelas SSE com reconexão, limite simulado, reanálises com 3 cliques), `scripts/p101121_soak.py`, ntfy simulado `blackhole`, porta 18731, executado no código da trilha A (sem as rotas de voz). Evidência: `p10-1-12-2-evidencias/soak60_final/`.

| Item | Resultado |
|---|---|
| Execuções / concluídas / falhas simuladas / canceladas | 3.109 / 2.518 / 235 / 356 |
| Invariantes (envios duplicados, presas, desfecho errado, falha como sucesso, relatório duplicado/no Brain errado, reanálise duplicada) | **todas 0** |
| Cliques duplos que criaram 2ª tentativa | 0 (882 cliques duplos) |
| `prompts_list` p50 / p95 / máx | 0,19 / 1,42 / 5,24 s |
| `runs_list` (projeto) p50 / p95 / máx | 0,15 / 0,87 / 4,18 s |
| `report_forward` p50 / p95 / máx | 0,23 / 0,89 / 4,99 s |
| `send` p95 / máx | 0,16 / 1,25 s |
| Memória (RSS) início / p50 / máx / fim | 136 / 242 / 296 / 294 MB |
| Threads do processo (máx) | 3 |
| Erros HTTP | 2: `/api/obrain/config` ×1 (sonda de prontidão na subida do servidor) e `sim_text` ×1 (simulador; **não classificado**, 1 em 12.346) |

Comparação com a rc30 (mesma bancada): `runs_list` p95 12,3 → 0,62 s; `report_forward` p95 21,3 → 0,89 s; timeouts de 60 s: 6 → 0. Eventos SSE duplicados (41.346) são esperados no contrato (reconexão com reenvio) e o cliente deduplica.

Soak de verificação de **5 min no commit integrado** (A+B, porta 18746): 315 execuções, invariantes todas 0, `prompts_list` p95 0,26 s, `report_forward` p95 0,55 s, máx 2,5 s, RSS máx 293 MB; único erro HTTP: sonda de prontidão.

## 7. Testes

* `test_p10_1_12_2_performance.py` (**22 testes**): paginação em ordem natural completa/sem duplicar, cursor/limite inválidos, **inserção e edição durante a navegação**, busca/filtro globais (corpo, acento, `%` literal), isolamento por projeto, execuções paginadas, contrato HTTP aditivo (+ auth), **concorrência real SQLite** (6 escritores + 4 leitores por 4 s: 0 erros, códigos únicos, `integrity_check`), fila FIFO, **isolamento do pool** (push travado não ocupa o pool; antes 5,7 s, depois 0,01 s), limite de pendentes, disjuntor, `/api/models` fora do loop, numeração sem colisão (60 criações = 60 chamadas), pai/códigos da base pulados, `list_docs` equivalente à rc30, conflitos com cache/arquivo grande.
* E2E (Playwright, Chromium) `scripts/p101222_e2e.py`: 3.000+ prompts, carga inicial 50, "Carregar mais", rolagem automática (400 carregados sem duplicata, prefixo exato da ordem do servidor), seleção preservada, busca global por texto de item fora das páginas, estado vazio, filtro, criar/editar em outra janela, recarga, criar pela interface (selecionado), **erro de rede + "Tentar de novo"**, duas janelas, **320/390/430/1280 px × claro/escuro** (sem rolagem horizontal, busca e botão dentro da tela e tocáveis): **tudo OK**.
* Regressão E2E existentes contra o build novo: `p101121_e2e` (falha de análise, reanálise sem reexecutar, duas janelas, 320–1280 × 2 temas, teclado virtual, histórico longo) e `p10112_e2e` (retorno de relatório, SSE, edição, clique duplo, cancelamento, falha, manual, mobile): **tudo OK**.
* Suíte Python completa, lint e build: 1923 passed, 4 skipped, 0 failed no commit integrado (ver `P10_1_12_2_13_INTEGRACAO_rc31.md`); lint e build ok.

## 8. Segurança e higiene encontradas (ação do proprietário recomendada)

1. **Tópico ntfy padrão fixo no código** (`NTFY_TOPIC = "mlute-claude-7q2x9k"`, servidor `ntfy.sh`): toda instalação/rodada de teste tenta publicar notificações nele. Os soaks anteriores (inclusive os meus primeiros 4 diagnósticos, antes da higienização) podem ter tentado conectar ao ntfy.sh com esse tópico; **todas as conexões ficaram pendentes até o timeout (sem resposta)**, e não há registro de entrega. Mantive o padrão (decisão de produto), mas o servidor de teste agora **sempre** neutraliza o tópico (`off`, ou simulado local `blackhole`/`fast`).
2. O ambiente de desenvolvimento tem `OPENAI_API_KEY`; o servidor de teste herdava e `GET /api/models` consultou `api.openai.com/v1/models` **de verdade** (listagem somente leitura, sem custo, uma vez por subida de servidor) em ~3 rodadas de diagnóstico/12 min. Corrigido na bancada (variáveis com `API_KEY/TOKEN/SECRET/PASSWORD` removidas).
3. A varredura de `index.html` pelo Tailwind emite avisos `css-syntax-error` por seletores `:visible` em scripts de E2E (anterior a esta trilha; sem efeito).

## 9. Limitações e pendências (honestas)

* `flush_transcripts` grava **todas** as transcrições com `fsync` **dentro do event loop** ao fim de cada envio (225 ms medido; cresce com o histórico). Corrigir exige snapshot imutável das transcrições para gravar em outra thread sem condição de corrida — mexe no núcleo do Órbita e ficou fora desta trilha (risco de perda silenciosa). Recomendo trilha própria.
* `subprocess` do CLI (`CreateProcess`, ~240 ms no Windows com antivírus) bloqueia o loop pontualmente: inerente ao `asyncio` no Windows.
* A 1ª chamada a frio de `prompt_conflicts` com 1.500 arquivos ainda leva ~0,9 s (depois: 70 ms, cache).
* Interface: a lista continua montando todos os itens **já carregados** no DOM (sem virtualização); com ≥ 5.000 itens carregados manualmente a rolagem pesa mais. Não é o caminho normal (50 por vez).
* Busca por texto usa varredura no SQLite (`casefold` em Python por linha): linear no nº de prompts do projeto (≈ 50 ms com 1.500; ~0,4 s sob carga com 5.000). Sem índice de texto completo (exigiria migration; não justificada).
* A lista de execuções na interface continua carregando as 300 mais recentes + pendentes; o histórico completo por cursor existe na API, mas a interface ainda não o expõe (o histórico por prompt já é completo via `?code=`).
* iPhone/Safari físico, macOS e Tailscale não foram testados (indisponíveis nesta bancada); emulação ≠ homologação real.

## 10. Migrations, compatibilidade e rollback

* **Nenhuma migration.** Esquema continua **v10**; nenhum índice novo; API **aditiva** (campos novos e parâmetros opcionais); o cliente antigo funciona sem alteração.
* Rollback: reverter o commit desta trilha (ou reinstalar a rc30). Não há dado para restaurar; a rc30 abre o banco normalmente.
* Para B/integrador: se B precisar de armazenamento, usar a v12 reservada (esta trilha **não** usou a v11).

## 11. Arquivos alterados e **compartilhados** (para o integrador)

| Arquivo | Mudança | Compartilhado? |
|---|---|---|
| `claude_web.py` | `notify()` (executor próprio, disjuntor), `api_models` fora do loop | **Sim** — arquivo central; hunks localizados (≈ linhas 1230–1290 e 13220–13300) |
| `cw/obrain/store.py` | `list_prompts_page`, `list_prompt_runs_page`, cursor, `avoid_codes` | não é de B |
| `cw/obrain/service.py` | `create_prompt` atômico, `prompt_conflicts` com cache | não é de B |
| `cw/obrain/routes.py` | parâmetros de paginação em `prompts` e `prompts/runs` | não é de B |
| `cw/obrain/kb.py` | `list_docs` (scandir), `read_head` | não é de B |
| `frontend/src/components/obrain/ObrainPrompts.jsx`, `obrain.css` | lista paginada, busca, filtro | **somente** estas; composer/áudio/captura intocados |
| `scripts/p10112_server.py`, `p101121_soak.py` | higiene de ambiente, ntfy simulado, `--paged/--think/--preseed`; gancho de trace opcional | bancada |
| novos: `scripts/p101222_{trace,perf,kb_bench,e2e,resumo_soak}.py`, `test_p10_1_12_2_performance.py`, esta doc e `p10-1-12-2-evidencias/` | | |

`static/index.html` aparece modificado por build (artefato): **não comitado**.

## 12. Reprodução

```powershell
# bancada (porta/dados isolados); ORBITA_BENCH_NTFY = off | blackhole | fast
$env:ORBITA_BENCH_NTFY='blackhole'; $env:ORBITA_PERF_TRACE='C:\Users\mlute\orbita-bench\performance\depois\trace'
python scripts\p101121_soak.py --minutes 60 --port 18731 --out C:\Users\mlute\orbita-bench\performance\depois --python .\.venv-orbita\Scripts\python.exe
python scripts\p101222_perf.py --profile extremo --seconds 40 --out <pasta> --label depois --paged
python scripts\p101222_e2e.py --out <pasta> --port 18731 --data <pasta_dados_do_servidor> --token p1012token
```
