# P10.1.7 — Interface unificada, instruções personalizadas e execução integrada de prompts

Branch `p10.1.7-brain-unified-ui` (criada a partir de `p10.1.6-brain-attachments`, que contém os anexos). Versão preparada: `0.2.0-rc24` (a rc24 continua inédita; o P10.1.6 e o P10.1.7 saem juntos). **Nada foi mesclado na master, nem tag, release ou deploy.**

## 1. Nova navegação

* O Brain **não tem mais segunda barra lateral**. A barra principal (Chat · Abas · Nova · Terminal) ganhou a seção **BRAINS** logo abaixo da navegação, antes de Grupos/Abas por projeto/Fechadas recentemente.
* Cada linha: `<Nome amigável> Brain`, indicador discreto de atividade (ponto verde pulsante enquanto o Brain responde), marca de pasta indisponível (⌀) e de "sem base" (círculo vazio). O selecionado fica destacado (`aria-current`).
* A seção recolhe/expande; a preferência fica em `localStorage` (`obrain_ui_v1.sbOpen`) e sobrevive a recarregar. Com mais de 3 projetos aparece uma busca pelo nome do projeto (o texto da busca de abas também filtra os Brains). Sem coluna duplicada: o antigo botão "X Brain" dentro dos grupos por projeto foi removido.
* No modo recolhido (trilho de ícones) há um ícone de Brains. No celular, a lista está no menu lateral; o cabeçalho do Brain tem o botão ☰ (menu no celular; recolher/expandir a barra no desktop).
* A área principal do Brain usa a largura toda: cabeçalho (nome, base/Git, **Instruções**, configurar), abas de seção (Conversa, Conhecimento, Prompts, Decisões, Pendências, Memória, Instruções, Sessão) que **quebram linha no desktop e viram um seletor no celular** (sem rolagem horizontal).
* O cadastro de Brains é consultado por um único armazenamento compartilhado (`obrainStore.js`): uma requisição por vez, com atualização por eventos SSE e ao voltar à janela — sem polling duplicado.

## 2. Cadastro persistente de projetos

* `config.json["projects"]` (chave = caminho normalizado, **estável e independente do nome visual**): caminho, nome, apelidos de caminho (`aliases`), `first_seen/last_seen`. Alimentado por: abas abertas, histórico de sessões (`session_meta`, só pastas permitidas neste computador) e Brains já existentes. Nunca mescla históricos de projetos diferentes automaticamente.
* **Brain sem aba**: o Brain de um projeto sem aba aparece e funciona (conversa, anexos, conhecimento, prompts…). Abrir o Brain **não cria aba**.
* **Projeto indisponível neste computador**: o Brain abre normalmente; um aviso pede o caminho do repositório só para executar prompts (`POST /api/obrain/projects/locate`: pasta existente, permitida, e que não pertença a outro projeto; a chave não muda — o novo caminho vira apelido, então abrir uma aba lá não duplica o Brain).
* **Renomear** o projeto atualiza o nome exibido; o Brain, o histórico e as associações permanecem.

## 3. Instruções personalizadas (3 níveis)

| Nível | Conteúdo | Onde fica | Editável |
|---|---|---|---|
| 1 | Regras do sistema (isolamento, sem ferramentas, anexos como dado, execução só por clique, credenciais, operações externas) | `cw/obrain/context.py` (`SYSTEM`) | Não |
| 2 | Metodologia global do usuário | `BRAIN.md` da base associada (ou texto **local** se não há base) | Sim |
| 3 | Regras do projeto | `projects/<id>/INSTRUCOES.md` da base (ou texto **local**) | Sim |

