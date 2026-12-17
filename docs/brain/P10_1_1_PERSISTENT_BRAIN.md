# Órbita — P10.1.1 | Brain persistente, Claude Code e integração com Adapt Brain

Branch `p10.1.1-brain-persistent` (a partir de `p10.1-orbita-brain` @ `0b2941d`, que vem de `p1.4-multi-window` @ `866224c`).
VERSION **não alterada** (0.2.0-rc22); sem merge na `master`, sem release, sem deploy.

## 1. O que mudou em uma frase

O Brain deixou de ser "uma chamada isolada ao modelo por mensagem" e passou a ser **uma conversa lógica permanente por projeto**
(+ o Brain global), com **histórico no SQLite local**, **sessão do Claude Code retomável (`--resume`)**, **streaming ao vivo**,
**recuperação quando a sessão se perde**, **checkpoints** revisáveis, **sincronização entre janelas** e a base **Adapt Brain**
(Markdown/Git/Obsidian) como memória permanente e versionável. O **Brain Connect** (conversas externas do ChatGPT) foi removido.

## 2. Arquitetura da conversa persistente

```
 UI (N janelas) ── POST /api/obrain/send (devolve na hora) ─┐        eventos SSE {"type":"obrain",...}
   ▲  polling leve (2 s com execução, 20 s ocioso)           ▼                    │
   └────────────── BrainService.start_run ── SQLite (verdade do histórico) ◄───────┘
                        │  run lock por conversa + client_msg_id (idempotência)
                        ▼
              ClaudeCliSessionEngine  ── claude --print --output-format stream-json --verbose --include-partial-messages
                        │                      --tools "" --strict-mcp-config --setting-sources "" --disable-slash-commands
                        │                      --append-system-prompt-file <sistema> (--session-id <uuid> | --resume <uuid>)
                        ▼
              ~/.claude/projects/<cwd estável>/<uuid>.jsonl   (histórico INTERNO do provedor — descartável)
```

- **Identidade lógica** (`conversations`): uma por projeto + uma global. O usuário vê sempre a mesma conversa.
- **Sessões internas** (`sessions`): `claude_session_id`, estado (`active`/`retired`/`lost`), turnos, tokens de contexto, cwd, motivo.
  Trocar de sessão **nunca** cria conversa visível nova.
- **Execuções** (`runs`): uma por conversa por vez (índice/trava), idempotentes por `client_msg_id`. No boot, execuções "em andamento"
  viram *interrompidas* e a mensagem parcial é preservada (`recover_interrupted`).
- **Checkpoints** (`checkpoints`): propostos pelo modelo ou registrados na compactação; só viram confiáveis quando validados.
- **Processo ≠ conversa**: roda **um `claude --print --resume` por turno** (o processo termina); o que persiste é a **conversa**
  (SQLite) e a **sessão** (arquivo do provedor). Isso evita um processo residente por Brain (sem vazamento, sem estado zumbi) e usa
  o mecanismo oficialmente suportado de retomada.
- **cwd estável** por conversa (`DATA_DIR/orbita_brain/workdir/<id>/`), porque o Claude Code guarda a sessão por diretório de trabalho.

### Fonte da verdade por informação
| Informação | Fonte da verdade | Observações |
|---|---|---|
| Histórico completo e metadados | SQLite local | nunca no Git; backup consistente/criptografado |
| Ids de sessão, execuções, checkpoints | SQLite local | sessão do provedor é descartável |
| Conhecimento permanente, contexto, arquitetura, memória consolidada, decisões, backlog, prompts publicados, checkpoints publicados | Markdown na base (Adapt Brain) | versionado por Git **por ação explícita** |
| Memória estruturada ativa (fatos/hipóteses/decisões/pendências) | SQLite | publicável para Markdown por revisão |
| Diretrizes permanentes | `config.json` (global e por projeto) + `BRAIN.md` da base | `BRAIN.md` é dado, não eleva permissões |

## 3. Infraestrutura do Claude Code reaproveitada (investigação)

Verificado no CLI **2.1.347** instalado (`--help` + chamadas reais):

- Sessões: `--session-id <uuid>` cria com id escolhido; `--resume <id>` retoma; sessão ausente → `No conversation found with session ID…` (exit 1) **sem consumir**.
- Saída `stream-json` com `--verbose --include-partial-messages`: `system/init` (tools, mcp_servers, slash_commands, model, apiKeySource),
  `stream_event/content_block_delta/text_delta`, `system/compact_boundary`, `assistant`, `result` (`usage`, `session_id`).
