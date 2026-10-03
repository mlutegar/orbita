# 0 - Painel — gerenciar_claude_no_iphone (Órbita)

Vault de documentação do **Órbita** — gerenciador web de sessões Claude/Codex/Gemini
(servidor Python/Starlette em `:8765`), acessível do iPhone via Tailscale.

## Índice
- [[1-Deep-Link-Aba-por-Key]] — abrir a UI já focada numa aba via `?key=` (integração com o TaskFlow)
- [[2-Login-e-Autenticacao]] — login por e-mail + senha (PostgreSQL), middleware de auth e correção de segurança
- [[3-Menu-Unificado]] — unificação dos dois menus num só (GlobalMenu) em todo o app
- [[4-Imagens-Inline-no-Chat]] — exibir fotos enviadas e imagens do Claude inline no chat
- [[5-Preview-e-Download-de-Arquivos]] — pré-visualizar `.docx/.pdf` e baixar sem colar caminho absoluto
- [[6-Executavel-e-Instalador]] — empacotar como `.exe`/`.app` instalável (PyInstaller + Inno Setup) para o GitHub Releases
- [[7-Barra-de-Abas-Oculta]] — remover a linha de abas de cima; só nome da aba + projeto + funções rápidas

## Feature recente
**Executável e instalador**: o Órbita agora pode ser empacotado como app instalável
(PyInstaller + Inno Setup no Windows, `.app`/`.dmg` no Mac) e publicado no GitHub Releases.
Instala em Program Files e grava os dados em `%APPDATA%\Orbita`. Testado: o `Orbita.exe`
roda de qualquer pasta, serve o frontend e sobe o servidor na 8765. Ver [[6-Executavel-e-Instalador]].

## Feature anterior
**Preview e download de arquivos "completo" (+ 10 melhorias)**: visualizar `.docx/.pdf/.xlsx`
mostra texto/tabela/PDF nativo; PDF e imagem renderizam direto no modal; botão 📥 baixa
sem colar caminho; arquivos criados via Bash entram no painel 📁; wiki-links `[[...]]`
navegáveis; botão para permitir pasta quando dá "acesso negado". Ver
[[5-Preview-e-Download-de-Arquivos]].

## Features antigas
**Imagens inline no chat**: fotos que você envia e imagens que o Claude referencia agora
aparecem direto no chat (não só o nome). Novo endpoint `/api/upload_view` serve os uploads;
markdown `![](...)`, arquivos gerados e caminhos absolutos de imagem renderizam inline.
Ver [[4-Imagens-Inline-no-Chat]].

**Menu unificado**: os dois menus (o global ☰ e o menu local da tela de projetos) viraram
**um só** — o `GlobalMenu`. O botão "⋯" da picker agora abre o menu global, e as ações
exclusivas da picker (criar pasta, salvar estado, reiniciar, encerrar) foram expostas via
`UiActionsContext`. Ver [[3-Menu-Unificado]].
