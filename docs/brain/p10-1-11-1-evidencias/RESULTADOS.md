# P10.1.11.1 — Resultados observados (dados sintéticos, motor MOCK, sem Claude real)

Ambiente: Windows 11, Chromium (Playwright) emulado; servidor `scripts/p10111_server.py` (MOCK_HOLD=6) com `claude_web.py` real e DATA_DIR descartável.

## Baseline (rc27, `f3dc239`)
- Composer dentro da área rolável do conversa (acompanhava a rolagem); botões Anexar/Foto/Anteriores/Enviar em linha; sem item "Brain" no menu principal.
- E2E antigo `p1011_e2e` "diretrizes: salvas": **falha também na rc27** (verificado com `git stash` + build do baseline). Não relacionado.

## Suíte completa (candidata, antes do ajuste final de CSS do cabeçalho mobile)
`1831 passed, 3 skipped` em 761 s (`suite_completa.txt`). Após o ajuste só de CSS: re-executados os 252 testes de versão/changelog/atualizador/migração — passaram.

## Lint e build
`npm run lint`: sem problemas. `npm run build`: OK (avisos `css-syntax-error` do bundler já existiam).

## E2E novo `scripts/p101111_e2e.py` — 82 verificações OK, 0 falhas (`e2e_p101111.txt`)
- Sidebar: Brain junto a Chat/Abas/Nova/Terminal; seleção na primeira vez; reabre o último; lembrado após recarregar; BRAINS com todos os projetos; item ativo destacado; sem aba criada.
- Histórico longo (14 pedidos de 16 linhas): só `.ob-scroll` rola; página/conteúdo sem rolagem dupla; composer não se move ao rolar; abre no final; "ir ao final" aparece/some.
- Campo de texto: 38 → 150 → 220 px (limite) com rolagem interna.
- Menu +: anexar, anexos anteriores (câmera só em UA móvel), Esc devolve o foco; sem microfone; anexo adicionado/preservado após recarregar/removido.
- Rascunho preservado na troca de projeto e após recarregar.
- Em resposta: cancelar visível, enviar oculto+desabilitado, rascunho editável, leitura de mensagens antigas não força rolagem, 2ª janela vê o cancelar, cancelar preserva rascunho, sem duplicidade (14 → 15 mensagens do usuário).
- Tema claro e escuro; 320, 390, 430 (celular), 768 (tablet), 1280 (desktop): composer visível, sem rolagem horizontal/dupla, alvos ≥ 40 px, sem instrução de teclado no celular, teclado virtual simulado (viewport 50 %), prompt expandido, paisagem, menu + dentro da tela, sem erros de JavaScript.

## Regressão (E2E existentes, mesmo ambiente)
`p10110_e2e`, `p10111_e2e`, `p1016_e2e` (anexos, adaptado ao menu +), `p1019_e2e` (ZIP), `p101_e2e`: **nenhuma falha**. `p1011_e2e`: 1 falha pré-existente (acima).

## Desempenho / listeners
Alteração só de frontend. Efeitos novos: um `ResizeObserver` por conversa (desconectado no cleanup), `pointerdown`/`keydown` do menu + apenas enquanto aberto. Sem timers novos. Nenhuma mudança no backend, SSE, polling ou soak de 60 min (não repetido; o P10.1.11 tem o soak do backend).

## Não homologado
Safari/iOS físico, teclado virtual real, Tailscale, Android real. A emulação (viewport reduzida, `is_mobile`, toque) **não equivale** a homologação.

Capturas em `docs/brain/p10-1-11-1-prints/` (técnicas, dados sintéticos).
