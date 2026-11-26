# 🎨 Fix — Frontend (React)

Voltar ao [[painel]]. Relacionado: [[fix-backend]], [[fonte-de-verdade]].

## `context/AppContext.jsx`
- Estado por aba agora guarda `actualModel` além de `model` (selecionado).
- `HANDLE_HELLO` e `case 'load'` leem `t.claude_actual_model`.
- Novo evento `tab_actual_model` → atualiza `tabs[key].actualModel`.

## `components/screens/ChatScreen.jsx`
- `selectedModelId` = `activeTab?.model || state.claudeModel`.
- `actualModelId` = `activeTab?.actualModel`.
- `isAutoModel` = aba sem `model` próprio → header mostra `Auto · <real>`.
- `modelMismatch` = manual com `actual ≠ selected` → botão de aviso
  `⚠ Selecionado … · em uso … — Aplicar` (chama `pickClaudeModel(activeTab.model)`).
- Tooltip do header com o ID técnico (`modelTooltip`).
- Menu "Modelo": ✓ marca o `actualModel` ("em uso"); rotula "selecionado" / "Auto"
  conforme o caso; `title` com o ID técnico.

## Custo
Sem mudança client-side: o valor vem pronto do servidor (`total_cost_usd` do SDK = modelo
real). Preço por MTok disponível via `/api/models` para estimativas futuras.

Próximo: [[testes-e-verificacao]].
