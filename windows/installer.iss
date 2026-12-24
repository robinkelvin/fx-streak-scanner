; ============================================================================
;  installer.iss  -  Inno Setup script -> builds FXStreakScanner-Setup.exe
;
;  Build it with:   windows\build.bat        (recommended)
;  or directly:     ISCC.exe /DAppVer=1.0.0 installer.iss
;
;  Needs Inno Setup 6 (free): https://jrsoftware.org/isdl.php
;  Installs per-user (no admin). Keeps user data in %LOCALAPPDATA%\FXStreakScanner
;  so the program folder stays read-only and survives reinstalls/updates.
; ============================================================================

#ifndef AppVer
  #define AppVer "1.0.0"
#endif

[Setup]
AppId={{B2F1B7B0-FX01-4C1D-9E2A-FXSTREAK00001}
AppName=FX Streak Scanner
AppVersion={#AppVer}
AppPublisher=FX Streak Scanner
DefaultDirName={autopf}\FXStreakScanner
DefaultGroupName=FX Streak Scanner
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=FXStreakScanner-Setup-{#AppVer}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=FX Streak Scanner

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup";     Description: "Start the scanner automatically when I log in (runs hidden)"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
; --- application code (replaced on every update) ---
Source: "..\app\*";     DestDir: "{app}\app";     Flags: recursesubdirs createallsubdirs ignoreversion
; --- windows helper scripts ---
Source: "..\windows\run.bat";         DestDir: "{app}\windows"; Flags: ignoreversion
Source: "..\windows\run-hidden.vbs";  DestDir: "{app}\windows"; Flags: ignoreversion
Source: "..\windows\update.bat";      DestDir: "{app}\windows"; Flags: ignoreversion
Source: "..\windows\setup-python.bat";DestDir: "{app}\windows"; Flags: ignoreversion
; --- bundled Python runtime, IF it was fetched before building (else first run fetches it) ---
Source: "..\runtime\*";  DestDir: "{app}\runtime"; Flags: recursesubdirs createallsubdirs ignoreversion skipifsourcedoesntexist
; --- marker that tells run.bat this is an installed (not portable) build ---
Source: "installed.marker"; DestDir: "{app}"; DestName: "INSTALLED"; Flags: ignoreversion
; --- docs ---
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\FX Streak Scanner";        Filename: "{app}\windows\run.bat";        WorkingDir: "{app}\windows"; Comment: "Start the scanner and open the dashboard"
Name: "{group}\Check for Updates";        Filename: "{app}\windows\update.bat";     WorkingDir: "{app}\windows"; Comment: "Update the app, keeping your settings"
Name: "{group}\Uninstall FX Streak Scanner"; Filename: "{uninstallexe}"
Name: "{autodesktop}\FX Streak Scanner";  Filename: "{app}\windows\run.bat";        WorkingDir: "{app}\windows"; Tasks: desktopicon
Name: "{userstartup}\FX Streak Scanner";  Filename: "{app}\windows\run-hidden.vbs";  WorkingDir: "{app}\windows"; Tasks: startup

[Run]
Filename: "{app}\windows\run.bat"; Description: "Launch FX Streak Scanner now"; Flags: postinstall nowait skipifsilent shellexec

; Note: user data in %LOCALAPPDATA%\FXStreakScanner is intentionally NOT removed on
; uninstall, so your config and history survive. Delete that folder by hand to wipe it.
