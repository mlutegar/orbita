# Órbita P3 — Tailscale Connect

Base: `v0.2.0-rc16` (`052c494`). Status: **implementado em desenvolvimento; sem commit, deploy ou release.**
Legenda: [C] confirmado (código/teste/doc oficial) · [H] heurística/empírico · [?] não verificado em máquina real.

## 1. Diagnóstico da integração existente [C]
- `cw/netutils.py` já detectava o IP Tailscale (`tailscale ip -4`, caminhos do macOS, varredura de interface) e `build_mobile_links` / `api_mobile_link` / pareamento por QR (`cw/pairing.py`) usam esse IP. Isso era **só leitura de IP**: sem status, sem conexão, sem guia, sem diagnóstico.
- Reaproveitado sem alteração: `tailscale_ip()`, `build_mobile_links`, QR/pareamento, `/api/ping` (rota pública, usada agora como sonda de “Órbita responde”), `nowindow.NOWIN`, `_is_admin_req`, `_same_origin`, `is_server_instance`, `Card/Row` de Configurações.
- O Órbita escuta em `0.0.0.0` (uvicorn): conectar o Tailscale expõe a porta na interface 100.x **se o firewall permitir**; o login/token do Órbita continua obrigatório.

### Três máquinas — nunca confundir
| Quem | Papel | O que o P3 faz |
|---|---|---|
| **Computador local do usuário** (app instalado, navegador em `localhost`) | único lugar onde a CLI do Tailscale é executada | status, conectar, abrir app, ping, diagnóstico |
| **Computador remoto** (outro PC com Órbita) | alvo do acesso | só aparece como par da rede; nada é executado nele |
| **VPS kvm8** (Docker, atrás de Cloudflare Tunnel) | backend de produção | **nunca** executa nem controla Tailscale; o painel mostra só guia. Não foi tocada. |

## 2. Arquitetura
- `cw/tailscale_connect.py` (puro, `run`/`popen` injetáveis) + 6 rotas `/api/tailscale/*` em `claude_web.py` + `TailscaleConnect.jsx` (Configurações → “Tailscale Connect”).
- **Gate** `_ts_gate`: sessão autenticada **e administrador** (`_is_admin_req`); ações (`POST`) exigem ainda `_same_origin` e `_ts_is_local` = cliente em loopback **e** `Host` local **e** `not is_server_instance()`. Navegador remoto/PWA/VPS recebe `403 not_local` nas ações e, em `GET status`, uma visão `unsupported` com guia/links.
- Frontend só mostra o que funciona: sem “Conectar” se conectado/não instalado; sem “Abrir Tailscale” no Linux (não há GUI oficial); sem dispositivos fora do estado conectado.
- Decisão: **cadastrar instância remota do Órbita não foi implementado** — o Órbita não tem registro de instâncias remotas (arquitetura de instância única). O painel copia o endereço `http://IP:porta/` do dispositivo; ver Backlog.

## 3. Comandos usados (lista fechada) [C documentação / H saída]
| Comando | Uso | Observação |
|---|---|---|
| `tailscale version` | versão | |
| `tailscale status --json` | estado, par, dispositivos | doc diz “formato sujeito a mudança”: parser tolerante, lista branca de campos, JSON inválido → “não verificável” |
| `tailscale up` **sem flags** | Conectar (ação do clique) | doc: “sem flags, conecta”. Não usamos `--reset`, `--auth-key`, `--exit-node`, `--ssh`, `--advertise-*`, `--accept-*`, `--login-server`. Ajustes atuais são preservados. Se o Tailscale recusar por flags faltando, o erro é mostrado e o usuário usa o app (não redefinimos). |
| `tailscale ping --c 3 --timeout 5s <ip>` | diagnóstico de 1 dispositivo escolhido | `<ip>` validado: 100.64/10 **e** presente no `status` |
| `open -a Tailscale` / `Program Files\Tailscale\tailscale-ipn.exe` | “Abrir Tailscale” | caminho do `-ipn.exe` é o do instalador [?] |

