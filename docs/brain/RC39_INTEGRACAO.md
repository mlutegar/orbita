# rc39 — Integração P10.1.27.3 (mensagens) + P10.1.25-A (Home e modos)

Branch `integration/rc39`, criada da `origin/master` `8038101` (rc38 + registro; nenhum commit novo na master durante a integração).

## 1. Commits integrados (merge, não cherry-pick)
| Entrega | Branch | Ponta | Merge |
|---|---|---|---|
| P10.1.27.3 (mensagens v2) | `feat/p10.1.27.3-mensagens-v2` | `c39aef9` | `8ebcfa4` |
| P10.1.25-A (Home e modos) | `feat/p10.1.25-home-modos` | `2a9f7f5` | `ebe6dc0` |
As duas pontas são ancestrais da integração (e, após o fast-forward, da master).

### Conflitos e resolução
- Único merge com conflito: o da P10.1.25-A. Nenhum conflito em código-fonte.
- `VERSION` → `0.2.0-rc39`. `CHANGELOG.md` → uma só seção `## 0.2.0-rc39` (mensagens + Home/modos + aviso de backup; sem rc40).
- `docs/brain/*` (ARCHITECTURE, BACKLOG, STATUS, PROMPTS): conteúdo das duas entregas preservado; a linha antiga "P10.1.25 | Backlog preservado" foi removida de PROMPTS por estar substituída pelas linhas parte A/parte B.
- `static/index.html`: tomado o lado da master e **regerado pelo build oficial** (`npm ci` + `npm run build`, com lint); nunca editado à mão.

## 2. Resultados dos testes (build integrada)
| Item | Resultado |
|---|---|
| pytest completo (arquivo a arquivo, venv do projeto) | **2057 aprovados, 0 falhas, 5 skips** (inclui 6 testes novos de concorrência) |
| `test_p10_1_13_voice.py` | 36 ok com numpy; sem numpy no venv usado, 1 teste falha (ambiente; `voice.py` não foi tocado) |
| `test_p10_1_4_onboarding.py` | 34 ok em ~197 s **na integrada e na master pura** (ver abaixo) |
| Testes de anexos/ZIP e envio (P10.1.26/26.1) | verdes (`test_p10_1_9_zip` 45, `test_p10_1_6_attachments` 53, `test_p10_1_26_*`) |
| Node (`node --test`) | 65/65 |
| Lint + build do frontend | OK |
| E2E Home/modos (`frontend/e2e/p10-1-25/check.py`) | todas OK: desktop e 390×844, claro e escuro, preferências, multi-janela, links diretos |
| E2E mensagens (`scripts/p1012703b_e2e.py`) | 17/17 em desktop-claro e 17/17 em mobile-escuro |
| E2E execução integrada, fluxo principal (`scripts/p10112_e2e.py`, itens 1–5) | todas OK |
| E2E execução (`scripts/p1012024_e2e.py`, fases 1 e 2 com reinício) | todas OK |

### `test_p10_1_4_onboarding.py`
Travou/estourou o timeout de 300 s sob carga (suíte rodando ao lado). Reexecutado sem carga, com timeout de 1500 s: **34 aprovados em 197 s na integrada e 34 em 197 s na master pura `8038101`**. Lentidão **anterior** à integração (testes de Git, ~13 s o mais lento); não bloqueia.

### Instabilidades pré-existentes (não bloqueiam)
`test_p1_2_1::test_force_kill_so_orfaos_nao_derruba_a_raiz` e `test_p3_4_remote_update::test_falha_local_descongela` falharam uma vez cada e passaram em reexecução; a primeira também falhou uma vez na master pura.

### Limitação do script antigo
`scripts/p10112_e2e.py` (P10.1.12) falha na etapa 6 (`ob-pcard-exec` na aba Prompts). `PromptCard`/`PromptCentral` não foram alterados por nenhuma das duas entregas; o fluxo equivalente (executar pela central, continuidade, encerrar, reabrir) é coberto e passa em `p1012024_e2e.py`. Não foi executado na master pura (inferência).

### Regressão da execução integrada
Brain gera o prompt, o usuário confirma no diálogo, a execução começa **uma única vez**, "Abrir aba técnica" e "Voltar ao Brain" funcionam, o relatório retorna ao Brain (confirmar com clique duplo envia 1 vez), segunda janela e reabertura reconciliam sem reexecutar. A Home (padrão da build) não interceptou nenhum desses fluxos.

