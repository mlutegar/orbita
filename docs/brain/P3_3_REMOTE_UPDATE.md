# Órbita P3.3 — Atualização remota pelo celular

> Estado: **desenvolvimento, pronto para a v0.2.0-rc19; nada commitado, publicado, implantado nem reiniciado.** O Órbita em uso do usuário (instalado, 127.0.0.1:8765, rc18) não foi tocado: só leituras (`/api/setup/status`, `updater.log`).
> Legenda: **[C]** confirmado por leitura/execução nesta sessão · **[H]** hipótese · **[N]** não verificado.

## 1. Diagnóstico da limitação atual [C]

Configurações → Atualizações pelo celular mostrava só a versão e “A atualização é feita no computador onde o Órbita está instalado.” por **três camadas deliberadas**, não por bug:

1. **Servidor** (`claude_web.py`): `api_update_check`, `api_update_settings` e `api_update_install` respondem `403 "só neste computador"` quando `_is_local_request()` é falso (IP de origem ≠ loopback). `api_update_status` devolve `local: false` ao celular. Motivo original: instalar **fecha o Órbita**, e antes não havia autorização remota nem como proteger a fila.
2. **Interface** (`UpdatePanel.jsx`): `if (!st.supported || st.local === false)` renderizava só versão + dica e **retornava** — sem botões. `UpdateBanner` fazia o mesmo.
3. **Atualizador** (`cw/updater.py`): `supported` só em app instalado (PyInstaller) no Windows/macOS e nunca em servidor/Docker.

Também faltavam: autorização para uma operação administrativa remota, consulta de atividade (a checagem era só `S.busy`, com `force` do usuário local), porta atômica contra execuções novas, estado persistido da operação e reconexão.

## 2. Qual instância o celular acessa — e por que apareceu a rc16 [C/H]

- A versão exibida **vem do servidor** (`/api/update/status` → `cw.version.__version__` → arquivo `VERSION` empacotado). **O bundle do front não tinha versão própria**: cache da PWA não pode mentir o número, mas pode **congelar a última resposta**. O hook antigo (`useUpdate`) mantém o último estado quando uma consulta falha (“servidor fechando/reiniciando”) e só reconsulta a cada 5 min.
- **Fato:** `%APPDATA%\Orbita\updater.log` mostra que **este computador (host do PC do dono) estava na rc16 até 2026-12-10 08:35** e foi `rc16 → rc18` (instalador `exit 0`, 08:36). A **rc17 nunca foi instalada aqui** (a “rc17” citada antes não aparece no log). Hoje `http://127.0.0.1:8765/api/setup/status` responde `0.2.0-rc18`.
- **Conclusão:** o celular mostrou a rc16 por uma de duas causas, ambas compatíveis com as evidências: **(a)** a tela/PWA abriu antes das 08:35 (o PC ainda era rc16) e ficou com o estado antigo através do reinício; **(b)** o celular está acessando **outra instância** (VPS/Docker `kvm8`, outro computador). O primeiro caso é o mais provável; **não é possível distinguir daqui** (o aparelho não é alcançável). [N]
- **Como saber agora:** o painel novo mostra **computador (hostname), tipo (desktop/servidor/código-fonte), SO/arquitetura, versão do servidor, versão da interface carregada e como o navegador chegou** (Tailscale 100.x/`.ts.net`, rede local, internet, PWA instalado ou navegador). Se interface ≠ servidor, aparece o aviso e o botão “Recarregar interface” (limpa os caches da PWA). O front passou a embutir `__APP_VERSION__` (Vite, lido do `VERSION`).
- Endereços deste PC (`claude_web_url.txt`): Tailscale (`100.x.y.z:8765`) e rede local (`192.168.x.y:8765`). Qualquer outro endereço (ex.: o domínio público via Cloudflare Tunnel) é **outra máquina** (VPS).

## 3. Arquitetura escolhida

