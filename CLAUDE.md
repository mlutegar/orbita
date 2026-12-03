# Regras do projeto

## Prints de "antes" e checkouts temporários

- **Nunca** use `git worktree` (nem qualquer cópia) com `node_modules` ligado por junção/symlink ao `node_modules` do projeto. Remover o worktree apaga o conteúdo da pasta original: já aconteceu duas vezes (P44 e P59).
- Para prints de "antes", use uma destas opções:
  1. `git stash` (e `git stash pop` depois);
  2. uma cópia completa da pasta, com o próprio `node_modules`;
  3. um checkout temporário com `npm ci` próprio.
- Ao terminar, apague a pasta temporária (que tem `node_modules` próprio, sem ligação com o projeto) e confira que o `node_modules` do projeto continua inteiro (`ls frontend/node_modules/.bin`).
- Servidores de e2e (vite) devem ser encerrados no fim; processo sobrando trava arquivos (ex.: `lightningcss`) e quebra o `npm ci`.
