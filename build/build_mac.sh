#!/usr/bin/env bash
# Build do app/.dmg do Órbita no macOS (rodar NUM MAC — não há cross-compile).
# Uso:  bash build/build_mac.sh
# Pré-requisitos: Python + deps, Node/npm, e `create-dmg` (brew install create-dmg).
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> 1/3  Build do frontend (vite)"
npm --prefix frontend run build

echo "==> 2/3  PyInstaller (dist/Orbita.app)"
rm -rf dist/Orbita dist/Orbita.app
pyinstaller --noconfirm --windowed --name Orbita \
  --add-data "static:static" \
  --collect-submodules uvicorn \
  --collect-submodules claude_agent_sdk \
  --hidden-import asyncpg --hidden-import bcrypt --hidden-import dotenv \
  --hidden-import sse_starlette --hidden-import multipart \
  --hidden-import claude_web_db --hidden-import cw \
  claude_web.py

echo "==> 3/3  DMG (dist/Orbita.dmg)"
if command -v create-dmg >/dev/null 2>&1; then
  rm -f dist/Orbita.dmg
  create-dmg --volname "Orbita" --app-drop-link 450 120 \
    dist/Orbita.dmg dist/Orbita.app || true
else
  echo "create-dmg nao instalado — pulei o .dmg. dist/Orbita.app esta pronto."
fi
echo "OK."
