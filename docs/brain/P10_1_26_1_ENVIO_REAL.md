# P10.1.26.1 — Envio real lento ou preso

## Ambiente afetado (somente leitura, 2026-12-24)
- Instalado e em execução: **0.2.0-rc36** (PID 48664, porta 8765). Nenhum processo do usuário foi encerrado ou reiniciado.
- O servidor respondeu ao `/api/ping` em ~3 ms (p50) e no máximo 28 ms em ~3 min de sonda. O Chrome mantinha **5 conexões permanentes** (18 a 23 min) em `127.0.0.1:8765`. O uvicorn fecha conexões ociosas em segundos, portanto são streams SSE: uma por janela.
- O usuário confirmou o modo de uso: uma área de trabalho do Windows por projeto, cada uma com sua janela do Órbita.

## Causa A (principal): conexões do navegador esgotadas
Cada janela mantém 1 SSE para sempre, e o Chromium abre no máximo 6 conexões HTTP/1.1 por endereço, somando todas as janelas. Na 6ª, todo pedido fica na fila do navegador e nunca chega ao servidor. Isso explica os três sintomas juntos (envio, diagnóstico leve, abrir aba).

Reprodução com Chromium e servidor reais (`scripts/p101261_e2e.py pool`):

| Janelas | Antes: envio / diagnóstico / abrir aba | Depois | Servidor direto |
|---|---|---|---|
| 1 a 5 | 6 a 30 ms | 4 a 36 ms | 2 a 21 ms |
| 6 | **falham os três em 8 s** | 5 / 41 / 21 ms | 2 a 21 ms |
| 7 | **a página nem carrega** | 4 / 35 / 6 ms | 2 a 16 ms |

**Correção:** as janelas do mesmo navegador combinam por `BroadcastChannel` quem fica ao vivo: no máximo 4, visíveis primeiro, depois as usadas por último. As demais pausam e religam ao voltar.

## Causa B (secundária): gravação do histórico dentro do event loop
O fim de turno da escuta ociosa e do Codex chamava `flush_transcripts(force=True)` de forma síncrona. O vigia do app registrou travamentos de 5 s ou mais nesse ponto em 23 e 24/12 (3 dos 8 últimos arquivos `loop-stall`). Com 456 históricos sintéticos (~18 MB, tamanho real), `scripts/p101261_loop.py`:

| Cenário | Antes p99 / máx. | Depois p99 / máx. |
|---|---|---|
| parado | 27 / 44 ms | 27 / 32 ms |
| streaming | 28 / 89 ms | 29 / 125 ms |
| streaming + fim de turno automático | **660 / 755 ms** | **34 / 161 ms** |

**Correção:** `_flush_turn_end()` grava em thread, depois de avisar a tela. Falha de gravação mantém o histórico pendente para nova tentativa.

## Também corrigido
- Nova tentativa de abrir aba repete o `request_id` por 4 min: a aba que já foi criada é devolvida, não duplicada. Abertura recusada (409) deixou de ser devolvida como sucesso na repetição.
- "Sem resposta" distingue `offline`, `no_answer`, `browser_blocked` e `online`. O modal de recuperação sempre oferece "Consultar de novo".

## Testes
- `test_p10_1_26_1_envio_real.py`: 5; no código da rc36, 4 deles falham. `sseSlots.test.mjs`: 5.
- Interface com servidor real, desktop e celular (`p101261_e2e.py flow`): 16 verificações cada, incluindo servidor congelado, queda, reinício isolado e resposta perdida ao abrir aba. Evidências em `p10-1-26-1-evidencias/`.

## Lacunas
- Executor **simulado**: Claude Code real não foi homologado (exige autorização).
- `visibilityState` foi simulado no teste, porque o Chromium headless trata toda página como visível. Falta confirmar com áreas de trabalho virtuais do Windows.
- Às 17:11 o processo real ficou 10 s com 1 núcleo inteiro ocupado, sem captura das pilhas. A gravação do histórico completo contribui (apareceu num pico posterior), mas a causa não está fechada.
- O `loop-stall` também registrou `api_models` e `api_tts_status` em versões anteriores; não reproduzidos aqui.
- Prompt de 128 KB: o servidor confirma em 2 ms, mas a janela leva de 0,7 a 1,1 s para desenhar a mensagem.
- Mais de 4 janelas **visíveis ao mesmo tempo** no mesmo navegador: a excedente avisa que pausou e volta ao ser clicada.
- Janelas abertas antes da atualização continuam com o código antigo até serem recarregadas.

## Rollback
Reinstalar a rc36, que continua publicada. Sem migration nem mudança de formato de dados.

## Teste manual recomendado
1. Atualizar, recarregar as janelas do Órbita abertas no Chrome e abrir 7, uma por área de trabalho.
2. Alternar entre elas e enviar uma mensagem curta em cada uma: o envio deve ser confirmado na hora.
3. Digitar sem enviar, trocar de área, voltar e conferir o texto.
