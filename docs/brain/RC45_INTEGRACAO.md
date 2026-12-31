# rc45 — Integração P10.1.45 (conclusão real) e P10.1.47 (indicador ativo)

Branch `integ/rc45`, criada da `origin/master` `5e2a8f7`.

## 1. Itens
- Merge `--no-ff` `f1f50ee` de `fix/p10.1.47-indicador-ativo` (`a4fe9f9`), que já contém o P10.1.45 (`ae54305`, via `5205fff`). Sem conflitos; as notas foram reunidas em `## 0.2.0-rc45`.
- **P10.1.45:** não concluir nem fechar sessão com trabalho pendente; relatório é a última resposta final; envio com prazo. Ver `P10_1_45_CONCLUSAO_REAL.md`.
- **P10.1.47:** verde = execuções ativas agora (inclui aba trabalhando ou aguardando autorização, mesmo sem prompt); interrompidas em cinza.
- `VERSION` = `0.2.0-rc45` (`f62eadd`); `static/index.html` por rebuild (`68d97f9`).
- `f4ee96f`: ajuste de teste. O `p10-1-36` ainda esperava um só Brain com verde; a asserção passou a conferir os valores (ativas, interrompidas e relatórios). Nenhum código do produto mudou.

## 2. Validação (em `f4ee96f`; a suíte Python rodou em `68d97f9`, antes do ajuste de teste E2E)
| Item | Resultado |
|---|---|
| pytest `test_*.py`, arquivo a arquivo (97 arquivos) | **2410 passed, 5 skipped, 0 failed** (inclui `test_p10_1_45_conclusao_real.py`, 18) |
| Node `node --test` | 91/91 |
| Lint + build (`npm ci`, `npm run build`) | OK |
| E2E P10.1.45 / P10.1.47 (390×844 e 1280 px) | 26 / 10 OK |
| Aceites P10.1.33 / P10.1.35 | 23 / 30 OK |
| E2E p45 / 25 / 32 / 33 / 35 / 36 / 37 / 38 | 202 / 64 / 61 / 41 / 103 / 171 / 8 / 22 OK |
| E2E 40 / 41 / 42 / 44 / 46 | 43 / 38 / 96 / 58 / 18 OK |
| `p10-1-26` (conhecida) | falha: `#entry` oculto |
| `scripts/p10112_e2e.py` (conhecida) | 31 OK, 1 FAIL ('Processo concluído') e etapa 6 (`ob-pcard-exec`) |

## 3. Schema v17, migração e rollback (banco sintético)
Colunas `prompt_runs.pending_task` e `report_updated_at`, tabela `report_versions`.
1. Dados gerados pela rc44 (`5e2a8f7`, motor simulado): v16 (1 conversa, 4 mensagens, 1 memória, 4 prompts, 1 execução).
2. rc45 abriu a interface sem erro de página, migrou para v17 (`integrity_check` ok, dados preservados) e criou `backups/pre-migracao/brain-v16-*` com o conteúdo anterior.
3. A rc44 recusa o banco v17 (`db_too_new`).
4. Restaurado o backup: a rc44 abriu, gravou e o banco ficou v16 íntegro.

**Para voltar:** com o Órbita fechado, instalar a rc44, apagar `brain.sqlite3-wal`/`-shm` e copiar o backup sobre `orbita_brain/brain.sqlite3`. O que foi registrado no Brain depois da atualização se perde. Tags nunca são movidas/apagadas.

## 4. CI e publicação
- Dry-run `52871213521` em `f4ee96f`: `windows`, `mac (arm64)` e `mac (intel)` **success**.
- Fast-forward `5e2a8f7..f4ee96f` da `master` e tag anotada **`v0.2.0-rc45`** em `f4ee96f`. Run da tag `52875471582`: três builds e `release` **success**. Pré-lançamento, canal `rc`: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc45
- **Artefatos (7):** três instaladores, `install-windows.ps1`, `install-mac.sh`, `latest.json`, `latest.json.sig`.

| Arquivo | Tamanho (bytes) | SHA256 (conferido com o `latest.json`) |
|---|---|---|
| `Orbita-Setup-0.2.0-rc45.exe` | 28 921 001 | `910f4f0591067bdd672f1d9da98aa3a71cecf5a438b24b4b8124011a266104b4` |
| `Orbita-0.2.0-rc45-arm64.dmg` | 32 379 174 | `7e5ff2456a57afe08c9ebcd6ce06a0bd1a7b59667fed3144a3062f1d6f5adfd0` |
| `Orbita-0.2.0-rc45-intel.dmg` | 33 526 529 | `e98604d23563e89489323d4215bc96725d471446e3f07b3688461de2e00203cb` |

- **Manifesto:** assinatura Ed25519 válida; adulterado é recusado. `is_newer("0.2.0-rc45","0.2.0-rc44")` verdadeiro (inverso falso).

## 5. Varredura do pacote publicado
- Exe descompactado sem ser executado: 236/236 arquivos conferidos pelo SHA256 interno. Dmgs abertos com 7-Zip (links simbólicos não recriados).
- Padrões e nomes proibidos de `build/scan_secrets.py`, extensões de chave/certificado/banco/log, PYZ e zips: **nenhum achado**. Nenhum valor secreto desta máquina foi lido.

## 6. Limitações conhecidas
- Servidor de desenvolvimento deixado em segundo plano mantém a execução em "Aguardando" até ser parado.
- Processo solto com `&`/`nohup` e agendamentos do próprio CLI não são detectados.

## 7. Não verificado
Claude real, app instalado, iPhone/PWA reais, instalação e atualização automática para a rc45, migração de um banco real. Canal estável e VPS não foram tocados.
