@echo off
rem ============================================================================
rem  update.bat  -  update the app IN PLACE. Only the code (app\) is replaced.
rem                 Your data\config.json, data\results.json and runtime\ are
rem                 left completely untouched.
rem
rem  Two ways to use it:
rem    1) update.bat "C:\path\to\fx-streak-scanner-app.zip"   (manual, offline)
rem    2) update.bat                                          (download latest)
rem
rem  For (2), set RELEASE_URL below once your GitHub repo exists. Until then,
rem  use (1): download the new zip yourself and drag it onto this file.
rem ============================================================================
setlocal enabledelayedexpansion
set "ROOT=%~dp0.."
set "SRC=%~1"

rem ---- EDIT THIS once the GitHub repo is live (next phase) --------------------
set "RELEASE_URL=https://github.com/robinkelvin/fx-streak-scanner/releases/latest/download/fx-streak-scanner-app.zip"
rem ----------------------------------------------------------------------------

set "TMP=%TEMP%\fxs_update_%RANDOM%%RANDOM%"
mkdir "%TMP%" 2>nul

if "%SRC%"=="" (
  echo [update] Downloading latest from:
  echo          %RELEASE_URL%
  powershell -NoProfile -Command ^
    "try { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%RELEASE_URL%' -OutFile '%TMP%\app.zip' } catch { exit 1 }"
  if errorlevel 1 ( echo [update] Download failed. & goto :fail )
  set "SRC=%TMP%\app.zip"
)

if not exist "%SRC%" ( echo [update] Source zip not found: %SRC% & goto :fail )

echo [update] Extracting...
powershell -NoProfile -Command "Expand-Archive -Force '%SRC%' '%TMP%\x'"
if errorlevel 1 ( echo [update] Extract failed. & goto :fail )

rem Locate the new app\ folder inside the archive (zip may wrap it or be it)
set "NEWAPP=%TMP%\x\app"
if not exist "!NEWAPP!\server.py" set "NEWAPP=%TMP%\x"
if not exist "!NEWAPP!\server.py" (
  echo [update] Could not find app\server.py inside the archive. Aborting.
  goto :fail
)

echo [update] Stopping any running scanner (python.exe)...
taskkill /f /im python.exe >nul 2>&1

echo [update] Backing up current app -^> app.bak ...
if exist "%ROOT%\app.bak" rmdir /s /q "%ROOT%\app.bak"
if exist "%ROOT%\app" move "%ROOT%\app" "%ROOT%\app.bak" >nul

echo [update] Installing new app...
move "!NEWAPP!" "%ROOT%\app" >nul
if not exist "%ROOT%\app\server.py" (
  echo [update] Install failed - restoring previous version.
  if exist "%ROOT%\app.bak" move "%ROOT%\app.bak" "%ROOT%\app" >nul
  goto :fail
)

for /f "usebackq delims=" %%v in ("%ROOT%\app\version.txt") do set "NEWVER=%%v"
echo.
echo [update] Done. Now on version !NEWVER!. Your settings were preserved.
echo [update] (Previous version kept in app.bak - delete it when happy.)
rmdir /s /q "%TMP%" 2>nul
pause
exit /b 0

:fail
echo [update] Update aborted. Nothing was changed.
rmdir /s /q "%TMP%" 2>nul
pause
exit /b 1
