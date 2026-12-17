# Órbita — P10.1.2 · Integração, revisão final e preparação da rc22

Branch de integração: `p10.1.2-rc22-validation` (sobre `p10.1.1-brain-persistent` @`d56058a`).
Sem merge em `master`, sem tag, sem release, sem alteração da instalação principal nem da VPS.

## 1. Estado Git e ancestralidade

| Branch | Commit | Observação |
|---|---|---|
| `master` | `0827806` | rc21 publicada (tag `v0.2.0-rc21`) |
| `p1.4-multi-window` | `866224c` | master + P1.4 |
| `p10.1-orbita-brain` | `0b2941d` | + P10.1 |
| `p10.1.1-brain-persistent` | `d56058a` | + P10.1.1 |
| `p10.1.2-rc22-validation` | ver `git log` | + correções desta validação |

Local == `origin` em todas; nenhum commit posterior. Cadeia **linear** `master → p1.4 → p10.1 → p10.1.1 → p10.1.2`
(10 commits à frente de `master`, 0 atrás): o merge em `master` será fast-forward. `VERSION` = `0.2.0-rc22`.

## 2. Auditoria da contagem de testes

P10.1: 1663 passaram + 6 falharam ≈ 1674 coletados em `0b2941d`. P10.1.1: 1590 + 2 + 3 skip = 1595.
**1674 − 103 + 24 = 1595**: saíram os 103 de `test_p2_brain_connect.py` (módulo Brain Connect removido de propósito) e entraram os 24 de
`test_p10_1_1_persistent.py`. Nenhum outro teste foi removido, renomeado ou deixou de ser coletado; nenhuma asserção foi enfraquecida.
Alterações em testes antigos: fixture de restauração de estado (`test_model_source_of_truth`, `test_queue`), `wait: True` no envio
(`test_p10_1_brain`), servidor falso do pairing passou a ler o corpo do POST, rota renomeada (`test_p3_tailscale`), `_obrain_claude_runner`
saiu do conjunto "congelado" (`test_p3_4_remote_update`).

Falhas históricas restantes (resolvidas):
- `test_sessions::provider_for_key…` — **defeito de isolamento de teste**: `test_queue.py` atribuía `cw.authed/provider_for_key/run_send`
  de forma permanente. Corrigido com fixture que restaura o módulo (código de produto intocado).
- `test_p35::duplicar_nunca_fecha_a_aba_original` — teste **desatualizado** frente à P39 (fechar a original é opção explícita,
  desligada por padrão). Reescrito para o contrato atual (mais estrito sobre o gate `if (closeOrig)`), não removido.
- `test_pairing` (intermitente): reproduzido 1× em 40 sob carga; hipótese (servidor falso não lia o POST → RST) não comprovada; helper corrigido.

Suíte completa após as correções: **1596 passed, 3 skipped, 0 failed** (antes dos 4 testes novos desta fase; ver §10 para o número final).

## 3. Os 26 HTTP 5xx do soak de 60 min

Causa: `POST …/checkpoints` respondia **502 `session_missing`** quando a sessão interna do Claude tinha sumido (no soak o próprio
agente simulado apaga arquivos de sessão). Era **defeito de produto**: a recuperação existia para mensagens, mas não para checkpoints.
Correção (`cw/obrain/service.py::create_checkpoint`): sessão perdida → aposenta a sessão, emite `recovered_after_loss`, refaz o contexto
pelo histórico SQLite. Também: conflito de execução (`busy`) → **409** (era 400); falha de motor → 502/503 com `code` explícito
(`usage_limit`, `session_missing`, …) e `retryable`; a execução nunca fica "presa". Falhas internas **não** são mascaradas
(`unexpected_5xx` conta qualquer 5xx sem código explícito). Reprodução: soak de 6 min antes da correção (3 × 502 `session_missing` em
checkpoint, 0 inesperados); testes novos: sessão perdida em checkpoint, status por código, busy→409.

