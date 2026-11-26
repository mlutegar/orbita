# 8 - Header/Toolbar mobile-first + Porta editável

Voltar para [[0-Painel]]. Relacionado: [[7-Barra-de-Abas-Oculta]], [[3-Menu-Unificado]].

## Problema
No iPhone (~390px, Safari) o header do chat **estourava a largura**: os botões da direita
(🌐, modelo, ⋯) ficavam cortados. Além disso a **porta** exibida (`:5432`) era só um chip que
abria "abrir URL" — **não dava para trocar o número da porta** com validação/recentes.

## Fonte de verdade da porta (NÃO duplicada)
A "porta" é a **porta do dev-server por projeto** (não a porta do backend, que é fixa em
`PORT = 8765`, `claude_web.py:186`).

- Persistência: **`claude_web_ports.json`** (`{ "<path>": [portas], "_manual_keys": [...] }`),
  histórico em **`claude_web_port_history.json`** (últimas 10 por projeto).
- APIs reutilizadas (nenhuma nova criada):
  - `POST /api/ports/project` `{key, ports:[int]}` → salva + registra histórico + broadcast.
    Salvar com lista não-vazia adiciona a key a `_manual_keys` (= "usar como padrão").
  - `GET /api/ports/history?key=` → `{history:[...]}` (recentes).
  - `GET /api/ports/health?key=` → `{health:{"porta":bool}}` (TCP connect = conectado/desconectado).
- Frontend: ports chegam via SSE `hello` → `AppContext` (`tab.ports`); salvar dispara
  `UPDATE_TAB_PORTS`. `localStorage.portMeta` guarda só apelido/favorito.

## O que foi feito

### Porta editável (`PortEditSheet`)
Novo componente `frontend/src/components/chat/PortEditSheet.jsx`. Bottom-sheet no mobile
(classes `menu-overlay`/`menu-sheet`) e modal centrado no desktop (via `@media min-width:900px`).
- Afordância: o chip da porta no header virou `.port-chip-editable` com **sublinhado pontilhado
  + ícone de lápis** (Lucide `Pencil`).
- Input `inputmode="numeric"` pré-preenchido; validação **1–65535** com mensagem clara;
  botões **Cancelar / Salvar**.
- Checkbox **"Usar como padrão (próximas sessões)"** (marcado por padrão → persiste via
  `/api/ports/project`, ativando `_manual_keys`).
- **Recentes (até 5)** de `/api/ports/history`, 1-tap preenche o input.
- Ao salvar: substitui a porta antiga pela nova em `tab.ports`, salva, **revalida o health**
  da nova porta e mostra status 🟢 conectado / 🔴 sem resposta. Se não responder, botão
  **"↩ Voltar para :<anterior>"** restaura a porta anterior.

### Header sem overflow (mobile < 640px)
Em `frontend/src/components/screens/ChatScreen.jsx` (a "Barra de contexto", ~linha 449):
- Causa-raiz corrigida: container com `min-width:0`, `overflow:hidden`, `max-width:100%` e
  `padding-left/right: max(12px, env(safe-area-inset-*))`. `marginLeft:auto` trocado por um
  `.hdr-spacer` (flex:1).
- **Sempre visíveis** no mobile: sidebar, seletor de sessão + status, **porta** (chip editável),
  **seletor unificado modo+modelo** `◆ · Auto ⌄`.
- Para o menu **⋯** (`moreOpen`) foram: `+` (gerenciar portas), 🌐 (browser), nova aba —
  cada um com ícone + nome.
- Classes utilitárias em `index.css`: `.hdr-mobile-only` / `.hdr-desktop-only` (breakpoint 640px).
- Área de toque mínima **44×44px** nos botões do header (via `@media (max-width:639.98px) and
  (pointer: coarse)`).
- No **desktop (≥640px)** nada muda: `⚡ Auto` e `◆ Claude` seguem separados.

### Rodapé + sem scroll horizontal
- "ctrl+k comandos" só no desktop; no mobile um botão **"⌘ Comandos"** (`.footer-cmd-btn`)
  abre a mesma paleta (`dispatch SET_MENU` → `GlobalMenu`).
- `html, body, #root { max-width:100%; overflow-x:hidden }` como salvaguarda.

