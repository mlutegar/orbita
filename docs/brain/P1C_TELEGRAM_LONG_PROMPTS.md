# Órbita P1c — Órbita Telegram Long Prompts

Data: 09/12/2026 · Estado: **implementado em desenvolvimento, sem push e sem deploy**.

## 1. Causa raiz confirmada

Evidências (log de auditoria `orbita_telegram_audit.log` e transcript da aba `charlote - P0`, aba `…::6409ff924fe3`):

| Hora | Evento |
|---|---|
| 13:47:17 | `create_tab` + prompt de **3937** caracteres (parte 1) |
| 13:47:34 | `send_prompt` de **4000** (parte 2, começa em "etapa.") |
| 13:47:41 | `send_prompt` de **1285** (parte 3) |

No transcript: a parte 1 foi respondida sozinha ("Vou começar a imersão pela estrutura do repositório…", 102 caracteres); a parte 2 chegou com o turno em andamento e apareceu "⏹ Interrompido"; o mesmo ocorreu com a parte 3; só depois o Claude disse "Recebi o restante do P0. A última chamada foi interrompida…" e produziu o relatório final (5012 caracteres, "conclusão: parcial").

Diagnóstico por item:

- **Perda de conteúdo:** não. As 3 partes chegaram inteiras e na ordem.
- **Execução parcial:** sim. A parte 1 executou sozinha e foi interrompida duas vezes (trabalho jogado fora e refeito).
- **Execução duplicada:** não houve duas execuções completas; houve 3 turnos encadeados sobre o mesmo prompt dividido.
- **Notificações duplicadas:** sim. Cada fim de turno (`busy=false`) gerava "✅ terminou" lendo a *última* fala da aba naquele instante; como os dois turnos interrompidos só tinham a fala inicial, os dois avisos mostraram o mesmo "Vou começar…". O bot confundia "fim de turno" (inclusive interrompido) com "execução concluída" e não ligava o aviso a uma execução.
- **Não comprovado:** quem emitiu o `/api/interrupt`. O audit não tem `stop_tab`; o caminho de envio do bot só chama `/api/send`. Fica como pendência (ver backlog).

Causa estrutural: o agente tratava **cada mensagem do Telegram como um comando independente** (`send_prompt`), e o Telegram divide textos colados em mensagens de até ~4096 caracteres. Havia ainda dois cortes que agravavam: o texto passava pelo modelo roteador (que "copia literalmente") e `_build_prompt` corta a mensagem do usuário em 4000 caracteres.

## 2. Arquitetura anterior

`mensagem → TelegramBot.handle_update → agente (LLM roteador) → enviar_prompt → backend.send_prompt → /api/send → run_send (fila por aba, uma chamada por mensagem)`. Aviso de término: `busy=false` → `last_assistant(aba)`.

## 3. Arquitetura corrigida

Novo módulo `cw/telegram_longprompt.py`; integração mínima em `cw/telegram_bot.py` e três métodos de leitura em `OrbitaTgBackend` (`claude_web.py`).

- **Composição**: um rascunho por chat/usuário, com destino (aba existente ou nova aba). Partes só são acumuladas.
- **Execução única**: botão "Executar prompt" junta as partes (separador `\n`) e faz **uma** chamada `send_prompt`. O estado do rascunho passa a `executing` de forma atômica (sem `await` entre checar e trocar) e há um lock: cliques repetidos/simultâneos caem em "já enviado".
- **Execução rastreada** (`run id`): `queued → running → done | failed | interrupted | unknown`. Liga-se ao primeiro `busy=true` da aba; guarda o índice do transcript no início do turno.
- **Aviso terminal único**: só quando o turno da execução termina; `interrupted` não se passa por "concluído"; `terminal_sent` impede repetição. Sem execução rastreada, o aviso só sai se houver fala nova desde o início do turno (acabou a repetição do mesmo "Vou começar…").
- **Resposta correta**: "Ver resposta" usa o índice guardado (a resposta *daquela* execução), mostra a fala final inteira (dividida em mensagens de 4000; acima de 24 mil caracteres, vai como arquivo) e há `⬇ .md` / `⬇ .txt` (todas as falas do turno) e `🔗 Abrir no Órbita` (raiz do Órbita pelo link de rede; sem deep link por aba).
- **Deduplicação**: updates do Telegram por `(update_id, message_id)`.
- **Persistência**: `orbita_telegram_compose.json` (chmod 600, escrita atômica). Após reiniciar, o rascunho volta como *recuperado* e **nunca executa sozinho** (os botões antigos são só RAM e expiram; é preciso `/longo` e novo clique). Execuções `queued/running` viram `unknown` e **nunca são repetidas**.
- **Expiração**: rascunho sem atividade por 2 h é descartado (com aviso na próxima mensagem).