**Um único atualizador.** `cw/updater.py` continua sendo o único que consulta o GitHub, valida o manifesto assinado (ed25519), SHA256/tamanho, plataforma/arquitetura/canal, baixa e entrega ao script auxiliar que fecha, instala e reabre. Mudanças nele (pequenas): `install(quit_cb, expect_version, expect_sha256)` recusa se o alvo mudou desde a confirmação e **recusa downgrade**; `target()` expõe o alvo ao coordenador (o SHA256 nunca vai ao navegador).

Nova camada `cw/remote_update.py` (pura, dependências injetadas):

| Peça | Função |
|---|---|
| `Store` | `orbita_remote_update.json` (no DATA_DIR, escrita atômica, 0600): permissão, `epoch`, segredo HMAC, operação, solicitação agendada, idempotência, nonces. Auditoria em `orbita_remote_update_audit.jsonl` (sem segredos, rotação 512 KB). |
| `UpdateGate` | Porta **atômica**: `admit()`/`release()` em toda execução; `try_freeze()` consulta a atividade **e congela dentro do mesmo lock**. |
| `Coordinator` | Valida pedido, confirma alvo, espera ociosidade, revalida o manifesto, congela, chama `Updater.install`, espelha o estado real e persiste antes de reiniciar. `reconcile_on_boot()` decide sucesso/falha no processo novo. |

Rotas (`/api/update/remote/*`): `status` (GET), `check`, `authorize`, `install`, `cancel`, `ack`, `permission` (local), `audit` (local). Rotas antigas `/api/update/{check,settings,install}` **continuam só locais** (inalteradas).

Interface: `RemoteUpdatePanel.jsx` (celular/PWA/servidor) + `RemotePermission` (cartão local) + `useRemoteUpdate.js` + `utils/remoteUpdate.js` (regras puras testadas em Node).

## 4. Implementação

- **Fila e execuções (§4 do pedido).** `_ru_activity()` conta: abas ocupadas, prompts na fila **de abas ocupadas** (fila de aba ociosa é só informativa: o envio da fila é pelo navegador e ficaria esperando para sempre), ferramentas em uso, processos de terminal, tarefas em segundo plano, permissões pendentes, clones em andamento, execuções admitidas (gateway/Telegram/prompt) e fila do Antigravity. Qualquer exceção ⇒ `known=False` ⇒ **nunca instala**. Nos 45 s após subir o estado é “desconhecido” (abas ainda restaurando).
- **Atomicidade.** `run_send`, `run_send_codex`, `run_send_antigravity` (renomeadas `_run_send*_impl`) e os one-shots `/api/ask`, `/api/ask/stream`, `/api/ask-image` (semáforo `_GatedSem`) chamam `UPDATE_GATE.admit()`. Congelado ⇒ a execução é recusada **sem perder a mensagem** (evento de erro recuperável + estado `failed/update_in_progress`; gateway responde 503 `update_in_progress`). Teste de corrida: 300 rodadas com threads — nunca “entrou” e “congelou” ao mesmo tempo.
- **Esperar sem encerrar nada.** `when_idle` grava a solicitação no disco; uma thread do servidor (não o navegador) reconsulta a cada 2 s, **revalidando a cada ciclo** permissão, `epoch`, validade (24 h) e se a sessão que pediu ainda existe e é administradora (revogar o dispositivo cancela). Reiniciar o Órbita durante a espera **retoma** (`resume_waiting`, sem driver duplicado).
- **Estados reais.** Servidor: `waiting_runs → verifying_signature → downloading(% medido) → verifying_integrity → installing → restarting → done/failed`. O celular acrescenta `reconnecting`. Porcentagem **só no download** (bytes recebidos/tamanho do manifesto); nas demais etapas não há %. “Verificando assinatura” é real: o manifesto é rebaixado e a assinatura ed25519 verificada **no momento da instalação**, e o alvo (versão + SHA256) precisa bater com o confirmado.
- **Persistir antes de reiniciar.** O callback de fechamento grava `restarting` (com `boot_id`) em disco **antes** de chamar `quit` (teste: o estado em disco no instante do fechamento é `restarting`).
- **Reconexão.** O hook trata falha de rede durante `restarting/installing` como **esperada**, tenta de novo com recuo (1→5 s) e desiste em 8 min com orientação de recuperação. No processo novo, `reconcile()` marca **sucesso só se a versão em execução == versão do alvo**; senão `failed` (com o motivo do auxiliar, se houver). Reconectar não é sucesso. Com front antigo em cache, ao ver `done` o hook apaga os caches da PWA, atualiza o service worker e recarrega **uma vez por versão**. O login (cookie de sessão no banco) não é tocado.

