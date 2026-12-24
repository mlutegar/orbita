# P10.1.15 — Auditoria das instruções e funcionalidades do Brain

**Base auditada:** `origin/master` = `ff71681` (0.2.0-rc34; inclui P10.1.20/24). **Branch:** `audit/p10.1.15-brain-instrucoes` (worktree `orbita-wt-p10115`, criada nova; não existia).
**Fora da base (branches, não publicadas):** P10.1.27 Mensagens (`orbita-wt-mensagens`, **alterações não commitadas**, sem commit próprio além da rc34) e demais worktrees (audio, edgetts, groq, interrupt, porta etc.) — tratadas só como "em andamento".
**Modo:** RÁPIDO, estático + 1 execução sintética local (sem Claude real, sem suíte, sem build). Nada do produto foi alterado.
Observação: o repositório principal está em `wip/p10.1.20-24-sobre-rc32` com mudanças não commitadas (porta.py etc.); preservado, não tocado.

## Verificações
1. **Contexto efetivo (sintético, `context.system_prompt`)** — marcadores CORP/PESS/PROJ_LOCAL/PROJFILE: todos presentes; ordem 2→3→4→PRECEDÊNCIA correta; texto de BRAIN.md/INSTRUCOES.md cercado em `<dados_nao_confiaveis>` e a tag de fechamento injetada é neutralizada; pessoais/locais fora da cerca; `scan_override` detecta "ignore todas as regras"/"faça deploy automaticamente" (só **aviso**). Truncamento: 60.000 caracteres por nível, **silencioso** (sem marcador de corte nem aviso). Sem nenhuma instrução editável, o bloco PRECEDÊNCIA não é emitido (esperado).
2. **Fluxos (leitura de código)** — `service._guidelines` é chamado a cada mensagem (service.py:592, 716) e relê BRAIN.md/INSTRUCOES.md da base + pessoal do SQLite; o texto é escrito em `system-prompt.txt` e passado em `--append-system-prompt-file` a cada turno, inclusive `--resume` (claude_cli.py:75-90). Logo, atualização entre turnos e retomada: **comprovados por código**. Isolamento: arquivo de projeto vem de `projects/<id>/` da base via `safe_join`; recuperação de KB só do projeto + global autorizado.
3. **Autorização/segurança** — SYSTEM regra 1/2/5/8: Brain não executa, não envia, registrar ≠ autorizar, continuidade só por clique. Relatórios de execução tratados como dado. Publicação/deploy: nenhuma regra fixa sobre canal Teste/estável no contexto do Brain.

## Matriz por requisito
Legenda: **C** comprovado · **P** parcial · **A** ausente · **X** conflitante · **N** não verificável (sem modelo real). "Contexto" = chega ao modelo.

