# P10.1.24.1 — Integração P10.1.20 + P10.1.24 (rc34)

## O que entrou
- P10.1.20: `cw/obrain/followup.py`, rotas `followups` e `followups/lookup`, `FollowupCard`/`followupState`, bloco `orbita-continuacao`, `tab_state` em `claude_web.py`.
- P10.1.24: `closed_at`/`closed_reason`, rotas `prompts/runs/close` e `prompts/runs/reopen`, `PromptCentral`, `PromptLifecycle`, estados do ciclo de vida em `execState.js`.
- Fora do commit (outras demandas): `cw/porta.py`, `cw/lifecycle.py`, `test_p38.py`, `test_porta.py`, trecho de porta de `claude_web.py`, `static/` gerado.

## Banco e rollback
- v10→v11→v12 e v11→v12 validadas em bancos temporários sintéticos (execução com relatório, prompt, conversa): dados idênticos antes/depois, `integrity_check` ok, `kind='exec'` nas execuções antigas, `closed_at` nulo.
- Antes de migrar, o app grava uma cópia consistente em `<dados>/orbita_brain/backups/pre-migracao/brain-v<N>-<data>.sqlite3` (verificado: cópia da v10 com a execução intacta).
- **Rollback para a rc33**: feche o Órbita, copie o backup `brain-v10-*.sqlite3` sobre `orbita_brain/brain.sqlite3` (o app antigo recusa banco mais novo: `db_too_new`), instale o instalador da rc33 e abra. Dados criados depois da migração (continuidades, encerramentos) ficam só no banco v12 guardado à parte. Alternativa sem perda: manter a rc34 (as colunas novas são aditivas).

## Validação
- pytest (Python 3.12, `.venv-orbita`): 153 testes (continuidade, migrations, recuperação, execução, integração, Brain, unificado, experiência) + regressão adicional; lint e build do frontend; `followupState.test.mjs`.
- Áudio: `test_resample_estereo_44k` falha só por falta de `numpy` no ambiente (`ModuleNotFoundError`; `voice.py` não foi alterado). Com numpy em diretório temporário, 32/32 passam. Ambiente, não regressão.
- E2E real (Playwright, backend real + executor simulado, `scripts/p1012024_e2e.py`): execução → central (relatório recebido) → continuidade (nada enviado sem clique; clique duplo = 1 envio; mesma aba/sessão) → encerrar com execução ativa (confirmação; registrada como cancelada) → continuidade com aba fechada (reabre a mesma sessão, 1 envio) → encerrar sem confirmação → reabrir (sem reexecutar, aba retomada) → isolamento entre projetos → persistência após reiniciar o servidor → mobile 390 px sem rolagem horizontal. Sem soak de 60 min (não há mudança de concorrência que o justifique).
- Limite da validação: executor e Brain simulados; nenhuma IA real.
- Regressão adicional (anexos, zip, acesso, interrupção, persistência, onboarding, voz, TTS, p38): 288 passaram, 2 falharam em `test_p10_1_1_persistent.py` (`test_cancelar_*`: cancelar um `[[SLOW]]` após 1,2 s sem texto parcial) durante a execução longa e concorrente; isoladas e no arquivo inteiro (32/32) passam, e passam na master. Instabilidade de tempo sob carga, não regressão.

## Publicação (2026-12-24) — recuperação do integrador
- Retomada: master era `fa4a666` (rc33); rc34 não existia. Dry-run oficial no commit exato `ff71681` (run 51508340527, tentativa 2): Windows, Mac ARM e Mac Intel passaram (o timeout do Homebrew foi só da 1ª tentativa); job `release` ignorado, como esperado.
- Integração: fast-forward `fa4a666..ff71681` na master, sem force push. Tag anotada `v0.2.0-rc34` em `ff71681`. Pipeline `release` (run 51521120714): 4/4 jobs com sucesso.
- Release (pré-lançamento, canal Teste): https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc34
- SHA256 (conferidos contra o `latest.json`; assinatura Ed25519 válida via `cw.updater.verify_signature`; `is_newer(rc34, rc33)` verdadeiro):
  - `Orbita-Setup-0.2.0-rc34.exe` 28594235 B — `5e5a7d56afcbc81c5512692b98ec1d0fc1daa98f930ae9197c718e6f1e71dcdd`
  - `Orbita-0.2.0-rc34-arm64.dmg` 32035913 B — `f28af919c12205316393f328bad7a2aca556e8cbe4839e32edf58aaf017eb768`
  - `Orbita-0.2.0-rc34-intel.dmg` 33180903 B — `3c13763a88ee3ace8202dfce2b620169d3fadc3db88a67a8c9224ebdc891d32d`
- Reverificação na retomada: `test_p10_1_20_followup.py` + `test_p10_1_8_migration.py` (17 passaram). A base não mudou, então a suíte completa não foi refeita.
- CI na master: `p14-multi-window` falha desde a rc31 (anterior a esta mudança); `runtime-compat` e `install-scripts` passaram.
- **Publicado ≠ homologado.** Pendente de homologação no app instalado (não instalado automaticamente; nenhum Claude real executado): (1) Claude real, (2) retorno automático, (3) análise automática.
- Rollback: ver "Banco e rollback" acima (backup `brain-v10-*` e instalador da rc33). Tags publicadas não se movem; correção = nova rc35.
- Áudio (P10.1.13.2–4): fora desta publicação; retomada separada.
