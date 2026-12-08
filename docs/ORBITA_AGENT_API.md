# Órbita Agent API · `/api/v1/agents/*` (Brain-P1b)

Executa um **agente Claude com ferramentas do consumidor**. Serve ao IAZAN Assistente (Telegram do eng-iazan)
e a qualquer outro projeto. O núcleo não conhece nenhum ERP. `/api/ask` e `/api/ask-image` não mudaram.

## 1. Como funciona (tool use executado pelo consumidor)

```
Consumidor ──POST /run──────────────▶ Órbita (agente Claude, só as ferramentas cadastradas)
           ◀─ requires_action ──────  modelo pediu "consultar_projeto {id:7}"
 executa a ferramenta LOCALMENTE (permissões, confirmação de escrita, auditoria: tudo do consumidor)
           ──POST /runs/{id}/tool-results─▶ Órbita retoma o agente
           ◀─ completed + response ─── resposta final
```

- O Órbita **nunca** chama o MCP/ERP do consumidor e **nunca** recebe URL de MCP: sem SSRF, sem DNS rebinding,
  sem abrir porta do ERP ao container. O MCP local em 127.0.0.1 pode continuar como está; o consumidor
  apenas traduz `tools/list` (catálogo) e `tools/call` (execução) para esta API.
- O Órbita usa o Claude Agent SDK com um servidor MCP em processo. Bash, Read, Write, Edit, Glob, Grep, Web
  e Task ficam **desligados**; `setting_sources=[]` (sem settings/hooks/plugins/CLAUDE.md do host);
  `strict_mcp_config`; diretório de trabalho vazio e próprio da integração; só as ferramentas do pedido.

## 2. Autenticação

`Authorization: Bearer orb_agt_...` (chave **por integração**). Nunca na URL. O token legado (`?t=`, cookie
`sid`) **não** vale aqui, e a chave de agente **não** vale em `/api/ask*`. Falha: `401`
`{"ok":false,"error":{"code":"unauthorized",...}}`.

## 3. Cadastro de integrações (administrador, no servidor)

```bash
docker exec -it claude-web python scripts/agent_integration.py create iazan-erp \
   --name "IAZAN ERP" --models claude-sonnet-5-5 --tools /app/data/iazan-tools.json \
   --limits '{"max_turns":8,"max_tool_calls":12,"concurrency":2,"timeout_s":180}'
# a chave orb_agt_... aparece UMA vez; guarde no app.env do consumidor (ORBITA_AGENT_KEY)
python scripts/agent_integration.py list | set-tools <id> arq.json | disable|enable <id> | rotate-key <id>
```

Cadastro: `DATA_DIR/agent_integrations.json` (0600, só o **hash** da chave). Campos: `id`, `name`, `active`,
`models` (autorizados), `tools` (catálogo), `limits`. `tools.json` = lista de
`{"name","description","input_schema":{"type":"object",...},"write":false}`. Nome: `^[A-Za-z][A-Za-z0-9_]{0,63}$`.
Ferramentas `write:true` podem ser escondidas por execução com `allow_write:false`.

## 4. Endpoints

### `POST /api/v1/agents/run`
| campo | tipo | obrig. | nota |
|---|---|---|---|
| `message` | string | sim | ≤ `message_chars` |
| `user_ref` | string | sim | id opaco do usuário final (ex.: hash do id do Telegram); isola sessões |
| `conversation_id` | string | não | retoma a conversa do **mesmo** (integração, `user_ref`) |
| `system` | string | não | ≤ 50.000 |
| `model` | string | não | precisa estar em `models` da integração |
| `tools` | [string] | não | subconjunto do catálogo; omitido = todo o catálogo |
| `allow_write` | bool | não | `false` oculta ferramentas `write` |
| `max_turns`, `max_tool_calls`, `timeout` | int | não | só **reduzem** os limites da integração |

Resposta (sempre com `ok`, `request_id`, `run_id`, `status`, `duration_ms`, `turns`, `tools_used`):
- `status:"requires_action"` (HTTP 200): `pending_tool_calls:[{call_id,name,input}]`.
- `status:"completed"` (200): `response`, `conversation_id`.
- `status:"failed"|"cancelled"`: `ok:false`, `error:{code,message,retryable,retry_after_s?}`, HTTP do código.
`tools_used` = `[{name, ok, ms}]` (sem argumentos nem resultados).

