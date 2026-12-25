# P10.1.25 (parte A) — Tela inicial e modos Abas/Brain

- **Data:** 2026-12-25 · **Branch:** `feat/p10.1.25-home-modos` (worktree `orbita-wt-p10125`, sobre a master `8038101`, rc38) · **Status:** implementado e validado em navegador com API simulada; **não integrado, sem tag, sem release**.
- **Escopo desta parte:** Home, alternador de modo, preferência "Ao abrir o Órbita" e links diretos. **Fora (parte B, pendente):** comandos naturais e voz do P10.1.25; P10.1.21 (reorganização de projetos) e P10.1.16 (perfis).

## 1. Diagnóstico da navegação anterior (verificado no código)

- Não havia roteador: a "tela" é `state.screen` (`AppContext`), valor inicial `'picker'`. Todas as telas ficam **montadas** em `#screens` e só a ativa recebe `.on` (`.scr`); por isso trocar de tela não perde composer, rolagem nem estado.
- Ao chegar as abas pelo SSE (`hello`/`load`), o reducer manda para `'chat'` se não há aba ativa, se é a aba ativa ou se `openingNew`. Era assim que o app "caía" no chat; o Brain só era alcançado pelo botão Brain da barra lateral (`SET_SCREEN 'obrain'`) ou pelo ícone do Brain no cabeçalho do chat.
- Brain: `ObrainScreen` (lazy, sempre montada), seleção em `obrainStore` (`obrain_ui_v1`); a barra lateral única (P10.1.7) lista os Brains. "Abrir aba técnica" nasce com `HOLD_SCREEN` para não sair do Brain; "Voltar ao Brain" (`ExecTabBanner`) faz `SET_SCREEN 'obrain'`.
- `?t=` é **só o token de acesso** (`api.js`); os destinos reais por URL são `?key=` (aba), `?orbita_file=`/`?orbita_files=` (Telegram), `?tab=` (tarefas em segundo plano), `#pair`, `#updates` e `?w=<id>` (janela secundária).
- UpdateGate/Tailscale/PWA: não foram tocados. O aviso de atualização (`UpdateBanner`) continua igual.

## 2. O que mudou

| Item | Arquivo |
|---|---|
| Tela Home (`screen: 'home'`) | `components/screens/HomeScreen.jsx`, `components/home.css` |
| Alternador Início \| Abas \| Brain | `components/ModeSwitch.jsx` |
| Regras puras (testáveis) | `utils/startScreen.js`, `utils/homeSummary.js` (+ `startScreen.test.mjs`) |
| Preferência | `hooks/useStartPref.js`, `components/settings/StartPrefCard.jsx` |
| Integração mínima | `App.jsx` (monta Home e faixa mobile), `AppContext.jsx`, `Sidebar.jsx` (+3 linhas), `SettingsScreen.jsx` (+2 linhas), `useBrowserBack.js` (+`'home'` como tela-base) |

`ObrainScreen.jsx`, o composer e a lógica interna da barra lateral **não foram alterados**.

### Decisões de navegação
- **Modo é derivado da tela:** `home` → neutro; `obrain` → Brain; qualquer outra → Abas. O alternador só faz `SET_SCREEN`: nenhuma tela é desmontada, nada é reiniciado (sessões, execuções, rascunhos, rolagem e seleção ficam como estavam).
- **Abas** volta para a **última tela de Abas** (`lastAbasScreen`, guardada no reducer); se a aba sumiu, cai no chat da aba ativa ou em Projetos (`abasTarget`).
- **Onde fica o alternador:** desktop = topo da barra lateral (e botão Início no modo recolhido); celular = faixa fina (40 px) no topo de todas as telas, que **some com o teclado aberto** (para não roubar altura do composer) e na barra lateral deslizante fica oculto (duplicado).
- **Home:** dois botões grandes (Abas: "Sessões do Claude Code" + abertas/em execução/aguardando autorização; Brain: "Gestão de projetos" + execuções ativas/relatórios aguardando análise), recentes (últimas abas e últimos Brains) em lista simples e aviso discreto de versão nova (link para Configurações › Atualizações; não duplica o banner). Os números vêm do que o cliente **já tem** (abas do SSE, cadastro de Brains, `execStore`); sem polling novo. Contagens do Brain só incluem projetos cujo histórico de execuções já foi carregado.
- **Brain indisponível (não admin):** o botão Brain, os Brains recentes e a aba Brain do alternador não aparecem.

### Preferência "Ao abrir o Órbita" (Configurações › Geral)
`Mostrar tela inicial` (padrão) · `Abrir Abas` · `Abrir Brain` · `Retomar onde parei`. Chave `orbita_start_pref:<id do usuário>` no `localStorage` do app; todas as janelas do mesmo perfil enxergam o mesmo valor na hora (evento `storage`). "Retomar" usa `orbita_last_mode:<id>` (último modo usado, Home não conta).
- **Limitação:** é **por usuário neste aparelho/navegador**, não no servidor. Celular e PC têm cada um a sua. Sincronizar pelo servidor exige coluna no banco (como `users.default_model`) e foi deixado para a parte B.

