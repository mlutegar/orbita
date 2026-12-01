#!/bin/bash
# Instalador oficial do Órbita para Mac.
#
#   curl -fsSL https://github.com/mlutegar/orbita/releases/latest/download/install-mac.sh | bash
#   curl -fsSL <URL> | bash -s -- --channel rc        # pré-versão (rc) mais nova
#   curl -fsSL <URL> | bash -s -- --dry-run           # valida tudo, não instala nada
#
# O que faz (em ordem):
#   1. descobre se o Mac é Apple (arm64) ou Intel e escolhe o .dmg certo;
#   2. baixa latest.json e latest.json.sig do Release e confere a assinatura ed25519
#      com a MESMA chave pública embutida no app; baixa o .dmg e confere o SHA256.
#      Se algo não bater, PARA sem instalar nada;
#   3. fecha o Órbita se estiver aberto, copia o Orbita.app para /Applications
#      (substitui o anterior), tira a quarentena SÓ do Orbita.app e abre o Órbita;
#   4. confere se o Claude Code está instalado e logado (só avisa; não instala sozinho).
# Não usa sudo. Se /Applications não aceitar escrita, instala em ~/Applications.
#
# Opções: --channel stable|rc (padrão: stable) · --tag vX.Y.Z[-rcN] · --dry-run · --help
# Variáveis só para teste (exigem ORBITA_INSTALL_TEST=1): ORBITA_INSTALL_BASE_URL,
# ORBITA_INSTALL_PUBKEY, ORBITA_INSTALL_ARCH, ORBITA_INSTALL_SKIP_OS.

REPO="mlutegar/orbita"
# Preenchido pelo workflow de release no arquivo anexado a cada Release: o script
# anexado instala exatamente aquela versão. Vazio no repositório (usa --channel).
PINNED_TAG=""
# Mesma chave pública ed25519 (32 bytes, hex) de cw/updater.py.
PUBKEY_HEX="ca70cd4b83e231c7582e487e4ed26dfc43007cbb718bf33cead38b7c741e67c8"
CLAUDE_INSTALL_CMD="curl -fsSL https://claude.ai/install.sh | bash"

