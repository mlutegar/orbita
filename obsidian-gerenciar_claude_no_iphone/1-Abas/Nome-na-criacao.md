# Nome da aba na criação (opcional)

Voltar ao [[Painel]].

## Objetivo
Ao criar uma aba, perguntar automaticamente o nome — de forma **opcional**.
Se deixado em branco, usa o nome da pasta (comportamento anterior).

## Fluxo
1. `openPath(p)` (`PickerScreen.jsx`) abre um modal "Nome da aba (opcional)"
   pré-preenchido com o nome da pasta.
2. `confirmNameModal()` / `skipNameModal()` chamam `doOpen(p, label)`.
3. `doOpen` envia `label` para `/api/open` **apenas** se diferente do nome da pasta.
4. Backend `api_open` (`claude_web.py`) salva `S.labels[key] = label` em
   `claude_web_labels.json` (mesma infra de `api_rename`).

## Arquivos
- `frontend/src/components/screens/PickerScreen.jsx` (modal `pk-name-*`, `doOpen`)
- `claude_web.py` (`api_open`)

Relacionado: [[Referencia-de-projeto]]
