# P10.1.9 — resultados (dados 100 % sintéticos; nenhuma interação real com o Claude)

| Verificação | Resultado |
|---|---|
| Suíte completa (`python -m pytest -q`, Python 3.12, Windows) | **1758 passed, 3 skipped, 0 failed** (baseline rc24: 1714/3/0; +44 testes novos: `test_p10_1_9_zip.py` = 43, + caso `.rar` no parametrizado do P10.1.6) |
| Ajustes em testes antigos (intencionais) | `.zip` deixou de ser "blocked_type" (agora `zip_invalid` para PK sem estrutura; `.rar` cobre o bloqueio); migração do P10.1.8 espera versão 6 e backup `v5` |
| Lint do frontend (`npm run lint`) | sem avisos |
| Build do frontend (`npm run build`) | ok |
| E2E Playwright (`scripts/p1019_run.ps1`, backend real + CLI falso) | **todas as verificações OK**, sem erros JS (desktop 1280 px e celular 390 px); prints em `../p10-1-9-prints/` |
| Desempenho (`bench.txt`) | 500 arquivos / 1000 arquivos / 20 MB sem bloquear o event loop (atraso máximo 30 ms; 215 ms num pico de GIL ao tokenizar arquivos de 1 MB); ~7–17 s para 500–1000 arquivos no Windows (E/S de arquivos pequenos) |

## Achados durante a validação (corrigidos)
1. **E2E:** erro de React (`e.currentTarget` nulo dentro do `setState`) derrubava o visualizador ao expandir o pacote → leitura do valor antes do `setState`.
2. **E2E:** cancelar o envio depois de o upload terminar (durante a extração) deixava o ZIP pendente no servidor → o servidor detecta a desconexão (`request.is_disconnected`), interrompe a extração e remove o que já gravou (2 testes novos).
3. **Desempenho:** gravar 1 000 filhos fazia consultas por arquivo (`find_blob`, soma de cota, `realpath`) → consultas em lote e caminho resolvido uma vez por arquivo (39 s → 17 s).
