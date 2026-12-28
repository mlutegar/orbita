# rc41 — Integração P10.1.37 + P10.1.35 + P10.1.36

Branch `integ/rc41`, criada da `origin/master` `51228b5` (rc40 + docs; nada novo na master durante a integração). Pontas conferidas antes de começar: P10.1.37 `161c36b`, P10.1.35 `f16852a`, P10.1.36 `71b0fcc`.

## 1. Merges (`--no-ff`, sem cherry-pick, nesta ordem)
| # | Entrega | Branch | Ponta | Merge |
|---|---|---|---|---|
| 1 | P10.1.37 composer fixo / rolagem (`ob-wrap` → `ob-layout`) | `fix/p10.1.37-composer-rolagem` | `161c36b` | `766b978` |
| 2 | P10.1.35 Enviar ao Brain (migração 15) | `feat/p10.1.35-enviar-ao-brain` | `f16852a` | `cb20be1` |
| 3 | P10.1.36 barra lateral por modo | `feat/p10.1.36-sidebar-por-modo` | `71b0fcc` | `0b8ac7e` |

Depois: seletores dos E2E antigos (`d33e998`), `VERSION` + rebuild de `static/index.html` (`8c399b0`), cenário cruzado (`90551db`), migração (`c9fc467`), este documento.

### Conflitos e resolução
- **Merge 1:** sem conflitos.
- **Merge 2:** só `CHANGELOG.md` (entrada da 35 junto da linha da 37). Resolvido numa única seção `## 0.2.0-rc41`.
- **Merge 3:** só texto — `CHANGELOG.md`, `ORBITA_ARCHITECTURE.md`, `ORBITA_BACKLOG.md`, `ORBITA_STATUS.md`: união das duas versões, sem perder nenhuma entrada; no CHANGELOG, uma só seção rc41 (título "Próxima versão" removido) com o aviso do banco v15 por último. **`obrain.css`, `ObrainScreen.jsx` e `ChatScreen.jsx` (risco previsto) fizeram auto-merge sem conflito**; o resultado foi validado por build, lint e E2E (§4). `ORBITA_PROMPT_CONTROL.md` e `PROMPTS.md` também fundiram sozinhos.
- Conferido: nenhum marcador `<<<<<<<` em `CHANGELOG`/`docs/brain` criado por esta integração.
- **Schema:** `SCHEMA_VERSION = 15` (`cw/obrain/store.py`), `MIGRATIONS` 1..15; os testes que fixam a versão já estavam coerentes (passam).

### `ob-wrap` × `ob-layout` (grep final em `frontend/src`)
- O contêiner de layout do Brain é `ob-layout` (`ObrainScreen.jsx:93`; regras em `obrain.css` linhas 2/178 — duplicata já existente — e 336).
- Todas as demais ocorrências de `ob-wrap*` pertencem à faixa «Função concluída — fechar sessão?» do P10.1.32: `SessionWrap.jsx` (faixa `.ob-wrap`, `.ob-wrap-t/-a/-b/-warn/-link/-list/-row`, `.ob-wrapbatch`), `ExecTabBanner.jsx:27` (`ob-wrap-host`, que hospeda a faixa), `PromptCard.jsx:46` (`ob-wrap-any`, utilitário `overflow-wrap`, sem relação com layout) e as regras correspondentes em `obrain.css` 203 e 454–470. **Nenhuma** regra `.ob-wrap` atinge o contêiner do Brain, nem a barra nova (`SidebarBrains`/`SidebarHome` usam `sb-*`/`sbh-*`).

## 2. Ajustes de integração
- **E2E antigos** (só caminho de navegação; nenhuma asserção enfraquecida): `[data-testid=nav-brain]` → `[data-testid=mode-brain]` (o alternador abre o último Brain usado, substituto do `nav-brain` removido); cliques em `sb-brain` (lista só visível no modo Brain) passam por `scripts/_orbita_nav.py::click_brain`, que entra no modo Brain (abrindo a gaveta no celular) e então clica no Brain pedido. 24 scripts `scripts/p*_e2e*.py`/`_real`/`_evidence` (31 cliques trocados), incl. `p10112_e2e.py`, `p1012024`, `p10134`, `p1011133/35`, `p101127`. Em `p101111_e2e.py`, `aria-current="page"` → `aria-selected="true"` (o alternador é `role=tab`). Todos compilam (`py_compile`); **rodados** nesta integração: p10112, p1012024, p10134, p1012703b (§4). Os demais (p101…p1019, anteriores à rc30) só tiveram o caminho ajustado e **não foram reexecutados**; `p101111_e2e.py` verifica a navegação lateral antiga (Chat/Abas/Nova/Terminal/Brain) que o P10.1.36 removeu por projeto — é histórico e deve ser aposentado/reescrito.
- `static/index.html` regenerado por `npm ci` + `npm run build` (lint incluso): bundle `index-CWRrUvxW.js`, conferido com `static/assets`.
- `VERSION` = `0.2.0-rc41`; `CHANGELOG.md` com uma só seção `## 0.2.0-rc41` e o aviso do banco v15 / backup em `orbita_brain/backups/pre-migracao/`.
- `frontend/e2e/p10-1-37/check.py` ganhou `--theme` e `--small` (320×640).

