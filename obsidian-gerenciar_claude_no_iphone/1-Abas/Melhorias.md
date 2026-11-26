# Melhorias das abas (implementadas)

Voltar ao [[Painel]]. Relacionado: [[Nome-na-criacao]], [[Referencia-de-projeto]].

Todas as 12 melhorias sugeridas foram implementadas.

## Criação (modal — `PickerScreen.jsx`)
- **#1 Modal consistente** também usado no renomear (ver `TabBar.jsx`).
- **#2 Limpar nome** (botão ×) → volta ao nome da pasta.
- **#3 Mobile**: `autoFocus`, `inputMode`, `autoCapitalize/Correct=off`, `.select()`.
- **#5 Lembrar por projeto**: checkbox → envia `remember` → backend salva em
  `S.labels[norm(path)]`. `/api/projects` expõe `saved_name` para pré-preencher.
- **#6 Emojis**: chips que prefixam o nome sem duplicar (`prefixEmoji`).
- **#7 Templates**: chips `bug/feature/review/refactor/teste/hotfix`.
- **#9 Rascunho**: `sessionStorage` por path; sobrevive a fechar sem abrir.
- **#10 Acessibilidade**: `role=dialog`, `aria-modal`, `aria-labelledby`.
- **#11 Limite**: `NAME_MAX = 60` + contador `n/60`.
- **#12 Toggle**: "Não perguntar" + botão 🏷 no topo (localStorage `picker-ask-name`).

## Exibição (`TabBar.jsx` + `index.css`)
- **#4 Desambiguação**: 📁 projeto sempre visível + sufixo `(2)` por path.
- **#8 Adaptativo**: `.tab-proj` só aparece na aba ativa ou hover; encurta em ≤640px.

## Renomear (modal — `TabBar.jsx`)
- Reusa o padrão do modal (#1), com emojis (#6), limpar (#2) e
  "lembrar para o projeto" (#5 → `/api/rename` com `remember`).

## Backend (`claude_web.py`)
- `api_open`: aceita `label` e `remember`.
- `api_rename`: aceita `remember`.
- `proj_name_for_key`: fallback label-aba → label-projeto → nome da pasta.
- `api_projects`: campo `saved_name` por pasta.
