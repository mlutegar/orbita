# Changelog

Cada versão tem um título `## <versão>` igual à tag sem o "v" (tag v0.2.0-rc1 usa `## 0.2.0-rc1`).
O texto da seção vira o item "Novidades" das notas do Release.

## 0.2.0-rc1

- Instaladores para Windows e Mac (antes era só pelo código).
- Banco de dados embutido: login com e-mail e senha sem instalar PostgreSQL.
- Ícone na bandeja ou barra de menu, com opção de iniciar junto com o sistema.
- Abas fechadas podem ser reabertas, inclusive conversas antigas do Claude Code.
- A conta de administrador só pode ser criada no próprio computador, nunca pela rede.

## 0.2.0-rc2

- **O Órbita agora é um app de verdade**: no instalado, abre numa janela própria (sem barra de endereço), com ícone na barra de tarefas/Dock. O celular continua acessando como antes.
- Fechar a janela não encerra o Órbita: ele segue na bandeja (barra de menu no Mac). "Abrir Órbita" traz a janela de volta, "Abrir no navegador" usa a aba normal e "Sair" encerra tudo. Abrir o app de novo só foca a janela que já existe.
- A janela lembra tamanho e posição. Links externos abrem no navegador padrão, exportações e downloads perguntam onde salvar e o microfone avisa (e oferece o navegador) se a janela não permitir.
- Sem WebView2 (Windows antigo) ou se a janela falhar, abre com Edge/Chrome em modo app; se nem isso, no navegador.
- Botão "Abrir no celular" com QR Code e links (Tailscale, rede de casa e endereço público).
- Pastas do sistema ficam ocultas na tela Projetos, com a opção "Mostrar ocultas".
- A tela Projetos mostra em "Recentes" só o que você abriu no Órbita; as pastas do sistema e do próprio app nunca aparecem.
- Novas "Pastas de projetos" (Configurações), com pergunta na primeira execução, e botão "Abrir pasta" com navegador de pastas.
- **Atualização dentro do app**: Configurações > Atualizações (versão atual, "Buscar atualizações", verificação automática no máximo 1 vez por dia e canal Estável ou Teste/rc). Na bandeja, "Buscar atualizações" fica acima de "Versão X".
- Versão nova aparece como aviso discreto no app e notificação da bandeja, com "Atualizar agora" e "Depois" e as notas. Se houver aba com o Claude trabalhando, o Órbita pergunta antes.
- No Windows baixa o instalador, confere, fecha o Órbita, instala em silêncio (sem pedir administrador) e reabre; no Mac troca o Órbita.app pelo do .dmg da sua arquitetura. Seus dados nunca são tocados e, se algo falhar, o Órbita atual continua funcionando com um link para baixar manualmente.
- Só instala atualização com assinatura válida (ed25519), versão maior que a atual e SHA256 igual ao do manifesto. No modo código/servidor não há atualizador: use o git.

## 0.2.0-rc3

- Versão de teste da atualização automática: se você chegou aqui pelo botão "Buscar atualizações", o atualizador funcionou.
- Todo Release agora traz Windows e Mac (arm64 e Intel), com o manifesto de atualização assinado.

## 0.2.0-rc4

- **Pareamento do celular por QR Code**: escaneie o QR de "Abrir no celular" e o celular entra direto, sem digitar e-mail e senha (sessão de 30 dias). O código do QR é aleatório, vale por 10 minutos, uma única vez, e só pode ser gerado no próprio computador ou por quem já está logado.
- **Primeiro acesso pelo celular**: sem administrador ainda, o QR (também em "Criar pelo celular", na tela de criar administrador) libera a criação do administrador no próprio celular, que já entra logado. Pela rede, sem o QR, continua proibido.
- QR vencido, usado ou inválido mostra "Este QR expirou. Gere um novo no computador"; o /pair tem limite de tentativas por endereço.
- **Configurações > Dispositivos**: lista os celulares pareados (ex.: "iPhone · Safari"), com data do pareamento e último acesso, e permite desconectar um ou todos.
- Bandeja: novos "Parear celular" (abre o QR na janela do app) e "Copiar link do celular" (copia o link de pareamento).
- O modal avisa que o link do Tailscale é criptografado e que o link da rede de casa (HTTP) só deve ser usado em rede confiável.
- **Corrigido: abrir uma aba no app instalado não iniciava o Claude Code** (sem nenhum aviso). O app instalado não leva o `claude.exe` embutido e o SDK não aceita o atalho `claude.cmd` do npm; agora o Órbita acha o Claude Code sozinho (caminho configurado, variável CLAUDE_CLI_PATH, PATH e locais conhecidos no Windows e no Mac, resolvendo o atalho do npm para o `claude.exe` real).
- Se a aba não puder abrir, aparece o motivo em português com o próximo passo (Claude Code não encontrado, sem login, pasta não permitida ou erro ao iniciar), no PC e no celular.
- **Configurações > Diagnóstico**: caminho do Claude Code com "Detectar" e "Testar" (roda `claude --version`), versão, login, pastas permitidas, porta e Tailscale, com "Copiar diagnóstico" (sem tokens, senhas ou e-mails).

## 0.2.0-rc5

- **Corrigida a atualização que ficava parada em "Baixando… 97%"**: o app fechava, mas o auxiliar que roda o instalador nunca chegava a executar (era iniciado de um jeito que faz o PowerShell sair sem fazer nada) e nada avisava. Agora o Órbita só fecha depois de o auxiliar confirmar que está rodando. **Quem está na rc4 (ou anterior) precisa instalar esta versão uma vez manualmente**, baixando o instalador do Release; a partir da rc5 o botão "Atualizar agora" funciona.
- A atualização mostra cada etapa — Baixando (com %), Verificando, Preparando instalação e Fechando o Órbita —, cada uma com limite de tempo. Se estourar ou falhar, aparece o motivo e o link "Baixar manualmente".
- O auxiliar espera o Órbita sair por completo, roda o instalador em silêncio e reabre o app. Se o instalador falhar, a versão anterior é reaberta e, ao abrir, o Órbita mostra o motivo.
- Registro detalhado de cada etapa em `%APPDATA%\Orbita\updater.log`.
- **"Buscar atualizações" sempre responde**, em Configurações e na bandeja: "Você está na versão mais recente (X)", "Nova versão X disponível" ou o erro (sem internet, manifesto inválido...). Pela bandeja vira notificação do Windows e, se houver versão nova, abre a janela já na seção Atualizações.
- Seção Atualizações mais fácil de achar: atalho no topo de Configurações e ponto azul discreto no ícone de Configurações da barra lateral quando há versão nova.
- **"Autenticação Anthropic: Não autenticado" enganoso**: o painel e o Diagnóstico agora usam a mesma checagem do Claude Code. Quando não dá para confirmar (demora, erro), mostra "Não foi possível verificar" com o motivo em vez de mandar você fazer login; "Não autenticado" só aparece quando o próprio Claude Code diz que não está logado. O "Fazer login" abre sem janela de console no app instalado.

- **Duplicar aba pergunta o nome**: "Duplicar aba" abre o mesmo modal de nome da criação, já com "<nome> (cópia)" selecionado para digitar por cima. Mantém grupo, tag, pasta e modelo da aba original como padrão (dá para trocar). Enter duplica, Esc cancela.
- **Nome da aba no celular**: o modal de nome agora aparece como painel na parte de baixo da tela, acima do teclado, com o campo já focado. Problemas encontrados no código e corrigidos: o celular só abre o teclado se o foco acontece dentro do toque (o modal focava depois, então não aparecia teclado); o modal era uma janela centralizada que o teclado cobria; e "Não perguntar" ficava salvo no aparelho sem nenhum jeito claro de voltar atrás — agora há **Configurações > Abas > "Perguntar o nome ao abrir uma aba nova"** (e um aviso ao tocar em "Não perguntar").
- **Renomear aba no celular** (toque longo na aba, menu da aba e Visão geral) usa o mesmo painel; no PC continua o duplo clique.
- **Modelo padrão para abas novas** (Configurações > Modelos; padrão inicial: Claude Sonnet 5.5). Salvo por usuário no banco, vale no PC e no celular. Na lista "Modelo" do chat, cada item tem "Definir como padrão" e o atual padrão mostra o selo "padrão". Toda aba nova ou duplicada nasce nesse modelo (ou no que você escolher no modal); abas já abertas mantêm o modelo que têm. Se o modelo padrão salvo deixar de existir, o Órbita usa o Claude Sonnet 5.5 e avisa.

## 0.2.0-rc6

- **Modelo indisponível**: o Claude Sonnet 4.5 foi aposentado pela Anthropic em 30/11/2026 e o erro "There's an issue with the selected model (claude-sonnet-4-5)" vem do próprio Claude Code (não era problema de formato do ID: o ID curto e o ID com data falham igual, e o apelido `sonnet` funciona). Agora a lista de modelos marca "Indisponível na sua conta" e não deixa definir esse modelo como padrão (nem selecioná-lo na aba). Isso vale para modelos aposentados conhecidos e para qualquer modelo que der erro de acesso (lembrado por 24 horas).
- Quando uma aba recebe esse erro, aparece o aviso "O modelo X não está disponível para a sua conta" com **Trocar para <modelo padrão>** e **Escolher outro modelo**; ao trocar, a última mensagem é reenviada sozinha no novo modelo. Abas antigas criadas com um modelo que não funciona mais avisam ao abrir e oferecem a troca.
- **Tarefas em segundo plano visíveis**: quando o Claude usa Bash em segundo plano (e similares), a aba mostra a barra "Em segundo plano" com cada tarefa (comando resumido, há quanto tempo, status e código de saída), **Ver saída** ao vivo (rola sozinho), **Parar** e aviso ao terminar. Quando o Claude só está esperando uma tarefa, a aba mostra "Aguardando: <tarefa>", também no celular.
- O Órbita agora recebe o término da tarefa e a reação do Claude mesmo com a aba parada (antes isso só aparecia quando você mandava a próxima mensagem).
- Tarefa longa (10 s ou mais) que termina avisa na bandeja do Windows/menu do Mac e, se estiver ligado "Notificar Resposta Concluída", também no celular.
- **Evitar tarefas em segundo plano**: opção por aba (menu ⋯) e padrão em Configurações. Instrui o Claude, no prompt de sistema da sessão, a rodar comandos em primeiro plano e mostrar a saída, a menos que você peça o contrário. Vale a partir da próxima abertura da sessão (a aba é reaberta com o contexto preservado).

- **Fim das janelas pretas do "claude"**: no app instalado aparecia uma janela de console (título "claude" / caminho em `AppData\Roaming`) para cada subprocesso do Claude Code — uma por aba aberta, mais as checagens (`auth status`, `--version`, `--print`). O app empacotado não tem console e o Windows cria um para cada programa de console iniciado por ele; o transporte do Claude Agent SDK (que inicia o `claude.exe` de cada aba) não pedia para escondê-lo. Agora **todo** subprocesso nasce com `CREATE_NO_WINDOW`: os pontos do próprio Órbita (terminal, `--print`, login, explorer, taskkill, netstat, build do frontend…) e, por uma proteção global no `subprocess.Popen`, também os criados pelo SDK. Teste automático varre o código e falha se algum subprocesso novo esquecer o flag.
- **Menos processos do Claude Code**: ao reabrir o Órbita, as abas aparecem na hora mas o processo do Claude só sobe quando a aba é usada (primeira mensagem ou aba ativa). Abas paradas por 30 minutos têm o processo encerrado e voltam sozinhas, retomando a mesma conversa (resume), quando você mandar mensagem. Abas trabalhando, com tarefa em segundo plano ou esperando permissão nunca são suspensas. Configurável em **Configurações > Memória e processos** (iniciar sob demanda; minutos de ociosidade, 0 = nunca).
- **Renomear projeto**: em Projetos (Recentes e pastas de projetos), na aba e no grupo (quando todas as abas são do mesmo projeto), a opção "Renomear projeto" (menu do item, toque longo no celular) muda só o **nome de exibição**, salvo por caminho. A pasta no disco não é renomeada (histórico e sessões continuam ligados ao caminho). O nome real da pasta aparece em texto menor embaixo; abas novas do projeto usam o nome de exibição como base; "Restaurar nome original" desfaz.
- **Ícone próprio**: o emoji 🪐 deu lugar a um planeta com anel desenhado em SVG (legível em 16px, roxo do tema, versões clara e escura) na barra lateral, no login/criar administrador, no favicon, nos ícones do PWA (72 a 512 e maskable), na bandeja do Windows (.ico 16/24/32/48/256), na barra de menu do Mac (template monocromático), no .icns e no instalador. Fontes em `build/icon/`; `python build/make_icons.py` gera tudo.
- **Borda da barra lateral**: a sidebar tinha moldura própria (padding e borda) e borda dupla, o que a desalinhava do topo do conteúdo. Agora tem uma única linha divisória de 1px e o header da sidebar tem a mesma altura do header da página (expandida, recolhida e no celular).

## 0.2.0-rc7
- **Header da aba em tela estreita**: o nome da aba (com reticências se não couber) nunca mais some. Conforme a largura real da barra, portas, modo (Auto), modelo, browser e "Nova aba" recolhem para o menu ⋯ do header (que lista as portas e o modo). Testado em 1280, 1024, 768, 600 e 390 px.
- **Celular — voltar**: a Visão Geral ganhou botão de voltar (e botão de abas) no header, no mesmo padrão da tela Projetos; o botão/gesto voltar do navegador agora volta para a tela anterior (Visão Geral → chat, Configurações → Projetos → chat) em vez de sair do app. Configurações, Histórico de abas e as demais telas cheias já tinham "‹ Voltar".
- **Celular — primeira entrada em Projetos**: o assistente "Onde ficam seus projetos?" da primeira execução cobria a tela inteira, só fechava por Salvar/Pular e mostrava o caminho da pasta em cinza claro sobre fundo branco (ilegível). Além disso a tela Projetos não tinha botão para abrir a barra lateral no celular. Agora o assistente fecha ao tocar fora/Esc ("Depois", sem gravar nada), o texto é legível e Projetos tem o botão da barra lateral.
- **Criar pasta**: "Erro ao criar a pasta." deu lugar ao motivo em português ("Já existe uma pasta com esse nome", "Esse local não está nas suas pastas permitidas…", "Nome inválido…", caminho relativo, sem permissão…). O pedido não é mais repetido sozinho (a repetição criava a pasta e depois acusava "já existe"). Depois de criar, o Órbita oferece "Abrir aba nessa pasta".
- **Duplicar aba**: confirmado por teste que duplicar só abre uma aba nova e nunca fecha nem altera a original (o modal de duplicar não tem opção de fechar a aba atual).
- **Instalação no Mac, passo a passo atual**: no macOS recente o "botão direito > Abrir" não aparece para app sem assinatura (só "Mover para o Lixo"). As notas do Release e o README agora explicam o caminho que funciona: arrastar para Aplicativos, tentar abrir uma vez, **Ajustes do Sistema > Privacidade e Segurança > Abrir Mesmo Assim**; e, como alternativa, o comando `xattr -dr com.apple.quarantine /Applications/Orbita.app` para copiar. Também ficou claro no topo qual arquivo baixar (Windows: `.exe`; Mac: `.dmg`, arm64 para chip Apple e intel para Intel) e que não é preciso usar o Terminal para instalar.
- **O .dmg agora traz o "Leia antes de abrir"** com os mesmos passos, e a janela do .dmg ganhou fundo com a seta de arrastar o Órbita para Aplicativos.
- **Instalar e abrir com um comando (P37)**: o Release traz `install-mac.sh` e `install-windows.ps1`. O script baixa o instalador certo (arm64/Intel; Windows), confere a assinatura ed25519 do `latest.json` com a mesma chave pública do app e o SHA256 do instalador (se falhar, não instala nada), instala, abre o Órbita e confere se o Claude Code está instalado e logado (se faltar, só avisa o comando oficial). Mac: fecha o Órbita aberto, copia para Aplicativos, remove a quarentena só do Orbita.app, sem sudo; `--channel rc`, `--dry-run`. Windows: instalação silenciosa por usuário. As notas do Release e o README ganharam o bloco "Instalar e abrir com o Claude Code" (texto para colar no Claude Code), o comando de uma linha e o passo manual, nessa ordem. Testado no CI (macOS arm64 e Intel, Windows): `--dry-run`, manifesto adulterado e SHA256 errado são recusados.

