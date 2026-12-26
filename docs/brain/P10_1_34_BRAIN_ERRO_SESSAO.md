# P10.1.34 — Erro interno no Brain e reinício de sessão sem perda

- **Data:** 2026-12-25 · **Branch:** `fix/p10.1.34-brain-erro-sessao` (worktree `orbita-wt-p10134`, sobre a master `e55992c`, última tag `v0.2.0-rc39`) · **Sem merge, tag, release ou deploy.**
- Ocorrência: relatório de um prompt (P0) recebido; a análise automática falhou com "Erro interno (ValueError)"; o cartão mostrou "Falha ao analisar" (com "Ver relatório" e "Tentar analisar novamente"); o usuário não tinha como reiniciar o agente do Brain sem arriscar a conversa.

## 1. Diagnóstico

**Verificado**
- Os logs locais (`claude_web.log` e `claude_web.log.1`, somente leitura) **não contêm traceback do Brain** no horário (a rotação atual cobre 15:41–23:21 de 25/12; não há nenhum `ERROR` do Brain). Os `ValueError` que existem no log são de outra origem (bandeja do sistema, `string too long (71, maximum length 64)`, em dezembro/19) e **não têm relação** com o Brain.
- O motivo de não haver traceback é um **defeito comprovado**: em `service.py::_execute` a exceção era capturada por `except Exception`, virava só `Erro interno (<tipo>)` na conversa e **nada era registrado no log**. O mesmo em `claude_cli.stream_turn` (só o nome do tipo ia para a mensagem).
- Reproduzido na master (`e55992c`) com dados sintéticos: um `ValueError` em qualquer etapa do turno produz exatamente `Erro interno (ValueError).` e nenhuma linha no log.
- Pelo comportamento descrito (mensagem de sistema apareceu **e** não houve resposta parcial), a falha ocorreu **antes** do streaming do Claude: leitura de memória/base, anexos antigos, leitura de arquivos citados, montagem do prompt. Se houvesse texto parcial, o código antigo não teria criado a mensagem de sistema.

**Não comprovado (hipóteses)**
- A linha exata que levantou o `ValueError` **não é conhecida**: sem traceback não dá para provar. Fuzz sintético (relatório de 60 KB com tabelas Markdown, 20+ formas de caminho do Windows, NUL, substitutos Unicode, blocos de código, 5 variações de texto) em `start_run`/`resolve_in_root` **não reproduziu** o erro. Hipóteses mais prováveis: leitura de arquivos citados no relatório (`access_begin`), recuperação de memória/base (`_retrieve`) ou montagem do contexto. Rejeitadas por inspeção: limite do stream-json (o leitor já usa 16 MB), `str.format` com texto do usuário (não há), `relpath` entre unidades (protegido por `inside`).
- Limite de contexto e formato inesperado de resposta: não há evidência.

**Por isso a correção é em duas frentes:** (a) o defeito comprovado (erro sem rastro, mensagem inútil, nada de recuperação) e (b) tornar opcionais as etapas opcionais, de modo que a mesma causa, qualquer que seja, **não derrube mais a análise**. Na próxima ocorrência o log e o "Copiar diagnóstico" terão arquivo:linha exatos.

## 2. Correção

- `cw/obrain/diagnostics.py` (novo): `diagnose_exception` gera tipo, **etapa**, `arquivo:linha função` e um código estável `BRN-<Tipo>-<4 hex>` (mesmo defeito → mesmo código). Tudo redigido: caminhos de usuário, e-mails, tokens e **trechos entre aspas da mensagem da exceção** (podem carregar conversa). O traceback do log também tem a última linha trocada pela versão segura.
- `service.py`: o erro vai para o log (`orbita.brain`) com traceback redigido; a conversa recebe mensagem em português com o código, "Nada foi perdido" e os caminhos (tentar de novo, "Reiniciar sessão do Brain", "Copiar diagnóstico"); o texto do diagnóstico fica na tabela nova `brain_diagnostics` (banco v13). A mensagem de erro agora **sempre** é registrada, também quando há resposta parcial.
- **Contexto opcional degrada em vez de derrubar a análise:** recuperação de memória/base (cai para só a memória), anexos antigos, leitura de arquivos citados e os registros automáticos pós-resposta (memória, prompts, mensagens). Cada falha vira aviso discreto com código; o turno segue.
- `exec_loop.py`: a falha de análise por erro interno passa a ter código próprio (`internal_error`) e texto claro no cartão. "Tentar analisar novamente" continua idempotente (uma tentativa por vez, nunca reexecuta o prompt técnico, nunca duplica o relatório).
- Frontend: botão **Copiar diagnóstico** na mensagem de erro (texto vem de `GET /api/obrain/diagnostic`).

