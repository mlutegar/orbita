# Órbita

Gerenciador web de sessões **Claude Code / Codex** — controle os agentes do seu PC
pelo navegador (inclusive do celular, via Tailscale). Servidor Python/Starlette +
frontend React, servindo em `http://localhost:8765`.

> Uso no dia a dia (endereços, Tailscale, login): veja **[LEIA-ME_claude_web.md](LEIA-ME_claude_web.md)**.

---

## Instalação

### Instalar e abrir com o Claude Code (recomendado)

O Claude Code baixa o script oficial, explica o que ele faz, instala, abre o Órbita e confere se o próprio Claude Code está logado. O script confere a assinatura ed25519 do Release e o SHA256 do instalador; se algo não bater, não instala nada. Não usa `sudo` nem pede senha de administrador.

**Mac:** abra o Terminal, rode `claude` e cole o texto abaixo.

```text
Instale e abra o Órbita neste computador. Baixe o script oficial em https://github.com/mlutegar/orbita/releases/latest/download/install-mac.sh, me mostre em poucas linhas o que ele faz e depois rode. Quando terminar, confirme que o Órbita abriu, que o ícone apareceu na barra de menu e se o Claude Code está logado. Se algo falhar, leia o log do Órbita (~/Library/Application Support/Orbita/claude_web.log) e me explique o problema em português.
```

**Windows:** abra o PowerShell, rode `claude` e cole o texto abaixo.

```text
Instale e abra o Órbita neste computador. Baixe o script oficial em https://github.com/mlutegar/orbita/releases/latest/download/install-windows.ps1, me mostre em poucas linhas o que ele faz e depois rode. Quando terminar, confirme que o Órbita abriu, que o ícone apareceu na bandeja (perto do relógio) e se o Claude Code está logado. Se algo falhar, leia o log do Órbita (%APPDATA%\Orbita\claude_web.log) e me explique o problema em português.
```

**Sem usar o Claude** (comando de uma linha):

```bash
# Mac (Terminal)
curl -fsSL https://github.com/mlutegar/orbita/releases/latest/download/install-mac.sh | bash
```

```powershell
# Windows (PowerShell)
irm https://github.com/mlutegar/orbita/releases/latest/download/install-windows.ps1 | iex
```

Opções: Mac `... | bash -s -- --dry-run` (só valida, não instala) e `--channel rc`; Windows `$env:ORBITA_DRYRUN='1'` e `$env:ORBITA_CHANNEL='rc'` antes do `irm`.

**Pré-versão (rc).** O endereço `releases/latest/...` aponta para a versão **estável** mais nova e só existe depois da primeira versão estável. Enquanto só há pré-versões, use o script do repositório com o canal rc (instala a pré-versão mais nova, com as mesmas verificações):

```bash
curl -fsSL https://raw.githubusercontent.com/mlutegar/orbita/master/scripts/install-mac.sh | bash -s -- --channel rc
```

```powershell
$env:ORBITA_CHANNEL='rc'; irm https://raw.githubusercontent.com/mlutegar/orbita/master/scripts/install-windows.ps1 | iex
```

Para o prompt do Claude Code, use os mesmos textos acima trocando o endereço do script por `https://raw.githubusercontent.com/mlutegar/orbita/master/scripts/install-mac.sh` (Mac, e peça para rodar com `--channel rc`) ou `https://raw.githubusercontent.com/mlutegar/orbita/master/scripts/install-windows.ps1` (Windows, definindo `$env:ORBITA_CHANNEL='rc'` antes). Cada Release também traz os scripts anexados, fixos naquela versão (`.../releases/download/<tag>/install-mac.sh`).

Instalação manual, passo a passo:

### Opção A — Instalador do Windows (manual)