## 0.2.0-rc8
- **Mac: "Sair" agora encerra de verdade e o app volta a abrir (P38).** Causa: no Mac a janela é do pywebview (Cocoa na thread principal) e o "fechar" era interceptado para só esconder a janela (`closing` devolvia `False`). O Cmd+Q, "Sair" do menu do app e "Sair" do Dock passam pelo mesmo evento e eram **cancelados** pelo mesmo handler — o macOS desistia de encerrar e o app só saía com Forçar Encerrar. Além disso, com a janela escondida, clicar no Dock/ícone não fazia nada (o app não tratava a reabertura), o que parecia "não abre". Agora: Cmd+Q / menu do app / Dock > Sair / "Sair" da barra de menu encerram janela, ícone, servidor e **todos os processos filhos** (os `claude` das abas, terminais, node) em até 5 s, com saída forçada (`os._exit`) se algo travar; clicar no Dock ou reabrir o app traz a janela escondida de volta.
- **Instância única sem trava "presa"**: o Órbita grava `orbita_instance.json` (PID, porta, executável). Se o dono morreu, ou está vivo mas não responde ao `/api/ping`, a nova abertura assume (encerra o travado, só se for mesmo o Órbita) e limpa a trava; no Mac/Linux uma porta presa sem resposta também é liberada (antes só o Windows fazia isso, e no Mac o servidor novo não subia). Se a instância está viva e respondendo, a nova abertura só traz a janela dela para a frente.
- **Windows**: o Órbita entra num Job Object que derruba os processos filhos junto se ele morrer (até por "Finalizar tarefa"); "Sair" pela bandeja usa o mesmo encerramento com prazo de 5 s. Alt+F4 continua só escondendo a janela (o Órbita segue na bandeja, como avisa o aviso do primeiro fechamento); "Sair" encerra tudo.
- Microfone no Mac (só registrado, não corrigido): o WKWebView do pywebview não mostra o pedido de permissão do microfone — falta o `NSMicrophoneUsageDescription` no Info.plist do .app e o tratamento da permissão de captura de mídia na janela. Fica para depois; o aviso e o "Abrir no navegador" continuam valendo.
- **Linha de Produção**: saiu a barra "Ativar Linha de Produção" do topo do chat. Ativar fica no menu ⋯ da aba ("Ativar Linha de Produção"); a barra de etapas continua aparecendo quando a Linha está ativa.
- **Nomes longos na sidebar e em Projetos**: o nome é encurtado mantendo começo e fim (`gerenciar_cl…_iphone`), ajustando à largura; o nome completo aparece no tooltip (PC) e no menu do toque longo (celular). Em Configurações > Aparência, "Quebrar nomes longos em 2 linhas" troca o encurtamento por quebra.
- **Tela "Modelo" refeita**: lista compacta (nome, descrição curta, contexto e preço por linha), selos "padrão", "em uso" e "selecionado", "Definir como padrão" virou uma estrela pequena no fim da linha e modelos indisponíveis ficam esmaecidos. No celular os cards vazios e gigantes (o botão ficava ao lado como coluna e esticava a linha) acabaram; testado em 390 px e no desktop, temas claro e escuro.
- **PWA no iPhone**: o topo não fica mais atrás do relógio/bateria. `viewport-fit=cover` já estava; agora o app reserva `env(safe-area-inset-top/left/right)` no corpo, e modais, sheets, drawer e o aviso de desconexão respeitam as áreas seguras (rodapé nas barras e sheets). A cor da barra de status segue o tema (`theme-color` e `apple-mobile-web-app-status-bar-style`, ajustados antes da primeira pintura a partir do tema salvo; no iOS o estilo é lido na abertura, então ao trocar o tema vale na próxima abertura do app). Voltar visível em todas as telas cheias (Visão Geral, Projetos, Configurações...), testado com a área segura simulada.
- **Modo claro refeito**: a interface usava dezenas de cores escuras fixas fora dos tokens (barra lateral e topo pretos, texto branco sobre fundo claro, barras azuladas, botões com texto invisível). Agora há uma escala de superfícies e textos invertida por tema (`--z950…--z50`), camadas translúcidas (`--ov`), cores de texto por estado (`--t-*`), fundos de estado (`--*-dim`), sidebar, abas, código/markdown e entradas por token, inclusive a tela Projetos e os utilitários do Tailwind (`text-zinc-*`). Também corrigido: o `button { color: #fff }` global (fora de camada) anulava `text-zinc-*` nos botões.
- **Scripts de instalação**: "Claude Code logado" não olha mais só o código de saída do `claude auth status`. O script interpreta a saída (JSON `loggedIn` true/false; senão o texto "Not logged in"/"Logged in as…") e, na dúvida, diz **"Não foi possível verificar se o Claude Code está logado"** com o comando para conferir. Mac e Windows.


## 0.2.0-rc9

- **Tarefas em segundo plano visíveis na sidebar (P39).** Cada aba com tarefa rodando mostra uma engrenagem pequena girando com o número de tarefas (diferente do ⏳ de "Claude trabalhando"), na sidebar do PC, no drawer do celular, no rail e nos cards da Visão Geral. No PC o tooltip lista as tarefas e há quanto tempo rodam; no celular (e no PC também) tocar na engrenagem abre essa lista.
- **Ponto de aviso ao terminar**: quando uma tarefa termina numa aba que não está aberta, a aba ganha um ponto verde (código 0) ou vermelho (falhou) até você abri-la. Vermelho nunca é apagado por um verde posterior.
- **Notificação ao terminar**, com nome da aba, comando resumido e resultado: no PC pela bandeja/barra de menu (tarefas com 10 s ou mais, como antes); no celular/PWA pela notificação do sistema quando a tela não está visível e a permissão foi dada (o Órbita pede na primeira tarefa em segundo plano); sem permissão, ou com o app aberto, vira um aviso dentro do app com o botão "Abrir". Tocar na notificação do celular abre a aba. O estado de todas as abas é carregado ao abrir/reconectar (`/api/bg_tasks/all`).
- **Duplicar aba com a opção "Fechar a aba original depois de duplicar"** (desligada por padrão; a última escolha fica lembrada neste aparelho). Se ligada, duplica, abre a nova e fecha a original, que vai para "Fechadas recentemente" (com "Desfazer"). Se a original estiver com o Claude trabalhando ou com tarefa em segundo plano, o Órbita avisa e pede confirmação; cancelar mantém o modal aberto e nada é feito. Se a cópia não abrir, a original não é fechada.
- **Painel "Em segundo plano" compacto (P40).** Uma linha por tarefa (status, comando resumido, tempo) com o ✕ pequeno no fim da própria linha. O cabeçalho mostra o contador ("2 rodando · 3 concluídas"), "Limpar concluídas" e, com tarefas rodando, "Parar todas" (pede confirmação). O painel é recolhível e começa recolhido no celular; some sozinho quando não há nada.
- **Aviso de tarefa concluída sem o círculo gigante.** No lugar do aviso que cobria a tela com o comando inteiro (inclusive heredocs), entra um toast pequeno de uma linha no topo, respeitando a área segura: "✓ Concluída · comando (até 40 caracteres) · código 0" (vermelho se falhou). Some em 5 s, tocar abre a aba, arrastar para o lado dispensa; no máximo 3 empilhados, o resto vira "+N". Heredoc e comandos de várias linhas nunca aparecem: usa a descrição da tarefa ou a primeira linha (também nas notificações do sistema e da bandeja). Vale no PC e no celular. O aviso genérico (Flash) também deixou de virar um círculo com texto longo.
- **Copiar mensagem no celular**: o menu do toque longo agora é montado direto no `<body>` (portal) acima de tudo; não fica mais escondido atrás do painel de segundo plano, do input ou das barras. Testado com o painel aberto.
- **Configurações em seções**: menu lateral no PC e lista no celular (Geral, Aparência, Modelos, Abas, Projetos, Atualizações, Notificações, Memória e processos, Diagnóstico, Conta, Dispositivos), com cartões de título e descrição, toggles e selects padronizados e ações perigosas em vermelho, separadas. Claro e escuro, 390 px e 1280 px. A notificação de versão nova abre direto em Atualizações.
- **Conta** mostra só o seu usuário (e-mail, nome, trocar senha, Sair, Sair de todos os dispositivos). **Dispositivos**: celulares pareados com o atual marcado, último acesso e Desconectar. **Usuários** (só admin) virou tela própria no menu ⋯ > Administração > Usuários: listar, criar, remover e tornar/remover admin (novo `POST /api/users/set-admin`, que nunca deixa o sistema sem admin). Quem não é admin não vê o item.
- **Visão Geral**: 1 coluna no celular (sem cards cortados) e grade responsiva no PC. Card mais limpo: nome da aba, projeto, status com cor (Trabalhando, Aguardando, Finalizado, Erro), engrenagem de segundo plano, custo e 2 linhas da última resposta em texto simples (sem `**`). Filtros Todas / Trabalhando / Com segundo plano / Finalizadas, busca por nome e ordenação por atividade recente. Tocar abre a aba; o toque longo abre o menu da aba (e já não navega ao soltar).

## 0.2.0-rc10

- **Agente do Telegram (P42): controle o Órbita pelo celular, por texto ou áudio.** Serviço opcional dentro do próprio Órbita (PC, Mac ou servidor), por long polling: sem porta aberta e sem webhook. Liga e desliga em Configurações > Telegram. Um bot do Telegram só pode ser lido por **uma** instância do Órbita; se outra estiver lendo o mesmo bot, a tela avisa.
- **Configuração toda pela interface, sem .env:** cole o token do @BotFather (a tela traz o passo a passo) e clique em Conectar. Para vincular, o Órbita mostra um código de 6 dígitos (vale 10 min, uso único) e você manda `/vincular 123456` ao bot; o seu chat_id vira o único autorizado. "Desvincular" e "Remover bot" ficam na mesma tela, junto de status (conectado, último contato, erros) e atividade recente.
- **Segurança:** só o chat vinculado é atendido; qualquer outro é ignorado em silêncio e registrado (só id e horário, sem conteúdo) no log de auditoria `orbita_telegram_audit.log`, que também registra as ações (sem o texto dos prompts). O token fica só em `orbita_telegram.json` no data dir e é removido de qualquer log, erro, `/api/telegram/status` e diagnóstico. Não há terminal remoto, exclusão de arquivos nem comandos de sistema; prompts que começam com `!` (atalho de shell do Órbita) são recusados. Mensagens com mais de 3 min na fila (Órbita estava desligado) não são executadas.
- **O que dá para pedir** (texto livre ou áudio): listar projetos e abas com status (trabalhando, aguardando permissão, finalizada, erro, tarefas em segundo plano); "o lowtax acabou?" (nome aproximado; se ambíguo, o bot mostra botões); última mensagem de uma conversa (resposta de mais de 3500 caracteres vem como resumo curto + arquivo `.md`); criar aba num projeto (nome opcional) e já enviar um prompt; enviar prompt a uma aba; parar uma aba; listar e parar tarefas em segundo plano; link de pareamento para abrir no celular. Comandos diretos: `/abas`, `/projetos`, `/status <aba>`, `/ultima <aba>`, `/nova <projeto> <prompt>`, `/enviar <aba> <prompt>`, `/parar <aba>`, `/tarefas`, `/pararbg`, `/celular`, `/ajuda`.
- **Linguagem natural sem API key:** o texto livre é interpretado pelo Claude Code do próprio computador (`claude -p --model haiku`, sem ferramentas, pela assinatura já logada); com `ANTHROPIC_API_KEY` configurada, a API é usada como alternativa se o CLI falhar. O modelo só escolhe uma ferramenta da lista fechada e seus argumentos (validados); a execução é sempre do Órbita. Se não entender, pergunta. Áudio do Telegram é transcrito pelo `/api/transcribe` (precisa do Whisper instalado; sem ele o bot avisa).
- **Avisos automáticos** (cada um liga/desliga em Configurações > Telegram): aba terminou (resumo de 2 linhas e botão "Ver resposta"), Claude pediu permissão (botões Aprovar/Negar com o texto do pedido), erro numa aba e tarefa em segundo plano terminou (desligado por padrão). "Silêncio entre horários" (ex.: 23h às 7h) retém os avisos e entrega tudo junto quando termina.
- Testes: `test_p42.py` (allowlist, vinculação, roteamento com modelo simulado, nome ambíguo, mensagem longa, avisos, silêncio, token fora de logs) e teste ponta a ponta com o servidor real do Órbita, o Claude real e um Telegram simulado.
- **Ícones no lugar de emojis (P41):** a interface inteira (menus, Configurações, botões, estados, modais, sidebar, Visão Geral) agora usa ícones vetoriais lucide, no mesmo traço do ícone do Órbita, em um componente único (`Icon`, tamanhos pequeno/médio/grande, cor herdada do tema claro e escuro). Os painéis de login do Claude e do Codex e o de Atualizações ganharam o visual de Configurações; Telegram e os demais cartões de Configurações também têm ícone.
- **Estados com significado:** trabalhando é um ícone girando devagar (não mais ampulheta), segundo plano continua com a engrenagem, concluído é um check verde, erro um alerta vermelho e aviso um triângulo âmbar. Os avisos de tarefa em segundo plano, da bandeja e do sistema usam texto ("Concluída", "Falhou", "Parada") em vez de emoji.
- **Tags de aba:** as opções do modal de nome (bug, novidade, ajuste, nota, lançamento, investigar, teste, urgente) viram ícones. Abas antigas que já têm emoji no nome continuam iguais: o emoji salvo aparece como o ícone equivalente na sidebar, na barra de abas e na Visão Geral, sem alterar o nome gravado.

## 0.2.0-rc11

