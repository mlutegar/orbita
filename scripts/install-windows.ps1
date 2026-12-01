# Instalador oficial do Orbita para Windows.
#
#   irm https://github.com/mlutegar/orbita/releases/latest/download/install-windows.ps1 | iex
#
# Opcoes (variaveis de ambiente, porque "irm | iex" nao aceita parametros):
#   $env:ORBITA_CHANNEL = 'rc'      pre-versao (rc) mais nova (padrao: estavel)
#   $env:ORBITA_TAG     = 'v0.2.0-rc7'   uma versao especifica
#   $env:ORBITA_DRYRUN  = '1'       valida tudo, mas nao fecha, instala nem abre nada
# Exemplo: $env:ORBITA_CHANNEL='rc'; irm <URL do script> | iex
#
# O que faz (em ordem):
#   1. baixa latest.json e latest.json.sig do Release e confere a assinatura ed25519 com a
#      MESMA chave publica embutida no app; baixa o .exe e confere tamanho e SHA256.
#      Se algo nao bater, PARA sem instalar nada;
#   2. fecha o Orbita se estiver aberto, instala em silencio so para o seu usuario (sem
#      administrador, sem UAC) e abre o Orbita;
#   3. confere se o Claude Code esta instalado e logado (so avisa; nao instala sozinho).
#
# IMPORTANTE: este arquivo e' so ASCII (o PowerShell 5.1 pode ler o download com a
# codificacao errada). Acentos aparecem como \uXXXX e viram letras em U(). Nao salve com acentos.

$script:REPO = 'mlutegar/orbita'
# Preenchido pelo workflow de release no arquivo anexado a cada Release: o script anexado
# instala exatamente aquela versao. Vazio no repositorio (usa ORBITA_CHANNEL).
$script:PINNED_TAG = ''
# Mesma chave publica ed25519 (32 bytes, hex) de cw/updater.py.
$script:PUBKEY_HEX = 'ca70cd4b83e231c7582e487e4ed26dfc43007cbb718bf33cead38b7c741e67c8'
$script:CLAUDE_INSTALL_CMD = 'irm https://claude.ai/install.ps1 | iex'
$script:APP_ID = '{B2E6F1A0-0C3E-4B7A-9E2A-0B17A0000001}_is1'

function U([string]$s) { [regex]::Replace($s, '\\u([0-9a-fA-F]{4})', { param($m) [string][char][Convert]::ToInt32($m.Groups[1].Value, 16) }) }
function Say([string]$m)  { Write-Host ''; Write-Host ('==> ' + (U $m)) -ForegroundColor Cyan }
function Ok([string]$m)   { Write-Host ('   [OK] ' + (U $m)) -ForegroundColor Green }
function Warn([string]$m) { Write-Host ('   [!] ' + (U $m)) -ForegroundColor Yellow }
function Die([string]$m)  { throw (New-Object System.InvalidOperationException (U $m)) }

