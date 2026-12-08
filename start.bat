@echo off
rem Fenster bleibt immer offen (auch bei Fehlern): Skript in "cmd /k" neu starten
if /i not "%~1"=="--innen" (
  cmd /k ""%~f0" --innen"
  exit /b
)
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Anonymisierer

rem Python finden: zuerst den Python-Launcher "py", sonst "python".
rem Der Platzhalter aus dem Microsoft Store zaehlt nicht, daher mit --version pruefen.
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY goto keinpython

rem Beim ersten Start: eigene Umgebung anlegen und Pakete installieren
if exist "venv\Scripts\python.exe" goto modelle
echo Erster Start: Einrichtung laeuft, das dauert einige Minuten ...
%PY% -m venv venv || goto fehler
venv\Scripts\python -m pip install --upgrade pip >nul
venv\Scripts\python -m pip install -r requirements.txt || goto fehler

:modelle
rem Beide Sprachmodelle: jedes erkennt Namen, die das andere uebersieht
venv\Scripts\python -c "import de_core_news_sm" >nul 2>nul && goto modell_gross
echo Kleines Sprachmodell wird geladen ...
venv\Scripts\python -m spacy download de_core_news_sm || goto fehler
:modell_gross
venv\Scripts\python -c "import de_core_news_lg" >nul 2>nul && goto starten
echo Grosses Sprachmodell wird geladen, einmalig ca. 550 MB ...
venv\Scripts\python -m spacy download de_core_news_lg || goto fehler

:starten
echo.
echo Der Anonymisierer oeffnet sich im Browser.
echo Dieses Fenster offen lassen. Zum Beenden das Fenster schliessen,
echo dann wird auch die Zuordnung geloescht.
echo.
venv\Scripts\python gui.py
echo.
echo Der Anonymisierer wurde beendet. Falls oben eine Fehlermeldung steht,
echo bitte die Meldung abfotografieren und weitergeben.
exit /b

:keinpython
echo Python wurde nicht gefunden.
echo Bitte Python 3 von https://www.python.org/downloads/ installieren
echo und dabei "Add python.exe to PATH" ankreuzen. Danach start.bat erneut starten.
exit /b 1

:fehler
echo.
echo Bei der Einrichtung ist ein Fehler aufgetreten, siehe Meldung oben.
echo Ordner "venv" loeschen und start.bat erneut starten.
exit /b 1