* **Precedência**: nível 1 sempre vence; nível 3 complementa o 2 e, em conflito de método/estilo, vale para o projeto. O prompt de sistema inclui essa regra explicitamente. Os níveis 2/3 vindos da base vão **cercados como dado subordinado** às regras do nível 1 (fechamento forjado é neutralizado); nenhum texto editável concede ferramentas, execução, acesso a outro projeto, publicação ou deploy.
* **Relidas a cada mensagem** (`_guidelines`): alterações no editor ou **externas (Obsidian/Git)** valem na próxima mensagem, inclusive em sessão retomada — sem conversa nova (provado: E2E com o CLI falso ecoando os marcadores).
* **Editor** (Configurações → Órbita Brain → Instruções, e aba "Instruções" no cabeçalho de cada Brain): editar, Markdown renderizado, importar `.md`, copiar, salvar, cancelar alterações, origem e data da última modificação, contador (limite 12.000 caracteres por nível), **detecção de edição externa** (hash esperado; conflito → 409 e aviso, nunca sobrescreve em silêncio), modelo opcional de gestão de projetos (só preenche o campo se vazio), **migração explícita** do texto local para a base (nunca sobrescreve conteúdo existente), recusa de segredos (`scan_secrets`).
* **Instruções efetivas**: lista as camadas combinadas, origem, caminho e data; o nível 1 aparece só como lista resumida de regras (o prompt interno não é exposto).
* **Sem base associada**: o texto fica local e persistente; ao associar uma base, o editor oferece migrar.

## 4. Cartão de prompt

