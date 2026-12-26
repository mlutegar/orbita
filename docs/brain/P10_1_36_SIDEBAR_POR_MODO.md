# P10.1.36 — Barra lateral por modo (Início | Abas | Brain)

Branch `feat/p10.1.36-sidebar-por-modo`, a partir da `origin/master` `51228b5` (rc40); código no commit `570fe06`. **Só navegação e interface**: nenhum arquivo de backend foi alterado; autenticação, execução, envio e fluxo de relatórios ficaram intactos.

## 1. O que mudou

Desde o P10.1.7 os três modos mostravam a mesma barra (navegação + Brains + abas + fechadas). Agora cada modo tem a sua, com cabeçalho e rodapé comuns:

| Parte | Conteúdo |
|---|---|
| **Cabeçalho comum** | logo Órbita, indicador conectado/desconectado, "Abrir no celular", alternador **Início \| Abas \| Brain** |
| **Barra do Início** | Atalhos (Nova aba, Abrir Brain) · **Pendências** clicáveis · Recentes (abas e Brains) · aviso de atualização |
| **Barra das Abas** | Chat · Todas as abas · Nova · Terminal · busca de aba/mensagem · seleção múltipla · grupos / agrupar por projeto · lista de abas com estado · Arquivos · Fechadas recentemente. **Sem Brains.** |
| **Barra do Brain** | Brains (global + um por projeto, busca) com indicadores · bloco do Brain selecionado (Conversa permanente · Nova sessão do Brain…). **Sem abas.** |
| **Rodapé comum** | Configurações (com bolinha de nova versão) · Abrir no celular · Menu global · tema · alça de redimensionar |

Os itens internos do Brain (Prompts, Mensagens, Memória, Sessão…) continuam nas abas internas da tela do Brain, como antes.

### Modo da barra (`uiMode`)
O modo vem da tela (`modeOfScreen`), **exceto Configurações**: tela global que mantém o modo de onde o usuário veio (senão abrir Configurações no Início trocaria a barra para a das Abas). Fica em `state.uiMode` (reducer, `utils/sidebarModes.js › nextUiMode`); o `ModeSwitch` usa o mesmo valor. Estado de abas, rascunhos e Brain selecionado não são tocados pela troca (nenhuma tela é desmontada).

## 2. Inventário e tabela de destino

Fonte única no código: `frontend/src/utils/sidebarModes.js › SIDEBAR_INVENTORY` e `MODE_BLOCKS`, conferidos por `sidebarModes.test.mjs` (nenhum item sem destino; nenhum bloco em dois modos).

| # | Item da barra antiga (rc40) | Destino | Como continua acessível |
|---|---|---|---|
| 1 | Logo + indicador de conexão | comum | cabeçalho |
| 2 | "Abrir no celular" (ícone do cabeçalho e item do rodapé) | comum | cabeçalho e rodapé |
| 3 | Alternador Início \| Abas \| Brain | comum | cabeçalho (desktop), faixa superior (celular), 3 botões na recolhida |
| 4 | Navegação · Chat | Abas | modo Abas |
| 5 | Navegação · Abas (visão geral, selo de alertas) | Abas | modo Abas, renomeado **"Todas as abas"** (o nome "Abas" agora é do modo) |
| 6 | Navegação · Nova (Ctrl+T) | Abas | modo Abas; atalho "Nova aba" também no Início |
| 7 | Navegação · Terminal | Abas | modo Abas |
| 8 | Navegação · Brain (último usado) | Brain | alternador; "Abrir Brain" no Início; lista de Brains |
| 9 | Seção BRAINS (global + projetos, busca, ponto "respondendo") | Brain | modo Brain (sempre aberta; ganhou indicadores) |
| 10 | Busca de aba/grupo e busca em mensagens | Abas | modo Abas |
| 11 | Seleção múltipla (fechar / mover para grupo) | Abas | modo Abas |
| 12 | Grupos (criar, renomear, cor, reordenar, recolher) e agrupar por projeto | Abas | modo Abas |
| 13 | Lista de abas (estado, custo, menu de contexto, arrastar) | Abas | modo Abas |
| 14 | Abas "Arquivos · projeto" | Abas | modo Abas |
| 15 | Fechadas recentemente (reabrir) | Abas | modo Abas |
| 16 | Configurações (+ bolinha de atualização) | comum | rodapé |
| 17 | Menu global | comum | rodapé |
| 18 | Tema claro/escuro | comum | rodapé |
| 19 | Redimensionar / recolher / expandir | comum | todos os modos |
| 20 | Recolhida: Início | comum | 3 botões de modo no topo da recolhida |
| 21 | Recolhida: grupos com popover, busca | Abas | recolhida no modo Abas |
| 22 | Recolhida: Chat, Abas, Nova, Terminal, Brain | Abas / Brain | recolhida por modo (ver §3) |

