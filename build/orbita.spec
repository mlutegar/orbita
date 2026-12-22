# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec do Órbita (gerenciar_claude_no_iphone).
#
# Build:
#   build\build_win.ps1 cria o venv limpo e instala so estas dependencias
#   npm --prefix frontend run build        # gera static/ atualizado
#   pyinstaller build/orbita.spec          # saída em dist/Orbita/
#
# Modo onedir (pasta) — inicia mais rápido e é mais fácil de depurar que onefile.
import os
import sys
from PyInstaller.utils.hooks import collect_submodules

# A spec roda com cwd = raiz do projeto (onde fica claude_web.py).
ROOT = os.path.abspath(os.getcwd())
sys.path.insert(0, ROOT)

# static/ = frontend React já buildado; precisa ir junto no pacote.
datas = [(os.path.join(ROOT, "static"), "static"),
         (os.path.join(ROOT, "THIRD_PARTY_NOTICES.txt"), "."),
         # fonte unica da versao: cw/version.py le este arquivo em tempo de execucao (P48)
         (os.path.join(ROOT, "VERSION"), ".")]

# Dependências que o PyInstaller não descobre sozinho (import dinâmico).
hiddenimports = []
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("claude_agent_sdk")
for mod in ("asyncpg", "bcrypt", "dotenv", "sse_starlette", "multipart",
            "pystray", "PIL.Image", "edge_tts", "aiohttp", "claude_web_db_sqlite",
            "cryptography.hazmat.primitives.asymmetric.ed25519"):
    hiddenimports.append(mod)
# Módulos locais do próprio projeto.
for mod in ("claude_web_db", "claude_web_db_sqlite", "cw", "cw.procutils",
            "cw.netutils", "cw.tray", "cw.appwindow", "cw.version", "cw.updater",
            "cw.claude_runtime", "cw.run_tracker"):
    hiddenimports.append(mod)
# Backend da bandeja por plataforma (pystray escolhe em runtime).
# Janela propria (pywebview): o hook do pyinstaller-hooks-contrib leva as DLLs do
# WebView2 e do pythonnet; os backends sao importados dinamicamente -> explicitos.
hiddenimports.append("webview")
if sys.platform == "win32":
    hiddenimports += ["pystray._win32", "webview.platforms.edgechromium",
                      "webview.platforms.winforms", "clr_loader", "pythonnet"]
elif sys.platform == "darwin":
    hiddenimports += ["pystray._darwin", "rumps", "webview.platforms.cocoa"]
# Codex é opcional — só inclui se estiver instalado.
try:
    import codex  # noqa: F401
    hiddenimports += collect_submodules("codex")
except Exception:
    pass

_icon = os.path.join(ROOT, "build",
                     "orbita.icns" if sys.platform == "darwin" else "orbita.ico")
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
    console=False,         # app de bandeja: logs em DATA_DIR/orbita.log (claude_web.py)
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

if sys.platform == "darwin":
    # .app com janela propria: aparece no Dock (sem LSUIElement) e, em paralelo,
    # fica na barra de menu (fechar a janela nao encerra).
    app = BUNDLE(
        coll,
        name="Orbita.app",
        icon=icon,
        bundle_identifier="app.orbita.desktop",
        info_plist={
            "CFBundleName": "Orbita",
            "CFBundleDisplayName": "Orbita",
            "CFBundleShortVersionString": __import__("cw.version", fromlist=["x"]).__version__,
            "NSMicrophoneUsageDescription":
                "O Orbita usa o microfone para transcrever sua voz em texto.",
            "NSHighResolutionCapable": True,
        },
    )