## 3. Migração (código real da rc39 e da rc40) — `scripts/rc41_migration_check.py`
Bancos sintéticos criados pelo `Store` real de cada versão (conversa, 6 mensagens com acentos, 2 prompts, 2 execuções com sessão): **v12 (rc39) → 15** e **v14 (rc40) → 15**: `integrity_check=ok`, dados preservados, `received_results` criada, backup `brain-v12-*`/`brain-v14-*.sqlite3` em `backups/pre-migracao`, 2ª abertura idempotente (sem novo backup), e o código da rc39/rc40 **recusa** o banco v15 com `db_too_new` ("Banco criado por versão mais nova do Órbita."), sem alterá-lo. 16 OK / 0 falhas. Também `test_rc40_migracao_v12_v14.py` (já atualizado pela P10.1.35).

## 4. Resultados (build integrada)
| Item | Resultado |
|---|---|
| pytest `test_*.py` (com `static/assets` buildado) | **2209 passed, 5 skipped**, 0 falhas (onboarding excluído da 1ª passada) |
| `test_p10_1_4_onboarding.py` (timeout 400 s) | **34 passed** em 179 s |
| Node `node --test` | **81/81** (rc40: 69) |
| Lint + build (`npm ci`, `npm run build`) | OK |
| P10.1.37 `check.py` (40 mensagens longas, abre no fim, composer fixo, troca de modo preserva posição, barra nova ativa) | 8 OK desktop 1280 + 390; claro e escuro; 320×640 (`--small`): 0 falhas |
| P10.1.35 `check.py` (botão cabeçalho/⋯/resposta/trecho, vínculo, parcial, idempotência, sem vínculo) | 103 OK / 0 |
| P10.1.36 `check.py` inteiro (inclui tabela de destino e alternador → último Brain) | 171 OK / 0 |
| P10.1.25 / 32 / 33 / 30 (`frontend/e2e`) | 64 / 61 / 41 / 44 OK, 0 falhas |
| `p10134_e2e.py` (erro com código, Reiniciar sessão) | 18 OK / 0 (1ª tentativa: `ERR_NO_BUFFER_SPACE` do Windows com várias cargas em paralelo; repetido isolado) |
| `p1012703b_e2e.py` mensagens | 17/17 desktop-claro, 17/17 mobile-escuro |
| `p1012024_e2e.py` execução integrada ("Abrir aba técnica"/"Voltar ao Brain", execução começa uma vez) | 26 OK / 0 |
| `p10112_e2e.py` | 31 OK, **1 FAIL** ("conclusão = 'Processo concluído'") e a **etapa 6** (`ob-pcard-exec`, timeout) — **idêntico na rc40 pura `51228b5`** (31 OK / mesmo FAIL / mesma etapa 6): falha anterior, não é regressão |

### Cenário cruzado P10.1.35 × P10.1.36 × P10.1.33 — `scripts/rc41_cross_accept.py` (servidor real isolado, porta 8841, dados temporários; Chromium; kill só do PID do teste)
Execução simulada → kill → reabrir → Início mostra «1 execução interrompida · recuperável» → **Retomar sessão** (mesma aba, sem reenviar prompt) → «Enviar ao Brain» (rotas `tab-send/preview` e `tab-send`) → «Concluído com relatório» → a pendência de interrompidas some → outra execução (P2) concluída aparece em «1 sessão concluída pode ser fechada» → fechar pelo lote com confirmação (só P2) → nenhuma execução duplicada (1 de P1, 1 de P2; cada prompt enviado 1×). 15 OK / 0 falhas.
**Achados / diferenças em relação ao roteiro:**
1. O **clique no botão/janela** «Enviar ao Brain» não foi dirigido pela UI neste cenário (reabrir a aba antiga pela UI cria abas novas no servidor de teste); o passo usa as mesmas rotas que o botão. O botão e a janela estão cobertos por `p10-1-35/check.py` (103 OK).
2. **Interação a registrar (backlog):** reabrir a sessão (Retomar) e só depois enviar deixa P1 «Concluído com relatório», mas a sugestão de fechar **não aparece** — bloqueio `activity_after` (P10.1.32): `attach_tab_report` mantém o `finished_at` antigo da interrupção e a reabertura conta como atividade posterior. É a regra conservadora (não fecha sessão por engano), sem perda de dados; por isso o item do lote veio da P2, concluída normalmente.

