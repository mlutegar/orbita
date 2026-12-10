# Órbita P1c.1 — Roteamento inteligente de comandos pelo Telegram

Status: **implementado em desenvolvimento; não publicado** (candidato a `v0.2.0-rc18`, junto do Tailscale Connect, após homologação).

## 1. Causa raiz
Um prompt técnico (Lowtax P97.2.2) terminava com "— crie uma aba pra lowtax". O bot nativo (`cw/telegram_bot.py`, instância
única por token, long polling, allowlist de `chat_id`) segurou a mensagem longa (≥3500 caracteres, P1c), juntou as partes e
enviou **tudo** em um único `send_prompt`. Não havia nenhuma etapa que separasse "gerenciar o Órbita" de "falar com o
Claude": a instrução de criar a aba chegou ao Claude como parte da tarefa. Só mensagens curtas passavam pelo
interpretador (LLM), e nunca em conjunto com um prompt.

## 2. Arquitetura
```
Telegram → TelegramBot.handle_update → LongPrompt.on_text / on_document
                                         └─ RouteController (cw/telegram_router.py)
                                              analyze()  determinístico, sem LLM
                                              resolve()  projetos/abas reais + apelidos
                                              cartão de confirmação → botões
                                         └─ _exec → OrbitaTgBackend.create_tab(path, nome) + send_prompt(key, prompt, msg_id)
```
* **Interpretação determinística** (`parse_line`/`analyze`): lista fechada de intenções (`create_tab`, `send_to`, `continue`,
  `list_tabs`, `list_projects`, `stop`). Nunca executa texto livre.