- **Emojis que sobraram viraram ícones (P44):** mensagens de sistema do chat (tarefa em segundo plano iniciada/concluída/falhou, avisos, contextos fixos), avisos e erros do servidor agora trocam **qualquer** emoji pelo ícone equivalente (emoji sem ícone no mapa é removido); chips de Quick Prompt e seletor de modelo também. O que você **digita** numa mensagem ou prompt continua exatamente como está: só a interface troca.
- **Nome do modelo:** o seletor mostrava "Sonnet 5 5"; agora "Sonnet 5.5" (e "Opus 4.8", "Haiku 4.5"…) quando o id não está na lista de modelos.
- **Caixa de texto:** mais respiro superior (o placeholder não cola mais na borda), espaçamento interno ajustado e distância certa dos chips de Quick Prompt acima; vazia, com várias linhas, com anexo e no modo fila, no PC e no celular.
- **Quick Prompts em cards (Configurações > Quick Prompts):** cada card tem nome curto (o do chip), ícone (seletor lucide), texto de várias linhas com markdown (editor + prévia), ação (inserir na caixa, enviar direto ou enfileirar), onde aparece (todos os projetos ou projetos escolhidos), ativo/desativado e aparelho (celular, PC ou ambos). Novo, duplicar, excluir (com Desfazer), reordenar arrastando (mouse e toque) e exportar/importar JSON. Salva sozinho.
- **Migração sem perder nada:** os prompts antigos (um por linha) viram um card cada, com nome tirado do começo do texto e sem o emoji ("Rode pro celular", "Analise este projeto e execute…"). Os prompts longos de várias linhas mantêm o texto inteiro; `\n` literal gravado por engano vira quebra de linha. A lista antiga continua no arquivo de configuração como cópia.
- **Chips na barra de entrada:** nome + ícone, rolagem horizontal e "ver todos (N)" com lista e busca. Agora também aparecem no celular (se o card permitir); no digitar `/` o menu mostra os mesmos cards.
- **Editar mensagem enviada, como no claude.ai:** o lápis transforma a mensagem num editor no próprio lugar (Cancelar/Enviar). Ao enviar, a conversa continua **a partir daquele ponto**: o Órbita usa o **fork real de sessão do Claude Agent SDK** (`fork_session` até a mensagem anterior, retomando a cópia) e as respostas posteriores saem do ramo atual. A versão anterior não se perde: navegação "‹ 1/2 ›" na mensagem alterna entre as versões (inclusive 3, 4…), trocando também a sessão do Claude. Bloqueado enquanto o Claude trabalha na aba. Aviso no editor: **arquivos que o Claude já alterou no disco não voltam ao estado anterior**. Só abas do Claude; os anexos da mensagem original não são reenviados.
- **Agrupar abas por projeto (opção manual, desligada por padrão):** Configurações > Abas, ou o atalho no menu da sidebar. Ligada, a sidebar (e o drawer do celular) e a Visão Geral mostram uma seção por projeto, com o nome de exibição, contagem, abas trabalhando, segundo plano e custo somado; recolher/expandir é lembrado por aparelho. Os grupos manuais continuam existindo: aba que está num grupo manual fica nele e o resto se agrupa por projeto; nada nos dados dos grupos manuais é alterado.
- Testes: `test_p44.py` (migração, validação e edição com `fork_session` real do SDK sobre transcripts sintéticos), `projectGroups.test.mjs`, `model.test.mjs` e e2e com prints antes/depois em `docs/p44-prints` (390 e 1280, claro e escuro).
- **Atualizador não deixa mais a versão nova passar (P43):** a rc10 estava publicada, assinada e válida, mas o GitHub não a mostrava na lista de releases (índice defasado durante um incidente), e o app dizia "Você está na versão mais recente". Agora o app também confere a lista de tags e busca o release da tag mais nova direto; se essa conferência falhar, mostra o erro real em vez de "versão mais recente". Quem está na rc9 ou anterior precisa instalar a rc11 manualmente uma vez.
- **updater.log mais claro:** cada busca registra a URL consultada, o status HTTP, o release/tag escolhido e a versão lida do manifesto.

## 0.2.0-rc12

- **Aba "Arquivos" por projeto (P45):** abra os arquivos do projeto dentro do Órbita, sem baixar. Uma aba "Arquivos · <projeto>" por projeto (se já existir, o Órbita só foca nela), com ícone próprio na barra de abas e na sidebar. À esquerda, a árvore de pastas com busca por nome e "Mostrar ocultos" (por padrão escondem `.git`, `node_modules`, `venv`, `__pycache__` e afins, a mesma regra das pastas de sistema); à direita, o visualizador com abas internas para vários arquivos abertos. No celular a árvore é uma tela e o visualizador outra, com botão voltar.
- **Como abrir:** "Arquivos gerados" no chat (clique no nome ou no olho), caminhos de arquivo na resposta do Claude (`docs/relatorio.pdf` vira link quando o arquivo existe), menu da aba na sidebar ("Abrir arquivos") e Telegram (`/arquivo <caminho>` manda o link).
- **Visualizadores:** imagens (png, jpg, gif, webp, svg) com zoom, ajustar à tela, tamanho real, fundo xadrez para transparência e setas entre as imagens da pasta; Markdown renderizado com o mesmo renderizador do chat (código e tabelas) e alternância para a fonte, com imagens e links relativos funcionando; PDF embutido (pdf.js, funciona no PWA do iPhone e nos apps de Windows e Mac) com páginas, zoom, "Largura" e busca com destaque; código e texto (py, js, ts, json, css, yml, txt, log…) com realce de sintaxe, números de linha e quebra opcional; CSV como tabela (ou fonte); HTML como fonte com "Pré-visualizar" em iframe sem scripts; vídeo e áudio no player nativo; outros (docx, xlsx, zip) mostram nome, tamanho e data com Baixar e, no app desktop, Abrir no PC.
- **Arquivos grandes:** texto até 5 MB abre inteiro; acima disso carrega em partes de 1 MB ("Carregar mais"); acima de 64 MB só Baixar. Tabelas CSV e listas de linhas mostram 500 a 3.000 linhas por vez.
- **Atualização automática:** se o Claude reescrever o arquivo aberto, o visualizador recarrega sozinho e avisa "Arquivo atualizado" (a árvore também acompanha arquivos novos); se o arquivo for removido, mostra o aviso.
- **Ações em cada arquivo:** copiar caminho, copiar conteúdo, baixar, abrir no VS Code (só desktop) e mencionar no chat (insere o caminho na caixa de texto da última aba do projeto).
- **"Arquivos gerados" refeito:** lista compacta, um arquivo por linha (ícone do tipo, nome, pasta em cinza, tamanho), miniatura pequena só para imagens, 5 linhas e "ver todos (N)". A miniatura quebrada (n3.png aparecendo como quadro quebrado com o nome por cima) tinha duas causas: (1) a detecção de nomes em lista (`- n3.png`) juntava o marcador da lista ao caminho (`imgs/- n3.png`), apontando para um arquivo que não existe; (2) o `<img>` apontava direto para o download sem tratar erro (caminho relativo errado, nome solto sem a pasta, arquivo ainda não escrito ou removido). Agora o nome é limpo, o Órbita confere se o arquivo existe (e, para nome solto, procura a pasta certa no projeto) e, se a imagem não carregar, mostra o ícone de imagem em vez do quadro quebrado ("não encontrado" para arquivo que não existe).
- **Segurança:** só lê arquivos dentro da pasta do projeto (e das pastas permitidas): o caminho é normalizado, `..` é recusado e links simbólicos/junções que saem da pasta são bloqueados (também na árvore e na busca); tudo usa a autenticação atual (cookie/pareamento), sem URL pública. SVG e HTML nunca executam script no Órbita: o SVG é exibido como imagem, o HTML só em iframe sem scripts, e o servidor responde com `Content-Security-Policy: sandbox` e `nosniff` mesmo se alguém abrir a URL direto. O link do Telegram não leva token nem código de pareamento (o aparelho já precisa estar conectado).
- Testes: `test_p45.py` (path traversal, links simbólicos, tipos, árvore, busca, leitura em partes, cabeçalhos, autenticação e `/arquivo`), `fileKinds.test.mjs` e e2e com prints em `docs/p45-prints` (390 e 1280, claro e escuro: png, md, pdf, py, csv grande, log de 6,8 MB, arquivo bloqueado fora da pasta e miniatura que falha).

## 0.2.0-rc13

- **Bot do Telegram bem mais inteligente (P46):** o bot passou a usar o gateway Orbita (Claude Sonnet) em vez do `claude -p` com Haiku, e ganhou memória, ações e confirmação. Resolve a conversa que dava errado ("pode fechar todas" pedia para parar as abas, "todas da maia" só listava, "consegue fechar a aba maia 126?" respondia "não está trabalhando").
- **Memória:** o modelo recebe as últimas 12 trocas do chat (esquecidas após 30 min sem conversa), o estado atual (abas abertas com nome, projeto e status) e a última ação executada. Respostas curtas como "todas da maia" ou "mas quero fechar a janela" agora continuam o assunto anterior.
- **Ferramentas novas:** fechar uma aba, fechar várias (por projeto, status ou todas), fechar só as finalizadas, reabrir a última fechada, renomear aba e mandar o link dos arquivos de um projeto. "Fechar" usa o mesmo caminho do botão da interface: a aba vai para "Fechadas recentemente" e dá para desfazer. "Fechar", "fecha a janela" e "tirar" fecham; "parar", "interromper" e "cancela o que está fazendo" param. Nomes aproximados funcionam ("maia 126" é "PLATAFORMA-MAIA - 126", e o número tem de ser exato).
- **Confirmação:** ações destrutivas ou em lote (fechar várias abas, parar, fechar tudo de um projeto) e fechar aba que está trabalhando ficam pendentes por 5 min, com a lista do que será afetado e o aviso de quantas estão trabalhando. "Sim", "pode", "confirma", "isso" ou os botões Confirmar/Cancelar executam; qualquer outra mensagem cancela ou substitui a pendência. A regra é do código, não depende de o modelo pedir confirmação.
- **Saída do modelo em JSON estrito** (validado; se vier inválido, uma nova tentativa pedindo correção; depois disso o bot responde "não entendi" com sugestões). O modelo pode consultar (listar, status, última mensagem) e decidir, no máximo 3 passos por mensagem. Respostas curtas, sem emoji, listas com no máximo 10 itens e "+N".
- **Configurações > Telegram > Inteligência:** provedor "Gateway Orbita" (padrão quando há token) ou "Claude Code local", URL base, token (campo de senha, guardado só na pasta de dados e nunca mais mostrado), modelo (padrão `claude-sonnet-4-6`) e botão "Testar" que mostra ok/erro e o tempo. Também valem as variáveis `ORBITA_GATEWAY_URL` e `ORBITA_GATEWAY_TOKEN` (para o servidor); estão no `.env.example`.
- **Se o gateway falhar** (tempo esgotado, 5xx ou 403), o bot cai no Claude Code local e avisa uma vez: "usando o modo local, o gateway não respondeu".
- **Cliente do gateway (`cw/orbita_gateway.py`):** timeout de 120 s; até 3 tentativas com espera de 2 a 10 s só para 502/503/504 e erro de rede, nunca para 400 nem 403; erros tipados com mensagens amigáveis; mensagens acima de 19.000 caracteres são cortadas (70% do início, aviso e o final). O token vai na URL, então nenhum log tem a URL, o texto de exceção do cliente HTTP nem o token (só endpoint, status, tipo do erro, duração, modelo e tokens estimados), e o parâmetro `t` é mascarado em logs HTTP.
- Mantém as proteções do P42: só o chat vinculado, nada de terminal e prompts que começam com "!" são recusados.
- Testes: `test_p46.py` (cliente com HTTP simulado, configuração, memória, confirmação, JSON inválido, passos, botões e 37 frases de avaliação com modelo simulado, incluindo a conversa real) e `scripts/p46_eval.py` para rodar as mesmas frases com o modelo de verdade. A integração real com o gateway só roda com `ORBITA_GATEWAY_TOKEN`.

- **Memória persistente do bot do Telegram (P47):** o bot lembra da conversa e do que você ensina, mesmo depois de reiniciar o Órbita. Tudo fica por chat vinculado, só neste computador, no arquivo `orbita_telegram_memory.json` da pasta de dados (escrita atômica).
- **Três camadas:** (1) **histórico**: todas as trocas são salvas e o prompt leva as últimas 12; (2) **resumo contínuo** de até 1.500 caracteres: o que passa das 12 trocas é resumido pelo gateway aos poucos (se a IA falhar, entra um resumo simples; nada se perde) e sobrevive a reinício; (3) **memória de longo prazo**: fatos e preferências, cada um com texto, origem e data (ex.: "maia" = PLATAFORMA-MAIA, "sempre crie abas novas com Opus", "estou trabalhando no P46").
- **Como a memória é criada:** você diz "lembra que...", "anota que..." ou "a partir de agora..." e o bot responde "Anotado: ...". Se ele perceber um apelido ou preferência repetida, pergunta "Quer que eu lembre que ...?" com [Sim] [Não] e **nunca salva sozinho**. Um [Não] não volta a ser perguntado. **Nunca guarda** tokens, senhas, chaves, conteúdo de arquivos, respostas do Claude nem dados sensíveis (saúde, finanças, documentos): se você pedir, ele recusa e explica. Tokens que aparecerem numa conversa são mascarados também no histórico.
- **Uso no prompt:** a memória de longo prazo entra inteira no system prompt (até 3.000 caracteres; se passar, saem do prompt os itens mais antigos e menos usados, sem apagar). O prompt todo fica abaixo de 19.000 caracteres, cortando primeiro a memória, depois o resumo; o estado das abas e as trocas recentes nunca saem. Os apelidos entram na resolução de nomes de aba e projeto antes do modelo: depois de "lembra que maia é a PLATAFORMA-MAIA", "fecha a maia 126" funciona mesmo reiniciando o servidor.
- **Comandos no Telegram:** "o que você lembra?" ou /memoria (lista numerada); "esquece que..." ou /esquecer <n> (pede confirmação); /esquecer_tudo (apaga memória e histórico, com duas confirmações); /resumo (mostra o resumo atual).
- **Configurações > Telegram > Memória:** lista dos itens com origem e data (editar, apagar, adicionar à mão), resumo da conversa e tamanho do histórico, "Limpar histórico" e "Apagar tudo" (com confirmação), exportar/importar a memória em JSON (itens sensíveis são ignorados na importação), "Guardar histórico da conversa" (ligado por padrão) e retenção (padrão 30 dias: as trocas mais velhas viram parte do resumo e são apagadas).
- **Desvincular o chat ou remover o bot** pergunta se a memória vai junto (padrão: apagar).
- **Privacidade:** o conteúdo da memória, do histórico e do resumo nunca vai para logs nem para o registro de atividade (só contagens e a origem). Só administradores acessam as rotas da memória.
- Testes: `test_p47.py` (recusas, apelidos, comandos, sugestões, reinício, resumo, retenção, orçamento do prompt, interface/API, exportar/importar, desvincular, logs sem conteúdo), `frontend/e2e/p47/check.py` com prints em `docs/p47-prints` e `scripts/p47_prompt_size.py` (tamanho médio do prompt).

## 0.2.0-rc14

