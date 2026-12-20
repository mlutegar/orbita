# P10.1.12.2 + P10.1.13 — Relatório de orquestração

Data: 2026-12-20. Somente preparação: nenhum agente foi disparado, nada foi implementado. Sem merge, release, deploy, atualização do app nem chamada real de IA.
O integrador atualiza `docs/brain/ORBITA_PROMPT_CONTROL.md` (canônico), status, backlog e arquitetura. Este documento não toca nesses arquivos, nem em `VERSION` e `CHANGELOG`.

## 1. Estado confirmado do Git (clone principal)

| Item | Valor |
|---|---|
| Clone | `C:\Users\mlute\gerenciar_claude_no_iphone` (toplevel confirmado) |
| Remoto | `origin` = `https://github.com/mlutegar/orbita.git` |
| master = origin/master | `a4aa6b3d4556369af7ed20a3cfad934680b2f698` (0 ahead / 0 behind após `fetch --prune --tags`) |
| Tag `v0.2.0-rc30` | `b63207e` (confere) |
| P10.1.12.1 na base | sim: `a4aa6b3`, `b63207e`, `b763ddd`, `a990554`, `1b08711` |
| Stash preservado | `stash@{0}` "static/index.html modificado localmente (artefato de build) antes do ff para rc27" (intocado) |
| Não rastreado preservado | `updater.log.1` (intocado) |
| Worktrees antes | só o clone principal |
| Branches remotas já existentes | `p10.1.12-brain-execution-loop`, `p10.1.12.1-brain-recovery` |

## 2. Trilhas, branches, worktrees

SHA base de ambas: `a4aa6b3d4556369af7ed20a3cfad934680b2f698`.

| Trilha | Branch (remota criada por push normal) | Worktree | Dono de |
|---|---|---|---|
| A — P10.1.12.2 desempenho | `p10.1.12.2-brain-performance` | `C:\Users\mlute\orbita-wt-performance` | store/consultas SQLite, listas, paginação |
| B — P10.1.13 áudio | `p10.1.13-brain-audio` | `C:\Users\mlute\orbita-wt-audio` | captura, transcrição, composer |
| Controle (este doc) | `p10.1.12.2-13-orquestracao` | `C:\Users\mlute\orbita-wt-orquestracao` | documentação |

Ambientes por worktree (nada compartilhado com o clone principal, sem junção/symlink):
- `.venv-orbita` próprio (Python 3.12.0, `pip install -r requirements.lock`).
- `frontend\node_modules` próprio (`npm ci`, 404 pacotes).
- `static\` construído com `npm run build` em cada worktree (o servidor exige `static\assets`).
  Isso deixa `static/index.html` modificado: **é artefato de build, não comitar** (`git checkout -- static/index.html` antes de cada commit, ou `git add` por caminho explícito).

## 3. Bancadas isoladas

| | A (desempenho) | B (áudio) |
|---|---|---|
| Porta | **18731** | **18732** |
| DATA_DIR (`CLAUDE_WEB_DATA_DIR`) | `C:\Users\mlute\orbita-bench\performance\data` | `C:\Users\mlute\orbita-bench\audio\data` |
| Token (`CLAUDE_WEB_TOKEN`) | `bench-performance` | `bench-audio` |
| Cookie de sessão | `sid=bench-performance` | `sid=bench-audio` |
| URL | `http://127.0.0.1:18731/?t=bench-performance` | `http://127.0.0.1:18732/?t=bench-audio` |

