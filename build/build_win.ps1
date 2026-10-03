# Build completo do instalador do Órbita no Windows.
# Uso:  powershell -ExecutionPolicy Bypass -File build\build_win.ps1
#
# Etapas: build do frontend -> PyInstaller -> Inno Setup.
# Pré-requisitos: Python + deps, Node/npm, e Inno Setup (iscc no PATH).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot   # raiz do projeto (pai de build\)
Set-Location $root

Write-Host "==> 1/3  Build do frontend (vite)" -ForegroundColor Cyan
npm --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw "falha no build do frontend" }

Write-Host "==> 2/3  PyInstaller (dist\Orbita\)" -ForegroundColor Cyan
if (Test-Path "$root\dist\Orbita") { Remove-Item -Recurse -Force "$root\dist\Orbita" }
pyinstaller --noconfirm build\orbita.spec
if ($LASTEXITCODE -ne 0) { throw "falha no PyInstaller" }

Write-Host "==> 3/3  Inno Setup (build\Output\)" -ForegroundColor Cyan
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue)
if ($null -ne $iscc) { $iscc = $iscc.Source } else {
    $guesses = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"   # instalado via winget (por-usuário)
    )
    $iscc = $guesses | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($null -eq $iscc) {
        Write-Warning "iscc nao encontrado — instalador NAO gerado. dist\Orbita\Orbita.exe ja esta pronto para teste."
        exit 0
    }
}
& $iscc build\installer.iss
if ($LASTEXITCODE -ne 0) { throw "falha no Inno Setup" }

Write-Host "`nOK — instalador em build\Output\" -ForegroundColor Green
