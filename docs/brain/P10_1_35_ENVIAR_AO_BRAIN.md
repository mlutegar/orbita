# P10.1.35 — Enviar ao Brain a partir da aba técnica

**Branch:** `feat/p10.1.35-enviar-ao-brain` (worktree `orbita-wt-p10135`), criada a partir da `origin/master` (`51228b5`, docs sobre a rc40 `4729d0b`). **Sem merge, tag, release nem deploy.** A P10.1.36 (barra lateral por modo) corre em paralelo e não foi tocada.

Legenda: **[C]** comprovado (lido no código e/ou reproduzido em teste/instância isolada) · **[H]** hipótese/inferência.

## 1. Diagnóstico — por que o usuário não encontrava o envio

| # | Achado | Tipo |
|---|---|---|
| 1 | **Não existia nenhuma ação de devolver relatório dentro da aba técnica.** A faixa da aba (`ExecTabBanner`, P10.1.12) só tinha «Voltar ao Brain»; o botão «Enviar relatório ao Brain» e o editor de relatório (`ExecRunPanel`/`ReportEditor`) existem **somente na tela do Brain**, dentro do cartão da execução. | [C] |
| 2 | Mesmo no Brain o botão só aparece se a execução tem `tab_key` e **não** está ativa; o editor de envio só aparece depois que `report_state` deixa de ser `none` (relatório capturado pelo executor). Execução sem `ResultMessage` capturado (queda do PC, retomada manual) não mostra nada além de «Recuperar relatório». | [C] |
| 3 | A ação de cada resposta do Claude na aba (rodapé da mensagem) tinha só «copiar», com `opacity-0 group-hover` — **invisível em toque (mobile)**; o menu de pressão longa (750 ms) só tinha Copiar/Editar/Usar como prompt/Favoritos. Não havia menu de aba com envio ao Brain; o ícone «Brain do projeto» só **abre** o Brain. | [C] |
| 4 | O texto colado à mão na conversa do Brain não passa pelo fluxo de retorno: o relatório não fica ligado à `prompt_runs`, então `outcome`/`report_state` não mudam e o estado real (P10.1.33) mostra «Interrompido · recuperável» mesmo com a tarefa feita. | [C] |
| 5 | **Como o relatório final é identificado hoje:** o executor grava `ResultMessage.result` (`exec_finalize` → `finalize_prompt_run`, fonte `result`, `report_complete=1` só se `outcome=done`); na recuperação, a última resposta final da transcrição local (`recover_report`, `report_complete=0`, rótulo «recuperado»). **Como `session_state.derive` decide «Concluído com relatório»:** `outcome='done'` **e** relatório presente; sem relatório = «Parado»; `unknown` com sessão = «Interrompido · recuperável». | [C] |
| 6 | **Endpoints de retorno existentes** (mantidos, reaproveitados): `prompts/exec/report`, `prompts/runs/report{,/forward,/edit,/retry,/attempts,/dismiss}`, `prompts/runs/recover-report`, `report-pref`. | [C] |
| 7 | O histórico das abas é gravado em lote (~5 s) no JSONL durável. Uma **queda** do PC perde as últimas respostas ainda em memória. Isso limita o que "Enviar ao Brain" enxerga depois de uma queda (ver limitações). | [C] (reproduzido na instância isolada) |

## 2. O que foi implementado

### 2.1 Onde aparece (desktop e mobile; sem cartões grandes)
- **Cabeçalho da aba** (desktop): ícone de envio ao lado de «Brain do projeto» (`hdr-brainsend`).
- **Menu ⋯ da aba** (todos os tamanhos, é o caminho do mobile): item «Enviar ao Brain» (`more-brainsend`).
- **Faixa da execução** (aba vinculada a prompt): botão «Enviar ao Brain» ao lado de «Voltar ao Brain».
- **Cada resposta do Claude**: botão sempre visível no rodapé (não depende de hover) + item no menu de pressão longa.
- **Texto selecionado** numa resposta: chip fixo «Enviar trecho ao Brain» (alvo ≥ 44 px em toque).

### 2.2 Conteúdo (4.2)
Padrão **última resposta final**; também **uma mensagem específica** ou o **trecho selecionado**. A origem é lida **no servidor**, do histórico durável da aba, e **só aceita texto de resposta do Claude** (`type == assistant`): raciocínio, argumentos de ferramenta e saída bruta de comando nunca entram. Um trecho selecionado precisa estar contido em alguma resposta da aba (comparação tolerante a Markdown); senão é recusado (`not_assistant_text`).

