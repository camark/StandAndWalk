' 双击启动，不显示黑色命令行窗口。
Option Explicit
Dim shell, fso, folder, pythonw, script
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
script = fso.BuildPath(folder, "walk_reminder.py")

' 优先使用 Python 启动器；没有安装启动器时再使用 PATH 中的 pythonw.exe。
On Error Resume Next
shell.Run "pyw.exe -3 """ & script & """", 0, False
If Err.Number <> 0 Then
    Err.Clear
    shell.Run "pythonw.exe """ & script & """", 0, False
End If
On Error GoTo 0