### `POST /api/v1/agents/runs/{run_id}/tool-results`
`{"results":[{"call_id":"call_...","content":"texto/JSON","is_error":false}]}` → mesmo formato da `/run`.
Cada `call_id` aceita **um** resultado (replay/duplicata = `409 run_conflict`). `content` ≤ `tool_result_chars`.
Para **recusa** ou falha de confirmação: `is_error:true` e a explicação em `content`; o modelo a repassa ao usuário.

### `GET /api/v1/agents/runs/{run_id}` · `POST /api/v1/agents/runs/{run_id}/cancel`
Estado e cancelamento (mata o processo do agente e libera a vaga). Execução de outro projeto = `404`.

## 5. Erros (`error.code`)
| código | HTTP | retryable | quando |
|---|---|---|---|
| `bad_request` | 400 | não | JSON/campos inválidos |
| `unauthorized` | 401 | não | chave ausente/inválida |
| `integration_inactive`, `model_not_allowed`, `tool_not_allowed` | 403 | não | política da integração |
| `run_not_found` | 404 | sim* | execução inexistente/expirada/de outro projeto (*reinicie o turno) |
| `run_conflict` | 409 | não | `call_id` desconhecido ou já respondido |
| `too_large` | 413 | não | mensagem/resultado acima do limite |
| `limit_exceeded` | 422 | não | turnos ou chamadas de ferramenta |
| `busy` | 429 | sim | concorrência da integração |
| `usage_limit` / `rate_limited` | 429 | sim | limite semanal/janela do plano vs. taxa (com `retry_after_s` só se o provedor disser) |
| `auth_invalid` / `session_expired` | 503 | não | autenticação Anthropic do Órbita (avisar o administrador) |
| `provider_overloaded` | 503 | sim | provedor sobrecarregado |
| `model_unavailable` | 400 | não | modelo inexistente/aposentado |
| `network_error` | 502 | sim | rede até o provedor |
| `timeout` | 504 | sim | tempo total esgotado |
| `tool_timeout` | 504 | não | consumidor não devolveu o resultado a tempo |
| `empty_response`, `internal_error` | 500 | — | resto |
**Sem retentativa automática** de execuções com efeito colateral: o Órbita nunca repete uma ferramenta; reexecutar
o turno é decisão do consumidor (use `retryable` só para turnos que não executaram escrita).

## 6. Limites (por integração; teto global entre parênteses)
`max_turns` 8 (25) · `max_tool_calls` 12 (50) · `concurrency` 2 (8) · `timeout_s` 180 (600) · `tool_wait_s` 120 (300) ·
`message_chars` 20.000 · `tool_result_chars` 20.000 · `max_sessions` 200 · `session_ttl_s` 86.400 · `wait_s` 100 (cada HTTP).
Se `wait_s` passar com a execução ainda rodando, a API devolve `status:"running"` (200); consulte com `GET`.

## 7. Sessões e histórico
O **ERP mantém o histórico de negócio**. O Órbita guarda apenas o mapa (integração, `user_ref`, `conversation_id`) → sessão
do SDK (hash, `DATA_DIR/agent_sessions.json`; sobrevive a reinício do container; expira por `session_ttl_s`).
Duas integrações ou dois `user_ref` com o mesmo `conversation_id` **nunca** compartilham sessão. Execuções *em andamento*
não sobrevivem a reinício (o consumidor recebe `run_not_found`).

