# Testa scripts/install-windows.ps1 sem instalar nada: monta um "Release" falso em disco
# (instalador de mentira + latest.json de verdade, assinado com uma chave de TESTE) e roda o
# script com ORBITA_DRYRUN=1 num PowerShell 5.1 novo (como "irm | iex"). Confere o caminho feliz
# e que o script RECUSA manifesto adulterado, chave errada, assinatura ausente, SHA256 e
# tamanho errados.
# Uso (na raiz do repo): powershell -NoProfile -File scripts\test-install-windows.ps1
#                        (precisa de python + cryptography)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$py = if (Get-Command python -ErrorAction SilentlyContinue) { 'python' } else { 'python3' }
$W = Join-Path ([IO.Path]::GetTempPath()) ('orbita-testinst-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Path $W | Out-Null
$script:falhas = 0
function Pass($m) { Write-Host "  OK   $m" }
function Fail($m) { Write-Host "  FALHOU: $m" -ForegroundColor Red; $script:falhas++ }

@'
import base64, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization as s
if sys.argv[1] == "newkey":
    k = Ed25519PrivateKey.generate()
    open(sys.argv[2], "wb").write(k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption()))
    print(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw).hex())
else:
    k = Ed25519PrivateKey.from_private_bytes(open(sys.argv[2], "rb").read())
    open(sys.argv[4], "w").write(base64.b64encode(k.sign(open(sys.argv[3], "rb").read())).decode())
'@ | Set-Content -Encoding ascii (Join-Path $W 'sign.py')
$sign = Join-Path $W 'sign.py'
$pub = (& $py $sign newkey (Join-Path $W 'k1.bin')).Trim()
$pub2 = (& $py $sign newkey (Join-Path $W 'k2.bin')).Trim()

function Rand([string]$path, [int]$n) { $b = New-Object byte[] $n; (New-Object Random).NextBytes($b); [IO.File]::WriteAllBytes($path, $b) }
function New-Release([string]$name) {
  $d = Join-Path $W $name; $in = Join-Path $d 'in'
  New-Item -ItemType Directory -Path $in -Force | Out-Null
  Rand (Join-Path $in 'Orbita-0.2.0-rc7-arm64.dmg') 4096
  Rand (Join-Path $in 'Orbita-0.2.0-rc7-intel.dmg') 5120
  Rand (Join-Path $in 'Orbita-Setup-0.2.0-rc7.exe') 3072
  & $py .github/scripts/build_manifest.py v0.2.0-rc7 mlutegar/orbita $in (Join-Path $d 'latest.json') | Out-Null
  & $py $sign sign (Join-Path $W 'k1.bin') (Join-Path $d 'latest.json') (Join-Path $d 'latest.json.sig')
  Copy-Item (Join-Path $in '*') $d
  $d
}
function Invoke-Instalador([string]$dir, [string]$pk = $pub) {
  $env:ORBITA_INSTALL_TEST = '1'; $env:ORBITA_INSTALL_BASE_URL = $dir; $env:ORBITA_INSTALL_PUBKEY = $pk; $env:ORBITA_DRYRUN = '1'
  $script = (Resolve-Path 'scripts\install-windows.ps1').Path
  # PowerShell 5.1 novo, como o usuario faria: iex (conteudo do script)
  $out = & powershell.exe -NoProfile -NonInteractive -Command "iex ([IO.File]::ReadAllText('$script'))" 2>&1 | Out-String
  $out
}

try {
  Write-Host '== caminho feliz'
  $d = New-Release 'ok'
  $o = Invoke-Instalador $d
  if ($o -match 'dry-run terminou' -and $o -match 'Orbita-Setup-0.2.0-rc7.exe') { Pass 'dry-run escolhe o .exe do Windows' } else { Fail 'dry-run'; Write-Host $o }
  if ($o -match 'assinatura v.lida' -and $o -match 'SHA256 conferido') { Pass 'confere assinatura e SHA256' } else { Fail 'faltou conferir assinatura/SHA256' }

  Write-Host '== recusas (todas devem falhar sem instalar)'
  $d = New-Release 'adult'
  $f = Join-Path $d 'latest.json'; [IO.File]::WriteAllText($f, ([IO.File]::ReadAllText($f).Replace('"channel": "rc"', '"channel": "xx"')))
  $o = Invoke-Instalador $d
  if ($o -match 'ASSINATURA INV' -and $o -notmatch 'dry-run terminou') { Pass 'recusa manifesto adulterado' } else { Fail 'aceitou manifesto adulterado'; Write-Host $o }

  $d = New-Release 'outrakey'
  $o = Invoke-Instalador $d $pub2
  if ($o -match 'ASSINATURA INV' -and $o -notmatch 'dry-run terminou') { Pass 'recusa assinatura de outra chave' } else { Fail 'aceitou chave errada'; Write-Host $o }

  $d = New-Release 'semsig'; Remove-Item (Join-Path $d 'latest.json.sig')
  $o = Invoke-Instalador $d
  if ($o -match 'latest.json.sig' -and $o -notmatch 'dry-run terminou') { Pass 'recusa manifesto sem assinatura' } else { Fail 'aceitou sem assinatura'; Write-Host $o }

  $d = New-Release 'sha'; Rand (Join-Path $d 'Orbita-Setup-0.2.0-rc7.exe') 3072   # mesmo tamanho, conteudo outro
  $o = Invoke-Instalador $d
  if ($o -match 'SHA256 do instalador N.O bate' -and $o -notmatch 'dry-run terminou') { Pass 'recusa SHA256 errado' } else { Fail 'aceitou SHA256 errado'; Write-Host $o }

  $d = New-Release 'tam'; Rand (Join-Path $d 'Orbita-Setup-0.2.0-rc7.exe') 100
  $o = Invoke-Instalador $d
  if ($o -match 'Tamanho do instalador' -and $o -notmatch 'dry-run terminou') { Pass 'recusa tamanho errado' } else { Fail 'aceitou tamanho errado'; Write-Host $o }

  Write-Host '== arquivo do script e so ASCII (PowerShell 5.1 pode ler com a codificacao errada)'
  $bytes = [IO.File]::ReadAllBytes((Resolve-Path 'scripts\install-windows.ps1').Path)
  if (-not ($bytes | Where-Object { $_ -gt 127 })) { Pass 'ASCII puro' } else { Fail 'install-windows.ps1 tem caracteres nao-ASCII' }
}
finally {
  Remove-Item Env:ORBITA_INSTALL_TEST, Env:ORBITA_INSTALL_BASE_URL, Env:ORBITA_INSTALL_PUBKEY, Env:ORBITA_DRYRUN -ErrorAction SilentlyContinue
  Remove-Item -Recurse -Force $W -ErrorAction SilentlyContinue
}
Write-Host ''
if ($script:falhas -eq 0) { Write-Host 'TUDO OK'; exit 0 } else { Write-Host "$($script:falhas) falha(s)"; exit 1 }
