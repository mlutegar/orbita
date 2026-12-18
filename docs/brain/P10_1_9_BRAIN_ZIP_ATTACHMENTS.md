# Órbita — P10.1.9 · Arquivos ZIP no Brain (candidata rc25)

Branch `p10.1.9-brain-zip-attachments` (de `master` @`6c05b33`, que contém a rc24 publicada, tag `v0.2.0-rc24`). **Sem merge, tag, release ou deploy.**
Testes: `test_p10_1_9_zip.py` · E2E: `scripts/p1019_e2e.py` (+`p1019_run.ps1`) · prints: `p10-1-9-prints/`.

## 1. Causa do bloqueio

`cw/obrain/attachments.py` listava `zip` (junto de rar/7z/tar/gz…) em `BLOCKED_EXT`, e `classify_ext` respondia
"Tipo .zip não é aceito (executável ou arquivo compactado)". A recusa era deliberada no P10.1.6: um ZIP é um contêiner que
pode esconder bombas de descompressão, caminhos maliciosos e executáveis, e o Brain não tinha extração segura. Faltava a extração, não a vontade.

## 2. Solução

O ZIP é um **anexo normal** (`kind=archive`, `proc=archive`) cujo conteúdo aceito vira **anexos filhos** (`status=child`, `parent_id`, `zip_path`).
Tudo o que o P10.1.6 já fazia para um arquivo avulso passa a valer para cada arquivo do pacote.

| Etapa | Onde | O que acontece |
|---|---|---|
| Upload | `att_service.upload_attachment` | Mesmo fluxo em *streaming* (hash e gravação em thread). Limite de 25 MB compactado, como os demais anexos. Cancelar/queda do cliente aciona um `threading.Event` que interrompe a extração. |
| Validação do contêiner | `attachments.inspect_file` | Extensão `.zip` + MIME declarado coerente + assinatura `PK\x03\x04`/`PK\x05\x06`. |
| Extração | `att_zip.analyze_zip` (thread) | Lê entrada por entrada, **contando bytes reais**, para uma pasta temporária privada `attachments/_tmp/zip-<uuid>/<n>.part`. Cada entrada é classificada: `analyzed` / `stored` / `ignored` / `blocked`. |
| Gravação | `att_service._finalize_zip` | Sob `_blob_lock`: grava o ZIP original e cada arquivo aceito como *blob por hash* (`p_<hash>/blobs/<sha>.dat`) + texto extraído (`text/<sha>.txt`), e insere pai + filhos **numa única transação**. Qualquer falha desfaz os arquivos novos. A pasta temporária é sempre apagada. |
| Turno | `prepare_turn_attachments` / `_prepare_zip` | Envia a **listagem** (≤5 000 caracteres), os documentos mais importantes (`CONTEXT`, `README`, `STATUS`, `PROMPTS`, `BACKLOG`, `ARCHITECTURE`, `DECISIONS`… primeiro, depois menores/mais rasos) até **12 000 caracteres**, e no máximo **3** imagens/PDFs nativos. O restante **não** é enviado: avisa-se quantos ficaram de fora. |
| Perguntas seguintes | `retrieve_attachments` | Arquivos internos entram na pontuação (nome, caminho e termos do conteúdo): trechos relevantes (≤3 500 caracteres), lista dos arquivos de ZIP que casam com a pergunta e reanexação nativa só quando inequívoca. O catálogo curto mostra só o pacote (não 1 000 linhas). |
| Estrutura de pastas | manifesto (`meta.entries`) + `zip_path` dos filhos + o ZIP original | **No disco os arquivos são nomeados por hash, nunca pelo caminho interno** (ver §5); a árvore é preservada como metadado e no original. |

Infraestrutura reaproveitada: `attachments.inspect_file` (assinatura, texto, Office, Pillow), blobs por hash com deduplicação por projeto,
cotas e espaço livre, `abs_path`, `ctx._fence` (dado não confiável), recuperação seletiva, `BrainMarkdown`/visualizador, `att_backup` (por linhas do banco, então cobre os filhos),
`kb.write_doc` (incorporação sem sobrescrever), `_blob_lock`, upload cancelável por XHR. Novo: `cw/obrain/att_zip.py`, migração **v6** (`parent_id`, `zip_path`), rota `GET /api/obrain/attachments/zip`.

## 3. Formatos dentro do ZIP

