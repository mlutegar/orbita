# 10 - Menu da Aba — Modelo do Claude + Fechar aba

Parte de [[0-Painel]]. Relacionado: [[9-Menu-Contexto-Abas-Bottom-Sheet]] (fonte da
função `closeTab` reusada), [[8-Header-Toolbar-e-Porta-Editavel]] (seletor `◆ Claude`).

## O que mudou
Duas opções novas no bottom-sheet "Mais opções" (⋯) de cada aba (`ChatScreen.jsx`),
além de uma reorganização visual com ícones **lucide** uniformes.

### 1. Modelo do Claude (ver + trocar, **por aba**)
- Novo item no topo do menu (logo abaixo do custo): **"Modelo: `<nome atual>` ›"**,
  visível só quando a aba usa Claude (`tabProvider === 'claude'`).
- Toca → **subtela dentro do próprio sheet** (padrão `sheet-view` + botão "‹ Voltar",
  igual ao menu de contexto das abas) listando os modelos.
- A lista **não é hardcoded na UI**: vem do endpoint já existente **`GET /api/models`**
  (`claude_web.py`, `_CLAUDE_MODELS_FALLBACK` ou a API real da Anthropic quando há
  `ANTHROPIC_API_KEY`). Cada item mostra `name` + `description`; o atual recebe ✓.
- Ao escolher → `POST /api/tab_model { key, model }`:
  - **salva por aba** em `session_meta[key]["claude_model"]` (persiste após recarregar);
  - o modelo é de fato **passado ao SDK** via `ClaudeAgentOptions(model=...)` em
    `open_session`/`_reconnect_client` (antes o Claude ignorava o modelo!);
  - **aba ociosa** → reabre a sessão na hora (contexto preservado via
    `claude_session_id`), modelo vale já;
  - **aba ocupada** → só persiste e responde `deferred:true`, sem interromper a tarefa
    atual; aviso "será usado a partir da próxima mensagem";
  - broadcast `tab_model_changed` atualiza o header `◆ <modelo>` e o estado da aba;
  - toast de confirmação "✓ Modelo alterado para X".
- Outras abas **não** mudam (modelo é por aba, não global).

> Observação: o "Auto" que aparece no header é o **nível de permissão**
> (`perguntar/edicoes/tudo`), não um seletor de modelo — por isso não há "modelo Auto".

### 2. Fechar aba
- Último item do menu, após um **divisor**, em **vermelho** (`menu-item--danger`) com
  ícone `Trash2`.
- **Reusa** `closeTab(key, { skipConfirm:true })` de `hooks/useTabActions.js`
  (mesma função do menu de contexto da sidebar).
- Ociosa → fecha direto + toast "Aba fechada" com **"Desfazer"** (~5s) que reabre via
  `POST /api/sessions/open`.
- Ocupada → `ConfirmDialog` ("Esta aba está executando uma tarefa… Fechar mesmo
  assim?") com "Cancelar"/"Fechar aba"; confirmar interrompe (`/api/close` faz
  `_detach_provider_client`).
- Pós-fechamento (reducer `case 'closed'`): navega para a **aba mais recente do mesmo
  grupo** da aba fechada → senão "Sem grupo" → senão qualquer; se não sobrar nenhuma,
  tela de projetos (picker). Sidebar e contadores de grupo atualizam via estado.

### 3. Visual / mobile
- Emojis trocados por ícones lucide do mesmo tamanho/cor (`History`, `FileText`,
  `Star`, `Download`, `Globe`, `Telescope`, `Cpu`, `ChevronRight`, `Check`, `Trash2`).
- `.menu-sheet` passou a usar `max-height: 85dvh` (com fallback `85vh`); scroll interno
  e `padding-bottom: env(safe-area-inset-bottom)` já existiam — "Fechar aba" nunca fica
  escondido no mobile (390px).

## Arquivos tocados
- `claude_web.py` — `claude_model_for_key`/`set_claude_model_for_key`, `model=` em 4
  `ClaudeAgentOptions`, endpoint `POST /api/tab_model` + rota, broadcasts de modelo da aba.
- `frontend/src/components/screens/ChatScreen.jsx` — item "Modelo", subtela, "Fechar
  aba", reorganização + ícones lucide, header `◆ <modelo>`.
- `frontend/src/context/AppContext.jsx` — action `SET_TAB_MODEL`, evento
  `tab_model_changed`, navegação group-aware no `case 'closed'`.
- `frontend/src/index.css` — `85dvh`, `.menu-divider`, `.menu-item--danger`.
- Reuso: `useTabActions.closeTab`, `Flash` (toast+ação), `ConfirmDialog`/`UiActionsContext`,
  `ModelsPanel` (padrão de fetch `/api/models`).

## Como testar
1. Trocar o modelo numa aba Claude, enviar mensagem e conferir no `claude_web.log` o
   `--model`/opção do SDK; abrir 2ª aba e ver que manteve o modelo antigo; recarregar e
   confirmar persistência.
2. Trocar com a aba ocupada → tarefa atual não para; aviso "próxima mensagem".
3. Fechar aba ociosa e usar "Desfazer"; fechar aba ocupada e confirmar o aviso + interrupção.
4. Mobile 390px: menu inteiro (incl. "Fechar aba") acessível com scroll.
