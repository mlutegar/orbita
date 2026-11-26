# 5 - Preview e Download de Arquivos (.md / .doc) — "completo"

Volta para [[0-Painel]].

## Problema
Visualizar/baixar `.md` e `.doc/.docx` "não funcionava direito": dava sempre o mesmo
erro e o fluxo obrigava a **pedir ao chat o caminho absoluto**, copiar e colar na tela
"Baixar arquivo do PC" para só então baixar.

### Causas-raiz
1. **`.docx`/`.pdf` nunca pré-visualizavam** — `api_file_content` tratava como binário
   (zip tem bytes nulos) e mostrava só "use o botão baixar".
2. **Preview/download dependiam da aba (`key`)** — arquivos fora do dir do projeto davam
   `acesso negado`.
3. **Botões 👁/📥 só apareciam com caminho absoluto no texto** — forçando o passo manual.

## Solução
### Backend (`claude_web.py`)
- Novo helper `_is_in_allowed_roots(target)` — valida caminho absoluto contra
  `PROJECT_FOLDERS + SCAN_ROOTS` (mesma segurança de `/api/download_path`).
- `_DOC_EXTS` + reuso de `_extract_file_content()` em `api_file_content`: documentos
  (`.docx .doc .pdf .xlsx .pptx`) agora retornam **texto extraído** (campo `extracted:true`).
- `api_file_content` e `api_download` agora aceitam **`key` opcional**: sem aba, exigem
  caminho absoluto e validam pelos roots globais. Segurança preservada.

### Frontend
- `FilePreviewModal.jsx`: preview funciona sem `tabKey` (usa `/api/download_path`),
  mostra aviso quando o texto é extraído de documento.
- `Message.jsx` (`AbsPathDownloadBtn`): botão 📥 agora **baixa direto via blob**
  (sem colar caminho na tela manual); em erro, cai no fluxo manual como fallback.
- Caminhos relativos/nomes mencionados já eram resolvidos por `FileActions` via
  `/api/download` com a `key` da aba.

## Arquivos tocados
- `claude_web.py` — `_is_in_allowed_roots`, `_DOC_EXTS`, `api_file_content`, `api_download`
- `frontend/src/components/chat/FilePreviewModal.jsx`
- `frontend/src/components/chat/Message.jsx`

## Melhorias (2ª leva — 10 itens)
1. **Bash → painel de arquivos**: `extract_bash_written_files()` detecta `>`, `>>`,
   `tee`, `-o/--output` e emite `files_written` → aparece no 📁 da sessão (reducer em
   `AppContext.jsx`). Sem mais depender do caminho no texto.
2. **Preview nativo de PDF/imagem**: `FilePreviewModal` renderiza `<iframe>`/`<img>`
   via `?inline=1` (novo param em `api_download`/`api_download_path`).
3. **Erros acionáveis**: `/api/download_path` retorna `allowed_roots`; `FileDownloadScreen`
   mostra botão "➕ Permitir esta pasta e tentar de novo" → `POST /api/add_scan_root`.
4. **`.doc` legado**: `_doc_to_text()` converte via LibreOffice headless (`soffice`).
5. **`.xlsx` como tabela**: `_xlsx_to_markdown()` + `fmt:'markdown'` → render em tabela.
6. **Copiar conteúdo**: botão 📋 no modal de preview.
7. **Wiki-links `[[...]]`**: `convertWikiLinks()` torna links do Obsidian navegáveis
   (abre o `.md` irmão na mesma pasta).
8. **Cache de extração**: `_PREVIEW_CACHE` por `(path, mtime, size)`.
9. **Teto de tamanho**: `_PREVIEW_MAX_CHARS=200k` com aviso de truncamento.
10. **Arquivo inexistente**: `/api/file_exists` + `SessionFilesPanel` marca ⚠️/riscado.

## Verificação
1. `python -m py_compile claude_web.py` ✓ e `npm run build` ✓.
2. Preview de `.docx`/`.pdf`/`.xlsx` → texto/tabela/PDF nativo, não aviso de binário.
3. Clicar 📥 num caminho absoluto → baixa direto, sem tela manual.
4. Arquivos fora dos roots → 403 com botão para permitir a pasta.
5. Gerar `.md` via shell → aparece no painel 📁 automaticamente.
