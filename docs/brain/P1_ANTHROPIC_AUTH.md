# Órbita P1 — Autenticação Anthropic (correção)

Legenda: **[C]** confirmado (executado/lido nesta intervenção) · **[H]** hipótese · **[?]** não verificado.
Base: `master` @ `a7b68ec`, `0.2.0-rc15`. Identificador: `Órbita P1` (não confundir com a numeração P08–P64 do repositório).
Código novo: `cw/anthropic_auth.py`. Testes: `test_p1_anthropic_auth.py` (+ e2e `frontend/e2e/brain-p1/check.py`). Matriz: `P1_AUTH_TEST_MATRIX.md`.

## 1. Causa raiz (confirmada no código e no CLI)

| # | Problema do P0 | Veredito | Evidência |
|---|---|---|---|
| 1 | "Trocar conta" só mudava estado do React | [C] | `ClaudeLoginPanel.jsx` antigo: `setMode(null); setStatus('idle')`; nenhuma rota de logout existia |
| 2 | O seletor sumia com `loggedIn === true` | [C] | condição `!loggedIn` no bloco de botões |
| 3 | Check ≠ CLI das sessões | [C] | o painel usava `claude_cli_effective()` (PATH, v2.1.337); o SDK, sem `cli_path`, usa o `_bundled/claude.exe` (v2.1.165). Ambos leem `~/.claude`, mas eram binários distintos |
| 4 | API key interferia na assinatura | [C] | **medido**: `ANTHROPIC_API_KEY=<qualquer>` → `authMethod: "api_key"`; `ANTHROPIC_AUTH_TOKEN` → `oauth_token`; ambos vencem o login `claude.ai` (CLI 2.1.337). O `lifespan` despejava a chave salva em `os.environ`, herdada por SDK, gateway e Telegram |
| 5 | `set-key` aceitava chave não validada | [C] | `except Exception: logged_in = True  # assume ok`; e `auth status` **não valida chave** (devolve `loggedIn:true` para chave falsa — medido) |
| 6 | Qualquer usuário logado alterava credencial global | [C] | rotas só chamavam `authed()` |
| 7 | Login com globais compartilhadas | [C] | `_login_proc/_login_lines/_login_url/...` |
| 8 | Sucesso por palavras-chave | [C] | `_SUCCESS_WORDS = ("logged in", "authenticated", ...)` |
| 9 | Chave em texto puro | [C] | `.anthropic_api_key` aberto com `open(..., "w")`; no Docker em `/app` (efêmero), não no volume |
| **10** | **(novo) O botão "login com a conta Anthropic" usava `--console`** | **[C]** | `claude auth login --help`: `--console  Use Anthropic Console (API usage billing) instead of Claude subscription`. O fluxo anterior **nunca** autenticava a assinatura: era o login do Console (cobrança por API). É a causa principal de "não consigo configurar minha conta" |
| 11 | (novo) A URL de login (com `state`) era escrita no log | [C] | `log.info("[claude-login] %s", line)` |

## 2. Arquitetura anterior

```mermaid
flowchart LR
  UI[ClaudeLoginPanel] -->|GET check| R1[/api/claude-login/check/]
  R1 -->|claude do PATH v2.1.337<br/>env = os.environ| CLI1[claude auth status]
  UI -->|start| R2[/start/] -->|"claude auth login --console"<br/>globais _login_*| CLI2[CLI]
  UI -->|set-key| R3[/set-key/] -->|"os.environ[ANTHROPIC_API_KEY]=key<br/>.anthropic_api_key (texto puro)<br/>valida = auth status (não valida)"| ENV[(os.environ)]
  ENV --> SDK[Sessões: SDK → claude.exe embutido v2.1.165]
  ENV --> GW[Gateway /api/ask*, melhorar prompt, /usage]
  ENV --> TG[Telegram: claude -p, fallback HTTP com a chave]
  CLI1 -. "pode ≠ o que as sessões usam" .- SDK
  UI -. "Trocar conta = setMode(null)" .-> UI
```