### Desempenho (método do P10.1.36: build de produção, API mockada, 20 repetições, 2 rodadas por build, em sequência)
| Medida | rc40 (r1 / r2) | rc41 (r1 / r2) |
|---|---|---|
| Início visível desktop (mediana / p90) | 209/238 · 204/237 | 205/322 · 198/223 |
| Início visível 390 px (mediana) | 185 · 183 | 170 · 185 |
| FCP desktop / 390 | 88 / 80 · 88 / 82 | 88 / 80 · 88 / 82 |
| Troca → Brain, desktop | 25,3 · 23,7 | 17,8 · 18,1 |
| Troca → Abas, desktop | 27,0 · 28,5 | 36,4 · 32,7 |
| Troca → Início, desktop | 25,2 · 22,0 | 22,2 · 24,6 |
| Troca → Abas, 390 | 32,9 · 30,1 | 32,3 · 33,8 |
| p90 de todas as trocas (desktop) | 32 · 31,8 | 36,5 · 32,9 |
| Requisições `/api` até 1,5 s após a Home (desktop / celular) | 21 / 19 | 29 / 19 |
Mesmo perfil do P10.1.36: Brain mais rápido, Abas ~+6 ms, +8 leituras de API no Início desktop (por Brain). Um p90 isolado de 322 ms (r1, desktop) não se repetiu na r2 (223). Sem regressão relevante; API simulada, sem latência real.

## 5. CI e publicação
- **Dry-run oficial** (`gh workflow run release.yml --ref integ/rc41`, commit exato `c50e06a`), run `52196115216`: `windows`, `mac (arm64)` e `mac (x86_64, intel)` **success** na primeira execução; job `release` *skipped* (esperado). O Intel ficou longo no passo Homebrew (como na rc40), mas terminou sozinho: **sem reexecução e sem commit de CI**.
- **Publicação:** fast-forward `51228b5..c50e06a` da `master` (push normal) e tag anotada **`v0.2.0-rc41`** em `c50e06a`. Run da tag `52200205436`: os 4 jobs **success**. Release (pré-lançamento, canal `rc`): https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc41
- **Artefatos (7):** `Orbita-Setup-0.2.0-rc41.exe`, `Orbita-0.2.0-rc41-arm64.dmg`, `Orbita-0.2.0-rc41-intel.dmg`, `install-windows.ps1`, `install-mac.sh`, `latest.json`, `latest.json.sig`.

| Arquivo | Tamanho (bytes) | SHA256 (conferido com o `latest.json`) |
|---|---|---|
| `Orbita-Setup-0.2.0-rc41.exe` | 28 859 005 | `58de4f5ef511acd64093144bb144d39ffcea6eda7973600ce8588f18aa14c2f5` |
| `Orbita-0.2.0-rc41-arm64.dmg` | 32 331 114 | `8fd02efc86b92dba2ac0c89d68138407ee661a2e11a12de6a67d177201396d35` |
| `Orbita-0.2.0-rc41-intel.dmg` | 33 459 646 | `51e5962d0e27a99c394f07a91709bb419eefa8dbfb8bb2042bc966e89644b3fa` |

- **Manifesto:** `cw.updater.verify_signature` valida a assinatura Ed25519 do `latest.json` com a chave pública embutida (versão `0.2.0-rc41`, canal `rc`); um manifesto com 1 byte alterado é recusado (`UpdateError`). Tamanhos e SHA256 dos três instaladores batem com o manifesto. `is_newer("0.2.0-rc41","0.2.0-rc40")` = verdadeiro (inverso falso).
- Não feito (fora da autorização): canal estável, VPS, instalar/reiniciar o Órbita em uso, mover/apagar tags. Instalação real e atualização automática no app instalado: **não verificadas**.

## 6. Não verificado
App instalado, iPhone/PWA reais, Claude real (agente/motor simulados); clique do botão «Enviar ao Brain» contra o servidor real; `p101…p1019_e2e` antigos (só caminho ajustado); instalação real dos instaladores.

## 7. Rollback
- Correção para frente: `git revert -m 1` dos merges `0b8ac7e` (P10.1.36), `cb20be1` (P10.1.35) e/ou `766b978` (P10.1.37) numa nova rc. Tags **nunca** são movidas/apagadas; rc40 e anteriores seguem publicadas.
- **Banco v15 não abre na rc40** (`db_too_new`, sem corromper). Voltar para a rc40 exige, **com o Órbita fechado**, restaurar `orbita_brain/backups/pre-migracao/brain-v14-*.sqlite3` sobre o banco do Brain; o que foi gravado depois da atualização (incl. «Resultados recebidos») se perde no banco restaurado. A P10.1.36 é só frontend (sem migração) e pode ser revertida isoladamente; reverter a P10.1.35 sozinha **não** baixa o banco (continua v15).
