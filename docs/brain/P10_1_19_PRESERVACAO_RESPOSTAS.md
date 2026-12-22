# P10.1.19 — Preservação das respostas do Brain (RC32)

- Causa: `access_rounds` zerava `acc["text"]` a cada rodada de `orbita-consulta`; o texto público já emitido era sobrescrito pela resposta final (em memória, no SSE `delta` e na persistência).
- Correção mínima: `acc["prefix"]` guarda os segmentos públicos anteriores (sem bloco de protocolo, sem repetição consecutiva) + indicador compacto `_↳ <rótulo>…_`. Delta SSE (conteúdo completo, idempotente), conteúdo final e parcial de falha/cancelamento (`_partial`) usam prefixo + texto atual. O prompt de continuação pede "Correção:" quando a conclusão corrigir a anterior.
- Sem migration, sem mudança de rota/UI/permissões/motor. Arquivos: `cw/obrain/service.py`, `access_service.py`, `access.py`.
- Testes: 2 novos em `test_p10_1_11_access.py` (duas consultas sem duplicidade e persistido == exibido; falha após consulta preserva texto, protocolo oculto) + os 50 existentes: 52 passed.
- Não testado: UI/E2E real, cancelamento em streaming real, reconexão SSE no navegador. Publicação: integrador.