## 3. Arquitetura corrigida

```mermaid
flowchart TB
  subgraph FE[Frontend: ClaudeLoginPanel]
    A[estado resolvido] --- B[login: link oficial + código]
    C[confirmação de troca/logout/custo]
  end
  FE -->|"POST (admin + mesma origem)"| RT[Rotas /api/claude-login/*<br/>claude_web.py: só autorização+CSRF+liga ao CLI]
  RT --> AA[cw/anthropic_auth.py<br/>UNICA fonte de verdade]
  AA -->|metodo configurado| CFG[(anthropic_auth.json)]
  AA -->|"DPAPI (Win) / 0600"| KEY[(API key)]
  AA --> LM[LoginManager<br/>1 sessão por vez, dono, timeout]
  AA -->|env_for / sdk_env| ENV{{ambiente decidido}}
  ENV --> SDK[ClaudeAgentOptions.env]
  ENV --> GW[Gateway / melhorar prompt / usage]
  ENV --> TG[Telegram env_fn]
  ENV --> ST[auth status = MESMO CLI das sessões]
```

Regras (todas em `cw/anthropic_auth.py`, nenhuma duplicada):

- Método **explícito**: `claude_ai` (assinatura) ou `api_key`. Guardado em `<STATE_DIR>/anthropic_auth.json`.
- `claude_ai` ⇒ o subprocesso/SDK recebe `ANTHROPIC_API_KEY=""` e `ANTHROPIC_AUTH_TOKEN=""` (variável vazia = ausente: **[C]** medido). **`os.environ` do Órbita não é alterado** (terminais e projetos do usuário mantêm as variáveis deles).
- `api_key` ⇒ só a chave salva (ou a do ambiente, se não houver salva), sem `AUTH_TOKEN`.
- Sem método salvo: chave presente + CLI diz "sem login" ⇒ `api_key` *inferido* (continuidade para quem só usava chave; a UI pede para confirmar); login ativo ou resposta inconclusiva ⇒ assinatura. **Nunca cobra calado.**
- O painel, o login, o logout, o diagnóstico e as sessões usam o **mesmo CLI** (`_session_cli()`): `cli_path` do SDK se configurado/instalado, senão o `_bundled` do SDK. O outro CLI (PATH) é mostrado como informação.

## 4. Precedência real das credenciais [C — medida no CLI 2.1.337 e no embutido 2.1.165]

| Situação (mesmo `~/.claude` com login claude.ai) | `claude auth status` |
|---|---|
| nada no ambiente | `claude.ai` |
| `ANTHROPIC_API_KEY=<valor>` | **`api_key`** (vence a assinatura) |
| `ANTHROPIC_AUTH_TOKEN=<valor>` | **`oauth_token`** (vence a assinatura) |
| `ANTHROPIC_API_KEY=` (vazio) ou `ANTHROPIC_AUTH_TOKEN=` (vazio) | `claude.ai` (vazio = ausente) |
| `CLAUDE_CONFIG_DIR=<pasta vazia>` | `none` (perfil isolado; não toca `~/.claude`) |

Observações: `auth status` **não valida** a chave (`loggedIn:true` para chave inventada) — por isso o Órbita valida a chave em `GET /v1/models` (sem custo) **[C pelo código/testes; a chamada à API real não foi exercitada: não havia chave de teste — [?]]**. `CLAUDE_CODE_OAUTH_TOKEN` (de `claude setup-token`) e `CLAUDE_CODE_USE_BEDROCK/VERTEX/FOUNDRY`, `ANTHROPIC_BASE_URL` não são removidos pelo Órbita; viram **divergência** visível quando ativos **[C código; precedência exata entre eles [?]]**.

## 5. Fluxo de configuração da conta (Conta Claude)

