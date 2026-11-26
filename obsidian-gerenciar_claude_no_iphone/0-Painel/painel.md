# 📊 Painel — Claude Web (gerenciar_claude_no_iphone)

Vault de documentação do projeto. Todos os tópicos abaixo são links.

## Tópicos
- [[Nome-na-criacao]] — pedir o nome da aba (opcional) ao criar
- [[Referencia-de-projeto]] — manter o projeto sempre visível após renomear
- [[Melhorias]] — 12 melhorias implementadas (templates, emojis, lembrar, toggle…)
- [[10-Sidebar-Rail-Colapsado]] — rail de ícones na sidebar fechada (estilo VS Code)

### Bug do modelo no header (modelo REAL por aba)
- [[causa-raiz]] — por que o header mostrava "Sonnet 4.5"
- [[fonte-de-verdade]] — modelo selecionado × modelo real (init/result do SDK)
- [[fix-backend]] — mudanças em `claude_web.py`
- [[fix-frontend]] — mudanças no React (`AppContext` / `ChatScreen`)
- [[testes-e-verificacao]] — testes sem créditos + roteiro manual
- [[melhorias-modelo]] — 9 melhorias (custo estimado, normalização, cache, telemetria…)

### Bug visual da scrollbar
- [[scrollbar-sidebar]] — faixa clara na borda da sidebar (scrollbar nativa do Windows)

### Anexos
- [[anexos-arquivos-reais]] — anexos viram arquivos reais em .orbita/attachments
- [[melhorias-anexos]] — 13 melhorias (hash dedup, clamscan, resumo, PDF preview…)

### Persistência
- [[bugs-persistencia]] — histórico durável (não some) + fila sincronizada entre dispositivos
- [[melhorias-persistencia]] — 14 melhorias (append em lote, vacuum, fila atômica/versão…)

## Visão geral
App web para gerenciar o Claude pelo iPhone. Abas (abas/tabs) são sessões por
projeto, identificadas pela chave `caminho::sessionId`.

- Backend: `claude_web.py`
- Frontend abas: `frontend/src/components/TabBar.jsx`
- Frontend picker: `frontend/src/components/screens/PickerScreen.jsx`
- Labels persistidos: `claude_web_labels.json`
