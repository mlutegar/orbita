# Órbita Brain — guia de configuração e uso (P10.1)

Só o **administrador** do Órbita usa o Órbita Brain (as rotas respondem 403 aos demais). O Brain **não executa comandos, não altera
código e não faz deploy**: ele conversa, planeja e propõe texto.

## 1. Configurar a base de conhecimento

Configurações → **Órbita Brain** → *Adicionar base*:

| Modo | O que faz |
|---|---|
| Usar pasta existente | cadastra uma pasta que já tem `registry.json` válido |
| Inicializar nova base | cria a estrutura-modelo **sem sobrescrever** nenhum arquivo existente |
| Clonar repositório privado | `git clone` mediante confirmação; usa a autenticação Git **já configurada** (gh/SSH); URL com token é recusada |

Escolha o **escopo** (Pessoal, Corporativo, Específico de projeto). Pode haver **várias bases** (ex.: uma pessoal e uma da empresa);
uma é a **base global** (usada pelo Brain global e como conhecimento global dos projetos autorizados).
Remover uma base só apaga o cadastro — **nunca os arquivos**.

Em *Projetos do Órbita ↔ bases*, associe cada projeto a uma base e a um **identificador estável** (ex.: `charlote`); o projeto é
criado na base se ainda não existir. A caixa “usa conhecimento global” controla se o Brain do projeto enxerga o `global/`.

## 2. Usar

Menu ☰ → **Órbita Brain** (ou, com “agrupar abas por projeto”, o atalho tracejado **“<Projeto> Brain”** na barra lateral).
Cada projeto tem seu Brain permanente (marcado “Brain · permanente”); há também o **Brain global**.

- **Conversa**: o histórico é local e permanece mesmo sem o provedor de IA. Cada resposta mostra a **origem do contexto**
  (arquivos da base e itens de memória usados). Pesquisa e exportação (Markdown/JSON) no topo.
- **Conhecimento**: lê/edita documentos do projeto e do global, importa Markdown/texto, **promove** um documento ao global
  (solicitação → revisão/anonimização → aprovação explícita) e mostra a sincronização Git.
- **Prompts**: numeração por projeto (P0, P1, P1.1…). O Brain pode propor blocos ```orbita-prompt``` que **você** salva. Copie o
  prompt completo e cole na sessão de execução (envio direto = P10.3). “Publicar na base” grava `prompts/<código>.md`.
- **Decisões / Pendências / Memória**: tipos separados — fato confirmado, hipótese, decisão, plano, resultado relatado, pendência.
  Propostas do Brain entram como *proposta* (nunca como fato); hipótese → fato exige confirmação explícita.

## 3. Git

Painel “Sincronização Git”: estado (branch, upstream, ↑/↓), **Buscar** (fetch), **Atualizar** (somente *fast-forward*), diferenças por
arquivo, **commit só dos arquivos marcados** e **push** com confirmação. Divergência/conflito nunca sobrescreve trabalho: o Órbita
explica e você resolve no Git. Segredos, bancos e logs são recusados no commit. Nunca há *force push* nem reset.

## 4. Onde ficam os dados

| O quê | Onde | Vai para o Git? |
|---|---|---|
| Conversas, memória, prompts, histórico de alterações | `DATA_DIR/orbita_brain/brain.sqlite3` | **Não** (pasta no `.gitignore`) |
| Configuração (bases, associações, motores) | `DATA_DIR/orbita_brain/config.json` (0600, sem credenciais) | Não |
| Backups | `DATA_DIR/orbita_brain/backups/` | Não |
| **Conhecimento** (documentos, prompts publicados) | pasta da base (repositório Git privado) | **Sim**, só por commit seu |

`DATA_DIR` é o mesmo diretório de dados do Órbita (Windows: pasta do usuário do Órbita). Conversas locais ≠ conhecimento sincronizado:
conversas são privadas e só existem nesta máquina (use *Backup*/*Exportar*); conhecimento é o que você decide commitar.

## 5. Motores de IA

Hoje: **Claude** (assinatura local, `claude --print --tools ""`: sem ferramentas, em pasta temporária vazia). Se o motor estiver
indisponível/no limite: a mensagem fica salva, aparece o aviso e **Tentar de novo**; conhecimento, memória e pesquisa continuam
funcionando. Não há API paga nem troca automática; outros motores só aparecem se forem registrados e **autorizados** aqui (P10.4).

## 6. Backup e restauração

Configurações → Órbita Brain → *Conversas locais*: **Fazer backup** (cópia consistente via API de backup do SQLite) e **Restaurar**
(confirmação; antes é criada uma cópia de segurança em `backups/safety/`).