## 8. Autenticação Anthropic e conformidade (LEIA)
O agente usa a resolução central do P1 (`ANTH.sdk_env()`): método efetivo atual = **assinatura claude.ai (Max)** do login
do Órbita; API faturada só se o administrador escolher explicitamente; **sem fallback** automático entre contas/métodos.
A documentação oficial do Agent SDK/Claude Code diz que terceiros não podem oferecer login claude.ai nem rotear
requisições por credenciais de planos Free/Pro/Max/Ultra em produtos próprios, e orienta API key (Console) ou
Bedrock/Vertex (https://code.claude.com/docs/en/legal-and-compliance · https://code.claude.com/docs/en/agent-sdk/overview).
Uso **interno** da própria empresa não é "oferecer a terceiros", mas o enquadramento de um gateway compartilhado entre
projetos **não está confirmado**. Decisão do proprietário antes de produção. Alternativa sem mudar código: API key do
Console escolhida no painel (cobrança por token, ação explícita do administrador).

## 9. Exemplos
Python (consumidor genérico):
```python
import requests
B, H = "https://orbita.mlutegar.com/api/v1/agents", {"Authorization": f"Bearer {ORBITA_AGENT_KEY}"}
TOOLS = {"consultar_projeto": lambda a: erp_consultar(a["id"])}      # suas ferramentas, suas permissões
r = requests.post(f"{B}/run", headers=H, timeout=120,
                  json={"message": "Quanto falta no projeto 7?", "user_ref": "tg:123", "conversation_id": "tg:123"}).json()
while r["status"] == "requires_action":
    results = []
    for c in r["pending_tool_calls"]:
        try:   results.append({"call_id": c["call_id"], "content": json.dumps(TOOLS[c["name"]](c["input"]))})
        except Exception as e: results.append({"call_id": c["call_id"], "content": "falhou", "is_error": True})
    r = requests.post(f"{B}/runs/{r['run_id']}/tool-results", headers=H, json={"results": results}, timeout=120).json()
print(r.get("response") or r["error"])
```
TypeScript:
```ts
const B = "https://orbita.mlutegar.com/api/v1/agents";
const H = { Authorization: `Bearer ${process.env.ORBITA_AGENT_KEY}`, "Content-Type": "application/json" };
const post = (u: string, b: unknown) => fetch(u, { method: "POST", headers: H, body: JSON.stringify(b),
  signal: AbortSignal.timeout(120_000) }).then(r => r.json());
let r = await post(`${B}/run`, { message, user_ref: `tg:${id}`, conversation_id: `tg:${id}` });
while (r.status === "requires_action") {
  const results = await Promise.all(r.pending_tool_calls.map(async (c: any) => {
    try { return { call_id: c.call_id, content: JSON.stringify(await executarFerramenta(c.name, c.input, usuario)) }; }
    catch { return { call_id: c.call_id, content: "falhou", is_error: true }; }
  }));
  r = await post(`${B}/runs/${r.run_id}/tool-results`, { results });
}
if (!r.ok) throw new ErroDoTurno(r.error.message, r.error.code);   // mensagem fixa em PT-BR, sem texto cru
```
Cancelar (usuário digitou /cancelar): `POST /runs/{run_id}/cancel`.

## 10. Migração do IAZAN Assistente (P22.2) — para o ERP Brain
1. Cadastrar a integração `iazan-erp` (admin do Órbita) com o catálogo exportado do `tools/list` do MCP local
   (marque `write:true` nas ferramentas de escrita). `ORBITA_AGENT_KEY` novo em `app.env` (≠ `ORBITA_TOKEN` legado).
2. Novo motor `orbita` em `app/src/agente`: em vez de `spawn claude -p` + MCP por caminho secreto, executar o laço da seção 9.
   O handler de `tools/call` existente vira `executarFerramenta` (mesma checagem de permissão, mesma **confirmação de
   escrita**, mesma auditoria). Servidor MCP local/caminho secreto/token por turno deixam de ser necessários neste motor.
3. `user_ref` = id do usuário já autenticado do Telegram (hash); `conversation_id` = chat. Histórico de negócio continua no ERP.
4. Erros: mapear `error.code` para as mensagens fixas do `erros-claude.ts` (`usage_limit`→limite_uso, `rate_limited`→limite_taxa,
   `auth_invalid`/`session_expired`→autenticação, `network_error`/`timeout`→rede, `tool_*`→falha de ferramenta).
5. **Sem fallback silencioso**: escolher o motor por `IA_PROVEDOR`; se `orbita` falhar, responder o erro classificado.
6. Homologar com o MCP sintético (`test_p1b_agent_gateway.py`) e depois com 1 conversa real controlada, **após** decisão da seção 8.
