# Órbita P1a — Erro "limite de uso" na integração do WhatsApp (diagnóstico e gateway)

Legenda: **[C]** confirmado (executado/lido nesta intervenção) · **[H]** hipótese · **[?]** não verificado.
Data: 2026-12-08. Produção: kvm8, commit `799fbaa`. **Nenhuma ação de escrita foi feita em produção** (só leituras): sem logout, rollback, restart, deploy ou chamada ao modelo.

## 1. Resposta curta
**O erro das 10:53 BRT não passou pela API do Órbita [C].** A frase é gerada pelo projeto **eng-iazan** (agente do WhatsApp), que roda o **próprio** `claude -p` no host com um token OAuth, sem chamar o Órbita. O Órbita não recebeu nenhuma requisição `/api/ask*` na janela (nem desde o último start).
O **erro original** que o Claude Code devolveu ao eng-iazan **não está registrado em lugar nenhum** [C] — por isso não dá para dizer, sem uma chamada de teste autorizada, se foi limite real ou outra falha [?] (ver §6).

## 2. Evidências
| # | Fato | Evidência |
|---|---|---|
| 1 | A frase não existe no Órbita | `grep` no repositório e em `/app` do container: 0 ocorrências |
| 2 | Ela existe em `/root/iazan-producao/app/src/agente/motor-claude-code.ts` L364-365 | `/limit\|usage\|quota/.test(texto_do_erro)` → "O plano do Claude chegou ao limite de uso…"; senão `/login\|auth\|credential\|token\|unauthor/` → "sem login"; senão "não conseguiu concluir" |
| 3 | Esse motor **não** usa o Órbita | `spawn(config.binario, args)` = `claude -p` no host; env: `CLAUDE_CODE_OAUTH_TOKEN` (definido, 108 chars), `HOME=/root`; sem referência a `orbita`/`:8765`/`/api/ask` no motor |
| 4 | `IA_PROVEDOR=orbita` é outra coisa | `src/dominio/ia/fabrica.ts`: cliente LLM genérico com `ORBITA_TOKEN`; não é o motor do agente |
| 5 | O Órbita não foi chamado | `claude_web.log`: **0** linhas `INFO gateway …` desde 07/12 22:09 UTC (o log INFO funciona: há linhas `anthropic-auth/…`). Cada chamada ao gateway, ok ou erro, gera uma linha |
| 6 | O erro bate com o log do agente | `iazan-agente-out.log` 13:53:33 UTC: `passo do modelo {ms:2073, codigo:1, passos:1, parada:"success"}` + `turno falhou {tipo:"Error"}` — `codigo:1` com `subtype:"success"` = `is_error:true` |
| 7 | Falha persistente, **anterior ao P1** | Últimas execuções do motor: 4 com `codigo:0` (até 04/12 21:37) e **8 seguidas com `codigo:1`** desde **07/12 11:27 UTC** (10 `turno falhou` no total). O deploy do P1 foi 07/12 22:09 UTC; o P1 não toca o eng-iazan |
| 8 | Login do **host** (root) | `claude auth status` como root: `loggedIn:false, authMethod:none` (`/root/.claude`). Irrelevante se o token OAuth do `app.env` estiver válido; [?] a validade do token |
| 9 | Login do **Órbita** | Container: `loggedIn:true, claude.ai, plano max` (`/home/orbita/.claude`, volume `claude-home`) |
| 10 | Por que o container estava "deslogado" no relatório anterior | `claude_web.log`: 22:11 UTC `estado=not_configured`; **22:35:06 `login da conta Claude concluído e verificado`** (fluxo novo do P1); depois `authenticated`. `.credentials.json` modificado 13:57 UTC (renovação de token em uso). A divergência é **cronológica**, não um bug [C] |
| 11 | Imagem anterior (`pre-brain-p1`) já mostrava `loggedIn:false` antes do login das 22:35 | verificado no relatório anterior |

