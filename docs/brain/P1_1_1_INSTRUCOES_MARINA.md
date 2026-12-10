# Órbita P1.1.1 — Instruções para a Marina (Mac)

Objetivo: atualizar o Claude Code e o Órbita e recuperar a sessão **lavmac-sistema** sem perder nada.
**Ninguém acessa o seu computador:** você executa os passos. Não repita nenhuma tarefa antes do passo 6.

1. **Confirme que não há execução ativa.** No Órbita, veja se alguma aba está "trabalhando" (faixa de estado "Em execução"/"Aguardando ferramenta"). Se estiver, espere terminar ou use *Recuperar sessão > Cancelar execução* (confirma antes). Só então feche o Órbita (ícone da barra de menu > Sair).
2. **Atualize o Claude Code pelo mecanismo da sua instalação.** No Terminal:
   - `claude --version` (se for **2.1.251**, precisa atualizar; o Opus 5.5 exige **2.1.280 ou mais nova**).
   - Instalação nativa: `claude update`.
   - Instalada pelo Homebrew: `brew upgrade --cask claude-code` (se a versão não mudar, o Homebrew pode estar atrasado: use a instalação nativa, `curl -fsSL https://claude.ai/install.sh | bash`).
   - Instalada pelo npm: `npm install -g @anthropic-ai/claude-code@latest`.
   - Repita `claude --version` e confira ≥ 2.1.280. (`which -a claude` mostra se há mais de uma cópia.) Seu login não é alterado.
3. **Atualize o Órbita.** Abra o Órbita: o aviso de atualização oferece a **0.2.0-rc17** ("Atualizar agora"), ou instale o `.dmg` do Mac (Apple Silicon ou Intel) em https://github.com/mlutegar/orbita/releases/tag/v0.2.0-rc17. Configurações, login, projetos e sessões são mantidos.
4. **Verifique o painel Motor Claude:** Configurações > Diagnóstico > **Motor Claude** > "Verificar compatibilidade". Deve mostrar o Claude Code em uso ≥ 2.1.280 e **Opus 5.5 compatível**.
5. **Recupere a sessão:** abra a aba `lavmac-sistema` > **Recuperar sessão** > **Retomar a conversa**. O histórico é preservado; nenhuma mensagem é reenviada.
6. **Confira o histórico e o estado do projeto** (git status/diff, arquivos alterados) **antes** de reenviar qualquer tarefa: o Claude pode ter executado ferramentas antes do erro. Só depois reenvie o pedido manualmente.

Se continuar travado: na aba, **Recuperar sessão > Copiar diagnóstico da sessão** e envie o texto (não contém conversa, tokens, e-mails nem caminhos pessoais).

*O incidente só será dado como resolvido quando você confirmar que funcionou no seu computador.*
