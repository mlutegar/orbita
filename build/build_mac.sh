#!/usr/bin/env bash
# Build do Orbita.app / .dmg no macOS (rodar NUM MAC - nao ha cross-compile).
# Uso:  bash build/build_mac.sh
# Gera um pacote da arquitetura da maquina onde roda (arm64 ou x86_64);
# nao ha universal2: no CI cada arquitetura tem o seu job.
# Pre-requisitos: Python 3.12+, Node/npm e `create-dmg` (brew install create-dmg).
set -euo pipefail
cd "$(dirname "$0")/.."

ARCH="$(uname -m)"            # arm64 | x86_64
case "$ARCH" in x86_64) LABEL=intel ;; *) LABEL="$ARCH" ;; esac   # nome do .dmg: arm64 | intel
BASEPY="${PYTHON:-python3}"            # CI: Python do Homebrew (ver release.yml)
VERSION="$("$BASEPY" build/version.py)"   # ORBITA_VERSION (tag no CI) > VERSION

echo "==> 1/5  venv limpo (build/.venv) - $ARCH"
rm -rf build/.venv
"$BASEPY" -m venv build/.venv
PY=build/.venv/bin/python
"$PY" -m pip install --disable-pip-version-check -q --upgrade pip
# setuptools/wheel primeiro + --no-build-isolation: dependencias so-sdist do pywebview.
"$PY" -m pip install --disable-pip-version-check -q setuptools wheel
# Dependencias TRAVADAS (requirements.lock, com hashes): o pacote nao muda por deriva de versoes.
"$PY" -m pip install --disable-pip-version-check -q --no-build-isolation --require-hashes -r requirements.lock
"$PY" -c "import webview, pystray; print('pywebview ok')"

echo "==> 2/5  Build do frontend (vite)"
npm --prefix frontend ci
npm --prefix frontend run build

echo "==> 3/5  PyInstaller (dist/Orbita.app)"
rm -rf dist/Orbita dist/Orbita.app
"$PY" -m PyInstaller --noconfirm --distpath dist --workpath build/orbita build/orbita.spec

echo "==> 4/5  Varredura de segredos no conteudo do pacote"
"$PY" build/scan_secrets.py dist/Orbita.app build/orbita/orbita/PYZ-00.pyz

echo "==> 5/5  DMG (dist/Orbita-${VERSION}-${LABEL}.dmg)"
DMG="dist/Orbita-${VERSION}-${LABEL}.dmg"
rm -f "$DMG"
# Pasta de montagem do dmg: o app + "Leia antes de abrir.txt" (o app nao tem assinatura da Apple;
# o texto explica "Abrir Mesmo Assim"). Fonte unica do texto: build/dmg/LEIA_ANTES_DE_ABRIR.txt.
STAGE="dist/dmg-src"
rm -rf "$STAGE"; mkdir -p "$STAGE"
ditto dist/Orbita.app "$STAGE/Orbita.app"
cp build/dmg/LEIA_ANTES_DE_ABRIR.txt "$STAGE/Leia antes de abrir.txt"
if command -v create-dmg >/dev/null 2>&1; then
  # janela 660x400: app a esquerda, seta (no fundo) e Aplicativos a direita, leia-me embaixo
  create-dmg --volname "Orbita"     --background build/dmg/background.png     --window-size 660 400 --icon-size 96 --text-size 13     --icon "Orbita.app" 180 170     --app-drop-link 480 170     --icon "Leia antes de abrir.txt" 330 335     "$DMG" "$STAGE"
else
  echo "create-dmg nao instalado - usando hdiutil (sem fundo/seta)"
  ln -s /Applications "$STAGE/Applications"
  hdiutil create -volname "Orbita" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
fi
rm -rf "$STAGE"
echo "OK: $DMG"
