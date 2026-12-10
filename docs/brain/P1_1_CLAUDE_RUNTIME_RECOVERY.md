# Órbita P1.1 — Runtime do Claude Code, estados de mensagem e recuperação de sessão

> Status: implementado e **publicado como release corretiva `v0.2.0-rc17` (Órbita P1.1.1)**. A incidente da Marina **só será considerado resolvido quando ela confirmar** no computador dela.
> Origem: relato da Marina (Mac, projeto `lavmac-sistema`, modelo Claude Opus 5.5).

## 1. Causa raiz do erro da Marina

Erro: `Prompt is too long · automatic compaction failed: API Error: 400 Claude Code 2.1.251 does not support this model; version 2.1.280 or newer is required.`

- O **Claude Code que o Órbita instalado usa não é do Órbita**: é o `claude` que existe no computador dela (PATH / locais conhecidos). Era a versão **2.1.251**.
- **Claude Opus 5.5 exige ≥ 2.1.280.** A recusa vem da **própria API** (HTTP 400), não de uma checagem do Órbita.
- O texto "Prompt is too long · automatic compaction failed" é **consequência**, não causa: a compactação automática chama o modelo pelo mesmo CLI e foi recusada pelo mesmo 400. A sessão não estava "cheia demais" por si só.
- O Órbita não tinha nenhuma verificação de compatibilidade CLI × modelo: enviava a mensagem, recebia o 400 e mostrava o texto cru do CLI como se fosse uma resposta do assistente.

## 2. Origem do Claude Code 2.1.251

**Confirmado (medido):** o pacote empacotado do Windows (`dist/Orbita`, 66 MB) **não contém nenhum `claude`/`claude.exe`**. O CLI que o SDK traz no pip (`claude_agent_sdk/_bundled/claude.exe`, 384 MB, versão 2.1.332 no SDK 0.2.189 fixado em `requirements.lock`) **não entra** no PyInstaller (`build/orbita.spec` só faz `collect_submodules`). Já documentado em `cw/claude_locator.py`.

Mapa dos caminhos de execução (todos passam por `_session_cli()` / `_cli_kwargs()` em `claude_web.py`):

| Uso | Executável |
|---|---|
| Sessões novas e retomadas (`open_session`, `_reconnect_client`, `_wake_session`) | `cli_path` = configurado → `CLAUDE_CLI_PATH` → PATH → locais conhecidos; sem nenhum deles e SDK com CLI embutido (modo código) → embutido do SDK |
| Compactação automática | **o mesmo processo CLI da sessão** (roda dentro do CLI) |
| Gateway de IA, Agent Gateway, Telegram, melhorar prompt, `/usage` | `get_claude_cmd()` → `_session_cli()` (mesmo CLI das sessões, P1a) |
| App instalado | sempre o **externo** (o pacote não embute) |
| Modo código/dev | embutido do SDK (se nenhum caminho configurado) |

- **A 2.1.251 é a instalação do próprio computador da Marina** (inferência forte, não verificada na máquina dela: não acessamos o computador dela). Não vem do instalador.
- **`claude update` no terminal ATUALIZA o CLI que o Órbita instalado usa** (é o mesmo arquivo), desde que não haja `Caminho do Claude Code` configurado/`CLAUDE_CLI_PATH` apontando para outra cópia, nem outra instalação anterior no PATH. Isso **não** vale para o CLI embutido do SDK no modo código (só nova versão do Órbita/SDK o muda). O painel novo mostra qual dos dois está em uso e diferencia as ações.
- Bug achado e corrigido: `_CLI_VERSIONS` guardava a versão **por caminho para sempre**; depois de `claude update` o Órbita continuaria exibindo a versão velha. Agora o cache é por (caminho, mtime, tamanho).

## 3. Compatibilidade de modelos e versões (evidências)

