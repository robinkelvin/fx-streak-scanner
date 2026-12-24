; ============================================================================
;  installer.iss  -  Inno Setup script -> builds FXStreakScanner-Setup-X.Y.Z.exe
;
;  Packages the native PyInstaller app (dist\FXStreakScanner\, built from
;  packaging\FXStreakScanner.spec) into a one-click per-user installer.
;
;  Build (from repo root, after PyInstaller has produced dist\FXStreakScanner):
;     ISCC.exe /DAppVer=2.0.0 windows\installer.iss
;
;  Needs Inno Setup 6 (free): https://jrsoftware.org/isdl.php
;  Installs per-user (no admin). The app keeps settings + history in
;  %LOCALAPPDATA%\FXStreakScanner, so the program folder stays replaceable and
;  your data survives every update and reinstall.
; ============================================================================

#ifndef AppVer
  #define AppVer "2.0.0"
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
UninstallDisplayIcon={app}\FXStreakScanner.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup";     Description: "Start FX Streak Scanner automatically when I log in"; GroupDescription: "Startup:"; Flags: unchecked

[Files]
; --- the whole native app folder produced by PyInstaller (exe + _internal + data) ---
Source: "..\dist\FXStreakScanner\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
; --- docs ---
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
Name: "{group}\FX Streak Scanner";            Filename: "{app}\FXStreakScanner.exe"; Comment: "Open the FX Streak Scanner"
Name: "{group}\Uninstall FX Streak Scanner";  Filename: "{uninstallexe}"
Name: "{autodesktop}\FX Streak Scanner";      Filename: "{app}\FXStreakScanner.exe"; Tasks: desktopicon
Name: "{userstartup}\FX Streak Scanner";      Filename: "{app}\FXStreakScanner.exe"; Tasks: startup

[Run]
Filename: "{app}\FXStreakScanner.exe"; Description: "Launch FX Streak Scanner now"; Flags: postinstall nowait skipifsilent

; Note: user data in %LOCALAPPDATA%\FXStreakScanner is intentionally NOT removed on
; uninstall, so your config and history survive. Delete that folder by hand to wipe it.