# Ed25519 (RFC 8032) em C# puro: o PowerShell 5.1 / .NET Framework nao tem ed25519 nativo.
$script:ED_CS = @'
using System;
using System.Numerics;
using System.Security.Cryptography;
public static class OrbitaEd25519 {
  static readonly BigInteger P = BigInteger.Pow(2, 255) - 19;
  static readonly BigInteger Q = BigInteger.Pow(2, 252) + BigInteger.Parse("27742317777372353535851937790883648493");
  static BigInteger Mod(BigInteger a) { var r = BigInteger.Remainder(a, P); return r.Sign < 0 ? r + P : r; }
  static BigInteger Inv(BigInteger a) { return BigInteger.ModPow(Mod(a), P - 2, P); }
  static readonly BigInteger D = Mod(-121665 * Inv(121666));
  static BigInteger Num(byte[] b) { var t = new byte[b.Length + 1]; Array.Copy(b, t, b.Length); return new BigInteger(t); }
  static BigInteger RecoverX(BigInteger y, int sign) {
    if (y >= P) return -1;
    var x2 = Mod((y * y - 1) * Inv(D * y * y + 1));
    if (x2.IsZero) return sign == 1 ? -1 : 0;
    var x = BigInteger.ModPow(x2, (P + 3) / 8, P);
    if (!Mod(x * x - x2).IsZero) x = Mod(x * BigInteger.ModPow(2, (P - 1) / 4, P));
    if (!Mod(x * x - x2).IsZero) return -1;
    if ((int)(x & 1) != sign) x = P - x;
    return x;
  }
  static BigInteger[] Add(BigInteger[] p, BigInteger[] q) {
    var a = Mod((p[1] - p[0]) * (q[1] - q[0])); var b = Mod((p[1] + p[0]) * (q[1] + q[0]));
    var c = Mod(2 * p[3] * q[3] * D); var d = Mod(2 * p[2] * q[2]);
    var e = b - a; var f = d - c; var g = d + c; var h = b + a;
    return new BigInteger[] { Mod(e * f), Mod(g * h), Mod(f * g), Mod(e * h) };
  }
  static BigInteger[] Mul(BigInteger s, BigInteger[] p) {
    var r = new BigInteger[] { 0, 1, 1, 0 };
    while (!s.IsZero) { if (!(s & 1).IsZero) r = Add(r, p); p = Add(p, p); s >>= 1; }
    return r;
  }
  static bool Eq(BigInteger[] p, BigInteger[] q) {
    return Mod(p[0] * q[2] - q[0] * p[2]).IsZero && Mod(p[1] * q[2] - q[1] * p[2]).IsZero;
  }
  static BigInteger[] Dec(byte[] s) {
    if (s.Length != 32) return null;
    var y = Num(s); int sign = (int)((y >> 255) & 1); y = y & ((BigInteger.One << 255) - 1);
    var x = RecoverX(y, sign);
    if (x.Sign < 0) return null;
    return new BigInteger[] { x, y, 1, Mod(x * y) };
  }
  public static bool Verify(byte[] pk, byte[] sig, byte[] msg) {
    if (pk.Length != 32 || sig.Length != 64) return false;
    var gy = Mod(4 * Inv(5)); var gx = RecoverX(gy, 0);
    var G = new BigInteger[] { gx, gy, 1, Mod(gx * gy) };
    var A = Dec(pk); var rb = new byte[32]; Array.Copy(sig, rb, 32); var R = Dec(rb);
    var sb = new byte[32]; Array.Copy(sig, 32, sb, 0, 32); var s = Num(sb);
    if (A == null || R == null || s >= Q) return false;
    var buf = new byte[64 + msg.Length]; Array.Copy(sig, 0, buf, 0, 32); Array.Copy(pk, 0, buf, 32, 32); Array.Copy(msg, 0, buf, 64, msg.Length);
    byte[] hh; using (var sha = SHA512.Create()) { hh = sha.ComputeHash(buf); }
    var h = Num(hh) % Q;
    return Eq(Mul(s, G), Add(R, Mul(h, A)));
  }
}
'@

function HexToBytes([string]$h) {
  $b = New-Object byte[] ($h.Length / 2)
  for ($i = 0; $i -lt $b.Length; $i++) { $b[$i] = [Convert]::ToByte($h.Substring(2 * $i, 2), 16) }
  , $b
}

function Test-Ed25519([byte[]]$Pk, [byte[]]$Sig, [byte[]]$Msg) {
  if (-not ('OrbitaEd25519' -as [type])) { Add-Type -TypeDefinition $script:ED_CS -ReferencedAssemblies 'System.Numerics' }
  try { return [OrbitaEd25519]::Verify($Pk, $Sig, $Msg) } catch { return $false }
}

# Baixa URL para ARQUIVO. BASE que nao comeca com http e' uma pasta local (so no modo de teste).
function Get-Arquivo([string]$Base, [string]$Nome, [string]$Dest) {
  if ($Base -notmatch '^https://') {
    if ($script:TEST -and (Test-Path -LiteralPath (Join-Path $Base $Nome))) { Copy-Item -LiteralPath (Join-Path $Base $Nome) -Destination $Dest; return $true }
    return $false
  }
  try { Invoke-WebRequest -UseBasicParsing -Uri ($Base + '/' + $Nome) -OutFile $Dest -TimeoutSec 900; return $true } catch { return $false }
}