### 2.3 Destino (4.3)
- **Aba vinculada a um prompt:** destino = Brain do projeto **da execução** (IDs persistentes `run_id`/`project_key`, via `prompt_runs.tab_key` **ou** `claude_session_id`, para retomadas em outra aba). O destino **não** pode ser trocado pelo cliente; só dá para «enviar sem vincular» (resultado avulso).
- **Aba sem vínculo:** destino sugerido = Brain do projeto cuja pasta contém a pasta da aba; **editável** (lista de Brains autorizados). **Sem Brain para a pasta:** a janela explica como associar e bloqueia o envio; **nada é criado**.
- **Isolamento:** a lista de candidatos e o destino passam por `authorize` (cadastro do Brain **ou** projeto permitido pelo Órbita); projeto não permitido = 403/`bad_target`.

### 2.4 Prévia e segurança (4.4)
Janela com **origem** (aba, pasta) e **destino** visíveis, texto **editável**, selo «resposta final/parcial», «segredos redigidos» (tokens, chaves, senhas, cabeçalhos `Authorization/Cookie`, linhas `.env`: `access.redact` + `session_state.redact_text`), aviso de **dado não confiável**. A redação roda **de novo no servidor** sobre o texto editado (segredo digitado na prévia também sai redigido); a mensagem ao Brain cerca o conteúdo em bloco de código com cerca maior que qualquer cerca interna. Renderização sempre escapada (React/Markdown seguro).

### 2.5 Chegada no Brain (4.5)
**Com vínculo — reaproveita o fluxo de retorno (P10.1.12/12.1):**
- `Store.attach_tab_report` (comparação-e-troca) grava o texto como relatório da execução; `report_state` = `available` (ou `pending_review` se a preferência da execução era «revisar» e o texto é final);
- **«Concluído com relatório» só com evidência:** `complete` = (escopo última resposta/mensagem) **e** é a última resposta da aba **e** a aba **não** está ocupada **e** o texto não foi reduzido a menos da metade. Então, e só se a execução não tinha desfecho concreto, `outcome` vira `done` (`report_complete=1`, `report_source=tab_send`). Caso contrário o envio é **parcial** (`tab_send_partial`, `report_complete=0`) e **nada conclui**. Execução com desfecho `done` e só um trecho parcial continua «Parado» (nova regra em `derive`: `partial_report`);
- um parcial/recuperado é **substituível** por um envio final posterior; relatório já existente vira versão **editada** (original preservado, `report_edit`);
- **análise só com confirmação:** o botão primário «Enviar ao Brain» **não chama o modelo**; «Enviar e analisar» chama `report_forward` (mesmo código do retorno manual, tentativas, fila durável); a preferência automática da execução (`auto_analyze`) só vale para relatório **final**.

**Sem vínculo:** tabela nova `received_results` (migração 15, ver 4) → aparece no Brain como cartão «Resultado recebido» com **origem** (aba, pasta, data), «sem vínculo com uma execução», parcial/segredos redigidos; **«Analisar com o Brain»** é confirmação explícita (1 interação), com estados Aguardando/Analisando/Analisado/Falha/Cancelada/Incerta (mesmo desfecho real do fim da resposta do Brain), «Dispensar», «Copiar», «Ver».

**Idempotência (qualquer destino):** trava por execução + comparação-e-troca + SHA do conteúdo. 5 envios simultâneos = 1; análise em andamento = «já enviado, em andamento» (sem novo envio); mesmo conteúdo reenviado exige `confirm_resend` (a UI mostra o aviso e a caixa «Enviar de novo mesmo assim»); relatório já **analisado** só reanalisa com confirmação.

### 2.6 Execuções «Interrompido · recuperável» já concluídas (4.6)
O cartão de execução interrompida agora explica: «“Recuperar relatório” anexa a esta execução o relatório lido da transcrição local. Se a transcrição mostra uma resposta final do agente, a execução passa a “Concluído com relatório (recuperado)”. Nada é marcado sozinho, e você também pode usar “Enviar ao Brain” na aba.» O comportamento do P10.1.33 foi mantido e coberto por teste de regressão; nada é marcado automaticamente.

## 3. Restrições respeitadas
Nada é executado (nenhum prompt reexecutado/disparado, entrega nunca aprovada); nenhuma chamada extra ao modelo além da análise confirmada; autenticação do Claude, API paga e fallback intocados; testes com Claude/agente e Brain **simulados**, sem projetos reais, Órbita instalado não reiniciado, porta 8765 não usada (instâncias isoladas em 8835/8836).

