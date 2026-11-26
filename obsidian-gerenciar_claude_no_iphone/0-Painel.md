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
- [[8-Header-Toolbar-e-Porta-Editavel]] — header mobile-first sem overflow + porta editável (popover/bottom-sheet)
- [[9-Menu-Contexto-Abas-Bottom-Sheet]] — menu de long-press das abas vira bottom-sheet no mobile + popover com colisão no desktop
- [[10-Menu-Aba-Modelo-e-Fechar]] — menu ⋯ da aba ganha "Modelo do Claude" (por aba) e "Fechar aba"; ícones lucide + 85dvh

## Feature recente
**Menu da aba: modelo do Claude (por aba) + fechar aba**: o menu "⋯" agora mostra
**"Modelo: X ›"** (lista vem de `/api/models`, salva por aba em `session_meta` e de fato
passada ao SDK via `ClaudeAgentOptions(model=...)`), com troca imediata quando ociosa e
"a partir da próxima mensagem" quando ocupada. Ganhou também **"Fechar aba"** (vermelho,
reusa `closeTab`) com "Desfazer" (ocioso) ou confirmação (ocupado), navegando para a aba
mais recente do mesmo grupo. Emojis → ícones lucide e sheet com `85dvh`. Ver
[[10-Menu-Aba-Modelo-e-Fechar]].

## Feature anterior
**Menu de contexto das abas (bottom-sheet mobile + popover inteligente)**: segurar uma aba
na sidebar não abre mais um popover que estoura a tela. No mobile (<768px) abre um
**bottom-sheet** fixo no rodapé com todas as opções sempre visíveis (Renomear, Duplicar,
Mover para grupo numa sub-tela, e "Fechar aba" em vermelho). No desktop o popover ganhou
**detecção de colisão** (abre para cima/esquerda, nunca sai da viewport). Long press ~450ms
sem selecionar texto, cancela ao rolar >10px, com vibração e botão "⋯" por aba. Ver
[[9-Menu-Contexto-Abas-Bottom-Sheet]].

## Features antigas
**Header/toolbar mobile-first + porta editável**: o header do chat não estoura mais a
largura no iPhone (~390px) — ações secundárias (`+`, 🌐, nova aba) foram para o menu `⋯` e
modo+modelo viraram um chip único `◆ · Auto ⌄`. A porta (`:5432`) agora é **editável**: ao
tocar abre um bottom-sheet com input numérico validado (1–65535), recentes, "usar como
padrão", e ao salvar reconecta/revalida o health — se a porta não responder, oferece voltar
para a anterior. Ver [[8-Header-Toolbar-e-Porta-Editavel]].

**Executável e instalador**: o Órbita agora pode ser empacotado como app instalável
(PyInstaller + Inno Setup no Windows, `.app`/`.dmg` no Mac) e publicado no GitHub Releases.
Instala em Program Files e grava os dados em `%APPDATA%\Orbita`. Testado: o `Orbita.exe`
roda de qualquer pasta, serve o frontend e sobe o servidor na 8765. Ver [[6-Executavel-e-Instalador]].

**Preview e download de arquivos "completo" (+ 10 melhorias)**: visualizar `.docx/.pdf/.xlsx`
mostra texto/tabela/PDF nativo; PDF e imagem renderizam direto no modal; botão 📥 baixa
sem colar caminho; arquivos criados via Bash entram no painel 📁; wiki-links `[[...]]`
navegáveis; botão para permitir pasta quando dá "acesso negado". Ver
[[5-Preview-e-Download-de-Arquivos]].

**Imagens inline no chat**: fotos que você envia e imagens que o Claude referencia agora
aparecem direto no chat (não só o nome). Novo endpoint `/api/upload_view` serve os uploads;
markdown `![](...)`, arquivos gerados e caminhos absolutos de imagem renderizam inline.
Ver [[4-Imagens-Inline-no-Chat]].

**Menu unificado**: os dois menus (o global ☰ e o menu local da tela de projetos) viraram
**um só** — o `GlobalMenu`. O botão "⋯" da picker agora abre o menu global, e as ações
exclusivas da picker (criar pasta, salvar estado, reiniciar, encerrar) foram expostas via
`UiActionsContext`. Ver [[3-Menu-Unificado]].