| Formato | Resultado |
|---|---|
| Markdown, TXT, CSV/TSV, JSON, HTML, XML, YAML, TOML/INI, logs, SQL, SVG (como texto) e código-fonte (py, js, ts, java, c/c++, cs, go, rs, rb, php, sh, ps1, css…) | `analyzed` — texto extraído; **código nunca é executado** |
| DOCX, XLSX, PPTX (sem macros) | `analyzed` — texto extraído localmente (mesmas proteções XXE/zip-bomb do P10.1.6) |
| PNG, JPG, WEBP, GIF, BMP | `analyzed` — análise visual (nativa; até 3 por turno do envio, os demais por pedido) |
| PDF (≤20 MB) | `analyzed` — documento nativo |
| DOC/XLS/PPT antigos, RTF, ODT/ODS, HEIC | `stored` — guardados e baixáveis, "não interpretáveis" |
| Outros formatos (`.bin`, `.mp4`…), arquivos vazios, `__MACOSX/`, `.DS_Store`, `Thumbs.db` | `ignored` (com motivo) |
| Executáveis (`.exe .dll .msi .jar .app .so`… e **conteúdo** PE/ELF/Mach-O mesmo com extensão enganosa), Office com macros, ZIP/RAR/7z/tar/gz aninhados (inclusive por assinatura, ex.: `.dat` que é um ZIP), links simbólicos/arquivos especiais, entradas criptografadas, caminhos inseguros, duplicados | `blocked` (com motivo) — **o restante do pacote continua sendo processado** |

Scripts de código suportados (`.sh .bat .ps1…`) são aceitos **somente como texto**: nada é executado, o arquivo é gravado como `.dat` sem permissão de execução e o texto vai ao modelo cercado como dado.

## 4. Limites

| Limite | Valor | Onde é conferido |
|---|---|---|
| ZIP compactado | 25 MB (`ZIP_PKG_MAX_BYTES`) | cabeçalho + contagem do fluxo |
| Entradas por pacote | 1 000 (`ZIP_PKG_MAX_ENTRIES`) | diretório central, antes de ler qualquer dado |
| Soma descompactada | 200 MB (`ZIP_PKG_MAX_TOTAL`) | declarada **e** acumulada pelos bytes realmente lidos |
| Razão pacote (descompactado/compactado) | 100 (vale acima de 8 MB descompactados) | acumulada durante a leitura |
| Razão por arquivo | 150 (vale acima de 1 MB) | durante a leitura |
| Arquivo interno | 25 MB (imagem 20 MB; PDF acima de 20 MB só guardado) | declarado e durante a leitura |
| Profundidade / tamanho do caminho | 24 níveis / 400 caracteres | por entrada |
| Cota do projeto | 2 GB de blobs únicos; 300 MB livres | `_put_blob` |
| Orçamento no turno | listagem 5 000 + texto 12 000 caracteres + 3 nativos | `_prepare_zip` |

Bomba de descompressão, ZIP grande demais, com entradas demais, inválido, vazio ou **inteiramente** criptografado recusam o pacote todo (`zip_bomb`, `too_large`, `zip_too_many`, `zip_invalid`, `zip_empty`, `zip_encrypted`), sem deixar rastro em disco ou SQLite.
A leitura é limitada ao tamanho declarado pela biblioteca e checada por CRC; um cabeçalho que mente sobre o tamanho resulta em entrada recusada, nunca em leitura ilimitada.

## 5. Proteções de segurança

| Ameaça | Proteção | Teste |
|---|---|---|
| Zip Slip / `..` / absolutos / `C:` / `\\` / ADS (`:`) / NUL / controle | `clean_path` bloqueia a entrada; **o caminho interno nunca vira caminho de disco** (arquivos temporários `<n>.part`, definitivos `<sha256>.dat`) | `test_zip_slip_*`, `test_clean_path_unidade` |
| Sobrescrita | nome por hash + `os.replace` atômico; caminho duplicado (sem diferenciar maiúsculas) bloqueado | `test_caminho_duplicado_*` |
| Symlinks / junções / arquivos especiais | bloqueio por modo Unix e atributo de reparse; nada é "seguido" | `test_symlink_executaveis_*` |
| Executáveis | extensão **e** conteúdo (PE/ELF/Mach-O/Java class) | idem |
| Scripts | só texto; sem bit de execução; nunca abertos/executados | idem |
| ZIP aninhado | bloqueado por extensão e por assinatura; **nenhuma expansão recursiva** | idem |
| Criptografia | todas as entradas → recusa; algumas → só elas bloqueadas | `test_zip_protegido_*` |
| ZIP bomb | razão, soma, nº de entradas, tamanho por arquivo, leitura em blocos de 64 KB com contagem real | `test_zip_bomb_*`, `test_total_*` |
| Memória/disco | nada é lido inteiro na memória; cota e espaço livre conferidos antes de gravar | `test_event_loop_*`, suíte P10.1.6 |
| Extração fora da área privada | só em `attachments/_tmp/zip-<uuid>` dentro do `DATA_DIR`; **nunca** no repositório ou na base de conhecimento; `abs_path` recusa links | `test_zip_slip_*` |
| Prompt injection | texto cercado como dado não confiável, fechamento forjado neutralizado, regra do sistema, arquivo suspeito sinalizado na interface e no prompt | `test_prompt_injection_*` |
| Isolamento entre projetos | blobs em `p_<hash do projeto>/`; consultas por `project_key`; reuso entre projetos recusado | `test_isolamento_entre_projetos_*` |
| Acesso | mesmas regras do P10.1.6 (sessão, mesma origem nas mutações, projeto revalidado) | `test_http_zip_*` |
| Gravação na base | `save_zip_kb` exige `confirm`, não sobrescreve, recusa segredos por arquivo, **não faz commit/push** | `test_incorporar_pacote_*` |

