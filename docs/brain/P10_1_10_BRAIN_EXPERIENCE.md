# Órbita — P10.1.10 — Experiência de conversa, memória automática e instruções do Brain

Branch `p10.1.10-brain-experience` (de `p10.1.9-brain-zip-attachments` @`26dcd0e`). Candidata **0.2.0-rc26** (não publicada). Sem merge, tag, release, deploy, VPS ou atualização da instalação principal. Nenhuma interação real com o Claude foi consumida (motor MOCK / CLI falso).

## 1. Problemas encontrados
| Problema | Causa |
|---|---|
| Espaços verticais enormes e listas "esticadas" nas respostas | `.ob-body { white-space: pre-wrap }` aplicado ao HTML do Markdown: cada `\n` entre blocos virava linha em branco. |
| Cartões/bordas por toda parte, resposta "de formulário" | Cada mensagem era um cartão com borda; propostas de memória e de prompt em painéis extras abaixo do compositor. |
| Burocracia de memória | Toda memória proposta pelo modelo entrava como `proposed` e exigia aceitar/rejeitar uma a uma. |
| "Salvar como prompt numerado" a cada prompt | O prompt só existia depois de clique (ou de "Salvar e executar"); havia painel de rascunhos **e** cartão no bloco (redundância). |
| `[anexo:att_...]` exposto | O texto do modelo era renderizado cru. |
| Instruções em 3 níveis, sem nível pessoal | Existiam Sistema, Global (BRAIN.md ou texto local) e Projeto; o texto "global" local misturava pessoal e corporativo. As práticas de gestão do usuário estavam **fixas no código** (`SYSTEM`). |

## 2. Memória automática
* O modelo continua emitindo blocos ` ```orbita-memory``` `; agora o Órbita os registra **sozinho** (`BrainService._auto_memory`), sem interromper a conversa e sem aprovação item a item.
* Tipos: `context` (informado pelo usuário), `preference`, `goal`, `decision` (só decisão explícita), `pending`, `result` (relatado), `plan`, `hypothesis`, `activity` (histórico: prompts gerados) e `fact` (**só** por confirmação do usuário na tela de Memória).
* **Hipótese não vira fato:** `fact` vindo do modelo é rebaixado a `hypothesis`; transformar em fato exige `confirm_fact` explícito (já existia e foi mantido/testado).
* **Origem** (`origin='auto'|'manual'`), conversa (`conv_id`) e mensagem (`source_msg`) ficam registradas. **Idempotente:** chave de deduplicação (`dedup`) por texto normalizado — a mesma informação dita de novo não duplica.
* **Confirmação só quando relevante:** itens marcados `"sensitive": true`, com escopo `corporate/shared/public`, ou com padrão comercial/pessoal (CPF/CNPJ, contrato, preço, R$, desconto, orçamento…) ficam `proposed` até o usuário confirmar; **não** entram no contexto do modelo enquanto isso. Segredos (token/senha/chave) **nunca** são gravados.
* Consulta, edição ("corrigir"), exclusão e confirmação continuam nas abas Decisões/Pendências/Memória (agora com os novos tipos e a marca "registrado automaticamente").
* Indicação discreta na conversa: uma linha "Memória atualizada · N registrados" (expansível); só os sensíveis mostram "confirmar/descartar" inline.
* **Nenhum commit/push** acontece por causa de uma memória (testado com `git log` e monkeypatch).

## 3. Registro automático de prompts
* Todo bloco ` ```orbita-prompt``` ` da resposta **final** (nunca parcial/streaming, nunca em falha) é registrado como prompt numerado em `draft` (`BrainService._auto_prompts`): identificador, **título** (linha `Título:` opcional), objetivo, projeto, conteúdo completo, conversa de origem (`conv_id`), mensagem (`source_msg`), `origin='auto'`.
* **Sem colisão:** numeração em transação `BEGIN IMMEDIATE` + conferência com a base de conhecimento (outros colaboradores) + repetição em caso de código tomado; teste com 6 threads × 10 prompts = 60 códigos únicos; numeração independente por projeto.
* **Sem duplicação:** o mesmo corpo no mesmo projeto reaproveita o código (retry, reprocessamento, duas janelas).
* **Revisão com histórico:** linha `Revisa: P3` (ou edição pelo usuário) cria nova versão do **mesmo** código; a anterior vai para `prompt_versions` (`GET /api/obrain/prompts/versions`).
* A mensagem ganha `prompt_refs` (código, título, estado, versão) por bloco (tabela `msg_prompts`); o bloco da conversa vira uma barra discreta: **ID · título · estado · copiar · editar · expandir · Executar no Claude Code**. Um único bloco por prompt (sem cartões redundantes).
* **Registrar ≠ autorizar:** `prompt_runs` continua vazio até o clique em "Executar" e a revisão no diálogo (testado).

