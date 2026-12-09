# Brain-P2 — Órbita Brain Connect

> **Rastreabilidade:** esta funcionalidade foi implementada originalmente sob o identificador **P1d** (09/12/2026) e oficializada pelo Brain como **P2**; a revisão/estabilização é o **P2.1**. Onde o histórico cita "P1d", leia P2. O **P3** está reservado ao Tailscale Connect.

Associa cada projeto do Órbita a **uma conversa já existente** do ChatGPT (o "Brain" do projeto) e apoia, com o mínimo de passos manuais e **sempre com confirmação**, a ida de prompts do Brain para uma sessão (Claude Code/Codex) e a volta dos relatórios. Data: 09/12/2026. Estado: **implementado em desenvolvimento; sem commit, push ou deploy.**

Legenda: [C] confirmado por teste/medição nesta entrega · [H] hipótese · [?] não verificado.

## 1. Viabilidade técnica (investigação)

| Pergunta | Resultado |
|---|---|
| Dá para embutir a conversa do ChatGPT num painel (iframe)? | **Não.** [C] Medido em 09/12/2026 com `curl -I https://chatgpt.com/` (página pública, sem login): `Content-Security-Policy: … frame-ancestors 'self' chrome-extension://…`. Só o próprio chatgpt.com e algumas extensões do Chrome podem embutir a página; um `<iframe>` do Órbita é bloqueado pelo navegador. Não há `X-Frame-Options` (a CSP é quem decide). |
| Existe modo/parâmetro oficial de embed para conversas? | **Não encontrado** [?]. Não há, nas respostas medidas nem na documentação consultada, um modo de incorporação para conversas existentes do ChatGPT. Não há plano de "contornar". |
| A API da OpenAI lê/escreve conversas existentes da interface ChatGPT? | **Não presumido e não usado.** A API (Responses/Chat Completions) é um produto separado: não enxerga as conversas da interface nem o contexto do projeto "Brain". Nada disso foi implementado. |
| Proxy reverso, remoção de cabeçalhos, captura de cookies/tokens | **Não implementado, de propósito** (também contrariaria os termos de uso e a segurança da conta). |
| Aplicativo desktop do ChatGPT | [?] Não há (nesta investigação) API/URL-scheme documentada para o Órbita dirigir uma conversa específica do app; por isso não é usado. O Órbita abre a URL `https://chatgpt.com/...` no navegador; se o sistema associar esse link ao app, é decisão do usuário/SO. |

Arquitetura atual do Órbita relevante [C]: SPA React 18 + Vite (`frontend/src`, build em `static/`), backend Starlette (`claude_web.py`), projetos = pastas, sessões = abas com chave `<pasta>::<id>`, rascunhos por aba (`/api/draft`), envio por `/api/send`, criação de aba por `/api/open` (idempotente por `request_id`, P61), estado privado em `claude_web_*.json` (ignorado pelo Git, `.gitignore`). Já existia um `BrowserPanel` por aba (iframe de `http(s)://localhost…` do projeto) — **não** é usado para o ChatGPT.

## 2. Arquitetura escolhida: Opção C reforçada (janela externa + transferência assistida)

* **Opção A (embutido):** inviável hoje (acima).
* **Opção B (app instalado):** sem integração oficial documentada → não implementada.
* **Opção C (escolhida):** o painel **Brain** à direita é o *centro de controle* da conversa real, que abre numa janela própria do navegador (ou nova aba). Transferência: importar prompt (colar/Markdown) → revisar → confirmar; relatório → copiar e abrir a conversa → colar. **Sem chatbot simulado.**

Por que: é a única forma que mantém a conta, a sessão, as conversas e o contexto de cada Brain no ChatGPT, sem tocar em credenciais e sem violar a CSP.

```
Projetos (sidebar) │ Sessão Claude/Codex (centro) │ Painel Brain (direita)
                   │                              │  Abrir conversa · Importar prompt · Copiar relatório
                   │                              │  Configurar · vínculos · "por que não embute?"
Navegador/janela externa: https://chatgpt.com/…/c/<id>  (login, cookies e conta ficam só lá)
```

### Código