* **Onde o comando é aceito:** linha inteira no começo, no fim, "comando: texto…" na mesma linha, legenda de arquivo, ou a
  mensagem toda. Frases no meio do texto, linhas com crase, listas (`- `), citações e **blocos de código** (``` / ~~~) nunca
  são comando. Alvo longo ou com conectivos ("…e manda: …") não é comando e segue ao interpretador de sempre.
* **Preservação do prompt:** só a linha do comando e o separador colado a ela ("—", "---") saem; o resto é byte a byte igual
  (Markdown, código, indentação, quebras de linha).
* **Confirmação obrigatória** quando há prompt junto: o cartão mostra comando identificado e posição, destino (projeto/aba),
  nome sugerido, caracteres, partes, número do prompt e prévia. Botões: *Criar aba e executar prompt* (ou *Executar em “aba”*),
  *Alterar destino*, *Editar nome*, *Visualizar prompt*, *Não é comando: enviar tudo*, *Cancelar*. Nada executa antes do toque.
* **Nome da aba:** detecta `P97.2.2` / `Prompt 97.2.2` no texto (ou nome do arquivo) → `Lowtax — P97.2.2`. Editável.
* **Destinos:** `resolve()` do bot (tolera variações de grafia) + apelidos (`/apelido charlote lowtax`, `/apelidos`,
  `/apelido remover charlote`). Ambíguo → botões; inexistente → avisa e **não** executa nem usa outro projeto como fallback.
* **Comandos sem prompt:** listar projetos/abas (inclui "executando"), cancelar execução ("dessa aba" = única aba trabalhando;
  várias → pergunta), criar aba, "manda isso pro X" (abre o modo prompt longo com destino definido).
* **Execução única:** o gatilho continua sendo `LongPrompt._exec` (trava de estado + lock). O envio usa `msg_id = "tg-<id do
  rascunho>"` → o `/api/send` do rc17 deduplica. Um clique duplicado cai em "já foi enviado". Run tracking, aviso único de
  término e "resultado desconhecido nunca repete" (rc17/P1c) permanecem.
* **Segurança:** sem execução arbitrária; permissões e allowlist inalteradas; prompt iniciado por `!` continua recusado;
  auditoria sem texto de prompt. Agent Gateway e IAZAN Assistente do ERP não foram tocados.

## 3. Arquivos
* novo `cw/telegram_router.py` (parser + `RouteController`)
* `cw/telegram_longprompt.py` (integração: hook de texto/legenda, botões `r*`, `final`/`tab_name`/`msg_id` no `_exec`)
* `cw/telegram_bot.py` (`/apelido`, `/apelidos`, ajuda)
* `claude_web.py` (`OrbitaTgBackend.send_prompt(..., msg_id=None)`)
* testes: `test_p1c1_routing.py` (novo); `test_p1c_longprompt.py` (1 teste passou a usar uma frase neutra, pois "quais abas estão rodando?" agora é tratada pelo roteador)

## 4. Uso
* `crie uma aba pra lowtax` (sozinho) → cria a aba.
* Prompt P97.2.2 … `—` `crie uma aba pra lowtax` → cartão → *Criar aba e executar prompt* → aba "lowtax — P97.2.2" recebe só o prompt.
* `manda isso pro charlote` antes/depois do prompt (com `/apelido charlote lowtax`).
* `quais abas estão executando?`, `me mostra os projetos`, `cancela a execução dessa aba`.
* Mensagem tratada como comando por engano → *Não é comando: enviar tudo*.

## 5. Testes
`python -m pytest test_p1c1_routing.py test_p1c_longprompt.py test_p42.py -q` (Telegram/backend simulados; prompts sintéticos).
Cobrem: comando antes/depois/mesma mensagem, várias partes, arquivo `.txt` com legenda, aba nova e existente, apelido, erro
de digitação, ambiguidade, destino inexistente, comando em código, correção manual, cancelamento, clique duplicado, preservação
íntegra, instrução de gerenciamento fora do prompt, msg_id estável e regressões P1c/P1.1/Telegram.

## 6. Limites e pendências
* Homologação com Telegram real (bot de teste) e prompt Lowtax real **não** feita; nenhum prompt real de publicação foi reexecutado.
* Mensagens longas em partes só são analisadas quando o usuário toca em *Executar prompt* (o cartão aparece ali).
* Interpretação é só pt-BR e por padrões; frases fora da lista seguem como prompt normal (ou ao interpretador).

## 7. Publicação
Não publicar sem autorização. Plano: homologar com bot de teste → incluir na `v0.2.0-rc18` com Tailscale Connect.

## 8. P1c.2 — revisão e homologação (desenvolvimento)
**Suíte completa:** ver relatório final. Falhas pré-existentes (não relacionadas): `test_p34` (scripts/p63_compare.py),
`test_p35` (duplicar), `test_queue` e 2 de `test_sessions`. As 11 regressões que o P1c.1 havia causado em `test_p46/p47`
foram corrigidas no código (o roteador não rouba mais do agente do bot as consultas simples); nenhum teste foi enfraquecido.
Skips: 5, todos de ambiente (modo 0600 só POSIX, URL real de Brain Connect, bash real só Mac/Linux, ORBITA_GATEWAY_TOKEN).

**Frases naturais novas:** "cria uma conversa no projeto MAIA e manda esse prompt" / "…e manda: <texto>" (sufixo
"e manda/executa/roda esse prompt" vira `exec`), "cria uma aba no órbita e executa esse prompt", "continua na última conversa
do lowtax", "continua no lowtax", "me mostra quais projetos estão rodando". Sem prompt na mesma mensagem, "crie uma aba e
execute esse prompt" abre o modo prompt longo com a aba nova como destino e espera o prompt.

**Caminhos antigos:** o roteador agora vem antes do interpretador (LLM). Tudo que cria aba/manda prompt reconhecido passa pelo
mesmo cartão, mesma resolução de destino e mesma trava de execução. O que sobra para o interpretador (frases livres, ex. "cria
uma conversa no projeto MAIA, depois manda …") mantém o comportamento original, agora com `msg_id` estável por mensagem do
Telegram (`tg-u<update_id>` / `tg-q<callback_id>`) para o `/api/send` deduplicar; `/nova` e `/enviar` (sintaxe explícita) também.
Com o agente do bot (P46/P47) ativo, listagens simples (“quais abas estão abertas?”) continuam com o agente, para manter
histórico/memória; o filtro "executando/rodando" é tratado pelo roteador.

**Cartão (agora já na chegada do prompt grande, a cada parte):** Projeto, nome sugerido da aba, número do prompt, caracteres,
partes, comando de gerenciamento e prévia. Ações: Criar aba e executar prompt · Criar aba sem executar (cria a aba uma única
vez; o prompt fica guardado, com Executar prompt disponível) · Alterar destino · Editar nome · Visualizar prompt · Enviar tudo
como prompt · Cancelar. Mesmo sem cartão, aba nova recebe o nome "Projeto — Pnn" automaticamente quando o prompt tem número.

## 9. P3.1 — fechamento do Telegram (desenvolvimento)
**Suíte completa (P3.1, 2026-12-10):** `1378 passed, 5 skipped, 5 failed` (baseline anterior: 1356/5/5). As 5 falhas são as mesmas pré-existentes
(`test_p34`, `test_p35`, `test_queue`, 2× `test_sessions`); nenhum teste foi enfraquecido nem ignorado.

**Correção encontrada na revisão:** depois de *Criar aba sem executar*, o texto "final" (sem a linha do comando) ficava congelado em `d["final"]`.
Se uma nova parte chegasse depois, *Executar prompt* enviaria a versão antiga e incompleta. Agora: (1) `add_part` apaga `final`/`route`/`routed`/`tab_name`;
(2) `_exec` só usa `final` se a impressão digital (`final_fp`) do texto atual for a mesma; senão avisa "O prompt mudou depois da revisão" e não envia;
(3) botões de cartões antigos já eram revalidados por `fingerprint` (`on_button`). A aba criada continua sendo reaproveitada (nunca duplicada).

**Caminhos que ainda usam o interpretador (LLM) antigo:** só texto curto (<3500 caracteres) que o roteador não reconhece como comando de gerenciamento
(conversa livre, frases compostas como "cria uma conversa no projeto MAIA, depois manda …"), `/nova` e `/enviar`. Eles seguem o comportamento original,
com `msg_id` estável. Quando um prompt longo/composto é ambíguo, o roteador **não** executa: mostra o cartão (ou segue como prompt normal só após toque).
Testes novos: comandos compostos/ambíguos sem execução; cartão antigo após nova parte; clique triplo = 1 aba/1 envio/1 execução.

**Instância real do bot:** o bot do Telegram do usuário, habilitado, `chat_id` único na allowlist, dados em `%APPDATA%\Orbita` — rodando no **Órbita instalado
(`Orbita.exe`, rc17, porta 8765)** deste computador. É long polling com **uma instância por token**: **não** inicie uma segunda instância (ex.: o código
de desenvolvimento) com o mesmo token. O rc17 instalado **não** tem o roteador; só a rc18 terá. Nenhum prompt real (Lowtax) foi reexecutado.

### Homologação manual (depende de você; só com a rc18 instalada, ou um bot de teste separado)
Use apenas prompts sintéticos, por exemplo `# P99.9.9 — Teste sintético\nResponda apenas: OK.` + linha final `crie uma aba pra <projeto de teste>`.
1. Envie o prompt sintético (curto e depois >3500 caracteres, em 2 partes) terminando com o comando → deve aparecer o **cartão**; nada executa antes do toque.
2. *Visualizar prompt* → a linha do comando não aparece. *Criar aba e executar* → 1 aba "Projeto — P99.9.9", 1 envio.
3. Toque duas vezes rápido no botão → continua 1 aba/1 envio. Envie uma parte extra e toque no cartão antigo → pede revisão.
4. `crie uma aba pra projeto-inexistente` → avisa e não cria. Frase composta ("…e apaga a aba X") → não executa.
5. *Criar aba sem executar* → aba criada, prompt guardado; *Executar prompt* depois → envia uma vez.
Se algo executar sem toque: pare o bot (Configurações → Telegram → desativar) e registre o texto exato.

## 10. P3.2 — mensagens exatas para homologar no Telegram (após atualizar para a rc18)
Use um **projeto descartável** (crie uma pasta vazia, ex. `C:\Users\<você>\orbita-teste-tg`, e abra-a no Órbita uma vez; abaixo chamado `orbita-teste-tg`). Prompt **sintético**, sem tocar produção. Dê o apelido uma vez: `/apelido teste orbita-teste-tg`.
Antes de tudo, confirme no Órbita que **nenhuma aba está executando**. Envie ao bot, uma por vez, esperando a resposta:
1. **Aba por linguagem natural:** `crie uma aba pra orbita-teste-tg` → o bot cria a aba e confirma o projeto (sem prompt, nada é executado).
2. **Projeto + número, prompt curto, comando no fim** (envie tudo como UMA mensagem):
   ```
   # P99.9.9 — Teste sintético
   Responda apenas: OK-99.9.9. Não altere nenhum arquivo nem rode comandos.
   ---
   crie uma aba pra orbita-teste-tg
   ```
   → cartão: projeto `orbita-teste-tg`, nome sugerido `… — P99.9.9`, comando identificado, prévia **sem** a linha "crie uma aba…". Nada executou ainda.
3. **Visualizar prompt:** toque em *Visualizar prompt* → só as 2 linhas do prompt.
4. **Alterar destino:** toque em *Alterar destino* → escolha outra aba/projeto da lista → o cartão muda o destino. (Volte para `orbita-teste-tg`.)
5. **Criar aba sem executar:** toque em *Criar aba sem executar* → aba criada, prompt guardado, nada executou. Toque de novo → "A aba já foi criada" (sem duplicar). Depois *Executar prompt* → executa uma vez.
6. **Criar aba e executar:** repita a mensagem do passo 2 e toque em *Criar aba e executar prompt* → 1 aba, 1 execução, resposta `OK-99.9.9`. Toque duas vezes rápido: continua 1.
7. **Cancelar:** repita o passo 2 e toque em *Cancelar* → nada é criado nem executado.
8. **Prompt grande em várias mensagens:** envie 3 mensagens, cada uma com `# P99.9.8 — Teste grande` na primeira e depois ~3500+ caracteres de texto de enchimento (ex.: a frase `Linha de enchimento sintética. ` repetida ~120 vezes), terminando a última parte com a instrução real `Responda apenas: OK-99.9.8.` e, em mensagem separada, `manda isso pro teste`. → o cartão mostra N partes e total de caracteres; confirme que nenhuma parte executa antes do toque; *Executar* → resposta `OK-99.9.8`. Se chegar outra parte **depois** do cartão e você tocar no cartão antigo, o bot deve pedir revisão.
9. **Comando composto/ambíguo (deve NÃO executar):** `crie uma aba pra orbita-teste-tg e depois apague a aba do maia` → não pode criar/apagar sem confirmação.
10. **Projeto inexistente:** `crie uma aba pra projeto-que-nao-existe` → avisa e não cria.
11. **Resposta completa:** a resposta do Claude chega inteira no Telegram (aviso único de término). Se aparecer duplicada, anote o horário.
Critério: nenhum envio sem toque; no máximo 1 aba e 1 execução por prompt. Qualquer desvio: Configurações → Telegram → desativar e registrar o texto exato. **Status: não homologado em Telegram real até você executar.**
