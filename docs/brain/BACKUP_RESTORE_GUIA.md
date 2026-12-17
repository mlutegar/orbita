# Backup e restauração do histórico do Brain (P10.1.1)

## Fonte da verdade por tipo de informação
| Informação | Onde vive | Versionada no Git? |
|---|---|---|
| Histórico completo das conversas, mensagens, ids de sessão, execuções, busca | SQLite `…/orbita_brain/brain.sqlite3` | **Não** (nunca) |
| Memória estruturada (fatos/hipóteses/decisões/pendências), prompts numerados, checkpoints | SQLite; *publicados* viram Markdown na base | só o que você publicar e commitar |
| Conhecimento permanente (CONTEXT, ARCHITECTURE, MEMORY, DECISIONS, BACKLOG, prompts/, reports/, checkpoints/) | Markdown na base | **Sim** (por você) |
| Diretrizes permanentes (global/projeto) | `config.json` do Brain (local) | Não |
| Regras do Brain do projeto | `BRAIN.md` da base | Sim |
| Sessão do Claude Code | provedor (`~/.claude/projects/…`) — descartável | Não |

## Backup
- **Backup local**: Configurações → Órbita Brain → "Fazer backup agora" (cópia consistente com a API de backup do SQLite; seguro com o app em uso).
- **Backup criptografado**: informe uma senha (8+ caracteres) → arquivo `.sqlite3.enc` (Fernet/AES-128-CBC + HMAC, chave por
  scrypt N=2^15 com sal aleatório). A senha **não** é guardada; sem ela não há como abrir. Teste: o texto das conversas não aparece no arquivo.
- Backups ficam em `…/orbita_brain/backups/`. **Nunca** versione essa pasta (o `.gitignore` do modelo já a exclui).

## Restauração
- Escolha o backup → **Restaurar** (confirmação obrigatória). O Órbita valida integridade, guarda uma **cópia de segurança do banco atual**
  em `backups/safety/` e só então troca. Backup mais novo que o app é recusado.
- Para `.enc`: digite a senha no mesmo campo antes de restaurar.

## Levar o histórico para outro computador
1. No computador antigo: backup criptografado → copie o `.sqlite3.enc` por meio seguro (pendrive, cofre de senhas).
2. No novo: instale o Órbita, configure a mesma base (clone do Git) → copie o arquivo para `…/orbita_brain/backups/` → Restaurar.
3. A sessão do Claude do computador antigo **não** vem junto: no primeiro envio o Órbita cria outra e restaura o contexto
   (veja [SESSION_RECOVERY_GUIA.md](SESSION_RECOVERY_GUIA.md)). A conversa continua a mesma.

## Exportar
JSON ou Markdown por projeto/global (botões em Configurações e na conversa). Exportações contêm conversas privadas: não versione.

## Config antiga do Brain Connect
O arquivo `claude_web_brain.json` do Brain Connect removido **não é apagado**. Na primeira abertura do Brain, o Órbita faz uma
cópia de segurança em `…/orbita_brain/legacy/brain-connect-config.json.bak` e mantém o original intacto.