## 5. Segurança

| Requisito | Como |
|---|---|
| Opt-in local, uma vez, revogável | `POST /permission` exige `_strict_local` (P3.2: loopback + Host local + sem cabeçalhos de proxy + Origin==Host + dono do socket é navegador/janela do Órbita), admin e mesma origem. Tailscale/IP **nunca** autorizam. Revogar muda o `epoch` ⇒ tickets, CSRF e esperas pendentes caducam. |
| Autenticação administrativa | Sessão **real** de conta administradora (cookie `auth_sid`). Token legado/`?t=` não instala (`needs_account`). |
| Dispositivo/identidade | A conta + a **sessão** (dispositivo pareado ou login). Revogar o dispositivo em Configurações → Dispositivos derruba também uma espera em curso. |
| Autenticação reforçada | `authorize`: senha digitada **agora** (limitador de tentativas reaproveitado do login) ⇒ ticket HMAC de **uso único, 120 s**, preso a sessão + usuário + versão + SHA256 + computador + `epoch`. |
| Confirmação explícita | O cliente reenvia `confirm_host` e `confirm_version`; o servidor compara com o que ele conhece. |
| CSRF | `X-Orbita-CSRF` = HMAC(segredo, sessão, `epoch`) + mesma origem. |
| Replay / idempotência | Nonce do cliente (≥16 caracteres, 15 min) + `jti` do ticket + `idempotency_key` (24 h): reenvio igual devolve a resposta guardada; mesma chave com pedido diferente ⇒ 409. |
| Concorrência de pedidos | Checar-e-gravar sob lock: 6 pedidos simultâneos ⇒ 1 aceito, 5 recusados. |
| Auditoria | JSONL com ator, sessão (hash curto), computador, versão, decisão. Nunca senha, ticket, token ou cookie. Exibida só no computador (`/audit`). |
| Alvo | O cliente **não envia URL, arquivo, caminho nem comando** (campos extras são ignorados — teste). Origem do instalador: `github.com/mlutegar/orbita/releases/download/…` (regex do atualizador) ou o canal de teste local de builds `-teste`. |
| Escopo | Não há rota para Claude Code, Tailscale, firewall, comandos ou outros programas; essas continuam atrás do gate local estrito do P3.2 (teste de regressão). |
| Sem downgrade/elevação | `is_newer` obrigatório (também dentro de `Updater.install`); o instalador do Windows roda sem administrador, como antes. |

## 6. Compatibilidade por plataforma

| Alvo | Resultado |
|---|---|
| Windows (app instalado) | Fluxo completo implementado; **testado com Http/Popen simulados e no navegador (Chromium desktop e viewport de celular)**. Instalação real **não** executada [N]. |
| macOS Apple Silicon / Intel | Mesmo código (`MAC_SCRIPT` do atualizador, arquitetura do manifesto). **Não testado em Mac** [N]. |
| Linux | Sem atualizador (`unsupported_platform`): o painel informa e não oferece instalar. |
| VPS/Docker | `kind=server`: `check/authorize/install` ⇒ 409 `unsupported`, mensagem “mecanismo diferente (deploy/git)”, **zero download/instalação** (teste). Sem atualização automática da VPS. |
| Código-fonte | `kind=source`: orienta `git pull`. |
| iPhone/Android, Safari/Chrome, PWA, Tailscale, LAN | Interface verificada em Chromium com viewport 390×844 e `display-mode` simulado; o painel identifica o acesso (LAN/Tailscale/PWA). **Safari/iPhone/Android reais: [N]** (roteiro em §10). O mecanismo é HTTP + cookies, sem API específica de navegador além de `caches`/`serviceWorker` com `try/catch`. |

