# P10.1.43 — Filtro de segredos e de caminho nas rotas antigas de arquivos

Branch `fix/p10.1.43-filtro-rotas-antigas`, a partir de `feat/p10.1.42-modo-arquivos` (603baab). Sem merge, tag ou release.

## 1. Regras (um módulo só: `cw/filebrowser.py`, o do P10.1.42)

- **Nomes:** `blocked_name` (a mesma do modo Arquivos).
- **Pastas internas:** `Guard` (dados e instalação do Órbita).
- **Sintaxe (`unsafe_path`)**, antes de tocar no disco: NUL, UNC, dispositivos, `..` e, no Windows, `:` (ADS), ponto ou espaço no fim e nomes reservados.
- **`hidden(caminho, raízes, guard)`:** confere o caminho pedido **e** o real (link, junção, nome curto 8.3), da raiz mais específica para baixo. A própria raiz não pode estar numa pasta de credenciais. Exceção: `~/.claude/plans` e `~/.claude/projects`, que o app já servia.
- Fora de qualquer raiz, o caminho inteiro é conferido.
- **Resposta:** leitura, download e preview de item recusado dão 404 `arquivo nao encontrado`, igual a um arquivo inexistente. Listagens omitem o nome.
- Caminho absoluto fora das pastas permitidas continua 403 em `file_content`, `download` e `download_path` (a tela oferece adicionar a pasta). Se o caminho pedido está dentro e o destino sai (junção), 404.
- **Links para dentro da raiz** continuam funcionando nas rotas antigas (diferente do modo Arquivos, que não segue nenhum), porque o destino é conferido.
- Nomes curtos 8.3 não são recusados pela forma: são resolvidos para o nome real e então filtrados.

## 2. Inventário

"Login" = sessão ou token; "admin" = só administrador. "Antes" é o estado em 603baab.

| Rota | Faz | Acesso (inalterado) | Caminho: antes → depois | Segredos: antes → depois |
|---|---|---|---|---|
| `/api/pf/tree`, `search` | lista | login | raiz do projeto, `..` recusado (403) → 404, UNC/ADS | não → omitidos |
| `/api/pf/info`, `text`, `raw` | lê/baixa | login | idem | não → 404 |
| `/api/pf/locate` | resolve caminho | login | pastas permitidas → + sintaxe | não → 404 |
| `/api/pf/desktop` | abre no PC | login, só local | raiz do projeto → + pastas internas | não → 404 |
| `/api/file_content` | preview | login | projeto, `~/.claude` (planos/projetos) ou raízes → + sintaxe, junção 404 | não → 404 |
| `/api/download` | baixa | login | idem | não → 404 |
| `/api/download_path` | baixa | login | raízes → + sintaxe, junção 404 | não → 404 |
| `/api/download_path_zip` | baixa zip | login | raízes → + sintaxe | não → ignorado |
| `/api/file_exists` | existe? | login | **nenhum** → só pastas permitidas | não → `false` |
| `/api/open_vscode` | abre no PC | login | frouxo sem aba (ver §3) → + sintaxe | não → 404 |
| `/api/upload_view` | preview de upload | login | só o nome do arquivo | não → 404 |
| `/api/attachment_view`, `reveal` | preview/mostrar | login | pasta de anexos do projeto → + sintaxe | não → 404 |
| `/api/browse` | navega pastas | login | raízes + pasta pessoal → + sintaxe | só dados do Órbita → pastas de credenciais omitidas e 404 |
| `/api/projects` | lista pastas | login | raízes configuradas | pastas de credenciais omitidas |
| `/api/create_folder` | cria pasta | login | pastas permitidas → + sintaxe | não → recusa nome/pai sensível |
| `/api/send` (anexos) | lê o anexo para o chat | login | **qualquer caminho** → só a pasta temporária de upload | — (o que o usuário envia segue como antes) |
| `/api/ask*` (`file_paths`) | injeta no prompt | login/token | qualquer caminho (inalterado) + sintaxe | não → ignorado |
| Telegram `file_link` | link de arquivo | dono do bot | pastas permitidas | não → recusado |
| `/api/obrain/kb/tree`, `kb/doc` | base de conhecimento | admin | só `.md/.json/.txt` da base, sem links (traversal segue 400) | não → omitidos/404 (`MENSAGENS.md` segue visível ao dono) |
| `/api/obrain/attachments` (+`info/file/text/thumb/zip`) | anexos do Brain | admin | por id | não → omitidos/404 (remover continua possível) |
| `/api/upload`, `paste`, `fetch_url`, `transcribe`, `ask-image` | recebem conteúdo | login | gravam na pasta temporária | não se aplica |
| `/api/attachments_usage`, `clear` | tamanho/limpeza | login | pasta de anexos | não listam nomes |
| `/api/obrain/evidence/*` | prints | admin / agente autorizado | por id, só imagens | não se aplica |
| `/api/export`, `sessions/export`, `sessions/preview`, `bg_tasks/output` | conversa e saída de tarefa | login | não recebem caminho | não se aplica |
| `/{name}`, `/assets` | PWA e bundle | **público** | lista fixa / pasta do build | não se aplica |
| `/api/arquivos/*` | modo Arquivos | admin | P10.1.42 | já filtrava |