- **Atualizar pelo botão voltou a funcionar.** Causa: ao "Sair", o app encerra todos os processos filhos (P38, rc10) e o auxiliar que roda o instalador era filho do app, então morria junto, antes de instalar. O Órbita fechava e nada era instalado (rc10, rc11 e rc12 estavam afetados; a rc6, a rc8 e a rc9 atualizaram porque não tinham isso). O auxiliar agora é protegido desse encerramento e sai do Job Object do app. **Quem está na rc10 a rc13 precisa instalar a rc14 uma vez manualmente**; daí em diante o botão funciona.
- **Erro na tela com o passo e o motivo em português**, por exemplo "Falha ao baixar: tempo esgotado", "Falha ao instalar: Instalador recusado pelo Windows" ou "Falha ao instalar: o auxiliar de instalação foi encerrado antes de instalar". Os botões "Tentar de novo" e "Baixar manualmente" (abre a página da release) aparecem junto do erro. Se o app fechar para atualizar e o auxiliar sumir sem deixar resultado, a próxima abertura avisa em vez de ficar em silêncio.
- **Saída do auxiliar em arquivo próprio:** `%APPDATA%\Orbita\updates\helper_output.log` (antes ia para o nulo, e um erro do PowerShell ficava invisível). O instalador continua em `updates\installer.log`.
- **Versão única:** o app lê a versão só do arquivo `VERSION` (empacotado no instalador). O `cw/_version.py`, que ainda dizia 0.2.0-rc7, deixou de existir. Diagnóstico, Atualizações, `GET /api/version`, bandeja e atualizador mostram o mesmo número, e um teste falha se divergirem.
- Correção: o Job Object do P38 nunca era criado ("Job Object nao configurado" no orbita.log) por causa de um handle de 64 bits sem tipo; agora é criado, e o auxiliar de atualização escapa dele.
- Para testes: `CLAUDE_WEB_PORT` escolhe a porta (sobrevive à reabertura), e builds `-teste` aceitam um canal local (`ORBITA_UPDATE_TEST_BASE` + `ORBITA_UPDATE_TEST_PUBKEY`, só 127.0.0.1); builds normais ignoram isso.
- Testes: `test_p48.py` e `docs/p48-prints` (atualização real de ponta a ponta).
- **Nova tela de entrada (P49).** Card centralizado (400px no PC; no celular, tela cheia com margem de 16px e respeitando a área segura do iPhone), fundo com gradiente escuro e o planeta com anel desfocado (SVG estático, sem animação), ícone e subtítulo "Controle suas sessões do Claude Code" e rodapé com a versão e o servidor ("Conectado a: PC-JOAO"). Funciona no claro e no escuro.
- **Formulário:** campos de 44px no mesmo estilo de Configurações, um único olho de mostrar/ocultar (o botão nativo do Edge/IE e o do Safari ficam escondidos, acabou o ícone duplicado), `autocomplete` correto para o gerenciador de senhas, aviso de Caps Lock, Enter envia, botão com carregando, erros em português dentro do card ("E-mail ou senha incorretos", sem revelar se o e-mail existe) e contagem regressiva no bloqueio por muitas tentativas (a API passa a devolver `retry_after`).
- **"Manter conectado neste aparelho"**: ligado mantém a sessão de 30 dias; desligado, o cookie some ao fechar o navegador.
- **"Criar conta" só aparece no primeiro acesso ou se o admin ligar "Permitir cadastro"** em Administração > Usuários (desligado por padrão; `ALLOW_REGISTER=false` continua proibindo). `POST /api/auth/register` com usuários existentes e cadastro desligado devolve 403. **Quem usava o cadastro aberto precisa ligar essa opção.**
- **"Esqueci minha senha"** fora do PC abre um painel (Configurações > Conta ou peça a um administrador); no próprio PC mantém o fluxo de redefinir. No celular há "Entrar com QR Code" explicando o "Abrir no celular".
- Telas irmãs no mesmo padrão: primeiro acesso (criar administrador), sessão expirada (aviso ao voltar para a aba) e "Sem conexão com o servidor" (antes, servidor fora do ar caía no app sem login).
- Testes: `frontend/e2e/p49/check.py` (Chrome e Edge, 390/1440/1920, claro e escuro), `test_auth_hardening.py` e `docs/p49-prints`.

## 0.2.0-rc15

- **Gateway: token ausente ou errado em `/api/ask`, `/api/ask/stream` e `/api/ask-image` volta a responder `403 {"error":"forbidden"}`**, o contrato que o Mnemo e o bot do Telegram esperam (o Órbita antigo já fazia isso). Na rc14 o `auth_middleware` devolvia `401 {"error":"não autenticado"}` nessas rotas. As demais rotas protegidas continuam em 401.
- Testes: `test_auth_hardening.py` (`test_gateway_ask_*`, `test_outras_rotas_protegidas_continuam_401`).

- **P54 · login depois do corte (cookie e IP real atrás do túnel).** Causa do "entro e volto para o login": o servidor aceitava a senha e criava a sessão, mas o cookie saía `Secure` num acesso por **http** (o domínio também abre em http, sem redirecionar) e o navegador o descartava; então `/api/auth/me` dava 401. A regra agora é: `Secure` só quando a requisição chegou por https (`X-Forwarded-Proto` ou `CF-Visitor`), valendo também para o cookie legado `sid`; em http (Tailscale, IP, localhost) o cookie sai normal. `COOKIE_SECURE=true` continua como override, mas não deve ser usado se o endereço também abre em http.
- **IP real atrás do Cloudflare (`cw/client_ip.py`).** Toda conexão do túnel chega ao app com o IP do gateway Docker, então o limite de 5 falhas/5 min era compartilhado por todo mundo (uma pessoa errando a senha travava as outras). Agora vale o `CF-Connecting-IP`, **só** quando o par TCP é um proxy confiável (loopback, gateway Docker do container ou `TRUSTED_PROXY_IPS`) e o valor é um IP público; vindo de qualquer outro lugar o header é ignorado. Usado no limite de login, no IP gravado na sessão, no QR, no `reset-password` e no "só localhost" (primeiro admin, instalação). Antes, um cloudflared rodando direto no PC faria todo acesso externo parecer local.
- **Front:** 401 em qualquer rota deixa de quebrar a tela (`TypeError ... reading 'filter'` no seletor de projetos: a lista `folders` vinha `undefined` do corpo de erro). O 401 leva ao login uma única vez, sem recarregar em loop. Se o login é aceito mas o cookie não foi guardado, a tela diz "Sessão não pôde ser salva: ... Acesse por https." em vez de voltar calada.
- Testes: `test_p54.py` (login por https e por http, rate-limit por IP real com dois IPs, header forjado ignorado, reset-password e "só local" atrás do túnel, gateway lido de `/proc/net/route`) e `frontend/src/utils/authEvents.test.mjs`.

- **P55 · fim do "Modo Normal / Linha de Produção".** A tela antiga "Claude Chat" com os dois cards saiu: sem abas, o app abre direto no seletor de projetos, e "Nova aba" (barra de abas, sidebar, atalho) vai direto para ele, sem perguntar o modo. A Linha de Produção sumiu da interface inteira (menu, barra de abas, sidebar, menu do projeto, menu ⋯ do chat, painéis do chat); o código do backend continua, desligado pela flag `PIPELINE_ENABLED` (padrão desligado; `/api/pipeline*` responde 404 e o `hello` não manda pipeline). Aba antiga que estava em pipeline abre normal, como chat.
- **Estado vazio da aba nova:** ícone do Órbita, nome do projeto e caminho em cinza, modelo atual (toque para trocar), até 4 Quick Prompts em cards (inserem, enviam ou enfileiram conforme a ação do card) e "Continuar uma conversa anterior" com as 3 sessões mais recentes do projeto (abre o resume; "ver todas" abre o histórico). No PC a caixa de texto já vem focada; no celular o teclado não abre sozinho.
- A notificação "Claude terminou" agora é "Órbita" com o ícone novo; a página de API Docs também.
- Testes: `frontend/e2e/p55/check.py` (390 e 1280, claro e escuro), `frontend/src/utils/emptyChat.test.mjs` e prints em `docs/p55-prints`.

- **P56 · Administração dentro de Configurações.** Causa do "não acho onde criar usuários": a tela existia em ⋯ > Administração > Usuários, mas o item ficava no último bloco do menu ⋯, depois de "Encerrar aplicação", num menu que rola (85% da altura); sem rolar até o fim, não aparecia. Agora o item fica logo abaixo de "Configurações" no menu e abre a própria tela de Configurações.
- **Novo grupo "Administração" (só admin)** no fim do menu lateral de Configurações, separado por uma linha: **Usuários** (lista com e-mail, nome, admin, último login e sessões; criar usuário com senha de no mínimo 8; tornar/remover admin; redefinir a senha de outro usuário; encerrar as sessões dele; remover com confirmação), **Cadastro** ("Permitir cadastro" do P49, desligado por padrão, com aviso de que ligar expõe a tela de cadastro) e **Acesso do gateway** (só leitura: token legado ativo, só os 4 últimos caracteres; "tokens por consumidor virão no P52"). Quem não é admin não vê o grupo e o servidor segue respondendo 403.
- Ao criar um usuário aparece o resumo (e-mail e "senha definida", a senha nunca é exibida) e o botão "Copiar instruções de acesso" (endereço + e-mail, sem senha). A tela antiga de Usuários foi removida: é uma tela só.
- Servidor: novas rotas `POST /api/users/reset-password` (encerra as sessões do usuário), `POST /api/users/end-sessions` e `GET /api/admin/gateway`; remover o último administrador agora é recusado (antes só o último usuário).
- Testes: `test_p56.py` (SQLite real: 403 para usuário comum, último admin, senha curta, redefinir senha e sessões, gateway só com 4 últimos), `frontend/e2e/p56/check.py` (390 e 1280, claro e escuro) e prints em `docs/p56-prints`.

- **P57 · grupos que voltavam sozinhos (Iazan, Okka, Maia, Mrender no kvm8).** Causa: o app não cria grupo nenhum; o que acontecia era um navegador com `localStorage` antigo (`tabGroups`) que, ao conectar num servidor **sem grupos**, tratava isso como "primeira migração" e reenviava os grupos velhos, que passavam a existir de novo (apagar e reiniciar não adiantava, o aparelho reenviava). Agora o servidor é sempre a fonte da verdade, inclusive vazio, e o `localStorage` antigo de grupos é descartado.
- **Servidor vence a mesclagem:** apagar um grupo grava num registro de grupos apagados (30 dias) e nenhum aparelho, nem um com estado antigo, ressuscita esse grupo. Aparelho desatualizado não apaga grupo que ele não conhece, e grupo com aba nunca é apagado. Instalação nova começa sem nenhum grupo.
- **Configurações > Abas > "Ocultar grupos vazios"** (por aparelho, desligada por padrão): esconde da lista os grupos sem aba; eles não são apagados e continuam nos menus de mover aba.
- Testes: `test_p57.py` (instalação nova, apagar + reiniciar, aparelho antigo, grupo com abas, validade do registro) e `frontend/src/utils/emptyGroups.test.mjs`.

- **P59 · operações e tarefas em segundo plano recolhidas no chat.** Entre duas mensagens de texto do Claude, tudo que é operação (chamadas de ferramenta, blocos de comando, saídas, início e fim de tarefas em segundo plano) vira **uma linha recolhida**, alinhada à esquerda: `› 5 operações · Bash, Read · 2 tarefas em segundo plano (1 rodando)`. Acabaram os blocos de comando soltos, as linhas centralizadas "Tarefa em segundo plano iniciada/concluída: <comando inteiro>" e os cards "N operações · Bash".
- **Início e fim da mesma tarefa são uma linha só**, que muda de estado: rodando (spinner, com o tempo) → concluída (check) ou falhou (alerta), mesmo que o fim chegue depois de uma resposta do Claude. O comando aparece resumido (descrição ou primeira linha, até 80 caracteres); o completo só ao expandir, em bloco de código rolável com "copiar". Clicar na linha abre a lista e cada item abre o próprio detalhe (comando, saída, alterações do Edit); o "aberto" é lembrado só enquanto o app está aberto. Se alguma operação falhar, a linha mostra o alerta e "1 falhou", sem abrir sozinha.
- **Configurações > Aparência > "Detalhes das operações no chat"** (por aparelho): Recolhido (padrão), Expandido ou Oculto (some do chat; as tarefas continuam no painel "Em segundo plano"). Vale também para o histórico de sessões antigas (as linhas de tarefa são reconhecidas pelo texto; uma tarefa sem fim registrado aparece como "sem resultado", sem spinner eterno) e para o celular. O painel "Em segundo plano" (P40) e os avisos não mudaram.
- Servidor: os avisos de tarefa agora gravam `task_id`, `bg_event`, `bg_status` e `exit_code`, e a saída de ferramenta grava `is_error` (a ligação por texto continua valendo para o histórico antigo).
- Testes: `frontend/src/utils/opsGroups.test.mjs`, `frontend/e2e/p59/check.py` (390 e 1280, claro e escuro; antes/depois) e prints em `docs/p59-prints`.

- **P60 · ferramentas de desenvolvimento na imagem do kvm8.** O container não tem root nem sudo, então "clone o repositório" ou `git init` não funcionavam (nem `apt`). A imagem agora traz, instalados no build: `git`, `openssh-client`, `gh` (GitHub CLI, repositório oficial), `curl`, `wget`, `unzip`, `jq`, `ripgrep`, `build-essential` e `python3-venv`. O Node passou do 20 (fim de suporte em 04/2026) para o **24 LTS**; npm e pip seguem. O app continua rodando como `orbita` (uid 1000), sem sudo.
- **Configuração que sobrevive a rebuild:** novos volumes em `${ORBITA_DIR}/dev-home/` para `~/.ssh`, `~/.config/gh` (login do GitHub) e `~/.config/git` (o `git config --global` grava em `~/.config/git/config`, via `GIT_CONFIG_GLOBAL`). O `known_hosts` do github.com já vem na imagem (`/etc/ssh/ssh_known_hosts`), conferido no build contra as impressões digitais publicadas pelo GitHub; se não baterem, o build falha.
- **Claude avisa em vez de oferecer `apt`:** no container, o system prompt diz que, faltando uma ferramenta de sistema, ela precisa entrar na imagem (P60); pacotes do projeto continuam por `npm install` local e `pip` em venv. Só liga com `ORBITA_TOOLS_HINT=1` (definido no Dockerfile); o app instalado no PC não muda.
- Testes: `test_p60.py`.