## 4. API e dados
Rotas (todas exigem login de administrador; as mutáveis exigem mesma origem): `POST obrain/tab-send/preview`, `POST obrain/tab-send`, `GET obrain/received`, `GET obrain/received/get`, `POST obrain/received/analyze`, `POST obrain/received/dismiss`. Evento SSE `obrain/received_update`.
**Banco do Brain: migração 15** (`received_results`, com `UNIQUE(project_key, tab_key, text_sha)`), backup automático pré-migração (padrão P10.1.6); código anterior recusa v15 com `db_too_new`. Nenhuma coluna alterada em `prompt_runs`.
Código: `cw/obrain/tab_send.py` (`TabSendMixin`), `Store.{runs_for_tab, attach_tab_report, received_*}`, `exec_loop.after_brain_run` (desfecho da análise de resultado recebido), `reconcile_exec_runs` (+`reconcile_received`), `session_state.derive` (`partial_report`), `claude_web._obrain_tab_messages`. Frontend: `BrainSend.jsx`, `brainSendStore.js`, `ReceivedResults.jsx`, `brainsend.css`, ganchos em `ChatScreen.jsx`, `Message.jsx`, `ExecTabBanner.jsx`, `ObrainChat.jsx`, `SessionRecovery.jsx`.

## 5. Testes e evidências
| Verificação | Resultado |
|---|---|
| `test_p10_1_35_enviar_ao_brain.py` (novo, serviço + motor/agente simulados) | **30 passaram.** Aba vinculada: última resposta → relatório vinculado, `report_state`, «Concluído com relatório», sem chamada ao modelo; preferência «revisar» → `pending_review`; trecho parcial, mensagem antiga e aba ocupada **não concluem**; edição reduzida vira parcial; parcial→final promove na mesma execução; execução em andamento recusa o vínculo (e aceita enviar sem vincular); execução `done` sem relatório + trecho parcial continua «Parado». Idempotência: 5 envios simultâneos = 1, «já enviado» exige confirmação, análise em andamento não duplica, reanálise só confirmada. Sem vínculo: destino sugerido, troca de destino, chegada como «Resultado recebido», análise só por confirmação, falha/retry, 4 janelas = 1 registro, **sem Brain não cria nada**. Isolamento entre dois projetos (vínculo não é redirecionável; `authorize` filtra candidatos e destino). Segredos plantados (5 tipos) redigidos na prévia, no banco e na entrega ao Brain; segredo redigitado na edição é redigido de novo; injeção/XSS guardados como texto e cercados com cerca maior; seleção que não vem de resposta (comando, ferramenta, raciocínio) é recusada; sugestão de encerramento (P10.1.32) só libera depois do envio final; «Recuperar relatório» em execução interrompida com transcrição completa → «Concluído com relatório · recuperado»; fluxo manual P10.1.12 intacto; reconciliação de resultado recebido na subida; migração 15. |
| **Suíte completa do repositório** (91 arquivos, Python 3.12 do ambiente) | **2243 passaram, 5 pulados, 0 falhas** (todos os arquivos com saída 0). Ajustados 2 testes antigos que fixavam a versão do banco em 14 (`test_rc40_migracao_v12_v14.py`, `test_p10_1_33_estado_sessoes.py`) para 15. **Instáveis conhecidos:** `test_p10_1_12_2_performance.py` (falhou uma vez na suíte da rc40; aqui passou 22/22) e `scripts/p10112_e2e.py` etapa 6 (falha na master pura; **não executado** aqui). |
| Regressões pedidas | P10.1.12 (`test_p10_1_12_exec_loop`, `_recovery`, `_integration`, `_performance`), P10.1.32, P10.1.33, P10.1.34, rc40 (migração, sessões independentes), mensagens (P10.1.27*), Home (P10.1.25 nos testes de Python): todos verdes dentro da suíte acima. E2E de UI P10.1.33 (`e2e/p10-1-33/check.py`) e P10.1.32 (`e2e/p10-1-32/check.py`): verdes. |
| Frontend | `npm run lint` limpo; `npm run build` ok (os 8 avisos de CSS do Tailwind já existem na master e vêm de seletores de outros E2E); **73 testes `node --test`** (5 novos em `brainSendStore.test.mjs`). |
| E2E de interface `e2e/p10-1-35/check.py` (componentes reais, API simulada) | **103 verificações OK**, desktop 1280 px e mobile 390 px, tema escuro e claro, 40 capturas: botões visíveis sem hover e alvos ≥ 44 px no mobile; janela com origem/destino/«resposta final»/«segredos redigidos»/aviso de dado não confiável; sem rolagem horizontal; duplo clique = 1 envio; texto editado vai no corpo; «Enviar e analisar» é o único com `analyze=true`; chip de seleção → parcial, sem «Concluído»; «já enviado» + confirmação; sem vínculo: destino sugerido e troca; sem Brain: explica e bloqueia; cartão «Resultado recebido» (origem, estados, XSS escapado, análise por confirmação com duplo clique = 1 chamada); ajuda do «Recuperar relatório». |
| UI no app real `scripts/p101235_ui_real.py` (servidor isolado, agente simulado) | **18 verificações OK**: botão da resposta, ícone do cabeçalho (desktop), item no menu ⋯ (desktop e mobile) e janela com a prévia da última resposta; escuro e claro; sem erros de página. Capturas `real-*`. |
| Aceite em instância isolada `scripts/p101235_accept.py` (porta 8835, servidor real, agente e Brain simulados, queda forçada) | **30 verificações OK.** Aba de prompt cujo processo caiu: «Interrompido · recuperável» → prévia (destino por ID, segredos redigidos) → envio vinculado → «Concluído com relatório», **sem chamar o modelo**; «já enviado» pede confirmação; 5 cliques simultâneos em «Enviar e analisar» = 1 envio ao Brain correto, nada no outro projeto; parcial não conclui; texto de comando/ferramenta recusado; aba avulsa → «Resultado recebido» com origem, análise por confirmação (1 envio), injeção tratada como dado, troca de destino; sem login = 401/403, origem estranha (CSRF) = 403; aba sem resposta = erro claro; «Recuperar relatório» continua levando a «Concluído com relatório (recuperado)». |

