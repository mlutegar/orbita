## Órbita {{VERSION}}

Versão do Órbita para rodar no seu computador, com instalador e banco de dados embutido (não precisa instalar nada além do Claude Code).

### Qual arquivo baixar

| Sistema | Arquivo |
|---|---|
| Windows 10 ou 11 | [Orbita-Setup-{{VERSION}}.exe](https://github.com/{{REPO}}/releases/download/{{TAG}}/Orbita-Setup-{{VERSION}}.exe) |
<!--MAC-->
| Mac com chip Apple (M1, M2, M3, M4) | [Orbita-{{VERSION}}-arm64.dmg](https://github.com/{{REPO}}/releases/download/{{TAG}}/Orbita-{{VERSION}}-arm64.dmg) |
| Mac com processador Intel | [Orbita-{{VERSION}}-intel.dmg](https://github.com/{{REPO}}/releases/download/{{TAG}}/Orbita-{{VERSION}}-intel.dmg) |

Não sabe qual é o seu Mac? Menu Apple > Sobre este Mac > Chip ou Processador.
<!--/MAC-->

### Antes de instalar

- **Claude Code instalado e logado** no computador. O Órbita usa o Claude Code para executar os prompts.
- **Tailscale (opcional)** no computador e no celular, na mesma conta, para usar o Órbita fora de casa.

### Instalação no Windows

1. Rode o `Orbita-Setup-{{VERSION}}.exe`. Não pede senha de administrador.
2. Se aparecer "O Windows protegeu o computador", clique em **Mais informações > Executar assim mesmo**.
3. O Órbita abre no navegador na tela de **criar administrador**. Crie sua conta.
4. O ícone fica na bandeja, perto do relógio, com: Abrir, Copiar link do celular, Iniciar com o sistema e Sair.
<!--MAC-->

### Instalação no Mac

1. Abra o `.dmg` e arraste o **Órbita** para **Aplicativos**.
2. Na primeira vez, clique com o **botão direito** no app > **Abrir** > **Abrir**.
3. Se aparecer "o app está danificado", rode no Terminal:
   `xattr -dr com.apple.quarantine /Applications/Orbita.app`
4. O Órbita abre no navegador na tela de **criar administrador**. O ícone fica na barra de menu.
<!--/MAC-->

### Novidades

{{CHANGELOG}}

### Onde ficam seus dados

- Windows: `%APPDATA%\Orbita`
<!--MAC-->
- Mac: `~/Library/Application Support/Orbita`
<!--/MAC-->

Desinstalar não apaga seus dados, a não ser que você escolha apagar.

### Problemas conhecidos

- Os instaladores ainda não têm assinatura digital, por isso os avisos de segurança acima.
- Ainda não testado em todos os cenários (porta 8765 já ocupada, Mac Intel em uso real).

Encontrou um problema? Abra uma issue neste repositório.
