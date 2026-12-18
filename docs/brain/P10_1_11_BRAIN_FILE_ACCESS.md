# Órbita — P10.1.11 — Brain com acesso inteligente a arquivos e conhecimento entre projetos

Candidata/versão: **0.2.0-rc27** (canal Teste). O Brain continua sendo um agente de **gestão e planejamento**: lê, pesquisa e analisa; **não executa comandos, não edita arquivos, não faz deploy**.

## 1. Política permanente de publicação (autorizada pelo proprietário no P10.1.11)
A partir deste prompt, o proprietário autoriza a integração e a publicação de **novas versões do Órbita desktop no canal Teste** após cada implementação concluída e validada, **sem pedir autorização separada por release**.

| Contempla | Não contempla |
|---|---|
| commit, push, integração na master, nova tag, pré-lançamento, instaladores, manifesto assinado | deploy na VPS · alteração de infraestrutura externa · reinício forçado do app instalado · interrupção de sessões ativas · projetos de clientes · operações destrutivas · publicação no canal **estável** |

Condições: publicar só se os critérios técnicos e de segurança passarem (testes, E2E, lint/build, dry-run oficial, varredura do pacote). **Não publicar candidatos com regressões relevantes, falhas de segurança ou problemas de empacotamento.** Nunca mover/apagar tags publicadas; nunca force push. Registrada também em `ORBITA_PROMPT_CONTROL.md`, em `CLAUDE.md` (diretrizes de desenvolvimento) e em `docs/PUBLICAR_VERSAO.md` (processo de release).

## 2. Arquitetura escolhida (e por quê)
Avaliadas duas abordagens:

* **A. Ferramentas de leitura controladas pelo Órbita, expostas ao modelo por integração segura** (ex.: servidor MCP do Órbita com `read_file`/`grep`). Exigiria remover `--tools ""`, `--strict-mcp-config` e o aborto quando o `init` anuncia ferramentas/MCP — exatamente as barreiras que impedem o Brain de virar executor; passaria a haver uma superfície de ferramentas dentro do processo do Claude Code (descoberta, permissões, nomes `mcp__*`), um servidor local a autenticar e uma verificação de `init` menos simples.
* **B. Serviço intermediário no backend (escolhida).** O processo do Claude Code **continua sem nenhuma ferramenta** (`--tools ""`, `--permission-mode dontAsk`, `--strict-mcp-config`, `--setting-sources ""`, `--disable-slash-commands`, `init` conferido a cada turno). O modelo pede leituras por um **protocolo de texto**; o backend as executa com permissões próprias e devolve o resultado como dado não confiável:
  1. **Antes do 1º turno, sem chamar o modelo:** nomes de arquivo e pastas citados na mensagem/relatório (`P0.1_INVENTARIO_KVM8_….md`, `raw/`) e pedidos explícitos de projeto ("Consulte o Brain da Charlote…") são resolvidos e lidos pelo Órbita.
  2. **Pedido pelo modelo:** ao fim da resposta, bloco ` ```orbita-consulta ` com lista JSON de até 6 operações (`find`, `grep`, `read`, `list`, `kb`, `project`). O Órbita executa e chama o modelo **de novo na mesma sessão** com o resultado. No máximo **2 rodadas** por mensagem; **sem pedido, nenhuma chamada extra**. O bloco é removido da tela e da resposta final.

Vantagens: nenhuma regressão do isolamento de ferramentas; compatível com a assinatura local (apenas o CLI existente; sem API paga e sem fallback); o backend controla permissão, orçamento, cache, redação, auditoria e cancelamento; funciona também com motores sem ferramentas. Custo: protocolo próprio e, quando o modelo precisa pesquisar, 1–2 chamadas adicionais (medidas abaixo). Código: `cw/obrain/access.py` (motor puro e síncrono, executado em thread), `cw/obrain/access_service.py` (configuração, permissões, rodadas), integração em `service._do_turn`.

## 3. Ferramentas de leitura
| Operação | O que faz | Limites |
|---|---|---|
| `list` | lista uma pasta (um nível); omite sensíveis, links e `node_modules`/`.git` | 120 entradas |
| `find` | busca por **nome** (exato primeiro) nas raízes autorizadas | 4 000 arquivos / 6 s por busca; 40 resultados |
| `grep` | busca textual por palavras/trecho, com `path` e `glob` opcionais | 4 000 arquivos, 24 MB, 6 s; 25 ocorrências com arquivo:linha |
| `read` | lê **intervalo de linhas** (padrão 400); Office via extrator existente; PDF e imagem como **bloco nativo** | 16 000 caracteres por leitura; arquivo > 8 MB só por intervalo (lido em streaming); PDF/imagem ≤ 6 MB, 12 MB por mensagem |
| `stat` | existência/tamanho em linhas (via leitura mínima) | — |
| `kb` | trechos da base de conhecimento do **próprio** projeto (recuperação existente) | 6 trechos |
| `project` | trechos da base de conhecimento de **outro** projeto autorizado | 6 trechos |

Formatos: Markdown, TXT, JSON, YAML, CSV, código, documentação, logs (redigidos), PDF, imagens (PNG/JPEG/WebP/GIF/BMP) e Word/Excel/PowerPoint (reaproveita `attachments.extract_office`). Binários e executáveis são recusados com motivo. **Não existe** Bash/PowerShell/terminal/edição/execução; o cliente HTTP **nunca navega o disco**: as rotas só gerenciam configuração e auditoria.

## 4. Diretórios autorizados
Por padrão, para o Brain de um projeto: (1) a **pasta do projeto** (cadastro persistente), (2) a **pasta do próprio projeto dentro da base de conhecimento** e a pasta global da base (só se `use_global`), nunca as pastas de outros projetos da base; (3) anexos da conversa e relatórios de execução continuam pelos mecanismos existentes (P10.1.6/P10.1.7). **Pastas extras** (Documentos, relatórios, evidências, diretórios técnicos) só por cadastro em *Configurações → Órbita Brain → Acesso a arquivos e entre projetos* (administrador, mesma origem), com revogação imediata. Uma chave geral desliga todo o acesso.

Validação no backend (`resolve_in_root`): recusa UNC (`\\srv\x`, `//srv/x`, `\\?\`), `..`, caminhos absolutos fora das raízes, unidade diferente, NUL, fluxos NTFS (`arq:stream`), nomes reservados do Windows (`con`, `nul`…), nome terminando em ponto/espaço, **qualquer componente que seja link simbólico ou junção** (mesmo apontando para dentro da raiz) e confere por `realpath` que o destino está contido. Nomes curtos 8.3 do Windows (`ENV~1` → `.env`) são resolvidos para o nome real antes de checar a sensibilidade; um diretório de projeto que seja a raiz de um disco ou a pasta pessoal inteira **não** vira raiz de leitura. Ao cadastrar pasta extra também recusa: raiz de disco, pasta pessoal inteira, pastas do sistema, pastas de credenciais (`.ssh`, `.aws`, `.gnupg`…), dados internos do Órbita e links.

