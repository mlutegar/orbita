# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec do Órbita (gerenciar_claude_no_iphone).
#
# Build:
#   pip install -r requirements.txt -r requirements-build.txt
#   npm --prefix frontend run build        # gera static/ atualizado
#   pyinstaller build/orbita.spec          # saída em dist/Orbita/
#
# Modo onedir (pasta) — inicia mais rápido e é mais fácil de depurar que onefile.
import os
from PyInstaller.utils.hooks import collect_submodules

# A spec roda com cwd = raiz do projeto (onde fica claude_web.py).
ROOT = os.path.abspath(os.getcwd())

# static/ = frontend React já buildado; precisa ir junto no pacote.
datas = [(os.path.join(ROOT, "static"), "static")]

# Dependências que o PyInstaller não descobre sozinho (import dinâmico).
hiddenimports = []
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("claude_agent_sdk")
for mod in ("asyncpg", "bcrypt", "dotenv", "sse_starlette", "multipart"):
    hiddenimports.append(mod)
# Módulos locais do próprio projeto.
for mod in ("claude_web_db", "cw", "cw.procutils", "cw.netutils"):
    hiddenimports.append(mod)
# Codex é opcional — só inclui se estiver instalado.
try:
    import codex  # noqa: F401
    hiddenimports += collect_submodules("codex")
except Exception:
    pass

_icon = os.path.join(ROOT, "build", "orbita.ico")
icon = _icon if os.path.exists(_icon) else None

a = Analysis(
    [os.path.join(ROOT, "claude_web.py")],
    pathex=[ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Orbita",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,          # mostra logs/traceback (coerente com _main_guarded)
    disable_windowed_traceback=False,
    icon=icon,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Orbita",
)
