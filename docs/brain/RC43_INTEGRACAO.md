# rc43 — Integração P10.1.40, P10.1.41 e P10.1.42 (registro retroativo)

Escrito na integração da rc45, só a partir de `git log`, da tag, do `CHANGELOG.md` e do Release. **A integração foi publicada sem testes, por decisão do usuário.**

## Tag
- Tag anotada `v0.2.0-rc43` em `22155a3` (`build: rebuild frontend rc43`), 30/12/2026. Branch `integ/rc43`, sobre a rc42.
- Pré-lançamento (canal Teste): https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc43 · run da tag `52830135318` **success**.

## Itens (merges, nesta ordem)
| Merge | Branch | Conteúdo |
|---|---|---|
| `1f95d19` | `feat/p10.1.40-abas-no-brain` | abas abertas dentro do modo Brain (estado, abrir, fechar) e contador por Brain |
| `08b46c0` | `feat/p10.1.41-faixa-pendentes` | faixa «Pendentes» no topo da conversa (executar, arquivar, excluir) |
| `5a42806` | `feat/p10.1.42-modo-arquivos` | modo Arquivos, somente leitura |

Conflitos registrados nos merges de `p10.1.41` e `p10.1.42`: `CHANGELOG.md`.

## Banco
`SCHEMA_VERSION` **15 → 16** (P10.1.41: `prompts.archived`). Cópia automática em `backups/pre-migracao/` antes; a rc42 não abre o banco v16.

## Pacotes (do `latest.json` do Release)
| Arquivo | Tamanho (bytes) | SHA256 |
|---|---|---|
| `Orbita-Setup-0.2.0-rc43.exe` | 28 892 631 | `432a215ad0f03c486185316cf156fe97c3e628cc3b426fd1feaa1494961680d7` |
| `Orbita-0.2.0-rc43-arm64.dmg` | 32 348 596 | `9ada1bfdb679e448e15645fba8d11b2c063774b013789d97685fcfeb48b98c41` |
| `Orbita-0.2.0-rc43-intel.dmg` | 33 494 629 | `49d1f94689b973c92558e4dfd9dee2d703f28f5b67a54376cf67e639371837c2` |

Conferido neste registro: assinatura do manifesto válida e `is_newer("0.2.0-rc43","0.2.0-rc42")`. Os instaladores da rc43 não foram baixados nem varridos agora, e não há registro de varredura própria.
