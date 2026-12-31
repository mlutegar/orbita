# rc46 — Integração P10.1.48 (aguardando em segundo plano) e P10.1.49 (HTTPS no celular)

Branch `integ/rc46`, criada da `origin/master` `c5aa709`.

## 1. Itens
| Merge (`--no-ff`) | Branch | Conteúdo |
|---|---|---|
| `070fa47` | `fix/p10.1.48-aguardando-bg` (`970d237`) | «Não esperar esta tarefa» conclui a execução sem encerrar o processo; «Atualizar agora» avisa sobre execuções nesse estado |
| `c22bbb4` | `feat/p10.1.49-https-celular` (`02d4a3f`) | QR e links em https pelo Tailscale Serve; estado e passos em Configurações › Tailscale |

- Único conflito: `CHANGELOG.md` (as duas notas foram reunidas em `## 0.2.0-rc46`). `claude_web.py` foi mesclado automaticamente.
- `83350ed` VERSION/CHANGELOG · `d5e5d1b` rebuild do `static/index.html`.
- `ec28d7c`: correção de integração só em teste. O `scripts/p10149_e2e.py` abria subprocesso sem `CREATE_NO_WINDOW` e reprovava o `test_p34.py`.
- Sem migração: o schema do Brain continua **v17**.

## 2. Validação
A suíte Python rodou em `d5e5d1b`; o `test_p34.py` foi repetido depois de `ec28d7c` (só muda um script de E2E).

| Item | Resultado |
|---|---|
| pytest `test_*.py`, arquivo a arquivo (99 arquivos) | 2416 passed, 5 skipped, 2 failed na 1ª passada; ambas resolvidas (abaixo) |
| Node `node --test` | 91/91 (`src/`) + 1/1 (`tts_controller`, que precisa rodar de dentro de `frontend/`) |
| Lint + build (`npm ci` próprio, `npm run build`) | OK |
| E2E P10.1.48 (390×844 e 1280 px) | 19/19 |
| E2E P10.1.49 (390×844 e 1280 px) | 30/30 |
| E2E HTTPS/microfone (`p1011135`, HTTP inseguro real + proxy TLS) | 25/25 |
| E2E P10.1.47 / P10.1.46 | 10 / 18 OK |
| E2E `p49` (telas de entrada) / `p10-1-36` | 144 / 171 OK |

- `test_p34.py`: falha real, corrigida em `ec28d7c` (16/16).
- `test_p10_1_12_2_performance.py::test_consulta_de_modelos_nao_trava_o_event_loop`: lag 0,29 s contra o limite de 0,25 s na suíte; passou 22/22 nas 3 repetições (instável por tempo).
- `p10-1-36`: a 1ª execução estourou 30 s ao abrir a página, sem asserção reprovada; 171/171 em duas repetições e também no frontend da rc45. Causa não investigada.

### E2E do P10.1.45: 5 rodadas
**5 de 5 passaram (26/26 em cada)**, com servidor e dados novos a cada rodada. A falha intermitente «Claude Code não iniciou» não se repetiu, então não há hipótese nova de causa; 5 rodadas não provam que ela sumiu.

### Falhas que já existiam (não corrigidas)
| E2E | Falha | Comparação |
|---|---|---|
| `p10-1-26` | `#entry` oculto | conhecida desde a rc45 |
| `scripts/p10112_e2e.py` | 31 OK, 1 FAIL («Processo concluído») e `ob-pcard-exec` | conhecida desde a rc45 |
| `p3-3` | 168 OK; «interface ≠ servidor» (desktop e celular) | mesmo resultado no frontend da rc45 |
| `p40` | `bg-bar` recolhida não fica visível | mesma falha no frontend da rc45 |
| `p41` | emoji 🐛 na tela e `#overview-scr.on` | mesmas falhas no frontend da rc45 |

As três últimas não constavam no registro da rc45 (não foram rodadas lá). Falta decidir se o teste está desatualizado ou se há defeito. O `p40` e o `p41` param no meio: o que vem depois do ponto de falha não foi conferido.