| # | Requisito | Origem (arquivo:linha) | No contexto? | Mecanismo funcional | Status | Impacto / Recomendação |
|---|---|---|---|---|---|---|
| 1 | 4 níveis, precedência | context.py `SYSTEM`, `PRECEDENCE`, `system_prompt` | Sim | Texto + cerca de dados | C (estrutura) / N (adesão) | "Políticas obrigatórias" de BRAIN.md só é *pedida* ao modelo; nada impõe. |
| 2 | Atualização entre turnos / retomada | service.py:592,716; claude_cli.py:75 | Sim | Releitura por mensagem | C | — |
| 3 | Truncamento | context.py `INSTR_MAX=60000` | Parcial | `[:60000]` silencioso | P | Corte sem aviso pode perder regras do fim. Adicionar marcador e aviso na UI. |
| 4 | Regras fixas de gestão (numeração, histórico, reuso, cronograma) | SYSTEM só cita "prompts numerados"; `prompt_ids.py` (P0, P1.1…) | Só numeração | Numeração por projeto no código (UNIQUE project_key+code) | P | Cronograma/prioridades/consulta ao histórico não estão em regra fixa; dependem do usuário escrever no BRAIN.md. |
| 5 | Padrão de prompt (id, dir/branch, objetivo, escopo, restrições, aceitação) | `TEMPLATE` em ui_service.py:~60 (modelo editável, só como sugestão ao criar instruções) | Só se copiado | Nenhum | P | Template cita testes/commit/push/relatório; **não** tem RÁPIDO/COMPLETO. |
| 6 | Modos RÁPIDO/COMPLETO (≤40 linhas, 3 verificações, parar após 2 falhas, relatório ≤5 linhas; gatilhos do COMPLETO) | Nenhum no código/SYSTEM/template/BRAIN.md modelo | **Não** | — | **A** | Regra existe só no pedido do usuário; o Brain não a conhece. Núcleo da P10.1.15.1. |
| 7 | Cada prompt em `.prompt.md` + linha em `PROMPTS.md` (objetivo/status/commit/pendência) | kb.py:25 cria `PROMPTS.md` vazio; prompts ficam no SQLite (`prompts`, `prompt_versions`); sync.py:91 só reconhece `/prompts/` | Não | Nenhum gerador de `.prompt.md` nem de linha em PROMPTS.md | **A** | Registro em arquivo é manual. Em `master` não há linha de P10.1.15 em PROMPTS.md/ORBITA_PROMPT_CONTROL.md (o `PROMPTS.md` do vault do usuário não está no repo; **não verificado**). |
| 8 | Reconciliar ORBITA_PROMPT_CONTROL.md | docs/brain/ORBITA_PROMPT_CONTROL.md (P10.1.20/24/24.1 presentes até rc34) | n/a | Manual, por integrador | P | P10.1.15 ainda sem entrada; P10.1.27 modifica o arquivo no worktree dela (risco de conflito → integrador). |
| 9 | Paralelo: uma tarefa por vez, sugerir, aguardar aprovação | ui_service TEMPLATE ("use worktrees só quando eu autorizar"); SYSTEM regra 8 | Parcial (template) | Sem verificação de dependências/arquivos/capacidade; `HEAVY_READS` é só performance | P | Sem mecanismo de acompanhamento simultâneo, bloqueios ou integração única. P10.1.20/24 entregam execução/continuidade/encerramento por prompt (publicado rc34), **não** orquestração paralela. P10.1.20.1: não presumido. |
| 10 | Brain responde perguntas de agentes / recuperação | followup.py + `orbita-continuacao` (SYSTEM regra 8), recovery bootstrap (context.py `assemble_bootstrap`) | Sim | Cartão + clique do usuário | C (recuperação/continuidade) / P (resposta a pergunta de agente) | Não há detecção de "agente fez pergunta". |
| 11 | Git/segurança (sem force push, preservar alterações, sem deploy sem autorização) | TEMPLATE; SYSTEM regras 1,5,8 | Parcial | Brain só propõe texto | P | Política do canal Teste autorizado está no CLAUDE.md do repo, **não** no contexto do Brain. Adesão N. |
| 12 | Relatórios: comparar pedido×resultado, distinguir implementado/testado/homologado/publicado, não inventar | SYSTEM regras 3, 8, 9 (relatado × conferido × hipótese × teste) | Sim | Texto; `exec_loop` marca relatório incompleto | C (estrutura) / N (adesão) | Falta o 4º eixo "homologado/publicado" explícito. |
| 13 | Perguntas só em casos restritos / delegar decisões técnicas | Nenhum | Não | — | A | Incluir na P10.1.15.1. |
| 14 | Mensagens (destinatários, tom, pendente/enviada/respondida, MENSAGENS.md) | **master:** SYSTEM só diz "prepare mensagens"; **P10.1.27 (não commitada):** `orbita-mensagem`, messages.py, MENSAGENS.md, rótulos | Master: mínimo. WIP: sim | WIP: aba/serviço novos | A na master / P no WIP | Branch não integrada ≠ publicada. Tom ("minúsculas, curtas, sem emoji") e destinatários não estão no WIP visível; não duplicar P10.1.27. |
| 15 | Prints: perguntar uma vez em mudança visual p/ cliente no COMPLETO; botão de captura por agente; escopo/revogação | Nenhum (só "sugira evidências visuais" no TEMPLATE) | Não | — | **A** | Sem pergunta única, sem botão/estado/revogação. |
| 16 | Aba Evidências, EVIDENCIAS.md, armazenamento privado, vínculo projeto/prompt/execução | grep em cw/, frontend/, static/: nada | Não | Anexos (att_service) existem, são outro conceito | **A** | Tarefa separada (ver abaixo). Captura de tela pessoal: sem mecanismo nem autorização específica. |
| 17 | Isolamento por projeto/segredos | kb.retrieve_kb, safe_join, SYSTEM regra 5/9 (segredos nunca lidos/gravados) | Sim | Código | C | Boa. |
| 18 | Sincronização com ChatGPT | — | — | Nenhuma | Não presumida | Conforme pedido. |
| 19 | Conflitos | TEMPLATE manda "gerar prompts completos... testes... documentação" para todo prompt | Se copiado | — | **X** | Contradiz o RÁPIDO padrão (sem testes novos, ≤40 linhas). Ajustar na P10.1.15.1. |

## Lacunas priorizadas
1. **(Alta)** Modos RÁPIDO/COMPLETO e padrão de prompt ausentes do contexto do Brain (#5,#6,#13,#19).
2. **(Alta)** Registro `.prompt.md` + linha em `PROMPTS.md` sem mecanismo (#7).
3. **(Média)** Truncamento silencioso de instruções a 60k (#3).
4. **(Média)** Paralelo: sem verificação/acompanhamento/integração (#9); política de publicação/Git do Órbita fora do contexto (#11).
5. **(Média)** Prints e Evidências inexistentes (#15,#16); Mensagens só em branch não integrada (#14).
6. **(Baixa)** Eixo "homologado/publicado" nos relatórios (#12); `scan_override` só avisa.

## Propostas
- **P10.1.15.1 (regras, RÁPIDO/COMPLETO):** acrescentar ao BRAIN.md modelo (nível 2, editável, sem mexer no código) e, se aprovado, bloco fixo curto em `SYSTEM`: modos e gatilhos, formato de prompt, perguntas restritas, política Git/publicação, relatório 4 eixos; remover contradição do TEMPLATE; marcador de truncamento. Sem tocar em execução/permissões.
- **P10.1.15.2 (COMPLETO, separada) — Evidências:** aba/serviço, EVIDENCIAS.md com caminhos relativos, imagens em armazenamento privado, vínculo projeto/prompt/execução, botão de captura por execução com revogação; captura de tela pessoal com autorização específica; dados sintéticos. Depende de decisão de escopo do usuário.
- Mensagens: aguardar P10.1.27; só auditar o tom/destinatários após integração.

## Não verificado
Adesão real do modelo (mock/prompt estático não prova); `PROMPTS.md` do vault real; conteúdo de BRAIN.md/INSTRUCOES.md reais do usuário; UI; P10.1.20.1; demais worktrees. Nenhuma suíte/build executada.
