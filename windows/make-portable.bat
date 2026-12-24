@echo off
rem ============================================================================
rem  make-portable.bat  -  build the portable unzip-and-run package on Windows.
rem  Output: dist\FXStreakScanner-portable-<version>.zip
rem  (No installed.marker -> data lives next to app\. Runtime is bundled if it
rem   has already been fetched; otherwise first run downloads it.)
rem ============================================================================
setlocal enabledelayedexpansion
set "HERE=%~dp0"
set "ROOT=%HERE%.."
for /f "usebackq delims=" %%v in ("%ROOT%\app\version.txt") do set "VER=%%v"
set "STAGE=%TEMP%\fxs_portable_%RANDOM%\FXStreakScanner"
mkdir "%STAGE%\app" "%STAGE%\windows" 2>nul

xcopy "%ROOT%\app" "%STAGE%\app" /e /i /y >nul
for %%f in (run.bat run-hidden.vbs update.bat setup-python.bat) do copy "%ROOT%\windows\%%f" "%STAGE%\windows\" >nul
copy "%ROOT%\README.md" "%STAGE%\" >nul 2>&1
if exist "%ROOT%\runtime\python.exe" xcopy "%ROOT%\runtime" "%STAGE%\runtime" /e /i /y >nul

if not exist "%ROOT%\dist" mkdir "%ROOT%\dist"
set "OUT=%ROOT%\dist\FXStreakScanner-portable-!VER!.zip"
if exist "%OUT%" del "%OUT%"
powershell -NoProfile -Command "Compress-Archive -Path '%STAGE%' -DestinationPath '%OUT%'"
echo [portable] Done -^> dist\FXStreakScanner-portable-!VER!.zip
pause