| Arquivo | Papel |
|---|---|
| `cw/brain_connect.py` | Módulo puro (sem rede): validação de URL, store JSON, análise do prompt (tamanho, `P2`, nome sugerido, sensíveis), vínculos, montagem de relatório. |
| `claude_web.py` | 8 rotas finas `/api/brain-connect/*` e `BRAIN_FILE` (`claude_web_brain.json`). |
| `frontend/src/components/brain/*` | `BrainPanel` (+ `BrainButton`), `BrainSettings`, `BrainImportModal`, `BrainReportModal`, `useBrain`, `brainStore`, `brainApi`. |
| `frontend/src/App.jsx`, `ChatScreen.jsx`, `index.css` | Layout em 3 colunas (`.brain-split`), botão Brain no cabeçalho (desktop) e item no menu ⋯ (mobile), estilos `brain-*`. |
| `test_p2_brain_connect.py`, `frontend/e2e/brain-p2/check.py` | Testes (ver §8). |

## 3. Configuração por projeto ("Brain Connect")

Painel Brain → **Configurar** (ou "Associar conversa"). Campos: **Brain habilitado**, **Nome do Brain**, **URL da conversa**, **Como abrir** (`Janela própria` | `Nova aba` — as únicas duas modalidades que realmente existem; "embutido" não é oferecido). Ações: associar, alterar, **remover associação**, **abrir conversa**, validação imediata do formato.

* Chave = caminho normalizado do projeto → **uma conversa por projeto**, sem mistura. Trocar o projeto ativo troca o Brain exibido automaticamente (resposta atrasada de projeto anterior é descartada).
* Persistência: `DATA_DIR/claude_web_brain.json` (escrita atômica; `claude_web_*.json` já está no `.gitignore`). **Nenhuma URL no código, no bundle ou no Git** (teste varre o fonte). Sem cookies/tokens: só a URL.
* **Validação** (servidor é a autoridade; o cliente só antecipa): `https` obrigatório; host `chatgpt.com`, `www.chatgpt.com` ou `chat.openai.com`; sem usuário/senha, sem porta; caminho `/c/<uuid>` ou `/g/<gpt-ou-projeto>/c/<uuid>`; sem controle/espaço/aspas; ≤ 400 caracteres; query e fragmento são **descartados**. `javascript:`, `file:`, `data:`, `http:`, domínios parecidos (`chatgpt.com.evil.com`) etc. são recusados.
* Sem requisição server-side a URLs: o servidor nunca busca a URL.
* Logs: só uma impressão digital de 8 caracteres (`brain-connect: associação salva (projeto=…, fp=…)`), nunca a URL.

## 4. Como usar

**Cadastrar:** abra o projeto → botão **Brain** (cabeçalho; no celular, menu ⋯ → *Brain do projeto*) → *Associar conversa* → cole o link da conversa (ex.: `https://chatgpt.com/g/g-p-…-brain/c/…`) → marque *Brain habilitado* → Salvar.
**Abrir o Brain:** *Abrir conversa do Brain* (janela própria ou aba, conforme a preferência). Se o navegador bloquear o pop-up, use o link "Se nada abriu…" logo abaixo. Ícone ↗ no topo = abrir em nova aba.
**Painel:** arrastar a borda esquerda redimensiona (teclado: ← →); *maximizar*, *minimizar* (faixa de 46 px) e *fechar*; estado e largura são lembrados. Fechado = a tela do Órbita fica exatamente como antes. No celular o painel é tela cheia com seletor **Sessão | Brain**.
**Importar prompt (Brain → Órbita):** *Importar prompt do Brain* → cole (botão *Colar da área de transferência* ou Ctrl+V) **ou** *Importar Markdown* (.md/.markdown/.txt) → o conteúdo **completo e editável** aparece com contagem de caracteres/linhas, número do prompt detectado (`P2`) e avisos → escolha o destino (sessão atual, outra sessão do projeto, **nova sessão** com nome sugerido editável, ex. `Órbita — P2`) → **Inserir como rascunho na sessão** (caminho principal: o texto vai para a caixa de mensagem da sessão escolhida, acrescentado ao que já houver; você revisa e envia pelo botão normal) **ou** **Enviar para execução agora** (envio direto, 1 execução). Atalho: *Colar prompt copiado do Brain* abre a importação já lendo a área de transferência (1 clique). Nada executa sem o seu clique final; copiar/colar nunca executa.
**Devolver relatório (Órbita → Brain):** *Copiar relatório para Brain* → escolha: última resposta, relatório final da execução (todas as respostas desde a última mensagem do usuário), trecho do histórico (últimas N), texto que você **selecionou** no chat antes de abrir, ou resumo escrito por você → revise/edite → **Copiar e abrir Brain** → cole na conversa (Ctrl+V). Não há API oficial para escrever numa conversa existente; por isso o envio direto ("Enviar para Brain") **não é oferecido** — o nome honesto é "Copiar relatório para Brain".

