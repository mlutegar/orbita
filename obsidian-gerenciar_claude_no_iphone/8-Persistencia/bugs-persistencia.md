# 🗄️ Dois bugs de persistência

Voltar ao [[painel]].

## BUG 1 — mensagens antigas somem ao recarregar

### Causa
`save_transcripts`/`record` aplicavam `_smart_truncate(…, MAX_TRANSCRIPT_ITEMS=200)` a cada
gravação → descartavam permanentemente as trocas mais antigas no disco. Somado a isso, o
`hello` mandava só `HELLO_ITEMS=30` e **não havia endpoint de "carregar anteriores"**.

### Correção — histórico DURÁVEL (fonte de verdade)
- Novo store append-only por aba: `DATA_DIR/claude_web_history/<sha1(key)>.jsonl`,
  **nunca truncado**. `S.transcripts` continua como cache quente (pode truncar).
- `emit()` dá `id` + `seq` a cada item e faz `_history_append`.
- Helpers: `_history_path/_iter/_next_seq/_append/_tail/_before/_first_user/_count`.
- `_hello_items` lê o tail do JSONL; `_hello_history_meta` dá `history_has_more` +
  `first_user` (pedido original).
- `GET /api/history?key=&before_seq=&limit=` → paginação (scroll infinito pra cima).
- **Marcador de compactação:** onde havia `sys` de contexto repassado, agora grava item
  `type:"compacted"` (persistido) — nada acima é removido.
- **Migração** `migrate_history()` no startup: importa `transcripts.json` (+archive) para o
  JSONL, idempotente (marcador `.migrated`), com relatório (abas/itens/pulados/falhas).

### Frontend
- `MessageLog.jsx`: botão "↑ Carregar mensagens anteriores" (usa `/api/history`), item
  fixo **"📌 Pedido original"** (`activeTab.firstUser`), e `Message.jsx` renderiza o divisor
  "⟲ Contexto compactado aqui".
- `AppContext.jsx`: `HISTORY_PREPEND` (dedupe por id/seq), campos `firstUser`/`historyHasMore`
  no hello/load.

## BUG 2 — fila não sincroniza entre dispositivos

### Causa
Fila vivia só em `localStorage` (`queue_${key}`) — por dispositivo e por origem
(localhost ≠ IP Tailscale). Não havia fila no servidor.

### Correção — fila no servidor (molde do draft)
- `S.queues` + `claude_web_queues.json` (`load_queues/save_queues`).
- Endpoints: `/api/queue/add|remove|reorder|clear|migrate|send`. Cada mutação faz
  `broadcast({type:"queue",key,queue})`. Hello inclui `queue` por aba.
- **Envio atômico:** `/api/queue/send` tira o item sob `S.send_locks[key]` antes de enviar
  → dois dispositivos não enviam o mesmo item.
- Frontend (`InputBar.jsx`): fila vem de `activeTab.queue`; add/remove/reorder/dequeue/drain
  chamam a API; **migração** do localStorage na 1ª abertura online (e fallback offline).
- Reducer: evento `queue` → `tab.queue`.

### Outros dados só-no-navegador (PART 3.5)
Movido agora: **só a fila**. Candidatos a global (perguntados ao usuário, ainda locais):
`pending_send_`, `tab_template_`, `chatFontSize`. Já globais: draft, modelo, grupos/tags.

## Formato de armazenamento
- Histórico: 1 `.jsonl` por aba em `claude_web_history/`, 1 item/linha
  `{type,text,ts,id,seq,...}`. Nunca truncado.
- Fila: `claude_web_queues.json` = `{ key: [ {id,text,attachments,created_at,device} ] }`.

## Testes (sem tokens) — `test_history.py`, `test_queue.py`
- Bug 1: 100+ msgs → paginação chega à 1ª; compactação preserva histórico + marcador; msg do
  usuário salva sem resposta; pedido original fixado; migração sem duplicar + relatório.
- Bug 2: 2 "dispositivos" (2 subscribers) refletem add/remove/reorder; envio concorrente do
  mesmo item → 1 só; migração do localStorage sem duplicar.

## Verificação manual (PC + celular via Tailscale)
1. Conversa longa → recarregar e rolar/"Carregar anteriores" até a 1ª msg; "📌 Pedido
   original" sempre no topo.
2. Enfileirar no PC → aparece no celular na hora; reordenar/remover refletem; enviar de um
   lado não duplica no outro.
`python test_history.py && python test_queue.py` verdes; `npm run build` OK.
