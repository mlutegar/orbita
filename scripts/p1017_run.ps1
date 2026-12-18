# P10.1.7: sobe o servidor de teste (CLI FALSO + abas SIMULADAS), roda o E2E e encerra o servidor.
param([string]$Out = "docs/brain/p10-1-7-prints", [int]$Port = 8817, [string]$Data = "C:\tmp\p1017data")
$py = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
if (-not (Test-Path $py)) { $py = ".venv-orbita\Scripts\python.exe" }
$conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($conn) { Stop-Process -Id $conn.OwningProcess -Force; Start-Sleep 2 }
if (Test-Path $Data) { Remove-Item -Recurse -Force $Data }
if (Test-Path "${Data}_proj") { Remove-Item -Recurse -Force "${Data}_proj" }
$env:PYTHONIOENCODING = "utf-8"
$srv = Start-Process -FilePath $py -ArgumentList "scripts/p1017_server.py","--port",$Port,"--data",$Data -PassThru -WindowStyle Hidden -RedirectStandardOutput "$env:TEMP\p1017_srv.log" -RedirectStandardError "$env:TEMP\p1017_srv.err"
for ($i = 0; $i -lt 60; $i++) { Start-Sleep 1; try { Invoke-WebRequest "http://127.0.0.1:$Port/api/obrain/config?t=p1011token" -UseBasicParsing | Out-Null; break } catch {} }
& $py scripts/p1017_e2e.py --out $Out --port $Port --data $Data
$rc = $LASTEXITCODE
$conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($conn) { Stop-Process -Id $conn.OwningProcess -Force }
exit $rc
