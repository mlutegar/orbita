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
