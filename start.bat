@echo off
title CAIXA - Assistente de Decisoes RAG Offline
cd /d "%~dp0"
echo ===============================================================
echo   CAIXA ECONOMICA FEDERAL - ASSISTENTE RAG (100%% OFFLINE)
echo ===============================================================
echo.
echo Iniciando servidor local e interface segura...
python run.py
pause