1. Baixe o **`Orbita-Setup-x.y.z.exe`** na página de
   [**Releases**](https://github.com/mlutegar/orbita/releases).
2. Execute e siga o assistente. Ele instala em `C:\Program Files\Orbita` e cria
   atalhos no Menu Iniciar (e, opcionalmente, na Área de Trabalho).
3. Abra o **Órbita** pelo atalho. O servidor sobe na porta 8765 e o navegador abre sozinho.

Os seus dados (configurações, histórico, anexos) ficam em **`%APPDATA%\Orbita`** — não são
apagados ao desinstalar nem ao atualizar.

**Pré-requisitos** (não embutidos no instalador):

- **Claude CLI** — necessário para as sessões do Claude. Instale e autentique com `claude`.
- **Codex CLI** *(opcional)* — para sessões do Codex (`codex login`).
- **PostgreSQL** *(opcional)* — só para o login por e-mail+senha (veja o LEIA-ME).
- **Tailscale** *(opcional)* — para acessar da rua pelo celular. Em Configurações → **Tailscale Connect** o Órbita instalado mostra o status, conecta (por clique), lista seus dispositivos e diagnostica a conexão (veja `docs/brain/P3_TAILSCALE_CONNECT.md`).

Configure sua `ANTHROPIC_API_KEY` criando um arquivo `.env` em `%APPDATA%\Orbita`:

```
ANTHROPIC_API_KEY=sk-ant-...
```

### Opção B — macOS

**Qual arquivo baixar:** Windows baixa o `.exe`; Mac baixa o `.dmg` — `arm64` para chip Apple (M1 a M4) ou `intel` para processador Intel (Menu Apple > Sobre este Mac). Não é preciso usar o Terminal para instalar.

O app ainda não tem assinatura da Apple, então o macOS bloqueia a primeira abertura. No macOS recente o "botão direito > Abrir" não aparece para esse tipo de app (só "Mover para o Lixo"). Passo a passo:

1. Abra o `.dmg` e arraste o **Órbita** para **Aplicativos**.
2. Abra o Órbita pela pasta Aplicativos; o macOS avisa que não pode abri-lo. Clique em **OK**.
3. Vá em **Ajustes do Sistema > Privacidade e Segurança**, role até "Segurança", clique em **Abrir Mesmo Assim** e confirme.

Alternativa (Terminal), com o app já em Aplicativos:

```bash
xattr -dr com.apple.quarantine /Applications/Orbita.app
```

Não digite o nome do `.dmg` ou do `.exe` no Terminal: são instaladores, não comandos. O mesmo passo a passo está no arquivo "Leia antes de abrir" dentro do `.dmg`.
Os dados ficam em `~/Library/Application Support/Orbita`. Mesmos pré-requisitos acima.

### Opção C — Rodar do código-fonte (desenvolvimento)

```bash
pip install -r requirements.txt
npm --prefix frontend install
python claude_web.py            # ou: python claude_web.py --reload
```

---

### Claude Code desatualizado ("does not support this model")

O Órbita instalado **usa o Claude Code do seu computador** (não o embute). Modelos novos exigem versão mínima
(ex.: Opus 5.5 ≥ 2.1.280). Se aparecer *“Claude Code desatualizado”*: Configurações → Diagnóstico → **Motor Claude** →
**Atualizar Claude Code** (ou `claude update` no terminal) → **Verificar compatibilidade** → na aba, **Recuperar sessão**.
O histórico não é apagado. Detalhes: [docs/brain/P1_1_CLAUDE_RUNTIME_RECOVERY.md](docs/brain/P1_1_CLAUDE_RUNTIME_RECOVERY.md).

## Gerar o instalador você mesmo (build)

O build é **por sistema operacional** (não há cross-compile): o `.exe` só compila no
Windows e o `.dmg` só num Mac.

### Windows → `Orbita-Setup-x.y.z.exe`

Pré-requisitos de build:

- Python 3.12 + dependências: `pip install -r requirements.txt -r requirements-build.txt`
- Node/npm (para buildar o frontend)
- **Inno Setup 6** — instale com: `winget install --id JRSoftware.InnoSetup -e`

Rode o script (frontend → PyInstaller → Inno Setup):

```powershell
powershell -ExecutionPolicy Bypass -File build\build_win.ps1
```

Saída:

- `dist\Orbita\Orbita.exe` — app standalone (testável direto).
- `build\Output\Orbita-Setup-x.y.z.exe` — instalador para publicar nos Releases.

> Passo a passo manual, se preferir:
> ```powershell
> npm --prefix frontend run build
> pyinstaller --noconfirm build\orbita.spec
> & "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" build\installer.iss
> ```

### macOS → `Orbita-x.y.z.dmg`

Pré-requisitos: Python 3.12 + deps, Node/npm e `create-dmg` (`brew install create-dmg`).

```bash
bash build/build_mac.sh
```

Saída: `dist/Orbita.app` e `dist/Orbita.dmg`.

### Publicar no GitHub Releases

```bash
gh release create v0.1.0 build/Output/Orbita-Setup-0.1.0.exe --title "Órbita 0.1.0" --notes "..."
# depois, de um Mac:
gh release upload v0.1.0 dist/Orbita.dmg
```

Para versionar: atualize `AppVersion` em `build/installer.iss` (e `OutputBaseFilename` segue junto).

---

## Arquivos de build

| Arquivo | Função |
|---|---|
| `build/orbita.spec` | Spec do PyInstaller (empacota `static/` + hiddenimports). |
| `build/installer.iss` | Script do Inno Setup (instalador Windows). |
| `build/build_win.ps1` | Automatiza o build completo no Windows. |
| `build/build_mac.sh` | Build do `.app`/`.dmg` no macOS. |
| `requirements-build.txt` | Dependências só de build (`pyinstaller`). |

Documentação interna: `obsidian-gerenciar_claude_no_iphone/6-Executavel-e-Instalador.md`.