- **P61 · abas duplicadas, barra de abas legível e clonar repositório.** Causa das "dezenas de abas plataforma": no kvm8 o servidor só tinha 1 aba "plataforma" (conferido no `session_meta`); as outras eram abas-fantasma do navegador. O front criava uma aba para qualquer evento com a chave de uma aba que o servidor não listava (resto de aba fechada, evento atrasado após reconectar) e gravava essa ordem no `localStorage` (`tabOrder`); o `hello` só podava abas que existiam em `tabs`, então a lista só crescia e voltava a cada recarga. Reproduzido: com a ordem antiga no `localStorage` a contagem ia de 2 para 6; com 12 eventos de chaves desconhecidas, para 18.
- **Correção na origem:** só o evento `load` (o servidor abrindo ou reabrindo a aba) cria aba no front; o `hello` poda a ordem de abas que o servidor não tem (o servidor vence); reconectar nunca cria aba. `POST /api/open` ficou idempotente: o front manda um `request_id` e a mesma requisição (duplo clique, reenvio) devolve a aba já criada, e um duplo clique no mesmo "abrir" vira uma chamada só.
- **Configurações > Abas > Abas duplicadas:** "Procurar duplicadas" lista as abas vazias (sem nenhuma mensagem nem sessão) com o mesmo caminho e nome de outra aba, e só depois do seu clique em "Fechar N abas duplicadas vazias" elas fecham, indo para "Fechadas recentemente" (reabríveis, mesmo vazias). A aba com conversa, ou a mais antiga, nunca entra. Servidor: `GET /api/tabs/duplicates` e `POST /api/tabs/close-duplicates` (revalida cada aba na hora de fechar).
- **Barra da aba legível:** o contador de abas ("2 ⌄"), o "/" e o "+" ficam em tamanho e contraste de leitura, com alvo de toque de 28 px, e o menu de trocar de aba deixou de ser cortado pelo cabeçalho (abre sobre a tela, nos temas claro e escuro, em 390 e 1280).
- **Nova pasta > Clonar do Git:** "Nova pasta" tem "Pasta vazia" (como antes) e "Clonar do Git", com URL (https ou ssh), nome da pasta preenchido pela URL (editável), branch opcional e "abrir uma aba nesta pasta ao terminar" (ligado). Mostra o progresso e erros em português (repositório privado ou sem acesso, URL inválida, pasta já existe, git ausente); sem git ou sem credencial aparece "Configure o Git no servidor (P60)". Usa o login do `gh`/chave SSH do P60 e nunca pede senha no terminal. Só clona dentro das pastas permitidas e recusa URL com usuário/token embutido (`https://user:token@...`) explicando o porquê. Vale no app local (PC e Mac) e no kvm8. Servidor: `POST /api/clone` e `GET /api/clone/status`, módulo `cw/gitclone.py`.
- Testes: `test_p61.py` (inclui um `git clone` de verdade), `frontend/src/utils/tabOrder.test.mjs`, `frontend/e2e/p61/check.py` (390 e 1280, claro e escuro; reconectar, recarregar e dois aparelhos) e prints em `docs/p61-prints`.

- **P62 · pastas de projeto sumiam no rebuild (kvm8).** Causa: no container só `.claude`, `.ssh`, `.config/gh`, `.config/git`, `data/` e `/root/plataforma` são volumes; o resto de `/home/orbita` faz parte da camada do container e é apagado a cada rebuild. O "Nova pasta" criava em `/home/orbita`, por isso `psc` e `teste` desapareceram no rebuild do P60 (os dois estavam vazios: o `git` não existia na época).
- **Volume `projetos`:** novo `${ORBITA_DIR}/projetos` montado em `/home/orbita/projetos`, com `ORBITA_PROJECTS_DIR`. Essa pasta é a primeira raiz de projetos, é permitida e é o padrão do "Nova pasta" e do "Clonar do Git". Criar ou clonar em outro lugar do container mostra o aviso de que a pasta será apagada no próximo rebuild. `~/.gitconfig` (via `GIT_CONFIG_GLOBAL`), `~/.ssh` e `~/.config/gh` continuam em volume (P60).
- **Aba com pasta sumida não é mais descartada:** ao reiniciar, a aba fica marcada "Pasta não encontrada", com o histórico, sem subir processo, e continua na lista salva. O aviso na aba oferece **Tentar de novo** (pasta restaurada ou recriada), **Reapontar para outra pasta** (abre aba nova na pasta escolhida com o mesmo nome, modelo, tag, grupo e histórico; a antiga vai para "Fechadas recentemente") e **Fechar aba**. Mandar mensagem nessa aba explica o problema em vez de falhar. Servidor: `POST /api/tab/retry` e `POST /api/tab/repoint`.
- Testes: `test_p62.py`, `frontend/e2e/p62/check.py` (390 e 1280, claro e escuro) e prints em `docs/p62-prints`.


- **P64 · PDF não abria no app instalado.** Erro: `Setting up fake worker failed: Failed to fetch dynamically imported module ... pdf.worker.min-*.mjs`. Causa: o servidor respondia o `.mjs` com `Content-Type: text/plain` (conferido com `curl -I` no app instalado, pelo endereço do Tailscale). O Python pega os tipos do registro do Windows, onde `.mjs` é `text/plain`, e o navegador recusa módulo ou worker JavaScript com esse tipo. O arquivo existia no pacote instalado (`_internal/static/assets`; o PyInstaller leva a pasta `static` inteira), e o service worker não era o culpado. No kvm8 (Linux) o tipo já saía certo.
- **Tipos fixos:** `.mjs` e `.js` como `text/javascript`, `.wasm` como `application/wasm`, mais `.json`, `.svg`, `.webmanifest`, `.css` e fontes, sem depender do sistema (`cw/staticmime.py`). `index.html` sai com `Cache-Control: no-cache`.
- **Se o worker não carregar mesmo assim**, o PDF abre sem worker (o código do worker vem no próprio pacote) com o aviso discreto "Modo compatível", em vez de tela de erro.
- **Service worker:** só guarda no cache resposta boa e com tipo de script certo (nunca 404 nem HTML no lugar de um `.js`/`.mjs`); a navegação não usa o cache HTTP; caches de versões antigas continuam sendo apagados ao atualizar.
- Testes: `test_p64.py` (Content-Type de cada extensão, mesmo com o registro do Windows errado; todo arquivo referenciado pelo `index.html` e pelos chunks existe em `static/assets`; o spec leva `static` inteiro) e o e2e do P45 com `ORBITA_BREAK_WORKER=1` (worker bloqueado, build de produção).

- **P63 · gateway e consumidores no Sonnet 5.5.** `/api/ask`, `/api/ask/stream` e `/api/ask-image` passam a usar `claude-sonnet-5-5` quando o consumidor não manda `model`. O padrão muda com a variável `GATEWAY_DEFAULT_MODEL` (aceita id ou apelido) e aparece em Configurações > Administração > Acesso do gateway.
- **Apelidos estáveis:** o campo `model` aceita `sonnet`, `opus` e `haiku`, que apontam para a versão atual (hoje `claude-sonnet-5-5`, `claude-opus-5-5` e `claude-haiku-5-5`). O mapa fica só em `cw/gateway_models.py`; a tela de administração lista os apelidos.
- **Sem fallback silencioso:** modelo desconhecido ou aposentado responde `400 {"ok":false,"error":"modelo indisponível: <nome>"}`. Quem manda um id explícito (ex.: `claude-sonnet-4-6`) continua funcionando enquanto o modelo existir. A resposta passa a trazer `model` (o efetivamente usado) e o log registra endpoint, provedor, modelo, status e duração, sem conteúdo nem token.
- **Bot do Telegram:** o gateway interpreta os comandos com `haiku` (mais barato e rápido) e só usa `sonnet` se a interpretação falhar duas vezes. Configurações > Telegram > Inteligência mostra e permite trocar os dois modelos (modelo e modelo de reserva).
- Testes: `test_p63.py` (padrão, variável, apelidos, 400, id antigo, log, tela de administração, haiku com fallback para sonnet) e `scripts/p63_compare.py` (comparação real 4.6 x 5.5). Deploy no kvm8 junto com o fechamento da rc15.
- **kvm8:** `~/.codex` (login e config do Codex CLI) agora também é volume (`${ORBITA_DIR}/dev-home/codex`), como `.ssh`, `gh` e `git`: pendência do P62. Criar a pasta no servidor com dono 1000:1000.

## 0.2.0-rc16

- **Órbita P1c · prompts longos pelo Telegram.** Modo `/longo`: envie o prompt em várias mensagens ou como arquivo `.md`/`.txt` (até 512 KB, 200 mil caracteres) e execute com um botão. Execução única, aviso de conclusão único só no fim real, cancelamento com `/cancelar` e recuperação da resposta completa. O bot nativo continua opcional (precisa do token configurado).
- **Órbita P2 · Brain Connect.** Cada projeto pode ser associado a uma conversa do ChatGPT (só administrador). O botão Brain abre a conversa em janela/aba externa (o ChatGPT não permite incorporação); o prompt colado vira rascunho no chat, com contagem de caracteres e confirmação antes de executar, e a resposta do Claude pode ser copiada de volta. A URL fica só no seu computador (`claude_web_brain.json`, permissão 0600), nunca é enviada a terceiros, e só aceita `https` de `chatgpt.com`/`chat.openai.com`.
- **P2.1 · estabilização.** Rotas do Brain exigem administrador e mesma origem; várias correções de UX e de validação de URL.
- **Atualização:** seus dados, configurações e sessões não são tocados. Nenhuma mudança no atualizador, nas credenciais ou nos gateways.

## 0.2.0-rc17

**Versão corretiva (Órbita P1.1.1)** — resolve o travamento de sessões com Claude Code desatualizado.

- **Claude Code desatualizado não trava mais a sessão.** O Órbita confere se o Claude Code instalado no computador aceita o modelo da aba (ex.: o Claude Opus 5.5 exige a versão 2.1.280 ou mais nova) **antes** de enviar ou retomar. Se não aceitar, a mensagem não é enviada, o histórico fica preservado e aparece uma explicação clara com o que fazer.
- **Novo painel "Motor Claude"** (Configurações > Diagnóstico): mostra qual Claude Code o Órbita está usando, a versão, de onde vem e a compatibilidade com cada modelo. Botões para verificar compatibilidade e atualizações, **Atualizar Claude Code** (só no próprio computador, só por administrador, com confirmação e sem sessões em execução) e copiar o diagnóstico.
- **Mensagens com estado real.** Uma faixa acima do campo de texto mostra Enviando, Recebido, Na fila, Em execução, Compactando, Concluído, Falha, Cancelado, Conexão interrompida ou Resultado desconhecido. Uma mensagem só parece enviada depois que o Órbita confirma o recebimento; se for recusada, o texto volta ao campo.
- **Sem mensagens duplicadas** ao repetir o envio depois de uma falha de rede, e **nenhuma tarefa é reexecutada sozinha** depois que o Claude já usou ferramentas.
- **Recuperar sessão**: mostra o estado real, retoma a conversa, cancela uma execução travada (com confirmação) ou cria uma sessão de recuperação com contexto que você revisa. O histórico nunca é apagado.
- **Erros em português claro**, separados por tipo (versão incompatível, contexto esgotado, compactação, autenticação, limite de uso, rede, tempo esgotado, processo, modelo indisponível), com detalhes técnicos opcionais.
- **Copiar diagnóstico da sessão** para suporte, sem tokens, senhas, e-mails, caminhos pessoais nem conteúdo de conversas.
- Configurações, login, projetos e sessões das versões anteriores são preservados.

## 0.2.0-rc18

**Roteamento inteligente pelo Telegram e Tailscale Connect.** Inclui tudo da rc17 (correção do Claude Code desatualizado, estados reais das mensagens, Recuperar sessão).

- **Telegram · roteamento inteligente (P1c.1/P1c.2).** Um prompt longo que termina (ou começa) com uma instrução de gerenciamento, como "crie uma aba pra lowtax", não envia mais essa instrução ao Claude. O Órbita identifica o comando, mostra um cartão de confirmação (projeto, nome da aba, número do prompt, caracteres, partes e prévia) e só executa depois do seu toque. Botões: criar aba e executar, criar aba sem executar, alterar destino, editar nome, visualizar prompt, enviar tudo como prompt e cancelar. Apelidos de projeto (`/apelido charlote lowtax`). Frases ambíguas ou compostas nunca executam sozinhas.
- **Sem versões antigas.** Se chegar uma parte nova depois do cartão, os botões antigos deixam de valer e o Órbita revisa antes de executar. Criar aba, sessão e execução continuam idempotentes (clique duplo não duplica).
- **Tailscale Connect (P3)** em Configurações > Tailscale Connect: instalado ou não, versão, estado, conectar (`tailscale up` sem alterar seus ajustes, login pelo site oficial), abrir o aplicativo oficial, seus dispositivos, copiar o endereço de acesso ao Órbita, diagnóstico passo a passo (somente leitura) e guia de instalação. Só o administrador, só a partir do próprio computador onde o Órbita está instalado: acesso por navegador remoto, PWA, túnel/proxy ou servidor (VPS) vê apenas o guia. Não habilita SSH, Funnel, exit node, nem mexe em firewall, DNS ou rotas.
- **Instaladores** Windows (.exe) e macOS (.dmg arm64 e Intel) com o **manifesto assinado** do atualizador, como nas versões anteriores. Seus dados, configurações e sessões são preservados.
- **Segurança reforçada nas ações locais.** Controlar o Tailscale e atualizar o Claude Code só funcionam a partir do próprio computador: além de conexão local, o Órbita confere que quem está do outro lado é um navegador ou a janela do próprio Órbita, e não um proxy ou túnel (Cloudflare Tunnel, ngrok, nginx, SSH...) que apenas chega por 127.0.0.1. Celular, rede local, Tailscale e acesso remoto só veem o guia.

## 0.2.0-rc19

**Atualização remota do Órbita pelo celular (P3.3).** Inclui tudo da rc18.

- **Atualizar de qualquer lugar.** Em Configurações > Atualizações, pelo celular/PWA, você vê qual computador está acessando (nome, sistema, versão, canal e como chegou: Tailscale, rede local ou internet), busca atualizações, lê o changelog e escolhe **Atualizar agora** ou **Atualizar quando as execuções terminarem**.
- **Sem interromper o trabalho.** Antes de instalar o Órbita confere execuções ativas, prompts na fila, ferramentas e operações pendentes. Se houver atividade, a solicitação fica registrada no computador (continua mesmo se você fechar o navegador) e só instala quando tudo terminar. Nenhuma sessão é encerrada. Com o estado desconhecido, nada é instalado. Durante a instalação nenhuma execução nova começa.
- **Progresso real, sem simulação:** aguardando execuções, verificando assinatura, baixando (com %), verificando integridade, instalando, reiniciando, reconectando e concluída ou falha. O celular reconecta sozinho ao reiniciar e só declara sucesso quando o Órbita confirma a **versão instalada**; a interface em cache (PWA) é atualizada automaticamente.
- **Segurança.** Desligada por padrão: habilite **uma vez, no próprio computador**, em “Permitir atualização remota do Órbita por dispositivos autorizados” (revogável na hora). Cada instalação exige conta de administrador, senha digitada na hora, confirmação do computador e da versão, proteção CSRF, anti-replay e idempotência, com registro de auditoria. Só instala versões oficiais pelo atualizador existente (manifesto assinado, SHA256, plataforma/arquitetura/canal; sem downgrade). Não controla o Claude Code, o Tailscale, o firewall nem executa comandos.
- **VPS/Docker e código-fonte** mostram que o mecanismo de atualização é outro (deploy/git) e nunca executam instaladores de desktop.
- Configurações, projetos, abas, sessões, histórico, Telegram, Brain Connect, Tailscale Connect e dispositivos pareados são preservados. Prompts anteriores nunca são reexecutados.
- **Para usar:** atualize esta vez pelo próprio computador (Configurações > Atualizações) e habilite a permissão remota; das próximas vezes, o celular basta.
- **Autorização por aparelho.** Além da permissão geral, cada celular pareado é autorizado (e revogado) individualmente no computador, com último uso; apagar o aparelho em Dispositivos revoga também a atualização. Identidade = sessão do pareamento, nunca IP/nome.
- **Senha só em conexão protegida.** A confirmação por senha é recusada em HTTP puro na rede local; vale em HTTPS, Tailscale ou no próprio computador.
- **Nada novo começa durante a instalação.** A trava de atualização agora cobre chat, terminais, Agent Gateway, Telegram, melhorar prompt e plano de uso; o botão Atualizar do computador usa a mesma coordenação e nunca instala se o estado for desconhecido.
- **Recuperação mais rígida.** Estado salvo incoerente cancela a atualização; só conta como concluída com a versão esperada e o servidor funcionando.

