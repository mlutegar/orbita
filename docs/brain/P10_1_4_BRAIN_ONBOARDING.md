# Órbita — P10.1.4 · Onboarding, usabilidade do Brain e sincronização inteligente (rc23)

Branch: `p10.1.4-brain-onboarding` (sobre `master` @`5ad7c4f`; tag `v0.2.0-rc22` @`2be3c26`). Sem merge, tag, release ou deploy.

## 1. Causa do "Este Brain ainda não tem base de conhecimento associada"
Na rc22, **cadastrar uma base** (Configurações → Órbita Brain) e **associar um projeto a ela** eram passos separados. O Brain de um
projeto só enxerga a base se existir uma associação `caminho-do-projeto → (base, id do projeto)` em `orbita_brain/config.json`;
a base cadastrada virava apenas a base *global*. Além disso, a tela do Brain carregava a configuração **uma única vez** ao abrir
(`ObrainScreen`) e a conversa só relia o estado `linked` ao ser carregada; associar em Configurações ou em outra janela não
atualizava nada até recarregar. Não era defeito de persistência nem de identificadores: era **fluxo de interface + estado
desatualizado** (a rota `rekey-project` não interfere: ela só move a associação junto com o histórico).
Correção: ação direta no próprio aviso ("Associar uma base"), evento SSE `config` (associar/remover/padrão) que atualiza **todas as
janelas** sem reiniciar, base padrão sugerida, conversa e sessão Claude preservadas (a associação é por chave de projeto; a conversa
também).

## 2. O que foi entregue
| Item | Implementação |
|---|---|
| Assistente de primeiro uso | `ObrainSetup.jsx` (intro em linguagem simples → escolher base → local → associar). Opções: base já cadastrada, base local nova, pasta existente, repositório Git existente (clone). "Configurar mais tarde" mantém a conversa, com indicação discreta. Backend: `GET setup/defaults`, `POST setup/apply` (uma chamada). |
| Detecção | `kb/inspect`: Git, remoto, ramo, Obsidian, estrutura do Brain, arquivos; permissões via `paths.check_target`. |
| Base padrão | `default_base_id` em `config.json`; `POST bases/default`. Projeto sem base recebe `suggestion` (base, id sugerido, aviso se for corporativa); **nunca associa sozinho**; troca posterior preserva o histórico. |
| Pasta padrão | `paths.default_brain_dir()`: Windows = pasta Documentos real (KnownFolder, respeita OneDrive/redirecionamento), macOS/Linux = `~/Documents` (Linux: `XDG_DOCUMENTS_DIR`), fallback = pasta pessoal; `.../Orbita/Brain`. Recusa destinos dentro do diretório de dados ou de instalação do Órbita. Criação só com `create: true`. |
| Markdown no Brain | `BrainMarkdown.jsx` reutiliza `ReactMarkdown + remark-gfm + makeMdComponents` das conversas normais (CodeBlock com copiar). Sem HTML cru, só links http/https/mailto, imagens nunca carregam, tabelas com rolagem própria. O Markdown original segue no SQLite e é o que "copiar" entrega. |
| Sincronização em uma operação | `cw/obrain/sync.py` + `SyncPanel.jsx`: plano (fetch, elegíveis × excluídos com motivo, mensagem sugerida) → confirmação → commit só dos arquivos escolhidos (`commit --only`, sem `git add .`, sem levar staged de terceiros) → receber (ff) ou integrar (merge) → push. Lock por base (outras bases/projetos seguem livres; 2ª sincronização da mesma base → 409 `busy`). Cancelar mata o git em andamento. |
| Primeiro push | Remoto vazio, ramo com qualquer nome, `push -u` automático. Sem remoto: "Publicar base no GitHub" (URL https/ssh validada; nunca troca remoto existente; nunca cria repositório). Erros classificados: `auth_failed`, `permission_denied`, `network`, `bad_remote`, `rejected`, `no_identity`. |
| Conflitos | Merge fica pendente com as duas versões preservadas; UI lado a lado + edição manual; **assistida** pelo Claude Code em sessão isolada (motor sem ferramentas, só texto, sem a sessão do Brain, sem acesso à base); proposta nunca é aplicada nem enviada sozinha; conteúdo sensível (preços, contratos, permissões, credenciais) → `needs_human`; `apply` exige confirmação, recusa marcadores/segredos e valida a estrutura depois; "cancelar integração" disponível. Sem API paga, sem fallback. |
| Agrupar abas por projeto | `groupByProjectPref.js`: padrão LIGADO; migração **única** (marcador `group-by-project-default-on-v1`); desligar depois é respeitado. Grupos (outra função) inalterados. |

## 3. Segurança preservada
Nada de `.env`, `*.sqlite3/.db`, logs, backups (`.enc/.bak/backups/`), chaves, workspace pessoal do Obsidian ou arquivos com segredo vai
para o commit (verificado no plano, na seleção e novamente em `ogit.commit`). O motor de conflitos usa a mesma restrição do Brain
(`--tools ""`, `dontAsk`, sem MCP/plugins). Autenticação Git = a da máquina; nenhuma credencial é lida. Rotas novas: login +
admin + mesma origem + `project_ok`.

## 4. Testes
- `test_p10_1_4_onboarding.py` (27): pasta padrão/destinos proibidos, assistente (criar só com confirmação, pasta existente com Git+Obsidian preservada, base padrão sem associar sozinho, isolamento entre bases), Git em repositórios descartáveis com remote bare (remoto vazio, ramo `trunk`, primeiro push/upstream, sem alterações, locais, remotas, divergência, **conflito** com motor simulado, assistente só propõe, aplicar/abortar, motor indisponível sem fallback, remoto ausente/incorreto, classificação de erros, concorrência `busy`, cancelamento), agrupamento (Node), HTTP (login/origem/projeto/fluxo completo), associação após reinício + `rekey`.
- E2E Playwright novo `scripts/p1014_e2e.py` (backend real + CLI falso): migração do agrupamento, aviso discreto, assistente completo, atualização em **2 janelas**, base padrão sugerida, Markdown/XSS, painel de sincronização, mobile. Reexecutados: E2E P10.1 (ajustado para abrir "Git avançado"), P10.1.1 e P1.4 (janelas reais).
- Resultados e desempenho: `p10-1-4-evidencias/RESULTADOS.md`.

## 5. Limitações
- Seletor nativo de pasta só no próprio computador (como já era); no celular/Tailscale digita-se o caminho.
- A resolução assistida usa o motor padrão (Claude Code) e não foi homologada com o Claude real nesta fase (motor simulado).
- Autenticação Git real (GitHub), macOS real e repositório corporativo real não foram testados; só remotes locais.
- Associações continuam por máquina (`config.json`); backup criptografado continua só do SQLite.

## 6. Rollback
`git revert` do merge ou voltar à tag `v0.2.0-rc22`. Dados: `config.json` ganha `default_base_id`/`last_sync` (ignorados pela rc22);
nenhuma migração de SQLite. A preferência de agrupamento fica em `localStorage` (a rc22 a ignora).
