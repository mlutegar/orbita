# P10.1.42 — Modo Arquivos (somente leitura, imagens recentes)

Branch `feat/p10.1.42-modo-arquivos`, a partir de `v0.2.0-rc42` (61e41ef). Sem merge, tag ou release.

## 1. Como era (investigação)

- **Abas «Arquivos · projeto» (P45):** tela `files`, árvore + visualizador por projeto. Rotas `/api/pf/*`; a raiz é a pasta de uma
  aba aberta ou algo dentro de `PROJECT_FOLDERS`/`SCAN_ROOTS`. O visualizador consulta o arquivo a cada 3 s.
- **Preview do chat:** `FilePreviewModal` + `/api/file_content` e `/api/download_path`.
- **Raízes:** `SCAN_ROOTS` cai na pasta pessoal quando nada está configurado; `USER_SCAN_ROOTS`/`USER_PROJECT_FOLDERS` são só o
  que o usuário configurou.
- **Segredos:** as rotas acima **não filtram** nomes sensíveis (`.env` dentro de um projeto é listado e servido). Só o acesso a
  arquivos do Brain (`cw/obrain/access.py`) tinha filtro.

Por isso o modo Arquivos tem **rotas próprias** e reaproveita apenas funções puras.

## 2. Reaproveitado

| De | O quê |
|---|---|
| `cw/obrain/access.py` | `resolve_in_root` (`..`, UNC, dispositivos, ADS, links/junções) e `is_sensitive_rel` |
| `cw/projectfiles.py` | tipos, MIME, leitura de texto em partes, cabeçalhos com `CSP sandbox` |
| `claude_web.py` | `_is_admin_req`, `_same_origin`, `_protected_paths`, extração de texto de Office |
| frontend | `MarkdownView`, `CodeView`, `CsvTable`, `PdfViewer` (com URL injetável), `FolderBrowserModal`, `ModeSwitch`, `copyToClipboard` |

O `FileViewer` do P45 não foi reaproveitado inteiro: ele é preso a `/api/pf` e faz polling, o que este modo não pode.

## 3. Raízes

- Projetos: abas abertas + pastas de projetos + pastas de busca **configuradas** (sem o fallback da pasta pessoal).
- «Adicionar pasta…»: gravada em `<dados do Órbita>/arquivos_roots.json`; vale só neste modo.
- «Remover»: só entra na lista de removidas; nada é apagado.
- Recusadas como raiz: raiz de disco, pasta pessoal ou acima dela, pastas do sistema, pastas de credenciais, UNC/dispositivos,
  links/junções e qualquer pasta que contenha ou esteja dentro dos dados internos do Órbita.

## 4. Segurança (no servidor)

Rotas em `/api/arquivos/`: GET `roots`, `list`, `search`, `recent`, `info`, `text`, `raw`, `thumb`; POST `roots` e
`roots/remove` (as únicas mutações, na lista de raízes).

- Login obrigatório e **administrador** em todas; mutações exigem mesma origem.
- O cliente manda `id` da raiz + caminho **relativo**; o realpath é conferido (inclusive nomes curtos 8.3).
- Invisíveis (nem o nome): `.env*`, chaves, certificados, bancos, arquivos de credenciais/tokens, `.ssh`, `.aws`, `.gnupg`,
  `.git`, `.config`, `.claude`, `.codex`, `.gemini`, `secrets`, `credentials` e os dados do Órbita. Pedido direto responde 404.
- Links simbólicos e junções nunca são seguidos (nem os que apontam para dentro).
- SVG não é rasterizado: vai com `CSP sandbox; default-src 'none'`. Texto/HTML pelo `raw` sai sempre como anexo.
- Logs registram só o id da raiz adicionada/removida.

## 5. Limites

| Item | Limite |
|---|---|
| Busca/Recentes | 120 mil entradas, 5 s, profundidade 12; busca: 200 resultados; a tela mostra «Busca parcial» |
| Listagem | 3000 itens por pasta |
| Miniatura | origem até 25 MB e 40 Mpx; 360 px WebP; SVG até 1 MB; cache `thumbs_arquivos/` (poda acima de 3000) |
| Concorrência | pool próprio de 3 threads |

Busca e Recentes ignoram `node_modules`, `venv`, caches e controle de versão.

## 6. Testes

Windows 11, Python 3.12, Chromium (Playwright). Nenhum iPhone real.

- `test_p10_1_42_arquivos.py`: 83 passaram (traversal, junção para fora, 8.3, segredos em listagem/busca/Recentes/download,
  SVG com script, sem login, não admin, origem, limites, miniaturas, logs).
- **55 mil arquivos sintéticos vazios, cache quente:** Recentes 0,55 s; busca sem resultado 0,47 s; busca comum 0,03 s;
  atraso máximo do event loop 15 ms.
- `frontend/e2e/p10-1-42/check.py` (servidor real, 1280 e 390×844, claro e escuro; 320 px): 0 falhas.
- Node: 86/86. Lint e build OK.
- Suíte Python (`test_*.py`): 2327 passaram, 5 pulados, 1 falha que era defeito do próprio teste novo
  (`monkeypatch.undo()` desfazia o token); corrigido e o arquivo novo rodou de novo com 83/83.
- Regressão: `p10-1-36` 171 OK (a asserção de «3 modos» passou a 4), `p10-1-38` 22 OK.
- `p45`: **já falha na master limpa** (espera o chat logo na abertura, mas o app abre no Início). Com uma cópia temporária que
  abre em Abas: 202/202 na master e na branch. O script também deixa o vite rodando no Windows (já era assim).

## 7. Limitações conhecidas

- O filtro é por **nome**: um segredo colado num arquivo de nome comum (ex.: `notas.txt`) é exibido. Hardlinks não são detectados.
- As rotas antigas (`/api/pf/*`, `/api/file_content`, `/api/download_path`) continuam sem esse filtro. Fora do escopo; vale uma
  tarefa própria.
- Projeto aberto na pasta pessoal inteira não aparece como raiz.
- Não testado: folha de compartilhamento do iOS (exige HTTPS e aparelho real), macOS e Linux.
- «Voltar» do navegador com o visualizador aberto volta à tela anterior; ao retornar, o arquivo continua aberto.

## 8. Conflitos com P10.1.40 e P10.1.41

Verificado com `git merge-tree` contra cada branch: o único conflito é em `CHANGELOG.md` (as duas entradas em «Próxima versão»).
`claude_web.py` e `frontend/src/utils/sidebarModes.js` (também alterados pela P10.1.40) mesclam sem conflito textual. A combinação
não foi executada: após integrar, rodar os testes e conferir o alternador com 4 modos.

## 9. Rollback

Antes da integração: não integrar a branch. Depois: `git revert` dos commits P10.1.42. Não há migração de banco. Ficam no
diretório de dados apenas `arquivos_roots.json` e `thumbs_arquivos/`, que versões anteriores ignoram e podem ser apagados.
