# Órbita — P1.2 · Execuções travadas, cancelamento infinito e recuperação de processos

Data: 2026-12-11 · Base: rc19 (publicada) · Preparado para: **0.2.0-rc20** (sem commit, push, release ou reinício — aguardam autorização).

## 1. Incidente (projeto de cliente, nome omitido)

Sintomas: ~8 h "carregando", dois "parando…", Bash em execução, 2 tarefas em segundo plano "rodando", campo de mensagens em modo fila, e o Parar sem efeito.

### O que foi possível provar sobre a sessão real

| Item | Resultado |
|---|---|
| Órbita instalado | **0.2.0-rc18**; rc19 já publicada (tag e Release) |
| Claude Code efetivo | 2.1.341 (instalação externa), modelo `claude-sonnet-5-5` |
| Estado no momento da investigação | o Órbita havia sido reiniciado na mesma manhã; os processos do Claude então vivos eram de outras sessões ativas, nenhum da sessão presa |
| Servidores do projeto (dev server e aplicação web) | já estavam rodando de antes e **não foram tocados** |

**Limite honesto:** o reinício destruiu o estado vivo da sessão presa (processo, lock, fila de eventos). Identificador da sessão, identificador da execução, último evento e última ferramenta **não são recuperáveis** do que sobrou: o `RunTracker` e o estado de ocupado viviam só em memória e o log não os registrava. Por isso a causa raiz abaixo é **confirmada por reprodução no código rc19**, não por inspeção do processo preso. A partir do P1.2 esses campos existem e vão para o diagnóstico; a partir do P1.2.1 também são gravados num diário persistente que sobrevive ao reinício.

As evidências brutas (logs, fila, atualizador) foram guardadas **fora do repositório** e **nunca devem ser versionadas**: contêm token, caminhos locais e trechos de prompts.

### Causa raiz (reproduzida — `docs/brain/p1-2-evidencias/repro_incidente.py`)

Um cliente que não envia o fim da resposta e não responde ao `interrupt()`, no código rc19:

```
1) apos enviar: busy=True  lock_travado=True  UPDATE_GATE.admitted=1
2) Parar respondeu em 8.0s                       <- o interrupt() pendurado so cai no timeout
3) apos Parar:  busy=False lock_travado=True  UPDATE_GATE.admitted=1  tarefa_da_execucao_terminou=False
4) nova mensagem 1s depois: executou=False       <- espera o lock para sempre
5) atualizador: "2 execuções em andamento"       <- bloqueado para sempre
6) o watchdog de busy só age se a aba NÃO estiver em S.clients  -> nunca age
```

Defeitos confirmados no código (`claude_web.py` rc19):

1. **`_run_send_impl` segura o `send_lock` da aba durante toda a execução** e o `receive_response()` não tinha prazo nem verificação de que o processo morreu.
2. **`api_interrupt` zerava `S.busy` mesmo quando o interrupt não respondia**, sem cancelar a tarefa nem soltar o lock: a interface "melhorava", mas a execução, o lock e o `UPDATE_GATE.admitted` continuavam presos. Cancelamento *solicitado* era tratado como *concluído*.
3. **Nenhuma operação de cancelamento**: cada clique disparava outro `interrupt()` concorrente; o frontend só empilhava um item "parando…" sem estado, prazo ou saída.
4. **Watchdog de busy** (`BUSY_TIMEOUT`) só liberava aba **sem client**; um client com processo morto/pendurado ficava ocupado para sempre.
5. **Tarefas em segundo plano** ficavam `running` para sempre se o processo do Claude morresse sem enviar `task_notification`, e contavam como "ferramenta em execução" no atualizador.
6. Sem prova de posse de processos: não havia como encerrar à força com segurança, então a única saída era reiniciar o Órbita inteiro.

Não confirmados (descartados como causa necessária): deadlock do SDK, falha de compactação, perda de SSE (o frontend se reconecta e o backend é a fonte da verdade). O gatilho original (CLI/Bash pendurado) fica registrado como **não identificado** para esta ocorrência.

## 2. O que foi implementado