Pendências do Início (itens **novos**): ver §4.

## 3. Layouts

* **Expandida (desktop e gaveta do celular):** cabeçalho comum → alternador (só desktop; no celular ele já fica na faixa superior) → corpo do modo → rodapé comum. O corpo do Início rola dentro da barra; no celular os alvos têm ≥ 44 px.
* **Recolhida (desktop):** logo · **3 botões de modo** (Início, Abas, Brain) · corpo por modo · rodapé comum + expandir.
  * Início: Nova aba e um botão de pendências com o **total** como selo (clique expande a barra, onde a lista é clicável).
  * Abas: Chat, Todas as abas, Nova, Terminal, grupos (popover), busca.
  * Brain: um botão por Brain (selo = relatórios aguardando; ponto = execução ativa).
* **Celular:** a gaveta abre como antes (botão de menu da tela, gesto de borda, Esc) e mostra a barra do modo atual. As leituras de dados do Início só acontecem com a gaveta aberta.
* Capturas: `docs/brain/p10-1-36-evidencias/` (desktop claro/escuro, 390 px, 320 px, recolhida nos três modos, lote, aviso de atualização).

## 4. Pendências do Início

Calculadas **no cliente**, por `pendingItems` (puro, testado), com o que o Órbita já tem:

| Pendência | Fonte | Clique leva a |
|---|---|---|
| aguardando você (autorização ou pergunta) | abas do SSE com `permId` | a aba |
| relatórios aguardando análise | `prompt_runs` (`available`/`pending_review`) | Brain do projeto › Prompts |
| execuções interrompidas · recuperáveis | estado real do servidor (P10.1.33, `deriveExecState = interrupted`; retomada ao vivo sai da lista) | Brain do projeto › Prompts |
| **N sessões concluídas podem ser fechadas** | lote do P10.1.32 (`session-wrap`) | abre a lista **com caixas e confirmação** ("Fechar N sessão(ões)" / Cancelar); fecha só os marcados, por projeto, com o mesmo `session-wrap/close` |
| mensagens aguardando resposta | contagem `waiting` de `mensagens` (P10.1.27.3) | Brain do projeto › Mensagens |

Itens zerados não aparecem; sem nenhum, a barra mostra **"Nada pendente"**. Sem Brain liberado (usuário sem acesso), só a pendência das abas aparece.

**Leituras:** uma por Brain (`prompts/runs`, `session-wrap`, `mensagens`), adiadas 250 ms, com cache dos stores existentes, e depois só por evento (`exec_update`, reconexão, janela visível) — o que o P10.1.32/33 já fazia. Nenhum polling e nenhum endpoint novo. A tela de Mensagens também atualiza a contagem ao carregar (`msgWaitStore`).

## 5. Desvios e decisões (leia)

1. **"Conversas do Brain" e "Nova conversa" não existem no produto.** Cada Brain tem **uma conversa permanente** (P10.1; a P10.1.34 trata a sessão dela). Criar várias conversas exigiria backend, fora do escopo. A barra do Brain mostra, para o Brain selecionado, **"Conversa permanente"** e **"Nova sessão do Brain…"**, que abre a aba **Sessão** (reinício com confirmação, P10.1.34). Não é uma nova conversa e o rótulo diz "sessão".
2. "Abas" (visão geral) virou **"Todas as abas"** na barra, para não colidir com o modo "Abas".
3. Configurações **mantém o modo de origem** (§1).
4. O item "Brain (último usado)" da navegação e o `data-testid="nav-brain"` **foram removidos**: o alternador e a lista de Brains cobrem o caso. Scripts antigos de `scripts/p10*_e2e.py` que clicam `nav-brain` ou `sb-brain` **a partir de uma tela de Abas** precisam passar antes por `mode-brain` (ver limitações).
5. O lote do Início aceita 1 ou mais sessões (o da central de prompts mostra a partir de 2); as duas ações usam o mesmo endpoint.

