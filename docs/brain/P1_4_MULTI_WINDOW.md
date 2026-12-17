# Órbita — P1.4 · Múltiplas janelas nativas (Multi-Window)

Branch: `p1.4-multi-window` (parte de `master` = `0827806`, última versão publicada **v0.2.0-rc21**, pré-lançamento de 2026-12-13).
Status: implementado, testado e documentado. **Não publicado** e nenhum computador atualizado (a publicação depende da revisão destes resultados).

## 1. O que muda para quem usa

| Ação | Como |
|---|---|
| Nova janela | Menu ☰ → **Aplicativo → Nova janela**, ou **Ctrl+N** (Windows/Linux) / **Cmd+N** (macOS) |
| Ver/alternar/fechar janelas | Menu ☰ → **Janelas…** (lista cada janela com a conversa/projeto selecionado) |
| Abrir uma conversa em outra janela | Clique direito na aba (barra lateral ou barra de abas) → **Abrir em nova janela** |
| Mover uma conversa para outra janela | Clique direito na aba → **Mover para nova janela**; ou menu ☰ (conversa ativa) |
| Restaurar janelas ao abrir | Painel **Janelas…** → "Restaurar as janelas da última utilização" (desligado por padrão) |

**Abrir x Mover.** As duas abrem uma janela nova já na conversa escolhida. Em *Abrir*, a janela de origem continua mostrando a conversa (duas visualizações da mesma conversa). Em *Mover*, a janela de origem passa para outra conversa (ou para a lista de projetos, se não houver outra). Nos dois casos a **sessão do Claude é uma só**: nada é duplicado, nenhum prompt é reenviado e nenhuma execução é iniciada. A conversa continua a mesma no servidor; só a *visualização* muda de janela.

"Copiar link da conversa": o Órbita **não tinha** essa função (o link com `?key=` só era gerado externamente, p. ex. pelo TaskFlow), então não foi criado agora: o link teria de levar o token de acesso e isso ampliaria o risco de vazamento sem ganho para este escopo. Nada existente foi removido.

**Fechar uma janela ≠ encerrar o Órbita.**
- Janela **secundária**: o `X` fecha só a visualização. Sessões, execuções, fila, Telegram, celular e Tailscale não são afetados.
- Janela **principal** (a original): o `X` continua só *escondendo* (como já era): o Órbita segue na bandeja e "Abrir Órbita" a traz de volta. Pode ser escondida mesmo com outras abertas.
- Ao fechar a **última** janela visível vale o comportamento anterior (continua na bandeja; aviso na primeira vez).
- **Encerrar de vez** continua sendo só: **Sair** na bandeja, **Encerrar aplicação** no menu, Cmd+Q (macOS) ou a atualização do app.

## 2. Diagnóstico da arquitetura existente (resultado da investigação)

| Pergunta | Resposta (arquivo) |
|---|---|
| Como a janela é criada? | `cw/appwindow.py`: `AppController.run_window` chamava `webview.create_window` (pywebview: WebView2 no Windows, WKWebView no macOS) **uma única vez**, na thread principal, e `webview.start()` bloqueava até o fim. Fallbacks: Edge/Chrome `--app` e navegador padrão. |
| Instância única? | `claude_web.py main()` + `cw/lifecycle.py`: trava de instância (`evaluate_lock`); segunda execução chama `POST /api/app/show` (`activate_existing`) e sai. **Não foi alterado**: abrir janela nova nunca inicia outro processo. |
| Backend local? | `uvicorn.Server` numa thread (`orbita-server`) do mesmo processo; bandeja (`pystray`/`rumps`) e janela na thread principal. Telegram, Agent Gateway e atualizador vivem nesse processo. |
| Processos/janelas | `lifecycle.bind_children_to_job` (filhos do Claude presos a um Job no Windows); `AppController.quit` encerra tudo em até 5 s. |
| Sessões entre clientes | Estado único em `S` (`claude_web.py`): `S.paths`, `S.busy`, `S.drafts`... Cada cliente (celular, navegador, janela) é só uma assinatura do SSE `/api/events`; `broadcast()` envia a todas. Várias janelas já eram possíveis pelo navegador; faltava a janela nativa. |
| SSE com várias telas | Cada janela abre 1 `EventSource`; o servidor monta um `hello` por conexão (otimizado no P1.3: lê só o fim do histórico) e há *replay* por `Last-Event-ID`. |
| Atualizador | `claude_web._quit_for_update` → `AppController.quit()`; o script auxiliar instala e reabre. Agora `quit()` fotografa as janelas antes de destruí-las (restauração). |

