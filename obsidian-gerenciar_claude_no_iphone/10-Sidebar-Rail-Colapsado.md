# 🧭 Sidebar Rail (estado colapsado)

Volta para o [[Painel]].

## Problema
Ao colapsar a sidebar, sobrava uma faixa escura vazia de ~62px à esquerda
(`content` com `width:0` dentro do `<aside class="sidebar collapsed">`), sem
ícones nem ações.

## Solução
O estado colapsado virou um **rail de ícones** (estilo VS Code / Discord / Linear),
com 56px de largura, renderizado só no desktop (≥900px; abaixo disso a sidebar
vira drawer sobre o conteúdo).

### Estrutura (de cima para baixo)
- **Topo:** planeta 🪐 (clica → expande) com ponto de status de conexão
  (verde/vermelho conforme `sseDisconnected`) no canto.
- **Navegação:** Chat, Abas (ponto laranja de notificação), Nova (+),
  Terminal e Produção (badge numérico, `99+` acima de 99).
- **Grupos (rolável):** uma bolinha na cor do grupo; anel animado quando há aba
  em execução (`busy`); barra vertical de 3px na cor do grupo quando a aba ativa
  pertence a ele. Clique → popover com as abas do grupo (nome + custo);
  clique-direito → ações do grupo (menu de contexto existente, `openCtxGroupFromEl`).
- **Busca:** lupa → popover "Buscar aba ou grupo…".
- **Rodapé fixo:** Settings, Menu, Tema e botão de expandir.

### Interação
- Tooltip à direita após ~300ms (`.rail-btn::after` + `transition-delay`).
- Item ativo: fundo `rgb(39 39 42)` + ícone em azul primário.
- Atalho **Ctrl/Cmd+B** alterna (já existia em `useKeyboardShortcuts.js`).
- Estado persistido em `localStorage` (`sidebarCollapsed`, já existia).
- `prefers-reduced-motion` desativa animações.
- Área de clique 40×40px, ícones 20px, gap 8px.

## Arquivos
- `frontend/src/components/Sidebar.jsx` — render path do rail (`const rail`),
  `railButton`, popovers de grupo e de busca, estados `railGroupPopover` /
  `railSearchOpen`.
- `frontend/src/index.css` — classes `.rail-*`, tooltip, animação `railPulse`,
  `prefers-reduced-motion`, `.sidebar.rail { width: 56px }`.

## Não mudou
Sidebar aberta, lógica de grupos/abas, menus de contexto, drag-and-drop,
busca de mensagens e o drawer mobile continuam idênticos.