## 7. Recuperação de falhas

| Falha | Comportamento |
|---|---|
| Download interrompido / tempo esgotado | Etapa falha (timeout 900 s), gate descongela, versão atual segue, estado `failed`; tentar de novo gera novo pedido. |
| Assinatura inválida / manifesto adulterado | Revalidação falha antes de baixar: `failed`, **nada baixado** (teste). |
| SHA256/tamanho incorretos | O atualizador apaga o parcial e falha; `failed` + descongela (teste). |
| Instalador incompatível | Sem arquivo para plataforma/arquitetura ⇒ “não há instalador” / sem alvo (teste). |
| Falha do instalador | O auxiliar reabre a versão anterior e grava o motivo; no processo novo `reconcile` ⇒ `failed` com o motivo; dados intactos. |
| Computador offline / celular perdeu a conexão | A espera e a instalação são do servidor; reabrir a página mostra o estado real. |
| Reinicialização incompleta / app não sobe | O celular desiste em 8 min e orienta; no computador vale o procedimento abaixo. |

### Procedimento de recuperação (usuário)
**Windows.** (1) Abra o Órbita pelo menu Iniciar. Se abrir, Configurações → Atualizações mostra o motivo da falha. (2) Se não abrir: veja `%APPDATA%\Orbita\updater.log` e `updates\helper_output.log`. (3) Reinstale por cima: baixe `Orbita-Setup-<versão>.exe` do Release oficial e execute (**não apaga** `%APPDATA%\Orbita`). (4) Para voltar à versão anterior, instale o `.exe` da rc anterior do mesmo Release. Dados: `%APPDATA%\Orbita` (config, banco, sessões, histórico, Telegram, dispositivos) — copie a pasta antes se quiser garantia extra.
**macOS.** (1) Abra `Orbita.app` (Aplicativos). (2) O atualizador troca o app preparando `Orbita.app.new.<pid>` e movendo o atual para `Orbita.app.old.<pid>`; se a troca falhar, ele devolve o anterior. Se sobrar um `Orbita.app.old.<pid>` e o `Orbita.app` não abrir, apague o `Orbita.app` quebrado e renomeie o `.old` para `Orbita.app`. (3) Reinstale pelo `.dmg` da sua arquitetura (arm64 ou Intel). Dados em `~/Library/Application Support/Orbita`.
**Desligar a causa.** No computador: Configurações → Atualizações → desmarcar “Permitir atualização remota…” (revoga na hora).

## 8. Preservação dos dados

O atualizador só grava `orbita_update*.json`, `updates/` e `updater.log`; a P3.3 só acrescenta `orbita_remote_update*.json(l)`. Projetos, abas, sessões, histórico, configurações, autenticação Anthropic, Telegram, Brain Connect, Tailscale Connect, dispositivos pareados e preferências vivem em outros arquivos/banco e **não são lidos nem alterados**. Telegram: o processo antigo encerra por completo antes do novo subir (lock de instância do `lifecycle`) ⇒ um único consumidor; a P3.3 não inicia nem encerra o bot por conta própria. O `offset` do bot fica só em memória e é confirmado ao Telegram no ciclo seguinte do long polling; como a atualização só começa com tudo ocioso, não há update pendente a reentregar [H: não exercitado com Telegram real]. Um 409 de consumidor duplicado já é tratado pelo bot (aviso após 3 conflitos). Prompts: o reconcile **não chama** `run_send` (teste); execuções órfãs viram `unknown` (P1.1) e nunca são reexecutadas.

