Set fso = CreateObject("Scripting.FileSystemObject")
dir = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = dir
q = Chr(34)
sh.Run q & dir & "\venv\Scripts\pythonw.exe" & q & " " & q & dir & "\main.py" & q, 0, False
