# rc40 — Integração P10.1.30 + P10.1.32/33 + P10.1.34 + porta/loopback

Branch `integration/rc40`, criada da `origin/master` `c7f0000` (rc39 `e55992c` + docs; nenhum commit novo na master durante a integração). Tag `v0.2.0-rc40` no commit `4729d0b`.

## 1. Merges (`--no-ff`, sem cherry-pick, nesta ordem)
| # | Entrega | Branch | Ponta | Merge |
|---|---|---|---|---|
| 1 | P10.1.30 catálogo dinâmico de modelos | `feat/p10.1.30-modelos-dinamicos` | `6114412` | `d6673d1` |
| 2 | P10.1.33 estado real das sessões (inclui P10.1.32) | `feat/p10.1.33-estado-sessoes` | `868a80c` | `45c66ba` |
| 3 | P10.1.34 erro interno no Brain + reinício de sessão | `fix/p10.1.34-brain-erro-sessao` | `eb06b30` | `98662cf` |
| 4 | Porta/loopback (Windows) | `fix/porta-loopback` | `3e976f7` | `6476053` |

Depois dos merges: CHANGELOG único (`de0bb4a`), rebuild oficial do frontend (`5a83590`), testes novos (`4729d0b`).

### Conflitos e resolução
- **P10.1.30:** `VERSION` (rc41 → **rc40**), `CHANGELOG`, `docs/brain/*`, `static/index.html`. Nenhum conflito de código-fonte.
- **P10.1.33:** `claude_web.py` — duas linhas do ciclo de vida (`lifespan`): mantidas **as duas** tarefas de fundo (`_model_catalog_loop` da P10.1.30 e `_obrain_startup_reconcile` da P10.1.33), criadas e canceladas juntas.
- **P10.1.34 (estrutural, mas contido):** duas entregas criaram **arquivos com o mesmo nome**, `cw/obrain/session_service.py` (add/add): o da P10.1.33 é `SessionStateMixin` (vínculo/estado das execuções de prompts); o da P10.1.34 é `SessionRestartMixin` (sessão Claude da conversa do Brain). Solução: o `session_service.py` fica com o da P10.1.33 e o da P10.1.34 passou a se chamar **`cw/obrain/session_restart.py`** (conteúdo idêntico, só renomeado); `service.py` importa os dois e `BrainService(SessionStateMixin, SessionRestartMixin, …)`. Verificado por AST que os dois mixins **não têm nenhum método com o mesmo nome**.
- **P10.1.34:** `store.py` (migrações, abaixo), `obrain.css` (união das duas listas de regras, sem sobreposição de seletores), `docs/brain/*`, `CHANGELOG`.
- **Porta/loopback:** merge **sem conflitos** (auto-merge de `claude_web.py`).
- `VERSION` = `0.2.0-rc40`; `CHANGELOG.md` com **uma só** seção `## 0.2.0-rc40` (sem rc41, sem "Não lançado"), com o aviso do banco do Brain.
- `static/index.html`: nunca editado à mão — regenerado por `npm ci` + `npm run build` (com lint) no worktree integrado; hashes conferem com os `assets/` gerados.
- `docs/brain/*`: conteúdo de **todas** as entregas preservado (os diffs contra a master só têm linhas acrescentadas).
- **Atenção (registro de processo):** na primeira passada, a resolução por script dos conflitos de docs deixou marcadores `<<<<<<<` em arquivos com CRLF; foi detectado antes de qualquer build/teste, os marcadores foram removidos (união das duas versões) e conferido com `git grep` que nenhum marcador resta no repositório.

## 2. Migrações do banco do Brain
| Versão | Origem | Conteúdo |
|---|---|---|
| 13 | P10.1.33 | colunas de vínculo/retomada em `prompt_runs` (`stop_reason`, `last_activity_at`, `link_source`, `resumed_at`, `resume_count`, `recovered_at`), `prompts.deleted_at/deleted_session`, índices |
| **14** | P10.1.34 (era 13 na branch) | tabela `brain_diagnostics` + índice |

`SCHEMA_VERSION = 14`. Cada migração segue idempotente e transacional (um único `BEGIN IMMEDIATE`, todas as versões pendentes numa passada, `ROLLBACK` em erro) com **backup automático pré-migração** em `orbita_brain/backups/pre-migracao/brain-v<N>-<data>.sqlite3`. Testes que fixavam a versão ajustados: `test_p10_1_33_estado_sessoes.py` (`== 14`) e `test_p10_1_12_1_recovery.py` (listagem leve em v14).

### Teste v12 → v14
- **Com o código real da rc39** (worktree da master `c7f0000`): banco v12 criado pelo `Store` da rc39 com conversa, 5 mensagens, 2 prompts, 2 execuções e 1 sessão → aberto pelo código da rc40 → `user_version=14`, `integrity_check=ok`, `brain_diagnostics` criada, **todas as linhas anteriores idênticas** (só colunas novas acrescentadas), **1 backup** `brain-v12-…` com `user_version=12`; segunda abertura não faz nada e não cria backup novo; **o código da rc39 abrindo o v14 recebe `StoreError db_too_new`** e o banco continua íntegro e idêntico (`docs/brain/rc40-evidencias/migracao_v12_v14.log`, script reproduzível).
- Teste automatizado permanente: `test_rc40_migracao_v12_v14.py` (v12→v14, v13→v14, backup, idempotência, `db_too_new`).

