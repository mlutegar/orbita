# rc42 — Integração P10.1.38 (ordenação da lista de Brains)

Branch `integ/rc42`, criada da `origin/master` `777d52f` (rc41 + docs; tag `v0.2.0-rc41` = `c50e06a`, ancestral da master). Ponta conferida: `feat/p10.1.38-ordem-brains` = `d40cf6c`.

## 1. Merge
- `git merge --no-ff feat/p10.1.38-ordem-brains` → `34f3347` (sem conflitos).
- `fca82b0`: `VERSION` = `0.2.0-rc42`, `CHANGELOG.md` (linha solta do P10.1.38 virou a seção única `## 0.2.0-rc42`), rebuild de `static/index.html` (bundle `index-BxGA04wl.js`, conferido com `static/assets`).
- `3c979e9`: `test_p10_1_38_last_used.py` (lacuna da entrega: nenhum teste Python havia rodado).
- `007587e`: `scripts/rc41_migration_check.py` passa a usar `**NOWIN` (o `test_p34` acusava `subprocess.run` sem `CREATE_NO_WINDOW` nesse script, que entrou na master depois da última suíte da rc41). Só teste/script; nenhum código do produto.
- Sem migração: `SCHEMA_VERSION` continua 15.

## 2. Validação
| Item | Resultado |
|---|---|
| pytest `test_*.py` (onboarding à parte), `static/assets` buildado | 2243 passed, 5 skipped, **2 failed** → ver abaixo |
| `test_p34::test_no_subprocess_call_without_no_window` | falha **real e anterior** (master `777d52f`); corrigida em `007587e`; 16 passed |
| `test_p10_1_12_2_performance::test_consulta_de_modelos_nao_trava_o_event_loop` | instável sob carga da suíte (1,32 s > 0,25 s); isolado: **passed** (2 execuções) |
| `test_p10_1_4_onboarding.py` | **34 passed** em 158 s |
| `test_p10_1_38_last_used.py` (novo, HTTP real `/api/obrain/config`) | **2 passed**: campo presente; valor = `conversations.updated_at`; Brain sem conversa → `null`; isolamento entre projetos |
| Node `node --test` | **83/83** |
| Lint + build (`npm ci`, `npm run build`) | OK |
| E2E P10.1.38 | 22 OK / 0 falhas (desktop + 390×844) |
| E2E P10.1.36 | 171 OK / 0 |
| E2E P10.1.37 (composer fixo, abre no fim) | 8 OK / 0, tema escuro e claro |
| E2E P10.1.35 (Enviar ao Brain) | 103 OK / 0 |
E2E em Chromium, API mockada, dados sintéticos.

## 3. Não verificado
App instalado, iPhone/PWA reais, Claude real, atualização automática no app instalado.

## 4. Rollback
`git revert -m 1 34f3347` numa nova rc. Sem migração nova: o banco continua na v15 (o rollback não mexe nele). Tags nunca são movidas/apagadas.

## 5. CI e publicação
- **Dry-run oficial** (`gh workflow run release.yml --ref integ/rc42`, commit exato `05121b9`), run `52306169429`: `windows`, `mac (arm64)` e `mac (x86_64, intel)` **success** na primeira execução; `release` *skipped* (esperado). O passo Homebrew do Intel (corrigido antes da rc41) terminou sozinho: **sem reexecução e sem commit `ci:`**.
- **Publicação:** fast-forward `777d52f..05121b9` da `master` (push normal) e tag anotada **`v0.2.0-rc42`** em `05121b9`. Run da tag `52311071715`: 4 jobs **success**. Pré-lançamento, canal `rc`: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc42
- **Artefatos (7):** `Orbita-Setup-0.2.0-rc42.exe`, `Orbita-0.2.0-rc42-arm64.dmg`, `Orbita-0.2.0-rc42-intel.dmg`, `install-windows.ps1`, `install-mac.sh`, `latest.json`, `latest.json.sig`.

| Arquivo | Tamanho (bytes) | SHA256 (conferido com o `latest.json`) |
|---|---|---|
| `Orbita-Setup-0.2.0-rc42.exe` | 28 864 531 | `96859554ba6646daf849822edaa9f5fc4aea6be1d29db2c0a9a994463ecdd5d4` |
| `Orbita-0.2.0-rc42-arm64.dmg` | 32 324 091 | `827621d8d4705c151e9986f80bb2266889ce481a4de3a70d55b937c6cf050dee` |
| `Orbita-0.2.0-rc42-intel.dmg` | 33 459 821 | `fc458c99ac8d1e1086d090b95df4505be195da38656406c2fc6d13329a1b5750` |

- **Manifesto:** `cw.updater.verify_signature` valida a assinatura Ed25519 do `latest.json` (versão `0.2.0-rc42`, canal `rc`); manifesto com 1 byte alterado é recusado (`UpdateError`). Tamanhos e SHA256 batem. `is_newer("0.2.0-rc42","0.2.0-rc41")` verdadeiro (inverso falso).
- Fora da autorização e não feito: canal estável, VPS, instalar/reiniciar o Órbita em uso, mover/apagar tags. Instalação real e atualização automática: **não verificadas**.