### Núcleo — `cw/exec_recovery.py` (puro, testável)
- **`CancelOps`**: UMA operação por aba. Estados: `requested → interrupting → waiting → unanswered → force_available → cancelled | unknown`. Prazos: 8 s para o SDK aceitar o interrupt + 20 s para a execução terminar. Cliques repetidos reutilizam a operação (`attempts`), sem interrupt concorrente. **Solicitado ≠ concluído**: só o fim real da execução confirma.
- **`classify()`**: `idle | active | long_running | possibly_stuck | process_dead | unknown`. Ferramenta/subprocesso/tarefa em andamento = **execução longa legítima**, nunca travada. Só recomenda; nunca encerra.
- **`Ownership`** (prova de posse): encerra somente (a) descendentes do processo `claude` **desta aba agora**, ou (b) órfãos **registrados** como filhos dela com o mesmo *token de início* (proteção contra reuso de PID). Nunca por nome; nunca o próprio Órbita, ancestrais, `lifecycle._protected_pids` ou raízes de outras abas; reconfere o token imediatamente antes de cada kill; folhas primeiro; **verifica** a morte. Sem prova → não encerra e informa.

### Backend — `claude_web.py`
- `_await_drive`: o `receive_response()` roda em tarefa própria com vigia do processo; processo morto sem evento final encerra a espera (a regra P1.1 de "reconectar só se nada aconteceu" continua valendo).
- `POST /api/exec/cancel` (e `/api/interrupt`, compatível com Telegram/gateway), `GET /api/exec/health`, `POST /api/exec/force` (exige `confirm:true`, só Claude), `POST /api/bg_tasks/dismiss`, `POST /api/queue/hold`, `POST /api/queue/edit`.
- Encerramento forçado: mata a árvore comprovada, cancela o drive/ouvinte, substitui o client por `SuspendedClaude` (retoma com `--resume` na próxima mensagem), libera o lock/gate, marca execuções como `unknown`, **retém a fila**, preserva histórico, informa que **interromper não desfaz alterações**. Se o processo raiz sobreviver, a sessão **não** é liberada.
- Monitor (`_exec_monitor_loop`, 15 s): registra posse de processos, sincroniza tarefas em segundo plano e libera abas "ocupadas" cujo processo comprovadamente não existe (45 s), com fila retida. Nunca mata.
- `_provider_alive`: `SuspendedClaude` = inexistente; cliente ausente ou sem `returncode` = **desconhecido** (nunca presumido morto).
- `bg_tasks.py`: status `lost` (órfã), `updated` (última atividade), `reconcile()`, `dismiss()`.
- Fila retida após recuperação/estado desconhecido: `/api/queue/send` devolve 409 `held`; o usuário escolhe Continuar / Descartar / Editar. Nada reexecuta sozinho.
- Diagnóstico ampliado (`build_session_diagnostic`): duração, última atividade, último evento, ferramenta, processo/filhos/órfãos, tarefas, fila, histórico de cancelamento (estados e horários), reconexões do Claude. Lista fechada de campos + `sanitize()`; sem conversas, comandos, tokens ou dados de clientes.

### Atualização remota (P3.3/P3.4) — UpdateGate **não** foi alterado
`_ru_activity` agora distingue: ativa (bloqueia), **travada** (bloqueia e explica "use Recuperar sessão/Forçar encerramento"), **processo comprovadamente inexistente** (não bloqueia; a tarefa de fundo dele também deixa de contar), **desconhecida** (`known=False`: nunca instala, nem com `force`) e ociosa. O desbloqueio por travamento acontece pela recuperação, nunca por enfraquecer a porta.

### Interface (desktop e celular — mesmos componentes)
- `ExecHealthPanel`: aparece só quando há algo a dizer (cancelamento em curso, travada, processo encerrado, desconhecida; informativo discreto para execução longa). Valores **do estado real** (`/api/exec/health`), com relógio local entre consultas. Ações: Parar, Ver diagnóstico, Recuperar sessão, Forçar encerramento (com confirmação listando os processos e a garantia de isolamento).
- O "parando…" infinito foi removido; o Parar abre a operação de cancelamento e o painel mostra os estados/prazos.
- `RecoverSessionModal`: Verificar novamente, Solicitar cancelamento, Forçar encerramento, Recuperar estado, Retomar, Criar sessão de recuperação, Copiar diagnóstico.
- "Em segundo plano": identificação, duração, última atividade, saída, erro, **órfã**, remover individualmente (parar individual já existia).
- Fila: banner de retenção (Continuar/Descartar), editar (✎) e cancelar mensagem pendente.