Mecanismos reais descobertos (código-fonte, `claude_web.py`):
- `CLAUDE_WEB_DATA_DIR` define `DATA_DIR`: SQLite do Brain (`orbita_brain`, WAL), anexos, histórico, logs de dados, config.
- `CLAUDE_WEB_PORT` / `--port`; `CLAUDE_WEB_TOKEN` (também `?t=` e cookie `sid`); `--no-window` evita janela/bandeja.
- `ORBITA_BRAIN_CLAUDE_CMD` (JSON) troca o CLI do Brain pelo falso `scripts/fake_claude.py`: nenhuma IA real. `FAKE_CLAUDE_HOME` isola o home do falso.
- Telegram, gateway externo e updater: o DATA_DIR novo não tem token do Telegram, e `ORBITA_GATEWAY_URL`/`ORBITA_GATEWAY_TOKEN` ficam sem definir; o updater só roda congelado/instalado (a bancada é modo fonte). Nenhum dado nem credencial real foi copiado.
- Perfis de browser dos E2E: sempre sob a pasta `orbita-bench\<trilha>\` (nunca o perfil do usuário).
- **Porta 8765 é do app real (PID 23480): jamais usar.**

Comando para subir a bancada (em cada terminal, dentro do próprio worktree; usa o servidor de teste existente com CLI falso e abas simuladas):

```powershell
# A
Set-Location C:\Users\mlute\orbita-wt-performance
$env:CLAUDE_WEB_TOKEN='bench-performance'; $env:PYTHONIOENCODING='utf-8'
.\.venv-orbita\Scripts\python.exe scripts\p10112_server.py --port 18731 --data C:\Users\mlute\orbita-bench\performance\data
# B
Set-Location C:\Users\mlute\orbita-wt-audio
$env:CLAUDE_WEB_TOKEN='bench-audio'; $env:PYTHONIOENCODING='utf-8'
.\.venv-orbita\Scripts\python.exe scripts\p10112_server.py --port 18732 --data C:\Users\mlute\orbita-bench\audio\data
```

Encerrar: apenas o PID do próprio servidor (confira a linha de comando `p10112_server` antes de `Stop-Process`). Frontend: `cd frontend; npm run lint; npm run build`.

**Smoke feito** (A e B, um de cada vez, servidores já encerrados): build do frontend ok nos dois; servidor sobe em 18731 e 18732; `/?t=…` responde 200. Porta 8765 e demais processos não foram tocados.

## 4. Recursos da máquina

- RAM: 16 GB total, **~4 GB livres** no momento da checagem (apertado). 12 CPUs lógicas. Disco C: ~99 GB livres.
- Conclusão: implementação em **paralelo é permitida** (testes leves/unitários). Benchmarks, soaks, E2E com browser e builds pesados rodam **em ondas exclusivas** (seção 7), um por vez.
- Processos de terceiros em execução, **não tocados**: 2× `hermes_cli.main gateway run` (PIDs 4004 e 7008), `pytest` do venv `p2102a` (PIDs 32272, 1940) e o app real na 8765 (PID 23480). Podem competir por RAM/CPU; medir com isso em mente e registrar na evidência.

## 5. Propriedade e arquivos compartilhados

Estrutura: `cw/obrain/*.py` (store 76 KB, service 68 KB, routes 42 KB, att_service 49 KB, attachments 27 KB), `claude_web.py` (~15,6 mil linhas, monta o Brain a partir da linha ~14627), frontend em `frontend/src/components/obrain/*` e testes `test_p10_1_*.py` na raiz.

| Arquivo / área | Dono | Regra |
|---|---|---|
| `cw/obrain/store.py` (consultas, índices, `MIGRATIONS`, `SCHEMA_VERSION=10`) | **A** | B não altera. |
| `cw/obrain/service.py` — listas, paginação | **A** | B só adiciona funções novas ao final, sem mexer nas existentes. |
| `cw/obrain/routes.py` — endpoints de lista | **A** | Contrato de paginação abaixo. |
| `ObrainSession.jsx`, `SidebarBrains.jsx`, `obrainStore.js` (listas) | **A** | |
| módulo novo `cw/obrain/audio.py` (captura, transcrição) | **B** | Arquivo novo, sem conflito. |
| rotas de áudio | **B** | Em função própria (`register_audio_routes`) e chamada em uma linha; não editar rotas existentes. |
| `ObrainChat.jsx` / `InputBar.jsx` (composer, gravação) | **B** | A não toca o composer. |
| `att_service.py` / `attachments.py` | **B** (somente se áudio virar anexo) | Alteração aditiva. |
| `obrainApi.js`, `obrain.css` | compartilhado | Só acrescentar blocos novos (A: paginação, B: áudio), sem reformatar. |
| `claude_web.py` | compartilhado | Edição mínima e localizada (um import + uma chamada de registro). |
| `requirements.txt`/`.in`/`.lock`, `package.json`/lock | **B** (whisper está comentado em `requirements.txt:34`) | B edita só a fonte (`.txt`/`.in`) e documenta; o `.lock` é regerado pelo integrador. A não adiciona dependências. |
| SSE / eventos (`exec_loop.py`, `service.py` broadcast) | congelado | Só adições de campos/eventos novos e opcionais; nenhum evento existente muda de formato. |
| `static/index.html` | ninguém | Artefato de build; não comitar. |
| `VERSION`, `CHANGELOG.md`, `docs/brain/ORBITA_*.md` de controle | integrador | Fora das trilhas. |
| testes | cada um no seu | A: `test_p10_1_12_2_*.py`; B: `test_p10_1_13_*.py`. Sem editar testes alheios. |

### Contratos

1. **Paginação (A publica, B consome se precisar):** listas retornam `{items, next_cursor, total?}` com cursor opaco; parâmetros `limit` e `cursor`; compatibilidade: sem parâmetros, o comportamento atual (rc30) é preservado. Mudança de formato só de forma aditiva.
2. **Migrations:** B **não migra** o SQLite do Brain. A é a única dona da sequência (próxima = **v11**). Se B comprovar necessidade, usa armazenamento próprio (arquivo/tabela fora do esquema do Brain) ou pede a **v12** reservada, e o integrador aplica a ordem v11 (A) → v12 (B) sem colisão. Qualquer migration nova precisa de teste de upgrade a partir da v10.
3. **Transcrição:** saída vira texto inserido no composer (rascunho), nunca envia sozinha; falha de transcrição não perde o áudio; sem chamada real de IA/serviço externo nos testes (stub/falso).
4. **Evento de conflito:** se A e B precisarem alterar o mesmo arquivo da tabela acima, parar e registrar no relatório da trilha; o integrador decide.

## 6. Referência IAZAN Assistente (eng-iazan)

Clone encontrado: `C:\Users\mlute\PycharmProjects\eng-iazan` (HEAD `05be655`, remoto `https://github.com/iazan0307/eng-iazan`, árvore limpa; contém `app/`, `docs/`, `ARQUITETURA.md`, `AGENTS.md`, `SEGURANCA.md`). Uso **somente leitura**, sem acessar a VPS e sem copiar segredos. Não foi lido conteúdo além da listagem.

## 7. Ondas de teste (um pesado por vez)

| Onda | Quem | Conteúdo | Observação |
|---|---|---|---|
| 0 | A e B em paralelo | implementação + pytest/lint direcionados e leves | pode ser simultânea |
| 1 | A, exclusiva | benchmark e carga SQLite, soak | B pausada em testes pesados |
| 2 | B, exclusiva | E2E com browser, gravação/transcrição simulada, soak | A pausada em testes pesados |
| 3 | integrador | suíte completa, `npm run build`, E2E, merge das duas, varredura do pacote | só depois de A e B reportarem |

Antes de cada onda pesada: checar RAM livre (ideal ≥ 6 GB; hoje ~4 GB), fechar bancadas ociosas e registrar a carga dos processos de terceiros.

## 8. Bloqueios e pendências

- Nenhum bloqueio de Git: sem divergência, sem trabalho concorrente no repositório.
- RAM livre baixa (~4 GB): só mitigada por ondas exclusivas.
- `static/index.html` fica sujo após o build: lembrar de não comitar.
- Sem aprovação humana, os agentes não devem publicar; a política permanente de release continua fora do escopo das trilhas.
- Nome do endpoint de listagem do Brain não foi mapeado no smoke (`/api/obrain/brains` deu 404); a trilha A deve consultar `cw/obrain/routes.py`.

## 9. Abrir os terminais (Michel)

Terminal 1 (A) e terminal 2 (B), cada um em PowerShell separado:

```powershell
Set-Location C:\Users\mlute\orbita-wt-performance   # terminal A
claude
```
```powershell
Set-Location C:\Users\mlute\orbita-wt-audio         # terminal B
claude
```

Cole em cada um o prompt da sua trilha, informando: branch, porta, DATA_DIR e token da seção 3, proprietário/arquivos da seção 5, ondas da seção 7, e "não alterar VERSION/CHANGELOG/docs de controle, não publicar, não usar a porta 8765, não rodar teste pesado fora da sua onda".
