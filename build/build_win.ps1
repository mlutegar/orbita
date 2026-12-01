# Build completo do instalador do Orbita no Windows.
# Uso:  powershell -ExecutionPolicy Bypass -File build\build_win.ps1
#
# Etapas: venv limpo -> build do frontend -> PyInstaller -> varredura de
# segredos -> Inno Setup. O venv (build\.venv) e recriado do zero a cada build e
# contem SO as dependencias do Orbita (requirements*.txt), nada do Python global.
# Pre-requisitos: Python 3.12+, Node/npm e Inno Setup 6 (iscc).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot   # raiz do projeto (pai de build\)
Set-Location $root

$version = & python build\version.py
if ($LASTEXITCODE -ne 0 -or -not $version) { throw "falha ao resolver a versao" }
Write-Host "Versao: $version" -ForegroundColor Yellow
Write-Host "==> 1/5  venv limpo (build\.venv)" -ForegroundColor Cyan
$venv = "$root\build\.venv"
if (Test-Path $venv) { Remove-Item -Recurse -Force $venv }
python -m venv $venv
if ($LASTEXITCODE -ne 0) { throw "falha ao criar o venv" }
$py = "$venv\Scripts\python.exe"
& $py -m pip install --disable-pip-version-check -q --upgrade pip
# setuptools/wheel primeiro + --no-build-isolation: algumas dependencias (proxy_tools,
# do pywebview) so tem sdist e precisam compilar; assim nao dependem de um 2o download.
& $py -m pip install --disable-pip-version-check -q setuptools wheel
# Dependencias TRAVADAS (requirements.lock, com hashes): o pacote nao muda por deriva de versoes.
& $py -m pip install --disable-pip-version-check -q --no-build-isolation --require-hashes -r requirements.lock
if ($LASTEXITCODE -ne 0) { throw "falha ao instalar dependencias no venv" }
& $py -c "import webview, pystray; print('pywebview', webview.__version__ if hasattr(webview,'__version__') else 'ok')"
if ($LASTEXITCODE -ne 0) { throw "pywebview/pystray nao importam no venv" }

Write-Host "==> 2/5  Build do frontend (vite)" -ForegroundColor Cyan
npm --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw "falha no build do frontend" }

Write-Host "==> 3/5  PyInstaller (dist\Orbita\)" -ForegroundColor Cyan
if (Test-Path "$root\dist\Orbita") { Remove-Item -Recurse -Force "$root\dist\Orbita" }
& $py -m PyInstaller --noconfirm --distpath "$root\dist" --workpath "$root\build\orbita" build\orbita.spec
if ($LASTEXITCODE -ne 0) { throw "falha no PyInstaller" }

# A janela propria depende do WebView2Loader.dll empacotado pelo hook do pywebview.
$loader = Get-ChildItem -Path "$root\dist\Orbita" -Recurse -Filter "WebView2Loader.dll" -ErrorAction SilentlyContinue | Select-Object -First 1
if ($null -eq $loader) { throw "WebView2Loader.dll nao entrou no pacote (pywebview mal empacotado)" }

Write-Host "==> 4/5  Varredura de segredos no conteudo do pacote" -ForegroundColor Cyan
& $py build\scan_secrets.py "$root\dist\Orbita" "$root\build\orbita\orbita\PYZ-00.pyz"
if ($LASTEXITCODE -ne 0) { throw "segredos encontrados no pacote - build abortado" }

Write-Host "==> 5/5  Inno Setup (build\Output\)" -ForegroundColor Cyan
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue)
if ($null -ne $iscc) { $iscc = $iscc.Source } else {
    $guesses = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"   # instalado via winget (por-usuario)
    )
    $iscc = $guesses | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($null -eq $iscc) {
        Write-Warning "iscc nao encontrado - instalador NAO gerado. dist\Orbita\Orbita.exe ja esta pronto para teste."
        exit 0
    }
}
& $iscc "/DAppVersion=$version" build\installer.iss
if ($LASTEXITCODE -ne 0) { throw "falha no Inno Setup" }

Write-Host "`nOK - instalador em build\Output\" -ForegroundColor Green
