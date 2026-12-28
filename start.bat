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

rem Alles Technische liegt im eigenen Benutzerprofil, nicht im Programmordner
rem (keine Adminrechte noetig, nichts landet in OneDrive).
set "BASIS=%LOCALAPPDATA%\Anonymisierer"
set "PYDIR=%BASIS%\python312"
set "VENV=%BASIS%\venv"
set "PYVER=3.12.10"
set "PYURL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe"
if not exist "%BASIS%" mkdir "%BASIS%"

if exist "%VENV%\Scripts\python.exe" goto modelle

rem ---- Schritt 1: eigenes Python (einmalig, ca. 30 MB) ----
set "PY=%PYDIR%\python.exe"
if exist "%PY%" goto venv_anlegen
echo Erster Start: Die Einrichtung dauert etwa 5 bis 10 Minuten.
echo Bitte das Fenster nicht schliessen.
echo.
echo [1/4] Python wird heruntergeladen ...
curl.exe -L --fail -s -o "%BASIS%\python-setup.exe" "%PYURL%"
if errorlevel 1 powershell -NoProfile -Command "Invoke-WebRequest -UseBasicParsing -Uri '%PYURL%' -OutFile '%BASIS%\python-setup.exe'"
if not exist "%BASIS%\python-setup.exe" goto fehler_download
echo [2/4] Python wird fuer diesen Benutzer installiert ...
"%BASIS%\python-setup.exe" /quiet InstallAllUsers=0 TargetDir="%PYDIR%" PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0 AssociateFiles=0
del "%BASIS%\python-setup.exe" >nul 2>nul
if exist "%PY%" goto venv_anlegen
rem Falls Python 3.12 schon anderswo fuer diesen Benutzer installiert war
set "PY="
for /f "delims=" %%P in ('py -3.12 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%P"
if not defined PY goto fehler_python

:venv_anlegen
echo [3/4] Programmpakete werden installiert ...
"%PY%" -m venv "%VENV%" || goto fehler
"%VENV%\Scripts\python" -m pip install --upgrade pip -q
"%VENV%\Scripts\python" -m pip install -q -r requirements.txt || goto fehler

:modelle
rem Beide Sprachmodelle: jedes erkennt Namen, die das andere uebersieht
"%VENV%\Scripts\python" -c "import de_core_news_sm" >nul 2>nul && goto modell_gross
echo [4/4] Kleines Sprachmodell wird geladen ...
"%VENV%\Scripts\python" -m spacy download de_core_news_sm || goto fehler
:modell_gross
rem Liegt die kleine Fassung des grossen Modells bei, entfaellt der Download von 550 MB
if exist "modell\config.cfg" goto starten
"%VENV%\Scripts\python" -c "import de_core_news_lg" >nul 2>nul && goto starten
echo [4/4] Grosses Sprachmodell wird geladen, einmalig ca. 550 MB ...
"%VENV%\Scripts\python" -m spacy download de_core_news_lg || goto fehler

:starten
cls
echo.
echo   Der Anonymisierer oeffnet sich jetzt im Browser.
echo.
echo   Dieses Fenster bitte offen lassen, solange du arbeitest.
echo   Zum Beenden einfach dieses Fenster schliessen -
echo   dann wird auch die Zuordnung der echten Namen geloescht.
echo.
"%VENV%\Scripts\python" gui.py
echo.
echo Der Anonymisierer wurde beendet. Falls oben eine Fehlermeldung steht,
echo bitte abfotografieren und weitergeben.
exit /b

:fehler_download
echo.
echo Python konnte nicht heruntergeladen werden.
echo Bitte pruefen, ob eine Internetverbindung besteht, und start.bat erneut starten.
exit /b 1

:fehler_python
echo.
echo Python konnte nicht installiert werden. Moeglicherweise sperrt dieser
echo Rechner Installationen. Bitte die Meldung abfotografieren und weitergeben.
exit /b 1

:fehler
echo.
echo Bei der Einrichtung ist ein Fehler aufgetreten, siehe Meldung oben.
echo Zum Neuversuch den Ordner "%BASIS%" loeschen und start.bat erneut starten.
exit /b 1