## 9. Testes

- `test_p3_3_remote_update.py`: **42 testes** — instância, permissão desabilitada/revogada, VPS/Docker, confirmação host/versão, ticket (inválido, expirado, outra sessão, outro SHA, replay), nonce, idempotência/conflito, pedido simultâneo, ignora URL/comando do cliente, execução ativa, estado desconhecido, carência de subida, espera + instalação ao terminar, persistência após fechar navegador/reiniciar, cancelar, revogar permissão/dispositivo na espera, manifesto adulterado, instalador trocado, instalador incompatível, downgrade, falha de instalação, **corrida prompt × instalação (300 rodadas)**, `run_send` recusado/libera o gate, gateway 503, reconcile (sucesso só com a versão do alvo), reconcile sem reexecutar prompts, auditoria sem segredos, rotas (auth, CSRF, origem, conta real, local-only, fluxo completo com senha, limitador, escopo, rotas antigas inalteradas).
- `frontend/src/utils/remoteUpdate.test.mjs`: estados reais, % só no download, reconexão sem falso sucesso, desistência, PWA/cache antigo, identificação do acesso.
- `frontend/e2e/p3-3/check.py` (Playwright, API simulada, nada real é atualizado): **142 verificações OK, 0 falhas** — desktop 1280×900 e celular 390×844, tema claro e escuro: disponível, atividade em andamento (agora bloqueado / quando terminar), senha errada, pedido sem URL/comando, etapas reais (assinatura, download 42 %, integridade, instalação, reinício), **servidor some ⇒ “Reconectando” sem declarar sucesso**, sucesso só com versão confirmada, falha com motivo, remoto desabilitado, VPS, interface em cache (≠ servidor), PWA com cache antigo (limpa caches e recarrega 1×), permissão local (habilitar/revogar), sem rolagem horizontal.
- Suíte completa: **1424 passed, 5 skipped, 5 failed** (baseline 1382/5/5; +42 testes novos; as 5 falhas são as pré-existentes `test_p34`, `test_p35`, `test_queue`, 2× `test_sessions`). Build do frontend (eslint + vite) OK. `node src/utils/remoteUpdate.test.mjs` OK (`bgTasks.test.mjs` já falhava antes, não relacionado).
- Capturas: **52** em `docs/brain/p3-3-prints/` (`01-disponivel` … `15-interface-antiga-em-cache`).
- **Não executado:** instalador real em máquina descartável (o instalador do Windows instala no perfil do usuário: sem VM descartável, não foi rodado) [N]; macOS; iPhone/Android reais; Telegram real; VPS.

## 10. Roteiro de homologação (você executa)

1. **No computador (uma vez):** atualize pela tela local para a rc19 (Configurações → Atualizações → Atualizar). Depois marque “Permitir atualização remota do Órbita por dispositivos autorizados”.
2. **Celular (Tailscale):** abra o endereço do PC, **entre com a conta de administrador** (não só o link com token), vá a Configurações → Atualizações. Confira: nome do computador, versão do servidor = a do PC, interface = servidor.
3. Quando existir a rc20 (ou outra rc nova): Buscar → changelog → “Atualizar quando as execuções terminarem” (com uma aba trabalhando) → feche o navegador → confirme que o computador instalou só depois → reabra o celular: “Atualização concluída” com a versão nova.
4. Teste a revogação: desmarque a permissão no PC e confirme que o celular passa a mostrar “desativada”.
5. Celular em outra rede (4G/Tailscale) e PWA instalada: repita 3.

## 11. Plano de publicação (só com autorização)

