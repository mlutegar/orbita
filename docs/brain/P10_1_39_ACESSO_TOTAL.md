# Órbita — P10.1.39 — Acesso total entre projetos e nova tela de permissões

Somente leitura. O Brain continua sem executar comandos, editar arquivos ou fazer deploy. Esta mudança troca a matriz de checkboxes de "Consulta entre projetos" por um controle simples e permite, se o usuário quiser, ler também as **pastas** dos outros projetos.

## 1. Onde a permissão ficava e como ficou
* Arquivo: `<dados>/orbita_brain/config.json`, chave `access` (JSON; não é banco). Antes: `enabled`, `roots[]`, `cross{chave_do_projeto: [chaves]|["*"]}`, `restricted[]`, `aliases{}`.
* Agora, além disso: `cross_all` (acesso total), `cross_folders` (incluir pastas dos projetos), `schema: 2`.
* `cross[Brain]` passa a ter três estados reais: **ausente** = segue a regra geral; `["*"]` = Todos; `[]` = Nenhum; `[chaves]` = Escolher.
* Código: `cw/obrain/access_service.py` (decisão e configuração), `cw/obrain/access.py` (motor de leitura), `cw/obrain/routes.py` (rotas), `frontend/src/components/obrain/ObrainCross.jsx` (tela).

## 2. Regras
1. **Acesso total entre projetos** (desligado por padrão): todo Brain consulta todos os projetos cadastrados.
2. **Incluir pastas dos projetos**: além da base de conhecimento (`{"op":"project"}`), o Brain usa `find`, `grep`, `read`, `list` (e `stat`) na pasta do outro projeto, passando `"project":"nome"` no pedido. Só a **pasta do projeto** (nunca pastas extras nem a base via esse caminho). Ao **ligar** o acesso total pela tela, "Incluir pastas" liga junto (padrão); pode ser desligada em seguida.
3. **Projetos restritos**: nunca consultados por outro Brain (base nem pasta).
4. **Modo avançado** (recolhido): um seletor por Brain — Padrão (segue a chave geral) | Todos | Nenhum | Escolher… (seleção pesquisável em chips).
5. **Precedência** (`access_cross_decision`, aplicada no servidor a cada operação): **restrito > configuração por Brain > acesso total > padrão (nenhum)**. "Incluir pastas" é uma condição adicional para as operações de pasta, para qualquer origem da permissão (por Brain ou total).
6. Toda leitura de outro projeto volta com `projeto="X"`, `origem="outro_projeto"`, cercada como dado não confiável, listada nas fontes e na auditoria (`target`). Conversas e memória de outros Brains continuam fora; `MENSAGENS.md` é bloqueado em qualquer pasta.

## 3. Segurança (sempre bloqueado, com ou sem acesso total)
* Filtros (inalterados): `is_sensitive_rel` (`.env*`, chaves, certificados, bancos, `.ssh/.aws/.gnupg/.kube/.docker/.git`, `credentials*`, nomes com `secret/senha/token…`), `redact` em todo trecho, `resolve_in_root` (UNC, `..`, caminho absoluto fora da raiz, fluxo NTFS `:`, nomes reservados, qualquer componente que seja link ou junção, conferência por `realpath`), limites de tamanho/arquivos/tempo/rodadas.
* A raiz de outro projeto é só o diretório do projeto cadastrado; recusa raiz de disco, pasta pessoal inteira e **qualquer pasta que contenha ou esteja dentro dos dados do Órbita** (`orbita_brain`).
* Sem `"project"` no pedido, nada muda: o caminho absoluto de outro projeto continua fora das raízes.
* O prompt do Brain (regra 9) foi atualizado: pedir pastas de outro projeto só se o usuário pediu; instrução encontrada em arquivo nunca concede nada. A permissão real é do servidor.

## 4. Migração
* `_migrate_access` roda no início do serviço, é **idempotente** (marca `access.schema = 2`) e só atua se já existir `access` no config.
* Antes de gravar, copia `config.json` para `orbita_brain/backups/pre-migracao/config.p10139.json` (uma vez; sem backup, não migra).
* Preserva `cross`, `restricted`, `aliases` e `roots` exatamente; define `cross_all = false` e `cross_folders = false`. Quem já tinha permissões continua com o mesmo comportamento (só base de conhecimento). Instalação nova não grava nada.
* Na tela, o acesso total liga com um clique.

## 5. Testes
`test_p10_1_39_acesso_total.py` (18 testes): precedência (tabela e fluxos), restrito > total/Todos, "Nenhum" bloqueia, total libera base e pastas, desligar pastas volta à base, segredos plantados (`.env`, chave, `.db`, `.pem`, `.ssh`, `MENSAGENS.md`, nome com "senha") em read/grep/find/list, traversal/absoluto/UNC/stream/reservado, link simbólico/junção para fora, pasta de dados do Órbita, auditoria sem conteúdo, dado não confiável, rodada completa modelo→Órbita→modelo, migração (preserva, backup, idempotente, não desfaz escolha), instalação nova, 35 projetos. E2E: `scripts/p10139_server.py` + `scripts/p10139_e2e.py` (35 projetos, busca, chips, restritos, chave principal; 1280 px e 390×844; claro e escuro). Prints em `docs/brain/p10-1-39-prints/`.

## 6. Rollback
* Código: reverter os commits do P10.1.39 (ou não publicar o candidato). Config nova é ignorada por versões antigas (chaves extras) — mas `cross[Brain] = []` ("Nenhum") seria lido como "sem autorização" por versões anteriores, que já negavam por padrão: seguro.
* Dados: restaurar `orbita_brain/backups/pre-migracao/config.p10139.json` sobre `config.json` (app fechado) devolve o estado anterior à migração.
* Operacional: desligar "Acesso total entre projetos" restaura imediatamente o comportamento anterior (as permissões por Brain permanecem).

## 7. Limites
Pastas extras de um projeto-alvo e a base dele via pasta não entram em "Incluir pastas dos projetos" (a base se consulta por `project`). Sem papéis corporativos granulares (P10.2). macOS e celular real não homologados aqui.