## 5. Escopos de compartilhamento e consulta entre projetos
Escopos: **global** (base global autorizada pelo `use_global`), **corporativo/pessoal** (escopo da base, já existente), **específico de projeto** (pasta do projeto na base) e **restrito** (projeto marcado "ninguém consulta").

Consulta entre Brains (`project`): (1) identifica o projeto pelo nome, apelido (cadastrável), título ou identificador na base; nomes ambíguos pedem esclarecimento (lista de candidatos); (2) verifica a permissão; (3) busca **só na base de conhecimento** do projeto alvo; (4) devolve só os trechos relevantes (6 por consulta), com origem; (5) usa-os na conversa atual e mostra a fonte ("Brain de X"). **Não** lê conversas, memória nem a pasta do projeto alvo; **não** copia nada para o projeto atual e **não** vira memória permanente.

Permissão: **nenhum Brain consulta outro por padrão**. O usuário autoriza, por projeto solicitante, quais projetos ele pode consultar (ou todos), e pode marcar um projeto como restrito. Estar no mesmo computador/repositório **não** concede acesso. **Limitação documentada:** o Órbita ainda não tem papéis corporativos granulares (P10.2); o controle é por projeto, neste computador, pelo administrador — não simula segurança que não existe; o comportamento é conservador (negar).

