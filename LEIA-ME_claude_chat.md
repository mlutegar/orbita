# Claude Chat 📱🤖

App de **chat próprio** pra mexer no Claude pelo celular (acesso remoto).
Aqui o **Python controla e lê tudo**: roda o Claude via Claude Agent SDK, mostra a
conversa numa tela limpa e, quando o Claude quer rodar um comando ou editar um
arquivo, aparece um botão gigante de **✓ APROVAR / ✗ NEGAR**.

## Como abrir
Duplo-clique (ou toque) em **`Claude Chat.bat`**.

## Fluxo no celular
1. **Escolha um projeto** (use a busca pra filtrar os 36+).
2. Digite no campo de baixo e toque **Enviar** — ou use os **prompts prontos**.
3. Quando o Claude pedir pra rodar algo, aparece o painel de permissão:
   toque **✓ APROVAR** ou **✗ NEGAR**.
4. **‹ Projetos** (canto superior) volta pra trocar de projeto.
   **■ Parar** interrompe a resposta atual.

Ferramentas que só leem (Read, Grep, busca...) são liberadas sozinhas, pra não
te perguntar toda hora. Tudo que mexe em arquivo ou roda comando pede aprovação.

## Personalizar (abra `claude_chat.py`, parte CONFIG no topo)
- `SCAN_ROOTS` / `PROJECT_FOLDERS`: de onde vêm os projetos.
- `QUICK_PROMPTS`: seus prompts favoritos.
- `AUTO_ALLOW_TOOLS`: o que é liberado sem perguntar.
- `SCALE`: aumente (ex.: `1.3`) se os botões/texto estiverem pequenos no celular.

## Diferença pro `claude_touch.py`
- `claude_touch.py` = painel "cego" que manda teclas pro terminal do Claude.
- `claude_chat.py` = **este** — o Python roda o Claude, lê as mensagens e dá os
  botões de aprovar/negar. É o recomendado pro celular.

## Requisitos (já instalados aqui)
- `pip install claude-agent-sdk`
- Claude Code logado (a mesma conta que você já usa).
