# 6 - Executável e Instalador (GitHub Release)

Voltar ao [[0-Painel]].

Empacotar o **Órbita** como aplicativo instalável, publicável no **GitHub Releases**:
no Windows um `.exe` de setup que instala em *Program Files*; no Mac um `.app`/`.dmg`
que vai para *Applications*. Ao abrir, sobe o servidor na 8765 e abre o navegador.

## Como funciona
- **PyInstaller** congela o Python + dependências + o frontend já buildado (`static/`)
  numa pasta `dist/Orbita/` (modo *onedir*).
- **Inno Setup** (Windows) embrulha essa pasta num instalador que vai pra Program Files.
- No Mac, PyInstaller gera o `Orbita.app` e o `create-dmg` embala num `.dmg`.

## Mudanças no código (`claude_web.py`)
- Detecta modo congelado via `sys.frozen` / `sys._MEIPASS` (`_FROZEN`, `_HERE`, `_APP_DIR`).
- **`DATA_DIR` gravável**: como Program Files é somente-leitura, quando instalado os dados
  (`claude_web_*.json`, anexos) vão para uma pasta do usuário:
  - Windows: `%APPDATA%\Orbita`
  - macOS: `~/Library/Application Support/Orbita`
  - Linux: `$XDG_DATA_HOME/Orbita`
  Em modo fonte (dev) continua ao lado do `.py`. Sempre sobrescritível por `CLAUDE_WEB_DATA_DIR`.
- `.env` é lido também de `DATA_DIR` (o usuário edita a `ANTHROPIC_API_KEY` lá no app instalado).
- `_maybe_build_frontend()` e o `--reload` são desligados quando congelado (não há `frontend/src`).

## Pré-requisitos que NÃO são embutidos
Os CLIs **`claude`** e **`codex`** continuam externos (o `claude` depende de Node, inviável embutir).
O app os localiza no PATH; precisam estar instalados. PostgreSQL (login) e Tailscale (acesso remoto)
seguem opcionais e externos.

## Como buildar
Arquivos em `build/`:
- `build/orbita.spec` — spec do PyInstaller (empacota `static/`, hiddenimports de uvicorn/asyncpg/etc).
- `build/installer.iss` — script Inno Setup (Windows).
- `build/build_win.ps1` — automatiza frontend → PyInstaller → Inno Setup.
- `build/build_mac.sh` — equivalente no Mac (rodar **num Mac**; não há cross-compile).
- `requirements-build.txt` — `pyinstaller` (só para build).

```powershell
# Windows
pip install -r requirements.txt -r requirements-build.txt
powershell -ExecutionPolicy Bypass -File build\build_win.ps1
# -> dist\Orbita\Orbita.exe  e  build\Output\Orbita-Setup-x.y.z.exe
```

> O `iscc` (Inno Setup) é instalado à parte. Sem ele, o `build_win.ps1` ainda gera o
> `dist\Orbita\Orbita.exe` testável, só não cria o instalador.

## Publicar
Subir `Orbita-Setup-x.y.z.exe` (e, buildado num Mac, `Orbita-x.y.z.dmg`) no GitHub Releases.
Fase 2 opcional: GitHub Actions (`windows-latest` + `macos-latest`) buildando a cada tag `v*`.

## Status (testado)
- ✅ Frontend buildado e empacotado; `Orbita.exe` roda a partir de **qualquer pasta** (independe do cwd).
- ✅ Servidor responde HTTP 200; assets (`/assets/*.js`, css) carregam do bundle.
- ✅ Dados gravados em `%APPDATA%\Orbita` (não ao lado do .exe).
- ✅ **Instalador Windows gerado**: `build/Output/Orbita-Setup-0.1.0.exe` (~255 MB),
  via Inno Setup 6 (instalado com `winget install JRSoftware.InnoSetup`).
- ✅ `README.md` na raiz documenta instalação e build (para o GitHub).
- ⏳ `.dmg` do Mac: rodar `build/build_mac.sh` **num Mac** (sem cross-compile).
- ⏳ Publicar o `.exe` nos GitHub Releases (`gh release create v0.1.0 ...`).
