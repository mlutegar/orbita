# Publicação rc28 (P10.1.11.1) — canal Teste

- Commit integrado e publicado: `f3c813ea1b31b1ce32beaf3766c54ffa7c554f47` (branch `p10.1.11.1-brain-composer-mobile`; master avançou por fast-forward `f3dc239 → f3c813e`, sem force push).
- Dry-run oficial (workflow_dispatch no commit exato): run `50520294923`, success (windows, mac arm64, mac intel; job `release` ignorado como esperado).
- Tag nova `v0.2.0-rc28` → `f3c813e`; pipeline da tag: run `50522962141`, success. Pré-lançamento: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc28
- SHA256 (conferidos contra os arquivos baixados e contra `latest.json`):
  - `Orbita-Setup-0.2.0-rc28.exe` `7e8d7459595aa2d868bcc71b44aa977d58004451ed2c4864d60b15c15a5b1960`
  - `Orbita-0.2.0-rc28-arm64.dmg` `e47d0a5fd855a184126ee4cc7f203648fb29f8129739974fa38a28aae7aae94f`
  - `Orbita-0.2.0-rc28-intel.dmg` `d07b84957f0edf5f0d7c7f029639ea73ac7e2a99442c861e1843c0324d8989ac`
- `latest.json` (canal `rc`, versão 0.2.0-rc28): assinatura Ed25519 válida com `cw.updater.verify_signature`; manifesto adulterado recusado; `is_newer(rc28, rc27)` verdadeiro.
- Atualização: Configurações → Atualizações → canal Teste → "Buscar atualizações". Nada foi instalado/reiniciado automaticamente; sem VPS.
- Rollback: reinstalar a rc27 (banco v7 inalterado, sem migração). Tags nunca movidas.