## 6. Testes (números no relatório do prompt)

* `frontend/src/utils/sidebarModes.test.mjs` — 8 testes: tabela de destino sem lacunas, exclusividade dos blocos, modo da barra com Configurações, pendências (contagens, destinos, interrompida vs. relatório, retomada ao vivo, zerado), indicadores por Brain.
* `frontend/e2e/p10-1-36/check.py` — 171 verificações (API mockada, dados sintéticos): desktop claro e escuro, celular 390×844 claro e escuro, 320×640; cada barra mostra só o seu conteúdo; contagens; navegação das pendências; lote com confirmação (só os marcados, por projeto); estado vazio; Configurações mantém o modo; rascunho preservado ao trocar de modo; recolhida nos três modos; aviso de atualização; multi-janela (cada janela com a barra do seu modo); link direto `?key=`; sem erro de página. Resultado em `p10-1-36-evidencias/e2e-resultado.txt`.
* `frontend/e2e/p10-1-36/perf.py` — desempenho (§7).
* Regressão rodada: E2E P10.1.25-A (64 ok), P10.1.32 (61 ok), P10.1.33 (41 ok), Node 76/76, suíte Python **2213 passaram, 5 ignorados, 0 falhas** (raiz `test_*.py`, com `static/assets` buildado), lint e build ok. Nenhum teste instável apareceu nesta execução.

Não coberto por teste automatizado: teclado virtual real em aparelho (o teste cobre a faixa de modos que some com foco em campo, herdada do P10.1.25-A), iPhone/PWA e o app instalado.

## 7. Desempenho

**Método:** build de produção (`vite preview`), API mockada (sem latência de rede), Chromium headless, **20 repetições por cenário, duas rodadas por build**, rc40 (`51228b5`, checkout próprio com `npm ci`) e P10.1.36, em sequência na mesma máquina. Valores em ms; "r1/r2" = rodadas. JSONs em `p10-1-36-evidencias/perf-*.json`; script `frontend/e2e/p10-1-36/perf.py`.

| Medida | rc40 (r1 / r2) | P10.1.36 (r1 / r2) | Leitura |
|---|---|---|---|
| Início visível, desktop (mediana) | 178 / 185 | 174 / 179 | sem regressão |
| Início visível, desktop (p90) | 194 / 201 | 187 / 207 | dentro do ruído |
| Início visível, 390 px (mediana) | 171 / 161 | 164 / 167 | sem regressão |
| First Contentful Paint, desktop / 390 px | 80 / 80 · 86 / 76 | 80 / 72 · 82 / 80 | sem regressão |
| Troca para **Brain** (clique → 2 quadros), desktop | 25,4 / 23,4 | 18,4 / 18,2 | melhor (barra mais leve) |
| Troca para **Abas**, desktop | 26,1 / 26,3 | 34,0 / 33,5 | **+~8 ms** (monta a lista de abas, antes sempre montada) |
| Troca para **Início**, desktop | 23,9 / 24,2 | 24,1 / 25,8 | igual |
| Troca de modo, 390 px (Abas) | 30,6 / 29,1 | 33,2 / 32,8 | +~3 ms |
| Troca de modo, p90 de todas | 31,9 / 32,7 | 33,8 / 33,0 | igual |
| Requisições `/api` até 1,5 s após a Home, desktop | 21 | **29** | +8: por Brain, 1× `prompts/runs`, 1× `mensagens`, 2× `session-wrap` (carga + reconcilia no `reconnected`); 2 Brains no mock |
| Idem, celular (gaveta fechada) | 19 | 19 | nada é lido até abrir a gaveta |