## 3. Reiniciar sessão do Brain

- Ação **"Reiniciar sessão do Brain"** na aba **Sessão** (com confirmação que explica o que acontece e o que não muda) e, quando há falhas repetidas, como **sugestão de um clique** no topo da conversa. Nunca reinicia sozinho.
- `POST /api/obrain/session/restart` → `restart_brain_session`: (1) se há resposta em andamento, recusa (`busy`) — só cancela com `force`; (2) encerra só o processo desta conversa (`engine.cancel(conv_id)`, pelo PID guardado no motor, nunca por nome); (3) `Store.restart_session`, **atômico**: a sessão ativa vira `restarted` (o id antigo do Claude fica no banco e é listado na aba Sessão), nasce outra com `turns=0`; (4) evento discreto na conversa: "Sessão do Brain reiniciada…" com o prefixo do id antigo.
- **Contexto reconstruído** no próximo envio, a partir do que o Órbita guarda: instruções efetivas (prompt de sistema), memória e base do projeto, mensagens recentes dentro do orçamento, checkpoints e um bloco **"PENDÊNCIAS DE ANÁLISE"** (só metadados: código e estado de relatórios pendentes/falhos; o texto integral continua guardado e é reenviado pelo "Tentar analisar novamente").
- **Nunca apaga** mensagens, relatórios, anexos, memórias, prompts ou vínculos (teste compara o histórico antes e depois).
- **Idempotente:** `expected_session_id` — duas janelas com a mesma sessão antiga criam uma só; sem `expected_session_id`, repetir enquanto a nova ainda não foi usada não cria outra.
- **Isolamento:** só a conversa/projeto em questão (teste com dois projetos: histórico, sessões e contexto do outro intactos).
- **Sugestão automática** (`session_info.suggest_restart`): 2 erros internos seguidos **desde a sessão atual**, ou falha de retomada (`session_missing`).

## 4. Testes

`test_p10_1_34_brain_sessao.py` (14): diagnóstico sem segredos/caminhos/conteúdo; código estável; ValueError crítico → mensagem amigável + log com traceback; contexto opcional e registros automáticos não derrubam; "Tentar analisar novamente" sem duplicar (duas janelas em paralelo: uma só análise); reinício preserva histórico, reconstrói contexto (o motor simulado registra o prompt recebido), inclui relatório pendente, duas janelas, recusa durante resposta, sugestão após 2 falhas e após falha de resume, isolamento, nada apagado.
E2E em Chromium (`scripts/p10134_e2e.py` + `scripts/p10134_server.py`, Órbita real com CLI falso): 9 verificações por viewport, desktop e mobile, tema claro e escuro; capturas em `docs/brain/p10134-capturas/`. Números da suíte completa, lint e build: ver relatório final e `CHANGELOG`.

## 5. Limitações

- A **causa exata** do ValueError da ocorrência real **não foi provada** (sem traceback no log). A correção a neutraliza onde era opcional e passa a registrar o rastro.
- Se o ValueError estiver numa etapa essencial (ex.: montagem do prompt), o turno ainda falha — agora com código, diagnóstico e sugestão de reinício.
- O reinício não restaura o que não estava guardado no Órbita (ex.: detalhes só presentes na sessão interna do Claude); o aviso é o mesmo da recuperação existente.
- Não homologado com o Claude real nem no app instalado.

## 6. Rollback

Reverter os commits P10.1.34. O banco passa a v13 (tabela `brain_diagnostics`, aditiva); versões anteriores recusam bancos mais novos (`db_too_new`) — há cópia automática pré-migração em `backups/`. Sessões marcadas `restarted` são ignoradas por versões antigas (só `active` conta).
