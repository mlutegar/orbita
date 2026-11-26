# 🚀 Melhorias — scrollbar

Voltar ao [[painel]]. Base: [[scrollbar-sidebar]].

## #1 Popovers da sidebar discretos
`.sb-scroll` aplicado ao menu de contexto (`popChrome`) e ao submenu de grupos
(`Sidebar.jsx`), além da lista e da busca por mensagens.

## #2 Touch (sem hover)
`@media (hover: none)` mostra o thumb sempre (discreto) — no celular o `:hover` nunca
dispara. Combinado com o auto-hide (#5) durante a rolagem.

## #3 Thumb "flutuante"
`border: 2px solid transparent` + `background-clip: padding-box` no thumb → parece mais
fino e com respiro, padrão de scrollbars custom.

## #4 Tokens de tamanho/raio
`--sb-size` e `--sb-radius` no `:root`, usados por `::-webkit-scrollbar` e pelo thumb.

## #5 Auto-hide por rolagem (hook reutilizável)
`frontend/src/hooks/useAutoHideScrollbar.js`: adiciona `.scrolling` ao container por ~800ms
após o último `scroll` e remove depois. Usado na lista da sidebar (`listScrollRef`).
CSS: `.sb-scroll.scrolling` mostra o thumb. Reutilizável em chat/terminal.

## #6 Utilitário `.no-scrollbar`
Classe única para esconder a barra por completo (padroniza `.rail-scroll`/`.tabbar`).

## #7 Teste visual (nota)
Regressão visual precisaria de Playwright (dark/light × curta/longa). Não adicionado para
não trazer dependência pesada — documentado como opção futura.

## #8 Contraste do thumb no claro
Tema claro subiu de `.18/.34` para `.22/.38` (mais visível sobre `--card: #fff`).

## #9 Browser embutido (verificado)
`BrowserPanel.jsx` usa `<iframe>` cross-origin → scrollbars pertencem ao site embutido;
nada a estilizar do nosso lado. Sem faixa clara originada pelo Órbita.

## Arquivos
- `frontend/src/index.css` — tokens `--sb-size/--sb-radius`, thumb padding-box, `.no-scrollbar`,
  `.sb-scroll.scrolling`, `@media (hover: none)`, contraste claro.
- `frontend/src/hooks/useAutoHideScrollbar.js` (novo).
- `frontend/src/components/Sidebar.jsx` — hook na lista + `.sb-scroll` nos popovers.

## Verificação
`cd frontend && npm run build` → OK. Manual: rolar a lista no desktop (thumb aparece ao
rolar/hover e some) e no celular (thumb discreto sempre), dark e light.