## 5. Transferência e preservação de conteúdo

* **Sem leitura silenciosa da área de transferência:** só `navigator.clipboard.readText()` dentro do clique em *Colar…*; se o navegador negar, a UI orienta Ctrl+V.
* **Rascunho até confirmar:** nada entra na sessão antes do clique final. O rascunho sobrevive a fechar o modal (e à troca de projeto).
* **Integralidade:** o texto vai **inteiro** em **um** `POST /api/send` (mesmo caminho das mensagens normais; sem divisão, sem truncar, sem reescrever). O limite real é a janela de contexto do modelo; o Órbita não impõe teto próprio ([C] `/api/send` → `run_send` → `ClaudeSDKClient.query`, ver P1C §Limites; **[?] teto real do motor não medido com sessão real**). Arquivo importado ≤ 5 MB.
* **Duplicidade:** trava síncrona no botão + `import_id` idempotente no servidor (`POST /api/brain-connect/confirm-import` devolve `first=false` na repetição; só `first=true` leva ao `/api/send`). Nova sessão usa `request_id=import_id` (P61) e reaproveita a aba criada em nova tentativa.
* **Troca de projeto durante a composição:** o modal fixa o projeto ao abrir; se o projeto ativo mudar, aparece o aviso, o envio fica bloqueado, o rascunho é mantido e há *Voltar ao projeto*. O servidor também recusa sessão que não pertença ao projeto informado (403).
* **Segurança do relatório/prompt:** só mensagens do assistente entram no relatório (logs de ferramentas, erros e mensagens de sistema ficam de fora); nada é enviado sem você ver e clicar. Varredura **apenas de aviso** (nunca remove/guarda o valor): chave `sk-…`, tokens GitHub/AWS/Bearer/JWT, chave privada, variáveis `*_TOKEN=`/`*_PASSWORD=`/`*_API_KEY=`, URL privada do ChatGPT — exige marcar "revisei" para continuar.

## 6. Controle de prompts (P0, P1, P1a…, P96)

`extract_prompt_id` lê só o cabeçalho (primeiros ~800 caracteres): `# Brain-P2 …`, `Prompt P96`, `P0 —`, `Brain-P1a.1`. Gera a sugestão `"<Projeto> — <Pn>"` (ex.: `Órbita — P2`, `Lowtax — P96`), **editável**, e **nunca sobrescreve**: se já existe aba com o mesmo nome, sugere ` (2)`, ` (3)`. Número ausente → `"<Projeto> — Brain"`.
Vínculos (metadados em `claude_web_brain.json`, até 200 por projeto, **sem conteúdo**): `projeto → conversa Brain → import_id → prompt_id → sessão (chave) → sha256/caracteres → horário → relatório devolvido (modo, caracteres, horário)`. Aparecem no painel como "Vínculos recentes" (`aguardando relatório` / `relatório devolvido`). `GET /api/brain-connect/links?path=`.

## 7. Segurança

Autenticação `authed` em todas as rotas; projeto precisa ser uma sessão conhecida ou estar dentro das pastas permitidas (e nunca a pasta do próprio Órbita) — fora disso 403; mutações exigem mesma origem (CSRF). Um projeto não lê o Brain de outro (a chave é o caminho; sessão de outro projeto → 403). O link abre com `noopener,noreferrer` (o ChatGPT não recebe `window.opener` nem *referrer* do Órbita). Sem credenciais, cookies ou tokens do ChatGPT; sem conversa lida; nada enviado automaticamente a serviços externos; nada executa sem confirmação; nada de ciclos automáticos entre agentes.
Trade-off assumido: com `noopener` o navegador nem sempre reaproveita a mesma janela nomeada (`orbita-brain-<hash>`); cada clique pode abrir uma nova janela. Segurança prevaleceu sobre conveniência.

## 8. Testes e evidências

