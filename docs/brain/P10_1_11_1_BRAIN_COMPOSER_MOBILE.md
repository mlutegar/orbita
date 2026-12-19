# Órbita — P10.1.11.1 · Acesso rápido ao Brain e composer fixo (rc28)

Somente interface. Motor Claude, permissões, autenticação por assinatura, gateways, SSE, anexos, memória, leitura de arquivos e execução integrada **não foram alterados**. Sem API paga ou fallback.

## O que mudou

### 1. Item "Brain" na barra lateral
- Novo item principal **Brain**, ao lado de Chat, Abas, Nova e Terminal (barra expandida e trilho recolhido; desktop e celular).
- Abre o **último Brain usado**. Sem histórico (ou se o último projeto não existe mais), a tela mostra a **seleção de Brains** (global + projetos) — `ObrainScreen › BrainPicker`.
- Estado em `obrainStore` (`obrain_ui_v1.chosen`): qualquer escolha de Brain (barra, seleção, botão "Brain" da aba) marca `chosen`. Preferências antigas com projeto salvo contam como escolha.
- A seção **BRAINS** continua com todos os projetos (inclusive sem abas), busca, recolhimento, destaque do ativo e indicador de resposta. Não há segunda barra e **nenhuma aba de execução** é criada (o item só faz `SET_SCREEN obrain`).
- No celular o menu fecha ao abrir o Brain/escolher a conversa.

### 2. Composer fixo e arredondado
- `.ob-dock` fica fora da área rolável: o layout é `ob-content-chat` (sem rolagem) → `ob-chat` (coluna flex) → `ob-scroll` (**só o histórico rola**) + `ob-dock` (composer). Sem posicionamento absoluto sobre as mensagens.
- Pílula arredondada: **+** à esquerda, texto no centro, ação à direita. Campo cresce até 30 % da viewport visível (máx. 220 px) e depois rola por dentro. Fonte 16 px (evita zoom do Safari).
- **+** abre menu (`role=menu`, Esc fecha e devolve o foco): Anexar arquivos, Foto/câmera (só em dispositivos móveis), Anexos anteriores e, havendo mais de um motor autorizado, o seletor de motor. Arrastar/soltar, colar, ZIP, chips com prévia/progresso/remoção e anexos pendentes no servidor **são os componentes existentes** (`useAttachmentDraft`, `DraftChips`, `PreviousPicker`).
- Envio compacto (ícone + `aria-label`). Durante a resposta o envio fica oculto/desabilitado e aparece **Cancelar** (`ob-cancel`); o campo e os anexos continuam editáveis (rascunho), respeitando uma execução ativa por Brain.
- Instrução de teclado só no desktop (Ctrl+Enter/Cmd+Enter mantidos). **Sem microfone** (P10.1.13).
- Rascunho (localStorage por conversa), anexos pendentes e cancelamento seguem o contrato existente; erros, progresso de upload e estados de execução continuam visíveis.

### 3. Mobile, teclado e rolagem
- Reaproveita `useViewportHeight` (`--app-height` via `visualViewport`, `body.kb-open`) e `viewport-fit=cover`; o dock respeita `env(safe-area-inset-bottom)` (sem o espaço do home indicator com teclado aberto).
- Teclado/viewport baixa (`max-height: 560px` ou `kb-open`): esconde barra de sessão, aviso de base, busca e rótulos para sobrar espaço à conversa e ao composer.
- Celular: barra de sessão oculta (continua na aba Sessão), avisos compactos, busca/exportar viram ícones.
- Rolagem: abre no final; durante a resposta **só acompanha se o usuário estava a menos de 80 px do final** (`stick`); lendo mensagens antigas não é forçada e aparece o botão **ir ao final** (`ob-tobottom`). `ResizeObserver` mantém o final visível em mudanças de teclado/orientação.
- Sem rolagem horizontal; tabelas/código continuam rolando dentro do próprio bloco; imagens limitadas a 100 %.

## Arquivos
`Sidebar.jsx` (item Brain), `obrainStore.js` (`chosen`), `ObrainScreen.jsx` (seleção + classe do conteúdo), `ObrainChat.jsx` (layout, rolagem, composer), `ObrainAttachments.jsx` (`AttachButtons` → menu +), `obrain.css`. E2E: `scripts/p101111_e2e.py`; `scripts/p1016_e2e.py` adaptado ao menu +. Backend: nenhuma alteração.

## Testes
Ver `docs/brain/p10-1-11-1-evidencias/RESULTADOS.md` (resultados efetivamente observados). Dados sintéticos, motor MOCK; nenhuma interação real com o Claude foi consumida.

## Limitações
- **Safari/iOS físico e Tailscale não foram homologados**: a validação foi em Chromium emulado (viewport, `is_mobile`, toque). A simulação do teclado virtual reduz a viewport; o comportamento real do `visualViewport` no iOS precisa de teste no aparelho.
- `Foto/câmera` depende de `capture`; o menu só a oferece em UAs móveis.
- Conversa/drafts continuam por conversa; não há sincronização de rascunho entre janelas além do contrato anterior (localStorage no mesmo navegador).
- O cabeçalho do Brain (título, abas, ações) permanece o do P10.1.10.

## Guia de uso
1. Clique em **Brain** na barra (ou no menu do celular). Escolha um Brain na primeira vez; depois o item reabre o último.
2. Digite no campo (cresce sozinho); **+** adiciona arquivos, fotos ou anexos antigos; ▶ envia (Ctrl+Enter no desktop).
3. Durante a resposta use **×** para cancelar; você pode seguir editando o próximo texto.
4. Se rolar para cima durante a resposta, use a seta ↓ para voltar ao final.

## Rollback
Reinstalar a rc27 (mesmo banco v7; sem migração nesta versão). Alterações são só de frontend, estado local em `obrain_ui_v1` (campo `chosen` ignorado pela rc27) — nenhum dado a reverter. Código: `git revert` do commit P10.1.11.1 (sem force push).
