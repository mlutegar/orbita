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
- O menu de contexto de pasta (long-press/right-click) da picker é outra feature e foi
  mantido intacto.
- Padrão de registro de ações: `useUiActions().register` (`context/UiActionsContext.jsx`),
  exemplo original em `components/UsagePanel.jsx`.

## Melhorias (2ª rodada)
Depois da unificação, foram aplicadas melhorias de UX, acessibilidade e robustez:

1. **Seção "Aplicativo" + divisor**: "Salvar estado", "Reiniciar" e "Encerrar" saíram da
   seção Sistema para uma seção própria; um `.menu-divider` separa as ações destrutivas
   (Reiniciar/Encerrar) para reduzir toque acidental. "Criar nova pasta" entrou nessa seção,
   visível só quando `screen === 'picker'`.
2. **Confirmações no tema do app**: novo `components/ConfirmDialog.jsx` (montado no `App.jsx`),
   registrado como ação `confirm` no `UiActionsContext`. Substitui `window.confirm`/`prompt`.
   - API: `const ok = await invoke('confirm', { title, message, danger })` (→ boolean);
     com `input: { placeholder }` retorna a string digitada (ou `null`).
   - Usado por Reiniciar/Encerrar (danger) e por "Criar nova pasta" (confirm + input num só).
3. **Ciclo de vida global**: `hooks/useAppLifecycle.js` registra `restartApp`/`shutdownApp`
   num ponto global (chamado em `AppInner`), tirando-os da PickerScreen — fim do acoplamento
   implícito "só funciona porque a picker está montada". `createFolder`/`saveState` seguem
   na picker (dependem do estado da tela), mas agora com feedback via **Flash** (toast):
   `dispatch({ type: 'SET_FLASH', ... })` em sucesso/erro — visível de qualquer tela.
4. **Acessibilidade**: ao fechar o menu, o foco volta para o botão que o abriu (☰/⋯);
   itens de navegação ganharam `aria-current="page"` na tela ativa (helper `nav(target)`).
5. **`invoke` não é mais silencioso**: `UiActionsContext.invoke` emite `console.warn` quando
   não há handler registrado para o nome — facilita achar erro de ordem de montagem/nome.

### Arquivos
- Novos: `components/ConfirmDialog.jsx`, `hooks/useAppLifecycle.js`.
- Alterados: `components/GlobalMenu.jsx`, `components/screens/PickerScreen.jsx`,
  `context/UiActionsContext.jsx`, `App.jsx`, `index.css` (`.menu-divider`, `.confirm-*`).
