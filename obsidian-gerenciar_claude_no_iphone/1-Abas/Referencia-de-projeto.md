# Referência de projeto sempre visível

Voltar ao [[Painel]].

## Objetivo
Depois de renomear uma aba, ainda poder ver a qual **projeto** ela se refere.

## Solução
Em `TabBar.jsx`, ao renderizar a aba, deriva-se `projFolder` a partir de
`tb.path`. Quando `projFolder !== tb.name`, mostra-se um sub-rótulo discreto
(`.tab-proj`, com ícone 📁) e tooltip com o caminho completo.

Nenhuma mudança de backend necessária — `tb.path` já existe no estado da aba.

## Arquivos
- `frontend/src/components/TabBar.jsx` (span `.tab-proj`)
- `frontend/src/index.css` (estilo `.tab-proj`)

Relacionado: [[Nome-na-criacao]]
