# 🛠️ Fix — Backend (`claude_web.py`)

Voltar ao [[painel]]. Relacionado: [[fonte-de-verdade]], [[fix-frontend]].

## Novos helpers
- `claude_actual_model_for_key(key)` → lê `claude_actual_model` (fallback: o selecionado).
- `set_claude_actual_model_for_key(key, model)` → persiste em `session_meta` e dispara
  `broadcast({"type":"tab_actual_model","key":...,"model":...})`.

## Captura do modelo real em `_handle_msg`
- `SystemMessage` `subtype == "init"` → lê `data["model"]` (além do `session_id`).
- `ResultMessage` → fallback defensivo lê `msg.model` se existir.

## Propagação para o frontend
- `claude_actual_model` adicionado aos payloads: `load`, `hello` (lista de abas) e ao
  broadcast de restauração.

## Fonte única de modelos + preço
- `_CLAUDE_MODELS_FALLBACK` agora tem `input_mtok`, `output_mtok`, `context` por item.
- `/api/models` mescla esse preço mesmo quando a lista vem da API Anthropic.

## Aplicação da escolha
- `api_tab_model` já passava o modelo explicitamente via `ClaudeAgentOptions(model=...)`
  e reiniciava a sessão preservando histórico (`resume`/`claude_session_id`); confirmado
  que não depende de env global (`ANTHROPIC_MODEL` não é usado).

Próximo: [[fix-frontend]].
