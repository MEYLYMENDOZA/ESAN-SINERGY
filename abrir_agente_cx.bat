@echo off
rem ------------------------------------------------------------
rem  Abre la ventana CX del agente de encuestas (doble clic).
rem  Mientras esta ventana negra siga abierta, la pagina funciona.
rem  Para apagar la pagina: cierra esta ventana (o Ctrl + C).
rem ------------------------------------------------------------
chcp 65001 >nul
title Agente de encuestas - CX
cd /d "%~dp0"
echo.
echo  Encendiendo el agente de encuestas (ventana CX)...
echo  Se abrira en tu navegador: http://127.0.0.1:8080
echo  Para apagarlo, cierra esta ventana.
echo.
python interfaz_cx.py
echo.
echo  La pagina se apago. Si viste un error arriba, copialo y compartelo.
pause
