@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Anonymisierer - Schleuse

if not exist "venv\Scripts\python.exe" (
  echo Bitte zuerst einmal start.bat starten, damit alles eingerichtet wird.
  pause
  exit /b 1
)

rem Beim ersten Start den Schutz-Hook in Claude Code eintragen
if not exist "%USERPROFILE%\.anonymisierer\schleuse.json" (
  venv\Scripts\python schleuse.py hook-einrichten
  echo.
)

venv\Scripts\python schleuse.py %*
pause
