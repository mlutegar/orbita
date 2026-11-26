# 📎 Anexos viram arquivos reais no projeto

Voltar ao [[painel]].

## Problema
Anexar PDF/doc/planilha só enviava o **texto extraído** ao Claude e **apagava** o arquivo
temporário — o arquivo nunca chegava ao projeto. Impossível "salva este PDF em public/".

## Diagnóstico
- `/api/upload` salva o arquivo num temp (progresso/limite/HEIC) e devolve `{path, name}`.
- `/api/send` extraía texto (`_extract_file_content`) e dava `os.remove` nos não-imagens.
- Claude roda como subprocesso **na mesma máquina**, `cwd` = pasta do projeto da aba.

## Solução
Modo **Arquivo (padrão)**: o temp é COPIADO para
`<projeto>/.orbita/attachments/<session_id>/<arquivo>`, e a mensagem ganha o bloco:
```
[Anexos]
- .orbita/attachments/<id>/<arquivo> (<mime>, <tam>)
Os arquivos acima foram anexados pelo usuário e estão no disco. Leia-os quando forem
relevantes. Se precisarem ficar no projeto (ex.: public/, assets/, docs/), copie para o
local adequado e informe o caminho final.
```
Modo **Só o texto**: comportamento antigo (extração inline), via menu no chip.

### Backend (`claude_web.py`)
- Helpers puros: `_attachments_root`, `_sanitize_attachment_name`, `_dedup_path`,
  `_is_within`, `_sniff_type` (magic), `_ensure_gitignore`, `_store_attachment`,
  `_build_attachments_block`, `_dir_size`, `_human_size`.
- `/api/send` aceita `attachments:[{path,name,mode}]` (retrocompat com `file_paths`). Grava,
  valida tamanho (config `max_attachment_mb`, default 50) e tipo, atualiza `.gitignore`,
  monta o bloco e guarda metadados no transcript (`user_emit["attachments"]`).
- Endpoints: `GET /api/attachment_view` (serve/thumbnail), `POST /api/attachment_reveal`
  (Explorer), `GET /api/attachments_usage` (espaço). `_resolve_attachment` isola por aba.
- Config: `max_attachment_mb`, `attachments_cleanup_days` (default 0). Pruner
  `prune_old_project_attachments` só apaga dentro de `.orbita/attachments`.

### Frontend
- `StagedFileChip.jsx`: menu "📎 arquivo / 📝 só texto" por chip.
- `InputBar.jsx`: envia `attachments` com `mode`; envio bloqueado enquanto há upload.
- `Message.jsx`: render de `item.attachments` com thumbnail de imagem e ações
  **Abrir** / **Mostrar na pasta** / **Copiar caminho**.
- `SettingsScreen.jsx`: limite de MB + dias de limpeza. `ChatScreen.jsx`: "Espaço de anexos"
  no menu da aba. `api.js`: novas rotas.

## Segurança
Sanitização + containment (`realpath` dentro da root), validação por conteúdo
(`_sniff_type`), isolamento por aba/projeto, nunca executa o anexo.

## Testes — `test_attachments.py` (sem tokens)
Caminho correto, dedup `-1/-2`, sanitização `../`, containment, limite, `.gitignore`
idempotente, bloco `[Anexos]`, sniff de tipo, `_dir_size`. Todos verdes.

## Verificação manual
Aba do projeto **Charlote** → anexar "Tabela de Preços - Saul.pdf" (modo Arquivo) → conferir
`Charlote/.orbita/attachments/<id>/...` e o `.gitignore` → pedir "salva este PDF na pasta
pública do site" → Claude lê (Read) e copia para `public/`.

## Nota
Preview da 1ª página de PDF ficou **de fora** (exigiria lib de render pesada); PDF mostra
ícone/chip. Pode ser adicionado depois se desejado.
