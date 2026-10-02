# 0 - Painel — gerenciar_claude_no_iphone (Órbita)

Vault de documentação do **Órbita** — gerenciador web de sessões Claude/Codex/Gemini
(servidor Python/Starlette em `:8765`), acessível do iPhone via Tailscale.

## Índice
- [[1-Deep-Link-Aba-por-Key]] — abrir a UI já focada numa aba via `?key=` (integração com o TaskFlow)
- [[2-Login-e-Autenticacao]] — login por e-mail + senha (PostgreSQL), middleware de auth e correção de segurança
- [[3-Menu-Unificado]] — unificação dos dois menus num só (GlobalMenu) em todo o app

## Feature recente
**Menu unificado**: os dois menus (o global ☰ e o menu local da tela de projetos) viraram
**um só** — o `GlobalMenu`. O botão "⋯" da picker agora abre o menu global, e as ações
exclusivas da picker (criar pasta, salvar estado, reiniciar, encerrar) foram expostas via
`UiActionsContext`. Ver [[3-Menu-Unificado]].