## 3. Testes

| Suíte | Resultado |
|---|---|
| `test_p1_2_exec_recovery.py` (subprocessos reais) | 14 passam |
| `test_p1_2_backend.py` (cliente SDK simulado + processos reais) | 18 passam |
| `frontend/src/utils/execHealth.test.mjs` | ok |
| E2E visual `frontend/e2e/p1-2/check.py` (desktop + 390 px, payloads gerados pelo backend real) | 20 checagens ok |
| Suíte Python completa | 1503 passam; 5 falham **idênticas ao HEAD sem o P1.2** (`test_p34` p63_compare, `test_p35`, `test_queue`, 2× `test_sessions`) |
| `npm run lint` / `npm run build` | ok |

Cobertura dos cenários pedidos: execução normal; longa legítima (nunca encerrada pelo monitor); sem resposta; Bash/filho em segundo plano; **órfão real encerrado**; cancelamento ok; cancelamento que nunca responde; encerramento forçado **com decoys vivos** (outra aba, servidor compartilhado); cliques repetidos (1 operação, 1 interrupt); processo encerrado sem evento final; estado busy incorreto; recuperação; histórico e fila preservados; isolamento entre projetos; PID reutilizado/protegido/sem prova; atualizador distinguindo ativa/travada/morta/desconhecida/ociosa; diagnóstico sem segredos. **Não testado nesta máquina:** macOS e Linux (o código usa `/proc` e `ps` para tokens de início e `kill`, sem execução real aqui); perda de SSE/reconexão e reinício do Órbita estão cobertos só pela lógica (a conexão SSE é do navegador).

## 4. Limitações e riscos

- Execução sob **codex/antigravity**: ver a matriz da seção 6 (o encerramento forçado é só para Claude; Antigravity não tem Parar seguro e o botão não aparece).
- O encerramento forçado depende do PID do `claude` vir do transporte do SDK (`_transport._process`); se o SDK mudar esse atributo, `_cli_pid` retorna `None` e nada é morto (falha segura).
- Órfãos só são encerrados se já tinham sido **vistos** pelo monitor (amostragem a cada 15 s): um filho criado e deixado órfão entre duas amostras não é provadamente "dela" e fica listado, não morto.
- Corrida cancelamento × conclusão: se o pedido já saiu quando a execução termina, o fim é atribuído ao cancelamento.
- A causa do travamento original (o que travou o CLI/Bash na sessão do cliente) **não foi identificada** — o estado vivo se perdeu no reinício.
- Dois testes de `bgTasks.test.mjs` falhavam antes (esperavam emoji, mas desde o P40 o código usa texto). Eram testes desatualizados, sem relação com o P1.2: foram alinhados ao texto exato atual (a asserção continua exata, não foi afrouxada). Node: 36/36.

## 5. P1.2.1 — revisão de segurança, diagnóstico persistente e publicação

### 5.1 Revisão de segurança do encerramento forçado (resultado)

Regra: **nome do processo ou posição na árvore não provam posse.** Só se encerra o que passa nas provas abaixo; se a posse exclusiva não puder ser provada, **não se encerra nada**.

| Prova / proteção | Como é garantida |
|---|---|
| Raiz | processo `claude` iniciado por este Órbita (pid do transporte do SDK + token de início registrado) |
| Filho | cadeia de pais válida com tokens de início crescentes (FILETIME no Windows, `starttime` no Linux, `lstart` no macOS com igualdade ao registro) |
| Órfão | só se foi registrado pelo monitor com o mesmo token de início |
| Reúso de PID | identidade reconferida **no instante do encerramento**: Windows lê o token no mesmo handle usado para encerrar; Linux usa `pidfd_open`+`pidfd_send_signal`; macOS reconfere o token imediatamente antes do SIGKILL (janela residual documentada) |
| Nunca encerra | o próprio Órbita e seus ancestrais, pids protegidos do ciclo de vida, raízes/filhos/registro de **outras abas**, processos que escutam em porta TCP e seus ancestrais dentro da árvore (servidores de desenvolvimento, bancos, serviços compartilhados). Se a enumeração de portas falhar, só a raiz pode ser encerrada |
| Cliques repetidos | uma única operação por aba (idempotente); `in_progress` se o lock estiver ocupado; a execução é revalidada dentro do lock e vira *noop* se já terminou |
| Autorização | `_destructive_gate`: exige admin, `confirm`, Origin válida; token legado (id 0) só em acesso local estrito; **cliente interno do Telegram é recusado** (cabeçalho `X-Orbita-Internal`). Vale para forçar, encerrar órfão e a ação *force* de Recuperar sessão |
| Plataforma | `force_capability()` roda um autoteste real (cria processo descartável, recusa token errado, encerra com o certo). Se falhar, o botão não aparece e a API devolve `platform_unsupported` |