## 6. Interface

O ZIP aparece como chip normal: nome, tamanho, resumo ("7 arquivos · 5 analisáveis · 1 bloqueado"), selo **Pacote ZIP**, barra de progresso e, depois dos 100 % do envio, "Validando e extraindo o pacote… (você pode cancelar)". O botão **Ver conteúdo do pacote** (e o clique no anexo do histórico) abre o visualizador com a árvore por pasta, o estado e o **motivo** de cada arquivo; arquivos aceitos abrem num visualizador próprio (texto, imagem, PDF, informações, download). Também: remover/cancelar, **baixar o original**, reutilizar em nova mensagem, "Propor incorporação à base" (só prepara a mensagem) e "Incorporar documentos do pacote à base" (confirmação; registros `unreviewed`). Funciona por botão, arrastar/soltar, "Anteriores", desktop, celular (390 px sem rolagem horizontal) e por Tailscale (mesmas rotas).

## 7. Persistência, backup e migração

* Filhos são linhas de `attachments` (`status=child`) com blob/texto por hash: sobrevivem a reiniciar, trocar de projeto, compactar, perder a sessão do Claude (o conteúdo volta por recuperação seletiva a partir do SQLite/disco) e ao backup v2 (`all_attachment_files` inclui os filhos). Restauração em outro computador testada (ZIP original idêntico, filhos, verificação de hashes).
* Deduplicação: o mesmo conteúdo no mesmo projeto é um arquivo só (também dentro de um ZIP e entre ZIPs). Remover um pendente apaga pai e filhos e só os arquivos sem outra referência. Reutilizar o ZIP numa mensagem clona as linhas (sem copiar arquivos).
* Migração **v5 → v6** (`ALTER TABLE … ADD COLUMN`) precedida da cópia automática `backups/pre-migracao/brain-v5-<data>.sqlite3`. Bancos criados pela v6 **não abrem** em versões anteriores (`db_too_new`): o rollback para a rc24 exige restaurar a cópia pré-migração (mesmo mecanismo do P10.1.8).

## 8. Desempenho

Validação, leitura, hash, Pillow, extração de texto e gravação rodam em `asyncio.to_thread`; o upload continua em fluxo. Teste de batimento do event loop durante a extração de 200 arquivos. Uploads concorrentes, cancelamento (da tarefa e por evento), remoção durante o processamento de outro ZIP e dedupe simultâneo cobertos. As correções de estabilidade do P1.3 não foram tocadas.

## 9. Testes

`test_p10_1_9_zip.py` (41 testes, 100 % sintéticos, CLI falso): pacote pequeno de Markdown, multi-pasta, PDF + imagens + Office, estados, ZIP inválido/vazio, protegido por senha (total e parcial), executáveis (por extensão e por conteúdo), ZIP bomb (razão e soma), cabeçalho mentiroso, Zip Slip, caminhos absolutos/ADS, symlink, aninhados, macros, injeção, duplicatas, dedupe, remoção, expiração, cancelamento, concorrência, isolamento entre projetos, reinício, backup/restauração em outro computador, incorporação à base, HTTP (upload, manifesto, download, cabeçalhos, autenticação) e migração v5→v6. Regressão: suíte do Brain (P10.1.x) inteira. Resultados finais, E2E, CI e dry-run: ver `p10-1-9-evidencias/RESULTADOS.md`.

## 10. Limitações conhecidas

* Sem OCR: PDF e imagens dentro do ZIP são interpretados visualmente pelo modelo (só 3 por turno do envio; o resto sob pedido) e **não** têm texto indexado (achados por nome/caminho).
* Nenhuma interação real com o Claude foi consumida (nenhuma autorização específica): a homologação do ZIP usa o CLI falso, que prova o que é entregue ao motor (blocos, texto cercado), não o que o modelo responde.
* Sem senha de ZIP: pacotes criptografados são recusados (não há pedido de senha).
* ZIPs aninhados e outros compactados (rar/7z/tar/gz) não são abertos.
* O limite de 25 MB vale para o pacote compactado; pacotes maiores exigem dividir.
* O manifesto fica no banco (≤1 000 entradas, ~120 KB no pior caso); a árvore é plana por pasta, sem paginação.
* Pastas vazias não são mostradas; metadados Unix (permissões, datas) são descartados.
* Celular físico, macOS e Tailscale reais não foram verificados (só viewport emulado e CI).