* `PromptCard` (aba Prompts) e `PromptDraftBlock` (blocos ```` ```orbita-prompt ```` nas mensagens do Brain): identificador, título, estado, texto com `white-space: pre-wrap` (quebra visual, sem rolagem horizontal; espaços, indentação, linhas em branco e blocos de código reais preservados byte a byte), copiar, expandir/recolher, editar e **Executar no Claude Code**. Blocos de código comuns continuam no `CodeBlock` de sempre; só o formato `orbita-prompt` vira cartão e **nenhum bloco autoriza execução sozinho**.
* Durante o streaming o botão fica desabilitado ("Aguarde o fim da resposta…"): um prompt incompleto não pode ser salvo/executado (bug real encontrado no E2E).
* Salvar é idempotente por texto (clique duplo / outra montagem reaproveita o mesmo código).

## 5. Execução integrada

1. O usuário revisa o prompt → **Executar no Claude Code** → diálogo mostra projeto, diretório, identificador, nome da aba (= identificador), modelo (padrão do Órbita), ambiente e **texto editável** (a edição vale só para a execução; o prompt salvo não muda).
2. `POST /api/obrain/prompts/exec` (servidor): valida projeto/diretório (nunca usa o de outro projeto; Brain global não executa; diretório ausente → pede localização) e grava `prompt_runs`.
3. O cliente abre a aba pelo **mesmo `/api/open`** das abas normais (`request_id` = id da execução → idempotente; `label` = identificador do prompt, ex. **P98**), registra a aba (`exec/opened`: o servidor confere que a aba é do **mesmo projeto**, senão recusa e nada é enviado) e envia o texto **integral** pelo **mesmo `/api/send`** (`msg_id` = id da execução → sem duplicar; tenta de novo enquanto a aba nasce). Depois `exec/sent`.
4. Preserva autenticação, modelo, filas, permissões, cancelamento, idempotência, streaming, histórico, monitoramento, recuperação e UpdateGate: a execução é uma aba normal. O Brain continua sem ferramentas.
5. **Duplicidade**: segunda tentativa devolve a execução viva (`existing`); a UI oferece **Abrir a aba existente** ou **Iniciar nova tentativa** (confirmação). Cancelar/falhar libera nova tentativa.
6. O app leva o usuário à aba aberta; o diálogo se fecha sozinho ao sair da tela do Brain.

**Rastreabilidade** (`prompt_runs`, migração v5): código, revisão e hash do prompt, tentativa, mensagem de origem, conversa, **texto efetivamente enviado** (+hash), diretório, chave da aba, id da sessão do Claude Code, `msg_id`, estado (`prepared/opened/sent/failed/cancelled`), datas e `report_sent_at`. A aba Prompts lista as execuções com "Abrir aba".

## 6. Retorno do relatório

Ações da execução enviada: **Enviar relatório ao Brain** → texto pré-preenchido com a última resposta da aba, editável, com copiar. O servidor monta a mensagem (cabeçalho com o identificador e a referência da execução, relatório **cercado** em bloco de código maior que qualquer cerca interna) e a envia pelo caminho normal do Brain (idempotente por hash). A regra 8 do sistema manda tratar como dado, **não aprovar** e **não gerar/executar o próximo prompt**. Orquestração autônoma: P10.3, fora do escopo.

## 7. Anexos (P10.1.6) preservados; compartilhamento autorizado

Upload, arrastar/colar, câmera, prévia, recuperação, persistência, backup e isolamento seguem iguais (o E2E de 26 verificações do P10.1.6 passa na nova interface). **Correção do limite registrado**: antes o original compartilhado ia para `<projeto>/attachments/`, que o `.gitignore` do modelo ignora. Agora vai para `<projeto>/documentos-compartilhados/` (versionável **somente** se o usuário commitar); `attachments/` continua ignorada (privados). A resposta usa `git check-ignore` na base real para dizer se o arquivo será ou não versionado. Mantidos: dupla confirmação, varredura de segredos, nada é publicado sozinho. Testado em repositórios descartáveis (arquivo compartilhado não ignorado; privado ignorado; nada commitado).

## 8. Segurança

Todas as rotas novas: autenticação + administrador + mesma origem nas mutações (testado: anônimo 401/403, origem forjada 403, projeto fora das pastas 403). Execução: projeto e diretório autorizados e conferidos no servidor, aba do mesmo projeto, texto lido do registro do servidor (não de campos livres do cliente), clique explícito. Instruções: nível 1 imutável, cercadas, sem segredos. Prompt injection em relatórios/documentos: dado cercado + regras 2, 7 e 8. Sem API paga, sem troca automática de motor, sem ferramentas no Brain.

## 9. Testes e resultados

Suíte completa **1708 passed / 3 skipped / 0 failed** (baseline P10.1.6: 1686/3/0); E2E 27/27 (P10.1.7) e 26/26 (anexos P10.1.6 na nova interface); soak de 60 min + 15 min confirmatório no código final; benchmark antes×depois; CI nas 4 plataformas. Achados do soak e ressalvas: `p10-1-7-evidencias/RESULTADOS.md`.

## 10. Limitações

* Execução usa o modelo padrão do Órbita (sem escolha por execução no diálogo ainda).
* Ambiente de execução: abas normais; escolha de branch/worktree não é automática (o Brain só escreve isso no prompt; nada é criado sem autorização).
* O relatório é a última resposta da aba (editável); não há captura estruturada do resultado nem encerramento automático do ciclo (P10.3).
* A busca de Brains aparece com mais de 3 projetos; o título do Brain usa o nome da última leitura do cadastro (renomear projetos já fechados e indisponíveis só reflete ao reabri-los).
* Homologação real somente no Windows; macOS/Linux só por CI; celular físico/Tailscale real não testados (emulação 390 px).
* Não houve nova interação real com o Claude (aba e motor simulados nos testes).

## 11. Rollback

* Código: reverter o merge (ou não mesclar) — a rc23 segue intacta. A migração v5 só **adiciona** a tabela `prompt_runs` e é precedida por cópia em `backups/pre-migracao/brain-v4-*.sqlite3`; restaurar essa cópia devolve o banco ao estado anterior (a versão anterior do Órbita recusa banco mais novo — `db_too_new`; por isso a cópia).
* Instruções na base são arquivos Markdown comuns (`BRAIN.md`, `INSTRUCOES.md`): o Git/Obsidian os versiona. O texto local antigo continua em `config.json`.