## 4. Instruções em quatro níveis
| Nível | Conteúdo | Armazenamento | Quem é afetado | Edição |
|---|---|---|---|---|
| 1 Sistema Órbita | regras inegociáveis (código) | código; **diretrizes públicas** (`PUBLIC_GUIDELINES`) visíveis, sem revelar prompt interno | todos | **somente leitura** |
| 2 Corporativo | `BRAIN.md` da base | arquivo da base (Git) | colaboradores autorizados, **depois de sincronizar/publicar** | exige base + **confirmação explícita**; nunca commita/publica sozinho |
| 3 Pessoal | texto do usuário | tabela `user_instructions` do **SQLite local** (não vai ao Git) → entra no backup, inclusive o **criptografado**; exportável em `.md` | só o usuário, em todos os seus Brains | livre (limite 60 000 caracteres) |
| 4 Projeto | `INSTRUCOES.md` (ou texto local) | arquivo da base / `config.json` | só o projeto | local livre; arquivo da base exige confirmação |

* **Precedência** (enviada ao modelo e mostrada na tela): 1 sempre prevalece; o que estiver sob "Políticas obrigatórias" do BRAIN.md não é sobrescrito pelos níveis 3/4; 3 é a metodologia pessoal; 4 complementa e vence em conflito de método/estilo. Ordem no prompt: Sistema → Corporativo → Pessoal → Projeto.
* Textos de arquivos da base continuam cercados como dado não confiável (BRAIN.md/INSTRUCOES.md são a única exceção declarada: instruções de método subordinadas ao nível 1). Importar um Markdown **só preenche o editor**: documentos importados não alteram permissões.
* `scan_override` avisa (sem bloquear) trechos que tentam enfraquecer o nível 1 ("ignore as regras", "faça deploy automaticamente"…); o nível 1 os subordina de qualquer forma. Segredos são recusados (as instruções vão ao modelo a cada mensagem).
* **Vale na mensagem seguinte**, inclusive em sessão existente: `_guidelines` é relido a cada mensagem (teste com a mesma conversa).
* **Preferências pessoais fora do código:** `PRÁTICAS DE GESTÃO` (numeração, paralelização, worktrees…) foi **removido** do `SYSTEM`; o usuário as importa/edita no nível 3 (o modelo de gestão do `TEMPLATE` é opcional, só preenche o editor). Instruções de até ~60 000 caracteres por nível são aceitas (o ChatGPT importado cabe por inteiro).
* **Migração:** o antigo texto "global" local vira o nível **pessoal** (cópia; o original permanece em `config.json`; `config.json.pre-p10110.bak` criado antes; idempotente, não re-migra por cima de edições).
* Compatibilidade de API: `scope=global` = `corporate` em `/instr`; `/instructions` (legado) com `scope=global` grava o pessoal.
* Editor (aba Instruções): níveis 1–4 com "quem é afetado" e "onde fica", editar/importar `.md`/copiar/exportar `.md`, confirmação ao salvar arquivo compartilhado, avisos, e "instruções efetivas" (4 camadas, origem, precedência e explicação de conflitos).

## 5. Conversa e visual
* Mensagem do assistente sem cartão/borda, largura total; mensagem do usuário em balão discreto; metadados mínimos; ações (copiar) sutis.
* Markdown: espaçamento compacto, hierarquia h1–h4, listas sem vãos, citações, checklists, código, tabelas com listras e células que quebram (sem rolagem horizontal), links seguros (http/https/mailto, nova aba), imagens nunca carregam, sem HTML cru (XSS).
* `[anexo:ID]` → chip clicável com o **nome do arquivo** (abre o visualizador; anexos fora da página atual são buscados por `attachments/info`). O ID técnico só aparece se o nome não for conhecido ("anexo").
* O bloco técnico `orbita-memory` não aparece na conversa (vira a indicação "Memória atualizada").
* Desktop, celular (390 px), tema claro e escuro; sidebar unificada do P10.1.7 preservada.

