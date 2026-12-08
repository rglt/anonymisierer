@echo off
rem Entfernt alles, was start.bat (und ggf. schleuse.bat) eingerichtet hat.
rem Fenster bleibt immer offen (auch bei Fehlern)
if /i not "%~1"=="--innen" (
  cmd /k ""%~f0" --innen"
  exit /b
)
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Anonymisierer entfernen

set "BASIS=%LOCALAPPDATA%\Anonymisierer"
set "PYDIR=%BASIS%\python312"
set "VENV=%BASIS%\venv"
set "SCHLEUSE=%USERPROFILE%\Anonymisierer-Schleuse"
set "CONF=%USERPROFILE%\.anonymisierer"
set "SETTINGS=%USERPROFILE%\.claude\settings.json"

echo.
echo   Anonymisierer entfernen
echo   =======================
echo.
echo   Entfernt wird:
echo   - das fuer den Anonymisierer installierte Python
echo   - Programmpakete und Sprachmodelle (zusammen ca. 1 GB)
echo     im Ordner %BASIS%
echo   - falls eingerichtet: der Schutz-Eintrag fuer Claude Code
echo.
echo   Deine Dokumente werden nicht angeruehrt.
echo   Bitte vorher das schwarze Anonymisierer-Fenster schliessen.
echo.
choice /c JN /n /m "  Jetzt entfernen? [J]a / [N]ein: "
if errorlevel 2 goto abbruch

rem ---- 1. Schutz-Hook aus Claude Code austragen (sonst blockiert er Claude Code) ----
if not exist "%SETTINGS%" goto python
findstr /c:"schutz_hook" "%SETTINGS%" >nul 2>nul || goto python
echo.
echo [1/4] Schutz-Eintrag wird aus Claude Code entfernt ...
copy /y "%SETTINGS%" "%SETTINGS%.vor-deinstallation.bak" >nul
if exist "%VENV%\Scripts\python.exe" (
  "%VENV%\Scripts\python.exe" -c "import json,os;p=os.environ['SETTINGS'];d=json.load(open(p,encoding='utf-8'));h=d.get('hooks',{});g=[x for x in h.get('PreToolUse',[]) if not any('schutz_hook' in h2.get('command','')+' '.join(h2.get('args',[])) for h2 in x.get('hooks',[]))];h.__setitem__('PreToolUse',g) if g else h.pop('PreToolUse',None);d.pop('hooks',None) if 'hooks' in d and not h else None;open(p,'w',encoding='utf-8').write(json.dumps(d,ensure_ascii=False,indent=2))"
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=$env:SETTINGS; $d=Get-Content -Raw -Encoding UTF8 $p | ConvertFrom-Json; if($d.hooks -and $d.hooks.PreToolUse){ $rest=@($d.hooks.PreToolUse | Where-Object { -not (($_.hooks | ForEach-Object { ($_.command + ' ' + ($_.args -join ' ')) }) -match 'schutz_hook') }); if($rest.Count -gt 0){ $d.hooks.PreToolUse=$rest } else { $d.hooks.PSObject.Properties.Remove('PreToolUse') }; if(@($d.hooks.PSObject.Properties).Count -eq 0){ $d.PSObject.Properties.Remove('hooks') } }; [IO.File]::WriteAllText($p, ($d | ConvertTo-Json -Depth 50), (New-Object Text.UTF8Encoding $false))"
)
findstr /c:"schutz_hook" "%SETTINGS%" >nul 2>nul && (
  echo     Konnte nicht automatisch entfernt werden. Bitte in
  echo     %SETTINGS%
  echo     den Eintrag mit "schutz_hook" von Hand loeschen.
) || echo     erledigt ^(Sicherung: settings.json.vor-deinstallation.bak^)

:python
rem ---- 2. Python deinstallieren, aber nur, wenn es von uns in %PYDIR% installiert wurde ----
echo.
echo [2/4] Python wird deinstalliert ...
if not exist "%PYDIR%\python.exe" (
  echo     kein eigenes Python gefunden, uebersprungen
  goto pakete
)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ziel=(Join-Path $env:PYDIR '').TrimEnd('\'); $ip=(Get-ItemProperty 'HKCU:\Software\Python\PythonCore\3.12\InstallPath' -ErrorAction SilentlyContinue).'(default)'; if(-not $ip -or $ip.TrimEnd('\') -ne $ziel){ exit 0 }; $e=Get-ChildItem 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall' | Get-ItemProperty | Where-Object { $_.DisplayName -like 'Python 3.12*' -and $_.QuietUninstallString -and $_.BundleCachePath } | Select-Object -First 1; if($e){ Start-Process cmd -ArgumentList '/c',('\"' + $e.QuietUninstallString + '\"') -Wait -WindowStyle Hidden }"
echo     erledigt

:pakete
rem ---- 3. Programmpakete, Sprachmodelle, Einstellungen ----
echo.
echo [3/4] Programmpakete und Sprachmodelle werden geloescht ...
if exist "%BASIS%" rmdir /s /q "%BASIS%" 2>nul
if exist "%BASIS%" (
  echo     Ordner konnte nicht ganz geloescht werden. Laeuft der Anonymisierer noch?
  echo     Bitte das Fenster schliessen und uninstall.bat erneut starten.
) else echo     erledigt
if exist "%CONF%" rmdir /s /q "%CONF%" 2>nul

rem ---- 4. Schleuse: enthaelt evtl. Originale mit echten Daten, darum extra fragen ----
echo.
echo [4/4] Schleusen-Ordner ...
if not exist "%SCHLEUSE%" (
  echo     nicht vorhanden, uebersprungen
  goto fertig
)
echo     Gefunden: %SCHLEUSE%
echo     Er kann Originale mit echten Daten und deine Ergebnisse enthalten.
echo     Wenn du sie noch brauchst: N waehlen und den Ordner selbst aufraeumen.
choice /c JN /n /m "    Schleusen-Ordner mit ALLEN Dateien endgueltig loeschen? [J]a / [N]ein: "
if errorlevel 2 (
  echo     Ordner bleibt erhalten.
  goto fertig
)
rmdir /s /q "%SCHLEUSE%" 2>nul
if exist "%SCHLEUSE%" (echo     Konnte nicht ganz geloescht werden, bitte von Hand loeschen.) else echo     geloescht

:fertig
echo.
echo   Fertig. Zum Schluss bitte noch diesen Programmordner selbst loeschen:
echo   %~dp0
echo   ^(dieses Fenster schliessen, dann den Ordner in den Papierkorb ziehen^)
echo.
exit /b

:abbruch
echo.
echo   Abgebrochen, es wurde nichts geloescht.
exit /b