Não usados: `tailscale ip` (o IP vem do `status`), `down`, `logout`, `set`, `serve`, `funnel`, `ssh`, `switch`, `web`. Teste automático garante que o módulo não contém esses comandos nem `shell=True`.
Fluxo de login: lemos a URL `https://…` da saída do `up` ou `AuthURL` do `status` [H: o formato do texto não é documentado], só aceitamos `https` sem credencial e o usuário abre com um clique. Nenhuma credencial é lida/guardada; chaves `tskey-…` na saída são mascaradas.

## 4. Compatibilidade por plataforma
| Plataforma | Executável | Status/conexão | Abrir app | Real |
|---|---|---|---|---|
| Windows | `%ProgramFiles%\Tailscale\tailscale.exe` (+ x86, PATH). Serviço “Tailscale” [C doc] | CLI | `tailscale-ipn.exe` | [?] não testado em máquina real |
| macOS (App Store e standalone; Intel/Apple Silicon) | `/Applications/Tailscale.app/Contents/MacOS/Tailscale` [C doc], `/usr/local/bin/tailscale`, `/opt/homebrew/bin/tailscale` | CLI | `open -a Tailscale` | [?]; extensão de rede/permissões pedidas pelo app do sistema, não pelo Órbita |
| Linux | `/usr/bin|/usr/sbin|/usr/local/bin/tailscale`, PATH | CLI; sem permissão → orienta `sudo tailscale set --operator=$USER` (**ação do usuário**, doc `--operator`) | — (sem GUI) | [?]; Órbita instalado não é distribuído para Linux (só Docker/código) |
| Navegador / PWA / VPS | — | **sem controle** (guia + links) | — | verificado por teste |
| Android / iPhone | — | só guia + links Play/App Store; sem CLI | — | — |

Estados: não instalado · desconectado · aguardando autenticação (`NeedsLogin`/`NeedsMachineAuth`) · conectando · conectado · serviço indisponível · permissão insuficiente · não verificável · erro · (extra) sem integração local.
Mapeamento de `BackendState` e das mensagens de erro da CLI **não é documentado oficialmente** [H].

## 5. Segurança
Sem execução arbitrária (argv só do módulo; único dado externo = IP validado); sem shell; sem endpoint remoto de controle; sem credenciais; nada de SSH/Funnel/exit node/ACL/DNS/rotas/firewall; VPS e conexões existentes intocadas; `up` só por clique, 1 job por vez, janela de 120 s, cancelável; sonda `probe_orbita` só contacta IP 100.64/10 que consta do `status` (sem SSRF/varredura); leitura/ação restritas ao administrador; log sem URLs/IDs.

## 6. Diagnóstico
Passos: instalado → serviço → conta → conectado → dispositivo na rede → online → ping → Órbita responde (`/api/ping`). Códigos: `not_installed`, `service_unavailable`, `permission_denied`, `needs_auth`, `disconnected`, `peer_unknown`, `peer_offline`, `ping_fail` (rede/ACL), `port_closed` (Órbita não iniciado/porta), `timeout` (firewall), `not_orbita`, `unreachable`. DNS: o painel recomenda usar o IP 100.x. Falha de login do Órbita: o `/api/ping` é público; o login do Órbita é verificado ao abrir o endereço. Nenhuma correção automática.

