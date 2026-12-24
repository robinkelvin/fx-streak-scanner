@echo off
rem ============================================================================
rem  run.bat  -  start the FX Streak Scanner and open the dashboard.
rem  Works for BOTH the portable folder and the installed build:
rem    * Installed builds carry an "INSTALLED" marker -> data lives in LocalAppData
rem      so Program Files can stay read-only.
rem    * Portable builds keep data\ right next to app\.
rem  Close this window (or Ctrl-C) to stop the scanner.
rem ============================================================================
setlocal
set "ROOT=%~dp0.."

if not defined FXS_DATA_DIR if exist "%ROOT%\INSTALLED" set "FXS_DATA_DIR=%LOCALAPPDATA%\FXStreakScanner"

set "PY=%ROOT%\runtime\python.exe"
if not exist "%PY%" (
  echo [run] First launch - setting up the Python runtime...
  call "%~dp0setup-python.bat" || ( echo [run] Setup failed. & pause & exit /b 1 )
)

rem check GitHub for a newer version and apply it BEFORE the server starts
rem (best-effort: offline/failure just runs the current version; honors auto_update in config)
"%PY%" "%ROOT%\app\selfupdate.py"

rem open the dashboard a couple of seconds after the server starts
start "" cmd /c "timeout /t 2 /nobreak >nul & start """" http://localhost:8777"

echo [run] Starting server... leave this window open. Ctrl-C to stop.
"%PY%" "%ROOT%\app\server.py"
