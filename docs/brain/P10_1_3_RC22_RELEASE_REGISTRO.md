# P10.1.3 — Registro da publicação da rc22 (pós-publicação)

- Commit integrado na master (fast-forward) e commit da tag `v0.2.0-rc22`: `2be3c2648bdf4223d919a5e48bc6bc4d12de7290`.
- Testes no commit final (reexecutados): suíte Python 1600 passaram, 3 skips, 0 falhas; build do frontend OK.
- Dry-run no commit final (master, run `50106008426`): windows ✔ mac arm64 ✔ mac x86_64 ✔, `release` skipped.
- Release (push da tag, run `50114277908`): windows ✔ mac arm64 ✔ mac x86_64 ✔ release ✔. Pré-lançamento, não rascunho, canal `rc`.
- URL: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc22

| Arquivo | Tamanho | SHA256 |
|---|---|---|
| Orbita-Setup-0.2.0-rc22.exe | 27 238 175 | b06e785721bdc1a52e700d47ee0805fb2b52b1746a78e32ee7c09aeeed44ab46 |
| Orbita-0.2.0-rc22-arm64.dmg | 30 447 499 | 7f4141c4ad857dc4954f659ddecde980a01f07e6340cf0c6b51e6e84d2060327 |
| Orbita-0.2.0-rc22-intel.dmg | 31 576 879 | fd3db2389d8cd4e122cbc66ffd1b0d9168c4bce82403e3723fe81b6d5d8bf117 |

Também: `latest.json`, `latest.json.sig`, `install-mac.sh`, `install-windows.ps1`.
Verificação local: assinatura ed25519 do `latest.json` conferida com `cw.updater.load_manifest` (chave pública embutida) e tamanho/SHA256 dos três instaladores conferidos com `verify_download` sobre os arquivos baixados.

Observações: (1) o CHANGELOG tem duas seções `## 0.2.0-rc22` (a antiga da P1.4 e a nova do Brain); as notas do Release e do manifesto usaram só a primeira (P1.4) — cosmético, corrigir na rc23. (2) Instalação em máquina real, execução dos instaladores e atualização real **não** foram testadas: homologação pessoal pendente.
