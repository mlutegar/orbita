# Grupos de abas — vínculo aba→grupo

Voltar: [[0-Painel/README]] · Relacionado: [[Autenticacao]] · [[Banco-de-Dados]]

## Bug P02 (corrigido)
Aba criada pelo "+" do grupo perdia o grupo ao recarregar.

**Causa raiz:** `POST /api/open` não recebia o grupo; o vínculo só existia no reducer do React (`loaded`, AppContext.jsx) e não disparava o push para `/api/groups`. Um `hello`/`groups` do servidor sobrescrevia o assign.

**Correção:** `api_open` aceita `group_id` e chama `assign_tab_to_group(key, group_id)` (claude_web.py), que grava em `claude_web_groups.json` e faz broadcast. `PickerScreen.doOpen` envia `group_id` a partir de `pendingNewGroupId`.

Arrastar / mover / remover usam `GROUP_ASSIGN_TAB` → `/api/groups` (já funcionavam).

Testes: `test_tab_groups.py` (rodar com `py -3.12 -m pytest`).
