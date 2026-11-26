# 🚀 Melhorias — persistência (histórico + fila)

Voltar ao [[painel]]. Base: [[bugs-persistencia]].

14 melhorias sobre o histórico durável e a fila sincronizada:

## #1 Append em lote (não bloqueia o loop)
`_history_append` agora só enfileira em `_history_buffer`; `flush_history()` grava em lote
(1 open por aba) dentro do `flush_transcripts` (debounce). Evita I/O síncrono por `emit`.

## #2 Relatório de migração na UI
`GET /api/history/migration` expõe `S.history_migration`; `App.jsx` mostra um toast único:
"🗄️ Histórico migrado: N abas, M mensagens · X não recuperável(is)".

## #3 Dedupe de adição acidental
`/api/queue/add` ignora o mesmo texto adicionado nos últimos 3s (dois dispositivos).

## #4 Item não some em falha de envio
`/api/queue/send` envia num wrapper; se `run_send` lançar, o item **volta à fila** (insert 0)
e re-sincroniza.

## #5 Vacuum opcional do histórico
Config `history_max_items_per_tab` (0 = ilimitado). `_vacuum_history` reescreve o JSONL
mantendo **sempre** o pedido original + marcadores de compactação + últimas N. Nunca
reintroduz o BUG 1. Campo nas Settings.

## #6 Tail eficiente (memória O(n))
`_history_tail` usa `deque(maxlen=n)` em vez de materializar o arquivo inteiro.

## #7 `seq` monotônico sob lock
`_history_next_seq` protegido por `threading.Lock` — ordem garantida mesmo sob concorrência.

## #8 "Enviar fila inteira" / "Pausar"
Botões na barra da fila: envia em ordem respeitando o `busy` (drena no efeito ao ficar
ocioso) e um toggle de pausa (`queuePaused` + `autoDrainRef`).

## #9 Anexos na fila
`enqueue` inclui os anexos já enviados (`{path,name,mode}`); `/api/queue/add` guarda
`attachments`; o envio da fila repassa ao `run_send`.

## #10 Migração preserva duplicatas intencionais
`/api/queue/migrate` compara só com o snapshot do servidor — 2 itens iguais na lista local
são ambos mantidos.

## #11 Limpa JSONL órfão
`archive_old_transcripts` move o `.jsonl` das abas arquivadas para
`claude_web_history_archive/` (`_history_archive`).

## #12 Migração idempotente POR ABA
Removido o marcador global `.migrated`; `migrate_history` pula abas que já têm JSONL — logo,
backups legados restaurados depois também são migrados.

## #13 Conflito de reorder entre dispositivos
Fila versionada (`S.queue_versions`, enviado no evento `queue`/hello). `/api/queue/reorder`
aceita `base_version`; se obsoleta → 409 + rebroadcast (não perde a mudança do outro).

## #14 Teste e2e de turno
`test_history.py`: turno completo (user+tool+assistant+result) → só itens duráveis no
histórico, `seq` monotônico e sem buracos.

## Arquivos
- `claude_web.py` — buffer/flush de histórico, lock de seq, vacuum, archive, migração
  por-aba, endpoint de relatório, dedupe/versão/restore/migração-dups na fila, config.
- `frontend`: `App.jsx` (toast migração), `InputBar.jsx` (enviar tudo/pausar, anexos na fila,
  base_version), `AppContext.jsx` (`queueVersion`), `SettingsScreen.jsx` (vacuum).
- `test_history.py` (+2), `test_queue.py` (+4).

## Verificação
`python test_history.py && python test_queue.py` verdes; `npm run build` OK.
