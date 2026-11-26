# 🚀 Melhorias — anexos

Voltar ao [[painel]]. Base: [[anexos-arquivos-reais]].

13 melhorias sobre o sistema de anexos:

## #1 Esconder "Mostrar na pasta" em acesso remoto
O reveal abre o Explorer **no servidor** — inútil pelo celular. `Message.jsx` só mostra o
botão quando `window.location.hostname` é localhost.

## #2 Dedup por conteúdo (hash)
`_file_hash` (SHA-1). `_store_attachment` reusa um anexo idêntico já existente na sessão
(compara tamanho + hash), sem duplicar no disco.

## #3 Anexo rejeitado/falho visível
Upload falho **mantém o chip** marcado em vermelho (`failed`) em vez de sumir; rejeições no
`/api/send` agora são `type:"error"` (flash vermelho), não `sys`.

## #4 Mensagem de tipo inválido lista extensões
`/api/upload` devolve a lista de extensões permitidas no erro 415.

## #5 Modo "Arquivo + resumo"
3º modo no chip (ciclo arquivo → arquivo+resumo → só texto). Grava o arquivo **e** injeta
uma prévia (até 4000 chars) do conteúdo extraído, sem perder o arquivo real.

## #6 Colar qualquer arquivo (não só imagem)
`handlePaste` (ChatScreen) agora pega todos os `clipboardData` com `kind==='file'`;
imagens vão p/ `/api/paste`, os demais p/ `/api/upload`.

## #7 Preview da 1ª página de PDF (best-effort)
Se `pypdfium2` estiver instalado (`HAS_PDFIUM`), `/api/attachment_view` renderiza a página 1
como JPEG. Sem a lib, o `InlineImage` cai no fallback (chip).

## #8 Limpeza inteligente + "Limpar agora"
Config `attachments_max_project_mb` (teto por projeto; remove os mais antigos) além de
`attachments_cleanup_days`. Endpoint `POST /api/attachments_clear` + botão "Limpar anexos
agora" no menu da aba. Só apaga dentro de `.orbita/attachments`.

## #9 Indicar anexo removido
"Mostrar na pasta" em arquivo inexistente → flash "Arquivo indisponível"; thumbnail quebrado
cai no fallback do `InlineImage`.

## #10 `.gitignore` ignora `.orbita/` inteiro
`_GITIGNORE_LINE = ".orbita/"` (não só `attachments/`).

## #11 Limite de tamanho durante a escrita
`/api/upload` conta bytes no streaming e aborta se passar do limite (não confia só no
`Content-Length`, que pode faltar/mentir).

## #12 Antivírus opcional (clamscan)
`_clamscan` escaneia o temp se houver `clamscan` no host; rejeita infectados (422).
Ausente → não bloqueia.

## #13 Teste de integração do `/api/send`
`test_attachments.py` monta um request fake (modo arquivo + só-texto) e verifica o
`agent_text` (bloco [Anexos] + texto extraído) e os metadados de `attachments`, sem Claude.

## Arquivos
- `claude_web.py` — hash dedup, clamscan, streaming size, pdfium, gitignore `.orbita/`,
  cap por projeto + clear endpoint, config.
- `frontend`: `StagedFileChip.jsx` (3 modos + estado falho), `InputBar.jsx` (chip falho,
  mode no staged), `ChatScreen.jsx` (colar qualquer arquivo, limpar anexos), `Message.jsx`
  (reveal local-only, preview PDF, arquivo removido), `SettingsScreen.jsx` (cap), `api.js`.
- `test_attachments.py` — +4 testes (hash, cap, clamscan, integração).

## Verificação
`python test_attachments.py` (12 casos) e `npm run build` OK.