1. Revisar o diff (`git status`/`git diff`), rodar suíte + build. 2. Commit local. 3. Ensaio de CI em branch (`ci/rc19-dryrun`, como na rc18). 4. `git push origin master`, `git tag v0.2.0-rc19`, `git push origin v0.2.0-rc19` ⇒ `release.yml` (Windows + 2 .dmg, manifesto assinado). 5. Conferir assinatura/SHA do Release. 6. Atualizar **este PC pela tela local** (a rc18 ainda não tem a atualização remota) e habilitar a permissão. A VPS **não** é tocada (deploy próprio: `deploy-orbita.ps1`, só com autorização).

## 12. Limitações

- A primeira passagem para a rc19 precisa ser **no computador** (a rc18 não tem a rota remota).
- A permissão vale para **qualquer sessão de administrador** com senha confirmada; (SUPERADO NA P3.4: agora há autorização POR APARELHO, veja §P3.4) (revogue o aparelho em Dispositivos, ou desligue a permissão).
- Terminais e tarefas em segundo plano (ex.: servidor de desenvolvimento) **contam como atividade**: o Órbita não os encerra, então a espera só termina quando forem parados.
- “Quando as execuções terminarem” espera um instante **totalmente** ocioso; se a fila de uma aba ocupada se renovar sem parar, a espera continua (pode ser cancelada).
- Um terminal/processo iniciado pelo usuário em aba ociosa também bloqueia; fila de aba ociosa não bloqueia (é preservada; não é reexecutada).
- Instalação real (Windows/macOS), Safari/iPhone/Android, Telegram e Tailscale reais não foram exercitados nesta entrega.
- Se o instalador do Windows for bloqueado (SmartScreen/antivírus), a falha só é conhecida depois do reinício (o auxiliar reabre a versão anterior).
- Canal (Estável/Teste) só se altera no computador.


---

# P3.4 — Homologação, endurecimento e publicação da rc19

## A. Autorização individual de dispositivos
- **Identidade = a sessão de dispositivo pareado** (cookie secreto aleatório do pareamento existente, `user_sessions.kind='device'`). Guardada só como SHA-256; a referência pública é o prefixo de 10 hex. **IP, nome e user-agent são apenas rótulos** (teste: mesmo nome/UA com outra sessão não é autorizado). Não existe segundo sistema de pareamento.
- Autorizar/revogar/listar/“revogar todos” **só no computador** (`/api/update/remote/devices*`, admin + loopback + CSRF + origem). Lista mostra nome, autorizado em, **último uso**. O id da sessão nunca sai do servidor.
- Apagar o aparelho em Dispositivos (fluxo existente) **também remove a autorização** e cancela o pedido dele. Desligar a permissão geral mantém a lista, mas nada vale até religar.
- Um celular só atualiza se: permissão local ligada + aparelho autorizado + sessão real de administrador + senha (ticket de uso único, 120 s) + CSRF + origem.

## B. Revisão de segurança (resultado)
| Item | Situação |
|---|---|
| Transporte da senha/ticket | **Corrigido:** autorizar/instalar só por https, proxy confiável com https, **Tailscale** (100.64.0.0/10, fd7a:115c:a1e0::/48) ou loopback. HTTP puro na rede local é recusado (`insecure_transport`); `X-Forwarded-Proto` forjado é ignorado. |
| Replay/ticket/idempotência/nonce/CSRF | testados (P3.3) e mantidos; limite de falhas de ticket por sessão → 429. |
| Segredos | teste confirma que senha, ticket, segredo do HMAC e id de sessão não aparecem em logs, auditoria nem JSON. |
| Escopo | autorização **não** alcança `/api/claude-runtime/update`, `/api/tailscale/*`, `/api/update/install`, `/api/update/settings` nem comandos (testes). |
| Estado persistido incoerente | **Corrigido:** pedido/operação divergentes (versão, id, epoch, modo, sid) ⇒ cancela e não instala. |
| Sucesso | **Corrigido:** DONE exige versão esperada **e** backend saudável (banco/pasta de dados); senão FAILED. |
| Downgrade | `install()` recusa versão não mais nova. |

