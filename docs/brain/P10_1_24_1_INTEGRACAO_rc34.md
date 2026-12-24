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