* `python -m pytest test_p2_brain_connect.py -q` → **65 passed, 1 skipped** (o skip é do teste "sem iframe" quando a pasta do frontend não existe). Cobrem: URL (válidas/inválidas/esquemas perigosos), cadastro, edição, remoção, persistência em disco, projetos com conversas diferentes, projeto sem Brain, arquivo corrompido, acesso não autorizado (sem cookie, projeto fora das pastas, CSRF), ausência da URL nos logs e no código, prompt longo (>60 mil caracteres), extração de `P…`, nome sugerido sem sobrescrever, avisos de sensíveis (só rótulos), idempotência do `import_id` (duplicidade), sessão/projeto corretos, "importar ≠ executar", relatório (modos, integral, sem logs), regressão de rotas existentes.
* `frontend/e2e/brain-p2/check.py` (Playwright/Chromium, API **mockada**): **todos os checks OK** — botão/painel/3 colunas, sem Brain (convite), URL inválida, salvar, abrir (URL + `noopener,noreferrer`), abrir externo, redimensionar, maximizar, minimizar, persistência após recarregar, importar 66 mil caracteres (integralidade byte a byte: Markdown, JSON, tab, emoji, acentos), `P2`, nome da aba, **duplo clique = 1 envio**, sessão certa, vínculo, aviso de sensível, nova sessão, relatório (5 modos, histórico, cópia real na área de transferência), Beta sem Brain não herda o do Alfa, **troca de projeto bloqueia o envio**, mobile (tela cheia, Sessão|Brain), sem erros de JS.
* Capturas: `docs/brain/p2-prints/` (12 imagens).
* Build do frontend (`npm run build` = eslint + vite): OK. Suíte completa: ver `ORBITA_STATUS.md`.
* Limite honesto: os e2e usam API simulada; **o fluxo com o seu ChatGPT real (abrir a conversa privada, colar) não foi exercitado** (não acesso suas conversas). Valide manualmente (§10).

## 9. Compatibilidade (só o que há evidência)

| Plataforma | Estado |
|---|---|
| Windows + navegador desktop (Chromium) | [C] e2e (painel, importar, relatório, cópia, abrir) com API simulada. |
| Windows app instalado (janela do Órbita) | [?] Não testado. A janela usa o mesmo frontend; `window.open` pode ser tratado pelo `pywebview` de forma diferente — validar. |
| macOS, Linux | [?] Código independente de SO (só web); **não testado**. |
| PWA instalado | [?] Não testado. `window.open` em PWA standalone costuma abrir no navegador/aba do sistema — validar. |
| Android / iPhone | [?] Só **emulação de viewport** (390×800, toque) no Chromium; não é dispositivo real. No iOS a colagem pode exigir a ação do sistema "Colar"; popup pode ser bloqueado (por isso o link de apoio). |
| Acesso remoto pela VPS (kvm8) | [?] Não testado; a mudança é só frontend + rotas de metadados em `DATA_DIR` (volume). O arquivo `claude_web_brain.json` fica no servidor — a URL privada fica na VPS, não no Git. |

## 10. Limitações

* Sem conversa embutida (CSP do ChatGPT) e sem envio direto ao ChatGPT: a ida e a volta dependem de copiar/colar por ação do usuário.
* "Resposta selecionada" usa a seleção feita **antes** de abrir o modal; não há botão por mensagem.
* Teto real de caracteres no motor não medido; a janela de contexto do modelo manda.
* O relatório só considera mensagens do assistente do *transcript em memória* da sessão.
* Reutilizar a mesma janela do Brain depende do navegador (ver §7).
* Troca de projeto: se a aba de origem do rascunho foi fechada, *Voltar ao projeto* não tem para onde ir (o rascunho segue guardado).
* O `static/` versionado foi reconstruído (`index.html` aponta para os novos assets).
* Não existe uma tela "global" de Brain fora do chat (precisa haver uma sessão ativa do projeto).

## 11. Deploy e rollback (planos — nada foi executado)

**Deploy (após autorização):** commit; `cd frontend && npm run build` (já feito; confira `static/`); tag de imagem de segurança `orbita-claude-web:pre-brain-p2`; `.\deploy-orbita.ps1 -UseCache`; verificar `GET /api/brain-connect?path=<projeto>` (200) e abrir o painel; cadastrar a URL real do Órbita **pela interface** (nunca no Git).
**Rollback:** `git revert <commit P2>` + rebuild/deploy da imagem `pre-brain-p2`. O arquivo `claude_web_brain.json` é só do P2: pode ficar (inofensivo) ou ser apagado; nenhuma outra funcionalidade depende dele. Nenhuma migração de banco.

## 12. Backlog (ver `ORBITA_BACKLOG.md`)

Tailscale Connect (futuro, mantido), botão "Enviar para Brain" por mensagem, ações de importação a partir do Telegram, deep link por aba, homologação em PWA/Android/iPhone/Mac/Linux, medição do teto real de prompt, Opção B (app desktop) se surgir mecanismo oficial.
