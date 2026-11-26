# 🎯 Fonte de verdade: selecionado × real

Voltar ao [[painel]]. Antes: [[causa-raiz]].

## Dois campos por aba
- **selectedModel** (`claude_model`): o que o usuário escolheu (ou vazio = **Auto**/default).
- **actualModel** (`claude_actual_model`): o que a sessão REPORTOU no `init`/`result` do SDK.

## De onde vem o `actualModel`
- Evento `init` do Claude Code (stream-json / SDK `SystemMessage`): `data["model"]`.
- Fallback defensivo: `ResultMessage.model`, se o SDK expuser.

## Exibição no header
- **Auto** (sem modelo próprio): `Auto · <real>` (ex.: `Auto · Opus 4.8`).
- **Manual**: `<real>`.
- **Divergência** (manual e `selected ≠ actual`): aviso discreto
  `⚠ Selecionado: … · em uso: … — Aplicar` + ação que aplica o selecionado.
- **Tooltip**: ID técnico completo do modelo.

## Custo
`total_cost_usd` do SDK já reflete o modelo real → nada a recalcular. Preço por MTok
estruturado vive na fonte única `_CLAUDE_MODELS_FALLBACK` (`/api/models`).

Próximo: [[fix-backend]] e [[fix-frontend]].
