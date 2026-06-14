' Lancador do Claude Chat - abre com o console ESCONDIDO (sem janela preta).
' Use "python" (com console oculto) e NAO "pythonw", pois o processo do
' Claude precisa herdar um console para nao abrir uma janela propria.
Dim sh, here
Set sh = CreateObject("WScript.Shell")
here = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\"))
sh.CurrentDirectory = here
sh.Run "python """ & here & "claude_chat.py""", 0, False
