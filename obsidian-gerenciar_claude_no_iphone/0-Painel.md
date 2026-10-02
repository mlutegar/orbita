# 0 - Painel — gerenciar_claude_no_iphone (Órbita)

Vault de documentação do **Órbita** — gerenciador web de sessões Claude/Codex/Gemini
(servidor Python/Starlette em `:8765`), acessível do iPhone via Tailscale.

## Índice
- [[1-Deep-Link-Aba-por-Key]] — abrir a UI já focada numa aba via `?key=` (integração com o TaskFlow)
- [[2-Login-e-Autenticacao]] — login por e-mail + senha (PostgreSQL), middleware de auth e correção de segurança

## Feature recente
**Deep-link de aba (`?key=`)**: a UI passa a aceitar `?key=<tabKey>` na URL e, quando a aba
correspondente já está carregada, foca nela automaticamente (limpando o parâmetro depois).
Isso habilita o botão "Abrir no Claude" do **TaskFlow** (generalmast), que abre uma aba num
projeto e envia o prompt automaticamente. Ver [[1-Deep-Link-Aba-por-Key]].
