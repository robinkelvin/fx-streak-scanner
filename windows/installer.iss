; Turns dist\FXStreakScanner (made by packaging\FXStreakScanner.spec) into the one-click
; installer dist\FXStreakScanner-Setup-X.Y.Z.exe. Needs Inno Setup 6 (free), and then:
;
;    ISCC.exe /DAppVer=3.0.0 windows\installer.iss
;
; It installs for one user, without administrator rights. The trader's own files are in
; %LOCALAPPDATA%\FXStreakScanner, away from the program, and survive updates and uninstalling.

#ifndef AppVer
  #error "Pass the version: /DAppVer=X.Y.Z"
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

[InstallDelete]
; parts of an older version that the new one no longer has
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\FXStreakScanner\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\FX Streak Scanner";            Filename: "{app}\FXStreakScanner.exe"; Comment: "Open the FX Streak Scanner"
Name: "{group}\Uninstall FX Streak Scanner";  Filename: "{uninstallexe}"
Name: "{autodesktop}\FX Streak Scanner";      Filename: "{app}\FXStreakScanner.exe"; Tasks: desktopicon
Name: "{userstartup}\FX Streak Scanner";      Filename: "{app}\FXStreakScanner.exe"; Tasks: startup

[Run]
Filename: "{app}\FXStreakScanner.exe"; Description: "Launch FX Streak Scanner now"; Flags: postinstall nowait skipifsilent