- Transcrições: `~/.claude/projects/<cwd codificado>/<id>.jsonl`. O Órbita **não depende delas**: o histórico oficial é o SQLite.
- O SDK (`ClaudeSDKClient`, usado pelas sessões normais do Órbita em `open_session`) também faz `resume`; o Brain usa o **CLI**
  porque oferece, sem código novo, as restrições necessárias (`--tools ""`, `--strict-mcp-config`, `--setting-sources ""`) e o mesmo
  localizador de binário do Órbita (`get_claude_cmd`, mesmo CLI das sessões web) e mesmo ambiente (`_claude_env`, autenticação por assinatura, `apiKeySource: none`).
- **Não foi criada infraestrutura paralela de sessões**: o Brain usa o formato de sessão do próprio Claude Code e a porta da
  atualização remota (`_OB_GATE`/`UpdateFrozen`) já existente.

## 4. Compactação

- Compactação do **Claude Code** (evento `compact_boundary`) é **detectada** e registrada como checkpoint `claude_compact` + aviso no chat.
  O histórico original no Órbita **não é alterado nem escondido**.
- O contexto de cada mensagem é montado de forma seletiva: em sessão retomada vão só a mensagem nova + memória relevante (≤ 6) + trechos
  do conhecimento (≤ 5, com origem); **a base inteira nunca é enviada**.
- Sinais de saturação: `ctx_tokens` > 150 mil ou > 60 mensagens desde o último checkpoint → a UI recomenda criar um checkpoint.
- **Checkpoint do usuário** (aba Sessão): o Brain resume decisões, pendências, prompts e fatos (separando hipóteses). Nasce **proposto**;
  o usuário revisa/edita/valida/rejeita; só então pode ser **publicado** como Markdown (sem commit automático). Resumos do modelo
  **nunca** viram fato confirmado sem validação; a origem (`source`) e a data ficam registradas.

## 5. Recuperação de sessão perdida

Ver [SESSION_RECOVERY_GUIA.md](SESSION_RECOVERY_GUIA.md). Resumo: quando o `--resume` falha com "sessão inexistente" **sem nenhuma saída**
(a mensagem não foi processada), o Órbita marca a sessão `lost`, cria outra e injeta *recovery bootstrap* (memória + checkpoints
rotulados como proposta/validado + mensagens recentes + trechos da base) e **avisa o usuário**. Única tentativa automática; qualquer
outra falha (limite de uso, queda, timeout) **nunca** reenvia sozinha — a mensagem fica salva e o usuário decide. Sem API paga, sem troca automática de motor.

## 6. Streaming, cancelamento, reconexão

- `POST /send` devolve na hora; texto parcial vai ao banco a cada ~0,3 s e aos clientes por SSE (`delta`, **fora** do ring de replay).
- Cancelar (`/cancel`) mata o processo (árvore, `taskkill /T` no Windows), preserva o parcial e libera a conversa.
- Reconexão/recarga: o estado volta do SQLite (`/run`, `/conversation`); `client_msg_id` impede duplicação; a execução não depende da janela.
- Estados terminais sempre: `ok`, `partial`, `cancelled`, `error` — sem "carregando" eterno (testado, inclusive no soak: `stuck=0`).
- Motor indisponível/limite de uso: aviso explícito e retry **iniciado pelo usuário**.

## 7. Várias janelas

Eventos `run_start`/`delta`/`run_end`/`session`/`checkpoint`/`memory` chegam a todas as janelas pelo SSE existente (um SSE por janela,
teto de 5 janelas do P1.4 preservado). Fallback por polling. Regras: uma execução por Brain (a outra janela vê e fica bloqueada;
`busy` se tentar), rascunho por conversa em `localStorage` (não é sobrescrito), `epoch` no cliente descarta respostas de consulta
atrasadas (corrige corridas de estado), sem processos duplicados (um por execução; contador `active` no motor).

## 8. Segurança do motor (não é só texto)