## 3. Lacunas do P10.1.49
1. **Aviso do microfone em contexto inseguro oferece «Abrir em HTTPS» quando a rota existe:** confirmado (`p1011135`: botão com o destino https validado, sem token na URL; sem rota, só a orientação).
2. **Sessão criada pelo QR em `https://…:porta` vale nessa origem:** confirmado em 390 e 1280 px, 17/17: backend real com SQLite temporário e proxy TLS imitando o Serve. Redireciona para a mesma origem sem o código, cookie `auth_sid` `Secure`/`HttpOnly`, `/api/auth/me` 200, POST aceito pela checagem de origem, sessão mantida ao recarregar, código de uso único. O roteiro foi temporário e **não está versionado**.

Nenhum código do produto precisou mudar. Tailscale e IPs foram sempre simulados.

## 4. Dívida: `ignore_bg`
A escolha «Não esperar esta tarefa» é gravada na tabela `changelog` (`entity='prompt_run'`, `action='ignore_bg'`), para evitar migração. A tabela não tem índice para essa consulta, por isso há um cache em memória (`Store._bg_ignored`). Um dado de estado fica num log de auditoria: qualquer limpeza futura do `changelog` apagaria a escolha. Mover para coluna ou tabela própria na próxima migração.

## 5. CI e publicação
- Dry-run `52896303630` em `ec28d7c`: `windows`, `mac (arm64)` e `mac (intel)` **success**.
- Fast-forward `c5aa709..ec28d7c` da `master` e tag anotada **`v0.2.0-rc46`** em `ec28d7c`. Run da tag `52900395239`: três builds e `release` **success**. Pré-lançamento, canal `rc`: https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc46
- **Artefatos (7):** três instaladores, `install-windows.ps1`, `install-mac.sh`, `latest.json`, `latest.json.sig`.

| Arquivo | Tamanho (bytes) | SHA256 (conferido com o `latest.json`) |
|---|---|---|
| `Orbita-0.2.0-rc46-arm64.dmg` | 32 390 211 | `0a4e52a9547fba6bf0f36b2e9221516f74ff4253e7b2ebd1494c2736326c1561` |
| `Orbita-0.2.0-rc46-intel.dmg` | 33 529 767 | `3387eb827edeb7ab4ed9cf8a7635cd864e29e024877f1fdb3ae1c955916826ed` |
| `Orbita-Setup-0.2.0-rc46.exe` | 28 923 591 | `15a448d37b914416530e4f47d913c300e94a73f25d41ed6027126816cedc851f` |

- **Manifesto:** assinatura Ed25519 válida; adulterado é recusado. `is_newer("0.2.0-rc46","0.2.0-rc45")` verdadeiro (inverso falso).
- O `PUBLICAR_VERSAO.md` (seção «Publicar») ainda diz que tag `-rc` gera só Windows; o workflow gera os três pacotes.

## 6. Varredura do pacote
- **CI (run da tag):** `build/scan_secrets.py` sobre o conteúdo de cada build, com 0 valores locais carregados: Windows 236 arquivos, arm64 271, Intel 273. Nenhum achado.
- **Local, nos `.dmg` publicados:** abertos com 7-Zip (links simbólicos não recriados), 236 e 237 arquivos, PYZ e zips inclusos, só padrões e nomes. Nenhum achado.
- **`.exe` publicado:** **não foi descompactado** (não há extrator de Inno Setup nesta máquina); vale a varredura do CI sobre o conteúdo antes do empacotamento.
- Nenhum valor secreto desta máquina foi lido.

## 7. Rollback
Sem migração (v17 nas duas): com o Órbita fechado, instalar a rc45. Execuções concluídas por «Não esperar» continuam concluídas. A volta rc46 → rc45 não foi ensaiada. Tags nunca são movidas/apagadas.

## 8. Não verificado
Claude real, app instalado, iPhone/PWA reais, Tailscale Serve real, instalação e atualização automática para a rc46 (o `p48_e2e`, que instala builds, não foi rodado). Canal estável e VPS não foram tocados.