## 3. Porta/loopback — **entrou**
Revisado o diff efetivo contra a master: `cw/porta.py` (novo), `claude_web.py` (+21/−13), `cw/lifecycle.py` (`write_lock(..., public=)`, `locked_port`), `test_p38.py` (+1/−1), `test_porta.py` (novo). Critérios do prompt atendidos: conflito **inexistente**, mudança localizada, fora do Windows `reservar()` devolve `(None, porta)` (comportamento anterior), `--reload` não usa a reserva. Testes: `test_porta.py` 3/3 (inclui "loopback ocupado por outro programa muda só a porta local" e "ninguém toma o 127.0.0.1 depois"), `test_p38.py` verde. **Teste real do app** (`porta_smoke.log`): com outro programa ouvindo em `127.0.0.1:8790`, o Órbita subiu, a janela/arquivo de URL usam `127.0.0.1:8791`, o ping local responde, o acesso de rede segue em `:8790`, o outro programa continua vivo. Risco residual: só foi exercitado o caminho sem janela; a janela WebView/Edge e a bandeja usam a porta local derivada do mesmo valor (revisão de código), sem teste interativo.

## 4. Resultados dos testes (build integrada)
| Item | Resultado |
|---|---|
| pytest, arquivo a arquivo (88 arquivos) | **2207 aprovados, 5 skips, 1 falha** (instável, abaixo) + 3 arquivos novos (`test_rc40_*` 5 testes) → **2212 aprovados** |
| `test_p10_1_12_2_performance.py` | falhou 1× (`consulta_de_modelos_nao_trava_o_event_loop`: 0,40 s < 0,25 s) **com E2E rodando em paralelo**; isolado: **22/22 em 3 execuções seguidas** (temporização sob carga) |
| `test_p10_1_4_onboarding.py` (timeout 400 s) | 34 ok em 145 s |
| Instáveis conhecidas (`test_p1_2_1`, `test_p3_4_remote_update`, `test_turno_automatico_com_disco_lento`, `test_updater::auxiliar_real`) | **passaram** nesta execução |
| `test_updater.py` (inclui `test_helper_mac_sintaxe_bash`) | 73/73 (a falha ambiental do WSL não ocorreu aqui) |
| `test_p10_1_13_voice.py` | 36 ok |
| `test_porta.py`, `test_p38.py` | verdes |
| Node (`node --test`) | **69/69** |
| Lint + build do frontend (`npm ci` + `npm run build`) | OK |

### E2E (Chromium, motor simulado, dados sintéticos)
| Entrega | Script | Resultado |
|---|---|---|
| P10.1.30 | `frontend/e2e/p10-1-30/check.py` | 44 OK / 0 falhas (1280 e 390 px, claro e escuro) |
| P10.1.32 | `frontend/e2e/p10-1-32/check.py` | 61 OK / 0 |
| P10.1.33 | `frontend/e2e/p10-1-33/check.py` | 41 OK / 0 |
| P10.1.34 | `scripts/p10134_e2e.py` (Órbita real + CLI falso) | 18 OK / 0 |
| Home e modos (rc39) | `frontend/e2e/p10-1-25/check.py` | 64 OK / 0 |
| Mensagens (rc39) | `scripts/p1012703b_e2e.py` | 17/17 desktop-claro, 17/17 mobile-escuro |
| Execução integrada | `scripts/p1012024_e2e.py` fases 1 e 2 (reinício) | 26 OK + 4 OK / 0 |
| Execução integrada (P10.1.12) | `scripts/p10112_e2e.py` | **etapa 6 falha** (ver abaixo); etapas 1–5 OK |

### `p10112_e2e.py` etapa 6 — **falha anterior à integração**
Executado na **master pura `c7f0000`** (worktree da rc39): mesma falha, no mesmo ponto (`waiting for locator("[data-testid=ob-pcard-exec]")`, timeout 30 s, depois de "nada foi reexecutado após reabrir"). Portanto **não é regressão da rc40**; já falhava na rc39 (limitação do script antigo; o fluxo equivalente é coberto por `p1012024_e2e.py`).

### Cenário de aceite do P10.1.33 (instância isolada, `scripts/p101233_accept.py`, porta 8831, dados temporários)
Todos os passos passaram: execução simulada → kill **só do PID de teste** → reabre → «Interrompido · recuperável» (nunca «concluído») → **Retomar sessão** (mesma sessão, prompt **não** reenviado, clique duplo idempotente) → conclusão na **mesma** execução → relatório enviado ao Brain **do próprio projeto** (nada no Brain de outro) → **uma única** execução. 2º cenário (agente terminou, Órbita caiu antes do relatório): «Recuperar relatório» da transcrição, marcado «pode estar incompleto», idempotente.

