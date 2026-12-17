# Usar a base do Órbita Brain no Obsidian (opcional)

A base é **Markdown puro**. Abrir a mesma pasta no Obsidian não exige plugin, instalação especial nem formato proprietário.

## Como abrir
1. No Obsidian: *Abrir pasta como cofre* → escolha a pasta da base (a mesma configurada no Órbita).
2. O Obsidian cria `.obsidian/` na pasta. O Órbita **ignora** pastas ocultas e **nunca** sobrescreve a configuração do Obsidian.
3. O `.gitignore` do modelo já exclui `.obsidian/workspace*.json`, `.obsidian/cache` e `.trash/` (estado volátil); o restante de
   `.obsidian/` (temas, plugins) é decisão sua versionar ou não.

## O que o Órbita gera para o Obsidian
- **Frontmatter YAML** (`id`, `type`, `project`, `tags`, `status`) nos arquivos gerados — ids estáveis para referências cruzadas.
- **Links relativos** (`[texto](ARCHITECTURE.md)`) e **wikilinks** (`[[ARCHITECTURE]]`) são lidos pelo Órbita (aparecem em
  "links" ao abrir um documento); nunca são seguidos para fora da base.
- Tags `#orbita-brain` nos documentos gerados.

## Editar fora do Órbita (com ele aberto)
- Pode editar qualquer `.md` no Obsidian enquanto o Órbita está aberto: a recuperação de contexto lê o disco a cada mensagem
  (cache por data de modificação). Testado: uma frase adicionada pelo Obsidian entra no contexto da próxima resposta, sem reiniciar.
- Se você e o Órbita editarem o mesmo arquivo ao mesmo tempo, vale a última gravação do disco (o Órbita grava de forma atômica,
  sem deixar arquivo pela metade). Recarregue o documento no Órbita antes de editá-lo depois de mexer nele no Obsidian.
- Não coloque tokens, senhas ou chaves nas notas: o Órbita bloqueia salvar textos que pareçam segredos.

## O que NÃO vai para a base
Conversas completas (ficam no SQLite local), credenciais, anexos e backups.