Conclusão: **reaproveitar** pywebview e o servidor único; o pywebview suporta várias janelas no mesmo processo e compartilha o mesmo perfil/cookies do WebView2. Nada de trocar de framework.

## 3. Arquitetura implementada

```
                    ┌────────────── 1 processo Órbita ──────────────┐
   celular/Tailscale│  uvicorn (HTTP + SSE)  ·  Telegram · Gateway  │
   ───────────────► │  estado S (sessões, filas, permissões…)       │
                    │  AppController ── Registry (cw/winmgr.py)     │
                    │     ├─ janela "main"  (WebView2/WKWebView)    │
                    │     ├─ janela w1a2…   ┐ cada uma = 1 SSE     │
                    │     └─ janela w9f0…   ┘ no MESMO servidor    │
                    └───────────────────────────────────────────────┘
```

- `cw/winmgr.py` (puro, testável): ids, limite, anti-duplo-clique, validação do que o cliente pode pedir, URL montada no servidor, persistência/restauração com sanitização de geometria.
- `cw/appwindow.py`: `AppController` ganhou `new_window`, `focus_window`, `close_window`, `report_window`, `list_windows`, `_make_window`, `_restore_windows`. A janela principal usa o mesmo caminho das secundárias (`_make_window`).
- `claude_web.py`: `GET /api/app/windows`, `POST /api/app/windows/{new,focus,close,report,settings}`; `_final_flush` também grava as janelas (cobre `os._exit` do "Encerrar aplicação"); contador `sse_connects` em `/api/health/loop`.
- Frontend: `utils/windowScope.js` (estado visual por janela), `utils/nativeWindows.js` + `hooks/useNativeWindows.js` (API), `components/WindowsPanel.jsx` (painel "Janelas"), itens em `GlobalMenu`, `Sidebar`, `TabBar`, atalho em `useKeyboardShortcuts`.

### Decisões
1. **Um backend, N visualizações.** Nenhum processo, servidor, bot, gateway, atualizador ou Claude extra: abrir janela = `webview.create_window` apontando para o mesmo `127.0.0.1:<porta>`.
2. **Estado visual por janela** (`windowScope.js`). O perfil WebView2 é compartilhado (mesmo `localStorage`). Nas janelas secundárias (`?w=<id>`) as chaves `activeKey, tabOrder, fileTabs, sidebarCollapsed, sidebarWidth, recentlyClosed` ganham o prefixo `w:<id>:`. Principal, navegador e celular **não têm `?w=` e ficam byte a byte como antes**. Rolagem e demais estados de tela são do React da própria janela. Rascunhos, tema e preferências globais continuam compartilhados de propósito.
3. **Rascunhos:** continuam por conversa (`draft_<key>`) com o mecanismo existente de sincronização por servidor (`/api/draft` + evento SSE `draft`) e o aviso de conflito (`showConflict`) quando o rascunho do servidor difere do texto local. Duas janelas na mesma conversa usam esse mesmo caminho; não há sobrescrita silenciosa.
4. **Envio duplicado:** o envio continua passando pelas travas existentes do servidor por aba (`send_lock`, fila, `request_id` de abertura de aba). A abertura de janela tem a sua: pedidos repetidos para a mesma conversa em ~1 s devolvem a janela já aberta (`Registry.reserve(dedupe=…)`).
5. **Fechar:** ver seção 1. O `closing` da principal continua cancelando e escondendo; o das secundárias fecha de verdade e remove do registro.
6. **Limite de 5 janelas** (principal + 4). Causa medida: cada janela mantém 1 conexão SSE aberta e o Chromium limita 6 conexões HTTP/1.1 por host, **compartilhadas por todas as janelas do mesmo perfil**. Com 6 janelas, as chamadas de API (`fetch`) ficaram na fila (painel "Janelas" ficou em "Carregando…" no teste). Com 5 sobra 1 conexão. Mitigação futura (backlog): uma só conexão SSE compartilhada via Web Locks + BroadcastChannel.
7. **Restauração** (`orbita_windows.json` em dados do usuário; chaves fechadas: `id, primary, key, width, height, x, y` e o flag): só recria a visualização (mesmos ids, para recuperar o estado visual); nunca guarda texto/prompt, nunca reenvia nada, nunca inicia execução. Geometria passa por `sanitize_geometry` (monitor desconectado → o sistema posiciona; tamanho mínimo/máximo da tela). Conversa que não existe mais → janela abre sem conversa. Desligado por padrão.
8. **Nomes vêm do servidor:** a janela informa só a chave da conversa (`report`); o nome do projeto/conversa é resolvido no servidor.

