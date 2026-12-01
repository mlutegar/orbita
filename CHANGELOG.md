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
