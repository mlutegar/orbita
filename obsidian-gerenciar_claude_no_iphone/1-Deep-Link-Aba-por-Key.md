# 1 - Deep-Link de Aba por `?key=`

Voltar ao [[0-Painel]].

## O que é
Suporte a abrir a UI do Órbita **já focada numa aba específica** via query param `?key=`.
Habilita a integração com o **TaskFlow** (`generalmast`): o botão "Abrir no Claude" chama o
backend do TaskFlow, que via proxy faz `POST /api/open` + `POST /api/send` no Órbita e
devolve `openUrl = <público>/?t=TOKEN&key=<key>`; o navegador abre essa URL.

## Implementação
`frontend/src/App.jsx` (`AppInner`): novo `useEffect` que lê `?key=` de `location.search`.
Quando `state.tabs[key]` existe (aba já carregada via `HANDLE_HELLO`), faz
`dispatch({ type: 'SWITCH_TAB', key })` (ativa a aba + tela `chat`) e remove o `key` da URL
com `history.replaceState` para não reativar em recargas.

Depende de:
- `POST /api/open {path, provider}` → `{key}` (cria a sessão e persiste a aba).
- `POST /api/send {key, text}` → envia o prompt (feito pelo backend do TaskFlow).
- Auth por `?t=<TOKEN>` (já existente em `api.js`).

## Observações
- O envio do prompt é **automático** (feito server-side pelo TaskFlow); o front do Órbita só
  precisa **focar** a aba.
- Sem CORS no Órbita: o TaskFlow fala com o `/api/*` pelo **backend** (proxy), não pelo
  navegador. O `window.open` do `openUrl` é só navegação (não sofre CORS).