```mermaid
sequenceDiagram
  participant U as Usuário (admin)
  participant FE as Painel
  participant S as Órbita (LoginManager)
  participant CLI as claude auth login --claudeai
  participant B as Navegador do usuário
  U->>FE: Configurar conta Claude
  FE->>S: POST /start (admin + same-origin)
  S->>CLI: spawn (env SEM API key/token), 1 por vez
  CLI-->>S: URL oficial claude.ai (stdout)
  S-->>FE: url (só para o dono)
  FE->>B: "Abrir página da Anthropic" (nova aba, noopener)
  B-->>U: autoriza e mostra um código
  U->>FE: cola o código
  FE->>S: POST /submit-code {session_id, código}
  S->>CLI: código no stdin (1x)
  CLI-->>S: exit 0
  S->>CLI: auth status (verifica)
  S-->>FE: success (método = assinatura, salvo) | failed
```

- [C] `claude auth login --claudeai` imprime `https://claude.ai/oauth/authorize?...` e `Paste code here if prompted >` **sem TTY** (testado em pasta de config isolada). O fluxo é, portanto, **independente de navegador no servidor** (VPS/Docker/PWA): o usuário abre o link no próprio aparelho e cola o código.
- Sucesso = **exit 0 + `auth status` com `loggedIn:true`**. Texto na saída nunca conta.
- A URL só é aceita se o host for `claude.ai`/`claude.com`/`anthropic.com` (ou subdomínio) e `https`.
- Estados: `starting → awaiting_browser → authenticating → verifying → success | failed | cancelled | timeout`. Timeout 10 min com processo encerrado.
- Reinício do backend: o processo de login é cancelado no `shutdown` e a sessão em memória some (a UI volta a "idle"); nada pendente é retomado **[C teste]**.
- Concorrência: uma autenticação por vez; outro usuário recebe `409 busy` e `busy_other` sem URL/id.

## 6. Fluxo de troca de conta

1. UI mostra **diálogo de confirmação** com: sessão atual (conta mascarada, plano, método), se o perfil é **compartilhado** com o Claude Code do computador (`~/.claude`) ou próprio do Órbita (`CLAUDE_CONFIG_DIR`), serviços afetados (abas/SDK, gateway, Telegram) e a garantia "se cancelar, nada muda".
2. Servidor exige `confirm:true` + admin. Executa o mecanismo oficial de **reautenticação** (`auth login --claudeai`), **sem logout prévio**: a conta atual só é substituída quando a nova é concluída e verificada — cancelamento, timeout ou falha preservam a sessão atual **[C teste]**. *(É o comportamento documentado do CLI de sobrescrever as credenciais ao concluir; a troca efetiva para uma segunda conta real depende da homologação — [?].)*
3. Na conclusão: `set_method(claude_ai)`, `last_authenticated_at`, status recalculado; a UI mostra a nova conta mascarada.
4. **Sair da conta** é ação separada (`/logout`, `claude auth logout`), admin + `confirm:true`, bloqueada durante um login em andamento.
5. Sessões Claude **já abertas** mantêm o processo antigo até serem reabertas [H]; novas abas usam a nova conta.
6. Não apaga `~/.claude`, não desconecta outros apps além do efeito inerente de um perfil compartilhado (por isso o aviso). **Isolamento por instância** (`CLAUDE_CONFIG_DIR` próprio) é suportado oficialmente, mas **não foi ativado**: forçaria novo login e separaria o histórico `resume` das sessões atuais. Recomendado para o P2 (ver `ORBITA_BACKLOG.md`).

## 7. Segurança implementada