## 4. Segurança do motor do Brain

Restrição aplicada **antes** de qualquer ferramenta (argv): `--tools ""`, `--permission-mode dontAsk` (novo), `--strict-mcp-config` (sem
`--mcp-config`), `--setting-sources ""` (sem settings de usuário/projeto/local → sem hooks, plugins, MCP, permissões herdadas),
`--disable-slash-commands`, `--append-system-prompt-file`. Verificação em tempo de execução do evento `init` (tools/MCP/slash devem ser
vazios; senão o processo é morto e a execução vira `restriction_failed`); `tool_use` no stream também aborta (camada extra).
Ambiente do processo (`_safe_env`): sem auto-memory, sem tráfego não essencial, sem `ANTHROPIC_API_KEY` herdada na assinatura
(decisão de `cw/anthropic_auth`, intocada). Diretório de trabalho próprio por conversa (`orbita_brain/workdir/<conv>/`), sem projeto.
**`--bare` NÃO é usado**: segundo o próprio `--help`, ele desliga OAuth/keychain (exigiria chave de API paga) — incompatível com a
assinatura. Documentos da base são tratados como dados; instruções do usuário não alteram regras invioláveis; segredos são detectados
antes de publicar/commitar. Sem API paga e sem fallback automático (testado). Limite: a imposição em tempo de execução do CLI real foi
homologada na P10.1.1 (recusa de comando); **não** houve nova chamada real nesta fase.

## 5. Persistência e recuperação (dados sintéticos, CLI falso)

Cobertos por testes: sessão retomada (`--resume`), sessão perdida → recriada com contexto do histórico (usuário avisado, sem duplicar),
reabrir o app no mesmo diretório (novo serviço retoma a mesma sessão), cancelamento preserva parcial, queda no meio, limite de uso (sem
reenvio/troca de motor), idempotência por `client_msg_id`, SSE multi-janela, checkpoints sempre `proposed` até validação humana.
Não exercitados de verdade (por não exaurir a assinatura): compactação real do provedor, limite de uso real, troca de conta real.

## 6. Fluxo Adapt Brain / Obsidian / Git (repositório descartável)

`test_fluxo_adapt_brain_obsidian_git_12_passos`: pasta existente com Git + `.obsidian` → identifica ambos → completa a estrutura sem
sobrescrever notas/`.obsidian` → associa projeto → abre o Brain → edição externa (como o Obsidian) é lida na hora → memória só como
proposta → checkpoint validado publicado → diff → commit só do arquivo autorizado → push confirmado a um remoto bare descartável.
Nunca tocou o repositório corporativo real.

## 7. Backup e portabilidade

Fernet + scrypt (implementado, `backup_encrypted/restore_encrypted`). Teste de **troca de máquina** com dois diretórios de dados
independentes: histórico, identidade lógica (id da conversa), checkpoints restaurados; na máquina nova a sessão do Claude não existe e a
conversa continua pelo histórico. Caminhos absolutos: associações e bases ficam em `orbita_brain/config.json` (por máquina, **fora** do
backup) e as conversas de projeto são indexadas pelo caminho do projeto. Para isso foi adicionado `POST /api/obrain/rekey-project`
(`{old_path,new_path}`): move conversas/memória/prompts/checkpoints para o novo caminho numa transação e transfere a associação; recusa
se o destino já tem conversa. Não versiona SQLite, transcrições nem credenciais.

| O que o Git recupera | O que só o backup restaura |
|---|---|
| Base de conhecimento (Markdown), decisões publicadas, memória publicada, prompts publicados | Histórico das conversas, checkpoints ainda não publicados, memória proposta, ids lógicos, instruções |
| — | Configuração local (pasta da base, associações): refazer em Configurações ou copiar `config.json` e ajustar caminhos |

## 8. Multi-janela (P1.4)

P1.4 preservado (limite de 5 janelas inalterado, backend único). Testes P1.4 + E2E com janelas reais reexecutados (ver §10).