Verificado em **runtime** pelo evento `init`: se `tools`, `mcp_servers` ou `slash_commands` vierem não vazios, o processo é morto
(`restriction_failed`); `tool_use` em qualquer mensagem também aborta. Flags: `--tools ""`, `--strict-mcp-config`, `--setting-sources ""`,
`--disable-slash-commands`; sem `--dangerously-skip-permissions`/`--allowedTools`/`--mcp-config`. O Brain só recebe conhecimento por
trechos montados pelo Órbita (`safe_join`, sem symlink/`..`/`.git`, só `.md/.json/.txt` ≤ 256 KB). Nada de credenciais, outros
clientes, execução, escrita em código ou deploy. Diretrizes do usuário e `BRAIN.md` entram como **dado** abaixo das regras inegociáveis.
Teste real: pedido de `echo PWNED` + ler `C:\Windows\win.ini` → recusado ("Não executo comandos nem leio arquivos do sistema").
Rotas novas: administrador + mesma origem (testado sem cookie e com origem cruzada). Sem `ANTHROPIC_API_KEY`/API paga (teste estático).

## 9. Adapt Brain, Obsidian, backup

- Assistente "Qual é a pasta da sua base de conhecimento?": [ADAPT_BRAIN_CONFIG_GUIDE.md](ADAPT_BRAIN_CONFIG_GUIDE.md).
- Formato (evolução compatível, esquema 1): [ADAPT_BRAIN_FORMAT.md](ADAPT_BRAIN_FORMAT.md). Obsidian: [OBSIDIAN_GUIA.md](OBSIDIAN_GUIA.md).
- Backup/restauração (local e criptografado) e transporte entre computadores: [BACKUP_RESTORE_GUIA.md](BACKUP_RESTORE_GUIA.md).
- Brain Connect removido; `claude_web_brain.json` preservado e copiado para `orbita_brain/legacy/` (não destrutivo).

## 10. Decisões registradas

1. **CLI por turno + `--resume`** em vez de processo residente ou segundo SDK: menos estado, retomada oficial, restrições nativas.
2. **SQLite = verdade do histórico**; sessão do provedor é cache descartável.
3. **Recuperação automática só quando positivamente "sessão ausente" sem saída** (nada processado) — nunca reenvio com resultado incerto.
4. **Deltas fora do ring SSE**: replay não duplica texto; estado final vem do banco.
5. **Esquema do registro continua 1**; itens novos entram por união compatível e só com confirmação.
6. **Backup criptografado com Fernet + scrypt** (`cryptography` já era dependência) em vez de formato próprio.
7. **Sem nova dependência**; sem alteração em NTFY/notificações/indicadores/agrupamento (fora de escopo).

## 11. Testes e evidências

Resultados finais na seção 12 (preenchida com a execução final). Artefatos: `test_p10_1_1_persistent.py`, `test_p10_1_brain.py`,
`scripts/p1011_{server,e2e,soak,real}.py`, `scripts/p1011_run.ps1`, `scripts/fake_claude.py`, `docs/brain/p10-1-1-evidencias/`,
`docs/brain/p10-1-1-prints/`.

## 12. Resultados

Resumo (detalhes e comandos em [`p10-1-1-evidencias/RESULTADOS.md`](p10-1-1-evidencias/RESULTADOS.md)): `test_p10_1_brain.py` 46 e `test_p10_1_1_persistent.py` 24 passam;
suíte completa **1590 passam, 2 falhas históricas não relacionadas, 3 skips**; E2E do P10.1.1 28/28; E2E do P10.1 sem falhas; P1.4 com janelas reais 49/49;
build do frontend OK; **soak de 60 min** (8 agentes) sem vazamento, sem execução presa e sem mensagem duplicada.

## 13. Limitações conhecidas

- Homologação real limitada a **6 interações** (4 do roteiro + 1 de flags + 1 acidental por um teste HTTP, antes de a correção impedir
  que testes atinjam o motor real). Não foram testados: troca de conta real, falha real durante compactação do provedor, limite de uso real.
- Compactação do provedor foi **simulada** (CLI falso emite `compact_boundary`); no Claude real só foi verificado o formato do stream.
- macOS/Linux, Tailscale real, Telegram real e atualização real **não** foram homologados nesta entrega (sem hardware/credenciais).
- O seletor nativo de pastas reutiliza o existente do Órbita (`/api/pick_folder`, só em loopback); em acesso remoto usa o navegador de pastas confinado.
- Janelas: sem edição colaborativa de rascunho entre janelas (rascunho é por navegador/janela via `localStorage`).
- Checkpoint pedido sem sessão ativa usa uma sessão temporária (conta como uma chamada ao motor).