Nenhuma rota que entregue arquivo do usuário é pública.

Logs: nenhuma mudança adiciona log; há teste de que conteúdo de arquivo não é registrado.

## 3. Diferenças de administrador (não alteradas, só reportadas)

| Item | Situação | Sugestão |
|---|---|---|
| `/api/pf/*`, `file_content`, `download*`, `browse` | usuário comum lê os arquivos que o filtro libera; `/api/arquivos` exige admin | exigir admin ou permissão por usuário |
| `/api/add_scan_root`, `remove_scan_root` | usuário comum amplia as raízes que o app serve | só administrador |
| `/api/term/run`, chat com o Claude | usuário comum executa comandos e lê qualquer arquivo; **o filtro não o contém** | definir se usuário comum é confiável; senão, só administrador |
| `/api/ask*` `file_paths` | lê caminho fora das pastas permitidas | restringir às raízes (pode afetar integrações) |
| `/api/open_vscode` sem aba, `/api/open_folder` | abrem no PC qualquer caminho não sensível | restringir às raízes e a pedidos locais |

## 4. Mudanças de comportamento

- `.env*` (inclusive `.env.example`), bancos, chaves, `.git`, `.config`, `.claude`, `secrets`, `credentials` e `MENSAGENS.md` somem das abas «Arquivos · projeto» e do preview, mesmo com «Mostrar ocultos».
- Arquivos com `secret`, `senha`, `passw`, `credential`, `token`, `apikey` ou `private` no nome e extensão de configuração/texto (ex.: `tokens.json`) também somem.
- Um projeto dentro de uma pasta de credenciais (inclusive `.claude/worktrees/…`) não tem mais árvore nem preview.
- Caminho fora do projeto na tela de arquivos mostra «Arquivo não encontrado» em vez de «Acesso bloqueado».
- `/api/send` recusa (404) anexo que não veio de upload, colar ou URL.

## 5. Limitações

- O filtro é por **nome**: segredo dentro de arquivo de nome comum é exibido. Hardlinks não são detectados.
- Transcrições do Claude, exportações de conversa e saída de terminal podem conter segredos lidos durante o trabalho.
- Não testado em iPhone, macOS ou Linux reais.

## 6. Testes

Windows 11, Python 3.12. Nenhum iPhone, macOS ou Linux real.

- `test_p10_1_43_filtro_rotas.py`: 60 passaram. Os 58 primeiros, rodados antes da correção: 39 falharam e 19 passaram (os 2 do Brain foram escritos depois).
- Suíte Python (`test_*.py`): 2388 passaram, 5 pulados, 0 falhas.
- Lint e build OK; Node 86/86.
- E2E: `p45` 202/202; `p10-1-42` 0 falhas; `p10-1-36` 171 OK.
- `p45` agora abre em Abas por preferência de teste (`orbita_start_pref`) e encerra o vite pelo PID. O app não mudou.
- Testes ajustados por mudança intencional: `test_p45.py` (`.git` oculto; `..` dá 404), `test_folders.py` (dados do Órbita dão 404), `test_attachments.py` (anexo sai da pasta de upload), `p45` (404 «Arquivo não encontrado»; `.git` oculto).

## 7. Rollback

Antes da integração: não integrar a branch. Depois: `git revert` dos commits P10.1.43 (não há migração de banco nem dado novo). Reverter reabre o acesso aos segredos pelas rotas antigas.
