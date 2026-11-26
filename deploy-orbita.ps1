<#
.SYNOPSIS
  Deploy do Orbita no kvm8 via git: push local -> git pull no servidor -> rebuild -> ping.

.DESCRIPTION
  1. Exige working tree limpo (nada para commitar) e a branch master.
  2. git push origin master
  3. No kvm8 (/root/orbita/app): git pull --ff-only, docker compose build --no-cache,
     docker compose up -d, docker compose ps, docker compose logs --tail=20
  4. Confere GET http://127.0.0.1:8765/api/ping no kvm8.
  Se o pull, o build/up ou o ping falharem, avisa e mostra o comando para voltar ao
  commit anterior. Nao toca em DNS, tuneis, kvm2 nem em outros containers.
  Nao imprime o .env nem tokens.

.PARAMETER UseCache
  Nao usa --no-cache no build (bem mais rapido quando so o codigo mudou).

.EXAMPLE
  .\deploy-orbita.ps1
  .\deploy-orbita.ps1 -UseCache
#>
[CmdletBinding()]
param(
    [string]$Remote  = 'kvm8',
    [string]$AppDir  = '/root/orbita/app',
    [string]$Branch  = 'master',
    [int]$PingTries  = 20,
    [switch]$UseCache
)

$ErrorActionPreference = 'Continue'
Set-Location -LiteralPath $PSScriptRoot

function Write-Step($m) { Write-Host ""; Write-Host "==> $m" -ForegroundColor Cyan }
function Write-Ok($m)   { Write-Host "OK  $m" -ForegroundColor Green }
function Write-Bad($m)  { Write-Host "ERRO $m" -ForegroundColor Red }

function Show-Rollback([string]$prev) {
    Write-Host ""
    Write-Host "Para VOLTAR ao commit anterior no kvm8 ($prev):" -ForegroundColor Yellow
    Write-Host "  ssh $Remote `"cd $AppDir && git reset --hard $prev && docker compose build --no-cache && docker compose up -d`"" -ForegroundColor Yellow
    Write-Host "(equivale a git reset --hard HEAD@{1} se nada mais mexeu no checkout do servidor)" -ForegroundColor DarkYellow
    Write-Host "Logs: ssh $Remote `"cd $AppDir && docker compose logs --tail=100`"" -ForegroundColor DarkYellow
}

# --- 1. working tree limpo e branch certa ---------------------------------
Write-Step "Verificando working tree local"
$dirty = git status --porcelain
if ($LASTEXITCODE -ne 0) { Write-Bad "git status falhou"; exit 1 }
if ($dirty) {
    Write-Bad "ha mudancas nao commitadas. Commit (ou stash) antes do deploy:"
    $dirty | ForEach-Object { Write-Host "   $_" }
    exit 1
}
$branchNow = (git rev-parse --abbrev-ref HEAD).Trim()
if ($branchNow -ne $Branch) { Write-Bad "branch atual e '$branchNow'; o deploy usa '$Branch'."; exit 1 }
$localSha = (git rev-parse --short HEAD).Trim()
Write-Ok "working tree limpo em $Branch ($localSha)"

# --- 2. push ----------------------------------------------------------------
Write-Step "git push origin $Branch"
git push origin $Branch
if ($LASTEXITCODE -ne 0) { Write-Bad "git push falhou. Nada foi alterado no servidor."; exit 1 }
Write-Ok "push concluido"

# --- 3. servidor ------------------------------------------------------------
Write-Step "Commit atual no $Remote (para rollback)"
$prev = (ssh $Remote "cd $AppDir && git rev-parse --short HEAD").Trim()
if ($LASTEXITCODE -ne 0 -or -not $prev) { Write-Bad "nao consegui ler o commit atual no $Remote ($AppDir e um checkout git?)"; exit 1 }
Write-Ok "servidor esta em $prev"

Write-Step "git pull --ff-only no $Remote"
ssh $Remote "cd $AppDir && git pull --ff-only"
if ($LASTEXITCODE -ne 0) {
    Write-Bad "git pull falhou (nada foi reconstruido; o app segue na versao $prev)."
    Show-Rollback $prev
    exit 1
}
$newSha = (ssh $Remote "cd $AppDir && git rev-parse --short HEAD").Trim()
Write-Ok "servidor agora em $newSha"

Write-Step "docker compose build / up"
$build = if ($UseCache) { 'docker compose build' } else { 'docker compose build --no-cache' }
ssh $Remote "cd $AppDir && $build && docker compose up -d && docker compose ps && docker compose logs --tail=20"
if ($LASTEXITCODE -ne 0) {
    Write-Bad "build/up falhou."
    Show-Rollback $prev
    exit 1
}

# --- 4. ping -----------------------------------------------------------------
Write-Step "Conferindo /api/ping no $Remote"
$ok = $false
for ($i = 1; $i -le $PingTries; $i++) {
    $resp = ssh $Remote "curl -s -m5 http://127.0.0.1:8765/api/ping"
    if ($resp -match '"ok"\s*:\s*true') { $ok = $true; break }
    Start-Sleep -Seconds 3
}
if (-not $ok) {
    Write-Bad "/api/ping nao respondeu apos $PingTries tentativas."
    Show-Rollback $prev
    exit 1
}
Write-Ok "ping ok: $resp"
Write-Host ""
Write-Host "Deploy concluido: $prev -> $newSha" -ForegroundColor Green
exit 0
