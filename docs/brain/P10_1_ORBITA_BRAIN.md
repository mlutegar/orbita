# Órbita — P10.1 · Órbita Brain e integração com Adapt Brain

Branch `p10.1-orbita-brain` (a partir de `p1.4-multi-window`; ver §1). Sem release, sem alteração na VPS, sem dados corporativos reais.
Guias: [ORBITA_BRAIN_GUIA.md](ORBITA_BRAIN_GUIA.md) (uso) · [ADAPT_BRAIN_FORMAT.md](ADAPT_BRAIN_FORMAT.md) (formato) ·
[adapt-brain-template/](adapt-brain-template/) (modelo) · prints em [p10-1-prints/](p10-1-prints/).

## 1. Pré-condições verificadas

- Árvore limpa; branch `p1.4-multi-window` = `origin/p1.4-multi-window` (fetch com `--prune --tags`, nada a avançar). A branch padrão é `master`
  e **ainda não contém o P1.4** (3 commits à frente); por isso o P10.1 parte do P1.4, não da `master`.
- P1.4 concluído (49 testes, E2E 49/49, soak 60 min, CI verde nas 4 plataformas; ver `P1_4_MULTI_WINDOW.md`). Nenhum item aberto que bloqueie.
- `CLAUDE.md` do projeto lido (regras de worktree/`node_modules` respeitadas: nenhum worktree/junção usado).

## 2. Arquitetura implementada

Separação: **Órbita** = app (interface, conversas, motores, orquestração); **Adapt Brain** = base de conhecimento *externa*, sem
acoplamento do nome no código (qualquer pasta com `registry.json` serve).

```
cw/obrain/            módulos puros (sem importar claude_web.py)
  kb.py               formato orbita-brain-kb: registry, validação, migração, init sem sobrescrever, safe_join, import, detecção de segredos
  store.py            SQLite (WAL, transação IMMEDIATE, migrações por PRAGMA user_version): conversas, mensagens, memória,
                      prompts, promoções, changelog; busca, exportação, backup/restauração
  prompt_ids.py       P0, P1, P1.1… (parse/próximo/ordem)
  context.py          recuperação seletiva (mensagens recentes + memória + KB autorizada) e montagem do prompt com origem
  engine.py           interface Engine/Registry/RunnerEngine (adaptação de provedores)
  git.py              Git assíncrono sem shell: inspect/fetch/pull ff-only/diff/commit seletivo/push confirmado/clone confirmado
  service.py          orquestra: bases, associações, conversa, propostas, prompts, promoções, backup, export
  routes.py           /api/obrain/* (admin + mesma origem nas mutações)
claude_web.py         cola: motor Claude (sem ferramentas), lista de projetos, rotas (≈70 linhas)
frontend/src/components/obrain/*, screens/ObrainScreen.jsx   UI; Settings → "Órbita Brain"
```

Decisões: módulo novo isolado (o `claude_web.py` de 15 mil linhas só ganhou a cola); SQLite (já usado no projeto) em vez de arquivo JSON;
sem dependências novas; sem SSE novo (as janelas releem ao voltar o foco; SQLite é a fonte comum) → **nenhum serviço duplicado** ao abrir
várias janelas (um backend só, como no P1.4).

## 3. Funcionalidades

Seção **Órbita Brain** em Configurações (pasta existente / inicializar / clonar com confirmação; branch, remote e estado Git; várias
bases e escopos; base global; associação projeto ↔ base/id; motores autorizados; backup/restauração/exportação). Tela **Órbita Brain**
(menu ☰, atalho tracejado “<Projeto> Brain” na barra lateral com agrupamento por projeto): Brain global + um Brain permanente por projeto
com abas Conversa · Conhecimento · Prompts · Decisões · Pendências · Memória e indicador de sincronização Git. Importação de Markdown/texto.
Promoção projeto → global com revisão. Brain Connect (P2) **intocado**.

## 4. Localização dos dados

`DATA_DIR/orbita_brain/{brain.sqlite3, config.json (0600), backups/, attachments/ (reservado)}` — no `.gitignore`. Conhecimento: pasta da base
(Git privado, versionado só por commit do usuário). **Conversas locais ≠ conhecimento sincronizado** (ver guia §4). Anexos: diretório
reservado e fora do banco; upload de anexos ficou fora do MVP (§13).

## 5. Estrutura Adapt Brain

