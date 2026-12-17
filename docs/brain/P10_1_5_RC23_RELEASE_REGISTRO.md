# P10.1.5 — Registro da publicação da rc23 (pós-publicação)

- Commit integrado na master (fast-forward) e commit da tag `v0.2.0-rc23`: `471d3d7c9a66e2b1105fe465706220d2c722ecea` (tag anotada; `^{}` confere).
- Testes reexecutados no candidato final: suíte Python **1634 passaram, 3 skips, 0 falhas**; build do frontend OK; E2E do Brain (P10.1, P10.1.1, P10.1.4) sem falhas. Consultados (não reexecutados): soak de 61 min, P1.4 com janelas reais 49/49.
- Dry-run no commit exato (run `50167194926`, sem `release_tag`): windows ✔ mac arm64 ✔ mac x86_64 ✔, `release` skipped.
- Release (push da tag, run `50172445265`): windows ✔ mac arm64 ✔ mac x86_64 ✔ release ✔. Pré-lançamento, não rascunho, canal `rc`.
- URL: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc23

| Arquivo | Tamanho | SHA256 |
|---|---|---|
| Orbita-Setup-0.2.0-rc23.exe | 27 284 064 | a0367e9db0369a5da7c002eb38bdf135531016e3d3ad9cbe40e290d716d3cf05 |
| Orbita-0.2.0-rc23-arm64.dmg | 30 499 358 | 995423becf0a5549287f04730c7e276b4fef2be4927bfc03fe1b62896f4d0d51 |
| Orbita-0.2.0-rc23-intel.dmg | 31 619 943 | 90f38e8dc125da81432ac863595fc0661f398b53ff69c8269cf376346fc896bf |

Também: `latest.json`, `latest.json.sig`, `install-mac.sh`, `install-windows.ps1`.
Verificação local: assinatura ed25519 do `latest.json` conferida com `cw.updater.load_manifest` (chave pública embutida) e tamanho/SHA256 dos três instaladores conferidos com `verify_download` sobre os arquivos baixados. As notas do Release agora incluem as melhorias do Brain (a rc22 só trazia a P1.4).
Não testado: instalação/execução dos instaladores, atualização real, GitHub real, macOS real.