function Close-Orbita {
  $p = @(Get-Process -Name Orbita -ErrorAction SilentlyContinue)
  if ($p.Count -eq 0) { return }
  Say 'Fechando o \u00d3rbita que est\u00e1 aberto...'
  foreach ($x in $p) { try { [void]$x.CloseMainWindow() } catch {} }
  for ($i = 0; $i -lt 10 -and (Get-Process -Name Orbita -ErrorAction SilentlyContinue); $i++) { Start-Sleep -Seconds 1 }
  Get-Process -Name Orbita -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 2
  if (Get-Process -Name Orbita -ErrorAction SilentlyContinue) { Die 'N\u00e3o consegui fechar o \u00d3rbita. Feche-o e rode o comando de novo. Nada foi alterado.' }
  Ok '\u00d3rbita fechado'
}

function Find-Claude {
  $c = Get-Command claude -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($c) { return $c.Source }
  foreach ($p in @((Join-Path $env:USERPROFILE '.local\bin\claude.exe'), (Join-Path $env:LOCALAPPDATA 'Programs\claude\claude.exe'),
                   (Join-Path $env:LOCALAPPDATA 'Programs\Claude\claude.exe'), (Join-Path $env:APPDATA 'npm\claude.cmd'))) {
    if (Test-Path -LiteralPath $p) { return $p }
  }
  return $null
}

function Invoke-ComLimite([string]$Exe, [string[]]$Args2, [int]$Segundos = 25) {
  $job = Start-Job -ScriptBlock { param($e, $a) $o = & $e @a 2>&1 | Out-String; [pscustomobject]@{ Out = $o; Code = $LASTEXITCODE } } -ArgumentList $Exe, (, $Args2)
  if (Wait-Job $job -Timeout $Segundos) { $r = Receive-Job $job; Remove-Job $job -Force; return $r }
  Stop-Job $job; Remove-Job $job -Force; return $null
}

# Interpreta a SAIDA do `claude auth status` (nao so o codigo de saida): 'sim' | 'nao' | 'desconhecido'.
function Get-LoginState([string]$Out, $Code) {
  $low = ([string]$Out).ToLowerInvariant() -replace '\s+', ' '
  if ($low -match '"loggedin"\s*:\s*true') { return 'sim' }
  if ($low -match '"loggedin"\s*:\s*false') { return 'nao' }
  if ($low -match 'not logged in|not signed in|not authenticated|unauthenticated|no active|run /login|claude login|n\u00e3o est\u00e1 logado|nao esta logado') { return 'nao' }
  if ($Code -eq 0 -and $low -match 'logged in as|logged in with|signed in as|authenticated as|login method') { return 'sim' }
  return 'desconhecido'
}