## 3. Comparação dos caminhos
| | A — Chat web | B — API/gateway `/api/ask*` | C — Telegram | **D — Agente WhatsApp (eng-iazan)** |
|---|---|---|---|---|
| Endpoint | SPA → `/api/send` | `/api/ask`, `/ask/stream`, `/ask-image` | long polling | **não passa pelo Órbita** |
| Processo | SDK `ClaudeSDKClient` (processo filho persistente) | `claude --print` por requisição | `claude -p --model haiku` (ou gateway) | `claude -p` por turno (PM2 `iazan-agente`, host) |
| Executável | CLI **embutido** do SDK | `get_claude_cmd()` | `_tg_cli_path()` | `claude` do host |
| Versão | **2.1.337** (SDK 0.2.190) | **2.1.270** (`/usr/bin/claude`) → *corrigido no P1a para o embutido* | 2.1.270 → *idem* | 2.1.319 (host) |
| Autenticação | login `claude.ai` (max) em `/home/orbita/.claude` | idem (mesma pasta/conta) | idem | `CLAUDE_CODE_OAUTH_TOKEN` do `app.env` (conta [?]) |
| HOME / config | `/home/orbita` · `/home/orbita/.claude` (vol. `claude-home`) | idem | idem | `/root` · `/root/.claude` (deslogado) |
| Env de credencial | `ClaudeAgentOptions.env` (P1: API key/token anulados) | `env=_claude_env()` (P1) | `env_fn` (P1) | o próprio (`ANTHROPIC_API_KEY` removido no código dele) |
| Modelo | escolhido na aba (padrão `claude-sonnet-5-5`) | `GATEWAY_DEFAULT_MODEL` = `claude-sonnet-5-5` ou o pedido | haiku (fallback sonnet) | `config.modelo` ou padrão do plano [?] |
| Timeout / concorrência | sem timeout por turno; processo por aba | `timeout` 60 s (máx 300), semáforo 3 (imagem: próprio) | 60 s | `estourou` (tempo próprio) |
| Fallback | nenhum (P1) | nenhum; **P1a: sem retry** (1 tentativa) | HTTP só se método = API key (P1) | [?] |
| Tratamento de erro | eventos `open_failed`/`sys` | **antes:** ignorava o código de saída; **P1a:** classificado | `InterpreterError` | regex `/limit\|usage\|quota/` (ver §4) |

Mesma conta/contexto do chat web e do gateway [C]: mesmo container, mesma pasta `claude-home`. O agente do WhatsApp usa **outra** identidade (token OAuth próprio) [C quanto ao mecanismo; a conta do token é [?]]. Se for a mesma assinatura, o consumo é **compartilhado** [H].

## 4. Por que a mensagem pode enganar (no eng-iazan — não alterado)
1. `/limit|usage|quota/` casa com **qualquer** texto contendo "usage"/"limit"/"quota" (ex.: `Usage: claude …`, "token usage", "limited"). Não distingue limite real de outra falha.
2. O motivo original **não é gravado** (`turno falhou` só tem `tipo:"Error"`), então a causa real some.
3. `is_error:true` com `subtype:"success"` é tratado como falha genérica.
Sugestão (para o dono do eng-iazan aplicar; **não aplicada**): logar `redact(result).slice(0,120)` e o `exit`, e usar frases específicas (`usage limit reached`, `hit your limit`, `weekly limit`, `rate_limit_error`) em vez de palavras soltas.

## 5. O que foi corrigido no Órbita (dev; **não commitado, não implantado**)
Defeito real encontrado no gateway [C]: `api_ask` **ignorava `proc.returncode`** — uma falha impressa no stdout (ex.: `Invalid API key · Please run /login`) saía como `ok:true,response`; com saída vazia, o `stderr` cru voltava num 500 sem categoria; nenhuma falha era classificada; o timeout não matava o processo.

`cw/gateway_errors.py` (novo) + ligação em `/api/ask`, `/api/ask/stream`, `/api/ask-image`:
- Código de saída ≠ 0 é **sempre** falha. Categorias estáveis → HTTP: `usage_limit` 429, `rate_limited` 429, `auth_invalid` 503, `session_expired` 503, `provider_overloaded` 503, `model_unavailable` 400, `network_error` 502, `timeout` 504, `config_error` 500, `empty_response` 500, `internal_error` 500.
- Corpo: `{"ok":false,"error":"<mensagem fixa em PT>","code":…,"retryable":…,"retry_after_s"?,"elapsed_ms","request_id"}` (+ cabeçalho `Retry-After` só quando o provedor informa tempo). `ok` e `error` (string) preservados; sucesso ganhou só `request_id`. O texto cru do CLI **nunca** vai ao cliente.
- Frases específicas, não palavras soltas: "usage" sozinho **não** é limite (teste dedicado). Sem categoria reconhecida ⇒ `internal_error` (nunca "limite" por chute).
- Timeout agora **mata** o processo (não consome limite órfão). 1 tentativa por requisição, sem retry/loop.
- Observabilidade: uma linha por chamada `gateway <endpoint> req=<id> provider modelo auth=<método> status code tentativas=1 dur_ms origem=<ip[/X-Orbita-Client]>`; na falha, uma 2ª linha com `code`, `exit`, frase que casou e tamanho do stderr. Só categorias desconhecidas logam a 1ª linha do stderr **redigida** (sem chaves, e-mails, URLs, números longos). Nunca prompt/resposta.
- **Mesmo CLI em todo lado:** `get_claude_cmd()` e o Telegram passam a usar `_session_cli()` (o embutido do SDK, = sessões web). No kvm8 isso troca o binário do gateway de 2.1.270 para 2.1.337 (flags usadas — `--print`, `--model`, `--allowedTools`, `--dangerously-skip-permissions` — existem nos dois) [H para compatibilidade total; validar na homologação].
- Autenticação continua a do P1: assinatura nunca herda API key; nenhum fallback faturado.

