@echo off
rem ============================================================================
rem  setup-python.bat  -  one-time: fetch a self-contained Python into runtime\
rem  No system install, no admin, no PATH changes. ~12 MB download.
rem  Safe to re-run: it skips if runtime\python.exe already exists.
rem ============================================================================
setlocal
set "ROOT=%~dp0.."
set "RT=%ROOT%\runtime"
set "PYVER=3.12.8"
set "ZIPURL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-embed-amd64.zip"

if exist "%RT%\python.exe" (
  echo [setup] Python runtime already present. Nothing to do.
  exit /b 0
)

echo [setup] Downloading embeddable Python %PYVER% ...
if not exist "%RT%" mkdir "%RT%"
powershell -NoProfile -Command ^
  "try { [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%ZIPURL%' -OutFile '%RT%\py.zip' } catch { exit 1 }"
if errorlevel 1 ( echo [setup] Download failed. Check your internet connection. & exit /b 1 )

echo [setup] Extracting ...
powershell -NoProfile -Command "Expand-Archive -Force '%RT%\py.zip' '%RT%'"
if errorlevel 1 ( echo [setup] Extract failed. & exit /b 1 )
del "%RT%\py.zip" >nul 2>&1

if not exist "%RT%\python.exe" ( echo [setup] python.exe missing after extract. & exit /b 1 )
echo [setup] Python runtime ready in runtime\
exit /b 0