Defeito real achado e corrigido na revisão: uma mensagem nova enviada durante um cancelamento pendente herdava o cancelamento (era marcada "cancelada"). Agora o cancelamento é encerrado junto com a execução a que pertence, e vira *resultado desconhecido* quando houve encerramento forçado.

### 5.2 Diário persistente de execuções (`cw/exec_journal.py`)

- Arquivo `orbita_exec_journal.jsonl` (pasta de dados), JSONL, uma linha por evento, `O_APPEND` + `fsync` (exceto batimentos), rotação por tamanho (3 arquivos) e retenção de 30 dias; máx. 200 incidentes exibidos.
- **Lista fechada de campos** + sanitização + truncamento: guarda identificadores (sessão, execução, hash da chave da aba), provedor/modelo, horários, tipo do último evento, nome da ferramenta, estado do processo, contagem de tarefas, estado da fila, pedidos/resultados de cancelamento, saídas inesperadas, reconexões e estado final. **Nunca** prompts, conversa, saída de comandos, variáveis de ambiente, tokens, senhas nem dados de cliente.
- Linha parcial no fim (queda no meio da escrita) é isolada; arquivo corrompido vai para `.corrupt` (quarentena) e o diário recomeça.
- **Depois do reinício**: `recover_after_restart` fecha execuções abertas como `restart_unknown` (resultado **desconhecido**, nunca sucesso), mantém filas retidas e **não reexecuta nada**. O reinício é feito em `_journal_startup()` na subida do servidor.
- Eventos: run_start, hb, run_end, cancel_request, cancel_state, force, force_kill_orphan, unexpected_exit, reconnect, bg_lost, queue_hold, queue_release, recovered, restart_unknown, stuck.

### 5.3 Histórico de incidentes (Configurações → Diagnóstico)

Seção "Histórico de execuções e incidentes": execuções com falha, cancelamentos sem resposta, possíveis travamentos, encerramentos forçados, sessões recuperadas, resultados desconhecidos, data e duração; mostra se o encerramento forçado está disponível nesta plataforma; botão "Copiar diagnóstico para suporte" (texto sanitizado, sem nome de pasta por padrão). Rotas: `/api/exec/incidents` e `/api/exec/incidents/diagnostic`. Armazenamento limitado (retenção + tamanho).

### 5.4 Tarefas em segundo plano

Quatro ações distintas e nunca confundidas: **remover da lista** (só a interface; a API devolve `removed_from_list_only` e o texto diz "não encerra nenhum processo"), **cancelar** (Parar da tarefa, quando o processo está vivo), **encerrar o processo** (só órfão com posse comprovada, com confirmação, por PID) e **identificar órfã** (processo do Claude já não existe). Sem posse comprovada, a interface informa a limitação em vez de oferecer o botão.

### 5.5 Fila e recuperação

Trava de envio liberada só quando seguro (processo comprovadamente morto, ou fim real da execução); fila **retida** após resultado desconhecido (`409 held`), com Continuar/Descartar/Editar decididos pelo usuário; mensagens preservadas e sem duplicar. Corridas testadas: conclusão natural × cancelar × forçar × mensagem nova (inclusive com processo real vivo).

### 5.6 Atualização (local e remota) — UpdateGate inalterado

