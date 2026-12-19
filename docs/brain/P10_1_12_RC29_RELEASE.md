# Publicação rc29 (P10.1.12) — canal Teste

- Commit integrado e publicado: `eb28fed6463b26e698f69f28785507e0889d4bec` (branch `p10.1.12-brain-execution-loop`; master avançou por fast-forward `dc6ad09 → eb28fed`, sem force push).
- Dry-run oficial (workflow_dispatch no commit exato): run `50548756047`, success (windows, mac arm64, mac intel; job `release` ignorado como esperado).
- Tag nova `v0.2.0-rc29` → `eb28fed`; pipeline da tag: run `50550913761`, success. Pré-lançamento: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc29
- SHA256 (conferidos contra os arquivos baixados e contra `latest.json`):
  - `Orbita-Setup-0.2.0-rc29.exe` `02f8ea424c513e1bebb1025bbb803166a497faadf2f3cea07dbd2f179fae1936`
  - `Orbita-0.2.0-rc29-arm64.dmg` `5315e09a65e12891e1c24edf7a63b8ab84a63074e61f2dd5b930ff2e878415f0`
  - `Orbita-0.2.0-rc29-intel.dmg` `61b3474f7ddc23e52d2a64c84838f3e4f45f45f35ac036611756cf82ff71cac2`
- `latest.json` (canal `rc`, 0.2.0-rc29): assinatura Ed25519 válida (`cw.updater.load_manifest`); manifesto adulterado recusado; `is_newer(rc29, rc28)` verdadeiro, inverso falso.
- Nada foi instalado nem reiniciado; sem VPS. Atualização: Configurações → Atualizações → canal Teste.
- Rollback: reinstalar a rc28 e restaurar `backups/pre-migracao/brain-v7-*.sqlite3` (a rc28 recusa banco v8); preservar antes o banco v8. Tags nunca movidas.
- Ressalva: 1 teste de processos do Windows (`test_force_kill_so_orfaos…`) falha de forma intermitente na suíte completa e passa isolado; não relacionado a esta entrega.
