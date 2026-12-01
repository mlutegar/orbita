#!/bin/bash
# Testa scripts/install-mac.sh sem instalar nada: monta um "Release" falso em disco
# (instaladores de mentira + latest.json de verdade, assinado com uma chave de TESTE) e roda
# o script em --dry-run. Confere o caminho feliz (arm64 e Intel) e que o script RECUSA
# manifesto adulterado, assinatura de outra chave, assinatura ausente e SHA256 errado.
# Uso (na raiz do repo): bash scripts/test-install-mac.sh     (precisa de python3 + cryptography)
set -u
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"; command -v "$PY" >/dev/null 2>&1 || PY=python
W="$(mktemp -d /tmp/orbita-testinst.XXXXXX)"; trap 'rm -rf "$W"' EXIT
FALHAS=0
pass() { echo "  OK   $1"; }
fail() { echo "  FALHOU: $1"; FALHAS=$((FALHAS+1)); }

# chave de teste + assinatura (ed25519 "cru", base64, igual ao workflow de release)
cat > "$W/sign.py" <<'EOF'
import base64, sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization as s
mode = sys.argv[1]
if mode == "newkey":
    k = Ed25519PrivateKey.generate()
    open(sys.argv[2], "wb").write(k.private_bytes(s.Encoding.Raw, s.PrivateFormat.Raw, s.NoEncryption()))
    print(k.public_key().public_bytes(s.Encoding.Raw, s.PublicFormat.Raw).hex())
else:
    k = Ed25519PrivateKey.from_private_bytes(open(sys.argv[2], "rb").read())
    open(sys.argv[4], "w").write(base64.b64encode(k.sign(open(sys.argv[3], "rb").read())).decode())
EOF
PUB="$("$PY" "$W/sign.py" newkey "$W/k1.bin")"
PUB2="$("$PY" "$W/sign.py" newkey "$W/k2.bin")"

mkrelease() {   # mkrelease PASTA  -> Release falso, valido
  local d="$1"; mkdir -p "$d/in"
  head -c 4096 /dev/urandom > "$d/in/Orbita-0.2.0-rc7-arm64.dmg"
  head -c 5120 /dev/urandom > "$d/in/Orbita-0.2.0-rc7-intel.dmg"
  head -c 3072 /dev/urandom > "$d/in/Orbita-Setup-0.2.0-rc7.exe"
  "$PY" .github/scripts/build_manifest.py v0.2.0-rc7 mlutegar/orbita "$d/in" "$d/latest.json" >/dev/null || return 1
  "$PY" "$W/sign.py" sign "$W/k1.bin" "$d/latest.json" "$d/latest.json.sig"
  cp "$d"/in/Orbita-* "$d/"
}
roda() {   # roda PASTA ARCH [args...]  (stdout+stderr em $W/out)
  local d="$1" a="$2"; shift 2
  d="$(cygpath -m "$d" 2>/dev/null || echo "$d")"   # so para rodar no Git Bash do Windows
  local archenv=(); [ "$a" = auto ] || archenv=(ORBITA_INSTALL_ARCH="$a")
  env ORBITA_INSTALL_TEST=1 ORBITA_INSTALL_SKIP_OS=1 ${archenv[@]+"${archenv[@]}"} ORBITA_INSTALL_PUBKEY="${PUBKEY:-$PUB}" \
    ORBITA_INSTALL_BASE_URL="file:///${d#/}" bash scripts/install-mac.sh --dry-run "$@" >"$W/out" 2>&1
}

echo "== caminho feliz"
mkrelease "$W/ok"
roda "$W/ok" arm64 && grep -q "arm64.dmg" "$W/out" && pass "dry-run arm64 escolhe o .dmg arm64" || { fail "dry-run arm64"; cat "$W/out"; }
roda "$W/ok" x86_64 && grep -q "intel.dmg" "$W/out" && pass "dry-run Intel escolhe o .dmg intel" || { fail "dry-run Intel"; cat "$W/out"; }
grep -q "assinatura válida" "$W/out" && grep -q "SHA256 conferido" "$W/out" && pass "confere assinatura e SHA256" || fail "faltou conferir assinatura/SHA256"

if [ "$(uname -s)" = Darwin ]; then   # num Mac de verdade: sem forcar a arquitetura
  if [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ]; then ESP=arm64; else ESP=intel; fi
  roda "$W/ok" auto && grep -q "$ESP.dmg" "$W/out" && pass "arquitetura detectada sozinha neste Mac: $ESP" || { fail "deteccao automatica ($ESP)"; cat "$W/out"; }
  grep -o "conferida com [a-z0-9]*" "$W/out" | head -1
fi

echo "== recusas (todas devem falhar sem instalar)"
mkrelease "$W/adult"; sed -i.bak 's/"channel": "rc"/"channel": "xx"/' "$W/adult/latest.json"
roda "$W/adult" arm64 && fail "aceitou manifesto adulterado" || { grep -q "ASSINATURA INVÁLIDA" "$W/out" && pass "recusa manifesto adulterado" || { fail "mensagem de manifesto adulterado"; cat "$W/out"; }; }

mkrelease "$W/outrakey"
PUBKEY="$PUB2" roda "$W/outrakey" arm64 && fail "aceitou assinatura de outra chave" || { grep -q "ASSINATURA INVÁLIDA" "$W/out" && pass "recusa assinatura de outra chave" || fail "mensagem de chave errada"; }

mkrelease "$W/semsig"; rm "$W/semsig/latest.json.sig"
roda "$W/semsig" arm64 && fail "aceitou manifesto sem assinatura" || { grep -q "latest.json.sig" "$W/out" && pass "recusa manifesto sem assinatura" || fail "mensagem de assinatura ausente"; }

mkrelease "$W/sha"; head -c 4096 /dev/urandom > "$W/sha/Orbita-0.2.0-rc7-arm64.dmg"   # mesmo tamanho, conteudo outro
roda "$W/sha" arm64 && fail "aceitou SHA256 errado" || { grep -q "SHA256 do .dmg NÃO bate" "$W/out" && pass "recusa SHA256 errado" || { fail "mensagem de SHA errado"; cat "$W/out"; }; }

mkrelease "$W/tam"; head -c 100 /dev/urandom > "$W/tam/Orbita-0.2.0-rc7-arm64.dmg"
roda "$W/tam" arm64 && fail "aceitou tamanho errado" || { grep -q "tamanho do .dmg" "$W/out" && pass "recusa tamanho errado" || fail "mensagem de tamanho errado"; }

echo "== sem ORBITA_INSTALL_TEST os ganchos de teste nao valem"
ORBITA_INSTALL_SKIP_OS=1 ORBITA_INSTALL_BASE_URL="file://$W/ok" bash scripts/install-mac.sh --dry-run >"$W/out" 2>&1
[ "$(uname -s)" = Darwin ] || { grep -q "é para Mac" "$W/out" && pass "gancho de OS ignorado fora do modo de teste" || fail "gancho de OS valeu sem ORBITA_INSTALL_TEST"; }

echo
[ "$FALHAS" = 0 ] && { echo "TUDO OK"; exit 0; } || { echo "$FALHAS falha(s)"; exit 1; }
