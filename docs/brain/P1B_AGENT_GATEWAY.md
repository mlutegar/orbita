# Brain-P1b — Órbita Agent Gateway

Data: 08/12/2026. Escopo: desenvolvimento local; sem push, deploy, restart, logout ou chamada real ao modelo.

## 1. Investigação [C = confirmado, H = hipótese, N = não verificado]
- [C] SDK Python `claude-agent-sdk` 0.2.91 (CLI embutido 2.1.337 no servidor). Suporta `tools=[]`, `allowed/disallowed_tools`, `mcp_servers` (SDK in-process), `strict_mcp_config`, `setting_sources=[]`, `can_use_tool`, `resume`, `max_turns`, `cwd`, `env`.
- [C] As sessões web já usam `ClaudeAgentOptions(cwd=..., **_sdk_kwargs())` com ferramentas completas e `bypass`/modos de permissão do usuário: **não reutilizáveis** para agentes externos (herdam Bash/arquivos). Reaproveitado: `ANTH.sdk_env()` (P1), `_cli_kwargs`, `gateway_errors` (P1a, classificação/redação), `_gw_resolve_model`.
- [C] `/api/ask*` autentica só pelo token legado único (`?t=`/cookie), sem cadastro de consumidores, sem escopo/ferramentas; roda `claude --print` sem MCP.
- [C] Container `claude-web` publica só 127.0.0.1:8765; o MCP do ERP está em 127.0.0.1 do **host** (mundo diferente do localhost do container). [N] Rede docker e firewall do VPS não foram inspecionados neste prompt.
- [C] Conformidade: docs oficiais proíbem a terceiros oferecer login claude.ai/rotear por planos Free/Pro/Max/Ultra em produtos; indicam API key/Bedrock/Vertex. [N] enquadramento de gateway interno entre projetos da mesma empresa: sem confirmação oficial → **bloqueio de decisão** (ver §6).

## 2. Opções avaliadas
| | Opção | Veredito |
|---|---|---|
| A | SDK com MCP registrado por URL (Órbita chama o MCP do ERP) | Rejeitada: exige o container alcançar o 127.0.0.1 do host (host-network/bind amplo), abre SSRF/DNS rebinding e expõe o MCP; caminho secreto por turno vira credencial em trânsito |
| B | Relay MCP autenticado | Rejeitada para agora: mais peças (relay, túnel, expiração) sem ganho sobre C |
| **C** | **Tool use estruturado executado pelo consumidor + MCP in-process no SDK** | **Escolhida** |

C: o Órbita só recebe/envia JSON por HTTPS **de entrada** (o ERP chama o Órbita, nunca o contrário). Sem rede nova, sem URL arbitrária, confirmação/permissão/auditoria permanecem no ERP, o Órbita não vê banco nem segredos do ERP. Não há parsing de comandos no texto do modelo: o modelo usa tool use nativo (`mcp__tools__*`).

## 3. O que foi implementado
- `cw/agent_gateway.py` (novo, independente de ERP): `Registry` (integrações, hash de chave `orb_agt_`, catálogo validado, limites com teto), `AgentGateway` (execuções, pausa/retomada por `call_id` único, sessões por (integração, usuário, conversa), concorrência, timeout total, cancelamento, GC), `SessionStore`.
- `claude_web.py`: 4 rotas `/api/v1/agents/{run, runs/{id}, runs/{id}/tool-results, runs/{id}/cancel}`; o middleware deixa passar `/api/v1/agents/*` para o handler autenticar por Bearer próprio (token legado/cookie/URL **não** valem; chave de agente não vale nas APIs legadas).
- `scripts/agent_integration.py`: cadastro/rotação/desativação.
- `test_p1b_agent_gateway.py`: 39 testes (cliente do SDK falso; MCP sintético: listar_projetos, consultar_projeto, consultar_financeiro, criar_registro, ferramenta_nao_autorizada).
- `docs/ORBITA_AGENT_API.md` (contrato, exemplos Python/TS, migração IAZAN).
- Linha de comando efetiva verificada offline: `--tools "" --allowedTools mcp__tools__X --disallowedTools Bash,Read,... --strict-mcp-config --setting-sources= --disable-slash-commands --permission-mode default`.

## 4. Segurança e isolamento
Sem ferramentas nativas; cwd vazio por integração; sem settings/hooks/plugins; `can_use_tool` nega o que não está na lista; `call_id` aleatório de uso único (replay → 409); `run_id` aleatório e escopado à integração (outra = 404); sessões chaveadas por hash (integração+usuário+conversa); credencial só em cabeçalho; logs só com metadados (testado: sem prompt, e-mail, chave, segredo); respostas de erro com mensagem fixa (sem texto cru do CLI); limites de turnos, chamadas, tamanho, concorrência, tempo; nenhuma retentativa automática.

## 5. Testes
`test_p1b_agent_gateway.py` 39 passed. Suíte completa: **1070 passed, 3 skipped, 5 failed** (baseline P1a: 1031/3/5; as 5 falhas são as mesmas pré-existentes: test_p34, test_p35, test_queue, 2× test_sessions). Nenhuma chamada real ao modelo.

## 6. Limitações / riscos / bloqueios
1. **Conformidade da autenticação** (bloqueio de decisão): ver `ORBITA_AGENT_API.md` §8. Não ativei API faturada nem troca de conta.
2. Compartilhamento de cota: web, Telegram, gateway e agentes disputam a mesma assinatura do Órbita [C], e o limite semanal já foi atingido no eng-iazan [C].
3. Execuções em andamento não sobrevivem a reinício; HTTP síncrono com `wait_s` (sem SSE ainda — backlog).
4. Não validado com o SDK/modelo real nem com o ERP real (só mock): **não homologado**. Falta uma execução real controlada (precisa de autorização e de cota).
5. Cadastro em arquivo JSON (processo único); sem UI administrativa; sem registro de uso agregado além dos logs.
6. `can_use_tool` e ferramentas do SDK in-process dependem do comportamento do CLI 2.1.337 [N: não exercitado de ponta a ponta].

## 7. Plano de deploy (após autorização)
1. Decidir §6.1. 2. Deploy único do P1a+P1b: tag `orbita-claude-web:pre-brain-p1b`, `.\deploy-orbita.ps1 -UseCache` (preserva `claude-home`, `data`, `.env`, porta 8765, tunnel). 3. `docker exec claude-web python scripts/agent_integration.py create iazan-erp ...`. 4. Teste real mínimo com 1 chamada controlada. 5. Rollback: `git revert` + imagem anterior; as integrações ficam em `data/` (inofensivas).