**Leitura honesta:** primeira pintura e troca de modo ficam na mesma faixa (≤ 34 ms, 2 quadros); a única piora medida é a troca para Abas (~8 ms) e o custo de **+4 leituras por Brain** no desktop ao exibir o Início. Com mais Brains o custo cresce linearmente (em paralelo, adiado 250 ms, fora da primeira pintura). Medido com API local simulada: **não** inclui latência real de rede nem o custo do servidor para calcular `session-wrap` (git por execução elegível) — isso é inferência, não medido.

## 8. Limitações

* Início lê os dados de cada Brain uma vez (3 requisições por Brain) ao exibir a barra; com muitos Brains são mais leituras na abertura (uma por Brain por tipo, em paralelo). Um endpoint agregado de leitura reduziria isso; não foi criado para manter o escopo só de front.
* A contagem de mensagens aguardando só se atualiza ao entrar no Início, ao reconectar, ao voltar à janela e ao abrir a tela de Mensagens (o servidor não emite evento de mensagem).
* "Nova sessão do Brain…" não cria conversa (§5).
* Alternar para o modo Abas monta a lista de abas (antes sempre montada): ~+8 ms na troca, abaixo de 2 quadros.
* Scripts antigos `scripts/p10*_e2e.py` (contra servidor real) assumem a barra unificada (`nav-brain`, `sb-brain` visíveis em telas de Abas). Não foram executados nem atualizados aqui.
* O Tailwind lê `frontend/e2e/**` e gera avisos de CSS inofensivos no build (`:visible`); já existiam no rc40 (8) e aumentam com os novos scripts.
* Teclado virtual real, iPhone/PWA e app instalado: não verificados.

## 9. Arquivos tocados (para integração)

Novos: `utils/sidebarModes.js(+.test.mjs)`, `components/SidebarHome.jsx`, `components/obrain/msgWaitStore.js`, `e2e/p10-1-36/*`.
Alterados: `components/Sidebar.jsx`, `components/ModeSwitch.jsx`, `components/obrain/SidebarBrains.jsx`, `components/obrain/ObrainMensagens.jsx` (uma linha), `components/obrain/wrapStore.js` (export), `components/obrain/obrain.css`, `components/home.css`, `context/AppContext.jsx` (`uiMode`), `utils/startScreen.js`, `utils/homeSummary.js` (export).
**Conflito possível com o P10.1.35** (`orbita-wt-p10135`): **só os docs compartilhados** — `CHANGELOG.md`, `ORBITA_STATUS.md`, `ORBITA_BACKLOG.md`, `ORBITA_ARCHITECTURE.md`, `ORBITA_PROMPT_CONTROL.md`, `PROMPTS.md` — e `static/index.html` (não commitado aqui). Nenhum arquivo de código se sobrepõe (o P10.1.35 mexe em `ExecTabBanner`, `ObrainChat`, `SessionRecovery`, `ChatScreen`, `ReceivedResults`, `brainSendStore`).

## 10. Dry-run oficial (`release.yml`, sem `release_tag`)

Run `51995064079` no commit `00814ec` (branch): **windows ✔**, **mac arm64 ✔**. **mac x86_64 (macos-15-intel): não concluiu** — travou duas vezes (a original e uma reexecução, ~20 min cada) no passo "Homebrew (python@3.12 + create-dmg)", anterior ao build, ou seja, antes de qualquer código do projeto; é o travamento já registrado no backlog da rc40. Cancelado manualmente. Esta alteração é só de front/docs, mas a plataforma Intel **não foi verificada** neste prompt: repetir o dry-run antes de integrar.

## 11. Rollback

* Reverter os commits do P10.1.36 (`git revert` dos commits da branch) devolve a barra unificada; não há migração, dado novo nem alteração de backend, então nada precisa ser desfeito em dados.
* Sem reverter: o alternador continua funcionando; apenas as barras por modo dependem de `state.uiMode`. Um estado sem `uiMode` cai no modo derivado da tela (`uiModeOf`).
* `localStorage`: nenhuma chave nova (o `uiMode` não é persistido).