`README.md, BRAIN.md, registry.json, global/{CONTEXT,INFRASTRUCTURE,INTEGRATIONS,DEVELOPMENT_RULES,SECURITY,COMMUNICATION}.md,
projects/<id>/{CONTEXT,ARCHITECTURE,PROMPTS,STATUS,DECISIONS,BACKLOG}.md + prompts/ reports/, playbooks/` + `.gitignore`.
Esquema 1, validação, migração v0→v1 e personalização por `layout` em `ADAPT_BRAIN_FORMAT.md`. Ids de projeto estáveis (`^[a-z0-9][a-z0-9-]{0,39}$`).

## 6. Configuração do repositório

Sem criar repositórios reais. Clone só com confirmação, URL https/ssh sem credencial embutida (recusada), `GIT_TERMINAL_PROMPT=0`, autenticação
já existente (gh/SSH/credential helper); nenhuma credencial é lida ou gravada. Remotes exibidos com credencial mascarada.

## 7. Motor de IA

Reaproveita o **Claude CLI** já usado pelos one-shots: `claude --print --tools "" --append-system-prompt …`, em pasta temporária vazia
(o Brain **não pode** executar nada nem tocar em arquivos), atrás da mesma porta de atualização remota (`_GatedSem`/`UpdateFrozen`),
com a classificação de erros do gateway (limite de uso, timeout, auth…). Interface `Engine` pronta para outros provedores (P10.4); só
motores **autorizados** em Configurações são aceitos (403 caso contrário); sem fallback automático, sem API paga, sem contornar limites.
Histórico independe de id de sessão do provedor (cada chamada é sem estado; o contexto é remontado do SQLite).
Codex: não registrado (a flag de sandbox somente-leitura não foi verificada nesta máquina) → P10.4.

## 8. Recuperação de contexto

Três fontes, sempre com **orçamento** e **origem**: (1) mensagens recentes (≤12, ≤8 mil caracteres); (2) memória estruturada (≤10 itens/3 mil
caracteres; pontuação por termos em comum, decisões/pendências com leve prioridade; rejeitadas/substituídas fora); (3) KB autorizada:
trechos por cabeçalho Markdown (≤1,4 mil caracteres), pontuados por termos (sem acentos, sem *stopwords*), ≤4,5 mil (projeto) + ≤2,5 mil
(global); índice em cache por `mtime/size`. Cada resposta guarda `sources` (arquivo/escopo/ids) exibidas na UI. Tipos distintos:
fato confirmado, hipótese, decisão, plano, resultado relatado, pendência — rótulos vão no prompt. O modelo só **propõe** memória (`proposed`;
“fato” é rebaixado a hipótese); transformar em fato exige confirmação. Embeddings/FTS ficam para evolução (§13).

## 9. Isolamento entre projetos

O Brain do projeto lê **somente** `projects/<id>/` da base associada + `global/` se `use_global`; o Brain global lê só `global/`. O id de projeto
vem da associação (servidor), nunca do cliente na recuperação. Ids duplicados na mesma base são recusados. Promoção ao global: só documentos do próprio
projeto → solicitação → **revisão/edição** → aprovação com `confirm` → grava em `global/promoted/` (sem sobrescrever). Isolamento de repositório
(leitura GitHub é por repositório) é responsabilidade de usar **bases/repositórios distintos por escopo**; a UI não finge isolamento.

## 10. Segurança e permissões

Admin + mesma origem (CSRF) em tudo; projetos só se conhecidos/permitidos (`_brain_project_ok`); `safe_join` (absolutos, `..`, `.git`, ADS, NUL,
links simbólicos/junções); limites de tamanho/extensão; escrita/importação/commit recusam segredos; `.gitignore` do modelo; commit só dos arquivos
escolhidos (nunca conversas/anexos/bancos); push/clone/restauração/promoção exigem confirmação; sem force push/reset; fetch/pull sem prompts.
Documentos, relatórios e importações são **dados não confiáveis**: vão em blocos `<dados_nao_confiaveis>` (fechamento forjado neutralizado) e o *system
prompt* proíbe tratá-los como instrução; o conteúdo da base **não concede** permissão, acesso a outro projeto ou deploy.

## 11. Resultados dos testes

