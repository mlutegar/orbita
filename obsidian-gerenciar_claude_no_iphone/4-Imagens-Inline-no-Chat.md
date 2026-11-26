# 4 - Imagens Inline no Chat

Volta pro [[0-Painel]].

## Objetivo
Exibir **imagens dentro do chat** automaticamente, em dois casos:
1. **Fotos enviadas pelo usuário** — antes aparecia só um chip 📎 com o nome.
2. **Imagens referenciadas pelo Claude** — arquivos do projeto, caminhos absolutos e markdown `![](...)`.

Clique em qualquer imagem → abre em tela cheia (lightbox já existente).

## Backend (`claude_web.py`)
Novo endpoint **`GET /api/upload_view?name=<basename>&t=<token>`**:
- Serve arquivos de `UPLOAD_TMP_DIR` (pasta temp dos uploads).
- O `name` é o *basename* salvo no upload — que é exatamente o que fica em `file_names` na mensagem do usuário.
- **Segurança:** usa só `os.path.basename` + `os.path.realpath`, rejeitando path traversal (`../`, absolutos). Confirma que o alvo está dentro de `UPLOAD_TMP_DIR`.
- Responde `FileResponse` com `Content-Disposition: inline` e mimetype adivinhado.
- Registrado em `routes` junto de `/api/download_path`.

## Frontend (`frontend/src/components/chat/Message.jsx`)
- **`InlineImage`**: componente reutilizável (thumbnail + lightbox, `loading="lazy"`).
- **Mensagem do usuário (`MSG_TYPE.USER`)**: `file_names` que casam com `IMAGE_EXT` viram `<InlineImage>` via `/api/upload_view`; não-imagens continuam como chip.
- **Resposta do Claude (`MSG_TYPE.ASSISTANT`)**:
  - `mdComponents` virou a factory **`makeMdComponents(tabKey)`** com componente `img`: resolve `src` relativo via `/api/download?key=...&path=...`; URLs `http/data/blob` usam direto.
  - `FileActions`: imagens agora **auto-expandem** (estado inicial `imgExpanded` = true para imagens).
  - `AbsPathDownloadBtn`: caminhos absolutos de imagem mostram preview inline via `/api/download_path`.

## Melhorias (2ª leva)
- **Persistência (corrige imagem quebrada em chat antigo):** ao enviar, a imagem é copiada
  para `ATTACH_DIR` (`claude_web_attachments/`, persistente, fora da poda de 24h). O
  `/api/upload_view` procura primeiro em `ATTACH_DIR` e cai em `UPLOAD_TMP_DIR` (helper
  `_safe_dir_file`). `claude_web.py`: constante `ATTACH_DIR` (~348), cópia no `/api/send`
  (~3743), endpoint `api_upload_view`.
- **Fallback gracioso:** `InlineImage` com `onError` → vira chip 📎 com o nome se a imagem
  não carregar; `onLoad` controla skeleton de carregamento; `maxHeight: 320` no thumbnail.
- **Lightbox com gestos (foco iPhone):** `ImageLightbox` agora tem pinch-to-zoom, pan,
  double-tap zoom e swipe-down para fechar (`touchAction: none`).
- **Baixar/compartilhar no lightbox:** botão ⬇ usa `downloadOrShareImage` (Web Share API →
  rolo/WhatsApp, fallback para download).
- **Caminhos absolutos no markdown:** `![](C:\...)` / `![](/...)` roteados para
  `/api/download_path`.

## Melhorias (3ª leva)
- **HEIC/HEIF (fotos do iPhone):** `/api/upload_view` converte `.heic/.heif` → JPEG com
  Pillow + `pillow-heif` (`register_heif_opener`). Sem a lib, a foto cai no fallback (chip).
  `.heic/.heif` adicionados a `_ALLOWED_UPLOAD_EXTS`, ao `is_image` do `/api/send` e ao
  `_extract_file_content`. Deps opcionais em `requirements.txt` (`Pillow`, `pillow-heif`).
- **Thumbnails redimensionados:** `/api/upload_view?w=640` gera versão reduzida (Pillow) —
  menos banda no celular; o lightbox carrega a imagem cheia. Helper `thumbUrl` no front só
  aplica `?w=` para o endpoint de uploads.
- **Orientação EXIF:** `ImageOps.exif_transpose` no backend + `image-orientation: from-image`
  no CSS/estilos → fotos não aparecem giradas.
- **Limpeza do `ATTACH_DIR`:** `prune_old_attachments()` poda por idade
  (`ATTACH_MAX_AGE_DAYS=90`) e por teto total (`ATTACH_MAX_TOTAL_BYTES=500MB`, remove as mais
  antigas). Chamado junto de `prune_old_uploads`.
- **Galeria no lightbox:** `ImageLightbox` aceita `images[]` + `startIndex`; navega com
  setas, teclado (←/→) e swipe horizontal; contador `n/total`. As imagens de uma mensagem do
  usuário compartilham a mesma galeria.
- **Clamp do pan:** `clampPan` limita o arrasto às bordas da imagem ampliada.
- **Polimento:** spinner (`.inline-img-spinner`) no skeleton; botão **copiar imagem** (⎘) no
  lightbox (`copyImage` via Clipboard API, fallback canvas→PNG); preview de imagem staged já
  existia (`StagedFileChip`), agora com `onError` para HEIC sem preview.

## Verificação
- Enviar uma foto → aparece inline no balão do usuário.
- Após >24h (ou forçar `prune_old_uploads`) → foto antiga ainda aparece (persistência).
- Enviar `.heic` do iPhone (com `pillow-heif` instalado) → exibe convertida; sem a lib → chip.
- Arquivo removido → cai no chip com nome, sem ícone quebrado.
- No iPhone: pinch-zoom, pan sem "fugir" da tela, swipe-down fecha, swipe lateral navega,
  botões ⬇ (compartilhar) e ⎘ (copiar).
- Várias imagens numa mensagem → setas/contador navegam entre elas.
- Claude gerar/mencionar imagem do projeto → inline automático.
- `![](img.png)` e `![](C:\caminho\img.png)` numa resposta → renderizam.
- `GET /api/upload_view?name=../../claude_web.py` → 403/404 (não vaza).

## Instalar deps (opcional, p/ HEIC e thumbnails)
`python -m pip install Pillow pillow-heif`

## Relacionados
- [[0-Painel]]
- [[3-Menu-Unificado]]