## 3. Escrita concorrente no `MENSAGENS.md`
Teste novo: `test_p10_1_27_3_concorrencia.py` (6 testes, estável em 3 execuções seguidas).
- (A) 8 clientes editando mensagens diferentes e 8 criações simultâneas: nenhuma edição perdida, IDs únicos.
- (B) 8 clientes editando a **mesma** mensagem com a mesma revisão: exatamente 1 vence; os outros recebem `conflict` (409) explícito; texto anterior fica nas versões. Respostas simultâneas sem revisão: todas preservadas.
- (C) Registro automático do Brain (8 blocos) simultâneo a edições manuais e ações: nenhum registro perdido; edição confirmada sempre está no arquivo; repetir o registro não duplica.
- (D) Dois processos (dois serviços) no mesmo arquivo: 12 respostas e 12 mensagens novas, nada perdido.
- Sempre: arquivo íntegro e legível, sem `.tmp-`/`.lock` remanescente.
**Resultado: nenhuma perda silenciosa nem corrupção; nenhuma correção de código foi necessária** (já há trava por arquivo + trava entre processos + escrita atômica + controle de revisão). Não coberto: edição externa (Obsidian/outro editor) simultânea, que ignora as travas por natureza.

## 4. Verificação visual
Capturas conferidas nesta build: Home (desktop claro, mobile escuro), Mensagens (desktop claro, mobile escuro). Sem sobreposição relevante; alternador Início | Abas | Brain e central de mensagens coexistem. Evidências por entrega: `p10-1-25-evidencias/` e `p10-1-27-3-evidencias/`.

## 5. Não verificado
Instalação real do instalador; iPhone/PWA reais; Claude real (motor simulado em todo o E2E); VPS/Tailscale/IazanBrain reais; edição externa concorrente.

## 6. Plano de rollback
- Correção via **rc40 com `git revert`** na master (merges `ebe6dc0` e/ou `8ebcfa4`, ou o commit problemático). **Tags nunca são movidas nem apagadas**; a rc39 permanece publicada e a rc38 segue como canal Teste anterior.
- **Backups do Brain criados na rc39 não abrem em versões anteriores** (incluem `MENSAGENS.md`). Antes de voltar à rc38, guarde um backup feito na rc38 ou mantenha o backup da rc39 até reatualizar.
- Mensagens: antes da migração do formato (primeira abertura de um `MENSAGENS.md` com `Status: arquivada`) o Órbita copia o arquivo para `backups/mensagens/MENSAGENS-pre-p1012703-<data>-<base>.md` (dados do Brain, fora do Git). Versões anteriores tratam status novos como rascunho, mas não apagam dados.
- A Home é só frontend (sem migração): preferência local no aparelho, descartável.

## 7. Publicação
Links, run, commit da master, SHA256 e verificação da assinatura: ver a seção "Publicação" no fim deste arquivo (registro posterior à tag).

## Publicação (registro posterior à tag)
- Commit da master e da tag: `e55992c` (fast-forward de `8038101`, sem force push). Tag anotada `v0.2.0-rc39`. Canal `rc`, Release marcado como **pré-lançamento**: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc39
- Dry-run oficial em `integration/rc39` no commit exato: run `51872433162` — Windows, macOS ARM e macOS Intel verdes; `release` pulado.
- Run da tag: `51875854268`. O job macOS Intel travou ~22 min no passo Homebrew (infraestrutura do runner); a execução foi cancelada e os jobs não concluídos foram reexecutados (`gh run rerun --failed`), terminando em sucesso. A tag não foi movida nem recriada.
- Artefatos (os mesmos 7 da rc38): `install-mac.sh`, `install-windows.ps1`, `latest.json`, `latest.json.sig`, `Orbita-0.2.0-rc39-arm64.dmg`, `Orbita-0.2.0-rc39-intel.dmg`, `Orbita-Setup-0.2.0-rc39.exe`.
- Tamanho e SHA256 conferem com o `latest.json` (baixados do Release):
| Arquivo | Bytes | SHA256 |
|---|---|---|
| `Orbita-Setup-0.2.0-rc39.exe` | 28744948 | `40c4e1c204082a1f7bc635cdea8e5fcf9ecfed21c82315ab3d09036a671c3efb` |
| `Orbita-0.2.0-rc39-arm64.dmg` | 32192936 | `dbc08cff7ac68f954a450e79ec3fa3275521953a6e63512d3a48ec8a1d9bbef1` |
| `Orbita-0.2.0-rc39-intel.dmg` | 33339398 | `17eccfa811ae6120674d3538e4a482430923c5aca72493ddcc9066ed0c3f70df` |
- Assinatura Ed25519 do `latest.json` validada com a chave embutida (`cw.updater.verify_signature` e `load_manifest`); manifesto adulterado é rejeitado. `is_newer("0.2.0-rc39","0.2.0-rc38")` = verdadeiro (inverso falso).
- Não verificado: instalação real, atualização automática no app instalado, iPhone/PWA reais, Claude real.

