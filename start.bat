@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Anonymisierer

rem Python finden (Python-Launcher "py" bevorzugt)
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python wurde nicht gefunden.
  echo Bitte Python 3 von https://www.python.org/downloads/ installieren
  echo und dabei "Add python.exe to PATH" ankreuzen. Danach start.bat erneut starten.
  pause
  exit /b 1
)

rem Beim ersten Start: eigene Umgebung anlegen und Pakete installieren
if not exist "venv\Scripts\python.exe" (
  echo Erster Start: Einrichtung laeuft, das dauert einige Minuten ...
  %PY% -m venv venv || goto fehler
  venv\Scripts\python -m pip install --upgrade pip >nul
  venv\Scripts\pip install -r requirements.txt || goto fehler
)
rem Beide Sprachmodelle: jedes erkennt Namen, die das andere uebersieht
venv\Scripts\python -c "import de_core_news_sm" >nul 2>nul
if errorlevel 1 (
  echo Kleines Sprachmodell wird geladen ...
  venv\Scripts\python -m spacy download de_core_news_sm || goto fehler
)
venv\Scripts\python -c "import de_core_news_lg" >nul 2>nul
if errorlevel 1 (
  echo Grosses Sprachmodell wird geladen (einmalig ca. 550 MB) ...
  venv\Scripts\python -m spacy download de_core_news_lg || goto fehler
)

echo.
echo Der Anonymisierer oeffnet sich im Browser.
echo Dieses Fenster offen lassen. Zum Beenden das Fenster schliessen,
echo dann wird auch die Zuordnung geloescht.
echo.
venv\Scripts\python gui.py
goto :eof

:fehler
echo.
echo Bei der Einrichtung ist ein Fehler aufgetreten (siehe oben).
echo Ordner "venv" loeschen und start.bat erneut starten.
pause
exit /b 1