main() {
  exec </dev/null   # nada aqui lê o teclado; evita comer o script quando ele vem de "curl | bash"
  set -u
  CHANNEL=""; TAG=""; DRY=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --channel) CHANNEL="${2:-}"; shift 2 || shift ;;
      --channel=*) CHANNEL="${1#*=}"; shift ;;
      --tag) TAG="${2:-}"; shift 2 || shift ;;
      --tag=*) TAG="${1#*=}"; shift ;;
      --dry-run) DRY=1; shift ;;
      -h|--help) sed -n '2,22p' "${BASH_SOURCE[0]:-$0}" 2>/dev/null | sed 's/^# \{0,1\}//'; return 0 ;;
      *) die "opção desconhecida: $1 (use --help)" ;;
    esac
  done
  case "$CHANNEL" in ""|stable|rc) ;; *) die "--channel deve ser stable ou rc" ;; esac
  if [ -n "$TAG" ] && ! printf '%s' "$TAG" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+(-rc[0-9]+)?$'; then
    die "--tag inválida: $TAG (esperado algo como v0.2.0 ou v0.2.0-rc7)"
  fi

  TEST=0; [ "${ORBITA_INSTALL_TEST:-}" = "1" ] && TEST=1
  [ "$TEST" = 1 ] && [ -n "${ORBITA_INSTALL_PUBKEY:-}" ] && PUBKEY_HEX="$ORBITA_INSTALL_PUBKEY"

  say "Instalador do Órbita para Mac"
  [ "$DRY" = 1 ] && warn "Modo --dry-run: valido tudo, mas NÃO fecho, instalo nem abro nada."

  # ── 1. sistema e arquitetura ───────────────────────────────────────────────
  if [ "$(uname -s)" != "Darwin" ] && ! { [ "$TEST" = 1 ] && [ -n "${ORBITA_INSTALL_SKIP_OS:-}" ]; }; then
    die "este script é para Mac. No Windows use o install-windows.ps1."
  fi
  if [ "$TEST" = 1 ] && [ -n "${ORBITA_INSTALL_ARCH:-}" ]; then ARCH="$ORBITA_INSTALL_ARCH"
  elif [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = "1" ]; then ARCH="arm64"   # vale também sob Rosetta
  else ARCH="x86_64"; fi
  case "$ARCH" in arm64) ARCH_NOME="chip Apple (arm64)" ;; x86_64) ARCH_NOME="processador Intel" ;; *) die "arquitetura não suportada: $ARCH" ;; esac
  ok "Mac com $ARCH_NOME"

  TMP="$(mktemp -d /tmp/orbita-install.XXXXXX)" || die "não consegui criar uma pasta temporária"
  MNT=""
  trap cleanup EXIT

  # ── 2. onde está o Release ─────────────────────────────────────────────────
  if [ "$TEST" = 1 ] && [ -n "${ORBITA_INSTALL_BASE_URL:-}" ]; then
    BASE="${ORBITA_INSTALL_BASE_URL%/}"; ONDE="(teste) $BASE"
  elif [ -n "$TAG" ] || { [ -z "$CHANNEL" ] && [ -n "$PINNED_TAG" ]; }; then
    TAG="${TAG:-$PINNED_TAG}"
    BASE="https://github.com/$REPO/releases/download/$TAG"; ONDE="versão $TAG"
  elif [ "$CHANNEL" = "rc" ]; then
    say "Procurando a pré-versão (rc) mais nova…"
    fetch "https://api.github.com/repos/$REPO/releases?per_page=30" "$TMP/releases.json" \
      || die "não consegui consultar a lista de versões no GitHub. Confira sua internet e tente de novo."
    TAG="$(grep -o '"tag_name": *"[^"]*"' "$TMP/releases.json" | head -1 | sed 's/.*: *"\(.*\)"/\1/')"
    [ -n "$TAG" ] || die "não encontrei nenhuma versão publicada em github.com/$REPO/releases."
    BASE="https://github.com/$REPO/releases/download/$TAG"; ONDE="pré-versão mais nova: $TAG"
  else
    BASE="https://github.com/$REPO/releases/latest/download"; ONDE="versão estável mais nova"
  fi
  say "Baixando o manifesto de ${ONDE}…"
  fetch "$BASE/latest.json" "$TMP/latest.json" \
    || die "não consegui baixar o latest.json de $ONDE.
   Se ainda não existe versão estável, instale a pré-versão: acrescente  --channel rc  ao comando
   (ex.: curl -fsSL <URL do script> | bash -s -- --channel rc)."
  fetch "$BASE/latest.json.sig" "$TMP/latest.json.sig" \
    || die "o Release não tem latest.json.sig (assinatura). Não instalo versão sem assinatura."

  # ── 3. assinatura ed25519 do manifesto ─────────────────────────────────────
  say "Conferindo a assinatura do manifesto (ed25519)…"
  verify_signature "$TMP/latest.json" "$TMP/latest.json.sig" "$PUBKEY_HEX" \
    || die "ASSINATURA INVÁLIDA no manifesto. Não instalei nada: o arquivo pode ter sido adulterado ou corrompido.
   Tente de novo mais tarde; se persistir, avise o dono do Órbita."
  ok "assinatura válida (conferida com ${VERIFY_VIA:-?})"

  # ── 4. escolhe o .dmg no manifesto ─────────────────────────────────────────
  VERSAO="$(sed -n 's/^  "version": "\([^"]*\)".*/\1/p' "$TMP/latest.json" | head -1)"
  [ -n "$VERSAO" ] || die "manifesto sem versão. Não instalei nada."
  LINHA="$(awk -v plat=macos -v arch="$ARCH" '
    /^    \{/ { n=""; s=""; z=""; p=""; a="" }
    /^      "name": /     { n=$0; sub(/^      "name": "/,"",n); sub(/",?$/,"",n) }
    /^      "sha256": /   { s=$0; sub(/^      "sha256": "/,"",s); sub(/",?$/,"",s) }
    /^      "size": /     { z=$0; sub(/^      "size": /,"",z); sub(/,$/,"",z) }
    /^      "platform": / { p=$0; sub(/^      "platform": "/,"",p); sub(/",?$/,"",p) }
    /^      "arch": /     { a=$0; sub(/^      "arch": "/,"",a); sub(/",?$/,"",a) }
    /^    \},?$/ { if (p==plat && a==arch) { print n " " s " " z; exit } }
  ' "$TMP/latest.json")"
  [ -n "$LINHA" ] || die "o Release $VERSAO não tem .dmg para $ARCH_NOME. Não instalei nada."
  DMG_NOME="${LINHA%% *}"; RESTO="${LINHA#* }"; DMG_SHA="${RESTO%% *}"; DMG_SIZE="${RESTO#* }"
  printf '%s' "$DMG_NOME" | grep -Eq '^Orbita-[A-Za-z0-9._-]+\.dmg$' || die "nome de arquivo inesperado no manifesto: $DMG_NOME"
  printf '%s' "$DMG_SHA" | grep -Eq '^[0-9a-f]{64}$' || die "SHA256 inesperado no manifesto. Não instalei nada."
  printf '%s' "$DMG_SIZE" | grep -Eq '^[0-9]+$' || die "tamanho inesperado no manifesto. Não instalei nada."
  ok "Órbita $VERSAO · $DMG_NOME"

  # ── 5. baixa o .dmg e confere tamanho e SHA256 ─────────────────────────────
  say "Baixando ${DMG_NOME}…"
  fetch "$BASE/$DMG_NOME" "$TMP/$DMG_NOME" progress \
    || die "não consegui baixar $DMG_NOME. Nada foi instalado."
  TAM="$(wc -c < "$TMP/$DMG_NOME" | tr -d ' ')"
  [ "$TAM" = "$DMG_SIZE" ] || die "tamanho do .dmg ($TAM) diferente do manifesto ($DMG_SIZE). Não instalei nada."
  SHA="$(shasum -a 256 "$TMP/$DMG_NOME" | awk '{print $1}')"
  [ "$SHA" = "$DMG_SHA" ] || die "SHA256 do .dmg NÃO bate com o manifesto assinado. Não instalei nada: o arquivo foi alterado ou veio corrompido."
  ok "SHA256 conferido"

  if [ "$DRY" = 1 ]; then
    say "Plano (dry-run) — nada foi feito:"
    echo "   • fecharia o Órbita se estivesse aberto"
    echo "   • montaria $DMG_NOME e copiaria Orbita.app para /Applications (ou ~/Applications, sem sudo)"
    echo "   • removeria a quarentena só do Orbita.app e abriria o Órbita"
    echo "   • conferiria o Claude Code (claude --version, claude auth status)"
    claude_check
    ok "dry-run terminou: manifesto, assinatura e SHA256 estão corretos para Órbita $VERSAO ($ARCH)."
    return 0
  fi

  # ── 6. fecha, instala, abre ────────────────────────────────────────────────
  close_orbita
  MNT="$TMP/mnt"; mkdir -p "$MNT"
  say "Abrindo o instalador (.dmg)…"
  hdiutil attach "$TMP/$DMG_NOME" -nobrowse -readonly -noverify -mountpoint "$MNT" >/dev/null 2>&1 \
    || { MNT=""; die "não consegui montar o .dmg. Nada foi alterado."; }
  [ -d "$MNT/Orbita.app" ] || die "o .dmg não contém Orbita.app. Nada foi alterado."
  if [ -w /Applications ]; then DEST_DIR="/Applications"
  else DEST_DIR="$HOME/Applications"; mkdir -p "$DEST_DIR"; warn "/Applications não aceita escrita sem senha; instalando em $DEST_DIR."; fi
  DEST="$DEST_DIR/Orbita.app"
  say "Copiando para ${DEST}…"
  NOVO="$DEST.novo.$$"; VELHO="$DEST.velho.$$"
  rm -rf "$NOVO"
  ditto "$MNT/Orbita.app" "$NOVO" || { rm -rf "$NOVO"; die "falha ao copiar o app. A versão anterior (se havia) continua no lugar."; }
  if [ -e "$DEST" ]; then
    mv "$DEST" "$VELHO" || { rm -rf "$NOVO"; die "não consegui substituir o Órbita atual (sem permissão?). Nada foi alterado."; }
  fi
  if ! mv "$NOVO" "$DEST"; then
    [ -e "$VELHO" ] && mv "$VELHO" "$DEST"
    rm -rf "$NOVO"; die "falha ao colocar o novo Orbita.app no lugar. Restaurei a versão anterior."
  fi
  rm -rf "$VELHO"
  hdiutil detach "$MNT" -quiet >/dev/null 2>&1 || hdiutil detach "$MNT" -force -quiet >/dev/null 2>&1
  MNT=""
  ok "Orbita.app instalado em $DEST"

  xattr -dr com.apple.quarantine "$DEST" 2>/dev/null   # só o Orbita.app, nada mais
  ok "quarentena removida só do Orbita.app"

  say "Abrindo o Órbita…"
  ABRIU=0
  if open "$DEST"; then
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
      if pgrep -x Orbita >/dev/null 2>&1; then ABRIU=1; break; fi; sleep 1
    done
  fi
  if [ "$ABRIU" = 1 ]; then ok "Órbita aberto (ícone na barra de menu, no alto da tela)"
  else warn "instalei, mas não vi o Órbita abrir. Abra pela pasta Aplicativos. Se o macOS reclamar, veja Ajustes do Sistema > Privacidade e Segurança > Abrir Mesmo Assim."; fi

  claude_check
  echo
  ok "Pronto: Órbita $VERSAO ($ARCH) instalado."
  echo "   Log do Órbita: ~/Library/Application Support/Orbita/claude_web.log"
  [ -n "${CLAUDE_AVISO:-}" ] && { echo; printf '%s\n' "$CLAUDE_AVISO"; }
  return 0
}

# ── funções ──────────────────────────────────────────────────────────────────
say()  { printf '\n==> %s\n' "$*"; }
ok()   { printf '   ✓ %s\n' "$*"; }
warn() { printf '   ! %s\n' "$*"; }
die()  { printf '\n✗ %s\n' "$*" >&2; exit 1; }

cleanup() {
  if [ -n "${MNT:-}" ] && [ -d "${MNT:-}" ]; then
    hdiutil detach "$MNT" -quiet >/dev/null 2>&1 || hdiutil detach "$MNT" -force -quiet >/dev/null 2>&1
  fi
  [ -n "${TMP:-}" ] && rm -rf "$TMP"
}

# fetch URL DESTINO [progress] — só https (file:// apenas no modo de teste)
fetch() {
  local proto="=https"
  [ "${TEST:-0}" = 1 ] && proto="=https,file"
  local quiet="-sS"; [ "${3:-}" = progress ] && quiet="--progress-bar"
  curl -fL $quiet --proto "$proto" --proto-redir "$proto" --max-time 600 --retry 2 -o "$2" "$1"
}

# roda um comando com limite de tempo (perl existe em todo macOS)
com_limite() {
  local s="$1"; shift
  if command -v perl >/dev/null 2>&1; then perl -e 'alarm shift; exec @ARGV' "$s" "$@"; else "$@"; fi
}

close_orbita() {
  pgrep -x Orbita >/dev/null 2>&1 || return 0
  say "Fechando o Órbita que está aberto…"
  osascript -e 'tell application "Orbita" to quit' >/dev/null 2>&1
  for _ in 1 2 3 4 5 6 7 8 9 10; do pgrep -x Orbita >/dev/null 2>&1 || { ok "Órbita fechado"; return 0; }; sleep 1; done
  pkill -x Orbita 2>/dev/null
  for _ in 1 2 3 4 5; do pgrep -x Orbita >/dev/null 2>&1 || { ok "Órbita encerrado"; return 0; }; sleep 1; done
  pkill -9 -x Orbita 2>/dev/null; sleep 1
  pgrep -x Orbita >/dev/null 2>&1 && die "não consegui fechar o Órbita. Feche-o e rode o comando de novo. Nada foi alterado."
  ok "Órbita encerrado"
}

# ── assinatura ed25519 ───────────────────────────────────────────────────────
# Vetor 1 da RFC 8032 (mensagem vazia): serve para provar que a ferramenta realmente
# verifica ed25519 antes de confiar nela (o openssl/LibreSSL de alguns Macs não verifica).
RFC_PK="d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
RFC_SIG="e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"

# openssl_verify OPENSSL PK_HEX SIG_HEX ARQUIVO
openssl_verify() {
  local ossl="$1" pk="$2" sig="$3" file="$4" w
  w="$(mktemp -d "${TMPDIR:-/tmp}/orbita-ossl.XXXXXX")" || return 1
  printf '302a300506032b6570032100%s' "$pk" | xxd -r -p > "$w/pk.der" 2>/dev/null || { rm -rf "$w"; return 1; }
  printf '%s' "$sig" | xxd -r -p > "$w/sig.bin" 2>/dev/null || { rm -rf "$w"; return 1; }
  "$ossl" pkeyutl -verify -pubin -inkey "$w/pk.der" -keyform DER -rawin -in "$file" -sigfile "$w/sig.bin" >/dev/null 2>&1
  local rc=$?; rm -rf "$w"; return $rc
}

python_verify() {   # python_verify PK_HEX SIG_HEX ARQUIVO  (ed25519 puro, RFC 8032)
  python3 -I - "$1" "$2" "$3" <<'PYEOF' >/dev/null 2>&1
import sys, hashlib
p = 2**255 - 19
d = -121665 * pow(121666, p - 2, p) % p
q = 2**252 + 27742317777372353535851937790883648493
def inv(x): return pow(x, p - 2, p)
def recover_x(y, sign):
    if y >= p: return None
    x2 = (y * y - 1) * inv(d * y * y + 1) % p
    if x2 == 0: return None if sign else 0
    x = pow(x2, (p + 3) // 8, p)
    if (x * x - x2) % p: x = x * pow(2, (p - 1) // 4, p) % p
    if (x * x - x2) % p: return None
    if (x & 1) != sign: x = p - x
    return x
def add(P, Q):
    A = (P[1] - P[0]) * (Q[1] - Q[0]) % p; B = (P[1] + P[0]) * (Q[1] + Q[0]) % p
    C = 2 * P[3] * Q[3] * d % p; D = 2 * P[2] * Q[2] % p
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % p, G * H % p, F * G % p, E * H % p)
def mul(s, P):
    Q = (0, 1, 1, 0)
    while s:
        if s & 1: Q = add(Q, P)
        P = add(P, P); s >>= 1
    return Q
def eq(P, Q): return (P[0] * Q[2] - Q[0] * P[2]) % p == 0 and (P[1] * Q[2] - Q[1] * P[2]) % p == 0
def dec(s):
    if len(s) != 32: return None
    y = int.from_bytes(s, "little"); sign = y >> 255; y &= (1 << 255) - 1
    x = recover_x(y, sign)
    return None if x is None else (x, y, 1, x * y % p)
gy = 4 * inv(5) % p; gx = recover_x(gy, 0); G = (gx, gy, 1, gx * gy % p)
pk = bytes.fromhex(sys.argv[1]); sig = bytes.fromhex(sys.argv[2]); msg = open(sys.argv[3], "rb").read()
A = dec(pk); R = dec(sig[:32]); s = int.from_bytes(sig[32:], "little")
if len(sig) != 64 or A is None or R is None or s >= q: sys.exit(1)
h = int.from_bytes(hashlib.sha512(sig[:32] + pk + msg).digest(), "little") % q
sys.exit(0 if eq(mul(s, G), add(R, mul(h, A))) else 1)
PYEOF
}

# verify_signature MANIFESTO ARQUIVO_SIG PK_HEX
verify_signature() {
  local msg="$1" sigfile="$2" pk="$3" sighex ossl="" cand empty
  sighex="$(tr -d ' \r\n' < "$sigfile" | openssl base64 -d -A 2>/dev/null | xxd -p -c 256 | tr -d '\n')"
  [ "${#sighex}" = 128 ] || return 1
  empty="$TMP/vazio"; : > "$empty"
  for cand in /usr/bin/openssl /opt/homebrew/opt/openssl@3/bin/openssl /usr/local/opt/openssl@3/bin/openssl "$(command -v openssl 2>/dev/null)"; do
    [ -n "$cand" ] && [ -x "$cand" ] || continue
    if openssl_verify "$cand" "$RFC_PK" "$RFC_SIG" "$empty"; then ossl="$cand"; break; fi
  done
  if [ -n "$ossl" ]; then
    VERIFY_VIA="openssl"
    openssl_verify "$ossl" "$pk" "$sighex" "$msg"; return $?
  fi
  # openssl do sistema não verifica ed25519: usa o Python 3 (se for um Python de verdade)
  if command -v python3 >/dev/null 2>&1 && { [ "$(command -v python3)" != /usr/bin/python3 ] || xcode-select -p >/dev/null 2>&1; }; then
    if python_verify "$RFC_PK" "$RFC_SIG" "$empty"; then
      VERIFY_VIA="python3"
      python_verify "$pk" "$sighex" "$msg"; return $?
    fi
  fi
  printf '   Este Mac não tem uma ferramenta que confira assinatura ed25519 (openssl novo ou Python 3).\n' >&2
  printf '   Instale uma delas (ex.: brew install openssl) e rode de novo, ou use a instalação manual pelo .dmg.\n' >&2
  return 1
}

# Interpreta a SAIDA do `claude auth status` (nao so o codigo de saida): imprime sim | nao | desconhecido.
# JSON ("loggedIn": true/false) quando houver; senao texto; na duvida, desconhecido.
interpretar_login() {
  local out="$1" rc="${2:-0}" low
  low="$(printf '%s' "$out" | tr '[:upper:]' '[:lower:]' | tr -s '[:space:]' ' ')"
  case "$low" in
    *'"loggedin": true'*|*'"loggedin":true'*) echo sim; return 0 ;;
    *'"loggedin": false'*|*'"loggedin":false'*) echo nao; return 0 ;;
  esac
  case "$low" in
    *"not logged in"*|*"not signed in"*|*"not authenticated"*|*"unauthenticated"*|*"no active"*|*"run /login"*|*"claude login"*|*"não está logado"*|*"nao esta logado"*) echo nao; return 0 ;;
  esac
  if [ "$rc" -eq 0 ]; then
    case "$low" in
      *"logged in as"*|*"logged in with"*|*"signed in as"*|*"authenticated as"*|*"login method"*) echo sim; return 0 ;;
    esac
  fi
  echo desconhecido
}

