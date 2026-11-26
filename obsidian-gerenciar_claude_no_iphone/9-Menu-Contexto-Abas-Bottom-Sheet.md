# 9 - Menu de Contexto das Abas — Bottom-Sheet (mobile) + Popover inteligente (desktop)

← [[0-Painel]] · relacionado: [[7-Barra-de-Abas-Oculta]] · [[8-Header-Toolbar-e-Porta-Editavel]] · [[1-Abas/Melhorias]]

## Problema
Ao segurar (long press) uma aba na sidebar, o menu de contexto abria **ancorado no ponto do
toque e crescia para baixo**. Quando a aba estava perto do fim da tela, as últimas opções
("Duplicar aba", "Fechar aba") ficavam **fora da viewport** e inacessíveis no iPhone. Além
disso, segurar selecionava o texto (alças azuis do iOS) e o long press conflitava com o scroll.

## Solução
### Mobile (<768px) — Bottom sheet
- Abre **fixo no rodapé**, ignorando a posição do toque → todas as opções sempre visíveis.
- Reaproveita as classes já existentes `.menu-overlay` / `.menu-sheet` / `.menu-handle`
  (`index.css`), com `max-height: 85vh`, scroll interno e `env(safe-area-inset-bottom)`.
- Estrutura: handle + **nome completo da aba sem truncar** → Renomear, Duplicar aba,
  Mover para grupo → divisor → **Fechar aba** (vermelho).
- **"Mover para grupo"** abre uma **sub-tela dentro do próprio sheet** (estado `sheetView`:
  `'main' | 'groups'`) com a lista de grupos, "Remover do grupo", "Criar novo grupo" e
  botão **Voltar** — evita a lista empurrar as outras opções para fora.
- Fecha: tocar no overlay, **arrastar para baixo** (`useSwipeClose`) ou escolher ação.

### Desktop (≥768px) — Popover com colisão
- Mantém o popover, mas com **flip + shift + size** calculado via `ref` + `useLayoutEffect`
  (`getBoundingClientRect`): se não couber abaixo abre **para cima**; se não couber à direita
  abre **para a esquerda**; `maxHeight` limitada ao espaço livre com scroll interno. Sem
  dependência externa (não usa Floating UI).

### Long press
- `user-select: none`, `-webkit-touch-callout: none`, `touch-action: pan-y` nos itens;
  `onContextMenu` previne o menu nativo.
- Timer **~450ms**; cancela só se o dedo mover **>10px** (não conflita com scroll).
- Feedback visual (`scale(0.98)` no item pressionado) + `haptic(10)`.
- Botão **"⋯"** por aba (sempre no phone, no hover no desktop) como alternativa.

## Arquivos alterados
- `frontend/src/components/Sidebar.jsx` — handlers de long press, botão "⋯", popover com
  colisão (`ctxPopRef`, `popPos`, `useLayoutEffect`) e bottom-sheet com sub-tela de grupos.
- `frontend/src/hooks/useMediaQuery.js` — **novo** hook genérico (`(max-width: 767px)`), para
  não mexer no `useIsMobile` (899px) usado em outros lugares.
- `frontend/src/index.css` — reaproveitadas classes de sheet existentes (sem novas regras).
- `obsidian-.../0-Painel.md` + este arquivo.

## Lógica preservada
As ações (`closeTab`, `duplicateTab`, `startTabRename`, dispatches `GROUP_ASSIGN_TAB` /
`GROUP_CREATE`) **não mudaram** — só a forma de exibição.

## Melhorias (v2)
- **Confirmação de "Fechar aba" dentro do sheet** (mobile): quando a aba está ocupada ou tem
  histórico, abre uma sub-tela `confirmClose` em vez do `confirm()` nativo. `closeTab` ganhou
  opção `closeTab(key, { skipConfirm })` (retrocompatível) + helper `tabUserMsgCount`.
- **Fecha a sidebar mobile** ao Duplicar / Nova aba no grupo (`closeMobile()`).
- **"Criar novo grupo" sem `prompt()`** no mobile: sub-tela `newgroup` com input inline
  (reaproveita `newGroupName`). No desktop mantém `prompt()`.
- **Acessibilidade**: `role="menu"/"dialog"`, `aria-modal`, `aria-label`, foco automático no
  sheet e **focus trap** (`trapSheetTab`).
- **Transição slide** entre telas do sheet (`.sheet-view` + keyframe `sheetViewIn`).
- **Arrasto elástico**: o sheet segue o dedo (handle) e fecha ao puxar >100px (`sheetDrag`,
  `sheetDragY`), substituindo o `useSwipeClose` genérico para não conflitar com o scroll.
- **Reposiciona o popover no `resize`** (desktop) — a colisão recalcula.
- **Menu de contexto de GRUPO** (novo): long-press / botão "⋯" no cabeçalho do grupo abre
  popover (desktop) ou sheet (mobile) com **Nova aba no grupo**, **Renomear grupo**,
  **Excluir grupo**. Reusa `computeCollision` e `mobileSheetWrap`.

### Breakpoints (atenção)
Há dois "mobile" no app: `useIsMobile` = `(max-width: 899px)` (layout geral, usado em vários
lugares) e o novo `useMediaQuery('(max-width: 767px)')` = `isPhone`, que decide **sheet vs
popover** só neste menu. Não unificar sem revisar os outros usos.

### Deixado de fora (proposto, não implementado)
- **Swipe-to-close da linha da aba** (#14): conflita com o drag-reorder (`draggable`) e o
  long-press existentes — exige máquina de gestos dedicada; adiado.
- **Teste automatizado (RTL)** (#15): o frontend não tem runner (sem vitest/jest em
  `package.json`); exigiria novas dependências. Verificação segue manual + `npm run build`.

## Verificação
- iPhone 360/390/430px: segurar primeira e última aba → sheet no rodapé com todas as opções.
- "Mover para grupo" → sub-tela → escolher grupo → aba muda de grupo e o sheet fecha.
- "Criar novo grupo" no mobile → input inline → cria e move a aba.
- Fechar aba com histórico → tela de confirmação dentro do sheet.
- Long press no cabeçalho de um grupo → sheet com Renomear/Excluir/Nova aba.
- Segurar não seleciona texto; rolar a sidebar não abre o menu; puxar o handle fecha o sheet.
- Desktop: aba/grupo no rodapé → popover abre **para cima**, inteiro na tela; redimensionar
  a janela com o menu aberto reposiciona.
- `npm run build` (inclui lint) passa.