## 9. Empacotamento / dry-run

`release.yml` via `workflow_dispatch` com `release_tag` **vazio** só gera artefatos (job `release` é pulado; nada é publicado).
Rodado em `p10.1.2-rc22-validation` (run `50073856969`, commit `d25927f`): Windows, Mac arm64 e Mac x86_64 ✔ (build limpo +
PyInstaller + varredura + Inno + checagem de compatibilidade do runtime Claude), `release` = skipped. Não validado aqui: assinatura
ed25519 do `latest.json`, SHA256 do manifesto e o updater em produção (só ocorrem no job `release`, que exige tag) e execução em Mac real.
O run final no commit candidato está registrado em §10.

## 10. Resultados finais

Ver `docs/brain/p10-1-2-evidencias/RESULTADOS.md`.

## 11. Limitações reais

- Sem nova homologação real do Claude nesta fase (CLI falso + 6 interações reais da P10.1.1).
- macOS/Linux reais, Tailscale/Telegram reais, celular físico, repositório GitHub corporativo real: não verificados.
- `--bare` impossível com assinatura; a contenção depende de `--tools ""`+`dontAsk`+verificação do `init`.
- Associações/bases não vão no backup (por serem de máquina); use `rekey-project` + reassociar.
- `test_pairing` ainda pode ser intermitente sob carga (causa não comprovada).

## 12. Guia rápido de primeiro uso

1. Atualize o Órbita para a rc22 (Configurações → Atualização, ou o instalador).
2. Configurações → **Órbita Brain** → *Selecionar pasta da base* (a pasta do Adapt Brain já clonada; o assistente identifica Git/Obsidian
   e só cria o que falta).
3. Associe o primeiro projeto (escolha/crie o identificador do projeto na base).
4. Abra o **Brain** do projeto (ou o global) pela barra lateral.
5. Importe contexto existente: coloque/edite Markdown na pasta (Obsidian serve) — o Brain lê na hora.
6. Continue a conversa: ela é permanente; fechar/abrir o app retoma.
7. Registre memória: gere um **checkpoint**, revise, *valide* e *publique* (nada vira fato sozinho).
8. Sincronize: aba Git → revise o diff → commit dos arquivos autorizados → push (com confirmação).
9. Backup: Configurações → Órbita Brain → Backup criptografado (senha ≥ 8); guarde o `.enc` fora do computador.

Recuperação: sessão perdida → o Brain avisa e recria o contexto pelo histórico; limite de uso → aguarde e reenvie (sem troca
automática de motor); troca de computador → restaurar o backup, apontar a pasta da base clonada, reassociar e, se o caminho do projeto
mudou, `rekey-project`.

## 13. Procedimento de publicação (aguarda autorização do usuário)

1. Autorizar o merge `p10.1.2-rc22-validation` → `master` (fast-forward).
2. Conferir `VERSION` = `0.2.0-rc22` e a seção `0.2.0-rc22` do `CHANGELOG.md`.
3. Criar a tag `v0.2.0-rc22` no commit do merge; o push da tag dispara `release.yml` (build + manifesto assinado + Release).
4. Alternativa de ensaio: Actions → *release* → *Run workflow* → branch `p10.1.2-rc22-validation`, `release_tag` vazio (só artefatos).
5. Atualizar a instalação principal pelo caminho normal de atualização, só depois do Release.

## 14. Plano de reversão

- Antes do merge: nada a reverter (branch isolada). Após o merge sem tag: `git revert -m`/novo commit; `master` anterior = `0827806`.
- Após publicar: marcar a rc22 como pré-release/retirar, manter `v0.2.0-rc21`; o updater só oferece o `latest.json` publicado.
- Dados do usuário: o backup criptografado e a cópia de segurança automática (`backups/safety`) precedem qualquer restauração;
  a configuração do Brain Connect antigo está em `orbita_brain/legacy/`.