## 4. Segurança

Todas as rotas de janela: (1) autenticação do middleware (token/cookie, como o resto); (2) **origem TCP loopback** (`_is_local_request`, ignora `X-Forwarded-For`/`Host`) → celular, Tailscale e rede de casa recebem **403**; (3) `Origin` precisa igualar o `Host` quando existir (página externa → 403); (4) só existem se o app roda com janela nativa (senão 404). O cliente envia **apenas** `id` (regex `[A-Za-z0-9_-]{1,24}`) e/ou `key` de uma conversa que **já existe** em `S.paths`; URL, caminho de executável e comandos não existem na API e qualquer campo extra é ignorado. A URL da janela é montada no servidor (`build_url`) com a origem do próprio Órbita e a chave só como valor de *query* codificado. Teto de 5 janelas. O `js_api` do pywebview não ganhou nenhum método novo. Tailscale, firewall e credenciais não foram tocados.

Testes: `test_p14.py` (remoto recusado nos 6 endpoints e em 4 origens; Origin externa; cabeçalhos forjados; URL/comando ignorados; chave inexistente) e E2E real (seção 6).

## 5. Como testar / reproduzir
- Unitários (sem GUI): `python -m pytest test_p14.py test_appwindow.py -q`
- E2E com janelas reais (Windows): `python scripts/p14_e2e.py` (usa `scripts/p14_server.py`: porta 8791, dados descartáveis, abas simuladas, **sem Claude real** e sem tocar o Órbita instalado na 8765).
- Capturas: `scripts/p14_shots.py` captura **só as janelas do Órbita** (`PrintWindow`), nunca a tela inteira (privacidade).
- Benchmark: `scripts/p14_bench.py`; teste prolongado: `scripts/p14_soak.py`.


## 6. Testes

Legenda de tipo: **U** = unitário/simulado sem GUI (`test_p14.py`, roda no CI nas 4 plataformas) · **E2E** = janelas WebView2 **reais** neste Windows 11 (`scripts/p14_e2e.py`, 1 monitor, abas simuladas) · **SOAK/BENCH** = medição neste Windows · **Pendente** = precisa de dispositivo real e **não** foi feito.

Resumo: `test_p14.py` = 49 testes passando; E2E real = 49/49 verificações; suíte completa do repositório = 1615 passam e 5 falham (as **mesmas 5 falhas pré-existentes** de `test_p34`, `test_p35`, `test_queue`, `test_sessions`×2, já listadas no backlog; nenhuma nova). CI `p14-multi-window` verde nas 4 plataformas (macOS Intel precisou de 1 reexecução por instabilidade de tempo do teste **anterior** `test_appwindow::test_activate_existing_com_app_rodando`).

