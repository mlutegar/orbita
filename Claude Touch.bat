@echo off
REM Da duplo-clique aqui (ou toque pelo acesso remoto) para abrir o painel.
cd /d "%~dp0"
start "" pythonw "%~dp0claude_touch.py"