Evidências (capturas): `docs/brain/p10-1-35-evidencias/` (`<desktop|mobile>-<dark|light>-*.png` do harness e `real-*` do app real). **O que não foi verificado:** Claude real, app instalado, iPhone/Safari físico, macOS, Tailscale. A caixa «Brain sem pasta» foi testada no serviço e na UI simulada; na instância isolada a pasta avulsa já tinha sido cadastrada pela sincronização do Brain (ramo «sugerido» verificado).

## 6. Limitações (honestas)
- **Queda do PC:** o histórico da aba é gravado em lote (~5 s); respostas dessa janela não existem em disco e «Enviar ao Brain» não as vê (nesse caso use «Recuperar relatório», que lê a transcrição do próprio Claude Code). [C]
- A evidência de «resposta final» é local: aba ociosa + última resposta. Se o Claude fez uma pergunta ao usuário como última mensagem, ela também é tratada como "última resposta"; o usuário vê a prévia e decide. [H sobre o uso real]
- Seleção: a verificação de que o trecho vem de uma resposta ignora formatação Markdown (`*_#>|` etc.); em seleções muito curtas e genéricas (ex.: «ok») o trecho pode casar com outra resposta da aba — mesmo assim só texto de resposta do Claude é aceito. [C]
- Sem Claude real, sem iPhone/Safari físico, sem app instalado: capturas são Chromium emulado (320–1280 px) com dados sintéticos. [C]
- «Sem vínculo» considera o **Brain cadastrado** (registro de projetos). Uma pasta nova só aparece depois que o Brain a sincroniza (abrir a tela do Brain); a janela explica isso. [C]
- Vínculo ambíguo (a mesma sessão em duas execuções): usa a mais recente. [H]

## 7. Conflitos prováveis com a P10.1.36 (barra lateral por modo)
`frontend/src/components/screens/ChatScreen.jsx` (4 pontos: import, host+chip, botão do cabeçalho, item do menu ⋯ — aditivos), `frontend/src/components/chat/Message.jsx` (import + botão no rodapé + item no menu de pressão longa), `frontend/src/components/obrain/ObrainChat.jsx` (uma linha). **Não** toquei `Sidebar.jsx`, `useNav`, `AppContext` nem navegação. `static/index.html` é artefato de build e **não foi commitado**. Backend: `claude_web.py` (função nova antes de `_obrain_session_env` + 1 chave no env), `cw/obrain/{store,routes,service,exec_loop,session_state}.py` (aditivos).

## 8. Rollback
1. `git revert` dos commits P10.1.35. 2. Banco: a migração 15 é aditiva (tabela nova); o código anterior **recusa** banco v15 (`db_too_new`) — restaurar `orbita_brain/backups/pre-migracao/brain-v14-*.sqlite3` sobre `brain.sqlite3` com o Órbita fechado (os resultados recebidos sem vínculo criados depois seriam perdidos; relatórios vinculados a execuções ficam em `prompt_runs`, que também voltaria ao backup). 3. Relatórios já vinculados continuam válidos no fluxo existente.