| # | Cenário obrigatório | Evidência | Tipo |
|---|---|---|---|
| 1 | Duas janelas com projetos diferentes | E2E C1: cada janela mostra seu projeto; seleção da principal não muda; lista "Janelas" identifica a conversa de cada uma | E2E |
| 2 | Mesma conversa em duas janelas | E2E C2/C3 (+ captura `c3-mesma-conversa-duas-janelas`) | E2E |
| 3 | Executar e acompanhar pelas duas | E2E C3: o mesmo trecho `[sim n.j]` aparece nas duas janelas; 1 SSE por janela, sem reconexão extra | E2E (execução **simulada**) |
| 4 | Prompts simultâneos em projetos diferentes | E2E C4 (4 abas simulando em paralelo; cada janela recebe a sua); SOAK com 4 abas em paralelo por 60 min | E2E/SOAK (simulado) |
| 5 | Fechar janela durante execução | E2E C5: só ela some, backend e outras janelas seguem, SSE liberado; `test_fechar_janela_nao_toca_no_estado_das_sessoes` | E2E + U |
| 6 | Fechar a janela original mantendo outra | E2E C6: principal fica "oculta", app vivo, outras janelas atualizando, "Mostrar" a traz de volta; `test_fechar_principal_com_outras_abertas_so_esconde` | E2E + U |
| 7 | Abrir conversa em nova janela | E2E C7 (menu da conversa: abre e **mantém** a conversa na origem) | E2E |
| 8 | Mover conversa | E2E C8: abre e a origem troca de conversa; nenhuma aba/sessão nova no servidor | E2E |
| 9 | Acessar pelo celular com várias janelas | E2E C9 (cliente via IP de rede, não-loopback: ping e `health` ok, janelas 403) + SOAK (cliente "celular" assina o SSE pelo IP de rede por 60 min) | **Simulado** (aparelho real: pendente) |
| 10 | Reconectar após perda de rede | BENCH: `/__p14/drop` derruba todos os SSE; todas voltam em ≈2–4,5 s; SOAK: 1 queda a cada 10 min | BENCH/SOAK (simulado) |
| 11 | Telegram com uma única instância | Estrutural: 1 processo Python com N janelas (E2E C14); `test_janelas_nao_iniciam_servicos_nem_processos` garante que o código de janelas não referencia Telegram/Gateway/atualizador/subprocesso e não cria processo. **Nesta bancada o bot do Telegram não estava configurado** (sem token): confirmação com o bot real fica pendente | U + estrutural; **real pendente** |
| 12 | Reiniciar e restaurar | E2E C12: encerra pelo caminho real (`/api/shutdown`), reabre e as janelas voltam com os mesmos ids/conversas, sem execução; `test_restaurar_*` | E2E + U |
| 13 | Atualizar com várias janelas | `test_atualizar_com_varias_janelas_salva_e_fecha_todas` (`_quit_for_update` fecha todas, mantém a saída forçada e grava o estado para restaurar); E2E C13 (encerramento limpo, sem processo sobrando). **Instalador real não foi executado** | U + E2E; **real pendente** |
| 14 | Sem duplicação de processos/sessões/mensagens | E2E C14: 1 processo Python, 4 abas (nada duplicado), nenhum `claude` novo por abrir janelas | E2E |
| 15 | Fechar janela não interfere nas ferramentas | E2E C5/C6 (execução simulada continua) + teste de estado `S` intacto | E2E + U (ferramenta real: pendente) |
| 16 | Cliques repetidos e abertura concorrente | E2E C16: 12 cliques simultâneos = 1 janela; rajada de 12 janelas respeita o teto, sem janela fantasma; `test_cliques_repetidos_uma_janela`, `test_abertura_concorrente_respeita_limite`, `test_reserva_concorrente_nao_duplica` | E2E + U |
| 17 | Segurança contra criação remota | `test_endpoint_remoto_recusado` (6 rotas × 4 origens), `..._origem_externa_recusada`, `..._cabecalho_forjado...`, `..._nova_janela_ok_e_so_chave_existente`; E2E C9/C17 pelo IP de rede real da máquina → 403 | U + E2E |