## 0.2.0-rc20

- **Execuções travadas não prendem mais o Órbita (P1.2).** Parar agora é uma operação com estados e prazos (solicitado, interrompendo, aguardando, não respondido, encerramento forçado disponível, cancelado ou resultado desconhecido); o "parando…" infinito acabou e cliques repetidos reutilizam a mesma operação.
- **Forçar encerramento desta execução**: com confirmação, encerra só os processos comprovadamente da execução (e filhos/órfãos registrados), confere se morreram, libera a aba e preserva histórico e fila. Nunca encerra processos por nome nem de outras abas.
- Monitor de saúde da execução (tempo, última atividade, ferramenta, tarefas em segundo plano, processo, cancelamento) que distingue execução longa legítima de possível travamento, sem encerrar nada sozinho.
- "Em segundo plano": tarefas de processos que já não existem viram "órfã" em vez de ficar "rodando"; última atividade por tarefa e remoção individual.
- "Recuperar sessão" ampliada (verificar novamente, cancelar, forçar, recuperar estado, retomar, sessão de recuperação, copiar diagnóstico) e fila retida após recuperação, com Continuar/Descartar/Editar; nada é reexecutado sozinho.
- Atualização do Órbita: processo comprovadamente inexistente não bloqueia mais; execução ativa, travada ou de estado desconhecido continua bloqueando (UpdateGate inalterado).
- **Diário persistente de execuções (P1.2.1):** o Órbita agora registra, só com dados técnicos (sem conversas, comandos, saídas, tokens ou senhas), o ciclo de cada execução e dos cancelamentos. O registro sobrevive ao reinício do Órbita e do computador; depois de um reinício a execução aparece como "resultado desconhecido", a fila fica retida e nada é reexecutado sozinho.
- **Configurações > Diagnóstico > Histórico de execuções e incidentes**, com cópia de um diagnóstico sanitizado para suporte e retenção limitada (30 dias).
- **Encerramento forçado mais seguro:** só com posse comprovada (token de início conferido no instante de encerrar), nunca serviços que escutam em porta, outras abas ou o próprio Órbita; exige administrador e confirmação (o Telegram não pode acionar) e fica indisponível na plataforma em que o autoteste de isolamento falhar.
- Tarefas em segundo plano: "remover da lista" não encerra processo (e diz isso); encerrar órfã só individualmente, com confirmação e posse comprovada.
- Codex e Antigravity: só aparecem as ações que realmente funcionam.
- Corrigido: mensagem enviada durante um cancelamento pendente herdava o cancelamento.

## 0.2.0-rc21

- **Estabilidade e velocidade (P1.3):** o Órbita travava porque trabalho pesado rodava no "coração" do servidor (event loop) e, enquanto isso, nada respondia: nem abas, nem prompts, nem o acesso pelo Tailscale. Isso foi retirado do caminho.
- Reconectar a tela (celular, Tailscale, janela) não monta mais o histórico inteiro de todas as abas: com 20 abas longas caiu de ~2 s para ~0,2 s (com 3 telas ao mesmo tempo, de ~6 s para ~0,5 s).
- Consultar o IP do Tailscale a cada reconexão não congela mais o servidor se o Tailscale estiver lento; as telas de portas e processos não bloqueiam mais as demais.
- Enviar prompt, digitar rascunho, mexer na fila e abrir/fechar abas não esperam mais o disco; os dados são gravados em segundo plano e confirmados antes de qualquer encerramento.
- Fechar uma aba tem prazo: se o Claude demorar a encerrar, a aba fecha e o processo termina em segundo plano (nada é abandonado).
- "Aguardando ferramenta" volta para "Em execução" assim que a ferramenta termina (inclusive com ferramentas em paralelo).
- A conexão em tempo real que ficava "conectada" mas parada agora é detectada e refeita sozinha (servidor e navegador).
- **Vigia do event loop:** `/api/health/loop` (administrador) mostra o atraso do servidor; se ele ficar mais de 5 s sem responder, a pilha de threads (sem conversas) é guardada em `diag/` para investigação. O vigia só observa: nunca reinicia nada.
- Sem mudança de formato de dados e sem novas funcionalidades.

## 0.2.0-rc22

- **Várias janelas (P1.4):** o Órbita agora abre outras janelas próprias, sem precisar do navegador. Menu ☰ > **Nova janela** (Ctrl+N no Windows, Cmd+N no Mac) e **Janelas…** para ver, alternar e fechar cada uma.
- Clique direito numa aba (ou o menu da conversa) > **Abrir em nova janela** ou **Mover para nova janela**. A conversa continua sendo a mesma: nenhuma sessão nova, nenhum prompt reenviado, nenhuma execução iniciada.
- Cada janela tem seu projeto, aba, barra lateral, rolagem, tamanho e posição (inclusive em outro monitor). Duas janelas na mesma conversa acompanham a execução ao mesmo tempo.
- Fechar uma janela não encerra o Órbita nem interrompe nada; a janela original continua indo para a bandeja. Para encerrar de vez: Sair na bandeja ou **Encerrar aplicação**.
- Opção "Restaurar as janelas da última utilização" (desligada por padrão): reabre as janelas, nas mesmas conversas e posições (monitor desconectado não deixa janela fora da tela), sem reenviar nada.
- Segurança: só o app neste computador abre e controla janelas; celular, Tailscale e páginas externas não podem. Limite de 5 janelas.
- Um único backend (um servidor, um Telegram, um Gateway, um atualizador) para todas as janelas; o acesso pelo celular/Tailscale não muda.

## Histórico — P10.1 Órbita Brain (publicado na 0.2.0-rc22)

- **Órbita Brain:** cada projeto ganha um Brain permanente (planejamento, conhecimento, prompts numerados, decisões e pendências) e há um Brain global. Conversas ficam só neste computador; o conhecimento vive numa pasta/repositório Git privado seu (modelo "Adapt Brain" em `docs/brain/adapt-brain-template`).
- Configurações > Órbita Brain: escolher/inicializar/clonar bases (sem sobrescrever arquivos), associar projetos, ver o estado do Git (buscar, atualizar por fast-forward, commit dos arquivos escolhidos e push com confirmação), autorizar motores, backup e restauração.
- O Brain só gera texto (sem ferramentas, não executa comandos nem faz deploy); documentos da base são tratados como dados não confiáveis. Se o motor atingir o limite, a conversa é preservada.


## Histórico — P10.1.1 Brain persistente (publicado na 0.2.0-rc22)

- **O Brain agora é uma conversa permanente de verdade**: uma por projeto (e a global), com o histórico completo salvo neste computador e a sessão do Claude Code **retomada** a cada mensagem. Se a sessão interna se perder (arquivo apagado, outro computador, outra conta), o Órbita cria outra, restaura o contexto (memória, checkpoints, mensagens recentes, conhecimento do projeto) e avisa — sem abrir conversa nova.
- Resposta **ao vivo** (streaming), botão **Cancelar**, resposta parcial preservada em falhas, e **sem reenvio automático** de mensagens com resultado incerto. Várias janelas veem a mesma execução e o mesmo histórico (uma execução por Brain; rascunhos protegidos).
- Nova aba **Sessão**: sessão ativa, **checkpoints** de recuperação (o resumo do modelo nasce como proposta; você valida antes de virar contexto confiável e pode publicá-lo na base) e **diretrizes permanentes** globais e por projeto.
- Configurações > Órbita Brain: assistente "Qual é a pasta da sua base de conhecimento?" (seletor de pasta, verificação de Git/Obsidian/estrutura sem criar nada, completar estrutura sem sobrescrever) e **backup criptografado** do histórico para levar a outro computador.
- Base compatível com **Obsidian** (Markdown puro, frontmatter, wikilinks); edições externas com o Órbita aberto entram no contexto.
- **Removido o Brain Connect** (associação a conversas externas do ChatGPT); a configuração antiga não é apagada (cópia em `orbita_brain/legacy/`).
- O Brain continua sem ferramentas: não executa comandos, não escreve em código, não faz deploy; a restrição é verificada a cada execução (não é só instrução de texto). Sem API paga e sem troca automática de motor.

## 0.2.0-rc23

- **O Brain agora tem um assistente de primeiro uso**: ao abrir um Brain sem base, em vez de um aviso vermelho, o Órbita explica em linguagem simples o que é o Brain, a base de conhecimento, o GitHub e o Obsidian (opcional) e leva você até a conversa em poucos passos — criar uma base local, usar uma pasta que você já tem, conectar um repositório Git ou reaproveitar uma base já cadastrada. Dá para configurar depois e continuar conversando.
- **Pasta padrão automática** (Documentos\Orbita\Brain no seu computador), com seletor de pasta, criação só mediante confirmação e sem tocar nos seus arquivos.
- **Base padrão**: ao abrir o Brain de outro projeto, o Órbita sugere a base que você já usa (você confirma; nada é associado sozinho). A conversa e a sessão existentes são preservadas, e o aviso some na hora em todas as janelas.
- **Correção da associação**: o Brain do projeto não "enxergava" a base cadastrada porque a associação era um passo separado e a tela não atualizava; agora há uma ação direta no próprio aviso e todas as janelas atualizam juntas.
- **Mensagens do Brain em Markdown**: negrito, títulos, listas, tabelas, código com botão de copiar, links e citações aparecem formatados (inclusive durante a resposta ao vivo); o texto original continua guardado e é o que "copiar" entrega. HTML e links perigosos são bloqueados.
- **Sincronização em um clique**: "Sincronizar conhecimento" verifica, busca, mostra o que será enviado (e o que fica de fora por segurança), cria o commit com mensagem sugerida, integra o que veio do GitHub e envia. Primeiro envio com configuração automática do acompanhamento do ramo (qualquer nome de ramo), sem nunca sobrescrever o remoto. O Git completo continua em "Git avançado".
- **Conflitos**: as duas versões são preservadas e mostradas lado a lado; você resolve à mão ou pede uma proposta ao Claude Code (sessão separada, sem ferramentas, nada é aplicado nem enviado sem a sua aprovação; conteúdo comercial/sensível fica com você).
- A pasta padrão dentro do OneDrive/Dropbox/iCloud passa a vir com um aviso de cuidados (nada é movido).
- **Agrupar abas por projeto agora vem ligado** (inclusive para quem já usava o Órbita, uma única vez); continua possível desligar.

## 0.2.0-rc24

- **Anexos no Brain**: agora dá para anexar arquivos às conversas do Brain, como nas conversas normais: botão **Anexar**, vários arquivos de uma vez, arrastar e soltar, colar capturas de tela, câmera/galeria no celular, pré-visualização, barra de progresso, cancelamento e remoção antes de enviar. Dá para enviar só texto, texto + anexos ou só anexos.
- **O Brain realmente lê os anexos**: imagens (PNG, JPG, WEBP, GIF; BMP é convertido) chegam ao Claude como imagem de verdade; PDFs (inclusive digitalizados) chegam como documento; Markdown, texto, CSV, JSON, HTML, XML, YAML, logs e código chegam como texto; DOCX, XLSX e PPTX têm o texto extraído localmente. A interface diz claramente o que foi possível: *imagem para análise visual*, *disponível para análise*, *texto extraído*, *armazenado, não interpretável* ou *falha*. HEIC, DOC/XLS/PPT antigos, RTF e ODF ficam só guardados (o Brain avisa que não consegue lê-los).
- **O Brain continua sem ferramentas**: nada é executado; macros, executáveis, arquivos compactados e Office com macros são recusados; HTML/SVG nunca são exibidos como página (só como texto); instruções escritas dentro de um documento ou imagem são tratadas como dado e não mudam as regras do Brain.
- **Seus anexos ficam no seu computador**, em uma cópia controlada pelo Órbita (não dependem do caminho original), isolados por projeto, com SHA-256, e continuam disponíveis depois de reiniciar, compactar a conversa ou perder a sessão do Claude. Mensagens antigas continuam mostrando os anexos (abrir/ampliar imagem, ler Markdown/texto, baixar o original, copiar o texto extraído, ver informações).
- **Reutilize e recupere anexos antigos**: "Anteriores" reaproveita um arquivo já enviado sem duplicá-lo, e pedir "analise novamente aquele PDF" faz o Órbita recuperar o documento certo (ou o Brain pergunta qual, se houver mais de um). Só trechos relevantes entram no contexto, nunca tudo.
- **Ações explícitas** sobre um anexo: analisar, extrair conhecimento, propor memória/decisão/pendências, **salvar um registro de fonte na base de conhecimento** e **compartilhar o original** (pedem confirmação; nada vai ao GitHub sem o seu commit e push, e a pasta `attachments/` da base continua protegida pelo `.gitignore`).
- **Backup criptografado v2** inclui os anexos privados e confere a integridade (SHA-256) ao restaurar; backups antigos continuam restauráveis.
- Funciona no navegador e no celular (Tailscale): os arquivos são guardados no computador que roda o Órbita.
- Limites: 25 MB por arquivo (20 MB por imagem), 8 anexos e 60 MB por mensagem, 2 GB por projeto.
- **Uma única barra lateral**: o Brain não tem mais segunda barra. A barra principal ganhou a seção **BRAINS** (Brain global + um por projeto, com busca, indicador de atividade e opção de recolher, que é lembrada). Os Brains vêm do cadastro de projetos, **não das abas abertas**: o Brain de um projeto sem nenhuma aba continua acessível (conversa, anexos, conhecimento, prompts, decisões, pendências) sem criar aba de execução. Se a pasta do projeto não existe neste computador, o Brain abre normalmente e só pede a localização quando você for executar um prompt.
- **Nome amigável do projeto** em todo lugar; renomear não cria outro Brain nem perde o histórico (o identificador é estável).
- **Instruções do Brain em três níveis**: regras de segurança do Órbita (fixas), instruções globais (arquivo `BRAIN.md` da base) e instruções do projeto (`INSTRUCOES.md` na base) — com editor, Markdown renderizado, importar/copiar, aviso se o arquivo mudar fora (Obsidian/Git) e "instruções efetivas" mostrando origem e precedência. Valem na **próxima mensagem**, inclusive em sessões retomadas. Há um modelo opcional de gestão de projetos (não é imposto). Nenhuma instrução editável enfraquece as regras de segurança.
- **Prompts legíveis**: prompts do Brain aparecem num cartão identificado (P98 — título) com quebra de linha, expandir, copiar e editar; o texto é preservado integralmente.
- **Executar no Claude Code**: um clique (depois de revisar) abre uma aba **nomeada com o identificador do prompt** (ex.: P98) no diretório do projeto certo e envia o texto completo pelo mecanismo normal das abas. Protegido contra clique duplo, reenvio e projeto errado; cada execução fica registrada (prompt, projeto, mensagem de origem, texto enviado, sessão, estado). Nada é executado por texto gerado pelo modelo.
- **Enviar relatório ao Brain**: depois da execução, você revisa o relatório e o encaminha ao Brain, que o recebe como dado a analisar (não aprova nem gera o próximo prompt sozinho).
- Anexos compartilhados agora vão para `documentos-compartilhados/` na base, que **pode** ser versionada (só entra no Git se você fizer commit e push); os anexos privados (`attachments/`) continuam sempre fora do Git.
- Correção: gravação do `config.json` do Brain podia falhar no Windows quando lida ao mesmo tempo por outra janela.
- **Banco do Brain atualizado automaticamente (v3 → v5)**, com cópia de segurança prévia em `backups/pre-migracao/` (conversas, sessões, checkpoints, memória, prompts e anexos preservados). Uma versão anterior **não abre** o banco novo: para voltar à rc23 use o procedimento de restauração do guia de release (`scripts/p1018_rollback_db.py`), que preserva uma cópia integral dos dados mais recentes.
- **Estabilidade e segurança**: leitura de configuração sem travar o servidor, gravações tolerantes a arquivo em uso no Windows (config, instruções e base de conhecimento), listagem de projetos fora do laço principal, abertura de aba de execução que aguarda a aba ficar pronta antes de enviar o prompt (nada é enviado para o projeto errado nem reenviado sozinho). O Brain continua sem ferramentas e sem API paga: instruções editáveis nunca autorizam ferramentas, execução ou acesso a outro projeto.

