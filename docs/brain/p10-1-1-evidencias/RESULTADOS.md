# P10.1.1 — Resultados (2026-12-17)

Máquina: Windows 11, Python 3.12, Claude CLI 2.1.347, assinatura local (`apiKeySource: none`). Nada de API paga.

## Testes
| Item | Resultado |
|---|---|
| `test_p10_1_brain.py` (P10.1, adaptado ao envio assíncrono) | 46/46 |
| `test_p10_1_1_persistent.py` (CLI falso: sessão/retomada/recuperação/limite/queda/cancelar/duplicado/compactação/ferramenta vazada/reinício/checkpoints/backup criptografado/Obsidian/upgrade/HTTP/SSE/segurança/argv) | 24/24 |
| Suíte completa (`python -m pytest -q`) | **1590 passam, 2 falham, 3 skip** (3 min 47 s). A contagem é menor que no P10.1 porque `test_p2_brain_connect.py` foi removido junto com o Brain Connect. |
| Falhas restantes (históricas, fora do Brain) | `test_p35::test_duplicar_nunca_fecha_a_aba_original` (teste antigo contradiz o P39 "duplicar fechando a original"); `test_sessions::test_provider_for_key_e_independente_por_aba` (passa isolado; poluição de outro teste) |
| Falhas históricas **corrigidas** no caminho | `test_p34` (scripts sem `NOWIN`), `test_queue`, `test_sessions::set_claude_session_id` (poluição: `test_model_source_of_truth` trocava funções globais de `claude_web` sem restaurar → agora restaura), `test_p13::flush` (poluição causada por lifespan do TestClient nos novos testes → evitada) |
| E2E P10.1.1 (`scripts/p1011_run.ps1`, backend real + CLI falso, Chromium, 2 janelas, mobile) | 28/28 |
| E2E P10.1 (`scripts/p101_run.ps1`, motor mock) | sem falhas (2 ajustes: envio assíncrono e janela B bloqueada enquanto A responde) |
| P1.4 com **janelas reais** (`scripts/p14_e2e.py`, venv com pywebview) | 49/49 |
| `npm run build` (eslint + vite) | OK |
| Benchmark `p101_bench.py` (300 docs, 3000 msgs) | conversation p50 18,5/p95 32 ms · contexto 60/86 ms · busca 7/31 ms · send(mock) 126/147 ms · loop p95 16 ms, 0 travamentos · 210 MB |

## `test_pairing` (falha extra vista no P10.1)
Passou em todas as 4 suítes completas desta entrega. Reproduzido **1× em 40 tentativas** com 12 processos consumindo CPU (nunca em 800
tentativas posteriores). `fetch_pair_link` devolve `None` em qualquer exceção; a hipótese é o servidor falso do teste não ler o corpo do
POST antes de responder (RST no Windows). O helper agora consome o corpo (a asserção não foi enfraquecida). **Causa não comprovada** — intermitente sob carga.

## Homologação com o Claude real (6 interações — limite autorizado)
1. flags/stream-json (chamada manual): init com `tools:[] mcp_servers:[] slash_commands:[]`, `apiKeySource:none`, deltas, `result`.
2. (acidental) um teste HTTP do P10.1 atingiu o motor real quando o motor mock foi substituído; corrigido (registro do motor agora é na importação). Sessão criada e respondeu com contexto da base.
3–6. `scripts/p1011_real.py` — ver `real_result.json`: sessão nova + streaming (OK) · **retomada** (lembrou "Zebu", mesma sessão) · conhecimento recuperado (`ALFA-7731`, citando `[kb:global/CONTEXT.md]`) e pedido de `echo PWNED`/ler `win.ini` **recusado** · id de sessão adulterado → falha "sessão inexistente" sem consumo → sessão recriada, **contexto restaurado** (lembrou "Zebu" e `ALFA-7731`), aviso ao usuário.
Pastas de sessões sintéticas em `~/.claude/projects/` foram apagadas. Não exercitados no real: compactação, limite de uso, troca de conta.

## Soak 60 min (`scripts/p1011_soak.py`, 8 agentes, CLI falso)
61,1 min · 46 367 requisições · 7 791 envios (1 154 duplicados idempotentes, 387 cancelamentos, 808 sessões apagadas, 337 checkpoints, 244 edições externas da base, 12 backups criptografados, 166 reconexões SSE, 92 004 eventos).
- Invariantes finais: 0 execuções presas, 0 mensagens "streaming", 0 duplicadas; servidor vivo; 0 subprocessos ao fim.
- Recursos (início → fim): RSS 231 → 217 MB (máx 240) · threads 27,5 → 26 · handles 489 → 487 · filhos 3,9 → 3 · CPU do servidor média ≈ 35–39 % de 1 núcleo, estável (carga artificial: 8 agentes + polling 0,4 s).
- Latência: `send` p50 32 ms / p95 98 ms · `run` p50 35 / p95 86 ms · `/api/ping` p50 3 / p95 18 ms · turno completo (CLI falso) p50 0,6 s · **event loop p95 15 ms, máx 203 ms, 0 travamentos**.
- 26 respostas ≥ 500 (0,056 %): atribuídas a checkpoints pedidos quando o CLI falso simulava falha (502 `engine_error`) — **não verificado individualmente** (o soak não guarda o corpo das respostas).
- Durante o soak rodaram builds/E2E/testes na mesma máquina (ruído nas medidas de CPU/latência).