## 7. Desempenho (esta máquina: Windows 11, 12 CPUs, 16 GB; abas **simuladas**, 4 abas gerando eventos em paralelo; `scripts/p14_bench.py`, 75 s por configuração)

Comparação em condições equivalentes com a **versão atual (master, v0.2.0-rc21)**: 1 janela nativa + (N−1) janelas Edge `--app` (o que se faz hoje com o navegador) contra N janelas nativas da P1.4. USS = memória exclusiva dos processos (RSS conta páginas compartilhadas duas vezes). Dados brutos: `docs/p1-4-evidencias/bench_*.json`.

| Janelas | Versão | Processos (total / Python) | Memória USS (MB) | Memória RSS (MB) | CPU total (% da máquina) | Ping p50 / p95 / máx (ms) | Atraso do loop p95 / máx (ms) | SSE (assinantes) | Reconexão SSE (todas de volta) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | atual (master) | 7 / 1 | 336 | 665 | 4.4 | 7.2 / 68 / 213 | 63 / 141 | 1 | 2.09 s |
| 1 | P1.4 | 7 / 1 | 327 | 659 | 4.0 | 4.7 / 27 / 208 | 31 / 187 | 1 | 2.13 s |
| 2 | atual (master): 1 janela + Edge --app | 39 / 1 | 647 | 1507 | 8.4 | 3.8 / 83 / 583 | 63 / 422 | 2 | 6.05 s |
| 2 | P1.4: janelas nativas | 8 / 1 | 500 | 889 | 10.4 | 9.7 / 133 / 351 | 78 / 484 | 2 | 2.14 s |
| 3 | atual (master): 1 janela + Edge --app | 38 / 1 | 661 | 1534 | 13.3 | 5.2 / 114 / 1466 | 47 / 985 | 3 | 3.06 s |
| 3 | P1.4: janelas nativas | 9 / 1 | 640 | 1089 | 14.3 | 4.7 / 44 / 204 | 31 / 78 | 3 | 2.1 s |
| 5 | atual (master): 1 janela + Edge --app | 30 / 1 | 736 | 1674 | 17.0 | 15.9 / 307 / 1689 | 297 / 1156 | 5 | 2.84 s |
| 5 | P1.4: janelas nativas | 23 / 1 | 965 | 1549 | 25.0 | 28.7 / 521 / 1230 | 218 / 328 | 5 | 4.47 s |

Abrir/fechar uma janela a mais (P1.4): tempo até a nova janela conectar o SSE / tempo até o servidor liberar o SSE da janela fechada (a janela some da tela em ~0,1 s):

| Janelas antes | Aberturas (s) | Liberação do SSE ao fechar (s) |
|---|---|---|
| 1 | 0.52, 0.72, 0.74, 0.76 | 0.12, 0.8, 0.15, 0.55 |
| 2 | 0.45, 0.64, 2.38, 4.33 | 0.12, 9.41, 8.29, 5.43 |
| 3 | 0.68, 1.01, 0.61, 0.81 | 0.14, 0.12, 0.16, 0.14 |

Leitura honesta:
- **1 janela:** idêntico à versão atual (sem custo por existir o recurso).
- **2–3 janelas:** latência do backend equivalente (p50 ≈ 5–10 ms), memória equivalente ou menor e **bem menos processos** (8–9 contra 38–39) e RSS menor; reconexão ≈ 2 s.
- **5 janelas:** a P1.4 usa **mais** memória (≈965 MB USS contra ≈736 MB) e CPU (≈25 % contra ≈17 % da máquina) que 5 interfaces no Edge, e o ping p95 sobe (≈520 ms contra ≈310 ms) porque cada janela renderiza as 4 conversas em atualização contínua (carga de estresse artificial). Nenhuma versão travou o loop (0 travamentos). Por isso o teto é 5 e o uso recomendado é 2–3 janelas.
- O backend continua sendo **um único processo Python** em todas as configurações; o custo extra é dos renderizadores WebView2 (um por janela).
- Medições feitas numa máquina de uso comum, com ruído de outros programas; trate diferenças pequenas como empate.