## 6. O que falta saber (e como)
O **erro original** exige uma chamada real pelo mesmo caminho do agente. Proposta de homologação mínima — **precisa da sua autorização** (consome uma mensagem mínima do plano ou nada, se o limite estiver estourado):
```
ssh kvm8 'cd /tmp && export CLAUDE_CODE_OAUTH_TOKEN="$(grep -m1 "^CLAUDE_CODE_OAUTH_TOKEN=" /root/iazan-producao/app.env | cut -d= -f2-)" &&   env -u ANTHROPIC_API_KEY claude -p "responda apenas: ok" --output-format json --model haiku 2>&1 | head -c 300'
```
(exporta só o token, nunca imprime o `app.env`; a saída é truncada em 300 caracteres). Interpretação: `usage/weekly limit` → limite real (aguardar renovação; **não** trocar conta/modelo automaticamente); `OAuth token … expired/revoked` ou `Invalid API key` → renovar o token (`claude setup-token`) pelo proprietário; resposta `ok` → falha intermitente/fora de janela.
Também decidir se o token do `app.env` é da **mesma** assinatura do Órbita (mesma conta ⇒ cota compartilhada).

## 7. Fluxo anterior × corrigido (gateway)
```mermaid
flowchart LR
  subgraph Antes
    C1[cliente] --> G1[/api/ask/] --> P1[claude --print<br/>PATH 2.1.270] -->|"ignora exit code<br/>stderr cru, 500 sem categoria"| C1
  end
  subgraph Depois
    C2[cliente] --> G2[/api/ask/] --> P2[claude --print<br/>MESMO CLI das sessões 2.1.337<br/>env P1] --> K{classify}
    K -->|exit 0 + resposta| OK[200 ok + request_id]
    K -->|falha| ER["code estável + HTTP + Retry-After?<br/>mensagem fixa, log sem segredo"]
  end
```

## 8. Plano de deploy (proposto — **aguardando autorização**)
- **Mudança:** commit único `fix(brain-p1a): gateway classifica erros do Claude, loga metadados e usa o mesmo CLI das sessões`. Arquivos: `claude_web.py`, `cw/gateway_errors.py`, `test_p1a_gateway_errors.py`, `docs/brain/*`.
- **Impacto:** `/api/ask*` passa a responder 429/503/502/504 estruturados onde antes havia `200 ok` com texto de erro ou `500` cru; consumidores que checam `ok`/`error` seguem compatíveis; quem lia o texto cru do erro perde esse texto (propositalmente). Reinício do container (~10 s de indisponibilidade; sessões web restauradas pelo `restore_open_tabs`).
- **Ponto de retorno:** imagem `orbita-claude-web:pre-brain-p1` (pré-P1) e, antes do deploy, criar `pre-brain-p1a` (`docker tag orbita-claude-web:latest orbita-claude-web:pre-brain-p1a`); `.env` com hash já registrado.
- **Deploy:** `.\deploy-orbita.ps1 -UseCache` (exige árvore limpa → commit antes).
- **Verificações:** ping; `claude-web` Up; `grep "gateway "` no log; `GET /api/claude-login/check` (autenticado); requisição sintética `POST /api/ask {"message":"ok"}` **só com autorização** (consome uso); conferir `req=… auth=claude_ai`; chat web abre aba e responde.
- **Rollback (sem `reset --hard`):** `git revert <commit>` + `docker tag orbita-claude-web:pre-brain-p1a orbita-claude-web:latest && docker compose up -d` em `/root/orbita/app`.

## 9. Riscos residuais
1. A causa do erro **no eng-iazan** segue sem texto original [?]; pode ser limite real, token expirado/revogado ou outra falha.
2. Consumo compartilhado entre o agente (token OAuth) e o Órbita, se for a mesma assinatura [H].
3. Troca do CLI do gateway (2.1.270→2.1.337) [H compatibilidade].
4. Telegram ainda levanta `InterpreterError` com trecho do stderr (não usa `gateway_errors`) — fora do escopo; backlog.
5. Classificação por frases pode não cobrir mensagens futuras do CLI → cai em `internal_error` (seguro) e o trecho redigido ajuda a ampliar a lista.
