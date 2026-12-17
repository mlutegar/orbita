# P10.1: sobe um servidor de teste LIMPO (dados descartáveis), roda o E2E e encerra o servidor.
param([string]$Out = "docs/brain/p10-1-prints", [int]$Port = 8801, [string]$Data = "C:\tmp\p101data")
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
$conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($conn) { Stop-Process -Id $conn.OwningProcess -Force; Start-Sleep 2 }
if (Test-Path $Data) { Remove-Item -Recurse -Force $Data }
$env:PYTHONIOENCODING = "utf-8"
$srv = Start-Process -FilePath $py -ArgumentList "scripts/p101_server.py","--port",$Port,"--data",$Data -PassThru -WindowStyle Hidden -RedirectStandardOutput "$env:TEMP\p101_srv.log" -RedirectStandardError "$env:TEMP\p101_srv.err"
for ($i = 0; $i -lt 60; $i++) { Start-Sleep 1; try { Invoke-WebRequest "http://127.0.0.1:$Port/api/obrain/config?t=p101token" -UseBasicParsing | Out-Null; break } catch {} }
& $py scripts/p101_e2e.py --out $Out --port $Port --data $Data
$rc = $LASTEXITCODE
$conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($conn) { Stop-Process -Id $conn.OwningProcess -Force }
exit $rc