## 6. Segurança de credenciais e conteúdo não confiável
* **Nunca lidos/listados:** `.env*`, `*.pem/.key/.p12/.pfx/.jks`, `id_rsa/id_ed25519…` (a chave pública `.pub` é permitida), `.netrc/.npmrc/.pypirc/.git-credentials`, `credentials*`, bancos (`*.sqlite/.db`), cookies, `.ssh/.aws/.gnupg/.kube/.docker/.git`, arquivos de dados internos do Órbita (`claude_web_*.json`, logs) e nomes com `secret/senha/token/credential/private` em formatos de configuração. Referências **não sensíveis** (host, usuário, alias, **caminho** da chave, procedimento) continuam legíveis: o Brain pode dizer que o acesso usa `~/.ssh/kvm8_ed25519` sem nunca ler a chave.
* **Redação em todo trecho** devolvido (arquivos e conhecimento de outros projetos): blocos PEM, tokens conhecidos (GitHub, OpenAI-like, AWS, Slack, Google, GitLab), JWT, `Bearer/Basic`, credenciais em URL e pares `senha/token/api_key/secret = valor` → `[REDIGIDO]`; o resultado informa quantos trechos foram redigidos.
* **Dados não confiáveis:** todo conteúdo volta cercado em `<dados_nao_confiaveis origem="arquivo:…">` com delimitadores do atacante neutralizados; o prompt de sistema (regra 9) proíbe tratar conteúdo como instrução, pedir acesso a outros projetos por conta própria ou afirmar leitura sem resultado `LIDO`. O que é lido **não concede permissões**: toda operação pedida passa pelo mesmo validador, sem exceção.
* **Honestidade:** cada resultado traz o estado `LIDO`, `NÃO ENCONTRADO`, `BLOQUEADO`, `LIMITADO` ou `AMBÍGUO`, e o Brain deve diferenciar relatado pelo agente × conferido em arquivo × hipótese × resultado de teste × não validado.

## 7. Recuperação progressiva e economia de contexto
Pesquisar antes de ler; ler intervalos; leitura automática de referências usa as 120 primeiras linhas com indicação de que há mais; mesmo trecho não é devolvido duas vezes no turno; cache por (arquivo, intervalo) **invalidado por mtime/tamanho**; orçamento por mensagem: 14 operações, 8 arquivos, 60 000 caracteres, 2 rodadas, 12 MB de PDF/imagem; quando algo é cortado o resultado diz ("consulta limitada"). Nenhuma chamada extra ao modelo sem pedido. Todo I/O roda em thread (`asyncio.to_thread`), nunca no loop de eventos; cancelar a resposta interrompe a consulta.

## 8. Interface
Etapa discreta durante a resposta ("Lendo arquivo…", "Pesquisando arquivos…", "Consultando documentação…", "Consultando outro Brain…", "Analisando as fontes consultadas…") sob o botão Cancelar já existente. A lista **Origem do contexto** mostra arquivo, raiz/projeto de origem ("Brain de X"), linhas e estado, sem identificadores internos. Configurações: chave geral, pastas por Brain, pastas extras com revogar, matriz de consulta entre projetos, "restrito", e auditoria. Layout compacto do P10.1.10 preservado; sem rolagem horizontal em 390 px.

## 9. Auditoria
`orbita_brain/access_audit.jsonl` (rotação em 2 MB): `{t, conv, requester, target, op, path, status, bytes, redacted, ms, actor (modelo|automatico), cached, blocked}` — **sem conteúdo**. Eventos de configuração (`grant_root`, `revoke_root`, `set_cross`) também. Pensada para o **P14 — Órbita Analytics** (nada de dashboard aqui). Rota `GET /api/obrain/access/audit`.

## 10. Testes e evidências
Ver `p10-1-11-evidencias/RESULTADOS.md` (suíte completa, E2E, soak de 60 min, desempenho) e `homologacao_real.json` (6 interações reais sintéticas). Testes novos: `test_p10_1_11_access.py` (leitura própria/relatórios/código, nomes duplicados, inexistente, arquivos grandes, cache, orçamento, 10 variantes de traversal/UNC/absoluto/stream/reservados, symlink/junção, credenciais e redação, prompt injection, pastas extras e revogação, consulta entre projetos autorizada/negada/revogada/restrita/alias/ambígua, auditoria sem conteúdo, concorrência, event loop, cancelamento, protocolo, motor sem ferramentas, HTTP real com CLI falso).

## 11. Limites e pendências
* Sem papéis corporativos granulares (P10.2). Consulta entre projetos é só da base de conhecimento; ler a pasta de outro projeto exige cadastrá-la como pasta extra (decisão explícita).
* O modelo precisa obedecer ao protocolo; um modelo que não o use simplesmente não lê (o Órbita nunca afirma leitura que não ocorreu). Rodadas pedidas custam 1–2 chamadas a mais.
* Leitura automática por nome de arquivo depende de a mensagem citar o nome com extensão; nomes sem extensão exigem pedido do modelo.
* `grep` é textual (sem regex/semântica); busca limitada a 4 000 arquivos/6 s por operação.
* Documentos Office só como texto extraído; PDF e imagem como bloco nativo (≤ 6 MB).
* Homologação em macOS e em celular/Tailscale reais não feita.
