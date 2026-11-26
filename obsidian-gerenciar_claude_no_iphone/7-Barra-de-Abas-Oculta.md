# 7 - Barra de Abas Oculta

Remoção da **linha de abas de cima**, deixando no topo apenas a **barra de contexto**:
nome da aba aberta + projeto + funções rápidas (Auto/Plan, Claude/Codex/Gemini, 🌐, ⋯).
Libera espaço vertical (importante no iPhone) e remove a linha poluída de abas.

## Como funciona
- Estado `tabBarMode` (default **`hidden`**, persistido em `localStorage`) + hook
  `useTabBarHidden()` controlam a exibição da `TabBar` (ver seção *Modo responsivo*).
- Em `App.jsx`, a TabBar só renderiza quando visível:
  `{!state.focusMode && !tabBarHidden && <TabBar />}`.
- A **troca de abas** passa a ser feita pelo **Sidebar** (`Sidebar.jsx`), que já lista
  todas as abas (`SWITCH_TAB`), tem botão de nova aba e abre como drawer no mobile.

## Controles realocados para a barra de contexto
Em `frontend/src/components/screens/ChatScreen.jsx` (barra de contexto), quando
a barra de abas está oculta (`tabBarHidden`):
- **Botão ⟨PanelLeft⟩** à esquerda → abre o sidebar (`SIDEBAR_TOGGLE` no mobile,
  `SET_SIDEBAR` no desktop), mesma lógica da antiga `TabBar.jsx`.
- **Botão `+`** (nova aba) à direita, antes do `⋯` → usa `newTab()` de `hooks/useNav.js`.

## Modo responsivo
O estado `tabBarMode` (`localStorage`, default `hidden`) tem 3 valores:
- **`hidden`** — barra de abas sempre oculta.
- **`mobile`** — oculta só no celular (<900px); no PC continua visível.
- **`shown`** — sempre visível (comportamento antigo).

Derivado pelo hook `useTabBarHidden()` (usa `useIsMobile`). Reativar/ciclar no
Menu global (☰) → **"Barra de abas: …"** (`GlobalMenu.jsx`, dispatch `SET_TABBAR_MODE`).

## Melhorias da barra de contexto (quando a barra de abas está oculta)
1. **Badge de alertas** no botão ☰ — ponto âmbar (permissão pendente) ou verde (aba pronta),
   de outras abas. Usa `pending`/`done` de `useNav()`.
2. **Swipe da borda esquerda** abre o sidebar (mobile).
3. **Swipe horizontal** no chat troca de aba (←/→ = próxima/anterior) via `cycleTab`.
4. **Custo da aba ativa** (`usageData.tab_usd[activeKey]`) ao lado do nome.
5. **Toque longo / duplo-clique no título** renomeia inline (`/api/rename`).
6. **Dot de status da aba ativa** (ocupada/permissão/tag/ociosa) — `activeDotColor`.
7. **Dica única** no primeiro acesso ("abas ficam na barra lateral") — `tabBarHintSeen`.
9. **Dropdown rápido `N ▾`** lista as abas para trocar sem abrir o sidebar inteiro.

## Nada é perdido
Abas recém-fechadas (↩), badges de custo por aba, grupos coloridos e overflow (`+N`)
continuam acessíveis no Sidebar.

## Arquivos
- `frontend/src/context/AppContext.jsx` — `tabBarMode` + `tabBarHintSeen`, reducers `SET_TABBAR_MODE`/`TABBAR_HINT_SEEN`
- `frontend/src/hooks/useTabBarHidden.js` — valor derivado (modo + viewport)
- `frontend/src/App.jsx` — render condicional da `<TabBar/>` + dica de primeiro acesso
- `frontend/src/components/screens/ChatScreen.jsx` — sidebar+badge, dot, rename, custo, swipe, dropdown de abas
- `frontend/src/components/GlobalMenu.jsx` — ciclo de modo da barra de abas

Links: [[0-Painel]]