## Arquivos alterados
- **Novo** `frontend/src/components/chat/PortEditSheet.jsx`.
- `frontend/src/components/screens/ChatScreen.jsx` — header reorganizado, chip de porta
  editável, chip unificado modo/modelo, ações movidas p/ `⋯`, seção "Modelo" no sheet de modo,
  render do `PortEditSheet`, botão "Comandos" no rodapé.
- `frontend/src/index.css` — classes responsivas, estilos do `PortEditSheet`, `.port-chip-editable`,
  `.footer-cmd-btn`, hit-area 44px, `overflow-x:hidden`.
- `obsidian-.../0-Painel.md` + esta nota.
- Build: `cd frontend && npm run build` → `static/`.

## Melhorias (2ª rodada — 12 itens)
Hook central **`frontend/src/hooks/usePorts.js`** (fonte única de save/validate/health/
history/detect/conflict) + `SERVICE_NAMES`, `isValidPort`, `parsePorts`. Elimina duplicação
entre `PortEditSheet` e `ProjectPortsBar`.

- **#1 Reconexão ativa**: ao salvar, se o browser embutido está aberto na porta antiga,
  recarrega automaticamente na nova (`BROWSER_URL`).
- **#2 Health com retry/backoff**: 3 tentativas (0/1.5/3s) com spinner "Verificando… (i/3)"
  antes de declarar 🔴 — evita falso-negativo de serviço recém-iniciado.
- **#3 Detectar no sheet**: botão "🔍 Detectar" (`/api/ports/detect`) preenche a porta real.
- **#4 Conflito antes de salvar**: `/api/ports/conflict_info` avisa "⚠ :NNNN já é usada pelo
  projeto X" (debounce 450ms).
- **#5 usePorts + bug corrigido**: `ProjectPortsBar` lia `j.ports` em vez de `j.history` —
  os "recentes" dele nunca apareciam; corrigido.
- **#6 "Usar como padrão" claro**: desmarcado mostra hint "vale só nesta sessão".
- **#7 A11y**: `role="dialog"`, `aria-modal`, `aria-label`, focus-trap (Tab cicla dentro),
  `aria-live` em erro/aviso/status.
- **#8 Teclado iOS**: `inputmode="numeric"` + `enterKeyHint="done"`, Enter salva.
- **#9 Swipe-to-close** no sheet (`useSwipeClose`, igual aos outros).
- **#10 Toque longo no chip** → abre a URL rapidinho; tap simples edita.
- **#11 Feedback tátil** (`navigator.vibrate`) ao salvar com sucesso.
- **#12 Nome do serviço** no título/hint do sheet (ex.: `:5432 · POSTGRESQL`).

Arquivos extra: `frontend/src/hooks/usePorts.js` (novo), `PortEditSheet.jsx` (reescrito),
`ProjectPortsBar.jsx` (fix history), `ChatScreen.jsx` (long-press no chip), `index.css`
(estilos de detect/warn/hint/service).

## Verificação (Playwright, concluída)
- 360/390/430px: **sem overflow horizontal**; porta `:5432` editável; chip `◆ Auto ⌄` + `⋯`
  presentes; botões desktop-only escondidos.
- Validação: `abc`→vazio, `0` e `70000` bloqueiam Salvar, `5432` habilita; "usar como padrão"
  marcado por padrão.
- Save `5432→5431`: `POST /api/ports/project` persistiu `[5431]`; sem serviço → "🔴 Sem resposta
  em :5431" + "↩ Voltar para :5432"; revert restaurou `5432`.
- Desktop (1100px): `⚡ Auto` + `◆ Claude` separados, rodapé "ctrl+k comandos", sem overflow.

Rodada 2 (Playwright): sheet `role=dialog`/`aria-modal`/`aria-label` ok; título mostra
`:5432 · POSTGRESQL`; input `inputmode=numeric` + `enterKeyHint=done`; botão Detectar presente;
conflito de `:3000` → "⚠ já é usada pelo projeto plataforma-maia"; "usar como padrão" com hint
ao desmarcar; save `5431` → spinner "Verificando… (1/3)" → "🔴 Sem resposta" + "↩ Voltar para
:5432"; config restaurada para 5432.
