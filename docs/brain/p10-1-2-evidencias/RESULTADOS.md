# P10.1.2 — Resultados (2026-12-17)

| Verificação | Resultado |
|---|---|
| Suíte Python completa | 1600 passaram, 3 skip (node ausente no teste appwindow / sem `dist/Orbita` / 0600 só POSIX etc.), 0 falhas; coletados 1603 = 1595 (P10.1.1) + 8 novos |
| Frontend (`npm run build` = eslint + vite) | OK; `frontend/node_modules/.bin` com 57 entradas (íntegro); não há testes Node no repositório |
| P1.4 janelas reais (`scripts/p14_e2e.py`) | 49/49 |
| E2E Brain P10.1 / P10.1.1 (Playwright, CLI falso) | "FALHAS: nenhuma" nos dois |
| Soak 61 min, 8 agentes (`soak61_summary.json`) | 46 027 req, 7 588 envios, 337 checkpoints, 740 perdas de sessão simuladas; stuck 0; running/streaming restantes 0; duplicadas 0; RSS 228→213 MB (máx 239), threads 21→20, handles 442→442, event-loop sem stalls; `p95` do ping 17 ms. 2 respostas 5xx em checkpoint, ambas artefato do CLI falso (comando `[[CRASH]]`/`[[LIMIT]]` de mensagens antigas reinjetado pelo histórico) |
| Soak de confirmação 10 min após corrigir o fake (`soak10_pos_correcao_summary.json`) | 7 801 req, `bad` 0, `unexpected_5xx` 0, invariantes limpos |
| Dry-run empacotamento (`release.yml`, run 50073856969, commit d25927f) | windows ✔ mac arm64 ✔ mac x86_64 ✔, `release` skipped (nenhum Release/tag criado) | 
| Dry-run final no commit candidato 64d612e (run 50094046041) | windows ✔ mac arm64 ✔ mac x86_64 ✔, `release` skipped |
