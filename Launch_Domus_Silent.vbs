Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
pyw = baseDir & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(pyw) Then
    pyw = "pythonw.exe"
End If
WshShell.CurrentDirectory = baseDir & "\pc_host"
WshShell.Run Chr(34) & pyw & Chr(34) & " " & Chr(34) & baseDir & "\pc_host\main.py" & Chr(34), 0, False
