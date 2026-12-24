# P10.1.26 — Registro da publicação 0.2.0-rc36 (canal Teste)

- **Commit do código:** `6701dd4` (branch `feat/p10.1.26-estabilidade`, integrado na `master` por fast-forward, sem force push). **Tag anotada:** `v0.2.0-rc36` (pré-lançamento).
- **Release:** https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc36 · pipeline da tag `51650566616` (windows, mac arm64, mac intel, release: todos `success`). **Dry-run oficial** no commit exato: `51645863786` (3 jobs `success`).
- **Artefatos (conferidos contra o `latest.json`; tamanho e SHA256 do `.exe` recalculados localmente; assinatura Ed25519 do manifesto verificada com `cw.updater.verify_signature`: OK):**

| Arquivo | Tamanho | SHA256 |
|---|---|---|
| `Orbita-Setup-0.2.0-rc36.exe` | 28 711 838 | `fbe58e2eb1c2691c794462a5fdfda6e863db7d2a46d791740e516fd0e2b93fcb` |
| `Orbita-0.2.0-rc36-arm64.dmg` | 32 164 533 | `89a0517386b7e268c3e4f337fe69ba95b1a874dd1d2e2a813b9ac78750da027d` |
| `Orbita-0.2.0-rc36-intel.dmg` | 33 311 215 | `3070c3c9e96678c4935c55dc1fe46e0fb32c8453f96a23133f7ee4cf86db6c14` |

- **Validação antes de publicar:** `test_p10_1_26_envio.py` 14/14; suíte completa 2018 passed / 5 skipped (os 2 de `test_p48` falharam só porque o `VERSION` foi editado durante a execução; passam isolados, 22/22); lint+build do frontend OK; E2E de navegador (Playwright, desktop+mobile) sem falhas e sem erros de página.
- **Medição (executor simulado, sem Claude real):** aba livre com 6 abas ocupadas e 20 envios simultâneos: ack 20 envios em 9 ms; todos concluídos em 144 ms. Antes da correção a latência da aba livre já era essa (a trava é por aba): o defeito não era lentidão, e sim estado preso (R3–R6 em `ORBITA_PROMPT_CONTROL.md`).
- **Rollback:** a rc35 continua publicada; não há migration (v12) nem dado alterado. Sem instalação automática; o app instalado não foi tocado.
- **Homologação pendente (manual, exige Claude real e autorização):** ver `ORBITA_PROMPT_CONTROL.md` (P10.1.26).