## 8. Teste prolongado (60 min, `scripts/p14_soak.py`)

4 janelas + 4 sessões **simuladas** executando em paralelo, 1 queda de rede simulada a cada 10 min (todos os SSE derrubados), cliente "celular" assinando o SSE pelo IP de rede e, na P1.4, uma janela extra abrindo e fechando a cada 3 min. As duas versões rodaram ao mesmo tempo, na mesma máquina. Limitação: o soak da P1.4 precisou ser **reiniciado** (a 1ª tentativa caiu aos ~13 min por erro do próprio script de medição ao ler um processo que acabara de sair, corrigido), então só os primeiros ~36 min tiveram as duas versões simultâneas; os 24 min finais da P1.4 rodaram sozinhos.

| Versão | USS médio (MB) | USS máx (MB) | CPU total % / backend % de 1 núcleo | Mediana do ping p95 por intervalo (ms) | Intervalos com p95 > 1 s | Atraso máx. do loop (ms) | Travamentos (>5 s) | Threads | Processos Python | Quedas de rede recuperadas | Cliente "celular": eventos / reconexões / erros |
|---|---|---|---|---|---|---|---|---|---|---|---|
| atual (master): 1 janela + 3 Edge --app | 931 | 2536 | 16.1 / 4.3 | 304 | 8/120 | 2313 | 0 | 14–14 | 1 | 5/5 | 24644 / 5 / 0 |
| P1.4: 4 janelas nativas + abrir/fechar a cada 3 min | 865 | 1022 | 20.4 / 8.2 | 163 | 6/120 | 1735 | 0 | 14–27 | 1 | 5/5 | 24829 / 5 / 0 |

- Memória (USS por sexto do teste, MB): P1.4 [922, 905, 942, 836, 795, 791]; atual [1486, 1070, 871, 739, 713, 706]. **Sem crescimento** em nenhuma das duas (o início da atual é o pico de abertura das janelas Edge).
- Handles do sistema por sexto: P1.4 [5531, 5598, 5697, 5763, 5822, 5890]; atual [14372, 12951, 12098, 12112, 12094, 12092]. A P1.4 cresce ≈ 6,5 % em 60 min com 19 ciclos de janela — ver limitação 3.
- 19/19 ciclos abrir/fechar janela concluídos; 5/5 quedas de rede recuperadas nas duas versões; cliente "celular" sem erro; backend vivo no fim; 0 travamentos do loop (> 5 s). `windows_with_live_text` = 3 de 4 no fim: a 4ª é a janela principal, que ficou na tela Projetos (sem conversa) — sem texto de execução para exibir; as 5 assinaturas SSE (4 janelas + celular) ficaram ativas o tempo todo.
- Picos de ping isolados (> 1 s em 6 de 120 intervalos na P1.4 e 8 de 120 na atual) coincidem com a máquina compartilhada com a segunda versão e com o benchmark; não houve diferença sistemática entre as versões. Dados: `soak_native.json`, `soak_baseline.json`.

## 9. Compatibilidade por sistema

