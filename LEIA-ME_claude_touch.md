# Claude Touch 📱

Painel de botões **grandes** pra mexer no Claude Code pelo celular, via acesso
remoto (AnyDesk, TeamViewer, RDP, Chrome Remote Desktop...).

## Como abrir
Dê duplo-clique (ou toque) em **`Claude Touch.bat`**.
Abre uma janela maximizada com botões grandes por cima do terminal.

## Como usar (fluxo no celular)
1. Toque num botão de **PROJETO** → abre o `claude` já na pasta certa.
2. Quando o Claude perguntar algo (Yes/No, permitir comando), use os botões de
   **CONTROLE**: `✓ CONFIRMAR`, `✗ CANCELAR`, setas, `Opção 1/2/3`, `Ctrl+C`.
3. Use os **PROMPTS PRONTOS** ou o campo **DIGITAR** pra mandar texto sem brigar
   com o teclado do terminal.

A barra de cima mostra a **sessão ativa** (verde = pronto). Se ela ficar laranja
ou as teclas não chegarem, toque em **Procurar janela**.

## Personalizar (abra `claude_touch.py`, parte CONFIG no topo)
- `PROJECT_FOLDERS`: as pastas que viram botão.
- `SCAN_ROOTS`: aponte uma pasta-mãe e **cada subpasta** vira botão sozinha.
- `QUICK_PROMPTS`: seus prompts favoritos.
- `SCALE`: aumente (ex.: `1.3`) se os botões ainda estiverem pequenos no celular.

## Observações
- Só usa Python + tkinter (já vem no Windows). **Sem `pip install`.**
- Os botões de controle mandam a tecla pra **última janela do Claude aberta**.
  Pra trocar de sessão, abra o projeto de novo ou use **Procurar janela**.
- Se nada acontecer ao tocar, confirme que o Python está instalado
  (`python --version` no terminal).
