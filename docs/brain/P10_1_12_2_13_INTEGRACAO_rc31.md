# P10.1.12.2 + P10.1.13 + P10.1.13.1 — Integração e publicação (rc31, canal Teste)

## Estado
| Item | Situação |
|---|---|
| P10.1.12.2 desempenho/paginação | implementado, testado, **integrado** (trilha recuperada de worktree sem commit; ver abaixo) |
| P10.1.13 / P10.1.13.1 ditado (Brain + abas) | implementado, testado, **integrado**; Whisper real homologado em dev **e no executável empacotado** (HTTP + interface, voz sintética) |
| Whisper no app instalado | exige Python com `openai-whisper`+`torch`+modelo `base` e configuração do caminho (ver `P10_1_13_AUDIO.md` §10) |
| P10.1.13.2 (instalação automática do Whisper) | **futuro, não implementado** |
| iPhone/Safari, macOS/WKWebView, Tailscale físico, fala humana real, instalador em máquina limpa | **pendentes** (não simulados) |

## Git
Base `a4aa6b3` (rc30, master). Worktree de integração `C:\Users\mlute\orbita-wt-integracao`, branch `p10.1.13-integracao`. Trilha A estava **sem commit** em `orbita-wt-performance` (branch ainda em `a4aa6b3`; agente sem atividade por > 1 h após o soak de 60 min): os 9 arquivos modificados + novos foram copiados (sem tocar o worktree original) e commitados como `85ca927`. Trilha B (`16dc42c`, `85bf0c0`) integrada por merge sem conflitos (`9fb3b8c`). Depois: Whisper externo (`a314cb6`) e VERSION/CHANGELOG (`5701572`). Worktrees originais e stash preservados.

## Testes (commit integrado)
* Python completa: **1923 passed, 4 skipped, 0 failed** (11 min). Lint+build do frontend ok; 19 arquivos de teste node ok.
* E2E: paginação/flush (A) **tudo OK**; execução integrada **OK**; reanálise **OK**; voz Brain/abas (118 verificações) **0 falhas**; interface no executável empacotado **0 falhas**.
* Soak 60 min (A) e 5 min (integrado): ver `P10_1_12_2_PERFORMANCE.md` §6.
* `test_falha_local_descongela` (351 vs 350 bytes): **histórico/instável**, também na master (falhou 1 de 4 execuções isoladas na base; 1 de 3 no integrado; passou na suíte completa). Não é regressão; depende do tamanho do instalador gerado no teste. Impacto no atualizador real: nenhum observado (outros 7 testes do atualizador, incl. auxiliar real, passam).
* Não executado: E2E `p1016_e2e` (anexos, cobertos pela suíte), soak de 60 min no commit integrado (código crítico da A inalterado pela B), soak HTTP do perfil representativo.

## Banco, backup, rollback
Sem migration: esquema continua **v10**. Rollback: reinstalar a rc30 (abre o banco normalmente) ou reverter os commits; `voice.json` pode ser apagado; `engine: off` desliga o ditado.

## Pendências/riscos
2 erros HTTP no soak de 60 min (1 sonda de subida; 1 `sim_text` do simulador não classificado); `flush_transcripts` com `fsync` no event loop (225 ms) continua pendente (trilha própria); modelo Whisper recarregado a cada transcrição no app empacotado.

Publicação: preenchida abaixo após o pipeline.

## Publicação (canal Teste)
* Tag anotada `v0.2.0-rc31` → commit `dd5be8f72fc483ec95aad038d641d5f844c023f2` (master, fast-forward sobre `a4aa6b3`, push normal). Tag rc30 intacta.
* Dry-run oficial (run 50889375625, commit exato): Windows ok, Mac ARM ok, Mac Intel falhou 1× por DNS do runner (`files.pythonhosted.org`, etapa Homebrew) e passou ao reexecutar só o job falho.
* Pipeline da tag (run 50897223712): windows, mac arm64, mac intel e release **success**.
* Release (pré-lançamento): https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc31
* SHA256/tamanho conferidos contra `latest.json`: `Orbita-Setup-0.2.0-rc31.exe` 27.551.564 B `a3c45334bea8df1f9bb9e4414af3ab25061f4fc3f8847a718c334833f1a195cd`; `Orbita-0.2.0-rc31-arm64.dmg` 30.783.602 B `97ab4e0e5f60c0f261ef21ec8bcd4d044a17374b547b378c5ef80813cbba0881`; `Orbita-0.2.0-rc31-intel.dmg` 31.907.879 B `8b953ab50f4817175305fafbb539017823524a002c28c25bfbf63a1c97afb0b7`.
* Assinatura Ed25519 do manifesto válida (`cw.updater.verify_signature`/`load_manifest`); manifesto com versão ou SHA adulterados é rejeitado; `is_newer(rc31, rc30)` verdadeiro. Canal `rc`.
* Rollback: reinstalar a rc30 (banco v10 compatível, sem migration).
* O `Orbita-Setup` da release é o do CI; o `.exe` local testado (27.324.461 B) é um build local equivalente. Instalação real do rc31 em máquina limpa/atualização pelo app **não foi feita** (instância em uso preservada).
