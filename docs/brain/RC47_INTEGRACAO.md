# rc47 — Integração P10.1.51 (Início/E2E), P10.1.52 (continuações) e P10.1.53 (indicadores simples)

Branch `integ/rc47`, criada da `origin/master` `17069d4`.

## 1. Itens
| Merge (`--no-ff`) | Branch | Conteúdo |
|---|---|---|
| `995634b` | `fix/p10.1.51-inicio-emoji-e2e` (`cff23e6`) | Aba com emoji no nome aparece com ícone no Início e na barra; E2E `p3-3`, `p40` e `p41` atualizados |
| `8d04fe9` | `fix/p10.1.52-continuacao-ajustes` (`64fad84`) | «Reabrir aba e enviar» num toque; «Dispensar»/«Restaurar» sincronizados no servidor |
| `554528b` | `feat/p10.1.53-indicadores-simples` (`d297dad`) | Só abas abertas e prompts não executados; saem as contagens de execuções |

- Conflitos: só `CHANGELOG.md` (notas reunidas em `## 0.2.0-rc47`). `PendingStrip.jsx` foi mesclado automaticamente, com as duas mudanças.
- `f92708e` VERSION/CHANGELOG · `f0ae83d` rebuild do `static/index.html`.
- Sem migração: o schema do Brain continua **v17**.

## 2. Validação (em `f0ae83d`)
| Item | Resultado |
|---|---|
| pytest `test_*.py`, arquivo a arquivo (100 arquivos) | 2420 passed, 5 skipped, 1 failed (teste de tempo, abaixo); inclui a proteção do `fu_dismissed` (`test_p10_1_52_continuacoes.py`) |
| Node `node --test` | 91/91 (`src/`) + 1/1 (`tts_controller`) |
| Lint + build (`npm ci` próprio) | OK |
| E2E `p3-3` / `p40` / `p41` (P10.1.51) | 170 / 99 / 162 OK, **passam** |
| E2E P10.1.46 com os casos do P10.1.52 | 30 OK |
| E2E P10.1.53 | 18 OK |
| E2E `p10-1-25` / `36` / `38` / `40` / `41` / `47` | 64 / 171 / 22 / 43 / 38 / 8 OK |
| E2E P10.1.45 (`scripts/p10145_e2e.py`) | 26/26 |

### Falhas conhecidas (não corrigidas)
- `p10-1-26`: `#entry` oculto.
- `scripts/p10112_e2e.py`: 31 OK, 1 FAIL («Processo concluído») e `ob-pcard-exec`.

### `test_consulta_de_modelos_nao_trava_o_event_loop` (instável por tempo)
Mede o atraso do event loop contra o limite de 0,25 s. Falhou na suíte e em várias repetições. Comparação alternada, só esse teste, mesma máquina: **rc46 falhou 7 de 8, rc47 falhou 5 de 8**, com atrasos de 0,25 a 0,34 s. Não é regressão da rc47. Na publicação a falha tinha sido tratada como a instabilidade já registrada na rc46; a comparação foi feita depois da tag. O limite precisa ser revisto.

### Disco cheio durante as repetições
Depois da publicação, o `C:` desta máquina chegou a **0 bytes livres**, e repetições do mesmo arquivo de teste passaram a falhar com `database or disk is full` e `WinError 112`. Removidos os temporários desta integração (245 MB), essas falhas não voltaram em 6 rodadas. A causa do disco cheio não foi investigada.

## 3. Limitações do P10.1.53
- Os pendentes aparecem na lista só para Brains já abertos na tela.
- Fora da aba Conversa o número pode ficar defasado.

## 4. Dívida: `ignore_bg`
Continua como na rc46: a escolha «Não esperar esta tarefa» é gravada no `changelog` (`entity='prompt_run'`, `action='ignore_bg'`). Limpar o `changelog` apagaria a escolha. Mover para coluna ou tabela própria na próxima migração.

## 5. CI e publicação
- Dry-run `53336768640` em `f0ae83d`: `windows`, `mac (arm64)` e `mac (intel)` **success**.
- Fast-forward `17069d4..f0ae83d` da `master` e tag anotada **`v0.2.0-rc47`** em `f0ae83d`. Run da tag `53341914395`: três builds e `release` **success**. Pré-lançamento, canal `rc`: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc47
- **Artefatos (7):** três instaladores, `install-windows.ps1`, `install-mac.sh`, `latest.json`, `latest.json.sig`.

| Arquivo | Tamanho (bytes) | SHA256 (conferido com o `latest.json`) |
|---|---|---|
| `Orbita-0.2.0-rc47-arm64.dmg` | 32 391 576 | `11f9834bec4338df629941863c874b50309451cfcab17086311a68a5450289b3` |
| `Orbita-0.2.0-rc47-intel.dmg` | 33 528 138 | `a629fa063fe7a2ecd34b683c743edf439e487a3a86b8a05293cfcf6b65e25319` |
| `Orbita-Setup-0.2.0-rc47.exe` | 28 931 959 | `dc691a0a88c1e6251567dc486c1e307980bb9a869da186b10108c057127bfff5` |

- **Manifesto:** assinatura Ed25519 válida; adulterado é recusado. `is_newer("0.2.0-rc47","0.2.0-rc46")` verdadeiro (inverso falso).

## 6. Varredura do pacote
- **CI (run da tag):** `build/scan_secrets.py` com 0 valores locais carregados: Windows 236 arquivos, arm64 271, Intel 273. Nenhum achado.
- **Local, só padrões e nomes:** `.dmg` abertos com 7-Zip (links simbólicos não recriados), 310 e 312 arquivos, mais os zips e o PYZ embutido (1431 módulos cada). Nenhum achado.
- **`.exe` publicado:** não foi descompactado (sem extrator de Inno Setup aqui); vale a varredura do CI antes do empacotamento.
- Nenhum valor secreto desta máquina foi lido.

## 7. Rollback
Sem migração (v17 nas duas): com o Órbita fechado, reinstalar a rc46. A volta rc47 → rc46 não foi ensaiada. Tags nunca são movidas/apagadas.

## 8. Não verificado
Claude real, app instalado, iPhone/PWA reais, instalação e atualização automática para a rc47. Canal estável e VPS não foram tocados.
