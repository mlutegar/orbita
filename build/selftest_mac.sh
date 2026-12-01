#!/usr/bin/env bash
# Selftest do .dmg no macOS: monta, confere o .app, sobe o binario e bate em
# /api/ping, varre segredos no conteudo montado e desmonta.
# Uso: bash build/selftest_mac.sh dist/Orbita-<versao>-<arch>.dmg
set -uo pipefail
cd "$(dirname "$0")/.."
DMG="${1:?uso: selftest_mac.sh <arquivo.dmg>}"
PORT=8799
MNT="$(mktemp -d)"
PID=""
cleanup() {
  if [ -n "$PID" ]; then kill "$PID" 2>/dev/null; wait "$PID" 2>/dev/null; fi
  hdiutil detach "$MNT" -quiet -force 2>/dev/null
}
trap cleanup EXIT

echo "==> monta $DMG"
hdiutil attach "$DMG" -mountpoint "$MNT" -nobrowse -readonly -quiet || exit 1
APP="$MNT/Orbita.app"
[ -d "$APP" ] || { echo "FALHA: Orbita.app nao existe no dmg"; ls -la "$MNT"; exit 1; }
[ -f "$MNT/Leia antes de abrir.txt" ] || { echo "FALHA: Leia antes de abrir.txt ausente no dmg"; ls -la "$MNT"; exit 1; }
BIN="$APP/Contents/MacOS/Orbita"
[ -x "$BIN" ] || { echo "FALHA: binario ausente"; exit 1; }
file "$BIN"
du -sh "$APP"

echo "==> pywebview empacotado (janela propria)"
find "$APP" -ipath "*webview*" | head -1 | grep -q .   || { echo "FALHA: pywebview nao esta no .app (nada com 'webview' no pacote). Conteudo relevante:"; find "$APP" \( -iname "*webkit*" -o -iname "*objc*" \) | head -10; exit 1; }

echo "==> varredura de segredos no .app montado"
python3 build/scan_secrets.py "$APP" || { echo "FALHA: varredura"; exit 1; }

echo "==> sobe o app (porta $PORT, sem bandeja) e bate em /api/ping"
HOME_TMP="$(mktemp -d)"
HOME="$HOME_TMP" "$BIN" --no-tray --port "$PORT" >"$HOME_TMP/out.log" 2>&1 &
PID=$!
OK=0
for _ in $(seq 1 45); do
  if curl -fsS "http://127.0.0.1:$PORT/api/ping" 2>/dev/null | tee /dev/stderr | grep -q '"ok"'; then OK=1; break; fi
  kill -0 "$PID" 2>/dev/null || break
  sleep 1
done
echo
if [ "$OK" != 1 ]; then
  echo "FALHA: /api/ping nao respondeu. Log do app:"; cat "$HOME_TMP/out.log"; exit 1
fi
echo "SELFTEST OK: $(basename "$DMG")"
