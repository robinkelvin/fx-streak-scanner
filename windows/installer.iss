; Turns dist\KKBlue (made by packaging\KKBlue.spec) into the one-click installer
; dist\KKBlue-Setup-X.Y.Z.exe. Needs Inno Setup 6 (free), and then:
;
;    ISCC.exe /DAppVer=3.0.0 windows\installer.iss
;
; It installs for one user, without administrator rights. The trader's own files are in
; %LOCALAPPDATA%\FXStreakScanner, away from the program, and survive updates and uninstalling.
;
; Up to version 2 the app was called FX Streak Scanner. The AppId is still the same, so this
; replaces that version, in its old folder.

#ifndef AppVer
  #error "Pass the version: /DAppVer=X.Y.Z"
#endif

[Setup]
AppId={{B2F1B7B0-FX01-4C1D-9E2A-FXSTREAK00001}
AppName=KKBlue
AppVersion={#AppVer}
AppPublisher=KKBlue
DefaultDirName={autopf}\KKBlue
DefaultGroupName=KKBlue
UsePreviousGroup=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=KKBlue-Setup-{#AppVer}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=KKBlue
UninstallDisplayIcon={app}\KKBlue.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "startup";     Description: "Start KKBlue automatically when I log in"; GroupDescription: "Startup:"; Flags: unchecked

[InstallDelete]
; parts of an older version that the new one no longer has
Type: filesandordirs; Name: "{app}\_internal"
; shortcuts with the old name
Type: files;      Name: "{autoprograms}\FX Streak Scanner\*FX Streak Scanner.lnk"
Type: dirifempty; Name: "{autoprograms}\FX Streak Scanner"
Type: files;      Name: "{autodesktop}\FX Streak Scanner.lnk"
Type: files;      Name: "{userstartup}\FX Streak Scanner.lnk"

[Files]
Source: "..\dist\KKBlue\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
; for those who pinned the old name to the taskbar
Source: "..\dist\KKBlue\KKBlue.exe"; DestDir: "{app}"; DestName: "FXStreakScanner.exe"; Flags: onlyifdestfileexists ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\KKBlue";            Filename: "{app}\KKBlue.exe"; Comment: "Open KKBlue"
Name: "{group}\Uninstall KKBlue";  Filename: "{uninstallexe}"
Name: "{autodesktop}\KKBlue";      Filename: "{app}\KKBlue.exe"; Tasks: desktopicon
Name: "{userstartup}\KKBlue";      Filename: "{app}\KKBlue.exe"; Tasks: startup

[Run]
Filename: "{app}\KKBlue.exe"; Description: "Launch KKBlue now"; Flags: postinstall nowait skipifsilent