### Interação P10.1.33 × P10.1.34
`test_rc40_sessoes_independentes.py`: **Reiniciar sessão do Brain** não altera vínculo, estado real, aba nem `claude_session_id` das execuções; e reconciliar/excluir prompt (execuções) não troca a sessão ativa da conversa, nem as mensagens (apenas 1 sessão ativa).

### Verificação visual
Capturas conferidas, uma por entrega e por tema: P10.1.30 seletor (desktop escuro; mobile/claro), P10.1.32 bloco do prompt (mobile claro), P10.1.33 «Interrompido · recuperável» (desktop claro) e retomada (mobile), P10.1.34 erro com diagnóstico (desktop escuro) e sugestão de reinício (mobile claro). Sem sobreposição relevante. Observações (de dados sintéticos, não de código novo): o relógio "499523h" nos cartões vem do carimbo de tempo fictício do harness; o aviso "Desconectado do servidor" na captura do seletor vem do backend simulado. Amostra em `docs/brain/rc40-evidencias/`.

## 5. Item opcional: aviso na Home
«N sessões concluídas podem ser fechadas» na Home (P10.1.25-A) — **não feito**; registrado no backlog (exige tocar a Home e o hook do P10.1.32 e novo E2E; fora do risco aceitável desta integração).

## 6. Publicação
- Commit validado (código) **`4729d0b`**, fast-forward da `master` (`c7f0000..4729d0b`, sem force push) e tag anotada **`v0.2.0-rc40`** sobre ele (tag nunca movida).
- **Dry-run oficial** (`gh workflow run release.yml --ref integration/rc40`) no commit exato, run **`51944177577`**: `windows`, `mac (arm64)` e `mac (x86_64, intel)` **success**, job `release` *skipped* (como esperado). O runner Intel travou no passo Homebrew duas vezes (infraestrutura, mesmo problema da rc39): execução cancelada e **só o job Intel reexecutado** (`gh run rerun --failed`) até passar; nenhuma tag foi movida.
- **Run da tag** `51952242427`: os 4 jobs **success** na primeira execução (Intel levou ~28 min no Homebrew, sem precisar reexecutar).
- **Release (pré-lançamento, canal `rc`):** https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc40
- **Artefatos (7):** `Orbita-Setup-0.2.0-rc40.exe`, `Orbita-0.2.0-rc40-arm64.dmg`, `Orbita-0.2.0-rc40-intel.dmg`, `install-windows.ps1`, `install-mac.sh`, `latest.json`, `latest.json.sig`.

| Arquivo | Tamanho (bytes) | SHA256 (conferido com o `latest.json`) |
|---|---|---|
| `Orbita-Setup-0.2.0-rc40.exe` | 28 828 041 | `2e6d08bd38491c91e99f95bf34a3499d0dff70c1a69b27aa10033b3b812f5fc3` |
| `Orbita-0.2.0-rc40-arm64.dmg` | 32 287 986 | `0e51735ea5325f0841b2787780d8c0eca5347244fa28c340d02649ec2c9ef798` |
| `Orbita-0.2.0-rc40-intel.dmg` | 33 420 242 | `4f98417f492bc26099f864c7b0f61b5385c2c97ddf189a19ddeca0ca2f1190b9` |

- **Assinatura:** `cw.updater.load_manifest` com a chave pública embutida valida o `latest.json` (Ed25519); um manifesto adulterado (1 byte) é recusado. `is_newer("0.2.0-rc40","0.2.0-rc39")` = verdadeiro (e o inverso, falso); `channel_of` = `rc`; Release marcado como pré-lançamento (`isPrerelease: true`). Saída em `rc40-evidencias/release_verificacao.log`.
- O pacote passou pelos passos do CI (arquitetura do binário, compatibilidade do runtime Claude, selftest do `.dmg` com varredura de segredos).

## 7. Não verificado
Instalação real do instalador e atualização automática no app instalado; iPhone/PWA reais; Claude real (motor, relatórios e acesso da conta ao Opus/Sonnet 5.6 simulados); janela WebView/bandeja com a porta local diferente (só o caminho sem janela foi exercitado); VPS/Tailscale/gateway reais; o ValueError real do Brain (P10.1.34 trata a categoria, não a causa-raiz exata).

## 8. Plano de rollback
- **Correção para frente:** publicar uma **rc41 com `git revert`** na master (merges `d6673d1`, `45c66ba`, `98662cf` e/ou o da porta, ou o commit problemático). **Tags nunca são movidas nem apagadas**; a rc40 e a rc39 permanecem publicadas.
- **Banco do Brain v14 não abre na rc39** (`db_too_new`, sem corromper). Voltar para a rc39 exige, **com o Órbita fechado**, restaurar a cópia pré-migração (`brain-v12-*.sqlite3`) de `orbita_brain/backups/pre-migracao/` sobre o banco do Brain; o que foi feito no Brain depois da atualização para a rc40 não está nessa cópia.
- Backups do Brain com mensagens seguem a regra da rc39: não abrem em versões anteriores à rc39.
- A porta/loopback pode ser revertida isoladamente (`git revert` do merge) sem afetar o restante.
