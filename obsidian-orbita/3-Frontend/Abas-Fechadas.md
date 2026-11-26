# P08 — Recuperar abas fechadas

Voltar: [[0-Painel/README]] · Relacionado: [[Grupos-de-Abas]] · [[Banco-de-Dados]]

## Comportamento
- **Fechar** (`POST /api/close`) não apaga nada: grava snapshot em `claude_web_closed_tabs.json`
  (session_id do SDK, nome, caminho, grupo, tag, ícone, modelo, closed_at) e mantém transcript,
  histórico JSONL e `session_meta`. Abas vazias (sem conversa/sessão) não geram registro.
- **Reabrir** (`POST /api/closed/reopen`, sem `key` = a última) restaura meta/nome/tag/modelo e retoma a
  MESMA sessão (`resume=session_id`). Grupo inexistente → "Sem grupo".
- **Excluir definitivamente** (`POST /api/closed/delete`) apaga transcript + JSONL + meta (com confirmação na UI).
- **Importar** (`GET /api/closed/external`, `POST /api/closed/import`): sessões de `~/.claude/projects` fora do Órbita.
- Lista sincronizada por SSE (`closed_tabs`) e no `hello` → sobrevive a reload.

## UI
`ClosedTabsSection` (sidebar/drawer, 44px no mobile) · `TabHistoryScreen` (busca nome/pasta/conteúdo,
filtros projeto/grupo, importar) · Ctrl/Cmd+Shift+T · aviso "Aba fechada. Desfazer" (`useTabActions.closeTab`).

Testes: `test_closed_tabs.py`.