- **Autorização server-side** (`_admin_gate`): mutações exigem `is_admin`. No modo token/instalação de usuário único o portador do token é o administrador sintético (comportamento existente preservado). Com banco, usuários comuns recebem `403 admin_only`; **sem identificação confiável de admin ⇒ negado**.
- **Leitura**: qualquer usuário logado vê o estado; **conta mascarada, plano, caminhos, perfil e origem da chave só para admin**.
- **CSRF**: cookie `auth_sid` é `SameSite=Lax`, `sid` é `Strict`; além disso toda rota mutável rejeita `Origin` ≠ `Host` (`bad_origin`).
- **Sem comandos do frontend**: o comando é fixo no servidor (`[cli,"auth","login","--claudeai"]`); o frontend só envia `kind`, `confirm`, `session_id`, `code`, `method`, `api_key`.
- **Código OAuth**: regex `^[A-Za-z0-9_\-#.~+/=]{8,512}$`, uso único, só pelo dono e pela sessão certa; vai no corpo POST (nunca na URL).
- **Sem vazamento**: URL, código, chave e saída do CLI **não** vão para log, SSE, erros ou respostas (testes com `caplog`); erros ao usuário são mensagens fixas. O SSE com token na query foi **substituído por polling** `GET /state`.
- **Sem fallback faturado**: ver §3; Telegram deixa de ler `os.environ` e usa `env_fn`; 5 `create_subprocess_exec` do servidor recebem `env=_claude_env()`.
- **API key**: validada (`valid|invalid|rate_limited|provider_error|network_error|inconclusive|bad_format`); só `valid` grava; qualquer outro preserva chave e método anteriores. Armazenamento: **Windows DPAPI** (escopo do usuário; round-trip antes de substituir), **demais: arquivo 0600**. O legado `.anthropic_api_key` continua **lido** e **não é apagado sozinho**; é substituído só quando o usuário salva uma chave nova (no Windows) ou removido por "Remover chave".
- Chamada real ao modelo (`/probe`) só com `confirm_cost:true`.

## 8. Autenticação por ambiente

| Ambiente | Método suportado na UI | Notas |
|---|---|---|
| **Windows instalado** (usuário único) | Conta Claude (link + código) e API key (DPAPI) | CLI pode abrir o navegador local; o link sempre aparece. Perfil `~\.claude` normalmente **compartilhado** com o Claude Code do PC (aviso na troca) |
| **macOS instalado** | idem; chave em arquivo 0600 | Keychain não usado: `security -w` expõe o segredo em `argv` [H]. Risco residual §10 |
| **Linux (modo código)** | idem; 0600 | |
| **Docker / VPS (kvm8)** | Conta Claude (link no **seu** navegador + código) e API key | `CLAUDE_CONFIG_DIR=/home/orbita/.claude` (volume `claude-home`): perfil **próprio** do Órbita, persiste ao reiniciar o container. `ANTHROPIC_API_KEY` no `.env` é **ignorada** no método assinatura (aviso "divergência") e só usada se o método for API key. Admin = primeiro usuário / `is_admin`. Config e chave novas ficam em `DATA_DIR=/app/data` (0600; **volume `data`**). **Achado:** o código antigo gravava a chave em `_STATE_DIR=/app` (camada efêmera da imagem; perdia-se ao recriar o container). O P1 continua **lendo** esse arquivo legado, mas grava no volume [C] |
| **Acesso remoto / PWA** | Igual: nada depende do navegador do servidor | O callback `localhost` do CLI não alcança o servidor remoto; o caminho oficial é o **código colado** (é o que o Órbita usa) |
| **Sem navegador no servidor** | Suportado | idem |

Limitações: (a) sem um admin confiável, as ações ficam bloqueadas e a UI informa; (b) Docker sem volume `claude-home` perde o login ao recriar o container; (c) o modo "API key" fica por conta do usuário quanto a cobrança.

## 9. Compatibilidade

- `claude_locator.auth_status` ganhou **só parâmetros opcionais** (`env`, `detail`); formato padrão idêntico (testes antigos passam).
- Rotas mantidas: `check`, `start`, `status` (agora JSON em vez de SSE; `state` é o nome novo), `submit-code`, `set-key`, `cancel`. Novas: `logout`, `set-method`, `remove-key`, `probe`, `state`.
- `check` mantém as chaves `logged_in/found/path/method/detail/next_step`.
- Teste antigo atualizado de propósito: `test_claude_locator::test_painel_de_login_*` (o painel agora consulta o CLI **das sessões**, não o do PATH). 2 linhas por teste, registradas em `P1_AUTH_TEST_MATRIX.md`.
- Sessões existentes: nada muda para quem usa assinatura sem `ANTHROPIC_API_KEY`. Quem usava só a chave: continua (método inferido) até confirmar.

