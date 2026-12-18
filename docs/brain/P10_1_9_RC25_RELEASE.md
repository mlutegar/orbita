# P10.1.9 — candidata rc25 (NÃO publicada)

A rc24 já estava publicada (tag `v0.2.0-rc24`, canal Teste); por isso o ZIP vai numa **rc25**. Nenhuma tag existente foi alterada; nenhuma tag, release, merge na master ou atualização da instalação principal foi feita.

## Estado
* Branch `p10.1.9-brain-zip-attachments` (de `master` @`6c05b33`); `VERSION` = `0.2.0-rc25`; `CHANGELOG.md` com a seção `## 0.2.0-rc25`.
* CI da branch (`p1016-brain-attachments`, run `50325954160`): linux-x64, windows-x64, macos-arm64, macos-intel **success** (commit `e1530a2`).
* **Dry-run oficial dos instaladores** (`release.yml` por `workflow_dispatch` na branch, `release_tag` vazio = só artefatos; run `50325969005`, commit `e1530a2`): Windows, macOS ARM, macOS Intel **success**; job `release` não executado (nada publicado).
* Testes locais: 1758 passed / 3 skipped / 0 failed; E2E (desktop e 390 px) todos OK; lint e build ok.

## Plano de publicação (a executar só com autorização)
1. Homologar com **um** pacote ZIP sintético no Claude real (interação autorizada) e em celular/Tailscale/macOS reais, se possível.
2. Se a branch continuar sendo a base: abrir PR → merge na `master` (sem force push) → conferir `VERSION`/`CHANGELOG`.
3. `git tag v0.2.0-rc25 <commit da master> && git push origin v0.2.0-rc25` (tag `-rc`: só Windows, pré-lançamento, canal Teste). Conferir Release: instalador + `latest.json` + `latest.json.sig`.
4. Atualizar a instalação principal pelo canal Teste só depois da homologação.

## Rollback
O Brain migra o banco **v5 → v6** com cópia automática (`<DATA_DIR>/orbita_brain/backups/pre-migracao/brain-v5-AAAAMMDD-HHMMSS.sqlite3`). A rc24 **não abre** banco v6 (`db_too_new`). Para voltar: encerrar o Órbita, `python scripts/p1018_rollback_db.py --data <pasta orbita_brain> --backup brain-v5-….sqlite3 --apply` (preserva cópia integral dos dados novos em `orbita_brain.preservado-…`; o que foi criado após a atualização deixa de aparecer no histórico ativo) e reinstalar a rc24. Sem `--backup`, o script escolhe o backup MAIS ANTIGO (pode ser v3): informe o `brain-v5-…` explicitamente.
