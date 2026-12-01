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
if command -v create-dmg >/dev/null 2>&1; then
  create-dmg --volname "Orbita" --app-drop-link 450 120 "$DMG" dist/Orbita.app
else
  echo "create-dmg nao instalado - usando hdiutil"
  hdiutil create -volname "Orbita" -srcfolder dist/Orbita.app -ov -format UDZO "$DMG"
fi
echo "OK: $DMG"