| Sistema | Situação |
|---|---|
| Windows 11 (WebView2) | **Testado de verdade** (E2E, bench, soak, capturas). |
| macOS Apple Silicon / Intel | **Só CI sem GUI** (`p14-multi-window`: registro, segurança, restauração, fechar x encerrar). Janela WKWebView, Cmd+N, Dock e Cmd+Q **não foram testados em aparelho real**: homologação pendente. O código reaproveita os ganchos de Cocoa existentes (`_quit_requested_by_system`, reabertura pelo Dock) e trata `closing` de qualquer janela. |
| Linux | O app instalado não tem janela nativa nesta arquitetura (sem GTK/Qt no pacote): as rotas respondem 404 e os menus não aparecem. Testes sem GUI no CI. |
| Tema claro/escuro | Testado no Windows (capturas). |
| Vários monitores / DPIs | **Não testado em hardware** (1 monitor). Coberto por simulação de geometria (`sanitize_geometry`, monitor desconectado, `test_restaurar_monitor_desconectado`). Pendente. |
| Celular / Tailscale | Simulado por cliente em IP de rede não-loopback (sem aparelho real); janelas recusam o acesso remoto (403). |

## 10. Limitações conhecidas
1. **Teto de 5 janelas** (6 conexões HTTP/1.1 por host por perfil × 1 SSE por janela). Mitigação futura: SSE compartilhado (backlog).
2. **Janelas encobertas** têm timers estrangulados pelo sistema: a reconexão de uma janela escondida atrás de outra pode atrasar (nos testes o estrangulamento foi desligado para medir só a lógica do app).
3. **Handles:** cada abrir/fechar janela deixa ≈ 20 handles no processo Python. Reproduzido com `pywebview` puro e `about:blank` (biblioteca, não o código do Órbita). Irrelevante no uso normal (centenas de ciclos para ser perceptível); reiniciar o app zera.
4. A janela **principal** nunca é destruída, só escondida (o laço do pywebview depende dela).
5. Rascunho: o servidor guarda um rascunho por conversa (vale o último a gravar); a janela com texto próprio nunca é sobrescrita e agora mostra o aviso "Outro dispositivo tem um rascunho diferente" (antes esse aviso nunca aparecia em atualização ao vivo; o eco do próprio rascunho não gera aviso). Isso vale também entre celular e PC.
6. Dois envios deliberados do mesmo texto em duas janelas são dois prompts (como já era entre celular e PC); cliques repetidos numa janela seguem protegidos pelas travas existentes.
7. Não foram testados com aparelhos reais: macOS, múltiplos monitores, celular/Tailscale, Telegram com bot real, instalador/atualizador real.
8. Todas as execuções nos testes foram **simuladas**: nenhuma tarefa real e nenhum processo Claude foram usados.
9. Estado visual por janela (`w:<id>:*`) fica no `localStorage` do perfil; chaves de janelas extintas são limpas pela janela principal ao abrir.

## 11. Rollback
- **Sem publicar nada:** a branch `p1.4-multi-window` é separada; `master` e a v0.2.0-rc21 publicada permanecem intactas. Para descartar: não mesclar a branch.
- **Se já mesclada/publicada:** `git revert <merge>` e publicar nova versão; ou instalar de novo a v0.2.0-rc21 (o instalador mantém os dados). Os dados da P1.4 são só `orbita_windows.json` (pode ser apagado; nada mais depende dele) e chaves `w:*` do `localStorage` (inofensivas).
- **Desligar sem desinstalar:** a restauração vem desligada por padrão; o recurso só aparece no app desktop local. A janela principal, a bandeja e o fechamento antigo se comportam como na rc21 quando não há janelas extras.

## 12. Plano de publicação (aguarda sua autorização)
1. Revisar este documento, as capturas (`docs/p1-4-prints/`) e as evidências (`docs/p1-4-evidencias/`).
2. Mesclar `p1.4-multi-window` em `master` (VERSION já está `0.2.0-rc22`, CHANGELOG pronto) e disparar o ensaio de CI em branch `ci/**` como nas rc anteriores.
3. Publicar `v0.2.0-rc22` (canal Teste) e conferir SHA256, assinatura e versão como na rc20/rc21.
4. Homologar em casa: macOS (Apple Silicon e Intel), 2 monitores, celular via Tailscale, Telegram real e uma atualização real com 2–3 janelas abertas e restauração ligada.
5. Só então promover. Rollback: seção 11.
