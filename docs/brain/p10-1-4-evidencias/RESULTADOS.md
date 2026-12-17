# P10.1.4 — Resultados (2026-12-17)

| Verificação | Resultado |
|---|---|
| Suíte Python completa (reexecutada) | **1627 passaram, 3 skips, 0 falhas** (baseline rc22: 1600/3/0; +27 testes novos em `test_p10_1_4_onboarding.py`) |
| Build do frontend (eslint + vite) | OK; `frontend/node_modules/.bin` íntegro |
| E2E novo `p1014_e2e.py` (backend real + CLI falso, 2 janelas, mobile) | "FALHAS: nenhuma" |
| E2E Brain P10.1 / P10.1.1 | sem falhas (o P10.1 foi ajustado só para abrir o painel "Git avançado", que agora fica recolhido) |
| P1.4 janelas reais (`p14_e2e.py`) | 49/49 |
| Soak 61 min, 8 agentes + agente de sincronização (Git real, remoto bare local) (`soak61_summary.json`) | 45 506 req, 6 836 envios, 271 checkpoints, **227 sincronizações**, `bad` 0, `unexpected_5xx` 0, stuck 0, running/streaming restantes 0, duplicadas 0; RSS 225→178 MB (máx 238), threads 26→25, handles 486→484; event loop sem stalls (p95 15 ms) |
| Latência da sincronização sob carga (8 agentes, ~50 % CPU, Windows) | p50 3,4 s, p95 10,4 s, máx 68,6 s (git em subprocesso fora do event loop; outras rotas não foram afetadas) |
| Dry-run oficial no commit candidato `6ec86eb` (run 50151709805, `release.yml` sem `release_tag`) | windows ✔ mac arm64 ✔ mac x86_64 ✔, job `release` skipped (nenhum Release/tag criado) |
