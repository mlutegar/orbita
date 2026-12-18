# P10.1.11 (1ª entrega) — Publicação da rc26 (canal Teste)

Consolida **P10.1.9** (ZIP no Brain, antes "rc25") e **P10.1.10** (experiência, memória/prompts automáticos, instruções em 4 níveis) na versão `0.2.0-rc26`. A rc25 **não** foi publicada: todas as suas funcionalidades estão na rc26 (as notas da release citam o ZIP).

## 1. Estado encontrado
* Diretório `C:\Users\mlute\gerenciar_claude_no_iphone` · remote `https://github.com/mlutegar/orbita.git` · branch `p10.1.10-brain-experience` @`a212eb5` · working tree limpo (só `updater.log.1` sem versionar) · `master` = `origin/master` = `6c05b33` (rc24) · tags até `v0.2.0-rc24` · sem worktrees extras · `VERSION` = `0.2.0-rc26`.
* `git fetch origin --prune --tags` sem novidades. **Ancestralidade (linear):** `master 6c05b33` → … → `p10.1.9 26dcd0e` → … → `p10.1.10 a212eb5` (8 commits à frente da master). `git merge-base --is-ancestor` confirma: P10.1.9 ⊂ P10.1.10 e master ⊂ P10.1.10. Os hashes relatados (`26dcd0e`, `a212eb5`) continuavam corretos.
* Publicada: **rc24**. rc25 (branch P10.1.9) e rc26 eram candidatas, nunca publicadas.

## 2. Migrações v5 → v6 → v7
Testadas (`test_p10_1_8_migration.py`, `test_p10_1_9_zip.py`, `test_p10_1_10_experience.py`): cópia consistente prévia, atomicidade, reabertura idempotente, banco novo recusado por versão antiga (`db_too_new`). **Atualização direta da versão publicada (rc24) para a candidata**, validada com o **código real da rc24** (`git archive v0.2.0-rc24`): banco criado pela rc24 (v5) → aberto pelo código da rc26 → v7, 5/5 mensagens preservadas, `integrity_check` ok, backup `brain-v5-…` com 5 mensagens e v5 (`p10-1-11-evidencias/migracao_rc24_real.txt`).

## 3. Falha intermitente do atualizador remoto (investigação)
Teste `test_p3_4_remote_update.py::test_falha_local_descongela` (instalador local adulterado → operação deve virar `FAILED` e descongelar). O código de produção (`cw/remote_update.py`) **não mudou** entre a master e a candidata. O teste espera até 12 s por uma thread em segundo plano (`orbita-local-update`); sob carga (suíte completa em paralelo com E2E/soak) a thread pode demorar mais. Não consegui reproduzir a falha: 11/11 execuções isoladas na branch e 5/5 na base antes; 3/3 e a suíte completa passaram agora. **Conclusão (inferida pelo código e pela intermitência só sob carga):** corrida de temporização do teste, não regressão de produto. Correção: espera de 12 s → 40 s (commit `7b47adc`). Outra intermitência **pré-existente, sem relação com o Brain**, apareceu na suíte completa: `test_p1_2_1.py::test_force_kill_so_orfaos_nao_derruba_a_raiz` (árvore de processos no Windows/venv); reproduzida **na rc24 publicada (3 falhas em 6 execuções)** e com o código de processos intocado → registrada como pendência, não bloqueia a release.

## 4. Testes no candidato
Suíte completa (`python -m pytest -q --ignore=test_register_api.py --ignore=test_register_simple.py`, Python 3.12, Windows): **1780 passed, 3 skipped, 1 failed** (a pré-existente acima, que passa isoladamente na maior parte das execuções) em 7 min 56 s — `p10-1-11-evidencias/suite_rc26_candidata.txt`. E2E, lint/build e soak de 60 min do P10.1.10 permanecem válidos (código idêntico; só mudaram o teste acima e o CHANGELOG).

## 5. Dry-run e publicação
* Dry-run oficial no commit exato `6cabb4a` (`release.yml`, `release_tag` vazio): run `50369676881` — windows, mac arm64, mac Intel **success**; `release` **skipped**.
* Integração: `master` fast-forward `6c05b33 → 6cabb4a3846f5e3ef759a2c5cc5bfd5b0068bcee` (sem force push). Tag anotada **`v0.2.0-rc26`** → `6cabb4a`. Tags anteriores intocadas.
* Pipeline da tag: run `50375019989` — windows, mac arm64, mac Intel e `release` **success**. Release: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc26 (**pré-lançamento**, não rascunho).

| Arquivo | Bytes | SHA256 |
|---|---|---|
| `Orbita-Setup-0.2.0-rc26.exe` | 27.413.617 | `e2f8b993785120975cf83f59ca1268bce1efae310e3eda50132d621685a9971b` |
| `Orbita-0.2.0-rc26-arm64.dmg` | 30.650.770 | `46363c53dacff3967f447e143a8c07ae6cddd0eaa3d0ec3cd20682046aa7c3d3` |
| `Orbita-0.2.0-rc26-intel.dmg` | 31.769.414 | `4ae99c52470b9e04ab3387d5a365deb13104669c35497652e0a10f9eef1d58c3` |

`latest.json` (schema 1, `0.2.0-rc26`, canal `rc`, 3 arquivos) + `latest.json.sig` (88 bytes). Verificado (`rc26_verificacao_release.txt`): tamanhos e SHA256 dos arquivos baixados do Release batem com o manifesto; assinatura **Ed25519 válida** com a chave pública embutida no atualizador; manifesto adulterado recusado; `is_newer(rc26, rc24)` verdadeiro. Também publicados `install-windows.ps1` e `install-mac.sh`. Notas geradas do CHANGELOG (incluem ZIP, memória/prompts automáticos, instruções em 4 níveis, conversa e migração v5→v7).
* **Nada foi instalado nem atualizado automaticamente**; app instalado, sessões, VPS e infraestrutura externa não foram tocados.

## 6. Rollback
O banco migra v5 → v7 com cópia automática em `<DATA_DIR>/orbita_brain/backups/pre-migracao/brain-v5-AAAAMMDD-HHMMSS.sqlite3`. A rc24 **não abre** banco v7 (`db_too_new`). Para voltar: encerrar o Órbita; `python scripts/p1018_rollback_db.py --data <pasta orbita_brain> --backup brain-v5-….sqlite3 --apply` (preserva cópia integral dos dados novos em `orbita_brain.preservado-…`; o que foi criado depois da atualização deixa de aparecer no histórico ativo); reinstalar a rc24. Sem `--backup` o script usa o backup MAIS ANTIGO — informe o `brain-v5-…`. Tags publicadas nunca são movidas/apagadas.

## 7. Limitações
Homologação do instalador em máquina real (instalar/atualizar pelo canal Teste/abrir) e em macOS não feita (só CI: build, empacotamento, varredura, selftest do runtime).
