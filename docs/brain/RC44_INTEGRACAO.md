# rc44 — Integração P10.1.43, P10.1.44 e P10.1.46

Branch `integ/rc44`, criada da `origin/master` `22155a3` (tag `v0.2.0-rc43`).

## 1. Merge (`merge --no-ff`, nesta ordem)
- `fix/p10.1.43-filtro-rotas-antigas` (`4ce5a35`): filtro de segredos e de caminho nas rotas antigas de arquivos.
- `feat/p10.1.44-design-resposta-brain` (`e43e16a`): avatar, «Órbita Brain», data amigável e ações com ícones.
- `feat/p10.1.46-pendentes-continuacao` (`6b75d81`): continuações não enviadas na faixa «Pendentes».
- Conflitos: `CHANGELOG.md` (seção única `## 0.2.0-rc44`) e `obrain.css` (mantidos os dois blocos). `ObrainChat.jsx` e `FollowupCard.jsx` sem conflito.
- `VERSION` = `0.2.0-rc44`; `static/index.html` por rebuild (`29529a6`).
- Sem migração: `SCHEMA_VERSION` continua 16.

## 2. Validação (testes direcionados)
| Item | Resultado |
|---|---|
| `test_p10_1_43_filtro_rotas.py` | 60 passed |
| `test_p10_1_42_arquivos.py` | 83 passed |
| `test_p45.py` / `test_attachments.py` / `test_folders.py` | 73 / 12 / 18 passed |
| Node `pendingState.test.mjs` | 2/2 |
| Lint + build (`npm ci`, `npm run build`) | OK |
| E2E p45 / p10-1-42 / p10-1-37 | sem falhas (202 / 96 / 8 linhas OK) |
| E2E p10-1-44 / p10-1-46 / p10-1-41 | sem falhas (58 / 18 / 38 linhas OK) |
| Smoke (dados sintéticos, porta 8891) | `/api/ping` 200 |

## 3. Não verificado
Suíte completa, app instalado, iPhone/PWA reais, botão Ouvir nas abas, Claude real, instalação e atualização automática para a rc44. Não houve dry-run separado.

## 4. Rollback
Reinstalar a rc43: o banco continua na v16. A reinstalação não foi testada. Voltar à rc43 reabre as rotas antigas sem o filtro do P10.1.43. Tags nunca são movidas/apagadas.

## 5. CI e publicação
- Fast-forward `22155a3..29529a6` da `master` (push normal) e tag anotada **`v0.2.0-rc44`** em `29529a6`. Run da tag `52850401279`: `windows`, `mac (arm64)`, `mac (x86_64, intel)` e `release` **success**. Pré-lançamento, canal `rc`: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc44
- **Artefatos (7):** `Orbita-Setup-0.2.0-rc44.exe`, `Orbita-0.2.0-rc44-arm64.dmg`, `Orbita-0.2.0-rc44-intel.dmg`, `install-windows.ps1`, `install-mac.sh`, `latest.json`, `latest.json.sig`.

| Arquivo | Tamanho (bytes) | SHA256 (conferido com o `latest.json`) |
|---|---|---|
| `Orbita-Setup-0.2.0-rc44.exe` | 28 901 989 | `525e6e618be9698fbf03f1dc34d14c90df62b3d526add89db6932a8a09472ad2` |
| `Orbita-0.2.0-rc44-arm64.dmg` | 32 366 313 | `9157637a3222edb41ff1cc5c1cab6db1aeb6b1439e442a746b9cfe2ab6d2a7cf` |
| `Orbita-0.2.0-rc44-intel.dmg` | 33 507 161 | `f63538a1de3dee72a6d28d337ff2e5d815621aff790a269b91fe363eb70360b2` |

- **Manifesto:** assinatura Ed25519 válida (`cw.updater.load_manifest`); manifesto alterado é recusado. `is_newer("0.2.0-rc44","0.2.0-rc43")` verdadeiro (inverso falso).

## 6. Varredura do pacote publicado (depois da publicação)
- Exe descompactado sem ser executado: 236/236 arquivos conferidos pelo SHA256 interno do instalador. Dmg arm64 e intel abertos com 7-Zip (links simbólicos não recriados).
- Regras de `build/scan_secrets.py` (padrões, nomes proibidos e 41 valores secretos desta máquina), extensões extras de chave/certificado/banco/log e conteúdo comprimido (PYZ e zip): **nenhum achado**.
- Fora da autorização e não feito: canal estável, VPS, instalar/reiniciar o Órbita em uso, mover/apagar tags.