## 4. Fluxo de envio pelo Telegram

Estados mostrados: 📨 recebido · 🕓 aguardando confirmação · ⏳ na fila · ⚙️ em execução · ✅ concluído · 🚫 cancelado · ❌ falhou (+ ⏹ interrompido e ❓ desconhecido).

1. `/longo` → escolha a aba (💬) ou "➕ Nova aba em <projeto>". Modo prompt longo ativo.
2. Envie as partes. A cada parte: "➕ Parte N recebida — N parte(s) · X caracteres". **Nada executa.**
3. Botões: ▶️ Executar prompt · 👁 Visualizar conteúdo (arquivo `.md` se > 3500) · 🧹 Limpar conteúdo · ✖ Cancelar · 🔁 Trocar aba (mantém o conteúdo).
4. Toque em ▶️: "Enviado como UM prompt… Execução rXXXXXX". Um único aviso ao terminar.

**Sem `/longo`**: mensagem ≥ 3500 caracteres é *segurada* ("NÃO executei nada… se vierem mais partes, junto todas aqui") com [📂 Escolher aba] [➡️ Enviar normal (só esta)] [✖ Cancelar]. Partes seguintes entram no mesmo rascunho. Evidência de divisão = tamanho próximo ao limite do Telegram; **não há timer** e nada é executado sem o clique. Mensagens curtas seguem o fluxo normal. Comandos `/…` e áudio nunca entram na composição.

## 5. Arquivos `.md` / `.txt`

Envie o arquivo ao bot. Ele valida (extensão, ≤ 512 KB, sem bytes nulos, UTF-8 estrito — BOM aceito —, não vazio, ≤ 200 mil caracteres), mostra nome e caracteres, e diz que o conteúdo será usado **como prompt** (não como anexo). Escolha a aba e toque em **▶️ Executar como prompt** (sem o clique, nada roda). Conteúdo preservado byte a byte, sem junção. Outros formatos são recusados com explicação; este bot não analisa anexos.

## 6. Limites reais

| Limite | Valor | Origem |
|---|---|---|
| Mensagem do Telegram | 4096 unidades UTF-16 (observado 3937/4000) | Telegram |
| Texto acumulado | **200.000 caracteres** (aviso a partir de 100.000) | Órbita (conservador) |
| Partes | 200 | Órbita |
| Arquivo | 512 KB | Órbita |
| Mensagem normal ao agente | 20.000 (ferramenta) / 4.000 (`_build_prompt`) | existente, **só fora do modo longo** |

Quando uma parte passaria do teto, ela é **recusada inteira** (nada é truncado) e o que já foi recebido permanece. Pelo lado do Órbita, `/api/send` → `run_send` → `ClaudeSDKClient.query(text)` não tem teto próprio de caracteres e o texto não passa pelo modelo roteador no modo longo. **Teto efetivo do motor (janela de contexto do Claude) não foi medido com sessão real**: os testes de 10 mil, 20 mil e 50 mil caracteres verificam a integridade no pipeline do bot com backend simulado, não o comportamento do modelo. Homologar com sessão descartável antes de confiar acima de ~50 mil.

Fidelidade: o Telegram descarta o espaço/quebra do ponto de corte entre mensagens; as partes são unidas com `\n`. Se o corte ocorrer no meio de uma palavra, vale conferir em 👁 Visualizar. Formatação colada (blocos de código, negrito, código inline, links) chega ao bot como *entidades*; elas são reconvertidas para Markdown (` ``` `, `**`, `` ` ``, `[x](url)`), preservando código e JSON. Texto começado por `!` é recusado (sem terminal remoto, como antes).

## 7. Arquivos modificados

- `cw/telegram_longprompt.py` (novo)
- `cw/telegram_bot.py` (dedupe de updates, documentos, `/longo` `/cancelar`, botões `lp`, avisos por execução)
- `claude_web.py` (`OrbitaTgBackend.transcript_len`, `turn_since`, `orbita_url`)
- `test_p1c_longprompt.py` (novo, 34 testes)
- `docs/brain/{P1C_TELEGRAM_LONG_PROMPTS (novo), ORBITA_PROMPT_CONTROL, ORBITA_STATUS, ORBITA_BACKLOG}.md`