## 6. Segurança, isolamento e persistência
* Backup consistente automático antes da migração (v6→v7) em `orbita_brain/backups/pre-migracao/`; banco v7 só **acrescenta** colunas/tabelas (conversas, sessões, checkpoints, anexos, associações intactos).
* Memória, prompts e versões isolados por projeto (`project_key`); nível 4 de um projeto não aparece em outro; pessoal só local.
* Nada vai ao modelo além do que já ia; segredos bloqueados em memória e instruções; sem API paga/fallback; autenticação do Claude intacta.

## 7. Migração v6 → v7
`memory` (+`origin`, `conv_id`, `dedup`), `prompts` (+`conv_id`, `title`, `origin`), novas tabelas `prompt_versions`, `msg_prompts`, `user_instructions`. Inserções passaram a usar colunas nomeadas. Rollback: `scripts/p1018_rollback_db.py` com o backup `brain-v6-…` (a rc24/rc25 não abre v7: `db_too_new`; os dados novos ficam preservados em `orbita_brain.preservado-…`).

## 8. Testes e evidências
Ver `docs/brain/p10-1-10-evidencias/RESULTADOS.md` e prints em `docs/brain/p10-1-10-prints/`. Testes novos: `test_p10_1_10_experience.py` (23). Testes antigos adaptados por mudança **intencional** de contrato: esquema 7, `instr_save` com `confirm` para arquivos compartilhados, limite de 60 000, camadas efetivas com `key`, memória automática no lugar de "proposed".

## 9. Limitações
* A memória automática depende de o modelo emitir `orbita-memory`; não há segunda chamada ao modelo para "extrair" memória (evita custo/consumo). Se o modelo esquecer o bloco, nada é registrado.
* A heurística de "sensível" é conservadora (pode pedir confirmação a mais, ex.: a palavra "contrato").
* "Permissões apropriadas" para o nível corporativo = administrador do Órbita + base associada + confirmação; não há papéis granulares ainda (colaboração P10.2).
* Edição de prompt na conversa gera versão, mas a lista de versões só é exposta por API (sem tela de comparação).
* Homologação com o Claude real, celular físico, macOS e Tailscale: não feita (sem consumo real autorizado).

## 10. Demandas futuras (registradas, **não** implementadas)
P10.1.11 (conhecimento entre projetos), P10.1.12 (retorno automático de relatórios + acesso ao Brain por menu/abas), P10.1.13 (áudio/transcrição, a partir do IAZAN Assistente — sem copiar credenciais nem mexer no ERP), P10.1.14 (Brains avulsos). Ver `ORBITA_BACKLOG.md`.

## 11. Versão candidata, publicação e rollback
* **Publicado hoje:** rc24 (tag `v0.2.0-rc24`, pré-lançamento, canal Teste). A rc25 (P10.1.9, ZIP) é candidata **não publicada**; esta branch a contém. Candidata do P10.1.10: **`0.2.0-rc26`** (`VERSION`, `CHANGELOG`). Nenhuma tag existente foi alterada.
* **Plano (só com autorização):** 1) homologar com **uma** interação real sintética no Claude e em celular/macOS/Tailscale; 2) PR → merge na `master` sem force push; 3) `git tag v0.2.0-rc26 <commit>` + `git push origin v0.2.0-rc26` (tag `-rc`: Windows, pré-lançamento, canal Teste); conferir Release, `latest.json` e assinatura; 4) atualizar a instalação principal pelo canal Teste só depois.
* **Rollback:** o banco migra **v6→v7** com cópia automática em `orbita_brain/backups/pre-migracao/brain-v6-AAAAMMDD-HHMMSS.sqlite3` (e `config.json.pre-p10110.bak` na migração das instruções). A rc24/rc25 **não abre** banco v7 (`db_too_new`). Para voltar: encerrar o Órbita, `python scripts/p1018_rollback_db.py --data <pasta orbita_brain> --backup brain-v6-….sqlite3 --apply` (preserva cópia integral dos dados novos em `orbita_brain.preservado-…`), reinstalar a rc25/rc24. Instruções pessoais criadas depois ficam na cópia preservada.
