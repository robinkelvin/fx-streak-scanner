@echo off
rem ============================================================================
rem  build.bat  -  compile the Windows installer (.exe) on the laptop.
rem  Requires Inno Setup 6 (free): https://jrsoftware.org/isdl.php
rem  Bundles the Python runtime so the installer works fully offline.
rem  Output: dist\FXStreakScanner-Setup-<version>.exe
rem ============================================================================
setlocal enabledelayedexpansion
set "HERE=%~dp0"
set "ROOT=%HERE%.."
for /f "usebackq delims=" %%v in ("%ROOT%\app\version.txt") do set "VER=%%v"
echo [build] FX Streak Scanner v!VER!

if not exist "%ROOT%\runtime\python.exe" (
  echo [build] Fetching Python runtime to bundle into the installer...
  call "%HERE%setup-python.bat" || ( echo [build] runtime setup failed & exit /b 1 )
)

set "ISCC="
for %%p in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe") do if exist %%p set "ISCC=%%~p"
if not defined ISCC (
  echo [build] Inno Setup 6 not found.
  echo         Install it from https://jrsoftware.org/isdl.php then re-run build.bat
  exit /b 1
)

"%ISCC%" /DAppVer=!VER! "%HERE%installer.iss"
if errorlevel 1 ( echo [build] compile failed & exit /b 1 )
echo [build] Done -^> dist\FXStreakScanner-Setup-!VER!.exe
pause