## 7. Guia para conectar seus computadores
1. Instale o Tailscale (https://tailscale.com/download) no PC a acessar. 2. Entre na conta. 3. Configurações → Tailscale Connect → *Conectar Tailscale* (ou use o app). 4–5. Instale no celular/2º PC e entre na mesma rede. 6. *Copiar endereço de acesso*. 7. O Órbita escuta em todas as interfaces e exige login; **libere a porta no firewall só para a rede Tailscale, manualmente**. 8. Abra o endereço no outro aparelho / *Testar* o dispositivo. 9. *Diagnosticar conexão*. O PC remoto precisa estar ligado, sem suspender, com Tailscale conectado e Órbita aberto.

## 8. Testes
`test_p3_tailscale.py` — 35 testes (mocks; nenhum conecta/desconecta/altera de verdade): estados, localização, JSON inválido, timeout, permissão, serviço, auth pendente, par offline, plataforma sem CLI, isolamento local×VPS×origem, argv/injeção, `up` sem flags, ausência de comandos perigosos, ping só a par conhecido, SSRF, rotas existentes preservadas. Build do frontend (eslint+vite) OK. Suíte completa: **1239 passed, 5 skipped, 6 failed** — 5 são as falhas pré-existentes (test_p34 por `scripts/p63_compare.py`, test_p35, test_queue, 2× test_sessions); 1 (`test_appwindow::test_activate_existing…`) falha só na suíte completa, passa isolada e não toca o código novo [H: instância do app rodando nesta máquina].
**Não feito:** teste em Windows/macOS/Linux reais com Tailscale real; capturas de tela (e2e visual não executado nesta entrega) — ver §10.

## 9. Limitações
Sem validação com Tailscale real; textos de erro/URL de login e caminho do `tailscale-ipn.exe` são heurísticos; `up` plano pode ser recusado se houver flags não-padrão (usar o app); Tailscale App Store/macOS pode exigir o app aberto/aprovação de extensão; sem registro de instância remota; layout responsivo reaproveita classes `st-*` mas não foi capturado em tela.

## 10. Deploy, rollback, instaladores (a executar só com autorização)
- **Deploy VPS:** não necessário para a função (inerte lá, só mostra guia); se desejado, mesmo fluxo do P2.2 (`deploy-orbita.ps1`, imagem de rollback antes).
- **Rollback:** `git revert` do commit do P3 (rotas aditivas; nenhum dado/migração; nenhum arquivo de estado novo).
- **Instaladores:** nova versão (sugestão `0.2.0-rc17`): atualizar `VERSION`+`CHANGELOG`, rebuild do frontend (`static/` é versionado), tag `v0.2.0-rc17` → `release.yml` (Windows + .dmg). PyInstaller: módulo é import estático de `claude_web`, sem hidden-imports novos. **Antes de publicar:** teste manual em Windows e macOS reais (checklist em §8).

## 11. P3.1 — homologação e ajustes (2026-12-10)
### Máquina real de desenvolvimento (Windows 11) — somente leitura [C]
Tailscale **1.104.5** em `C:\Program Files\Tailscale\` (`tailscale.exe`, `tailscale-ipn.exe`, `tailscaled.exe`), serviço ativo, estado **Running**, dispositivo do usuário
(Windows, IP 100.64.0.10, MagicDNS `*.tail-exemplo.ts.net`), 4 dispositivos na rede (2 iOS, 2 Windows; 1 online). `tailscale version` e `status --json` foram lidos e o
módulo `cw/tailscale_connect` + as rotas reais (`GET status`, `POST diagnose`) interpretaram tudo corretamente (versão, estado, IP, nome, pares, endereço, caminho do app).
**Nenhum** `up`, `down`, `logout`, `set`, `ping` ou alteração foi executado na máquina real; a rede existente não foi tocada.
**Limites:** macOS e Linux reais **não** testados (documentação + mocks); o "Conectar" real (login/`up`) e o `tailscale ping` real não foram exercitados sem autorização específica;
o caminho `tailscale-ipn.exe` existe nesta máquina (confirma a hipótese do Windows).

### Revisão de segurança das 6 rotas `/api/tailscale/*`
| Controle | Resultado |
|---|---|
| Sessão + administrador | todas as rotas (`_ts_gate`); sem login → 403; não admin → `admin_only` |
| CSRF | ações (POST) exigem `Origin == Host` (se houver Origin) **e** local; testado cross-origin → 403 `bad_origin` |
| DNS rebinding / Host | ações só com `Host` ∈ {localhost, 127.0.0.1, ::1}; Host estrangeiro → remoto → 403 `not_local`; leitura vira visão "sem integração local" |
| **Loopback por proxy/túnel (corrigido no P3.1)** | antes: par TCP em loopback + Host local bastava. Agora `_ts_is_local` também exige **nenhum** cabeçalho de proxy/túnel (`X-Forwarded-*`, `Forwarded`, `X-Real-IP`, `Via`, `CF-*`, `True-Client-IP`, `Tailscale-User-*`…) e Origin == Host. `X-Forwarded-Host` já não é confiado. Testado na rota real (via proxy → `unsupported`/`not_local`) |
| Comandos arbitrários | argv fixo no módulo; único dado externo é o IP escolhido, validado (100.64/10) **e** presente no `status` do próprio Tailscale; sem `shell=True`; teste de varredura do código |
| Controle remoto da VPN / VPS | `is_server_instance()` (Docker/`ORBITA_SERVER=1`) nunca é local; acesso por Tailscale (Host 100.x), LAN, PWA ou Cloudflare só vê o guia |
| Porta do diagnóstico | **corrigido:** a porta vinda do cliente é ignorada (sempre a do Órbita) — evitava usar o diagnóstico como varredura de portas de um par |
| Limites | 1 job de conexão por vez (janela de 120 s, cancelável); **novo:** no máximo 1 ping/diagnóstico simultâneo (429 `busy`); timeouts em todos os subprocessos |
| Fora de escopo (não habilitado) | SSH, Funnel, serve, exit node, rotas, ACL, DNS, firewall, `--reset`, `--auth-key`, login-server |

### Conexão e cancelamento [C]
*Conectar* roda `tailscale up` **sem flags** (preserva ajustes atuais); só se o estado for desconectado/aguardando login; já conectado → no-op ("already"). Login pelo
site oficial do Tailscale (URL `https://` extraída da saída, aberta por clique); o Órbita não lê nem grava credenciais (chaves `tskey-` são mascaradas). *Cancelar* só termina o
processo `up` **do próprio Órbita** enquanto ele roda; sem tentativa ativa é no-op (testado: nada é executado) e **nunca** executa `down`/`logout`, então não derruba conexão
estabelecida nem conexões remotas existentes.

### Acesso pelo celular — fluxo e requisitos
1. Órbita aberto no computador (ele escuta em `0.0.0.0:<porta>`, hoje 8765). 2. Configurações → Tailscale Connect → *Conectar* (ou já conectado). 3. Tailscale no celular, mesma conta.
4. No celular abra o endereço copiado (`http://100.x.y.z:8765/` ou o MagicDNS). 5. Entre com o login do Órbita (ou use o QR de pareamento). 6. As sessões do computador aparecem no celular.
Requisitos: **computador ligado, sem suspender, com Tailscale conectado e Órbita em execução**; **firewall do Windows/macOS deve permitir a porta do Órbita para a interface
Tailscale (100.64.0.0/10)** — o Órbita **não abre portas nem altera firewall**: faça isso manualmente (ex.: Windows Defender Firewall → regra de entrada TCP 8765 só para o perfil/rede Tailscale);
o login/token do Órbita continua obrigatório; o tráfego é criptografado pelo Tailscale (o link é `http`, aceitável dentro da rede privada). Nesta máquina o Órbita escuta em `0.0.0.0:8765`.
Teste ponta a ponta com o celular real: **pendente de você** (ver §13).

### Capturas (40) — `docs/brain/p3-prints/`, geradas por `frontend/e2e/p3/check.py` (API mockada; 104 verificações OK)
Desktop (1280) e celular (390), tema claro e escuro: conectado+dispositivos+copiar, diagnóstico OK e com falha, guia, desconectado, autenticação pendente (+cancelar),
erro ao conectar, não instalado, serviço indisponível e acesso remoto sem integração local. A revisão visual achou um defeito (fundo verde sólido no aviso "Conectando…" no tema
claro, por colisão com a classe global `.ok`); corrigido em `index.css` (`.st-msg.ok`) e recapturado.

## 12. Compatibilidade real por plataforma
| Plataforma | Estado |
|---|---|
| Windows 11 (esta máquina) | **verificado em leitura** (executável, versão, status, IP, nome, pares); conectar/ping reais não exercitados |
| macOS (Intel/Apple Silicon) | **não testado** (caminhos pela documentação oficial; `open -a Tailscale`) |
| Linux | **não testado**; sem GUI oficial; pode exigir `sudo tailscale set --operator=$USER` (ação do usuário) |
| Navegador/PWA/VPS | verificado por teste e por rota real: só guia |
| Android/iPhone | só guia e links das lojas |

## 13. Pendências de homologação (dependem de você)
1. Em Windows real: *Conectar* a partir de "desconectado" (exige desconectar antes — **não feito aqui**, só você decide) e confirmar o login pelo site oficial; *Abrir Tailscale*; *Testar* um dispositivo online.
2. Celular: abrir `http://100.64.0.10:8765/` com o Tailscale do iPhone (o dispositivo `localhost` iOS 100.64.0.20 está online) — se não responder, liberar a porta no firewall.
3. macOS real (instalador .dmg + Tailscale App Store e standalone).
4. Telegram: roteiro de §9 do `P1C1_TELEGRAM_COMMAND_ROUTING.md`.

## 14. P3.2 — fechamento de segurança, publicação e homologação assistida
### Falha bloqueante encontrada e corrigida antes da publicação
A checagem do P3.1 (loopback + Host local + **ausência** de cabeçalhos de proxy) não prova nada quando existe um intermediário local que **remove/reescreve** cabeçalhos
(nginx/caddy com `proxy_set_header` limpo, `cloudflared --http-host-header localhost`, `ssh -R`, ngrok…): a conexão chega de 127.0.0.1 com Host `localhost`. Além disso,
`POST /api/claude-runtime/update` (atualiza o Claude Code do PC) usava só `_is_local_request` (par em loopback).
**Correção:** novo `cw/local_proof.py` + `_strict_local` em `claude_web.py`, usado nas 5 ações do Tailscale **e** na atualização do Claude Code. Além de loopback, Host local, ausência de
cabeçalhos de proxy e Origin==Host, agora exige **prova do dono do socket**: o processo que abriu a porta de origem da conexão loopback (Windows: `netstat -ano` + `tasklist`; macOS/Linux:
`lsof`; sem shell, argv fixo, timeout 6 s) deve ser navegador conhecido (Chrome, Edge, Firefox, Brave, Opera, Vivaldi, Arc, Safari/WebKit), a janela do Órbita (WebView2/`Orbita`) ou o próprio
processo do servidor. Processo desconhecido, comando indisponível ou saída inesperada ⇒ **não é local** (falha fechada). Verificado nesta máquina: Edge real → permitido; outro processo
(`python.exe` simulando proxy) → negado. Testes: `test_p3_tailscale.py` (proxy que limpa cabeçalhos, processo `cloudflared`/desconhecido, parsers) e `test_p1_1_runtime.py` (atualização do Claude Code via proxy/Host público/processo não provado).
**Limites assumidos:** (1) navegadores/WebViews fora da lista (ex.: apps Electron) são recusados — o painel mostra o guia e a ação deve ser feita no app oficial do Órbita ou em um navegador comum; (2) um processo malicioso local que se
faça passar pelo nome de um navegador não é barrado (ameaça fora do escopo: já executa como o usuário); (3) leitura (`GET status`) continua disponível a qualquer admin autenticado, mas sem ações; (4) macOS/Linux dependem de `lsof` (presente no macOS por padrão).
Sem a prova local, nenhuma interface remota (celular, Tailscale, LAN, Cloudflare, proxy) controla o Tailscale nem atualiza o Claude Code; só leem o guia.

### Dados privados
Repositório público: mocks, capturas e documentos usam IPs/domínios fictícios (`100.64.0.x`, `tail-exemplo.ts.net`); a rede tailnet, nomes de máquinas e IPs reais do usuário **não** constam de commits, capturas nem pacote.

## 15. Roteiro de homologação — Tailscale e iPhone (você executa; nada é automático)
Pré-requisito: Órbita **rc18** instalado e aberto neste PC (Windows), Tailscale conectado (já está) e Tailscale no iPhone conectado à mesma conta.
1. **Configurações → Tailscale Connect.** Deve mostrar *Conectado*, a versão, o nome e o IP Tailscale do PC e a lista de dispositivos (o iPhone online com ponto verde).
2. **Verificar status** → o horário de "Última verificação" muda. **Copiar endereço de acesso** → botão muda para "Copiado"; cole em algum lugar: `http://100.x.y.z:8765/`.
3. **Diagnosticar conexão** e **Testar** no iPhone → todos os passos verdes; se algum ficar vermelho, a ajuda aparece embaixo (não altera nada).
4. **iPhone:** abra o app Tailscale (deve estar *Connected*), depois o Safari e cole o endereço copiado. Entre com seu login do Órbita.
   - Se a página **não abrir** (timeout): é o firewall do Windows. Liberação restrita à rede Tailscale, em PowerShell **como administrador**, executada por você:
     `New-NetFirewallRule -DisplayName "Orbita via Tailscale" -Direction Inbound -Protocol TCP -LocalPort 8765 -RemoteAddress 100.64.0.0/10 -Action Allow`
     (só aceita origens do intervalo Tailscale; para restringir a **um** aparelho troque `-RemoteAddress` pelo IP do iPhone, ex. `100.x.y.z`; para desfazer: `Remove-NetFirewallRule -DisplayName "Orbita via Tailscale"`). Confira a porta real em Configurações. O Órbita não faz isso por você.
5. **Prompt sintético pelo celular:** abra uma aba do projeto descartável e envie: `Responda apenas: OK-iphone. Não altere nenhum arquivo.` → deve chegar a resposta.
6. **Continuidade:** no PC, a mesma aba mostra a mensagem e a resposta enviadas pelo iPhone; envie outra no PC (`Responda apenas: OK-pc.`) e veja no iPhone.
7. **Segurança (opcional):** no iPhone, em Configurações → Tailscale Connect, os botões de controle **não** aparecem (só guia) — isso confirma que o celular não controla o Tailscale do PC.
Marque "homologado" só depois de executar os itens 1–6; até lá o estado é **não homologado em dispositivo real**.

## 16. Rollback para a rc17
Dados: a rc18 **não migra nem cria** bancos/arquivos novos; só acrescenta campos opcionais — `aliases` em `orbita_telegram.json` e campos de rascunho (`route`, `final`, `final_fp`…) em `orbita_telegram_compose.json` — que a rc17 ignora. Voltar é compatível. Antes: copie a pasta de dados
(`%APPDATA%\Orbita` ou `~/Library/Application Support/Orbita`) por segurança (cópia, nunca apagar). Passos: feche o Órbita (Sair na bandeja) → desinstale a rc18 (sem remover dados) → instale `Orbita-Setup-0.2.0-rc17.exe` (Release v0.2.0-rc17) → abra. O atualizador oferecerá a rc18 de novo (adie com "Depois" ou desative a busca automática).
Uma release publicada nunca é reescrita: correção = novo commit + `v0.2.0-rc19`; tags publicadas não são movidas.
