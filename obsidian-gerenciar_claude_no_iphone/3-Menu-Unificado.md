# 3 - Menu Unificado (um só menu em todo o app)

Voltar ao [[0-Painel]].

## O que é
Antes havia **dois menus "sheet"** distintos:
1. `GlobalMenu` (☰) — menu global, montado no `App.jsx`, controlado por `state.menuOpen`,
   acessível (role="menu", Esc, navegação ↑/↓), presente em todas as telas.
2. Um menu **local da `PickerScreen`** (tela de escolher projeto), aberto pelo botão "⋯",
   com estado `useState` próprio e itens parcialmente duplicados.

Agora existe **apenas o `GlobalMenu`**. O botão "⋯" da tela de projetos abre o menu global.

## Implementação
- `frontend/src/components/screens/PickerScreen.jsx`
  - Removidos o estado local `menuOpen`/`closeMenu` e todo o bloco do menu-sheet local.
  - O botão "⋯" agora faz `dispatch({ type: 'SET_MENU', open: true })`.
  - As 4 ações exclusivas da picker são registradas no `UiActionsContext` (mesmo padrão de
    `openUsage`), via `register(...)`:
    - `createFolder` → `register('createFolder', createFolder)`
    - `saveStateNow` → `register('saveState', …)`
    - `restartApp` → `register('restartApp', …)`
    - `shutdown` → `register('shutdownApp', …)`
  - Como a `PickerScreen` fica sempre montada (só escondida via `active`), os handlers
    permanecem válidos mesmo com o menu aberto de outra tela.
- `frontend/src/components/GlobalMenu.jsx`
  - Na seção **Sistema**, adicionados: 💾 Salvar estado agora, 🔄 Reiniciar aplicação
    (`--warn`), ⏻ Encerrar aplicação (`--danger`), todos via `invoke(...)`.
  - 📁 Criar nova pasta aparece **apenas** quando `screen === 'picker'` (ação dependente do
    contexto da tela de projetos).
  - Itens já existentes no `GlobalMenu` (Configurações, Portas do sistema, Portas dos
    projetos, Ver uso/custo) **não** foram duplicados.

## Observações
- Sem mudança de CSS: ambos os menus já compartilhavam as classes `.menu-overlay`,
  `.menu-sheet`, `.menu-item` e variantes `--warn`/`--danger`.
- O menu de contexto de pasta (long-press/right-click) da picker é outra feature e foi
  mantido intacto.
- Padrão de registro de ações: `useUiActions().register` (`context/UiActionsContext.jsx`),
  exemplo original em `components/UsagePanel.jsx`.