function Test-ClaudeCode {
  Say 'Conferindo o Claude Code...'
  $script:CLAUDE_AVISO = ''
  $cl = Find-Claude
  if (-not $cl) {
    Warn 'Claude Code N\u00c3O est\u00e1 instalado. O \u00d3rbita precisa dele para executar os prompts.'
    $script:CLAUDE_AVISO = (U ('Falta o Claude Code. Instale com o comando oficial e depois rode  claude  para entrar na sua conta:' + "`n   " + $script:CLAUDE_INSTALL_CMD))
    return
  }
  $v = Invoke-ComLimite $cl @('--version')
  $ver = if ($v -and $v.Out) { ($v.Out -split "`r?`n" | Select-Object -First 1).Trim() } else { 'vers\u00e3o desconhecida' }
  Ok ('Claude Code instalado: ' + $ver + ' (' + $cl + ')')
  $a = Invoke-ComLimite $cl @('auth', 'status')
  $estado = Get-LoginState $(if ($a) { $a.Out } else { '' }) $(if ($a) { $a.Code } else { -1 })
  if ($estado -eq 'sim') {
    Ok 'Claude Code logado'
    ($a.Out -split "`r?`n" | Where-Object { $_.Trim() } | Select-Object -First 3) | ForEach-Object { Write-Host ('     ' + $_) }
  } elseif ($estado -eq 'nao') {
    Warn 'Claude Code instalado, mas N\u00c3O est\u00e1 logado.'
    $script:CLAUDE_AVISO = (U 'O Claude Code n\u00e3o est\u00e1 logado. Abra o PowerShell, rode  claude  e conclua o login; depois reabra o \u00d3rbita.')
  } else {
    Warn (U 'N\u00e3o foi poss\u00edvel verificar se o Claude Code est\u00e1 logado.')
    $script:CLAUDE_AVISO = (U 'N\u00e3o foi poss\u00edvel verificar o login do Claude Code. Abra o PowerShell, rode  claude auth status  (ou s\u00f3  claude ) e confira.')
  }
}