### Links diretos
`resolveStartScreen` devolve o comportamento anterior (`picker` → o SSE leva ao chat) sempre que a URL tem `?key=`, `?orbita_file(s)=`, `?tab=`, `#pair` ou `#updates`, e em janelas secundárias (`?w=`). Quem chega por `/api/open` já age por ação do usuário (`SET_OPENING_NEW`/`SET_SCREEN`), que desarma a Home. `?t=` sozinho (só o token) **vai para a Home** conforme a preferência — é um ponto a confirmar (ver §5).

### Mecanismo `bootHold`
A tela escolhida na abertura (Home/Brain) é protegida da regra "chegou aba → vá para o chat" por `state.bootHold`, desligado por qualquer `SET_SCREEN` ou por `openingNew`. Sem isso a Home seria trocada pelo chat assim que o SSE chegasse.

## 3. Testes (todos executados nesta branch)

- Unitários (`node --test`): **65 passando em 23 arquivos**, 11 novos em `startScreen.test.mjs` (4 preferências, usuário diferente não herda, links diretos, modo por tela, `abasTarget`, contagens, recentes).
- E2E de navegador (`frontend/e2e/p10-1-25/check.py`, Chromium, API **simulada**, dados sintéticos): **64 verificações OK, 0 falhas** — desktop 1280 e iPhone 390×844, tema claro e escuro: Home padrão, contagens, recentes, alvos ≥ 44 px, sem rolagem horizontal, Abas→Brain→Abas preservando rascunho e aba, Início pelo alternador, faixa mobile some com o teclado, 4 preferências ao abrir (incluindo "retomar" após usar Brain), preferência coerente entre duas janelas, `?key=` e `#updates` ignorando a Home, aviso de versão. Capturas em `docs/brain/p10-1-25-evidencias/`.
- Regressão: `pytest` completo **2003 passed, 5 skipped** (excluído `test_p10_1_4_onboarding.py`, que trava conforme já registrado no backlog; a execução anterior com ele ficou parada em ~21% e foi encerrada); lint+build do frontend OK (os avisos `css-syntax-error` do esbuild vêm do `index.css` existente; `home.css` minifica sem avisos).
- **Não coberto por E2E novo:** "Abrir aba técnica"/"Voltar ao Brain" com servidor real, anexos/ZIP e envio (P10.1.26/26.1). Nada nesses fluxos foi alterado; a verificação é por leitura de código (`HOLD_SCREEN`, `ExecTabBanner`) e pela suíte existente.

## 4. Desempenho
`frontend/e2e/p10-1-25/perf.py` (build + `vite preview`, API simulada, iPhone emulado, 12 execuções de cada, mediana): tela inicial visível em **~201 ms (Home)** contra **~217 ms (tela inicial anterior, simulada com "Abrir Abas")** numa rodada e **~180 ms contra ~178 ms** em outra; FCP 80–104 ms nos dois. Ou seja: **sem diferença mensurável** acima do ruído (±20 ms). Ambiente local simulado, não rede real; a "tela anterior" é a mesma build com a preferência "Abrir Abas", não um build da rc38.

## 5. Limitações e pontos a confirmar
1. Preferência por usuário **no aparelho**, não no servidor (ver acima).
2. `?t=` sozinho abre a Home (só token). Se o proprietário quiser que um link com `?t=` vá direto às Abas, é uma linha em `hasDirectLink`.
3. Com "Abrir Brain" e **nenhuma aba ativa**, iniciar uma execução com a opção "abrir a aba técnica" (não o padrão) mantém o Brain até o primeiro `SET_SCREEN`; o padrão (permanecer no Brain) não muda.
4. Contagens do Brain só para projetos com execuções já carregadas (sem requisição extra).
5. Aviso de "Claude Code desatualizado" **não** foi levado à Home (exigiria consulta a `/api/claude-runtime`; continua em Configurações).
6. A faixa mobile ocupa 40 px verticais fora do teclado.
7. Não validado em iPhone/PWA reais nem com servidor real (somente Chromium emulado + API simulada).

## 6. Rollback
Reverter os commits do P10.1.25 (só frontend, sem migração, sem dados): `git revert <hashes>` e rebuild. Sem a feature o app volta a abrir em `picker` → chat. As chaves `orbita_start_pref:*`/`orbita_last_mode:*` ficam inertes no `localStorage`. Para desligar sem reverter: preferência "Abrir Abas" restaura o comportamento anterior.

## 7. Dry-run oficial e candidata
- **Executado:** `gh workflow run release.yml --ref feat/p10.1.25-home-modos` no commit `11b4145` (run `51847267083`): jobs **windows**, **mac arm64** e **mac x86_64** = `success` (build + varredura do pacote + selftest do .dmg nos Macs; artefatos `orbita-windows` 28,2 MB, `orbita-mac-arm64` 32,1 MB, `orbita-mac-x86_64` 33,2 MB); job `release` **ignorado** (nada publicado). O runner Intel levou ~55 min (Homebrew ~26 min), sem relação com o código.
- **Não executado:** instalação dos pacotes numa máquina real, abertura do instalador em Mac, atualização automática a partir da rc38.
- **Tags:** última publicada `v0.2.0-rc38`. A branch da P10.1.27.3 (`origin/feat/p10.1.27.3-mensagens-v2`) já traz `VERSION` = `0.2.0-rc39`; esta branch está preparada como **rc40**. Se esta sair antes, renomear VERSION/CHANGELOG para rc39 (e a outra vira rc40). Nenhuma tag foi criada.
