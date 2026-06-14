@echo off
REM Servidor web do Claude. O endereco aparece nesta janela - abra no celular.
cd /d "%~dp0"
title Claude Web
python "%~dp0claude_web.py"
pause
