# 🩹 Faixa clara na sidebar (scrollbar nativa)

Voltar ao [[painel]].

## Sintoma
Sidebar aberta: faixa vertical cinza-clara/branca na borda direita, só na área rolável da
lista de grupos/abas (do campo "Buscar aba ou grupo…" até "SEM GRUPO"). Topo e rodapé,
sem rolagem, não têm a faixa.

## Causa raiz
Barra de rolagem **nativa do Windows** (track claro) do container `overflowY:'auto'` da
lista — `frontend/src/components/Sidebar.jsx:1040` (div sem className, só estilo inline).
Sem estilização de scrollbar e sem `color-scheme`, o Chromium/Edge/Electron no Windows
pinta o track com a cor clara do SO. Não era borda/outline nem vão de box-sizing
(`box-sizing: border-box` global já existe).

## Correção — `frontend/src/index.css`
1. `color-scheme: dark` no `:root` e `light` no `body.light` → controles nativos seguem o tema.
2. Tokens `--sb-thumb` / `--sb-thumb-hover` por tema (track sempre transparente).
3. Scrollbar **global** (`*`, `::-webkit-scrollbar*` + Firefox `scrollbar-width/color`) usando
   os tokens → chat, terminal, menus e modais ficam coerentes. `.rail-scroll` e `.tabbar`
   continuam ocultando a barra (maior especificidade).
4. Variante `.sb-scroll`: thumb transparente em repouso, visível no `:hover`/`:focus-within`;
   `scrollbar-gutter: stable` evita o "pulo" de largura.

## Correção — `frontend/src/components/Sidebar.jsx`
`className="sb-scroll"` no container rolável da lista (linha ~1040) e nos resultados de
busca por mensagens (~1230).

## Melhorias (polish) — [[melhorias-scrollbar]]
Pacote de 9 melhorias aplicado sobre o fix base (touch, auto-hide, tokens, etc.).

## Verificação
- `cd frontend && npm run build` → OK (lint + vite).
- Manual: abrir sidebar em dark e light, lista curta e longa — sem faixa clara, scrollbar
  discreta; conferir chat/terminal/menus/modais; testar no Windows.