## 10. Riscos residuais

1. Linux/macOS/Docker: chave em arquivo 0600 (sem DPAPI/Keychain): quem lê o volume/disco como o mesmo usuário lê a chave. Alternativa futura: Secret Service/Keychain via biblioteca `keyring` (nova dependência — não adicionada por decisão do P1).
2. Windows: DPAPI protege contra outros usuários do Windows, **não** contra processo rodando como o mesmo usuário.
3. Perfil `~/.claude` compartilhado: trocar a conta no Órbita troca no Claude Code do PC também (avisado na confirmação).
4. Sessões Claude já abertas mantêm o processo/credencial antigos até reabrir [H].
5. O token legado `?t=`/cookie `sid` equivale a admin (modelo existente; antecede o P1).
6. A validação de chave usa `/v1/models` [?: não exercitada com chave real].
7. Fluxo `auth login` real com **outra conta** e a detecção de "sessão expirada" real [?] dependem da homologação do proprietário.
8. `last_authenticated_at` marca "sessão expirada" por heurística (já houve login e agora `loggedIn:false`) [H].

## 11. Instruções para configurar sua conta (Windows, instalação local)

1. Abra o Órbita → **Configurações → Geral → Autenticação Anthropic**.
2. Confira o card: *Método configurado*, *Método em uso agora*, *Claude Code das sessões* (embutido/externo) e a *Última verificação*. Se aparecer **divergência**, leia a mensagem (ex.: há `ANTHROPIC_API_KEY` no seu Windows; o Órbita a ignora na assinatura).
3. **Assinatura Claude:** clique **Configurar conta Claude** (ou **Reconectar**). Aparece "Abrir página da Anthropic": abra, entre com a conta desejada (se o navegador já estiver logado em outra, troque de conta na página), autorize, **copie o código** e cole no campo → **Enviar**. O card passa por *Autenticando → Autenticado* e mostra a conta mascarada.
4. **Trocar de conta:** **Trocar conta** → leia a confirmação (inclui o aviso de perfil compartilhado) → confirme → repita o passo 3 com a outra conta.
5. **API key (cobrança por consumo):** **Usar API key** → cole `sk-ant-...` → **Validar e salvar**. Só é salva se a Anthropic aceitar; se falhar, a chave anterior é mantida.
6. Opcional: **Testar chamada real** (consome uma mensagem mínima) para confirmar que a integração *responde*; sem isso o card diz "não testada".

## 12. Procedimento de homologação (só o proprietário pode concluir)

> **Não concluída.** Tudo acima foi validado com CLI/rede/processo **falsos** + leituras só-leitura do CLI real. Nenhum login, logout ou chamada ao modelo foi feito na sua conta.

1. Atualizar e abrir o Órbita com a sua conta atual: `Verificar status` → esperado **Autenticado** (método *conta Claude*) e *CLI das sessões* correto.
2. Definir `ANTHROPIC_API_KEY` (qualquer valor) no ambiente e reiniciar: esperado **divergência** "IGNORA", método em uso continua *conta Claude*; o painel **não** muda para *API key*.
3. **Trocar conta** com uma segunda conta de teste: confirmar o diálogo; concluir o link/código; conferir a conta mascarada nova; abrir uma aba nova e mandar uma mensagem simples.
4. Repetir cancelando no meio: a conta anterior continua autenticada.
5. **API key** de teste de baixo valor: chave inválida → recusada e anterior mantida; chave válida → salva; `Testar chamada real`; depois **Usar conta Claude** e **Remover chave**.
6. Docker/VPS: repetir o passo 3 acessando o Órbita pelo navegador remoto; reiniciar o container e conferir que o login persiste (volume `claude-home`).
7. Usuário comum (com banco): botões ausentes e `403` nas rotas.
Registrar o resultado em `ORBITA_STATUS.md`.