Não alterados: autenticação Anthropic, Agent Gateway do IAZAN, frontend.

## 8. Testes

`python -m pytest test_p1c_longprompt.py -q` → 34 passed. Cobrem: curta convencional; 3 partes; caso 3937+4000+1285 (segurado sem `/longo`); 10k/20k/50k; `.md`/`.txt` (BOM, JSON, emoji, indentação); arquivos inválidos; entidades→Markdown; limpar/cancelar; troca de aba; expiração; aba fechada; update duplicado; 3 cliques simultâneos; resultado desconhecido (sem retry) e recusa conhecida (mantém rascunho); reinício (recupera sem executar, botões antigos morrem, run vira `unknown`); chat não autorizado; aviso único + "Ver resposta" correta + `.md/.txt`; interrompido ≠ concluído; sem aviso antes do fim; fila; execuções simultâneas em abas distintas; nova aba.

Suíte completa: **1104 passed, 5 failed, 3 skipped**. As mesmas 5 falhas existem sem as mudanças (stash): `test_p34::test_no_subprocess_call_without_no_window`, `test_p35::test_duplicar_nunca_fecha_a_aba_original`, `test_queue::test_add_remove_reorder_sync_between_devices`, `test_sessions::test_set_claude_session_id_grava_novo`, `test_sessions::test_provider_for_key_e_independente_por_aba`. Baseline: 1070 passed.

Observação de ambiente: neste computador o pytest às vezes falha ao importar `claude_agent_sdk` quando a saída vai por pipe; com a saída redirecionada para arquivo passa (também sem as mudanças).

## 9. Guia pelo celular

1. No ChatGPT, copie o prompt inteiro.
2. No Telegram, abra o bot e envie `/longo`; toque na aba (ou em "Nova aba em…").
3. Cole o prompt. Se o Telegram o dividir, **não precisa fazer nada**: cada parte é guardada.
4. Confira "N parte(s) · X caracteres". Toque em 👁 para ver o conteúdo, se quiser.
5. Toque em ▶️ **Executar prompt**. Uma execução, um aviso ao terminar.
6. No aviso: **Ver resposta**, **⬇ .md**, **⬇ .txt**, **🔗 Abrir no Órbita**.
7. Errou? ✖ Cancelar (ou `/cancelar`) ou 🧹 Limpar. Mais fácil ainda: salve o prompt como `.md`/`.txt`, envie o arquivo e toque em ▶️ Executar como prompt.

## 10. Plano de deploy

1. Autorização do usuário (nenhum push/deploy feito).
2. Merge do branch; build padrão do Órbita (sem mudanças de frontend/dependências).
3. Reiniciar o Órbita (cria `orbita_telegram_compose.json` sozinho).
4. Homologar: sessão descartável, prompt sintético de 20k e arquivo `.md`; conferir um único aviso.
5. Só depois, usar com projetos reais.

## 11. Plano de rollback

Reverter o commit (arquivos do §7). Dados: `orbita_telegram_compose.json` pode ser apagado sem efeito colateral; nenhum outro arquivo de dados mudou de formato. Sem migração.

## 12. Pendências

Ver `ORBITA_BACKLOG.md` (Órbita P1c): homologação real de tamanho; origem do `⏹ Interrompido`; deep link por aba; voz fora do modo longo; duas partes enviadas *antes* do primeiro `/longo` por um cliente que reordena mensagens não são detectadas (o rascunho segurado cobre o caso comum).

## Órbita P2.2 — Deploy e homologação (2026-12-09)

- **Commit:** `cf64de7`, em produção desde o deploy `251cb96` → `6251b22`.
- **Homologação em produção:** código real do bot + transporte Telegram **falso** contra sessão Órbita real (o bot nativo **não está configurado** na VPS: `token_set:false`). 20/21 verificações OK; a restante é desenho: a quebra de linha final do `.md` é aparada (122 vs 123 caracteres; igual após `strip`). Cobertos: mensagens curtas, modo longo, simulação de 3 partes (9222 caracteres), execução única, importação `.md`/`.txt`, cancelamento, sem duplicidade, aviso de conclusão só no fim real, recuperação da resposta completa. O P0 real do Charlote não foi repetido.
- **Pendente (seu teste):** Telegram real no celular (token do bot, `/longo`, envio de partes e arquivo).
- **Como usar no celular:** `/longo` → escolher a aba → enviar as partes ou um `.md`/`.txt` → botão "Executar como prompt" → aguardar o aviso único de conclusão; `/cancelar` descarta o rascunho.