## Interno — notas de integração da 0.2.0-rc22

- **Órbita Brain persistente**: uma conversa permanente por projeto (e uma global), guardada localmente; o Claude Code é retomado a cada mensagem, com recuperação automática se a sessão interna sumir (o histórico reconstrói o contexto).
- Respostas em tempo real, cancelamento que preserva o texto parcial, várias janelas sincronizadas, checkpoints (propostos até você validar) e memória em Markdown compatível com Obsidian e Git.
- Assistente para escolher a pasta do Adapt Brain existente: identifica Git e Obsidian e só cria o que falta, sem sobrescrever nada.
- Backup criptografado do histórico (portável entre computadores) e `rekey-project` para quando o projeto muda de caminho.
- O Brain Connect antigo foi removido (a configuração antiga foi copiada, não apagada).
- Segurança: o Brain roda sem ferramentas, MCP, plugins ou hooks (`--tools ""`, `--permission-mode dontAsk`, verificação na inicialização).
- Correções: checkpoint com sessão perdida deixou de falhar (502); conflito de execução responde 409; erros de motor trazem código explícito.
- Publicada no canal Teste como pré-lançamento (P10.1.3).

## 0.2.0-rc25

- **Arquivos ZIP no Órbita Brain**: anexe um `.zip` (botão Anexar, arrastar e soltar ou "Anteriores") sem descompactar antes. O Órbita valida o pacote, extrai com segurança, mostra a lista de arquivos (analisados, ignorados e bloqueados, com o motivo) e disponibiliza Markdown, textos, código (só como texto), PDFs, imagens e Word/Excel/PowerPoint para o Brain, sem enviar o pacote inteiro ao modelo: documentos-chave primeiro e o resto por busca nas perguntas seguintes.
- O ZIP original fica guardado (baixar, reutilizar, entra no backup criptografado); trocar de projeto, reiniciar ou perder a sessão do Claude não perde nada. Dá para propor e, **só com sua confirmação**, incorporar os documentos do pacote à base de conhecimento (sem sobrescrever e sem commit/push).
- Segurança: protege contra ZIP bomb, Zip Slip, caminhos absolutos, links simbólicos, executáveis (inclusive disfarçados), ZIPs aninhados, arquivos protegidos por senha e excesso de arquivos; um arquivo bloqueado não derruba o pacote.
- Cancelar o envio de um ZIP durante a extração agora interrompe de fato o processamento no servidor.
- Banco do Brain migrado para a versão 6 (com cópia automática antes); para voltar à rc24 restaure a cópia pré-migração.

## 0.2.0-rc26

- Inclui tudo da rc25 (não publicada): **arquivos ZIP no Órbita Brain** — anexe um `.zip` sem descompactar; o Órbita valida (ZIP bomb, Zip Slip, links, executáveis, senha, ZIP aninhado), extrai com segurança, mostra a lista de arquivos analisados/ignorados/bloqueados e entrega ao Brain só o que importa, com busca nas perguntas seguintes. O original fica guardado (baixar, reutilizar, backup) e dá para incorporar documentos à base só com a sua confirmação.
- Brain: a memória (contexto, preferências, objetivos, decisões, pendências, resultados) é registrada automaticamente, sem aceitar/rejeitar item por item; hipótese nunca vira fato sozinha, e informação sensível só é gravada depois da sua confirmação.
- Brain: todo prompt numerado gerado na conversa é registrado sozinho (identificador, título, projeto, conversa de origem), com versões preservadas ao revisar; executar no Claude Code continua exigindo o seu clique.
- Brain: conversa redesenhada (menos espaço vazio, listas, títulos e tabelas legíveis, sem cartões e bordas demais, sem rolagem horizontal); anexos aparecem pelo nome do arquivo, clicável.
- Brain: instruções em quatro níveis — Sistema Órbita, Corporativo, Pessoal e Projeto — com editor, importação/exportação em Markdown, instruções efetivas e precedência; valem já na mensagem seguinte.
- Banco do Brain migra direto da versão 5 (rc24) para a 7 (ZIP + memória/prompts/instruções) com cópia de segurança automática antes; a rc24 não abre o banco novo (há script de volta).


## 0.2.0-rc27

- **Brain com acesso a arquivos**: o Brain agora consulta, só para leitura e sob demanda, arquivos da pasta do projeto, da base de conhecimento e de pastas extras que você autorizar (Markdown, TXT, JSON, YAML, CSV, código, logs, PDF, imagens, Word/Excel/PowerPoint). Relatórios que citam arquivos (ex.: `P0.1_INVENTARIO_KVM8_….md`, `raw/`) são conferidos direto no disco, sem copiar e colar.
- **Consulta entre projetos**: "Consulte o Brain da Charlote…" busca na base de conhecimento do outro projeto e mostra a origem. Nenhum Brain consulta outro sem a sua autorização (Configurações → Órbita Brain → Acesso a arquivos e entre projetos), e dá para marcar projetos como restritos.
- **Seguro por desenho**: o Brain continua sem ferramentas — não executa comandos nem altera arquivos. Chaves privadas, `.env`, tokens, certificados e bancos nunca são lidos; segredos em trechos são redigidos; links, junções, caminhos UNC e `..` são bloqueados; conteúdo lido é tratado como dado não confiável.
- Recuperação enxuta: pesquisa antes de ler, intervalos de linhas, limites por mensagem (arquivos, caracteres, rodadas), cache invalidado quando o arquivo muda e aviso quando a consulta foi limitada.
- Interface discreta: etapa "Lendo arquivo…/Consultando outro Brain…" com cancelamento, fontes expansíveis (arquivo, projeto de origem, linhas, estado) e auditoria sem conteúdo nas configurações.

## 0.2.0-rc28

- **Acesso rápido ao Brain**: novo item **Brain** no menu principal (ao lado de Chat, Abas, Nova e Terminal), no computador e no celular. Abre o último Brain usado; na primeira vez mostra a lista de Brains (global e projetos). Não cria aba de execução e a seção BRAINS continua com todos os projetos.
- **Campo de mensagem fixo e arredondado**: o histórico rola e o campo fica sempre visível embaixo, com o botão **+** à esquerda (anexar arquivos, foto/câmera, anexos anteriores), texto que cresce sozinho e envio compacto à direita. Durante a resposta aparece o botão de cancelar e você pode seguir escrevendo o próximo texto.
- **Melhor no iPhone**: respeita a área segura e o teclado virtual, sem rolagem dupla nem horizontal, cabeçalho mais enxuto no celular e sem a instrução longa de teclado. Durante a resposta a tela só acompanha o final se você já estava lá; lendo mensagens antigas aparece o botão "ir ao final".
- Rascunhos, anexos pendentes (inclusive ZIP), colar e arrastar continuam como antes. Nenhuma mudança no motor, nas permissões ou na autenticação.

## 0.2.0-rc29

- **Execução integrada no Brain**: ao executar um prompt no Claude Code você **permanece no Brain**. A aba técnica nasce normalmente (nome = identificador) e o bloco do prompt mostra um painel compacto com estado real (aguardando, executando, aguardando ferramenta/autorização, interrompendo, processo concluído, falhou, cancelado, desconhecido), modelo, duração, última atividade e saída visível do agente (expansível). Sem porcentagem inventada. **Abrir aba técnica** e **Voltar ao Brain** nos dois sentidos; cancelar e autorizar continuam nos controles oficiais.
- **Retorno de relatórios**: corrigido o caso em que o botão de devolver o resultado não aparecia. O resultado final vem do executor (não do "último trecho"), fica gravado e acessível mesmo após reconexão ou reinício. Modos **Manual** (padrão) e **Automático com revisão** (o resultado aparece na conversa; **Confirmar e analisar** envia ao Brain uma única vez; editar/dispensar). Análise automática sem confirmação é opcional, desligada por padrão e consome uma interação extra do Brain.
- Falha, cancelamento ou interrupção mostram o estado fiel e deixam o resultado parcial disponível; nada vira "sucesso" nem gera prompt novo sozinho. Brain ocupado: relatório em fila durável, em ordem.
- Preferência em Configurações → Órbita Brain e escolha por execução no diálogo. Migração v8 do banco do Brain (com backup automático).

## 0.2.0-rc30

- **Reanálise de relatórios do Brain**: se a análise do relatório falhar (limite de uso, conexão, cancelamento ou reinício), o Órbita mostra o motivo real e oferece **"Tentar analisar novamente"**. O relatório original, a resposta parcial e o histórico de tentativas ficam preservados; o prompt técnico **não é executado de novo** e nada é duplicado, mesmo com duas janelas. Quando o resultado é incerto, nada é reenviado sem a sua confirmação.
- **Mais rápido sob carga**: listas de prompts e execuções ficaram bem mais leves, e as escritas no banco do Brain entram numa fila justa (fim das esperas de vários segundos com muitos prompts).
- Cancelar o envio de um ZIP em rede lenta agora remove o anexo de verdade (antes ele podia ficar pendente).
- Migrações v9 e v10 do banco do Brain, com backup automático.

## 0.2.0-rc31

- **Ditado por voz**: microfone no Brain e nas abas normais do Claude Code. Você fala, o Órbita transcreve **localmente** (Whisper, sem API paga e sem enviar áudio para fora) e o texto entra como **rascunho editável**; nada é enviado sozinho. Também aceita enviar um arquivo de áudio.
- O instalador **não inclui** o Whisper nem o modelo. No app instalado, o ditado só transcreve se você apontar o Python que já tem o `openai-whisper` e o modelo `base` (configuração do ditado); sem isso aparece uma mensagem dizendo o que falta.
- **Mais fluido com muitos prompts**: avisos externos lentos não travam mais o Órbita, a numeração de prompts não colide entre janelas, a lista de prompts é paginada (50 por vez, com busca e filtro em todo o projeto) e a consulta de modelos não bloqueia o servidor.
- Sem migração de banco (continua v10).

## 0.2.0-rc32

- **Cancelamento mais confiável**: o botão de cancelar da execução do Brain amarra o pedido à execução certa; um clique atrasado não cancela uma execução mais nova. Se a rede falha no meio do pedido, o Órbita confere o estado real antes de mostrar erro.
- **Uma só instância por perfil (Windows)**: abrir o Órbita duas vezes ao mesmo tempo não sobe dois servidores; a janela existente vem para a frente.
- **Brain preserva o que já disse**: em respostas com várias consultas aos arquivos, o texto emitido antes e entre as consultas não se perde (nem na falha ou no cancelamento) e o bloco interno de consulta nunca aparece.
- **Modal "Executar prompt" no celular**: altura pela viewport dinâmica, áreas seguras, cabeçalho e botões sempre alcançáveis.
- **Ditado pela Groq (opcional)**: com `GROQ_API_KEY` no `.env` e o seu consentimento na 1ª vez, o ditado usa o whisper-large-v3 da Groq (o áudio sai do PC para api.groq.com). Sem chave, ou escolhendo o motor local, nada sai do PC. Não há troca automática de motor após falha.
- **Resposta falada (opcional)**: botão "Ouvir/Parar" nas respostas (Esc para). O texto (sem código, comandos, links e segredos) só é enviado ao serviço de voz do Microsoft Edge (cliente não oficial `edge-tts`, sem garantia de disponibilidade nem de gratuidade) depois do seu consentimento. Leitura automática desligada por padrão.
- Sem migração de banco (continua v10). Novo arquivo `THIRD_PARTY_NOTICES.txt` (edge-tts é LGPL-3.0).

## 0.2.0-rc33

- **Resposta falada corrigida**: o serviço de voz sintetiza quase em tempo real, então respostas longas estouravam o prazo e o botão ficava em "Parar (preparando…)" sem tocar. Agora o texto é lido em trechos curtos: o primeiro toca em poucos segundos e o próximo é preparado enquanto o atual toca.
- Se o serviço demorar demais, falhar ou o navegador bloquear o áudio, aparece uma mensagem clara e o botão volta ao normal (antes o prazo estourado passava em silêncio). Esc continua cancelando.

## 0.2.0-rc34

- **Continuidade em abas existentes**: o Brain pode propor uma instrução para uma aba que já executou um prompt. Você revisa, edita e envia com um clique; a mensagem vai à MESMA sessão (sem reexecutar o prompt original). Aba ocupada entra na fila; aba fechada é reaberta na mesma sessão; clique duplo envia uma vez só. A resposta volta ao Brain pelo mesmo caminho dos relatórios.
- **Central de prompts**: a aba Prompts mostra o estado real de cada prompt (rascunho, enviado, executando, aguardando você, relatório recebido, processo concluído, analisando, analisado, falhou, cancelado, encerrado), com contadores, filtros e os que precisam de atenção primeiro. "Processo concluído" não significa tarefa resolvida.
- **Encerrar / Reabrir prompt**: no cartão da conversa, na aba Prompts e em cada linha. Encerrar fecha só a aba técnica e preserva sessão, histórico e relatórios; com execução ativa ou fila pendente pede confirmação. Reabrir retoma a sessão e nunca reexecuta.
- **Banco**: migrations v11 e v12 (colunas novas em `prompt_runs`; dados existentes preservados), com cópia de segurança automática antes de migrar (`backups/pre-migracao`).


## 0.2.0-rc35