Processo ativo ou de estado desconhecido nunca permite instalar (nem com *force*); processo comprovadamente morto não bloqueia; execução travada bloqueia com motivo explicado e, depois de recuperada, libera; serviços compartilhados não contam como atividade. Permissões de dispositivos autorizados preservadas. **Estado final do P3.4:** a homologação real da instalação remota (rc19 → rc20 com aparelho e sessão reais) **continua pendente**: só há testes automatizados e mocks.

### 5.7 Matriz por provedor

| Provedor | Parar | Forçar encerramento | Recuperar estado | Observação |
|---|---|---|---|---|
| Claude Code | sim (estados e prazos) | sim, com posse comprovada | sim | fluxo completo |
| Codex | sim (`turn.interrupt`); nunca libera a aba sozinho | **não** (sem encerramento seguro) | não | botões de forçar/recuperar não aparecem |
| Antigravity | **recusado** (`unsupported_provider`) | não | não | nenhum botão que não funciona |

### 5.8 Matriz por plataforma

Cada plataforma é validada **separadamente** com subprocessos descartáveis reais (`.github/workflows/p12-process-safety.yml`: Windows, Linux, macOS Apple Silicon e macOS Intel). Mocks e compilação do instalador **não** contam como homologação. Se o autoteste falhar numa plataforma, o encerramento forçado fica indisponível ali.

| Plataforma | Validação | Resultado |
|---|---|---|
| Windows x64 | local (Windows 11) e CI (`windows-latest`) | verde |
| Linux x64 | CI (`ubuntu-latest`) | verde (depois das duas correções da seção 5.9) |
| macOS Apple Silicon | CI (`macos-15`) | verde (depois das duas correções da seção 5.9) |
| macOS Intel | CI (`macos-15-intel`) | verde (depois das duas correções da seção 5.9) |

### 5.9 Resultados de CI por plataforma

O primeiro dry-run (branch de CI, workflow `p12-process-safety`) **achou defeitos reais que os mocks e o Windows não mostravam**, corrigidos antes de publicar:

- **Linux e macOS:** um processo encerrado e ainda não colhido pelo pai (zumbi) era contado como vivo (`os.kill(pid, 0)` funciona em zumbi). Agora `exec_recovery.pid_alive` trata zumbi como morto (`/proc/<pid>/stat` no Linux, `ps -o stat` no macOS).
- **macOS:** não existem `ss` nem `netstat -p`, então a lista de quem escuta em porta falhava e, por desenho, só a raiz podia ser encerrada (filhos ficavam "não comprovados"). Agora usa `lsof` (parser testado em todas as plataformas). A falha continua fechando para o lado seguro.

Resultado final do workflow com o código da rc20: **Windows x64, Linux x64, macOS Apple Silicon (`macos-15`) e macOS Intel (`macos-15-intel`): todas verdes** (autoteste de isolamento `ok` + 128 testes, com subprocessos reais, em cada plataforma). Isso é homologação do isolamento de processos com processos descartáveis reais; **não** é homologação de uma sessão Claude presa de verdade nem da instalação remota.

### 5.10 Testes do P1.2.1

`test_p1_2_1.py` (~35 testes): recusa de token errado com processo real, autoteste de plataforma, cadeia de pais inconsistente, serviço que escuta em porta preservado (processo real), falha ao enumerar portas, exclusão de outras abas, permissões (Telegram, não admin, Origin inválida, token legado remoto/local, sem confirmação, plataforma sem suporte), órfão só com posse comprovada, provedores, corridas, diário (campos, reinício sem presumir sucesso, queda no meio da escrita com processo real, corrupção binária, retenção, tipos de incidente, diagnóstico sanitizado, fila retida em dois reinícios), remover da lista ≠ encerrar, cenários do UpdateGate.

### 5.11 Pendências

- Homologação real da instalação remota (P3.4) e do encerramento forçado com sessão presa de verdade.
- macOS: janela residual entre conferir o token e o SIGKILL (sem `pidfd`); documentada.
- Encerramento forçado para Codex/Antigravity (sem mecanismo seguro).
- Amostragem de filhos a cada 15 s: órfão de vida muito curta pode não ter sido registrado e então só é listado.
- Cinco falhas pré-existentes da suíte Python, fora deste escopo (`test_p34` em `scripts/p63_compare.py`, `test_p35`, `test_queue`, 2× `test_sessions`).