# ── Claude Code ──────────────────────────────────────────────────────────────
claude_check() {
  say "Conferindo o Claude Code…"
  CLAUDE_AVISO=""
  local cl="" c ver st rc
  for c in "$(command -v claude 2>/dev/null)" /opt/homebrew/bin/claude /usr/local/bin/claude "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" "$HOME/.npm-global/bin/claude"; do
    [ -n "$c" ] && [ -x "$c" ] && { cl="$c"; break; }
  done
  if [ -z "$cl" ]; then
    warn "Claude Code NÃO está instalado. O Órbita precisa dele para executar os prompts."
    CLAUDE_AVISO="Falta o Claude Code. Instale com o comando oficial e depois rode  claude  para entrar na sua conta:
   $CLAUDE_INSTALL_CMD"
    return 0
  fi
  ver="$(com_limite 20 "$cl" --version 2>/dev/null | head -1)"
  ok "Claude Code instalado: ${ver:-versão desconhecida} ($cl)"
  st="$(com_limite 20 "$cl" auth status 2>&1)"; rc=$?
  case "$(interpretar_login "$st" "$rc")" in
    sim)
      ok "Claude Code logado"
      printf '%s
' "$st" | head -3 | sed 's/^/     /'
      ;;
    nao)
      warn "Claude Code instalado, mas NÃO está logado."
      CLAUDE_AVISO="O Claude Code não está logado. Abra o Terminal, rode  claude  e conclua o login; depois reabra o Órbita."
      ;;
    *)
      warn "Não foi possível verificar se o Claude Code está logado."
      CLAUDE_AVISO="Não foi possível verificar o login do Claude Code. Abra o Terminal, rode  claude auth status  (ou só  claude ) e confira."
      ;;
  esac
}

main "$@"
exit $?
