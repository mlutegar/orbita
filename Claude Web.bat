@echo off
REM Servidor web do Claude. O endereco aparece nesta janela - abra no celular.
cd /d "%~dp0"
title Claude Web
python "%~dp0claude_web.py"
REM Só segura a janela se deu erro — num encerramento limpo nao pede nada.
if errorlevel 1 (
  echo.
  echo [!] O servidor encerrou com erro. Veja o motivo acima e em claude_web_crashes.log
  pause
)