function Install-Orbita {
  param([string]$Channel = '', [string]$Tag = '', [bool]$DryRun = $false)
  $ErrorActionPreference = 'Stop'
  $ProgressPreference = 'SilentlyContinue'   # a barra de progresso do PowerShell 5.1 deixa o download MUITO lento
  try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch {}
  $script:TEST = ($env:ORBITA_INSTALL_TEST -eq '1')
  $pubkey = $script:PUBKEY_HEX
  if ($script:TEST -and $env:ORBITA_INSTALL_PUBKEY) { $pubkey = $env:ORBITA_INSTALL_PUBKEY }
  $tmp = Join-Path ([IO.Path]::GetTempPath()) ('orbita-install-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
  try {
    Say 'Instalador do \u00d3rbita para Windows'
    if ($DryRun) { Warn 'Modo dry-run: valido tudo, mas N\u00c3O fecho, instalo nem abro nada.' }
    if ($Channel -and $Channel -notin @('stable', 'rc')) { Die 'ORBITA_CHANNEL deve ser stable ou rc.' }
    if ($Tag -and $Tag -notmatch '^v\d+\.\d+\.\d+(-rc\d+)?$') { Die ('Tag inv\u00e1lida: ' + $Tag + ' (esperado algo como v0.2.0 ou v0.2.0-rc7).') }
    if ($env:OS -ne 'Windows_NT') { Die 'Este script \u00e9 para Windows. No Mac use o install-mac.sh.' }
    if (-not [Environment]::Is64BitOperatingSystem) { Die 'O \u00d3rbita s\u00f3 tem instalador para Windows de 64 bits.' }
    New-Item -ItemType Directory -Path $tmp -Force | Out-Null

    # --- onde esta o Release ---
    $repo = $script:REPO
    if ($script:TEST -and $env:ORBITA_INSTALL_BASE_URL) { $base = $env:ORBITA_INSTALL_BASE_URL.TrimEnd('/', '\'); $onde = "(teste) $base" }
    elseif ($Tag -or (-not $Channel -and $script:PINNED_TAG)) {
      if (-not $Tag) { $Tag = $script:PINNED_TAG }
      $base = "https://github.com/$repo/releases/download/$Tag"; $onde = "vers\u00e3o $Tag"
    }
    elseif ($Channel -eq 'rc') {
      Say 'Procurando a pr\u00e9-vers\u00e3o (rc) mais nova...'
      try { $rel = Invoke-RestMethod -UseBasicParsing -Uri "https://api.github.com/repos/$repo/releases?per_page=30" -Headers @{ 'User-Agent' = 'orbita-install' } }
      catch { Die 'N\u00e3o consegui consultar a lista de vers\u00f5es no GitHub. Confira sua internet e tente de novo.' }
      $first = @($rel | Where-Object { -not $_.draft } | Select-Object -First 1)
      if ($first.Count -eq 0) { Die "N\u00e3o encontrei nenhuma vers\u00e3o publicada em github.com/$repo/releases." }
      $Tag = $first[0].tag_name
      $base = "https://github.com/$repo/releases/download/$Tag"; $onde = "pr\u00e9-vers\u00e3o mais nova: $Tag"
    }
    else { $base = "https://github.com/$repo/releases/latest/download"; $onde = 'vers\u00e3o est\u00e1vel mais nova' }

    Say ("Baixando o manifesto de $onde...")
    $mf = Join-Path $tmp 'latest.json'; $sf = Join-Path $tmp 'latest.json.sig'
    if (-not (Get-Arquivo $base 'latest.json' $mf)) {
      Die ("N\u00e3o consegui baixar o latest.json de $onde." + "`n   Se ainda n\u00e3o existe vers\u00e3o est\u00e1vel, instale a pr\u00e9-vers\u00e3o: `$env:ORBITA_CHANNEL='rc'; irm <URL do script> | iex")
    }
    if (-not (Get-Arquivo $base 'latest.json.sig' $sf)) { Die 'O Release n\u00e3o tem latest.json.sig (assinatura). N\u00e3o instalo vers\u00e3o sem assinatura.' }

    # --- assinatura ed25519 do manifesto ---
    Say 'Conferindo a assinatura do manifesto (ed25519)...'
    $manifestBytes = [IO.File]::ReadAllBytes($mf)
    try { $sig = [Convert]::FromBase64String(([IO.File]::ReadAllText($sf)).Trim()) } catch { $sig = $null }
    # prova que o verificador funciona (vetor 1 da RFC 8032) antes de confiar nele
    $rfcOk = Test-Ed25519 (HexToBytes 'd75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a') `
      (HexToBytes 'e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b') (New-Object byte[] 0)
    if (-not $rfcOk) { Die 'N\u00e3o consegui preparar a verifica\u00e7\u00e3o de assinatura neste computador. N\u00e3o instalei nada.' }
    if (-not $sig -or $sig.Length -ne 64 -or -not (Test-Ed25519 (HexToBytes $pubkey) $sig $manifestBytes)) {
      Die ('ASSINATURA INV\u00c1LIDA no manifesto. N\u00e3o instalei nada: o arquivo pode ter sido adulterado ou corrompido.' + "`n   Tente de novo mais tarde; se persistir, avise o dono do \u00d3rbita.")
    }
    Ok 'assinatura v\u00e1lida'

    # --- escolhe o .exe no manifesto ---
    $m = [Text.Encoding]::UTF8.GetString($manifestBytes) | ConvertFrom-Json
    $versao = [string]$m.version
    if (-not $versao) { Die 'Manifesto sem vers\u00e3o. N\u00e3o instalei nada.' }
    $f = @($m.files | Where-Object { $_.platform -eq 'windows' -and $_.arch -eq 'x86_64' } | Select-Object -First 1)
    if ($f.Count -eq 0) { Die "O Release $versao n\u00e3o tem instalador do Windows. N\u00e3o instalei nada." }
    $nome = [string]$f[0].name; $sha = ([string]$f[0].sha256).ToLower(); $size = [int64]$f[0].size
    if ($nome -notmatch '^Orbita-Setup-[A-Za-z0-9._-]+\.exe$') { Die "Nome de arquivo inesperado no manifesto: $nome" }
    if ($sha -notmatch '^[0-9a-f]{64}$') { Die 'SHA256 inesperado no manifesto. N\u00e3o instalei nada.' }
    Ok "\u00d3rbita $versao - $nome"

    # --- baixa o .exe e confere tamanho e SHA256 ---
    Say "Baixando $nome..."
    $exe = Join-Path $tmp $nome
    if (-not (Get-Arquivo $base $nome $exe)) { Die "N\u00e3o consegui baixar $nome. Nada foi instalado." }
    $tam = (Get-Item -LiteralPath $exe).Length
    if ($tam -ne $size) { Die "Tamanho do instalador ($tam) diferente do manifesto ($size). N\u00e3o instalei nada." }
    $h = (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash.ToLower()
    if ($h -ne $sha) { Die 'SHA256 do instalador N\u00c3O bate com o manifesto assinado. N\u00e3o instalei nada: o arquivo foi alterado ou veio corrompido.' }
    Ok 'SHA256 conferido'

    if ($DryRun) {
      Say 'Plano (dry-run) - nada foi feito:'
      Write-Host (U '   - fecharia o \u00d3rbita se estivesse aberto')
      Write-Host (U "   - rodaria $nome em sil\u00eancio, s\u00f3 para o seu usu\u00e1rio (sem administrador)")
      Write-Host (U '   - abriria o \u00d3rbita (\u00edcone na bandeja, perto do rel\u00f3gio)')
      Write-Host '   - conferiria o Claude Code (claude --version, claude auth status)'
      Test-ClaudeCode
      Ok "dry-run terminou: manifesto, assinatura e SHA256 est\u00e3o corretos para \u00d3rbita $versao."
      return
    }

    # --- fecha, instala, abre ---
    Close-Orbita
    Say 'Instalando em sil\u00eancio (s\u00f3 para o seu usu\u00e1rio)...'
    $log = Join-Path $tmp 'instalador.log'
    $p = Start-Process -FilePath $exe -ArgumentList @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/NORESTARTAPPLICATIONS', '/CURRENTUSER', ('/LOG="' + $log + '"')) -Wait -PassThru
    if ($p.ExitCode -ne 0) {
      $keep = Join-Path ([IO.Path]::GetTempPath()) 'orbita-instalador.log'
      if (Test-Path -LiteralPath $log) { Copy-Item -LiteralPath $log -Destination $keep -Force }
      Die ("O instalador terminou com o c\u00f3digo $($p.ExitCode). Log: $keep")
    }
    Ok 'instalado'

    $dir = $null
    try { $dir = (Get-ItemProperty -Path ('HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\' + $script:APP_ID) -ErrorAction Stop).InstallLocation } catch {}
    $app = $null
    foreach ($d in @($dir, (Join-Path $env:LOCALAPPDATA 'Programs\Orbita'))) {
      if ($d -and (Test-Path -LiteralPath (Join-Path $d 'Orbita.exe'))) { $app = Join-Path $d 'Orbita.exe'; break }
    }
    Say 'Abrindo o \u00d3rbita...'
    $abriu = $false
    if ($app) {
      Start-Process -FilePath $app
      for ($i = 0; $i -lt 20; $i++) { if (Get-Process -Name Orbita -ErrorAction SilentlyContinue) { $abriu = $true; break }; Start-Sleep -Seconds 1 }
    }
    if ($abriu) { Ok '\u00d3rbita aberto (\u00edcone na bandeja, perto do rel\u00f3gio)' }
    else { Warn 'Instalei, mas n\u00e3o vi o \u00d3rbita abrir. Abra pelo menu Iniciar.' }

    Test-ClaudeCode
    Write-Host ''
    Ok "Pronto: \u00d3rbita $versao instalado."
    Write-Host '   Log do Orbita: %APPDATA%\Orbita\claude_web.log'
    if ($script:CLAUDE_AVISO) { Write-Host ''; Write-Host $script:CLAUDE_AVISO -ForegroundColor Yellow }
  }
  catch [System.InvalidOperationException] {
    Write-Host ''; Write-Host ('[ERRO] ' + $_.Exception.Message) -ForegroundColor Red
    $global:LASTEXITCODE = 1
  }
  catch {
    Write-Host ''; Write-Host ((U '[ERRO] Falha inesperada: ') + $_.Exception.Message) -ForegroundColor Red
    $global:LASTEXITCODE = 1
  }
  finally {
    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
  }
}

if (-not $env:ORBITA_INSTALL_NO_AUTORUN) {
  Install-Orbita -Channel ([string]$env:ORBITA_CHANNEL) -Tag ([string]$env:ORBITA_TAG) -DryRun ($env:ORBITA_DRYRUN -eq '1')
}