| Modelo | Mínimo | Nível | Evidência |
|---|---|---|---|
| Opus 5.5 | 2.1.280 | **confirmado** (bloqueia) | erro 400 real da API + changelog do Claude Code 2.1.280 |
| Fable 5.1 | 2.1.280 | reportado | changelog 2.1.280 (fonte secundária) |
| Sonnet 5.5 | 2.1.284 | reportado | fonte secundária |
| Haiku 5.5 | 2.1.293 | reportado | fonte secundária |
| Fable 5.2 | 2.1.321 | reportado | fonte secundária |
| Demais | — | desconhecido | sem requisito conhecido |

- **A documentação oficial (platform.claude.com/docs/en/models/opus-5-5/*) não declara versão mínima do Claude Code nem do Agent SDK.** (Lidas a página "migration guide", parcialmente, e "what's new".) A única fonte autoritativa é a recusa da API.
- Por isso **não há versão única**: só requisito **confirmado** bloqueia; **reportado** avisa sem bloquear; e o Órbita **aprende** o mínimo de qualquer 400 de versão (`learn_from_error`) e passa a bloqueá-lo para aquele modelo.
- O SDK 0.2.189 do lock traz CLI 2.1.332 → atende todos os mínimos acima.

## 4. O que foi implementado

**Backend** (`cw/claude_runtime.py`, `cw/run_tracker.py`, `claude_web.py`)
- Verificação **antes de enviar e antes de retomar**: CLI incompatível ⇒ não envia (sem ciclo de 400), mensagem preservada, erro claro com ação.
- Classificação de erros (versão, contexto esgotado, compactação, autenticação, limite de uso, rede, timeout, subprocesso, fila, modelo indisponível, desconhecido). **A causa vence a consequência** (o erro da Marina = versão incompatível). Nada vira "limite da assinatura" por padrão.
- Erros do CLI que chegavam como "resposta do assistente" (`AssistantMessage.error`/`ResultMessage.is_error`) agora são interceptados e classificados.
- `msg_id` (do navegador) e `run_id` (do backend). `POST /api/send` **idempotente**; resposta com `{msg_id, run_id, state}`; chave desconhecida agora responde **404** `session_not_found` (antes `{"ok": true}` silencioso); texto vazio, 400.
- Estados reais emitidos por SSE (`msg_state`): received, queued, running, waiting_tool, compacting, done, failed, cancelled, unknown. `GET /api/runs?key=` devolve o estado real (ocupada, processo vivo, travada, pendentes).
- **Sem reexecução indevida:** a reconexão automática após processo morto só reenvia se **nada** aconteceu (nem texto, nem ferramenta). Depois de qualquer ferramenta, avisa "nada foi reenviado automaticamente".
- Endpoints: `GET /api/claude-runtime`, `POST /api/claude-runtime/check` (consulta a última versão oficial no registro npm, só leitura), `POST /api/claude-runtime/update` (admin, `confirm:true`, nunca com sessão ativa, nunca no CLI embutido, roda só `claude update`, sem tocar em login), `POST /api/session/recover` (`inspect|reconnect|cancel|draft`), `GET /api/session/diagnostic`.

**Interface**
- Configurações → Diagnóstico → **Motor Claude**: versões do Órbita/SDK/CLI externo/CLI embutido/efetivo, origem, compatibilidade por modelo, status e última verificação; ações Verificar compatibilidade, Verificar atualizações, Atualizar Claude Code (confirmação), Atualizar o Órbita (orientação), Copiar diagnóstico.
- **Faixa de estado** acima do campo de mensagem (Enviando, Recebido pelo Órbita, Na fila, Em execução, Aguardando ferramenta, Compactando contexto, Concluído, Falha, Cancelado, Conexão interrompida, Resultado desconhecido). Uma mensagem só deixa de ser "Enviando" quando o backend confirma; recusada ⇒ falha + texto restaurado no campo.
- Reconexão SSE consulta `/api/runs` e reconcilia; execução desconhecida ao backend vira **Resultado desconhecido** e **nunca** é reenviada sozinha.
- Cartão de erro com título, explicação, "O que fazer" e **Detalhes técnicos** recolhíveis.
- **Recuperar sessão** (modal): estado real, processo, pendentes, incompatibilidade; retomar (bloqueado enquanto incompatível), cancelar execução travada (confirmação; só a aba), sessão de recuperação com rascunho de contexto **revisável** (corte avisado; histórico intacto), Copiar diagnóstico da sessão.

**Diagnóstico para suporte** (`build_session_diagnostic`): lista **fechada** de campos (SO, arquitetura, versões, modelo, estados, fila, último erro sanitizado, run_id). Nunca: tokens, chaves, cookies, senhas, e-mails, caminhos de usuário, conteúdo de conversa (testado).

**Empacotamento/CI**
- `scripts/check_runtime_package.py <pasta>`: inspeciona o que o **pacote distribuído** leva (não a máquina de build). `incompativel` ⇒ falha; `sem-runtime` ⇒ passa **somente** se o pacote contém `claude_runtime` (a verificação em tempo de execução). Plugado em `release.yml` (Windows: `dist/Orbita`; macOS arm64 e Intel: `dist/Orbita.app`) antes do upload; como `release` depende dos builds, **não publica** com a checagem falhando.
- `build/orbita.spec`: `cw.claude_runtime` e `cw.run_tracker` explícitos.
- `.github/workflows/runtime-compat.yml`: roda os testes do P1.1 em PR/push.
- Prova de que a checagem funciona: no `dist/Orbita` antigo (anterior a esta correção) o script **falha** ("não contém claude_runtime").

## 5. Mensagens que "não eram executadas" — causas
**Confirmadas no código e cobertas por teste/e2e:**
1. `api_send` devolvia `{"ok": true}` para chave de sessão desconhecida (aba fechada / Órbita reiniciado) e a UI tratava como enviada → mensagem sumia.
2. O `api()` do navegador repete a requisição (até 3×) em timeout sem idempotência → risco de duplicar.
3. Erros 400 do CLI chegavam como texto de "assistente" (sem estado de falha, sem ação).
4. Reenvio automático após processo morto mesmo depois de ferramentas executadas.
5. Cache de versão do CLI nunca invalidava.

**Hipóteses NÃO reproduzidas** (mitigadas, não confirmadas como causa): trocar de aplicativo/suspensão do computador derrubando o SSE; mensagem aguardando o `send_lock` de um turno preso. Mitigações: estado "Na fila", reconciliação ao reconectar, detecção de processo morto/sem atividade e cancelamento confirmado. **Não é correto atribuir todos os sintomas à versão antiga do CLI**; só o erro de compactação/"Prompt is too long" é explicado por ela.

## 6. Compactação (`Prompt is too long`)
- Compactação roda **dentro do CLI** da sessão; com CLI incompatível ela falha pelo mesmo 400. Atualizar o CLI e retomar resolve; o contexto/histórico não foi apagado (o histórico durável fica em `claude_web_history/`).
- Falha de compactação agora: classificada, aba **liberada** (não fica ocupada), "Recuperar sessão" oferece: atualizar runtime → retomar → tentar de novo → **sessão de recuperação com contexto revisado pelo usuário**. O Órbita **não** troca o modelo, **não** apaga histórico e **não** trunca em silêncio (o rascunho informa o corte).

## 7. Testes
`test_p1_1_runtime.py` — **45 testes** (puros + backend com clientes falsos): 2.1.251×Opus 5.5; runtime compatível; mínimos não únicos; mínimo aprendido; CLI externo ≠ embutido; pacote com executável incompatível/compatível/sem runtime e o script de CI; sessão longa com mensagem curta; falha de compactação; recuperação; mensagem recusada; processo morto com e sem ferramenta (sem reexecução); estado após reconexão/reinício; execução travada + cancelamento com confirmação; retomada bloqueada enquanto incompatível; atualização (confirmação, sessão ativa, CLI embutido, versão nova lida); mensagens duplicadas; histórico preservado; diagnóstico sem conteúdo.
E2E de interface: `frontend/e2e/p1-1/check.py` (API mockada; 11 verificações) — prints em `docs/brain/p1-1-prints/`.
**Não cobertos automaticamente (por limitação, ver §9):** perda real de SSE/suspensão/troca de aplicativo (só a lógica de reconciliação e o estado do backend); ver Pendências.

## 8. Instalação e atualização (resumo operacional)
- O Órbita instalado **depende do Claude Code do computador**. Mantê-lo em dia: Configurações → Diagnóstico → Motor Claude → **Atualizar Claude Code** (equivale a `claude update`), ou `claude update` no terminal; depois **Verificar compatibilidade**.
- Se o painel mostrar "Embutido no Órbita" (modo código), a correção é **atualizar o Órbita**.
- Homebrew pode atrasar o cask do Claude Code (fonte secundária): se `claude update` não mudar a versão, confira `which -a claude` (várias instalações) e use a instalação nativa (`curl -fsSL https://claude.ai/install.sh | bash`).
- A atualização nunca roda sozinha nem com sessão em execução; login/assinatura não são tocados.

## 9. Homologação por plataforma — honesto
| Plataforma | Situação |
|---|---|
| Ambiente de desenvolvimento (Windows, modo código) | **real:** testes + build + e2e Chromium |
| Windows instalado | **parcial:** inspecionado o `dist/Orbita` **antigo** (sem runtime) com o script; o instalador novo **não foi gerado** |
| macOS Apple Silicon / Intel | **não verificado:** só a leitura da spec/workflow (mesma spec; sem build/.dmg); o CI na tag fará a inspeção |
| VPS | **não verificado** (sem acesso/deploy, conforme instrução) |
Mocks e CI **não** contam como homologação real.

## 10. Procedimento para a Marina (sem acessar o computador dela)
1. Fechar o Órbita (bandeja → Sair).
2. No Terminal do Mac: `claude --version` (deve ser ≥ 2.1.280; se 2.1.251, continuar) e `which -a claude`.
3. `claude update` (ou `curl -fsSL https://claude.ai/install.sh | bash`); repetir `claude --version`.
4. Instalar o Órbita novo (quando a rc17/corretiva sair; o atualizador automático oferece). Dados e sessões ficam preservados.
5. Abrir o Órbita → Configurações → Diagnóstico → **Motor Claude** → "Verificar compatibilidade" (deve mostrar Opus 5.5 compatível).
6. Abrir a aba `lavmac-sistema` → faixa vermelha/erro antigo → **Recuperar sessão** → **Retomar a conversa**. Nenhuma mensagem é reenviada: reenviar manualmente o último pedido **depois de conferir o projeto** (alguma ferramenta pode ter rodado antes do erro).
7. Se continuar travada: Recuperar sessão → **Copiar diagnóstico da sessão** e enviar (não contém conversa nem credenciais).

## 11. Plano de publicação
1. Revisar o diff e aprovar (**nada foi commitado**; trabalho de P3/Tailscale e outros prompts permanece intocado e separado).
2. Commits separados: (a) `cw/claude_runtime.py`+`run_tracker.py`+backend+testes; (b) frontend; (c) CI/spec/docs.
3. **Release corretiva separada** (recomendada, rc16 → rc17 ou patch): a correção da Marina é independente das demais funcionalidades e de baixo risco; o `release.yml` agora inspeciona o pacote. Publicar junto das demais só se P3 estiver pronto.
4. Antes da tag: build real Windows e macOS (arm64/Intel) no CI, conferir o passo "Compatibilidade do runtime Claude no pacote" e o selftest do `.dmg`.
5. Pós-release: homologar no Windows instalado e num Mac real.

## 12. Pendências e riscos
- Mínimos de Sonnet/Haiku/Fable 5.2 vêm de fonte secundária → só avisam. Confirmar no changelog oficial.
- Detecção `has_runtime_module` busca o nome do módulo nos binários do pacote: validar no primeiro build real (macOS e Windows); se o PyInstaller comprimir nomes, ajustar para inspecionar o PYZ.
- Cancelar processo travado usa `client.interrupt()` só da aba; não há *kill* de processo (decisão deliberada).
- Estados de mensagem vivem em memória: após reiniciar o Órbita, execuções ativas aparecem como **Resultado desconhecido** (por desenho; nunca repetidas). Persistir `RUNS` é evolução futura.
- `test_p34` (p63_compare.py), `test_p35`, `test_queue` (apenas na suíte completa) e 2× `test_sessions` falham e **já estavam listados como pré-existentes** nesta base; não foram causados por esta entrega.
- O build do frontend regenerou `static/` (incluindo o trabalho em andamento do Tailscale na árvore atual).

## 13. Órbita P1.1.1 — revisão e publicação (2026-12-09)
**Escopo isolado.** A rc17 sai do ramo `release/p1.1.1`, criado sobre a `v0.2.0-rc16` (última publicada), contendo **somente** o P1.1. Fora (preservados na árvore de trabalho, não commitados): P1c.1 (comandos de gerenciamento pelo Telegram), P3 (Tailscale Connect), P3.1. O build do frontend e o PyInstaller foram feitos **dentro da árvore isolada** (`npm ci` próprio): o bundle não contém o componente `TailscaleConnect` nem rotas `/api/tailscale/*`, e `cw.tailscale_connect` não está no PYZ.

**Correções da revisão técnica**
1. *Atualização do Claude Code agora é local e administrativa:* exige requisição de loopback (`_is_local_request`) e instância que não seja servidor/VPS, administrador, mesma origem, `confirm:true` e **nenhuma sessão ativa** (reconferida imediatamente antes de rodar). Durante o `claude update` novos envios são bloqueados ("Atualizando o Claude Code"). Usuário remoto (celular/Tailscale/rede) recebe 403 `local_only`; a interface esconde o botão e explica. Testes: remoto negado, VPS negada, não-admin negado, sem confirmação, sessão ativa, CLI embutido.
2. *Reconciliação:* uma mensagem ainda "Enviando" (requisição HTTP em andamento) não vira "desconhecido" por causa de uma reconexão; confirmação tardia corrige "desconhecido/desconectado"; estados finais não regridem. Também reconcilia ao voltar do segundo plano (`visibilitychange`) e ao voltar online.
3. *CI:* `scripts/check_runtime_package.py` agora lê o **PYZ do executável compilado** (PyInstaller) e exige `cw.claude_runtime`, `cw.run_tracker`, `cw.claude_locator`, `claude_agent_sdk`; sem CLI embutido passa (arquitetura oficial: CLI do computador, validado em tempo de execução) e **não** exige embutido (só com `--require-bundled`); com CLI embutido exige versão compatível com **todos** os modelos oferecidos (confirmados e reportados) e reprova versão ilegível. Validado com o pacote real: `dist/Orbita` antigo (rc16) **falha**; o `dist/Orbita` compilado da árvore isolada **passa**. Nos workflows o script roda com o Python do `build/.venv` (que tem o PyInstaller).
4. Revisados sem mudança: resolução do executável (`_session_cli`/`find_claude`), invalidação do cache por (caminho, mtime, tamanho), idempotência por `msg_id`, persistência do histórico (eventos `user`/`error` seguem em `claude_web_history`).

**Testes da release isolada** (baseline = rc16 sem alterações: 1203 passed, 5 failed pré-existentes + 2 falhas só por `static/assets` não construído na cópia de comparação)
- Suíte completa da release isolada: **1259 passed, 6 skipped, 5 failed** — as mesmas 5 do rc16 (`test_p34`/`scripts/p63_compare.py`, `test_p35`, `test_queue`, 2× `test_sessions`). Diferença de contagem = +56 testes (P1.1) e `test_attachments` ajustado.
- `test_p1_1_runtime.py`: **55/55**. Atualizador (`test_updater.py`) + auth, gateways, P1c, Brain Connect, locator: 486 passed.
- E2E de interface (`frontend/e2e/p1-1/check.py`): 11/11, rodando no frontend isolado. Build do frontend (lint + vite): OK.
- Pacote PyInstaller compilado: verificação de runtime OK; varredura de segredos OK.