- **Áudio e transcrição (Groq)**: Configurações ganha a seção "Áudio e transcrição" (motor Groq ou Whisper local, chave guardada só no `.env` privado, teste de conexão e de transcrição, só o administrador altera a chave). A transcrição mostra o motor real e os parâmetros enviados, aceita arquivos de áudio e pode ser cancelada sem travar.
- **Central de mensagens do Brain**: aba Mensagens (privada, não vai para o Git) com rascunho, envio marcado por você, respostas e status.
- **Central de Evidências**: aba Evidências com autorização de prints por escopo (desligada por padrão, revogável); o Brain só consulta o que você liberar.
- **Orquestração dos agentes**: painel na aba Prompts (automático opt-in, revogável, com proteção contra loops e dependências). **O modo automático só age com esse painel aberto no app**; não há automação em segundo plano.
- **Regras operacionais do Brain**: modos de trabalho, aviso de truncamento por nível e instruções revisadas.
- **Registro de prompts corrigido**: o texto integral do prompt é gravado na base assim que o rascunho é gerado (e atualizado a cada revisão ou mudança de estado), sem duplicar e sem gravar segredos.
- Sem migração de banco (continua na versão 12).

## 0.2.0-rc36

- **Envio e fila sem espera silenciosa**: mensagem que falhava ao preparar o envio ficava para sempre em "Recebido"/"Na fila", sem erro; agora vira falha explícita, com motivo, e a aba é liberada. Etapas de preparo que travam (retomar sessão, checar o Claude Code) têm limite e erro claro em vez de prender as mensagens seguintes.
- **"Na fila" mostra o motivo** (aba executando a anterior, preparando o envio anterior) e há quanto tempo, com **Cancelar envio**: o texto volta ao campo, nada se perde. Execução já iniciada continua usando "Parar".
- **Fila do servidor**: o item que falha antes de iniciar volta ao topo e a fila fica retida para você decidir (antes podia sumir); clique repetido não duplica.
- **Recuperar sessão** passa a mostrar o estado do envio (etapa, trava, mensagens pendentes) mesmo se a verificação completa não responder, e permite cancelar a mensagem pendente.
- Sem migração de banco (continua na versão 12).

## 0.2.0-rc37

- **Envio preso com várias janelas abertas**: com 6 ou mais janelas ou abas do Órbita no mesmo navegador, o envio ficava em "Enviando…", o diagnóstico não respondia e abrir aba falhava, mesmo com o Órbita funcionando. O navegador limita as conexões por endereço, e cada janela segurava uma para sempre. Agora as janelas se coordenam: as que estão em segundo plano pausam e religam sozinhas quando você volta a elas, com o texto digitado preservado.
- O Órbita não para mais por instantes ao gravar o histórico no fim de respostas automáticas (e do Codex).
- "Sem resposta" agora diz o que se sabe: aplicativo fora do ar, sem resposta a tempo, ou navegador sem conexão livre. "Recuperar sessão" ganhou "Consultar de novo".
- Tentar abrir de novo uma aba que ficou sem resposta não cria uma aba duplicada.
- Depois de atualizar, recarregue as janelas do Órbita que já estavam abertas no navegador.

## 0.2.0-rc38

- **Microfone no celular por HTTPS privado**: o navegador só libera o microfone em conexão segura. Quando o ditado é bloqueado por estar em HTTP, o aviso agora mostra o botão **Abrir em HTTPS (microfone)**, que abre em nova aba o endereço HTTPS privado deste computador (Tailscale Serve), sem trocar a página nem perder o rascunho. Funciona no Brain e nas abas normais; o upload de arquivo de áudio continua como alternativa.
- O Órbita **não** liga o HTTPS sozinho: ele só lê a configuração do Tailscale. Os comandos exatos (com backup e reversão, sem mexer em rotas existentes e sem Funnel) estão em `docs/brain/P10_1_13_5_HTTPS_MICROFONE.md`.
- Mensagens distintas para permissão de microfone negada, conexão insegura e falha de captura.
- **Segurança**: pedidos que chegam por proxy ou Tailscale Serve (mesmo vindos pelo endereço local) deixam de ser tratados como "deste computador", protegendo ações exclusivas do desktop.
- Depois de atualizar, recarregue as janelas do Órbita já abertas no navegador.

## 0.2.0-rc39

- Mensagens do Brain: acompanhe o que você enviou. Estados enviada, aguardando resposta, respondida, encerrada e cancelada, com data e hora de cada passo.
- Registre a resposta recebida (várias idas e voltas) e use “Analisar com o Brain” para levá-la à conversa; nada vai ao Brain sem você enviar.
- Salve qualquer resposta (ou só o trecho selecionado) como mensagem; informe o papel do destinatário (cliente, sócio, colaborador, outro).
- Central de Mensagens com filtros por estado e papel, destaque de “aguardando há N dias”, histórico de versões do texto e exclusão com confirmação.
- O Brain recebe um resumo curto do que aguarda resposta (sem o texto das mensagens) e pode lembrar você.
- As mensagens agora entram no backup criptografado do Brain. O Órbita continua sem enviar nada a terceiros.
- **Tela inicial do Órbita:** ao abrir, você escolhe entre **Abas** (sessões do Claude Code) e **Brain** (gestão de projetos), com a contagem de abas abertas, em execução e aguardando autorização, execuções do Brain e relatórios aguardando análise, além dos itens recentes.
- **Troca rápida de modo:** alternador Início | Abas | Brain na barra lateral (e numa faixa no topo no celular). Trocar de modo não interrompe nada: rascunhos, rolagem e a aba ou o projeto selecionado continuam como estavam.
- **Configurações › Geral › Ao abrir o Órbita:** mostrar tela inicial (padrão), abrir Abas, abrir Brain ou retomar onde parou. Links diretos (aba, arquivo, pareamento, atualizações) continuam abrindo direto no destino.
- Atenção: backups do Brain criados nesta versão (com as mensagens) não abrem em versões anteriores do Órbita.

## 0.2.0-rc40

- **Modelos sempre atualizados:** o seletor de modelos consulta o próprio Claude Code instalado e mostra os modelos que ele oferece (inclusive os novos, como Opus 5.6 e Sonnet 5.6), sem precisar de uma nova versão do Órbita. Novo botão "Atualizar modelos", horário da última consulta e selo "novo". O seu modelo padrão e o das abas antigas não mudam sozinhos.
- Novo campo "ID de modelo personalizado" (nas abas e em Configurações → Modelos), com validação. Aviso quando a versão do Claude Code instalada é menor que a exigida pelo modelo, com atalho para Diagnóstico → Motor Claude.
- **Estado real das execuções de prompt:** o cartão, o painel de execução, o inventário e o contexto do Brain mostram o mesmo estado: Executando, Aguardando resposta, Parado, **Interrompido · recuperável**, Concluído com relatório, Excluído ou Desconhecido. "Concluído" só aparece com conclusão confirmada **e** relatório; o texto "aba missing" não aparece mais.
- Depois de uma queda (ex.: o computador desligou), o Órbita refaz o vínculo com a sessão do Claude ao abrir. Novos botões: **Retomar sessão** (mesma sessão, sem reenviar o prompt) e **Recuperar relatório** (da transcrição local do Claude Code, marcado como "pode estar incompleto"). Se você retomar a sessão por conta própria, ela volta para a mesma execução, sem criar outra.
- **Excluir prompt** com sessão vinculada pergunta se mantém a sessão (padrão) ou a encerra também; as transcrições do Claude Code nunca são apagadas.
- **Sugestão de encerramento de sessões concluídas:** quando a execução de um prompt termina com sucesso, o relatório foi capturado e não há tarefa em segundo plano, autorização ou pergunta pendente, nem alterações não commitadas, o Órbita mostra «Função concluída — fechar sessão?» com **Fechar** e **Manter aberta**, e «N sessões concluídas podem ser fechadas» para fechar várias com confirmação. O Órbita nunca fecha sozinho. A sessão fechada volta com **Reabrir**. Preferência em Configurações → Órbita Brain → **Sessões concluídas**: Sugerir fechamento (padrão) ou Manual.
- **Erro interno no Brain com explicação e diagnóstico:** em vez de só "Erro interno (ValueError)", o Brain mostra uma mensagem clara com um código curto (BRN-…), garante que nada foi perdido e oferece **Copiar diagnóstico** (sem conversa, caminhos pessoais nem segredos). A análise de um relatório deixa de falhar por problemas em contexto opcional; **Tentar analisar novamente** não duplica nada.
- **Reiniciar sessão do Brain** (aba Sessão): encerra só a sessão Claude daquela conversa e abre outra, reconstruindo o contexto pelo que o Órbita guarda. Nada é apagado. Se a sessão falhar 2 vezes seguidas, o Órbita sugere o reinício; nunca reinicia sozinho. Isso não altera as execuções de prompts.
- **Porta local protegida (Windows):** o Órbita reserva 127.0.0.1 e 0.0.0.0 na sua porta, para que outro programa não sequestre a página aberta na janela do Órbita. Se outro programa já usa o endereço local, a janela usa outra porta local; o acesso pelo celular segue na porta de sempre.
- Atenção: **o banco do Brain é atualizado (versão 14); versões anteriores não abrem o banco novo.** O Órbita faz uma cópia automática antes da atualização (em `orbita_brain/backups/pre-migracao/`).

## 0.2.0-rc41

- **Enviar ao Brain direto da aba:** novo botão «Enviar ao Brain» no cabeçalho/menu ⋯ da aba, em cada resposta do Claude e no texto selecionado (também no celular). Mostra uma prévia editável com origem e destino, e já troca por [REDIGIDO] tokens, chaves, senhas e cabeçalhos. Por padrão envia a última resposta final; também dá para enviar uma mensagem específica ou só um trecho.
- Se a aba pertence a um prompt, o relatório fica **vinculado à execução** certa; a execução só vira «Concluído com relatório» quando o texto enviado é a resposta final. Um trecho é marcado como parcial e não conclui nada. Se a aba não tem vínculo, o texto chega ao Brain da pasta (você pode trocar) como «Resultado recebido», com a origem; o Brain só analisa quando você confirma («Enviar e analisar» ou «Analisar com o Brain»).
- Enviar nunca executa nada: não repete o prompt, não dispara o próximo e não aprova a entrega. Enviar duas vezes o mesmo conteúdo não duplica e pede confirmação. Para execuções «Interrompido · recuperável», «Recuperar relatório» agora explica o que faz.
- **Brain: campo de mensagem fixo e conversa abre na última mensagem** (P10.1.37): corrigido conflito de estilo que fazia a tela do Brain crescer com o histórico.
- **Barra lateral própria em cada modo:** o Início, as Abas e o Brain agora têm cada um a sua barra. As Abas mostram só abas; o Brain mostra só os Brains (com indicadores de execuções ativas e relatórios aguardando); o Início mostra atalhos, pendências e recentes. Configurações, Menu, tema e o alternador Início | Abas | Brain ficam sempre à mão. Nada foi removido: tudo da barra antiga continua acessível.
- **Pendências no Início:** execuções aguardando você, relatórios aguardando análise, execuções interrompidas, mensagens aguardando resposta e **«N sessões concluídas podem ser fechadas»** (com escolha e confirmação; nada é apagado e as sessões podem ser reabertas). Sem pendências, aparece «Nada pendente».
- Atenção: **o banco do Brain é atualizado (versão 15); versões anteriores não abrem o banco novo.** O Órbita faz uma cópia automática antes da atualização (em `orbita_brain/backups/pre-migracao/`).

## 0.2.0-rc42

- **Brain: ordenar a lista de Brains** (P10.1.38): «Ativos primeiro» (padrão), «Recentes» ou «A–Z», lembrado por aparelho; o Brain em uso fica visível ao abrir. O rodapé da barra agora diz «Configurações».

## 0.2.0-rc43

- **Brain: abas abertas na barra** (P10.1.40): ver o estado, abrir, fechar uma a uma ou as concluídas sem sair do Brain; pede confirmação se a aba estiver trabalhando ou houver alterações não commitadas.
- **Brain: faixa «Pendentes» no topo da conversa** (P10.1.41): prompts ainda não executados, com ir ao prompt, executar (com confirmação), arquivar/restaurar e excluir (exclusão segura, sem desfazer). O banco do Brain passa à versão 16 (cópia automática antes; versões anteriores não abrem o banco novo).
- **Modo Arquivos** (P10.1.42): quarto modo ao lado de Início, Abas e Brain, para ver os arquivos das suas pastas no computador e no celular, **somente leitura**. Abre em «Recentes» com as imagens mais novas primeiro; tem miniaturas, visualizador em tela cheia com zoom e deslizar, busca por nome, navegação por pastas, «Baixar/Compartilhar» e «Copiar caminho». «Adicionar pasta…» vale só para este modo; remover uma pasta só a tira da lista.
- Arquivos sensíveis (`.env*`, chaves, certificados, bancos, pastas de credenciais e os dados do próprio Órbita) não aparecem nem pelo nome no modo Arquivos. Só o administrador acessa.

## 0.2.0-rc44

- **Segurança** (P10.1.43): o mesmo filtro de arquivos sensíveis e de caminho do modo Arquivos agora vale nas demais telas e rotas de arquivos.
- **Brain: respostas com cara nova** (P10.1.44): avatar do Órbita, nome “Órbita Brain”, data amigável (Hoje, Ontem ou dd/mm/aaaa) e ações com ícones em uma linha; no celular, só os ícones.
- **Brain: continuações não enviadas na faixa «Pendentes»** (P10.1.46): ir ao cartão, enviar (com confirmação) e dispensar/restaurar (neste aparelho); com a sessão encerrada, é preciso retomá-la antes de enviar.

## 0.2.0-rc45

- **Conclusão real das execuções** (P10.1.45): só conclui sem trabalho em segundo plano pendente; o relatório é sempre a última resposta final (versão anterior preservada); fechar/suspender são protegidos; envio com prazo vira «Falhou antes de começar», com «Tentar de novo».
- **Brain: indicador verde ao vivo na lista** (P10.1.47): o verde passa a contar só execuções ativas agora (inclusive de Brains que não tinham execução antes); as interrompidas · recuperáveis aparecem em cinza.
- Atenção: **o banco do Brain é atualizado (versão 17); versões anteriores não abrem o banco novo.** O Órbita faz uma cópia automática antes da atualização (em `orbita_brain/backups/pre-migracao/`).

## 0.2.0-rc46

- **Aguardando em segundo plano** (P10.1.48): novo “Não esperar esta tarefa” conclui a execução sem encerrar o processo, e “Atualizar agora” passa a avisar quando há execuções nesse estado.
- **HTTPS no celular** (P10.1.49): com o Tailscale Serve configurado, o QR e os links de «Abrir no celular» usam o endereço https (microfone liberado); Configurações › Tailscale mostra o estado do HTTPS e o passo a passo.

## 0.2.0-rc47

- **Início:** abas com emoji no nome aparecem com o ícone na tela inicial e na barra lateral do Início (P10.1.51).
- **Continuações** (P10.1.52): com a sessão encerrada, «Reabrir aba e enviar» faz tudo num toque; «Dispensar» e «Restaurar» agora valem em todos os aparelhos.
- **Indicadores do Brain** (P10.1.53): o cabeçalho e a lista mostram só as abas abertas (ícone verde se alguma executa) e os prompts não executados; saem as contagens de execuções.

## Não publicado

- **Mensagens no Brain** (P10.1.55): o Brain recebe a cada turno o estado real das mensagens e o que você mudou; revisões atualizam a sugestão não enviada, nada gerado se perde em silêncio e sugestões antigas podem ser descartadas.
