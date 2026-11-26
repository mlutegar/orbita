# 🚀 Melhorias — modelo real por aba

Voltar ao [[painel]]. Base: [[fonte-de-verdade]], [[fix-backend]], [[fix-frontend]].

Nove melhorias implementadas sobre o fix inicial:

## #1 Modelo real por mensagem
Cada resposta carrega o `model` (de `claude_actual_model_for_key`) — `_handle_msg` carimba
no evento `assistant`. Badge discreto no header da mensagem (`Message.jsx`).

## #2 Custo estimado quando o SDK não retorna `total_cost_usd`
`_estimate_cost(model, usage)` usa tokens × preço do modelo real (`_claude_price_for`).
Marcado com `~` no resumo da tarefa e no badge de custo da aba (`cost_estimated`).

## #3 Validação do modelo selecionado
`api_tab_model` compara com `_known_claude_model_ids()` (cache + fallback) e devolve
`unknown: true`; o front mostra aviso de que a conta pode não ter acesso.

## #4 Normalização de IDs (anti-falsa-divergência)
`_norm_model_id` (backend) e `normModel` (frontend, `utils/model.js`) removem região
bedrock, prefixo de provider, sufixo de versão e **sufixo de data** (`-YYYYMMDD`).
Usado na comparação selecionado × real.

## #5 Cache de `/api/models` com TTL
`_MODELS_CACHE` + `_MODELS_CACHE_TTL = 300s`; `?refresh=1` força revalidação.

## #6 Fonte única de preço no backend
`_CLAUDE_MODELS_FALLBACK` com `input_mtok`/`output_mtok`/`context`; `_claude_price_for`
resolve preço (com normalização). Base da estimativa (#2).

## #7 Testes de frontend (sem framework)
Lógica pura extraída para `frontend/src/utils/model.js` e testada em
`frontend/src/utils/model.test.mjs` (`node src/utils/model.test.mjs`): normalização,
Auto, divergência confirmada, divergência só por data (não conta), não-confirmado.

## #8 Telemetria de divergência
`set_claude_actual_model_for_key` loga `[model] divergencia key=… selecionado=… real=…`
quando os ids normalizados diferem.

## #9 Indicador "sessão retomada"
`_ACTUAL_CONFIRMED` marca abas cujo init/result já rodou nesta execução. Enquanto não
confirmado, o `actualModel` exibido é o "último conhecido" (tooltip avisa) e a divergência
**não** dispara. Flag `claude_actual_confirmed` vai nos payloads `load`/`hello` e no
evento `tab_actual_model` (`confirmed`).

## Como testar
```
python test_model_source_of_truth.py          # backend (8 casos)
cd frontend && node src/utils/model.test.mjs   # frontend (7 casos)
cd frontend && npm run build                   # lint + build
```
Ver [[testes-e-verificacao]] para o roteiro manual.