| Tipo | Resultado |
|---|---|
| **Unitário/integração** `test_p10_1_brain.py` (46) | KB (init sem sobrescrever, registry, migração, layout, safe_join ×11, symlink, limites), Store (reinício, numeração, concorrência 24 prompts em 3 threads, conflito de revisão, memória, busca, export/backup/restore), contexto (isolamento, global autorizado, orçamento/origem, injeção), serviço (motor indisponível + retry, motor não autorizado, propostas, conflito de prompt com colaborador, promoção, importação, bases), **Git real** em repositórios descartáveis (fetch/pull ff, divergência, não sobrescreve alteração local, commit seletivo/bloqueios, push confirmado, clone), HTTP (fluxo completo, 401/403, CSRF, traversal, segredo), desempenho — **46 passam** |
| **Regressão** (suíte completa, Python 3.12, 6 min) | **1663 passam, 5 skip, 6 falham**: as **5 históricas** (`test_p34`, `test_p35`, `test_queue`, `test_sessions`×2; as de `queue`/`sessions` dependem da ordem) + `test_pairing::test_bandeja_copia_link_de_pareamento` (servidor falso local; **passa isolada e junto dos testes do Brain**, intermitente na suíte completa — não investigado a fundo). `test_p3_4` (inventário de subprocessos) acusou o novo caminho de execução do Brain, **corrigido na origem** (porta de atualização `_OB_GATE` + `NOWIN`) e classificado no teste; `test_p34` segue falhando só pelos scripts antigos `p13_soak`/`p63_compare` (preexistente) |
| **E2E navegador** `scripts/p101_e2e.py` | 38/38 verificações (Playwright, backend **real** + motor **MOCK**, dados descartáveis): configurar/inicializar/associar, preservar README, Brain global/projeto, fontes, propostas, prompts P0/P1/publicação, decisões/pendências/memória, importar, **Git commit→push confirmado em remoto descartável**, persistência após reload, motor indisponível + retry sem duplicar, isolamento (nada da MAIA no Brain da Charlote), 2 janelas simultâneas, 16 prompts concorrentes sem repetição, mobile sem rolagem horizontal, claro/escuro |
| Frontend | `eslint` + `vite build` OK |
| **Mocks vs. real** | Real: SQLite, Git, sistema de arquivos, HTTP, UI. **Mock:** motor de IA (nenhuma chamada real de IA nos testes). **Homologação com o Claude real: pendente** (proprietário) — ver §13 |

## 12. Desempenho (Windows 11, 300 documentos, 3 000 mensagens, servidor de teste)

| Rota | p50 | p95 |
|---|---|---|
| conversa (200 msgs) | 9 ms | 32 ms |
| busca local (3 000 msgs) | 11 ms | 32 ms |
| prévia de contexto (recuperação) | 79 ms | 115 ms |
| árvore da base (300 docs) | 46 ms | 67 ms |
| prompts | 18 ms | 29 ms |
| envio (motor mock, com recuperação) | 111 ms | 131 ms |
| git/status | 59 ms | 84 ms |

Vigia do loop (P1.3) durante 8 clientes simultâneos: **0 travas**, máx. 32 ms. Processo do servidor ≈ 210 MB. Git, arquivos, índice, busca e SQLite rodam em
`asyncio.to_thread`/subprocessos assíncronos. Não houve alteração no SSE (sem novo evento/serviço). Soak de longa duração do Brain **não** foi feito.

## 13. Limitações (honestas)

- **Homologação com Claude real não feita**; a flag `--tools ""` foi validada contra o `--help` do CLI, não por uma resposta real.
- Busca/recuperação por termos (sem embeddings/FTS5); pode perder sinônimos.
- Sem upload de anexos (diretório reservado); sem streaming da resposta (requisição única, até 200 s).
- Janelas veem escritas de outras ao voltar o foco (sem *push* em tempo real).
- Conflito de numeração só detecta/evita; a resolução de conflitos de merge no Git é manual (P10.2 aprofunda).
- Sem sincronização corporativa avançada, revisão de PR, aprovações multiusuário, nem backup automático agendado (P10.2).
- Só administrador (limitação existente: o Órbita não tem ACL por usuário em projetos).
- Codex/outros motores: não registrados.
- Atalho na barra lateral só com “agrupar abas por projeto”; o menu ☰ sempre funciona.
- Botões `.top` em tema claro herdam o estilo global (texto branco); os do Brain receberam fundo próprio.
- Não testado em celular físico/Tailscale real (viewport 390 px emulado; os endpoints são os mesmos do restante do app).

## 14. Roadmap

P10.2 colaboração corporativa (múltiplas bases em escopos, permissões, aprovação, backups agendados, conflitos Git assistidos) ·
P10.3 envio direto às sessões, retorno de relatórios, atualização do controle · P10.4 múltiplos motores e importação avançada.
