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
