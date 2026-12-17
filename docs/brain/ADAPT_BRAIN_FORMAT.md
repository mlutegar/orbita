# Formato de base de conhecimento `orbita-brain-kb` (Adapt Brain) — esquema 1

Uma **base de conhecimento** é uma pasta comum (idealmente um repositório Git **privado**) que pertence ao usuário ou à empresa.
Ela é independente do código do Órbita: Claude Code, VS Code e outras ferramentas podem ler os mesmos Markdown.
"Adapt Brain" é só o nome da base do autor; o Órbita não depende desse nome — qualquer usuário configura a sua.

Modelo pronto para copiar: [`adapt-brain-template/`](adapt-brain-template/) (gerado por `cw.obrain.kb.init_kb`).

## Estrutura

```
README.md              descrição humana
BRAIN.md               regras de uso da base
registry.json          índice e layout (fonte de verdade do formato)
.gitignore             segredos, bancos, logs e anexos nunca versionados
global/                conhecimento compartilhável (CONTEXT, INFRASTRUCTURE, INTEGRATIONS,
                       DEVELOPMENT_RULES, SECURITY, COMMUNICATION)
projects/<id>/         um por projeto; <id> é estável
  CONTEXT.md ARCHITECTURE.md MEMORY.md PROMPTS.md STATUS.md DECISIONS.md BACKLOG.md
  prompts/  P0.md P1.md P1.1.md …   (publicados pelo Órbita)
  reports/  imports/                (relatórios e documentos importados)
  checkpoints/                      (checkpoints VALIDADOS e publicados — P10.1.1)
global/integrations/               documentos por integração (Telegram, Tailscale, …)
playbooks/             procedimentos reutilizáveis
```

## Evolução P10.1.1 (compatível com o esquema 1)

- **Novos itens**: `MEMORY.md` (memória consolidada), `checkpoints/`, `global/integrations/`. O esquema continua **1**: bases do P10.1
  seguem válidas; o Órbita **soma** esses itens aos listados no registro (`kb._union`) e os cria só quando você confirma
  "Completar estrutura" (nunca sobrescreve; o `registry.json` não é reescrito).
- **Frontmatter YAML opcional** (`id`, `type`, `project`, `status`, `tags`) nos arquivos gerados; parser tolerante (`kb.parse_frontmatter`).
- **Links**: wikilinks `[[Nota]]` e links Markdown relativos são extraídos (`kb.extract_links`) — só para navegação.
- **Obsidian**: pastas ocultas (`.obsidian/`, `.trash/`) são ignoradas na listagem/recuperação e nunca modificadas.
- Checkpoint publicado: `projects/<id>/checkpoints/AAAA-MM-DD-<id>.md` com frontmatter `type: checkpoint`, `status: validated`.

## `registry.json`

```json
{
  "schema": "orbita-brain-kb",
  "schema_version": 1,
  "name": "Adapt Brain",
  "scope": "personal | corporate | project",
  "layout": { "global_dir": "global", "projects_dir": "projects", "playbooks_dir": "playbooks" },
  "global_files": ["CONTEXT.md", "..."],
  "project_files": ["CONTEXT.md", "..."],
  "projects": [ { "id": "charlote", "name": "Charlote", "path": "projects/charlote" } ]
}
```

Personalização sem mexer no código do Órbita: altere `layout` (nomes das pastas) e as listas `global_files`/`project_files`
(o que é criado em novos projetos). Campos desconhecidos são **preservados** na migração.

### Regras de validação (`kb.validate_registry`)

- `schema == "orbita-brain-kb"` e `schema_version == 1`; `scope` ∈ {personal, corporate, project}.
- `layout.*`: nomes `[a-z0-9][a-z0-9-]{0,39}`.
- `global_files`/`project_files`: nomes `[A-Za-z0-9_.-]{1,60}` terminando em `.md`, `.json` ou `.txt`.
- `projects[].id`: `^[a-z0-9][a-z0-9-]{0,39}$`, únicos. O id é o **identificador estável** (não renomeie: o Órbita guarda a
  associação projeto ↔ id).

### Migração

`kb.migrate_registry` leva versões anteriores ao esquema atual sem perder dados. v0 (sem `schema_version`, `projects` como lista de
nomes) → v1 gera ids por *slug*, `layout` e as listas padrão. Versão **maior** que a conhecida é recusada (“atualize o Órbita”).
A inicialização (`init_kb`) é **idempotente e nunca sobrescreve** arquivos existentes: só cria o que falta.

## Arquivos de prompt publicados

`projects/<id>/prompts/<código>.md`, primeira linha: `<!-- orbita-prompt code=P1.2 sha256=<hash do corpo> -->`.
O hash permite detectar **conflito de numeração** entre janelas/colaboradores: arquivo com o mesmo código e hash diferente = conflito
(o Órbita nunca sobrescreve; códigos já usados na base são pulados na numeração automática).

## Segurança do formato

- Conteúdo é **dado não confiável**: nunca concede permissão de execução, acesso a outro projeto ou autorização de deploy.
- Caminhos: sem absolutos, sem `..`, sem `.git`, sem links simbólicos/junções, sem fluxos alternativos NTFS; só `.md/.json/.txt`, até 256 KB.
- Escrita pela interface recusa textos que pareçam conter segredos (tokens, chaves privadas, `senha = …`).
- Permissão de leitura do GitHub vale para o **repositório inteiro**: para isolar clientes use **repositórios diferentes**
  (um por escopo), nunca apenas filtros de interface.