## C. UpdateGate em todos os caminhos
`UPDATE_GATE.admit()/release()` envolve: chat (Claude/Codex/Antigravity), shell e terminais, `improve-prompt`, plano de uso, Agent Gateway (runs e tool-results), perguntas `/api/ask*` (semáforo com porta), e o Telegram (usa HTTP local → herda a porta). Congelar é atômico com a consulta de atividade (`try_freeze`); estado desconhecido **nunca** congela. Um teste de inventário falha se surgir um `create_subprocess_*` fora de função classificada. Corrida entre caminhos diferentes testada 200×.

## D. Atualizador local e remoto coordenados
`/api/update/install` (local) passa pelo mesmo coordenador: ocupado ⇒ 409 com confirmação; **desconhecido ⇒ recusa mesmo com “force”**; remoto ativo bloqueia o local e vice-versa; falha descongela; `restarting` é gravado antes de sair. “Force” só do usuário no PC e não interrompe tarefas automaticamente além do próprio fechamento que o usuário confirmou.

## E. Recuperação (testes automatizados)
Download interrompido (parcial removido), app morto durante o download (FAILED no próximo boot, nada instalado), manifesto inválido, hash errado, falha ao reiniciar (descongela), computador reiniciado na espera (versão já = alvo ⇒ DONE e pedido limpo; incoerente ⇒ cancelado), versão disponível mudou na espera (falha sem instalar), dispositivo revogado na espera (cancela), nunca reexecuta prompts.

## F. Interface (§8)
Configurações → Atualizações mostra: computador, versão instalada/disponível, canal, status da autorização do aparelho, execuções ativas, Buscar/Atualizar agora/Quando terminar, **Cancelar atualização agendada**, histórico/resultado e a lista de **Dispositivos autorizados** (no PC). Capturas regeneradas (60 em `p3-3-prints/`: 52 anteriores refeitas + 16–19 novas; hostname fictício `pc-casa`).

## G. Homologação — status HONESTO
- **Feito:** testes automatizados (Python + Node), e2e de interface com API simulada. **Isto não é homologação real.**
- **NÃO feito:** instalação real sobre uma versão existente (sem Inno Setup/VM descartável, e o Órbita em uso não foi tocado), macOS, iPhone/Safari real, Telegram real, Tailscale real. **A instalação remota completa só será homologada com uma atualização legítima futura (rc19→rc20) ou ambiente descartável.**
- Pendência de risco: SmartScreen/antivírus no Windows; PWA antiga em cache no iPhone (a tela avisa e recarrega).

## H. Primeira configuração (rc18 → rc19)
1. No PC: atualize pela tela local (Configurações → Atualizações → Atualizar) para a rc19.
2. Ainda no PC: marque “Permitir atualização remota do Órbita por dispositivos autorizados”.
3. Em Dispositivos, pareie o iPhone (QR) se ainda não estiver; depois em Atualizações → **Dispositivos autorizados → Autorizar** no iPhone.
4. No iPhone (Tailscale ou HTTPS), entre com a **conta de administrador** → Configurações → Atualizações → Buscar atualizações; confira computador, versões, autorização e atividade.
5. Quando houver rc20: “Atualizar quando as execuções terminarem” → senha → pode fechar o navegador.

## I. Rollback
Reinstalar o instalador da rc18 por cima (dados em `%APPDATA%\Orbita` são preservados); desligar a permissão remota no PC revoga tudo na hora.

## J. Testes P3.4
`test_p3_4_remote_update.py` (47) + P3.3 (42) + updater (73) passam; suíte completa 1471 passed / 5 skipped / 5 failed (as mesmas 5 pré-existentes: `test_p34::no_subprocess_call_without_no_window` em `scripts/p63_compare.py`, `test_p35`, `test_queue`, `test_sessions` ×2). E2E 0 falhas.
