' ============================================================================
'  run-hidden.vbs  -  launch run.bat with NO console window.
'  Used for "start automatically at login" so the scanner runs quietly in the
'  background. Stop it from Task Manager (python.exe) if you ever need to.
' ============================================================================
Dim fso, sh, here
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
here = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = here
' 0 = hidden window, False = don't wait
sh.Run "cmd /c """ & fso.BuildPath(here, "run.bat") & """", 0, False
