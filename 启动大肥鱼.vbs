Set WshShell = CreateObject("WScript.Shell")

Dim checkWeb, checkPet, webRunning, petRunning
checkWeb = "powershell -NoProfile -WindowStyle Hidden -Command ""if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"""
checkPet = "powershell -NoProfile -WindowStyle Hidden -Command ""if (Get-NetTCPConnection -LocalPort 3080 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"""

webRunning = (WshShell.Run(checkWeb, 0, True) = 0)
petRunning = (WshShell.Run(checkPet, 0, True) = 0)

If Not webRunning Then
  WshShell.CurrentDirectory = "b:\agency_human\software\web"
  WshShell.Run "cmd /c npm run dev", 0, False
  WScript.Sleep 2500
ElseIf Not petRunning Then
  WshShell.CurrentDirectory = "b:\agency_human\dsh-pet\dsh-pet"
  WshShell.Run "cmd /c node lib\standalone.js", 0, False
  WScript.Sleep 1500
End If

WshShell.Run "cmd /c start """" ""http://localhost:8000/web/""", 0, False
