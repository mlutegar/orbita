# Órbita — Backlog (P0)

Prioridade: A (alta) · M (média) · B (baixa). Itens vindos do levantamento P0; sem compromisso de ordem até o Brain decidir.

## Autenticação Anthropic (P1 declarado)
- A — "Trocar conta" real: logout (`claude auth logout`) + limpar `.anthropic_api_key`/env + reabrir seletor; rota nova e teste.
- A — Unificar o binário: o check da UI e a sessão (SDK) devem usar o **mesmo** CLI/`cli_path`/env; exibir qual caminho e método (OAuth × API key) está efetivamente em uso e avisar quando `ANTHROPIC_API_KEY` sobrepõe o login.
- A — `set-key`: validar a chave de verdade (chamada leve/`auth status`), não assumir sucesso; restringir a admin; `chmod 600`; reiniciar/renovar sessões vivas.
- M — Detecção de sucesso do OAuth sem palavras-chave frágeis; estado de login por usuário/requisição (não globais).
- M — Decidir `--console` × `--claudeai` (assinatura) e deixar claro na UI.
- M — Alerta global quando a autenticação expira/falha durante uma sessão.
- B — Mesma revisão para o painel Codex.

## Qualidade / testes
- A — Corrigir os 5 testes vermelhos (p34 NOWIN em `scripts/p63_compare.py`; p35 desatualizado; queue/sessions dependentes de ordem).
- M — CI rodando `pytest` + `npm run build` (lint) em PR.
- M — Medir cobertura; testes de contrato das rotas `/api/claude-login/*`.

## Arquitetura
- M — Quebrar `claude_web.py` (12,9 mil linhas) em módulos (rotas, IA/sessões, estado, login).
- M — Remover estado global mutável do login/codex.
- B — Migrações de banco versionadas.
- B — Alinhar Node do Dockerfile (20 build × 24 runtime).

## Segurança
- A — Auditar autorização por papel nas rotas perigosas (term, proxy, arquivos, restart/shutdown, set-key).
- B — Garantir que `claude_web_history*/` e `claude_web_attachments/` (locais, não versionados) nunca entrem no git (já ignorados? confirmar `.gitignore`).
- M — Rodar `pip-audit` e `npm audit`.
- M — Substituir token na query string por header/cookie onde possível.

## Produto
- M — Definir status oficial de Codex e Gemini/Antigravity (suportar ou remover).
- B — Atualizar `docs/CONTEXTO_ORBITA.md` (apontar para `docs/brain/`).
- B — Higiene da pasta raiz (logs, .tmp, .bak locais).

---
## Atualização Órbita P1 — status dos itens de autenticação
- ✅ "Trocar conta" real (reautenticação oficial + logout separado, com confirmação e admin).
- ✅ Unificar o binário/ambiente (UI = sessões = gateway = Telegram) e exibir CLI/método/origem; aviso de `ANTHROPIC_API_KEY` ignorada.
- ✅ `set-key` valida de verdade, só admin, preserva a anterior; DPAPI no Windows e 0600 nos demais.
- ✅ Sucesso do login por exit 0 + `auth status`; estado do login encapsulado (uma sessão, dono, timeout).
- ✅ `--console` × `--claudeai`: a UI usa `--claudeai` (assinatura).
- ⏳ Alerta global quando a autenticação expira **durante** uma sessão (não feito).
- ⏳ Mesma revisão para o painel Codex (não feito; `codex-login/*` ainda usa globais e `authed` sem admin).
- ⏳ Rota `/api/ask*` e demais rotas de configuração global (`/api/config`, `restart`…) ainda só checam `authed()` (auditoria §Segurança continua aberta).
### Novos (P2 sugerido)
- A — Homologar com conta real (ver `P1_ANTHROPIC_AUTH.md` §12) e registrar.
- M — Perfil isolado por instância (`CLAUDE_CONFIG_DIR` próprio) com migração opt-in (sem perder `resume`).
- M — Armazenamento seguro Linux/macOS (Secret Service/Keychain via `keyring`) — exige decidir dependência nova.
- M — Reiniciar/avisar abas abertas após trocar de conta.
- M — Persistir o estado do login pendente entre reinícios (hoje cancela e recomeça).
- B — Extrair o restante do estado global de `claude_web.py` (Codex login) para módulo próprio.
- B — Corrigir os 5 testes preexistentes (continuam fora do escopo do P1).

---
## Atualização Órbita P1a
- A — **Autorizar e executar** a chamada de teste do motor do eng-iazan para obter o erro original (`P1A_GATEWAY_AUTH.md` §6); se for token expirado/revogado, renovar (`claude setup-token`) — ação do proprietário.
- A — Deploy do P1a (plano em `P1A_GATEWAY_AUTH.md` §8) após autorização.
- A — **Projeto eng-iazan (outro repositório, não alterado):** trocar `/limit|usage|quota/` por frases específicas e **logar o motivo redigido** do erro do Claude Code.
- M — Decidir se o token do eng-iazan e o login do Órbita são a mesma assinatura (cota compartilhada) e monitorar o consumo.
- M — Telegram: usar `gateway_errors` e parar de repassar trecho de stderr ao chat.
- M — Alerta quando o gateway devolver `auth_invalid`/`session_expired` (hoje só aparece no log).
- B — Documentar o rótulo opcional `X-Orbita-Client` para as integrações identificarem a origem nos logs.

## Pós-P1b
- Decidir autenticação oficial do gateway (assinatura x API key Console) antes do deploy.
- Homologação real do `/run` (1 chamada controlada) e do P22.2 no ERP.
- SSE para `/run` (streaming), UI admin de integrações, métricas de uso por integração, persistência de execuções pendentes.

## Órbita P1c — pendências

- Homologar em sessão real descartável: prompt de 20k/50k/100k caracteres, `.md` real e aviso único no celular.
- Origem exata do "⏹ Interrompido" no incidente não está nos logs (não há `stop_tab` no audit): hipótese é o próprio fluxo de envio concorrente; investigar se a UI web ou o SDK interrompe o turno ao receber `/api/send` durante o trabalho.
- Link direto para a aba no Órbita (hoje o botão abre a raiz do Órbita, sem deep link por aba).
- Mensagens de voz continuam pelo fluxo normal (não entram no modo longo).

## Órbita P2 — pendências e futuro
- **P3 reservado: Tailscale Connect** (acesso/pareamento remoto do Órbita via Tailscale). Não iniciado; não havia registro anterior no backlog.
- Homologação pessoal do Brain Connect (roteiro em `P2_BRAIN_CONNECT.md` §14): conversa real, app instalado, PWA, macOS/Linux, Android/iPhone reais, VPS.
- "Enviar para Brain" por mensagem (hoje: atalho da última resposta + seleção + modal) e importação de prompt vinda do Telegram para o rascunho do Órbita.
- Medir o teto real de caracteres do motor com sessão descartável (ligado ao P1c; Telegram limita a 200 mil, o Brain Connect não impõe teto).
- Reavaliar a Opção A/B se o ChatGPT passar a oferecer embed/app oficial; nunca proxy nem remoção de cabeçalhos.
- Tela de Brain fora do chat; ACL por usuário em projetos (hoje o Brain é restrito ao administrador).
- `test_pairing::test_bandeja_copia_link_de_pareamento` falhou uma vez na suíte completa (rodada de 286 s) e não reproduziu depois; suspeita: timeout de 8 s do `fetch_pair_link` sob carga. Monitorar.

## Pendências pós Órbita P2.2
- Teste pessoal do Brain Connect com a conversa real (roteiro em `P2_BRAIN_CONNECT.md` §14) e do Telegram real (configurar token do bot na VPS).
- Validar em iPhone/Android reais e PWA: janela externa, área de transferência.
- `.md` importado perde a quebra de linha final (por desenho); decidir se preserva.
- Monitorar `test_pairing` (instável uma vez sob carga). Falhas pré-existentes: test_p34, test_p35, test_queue, 2× test_sessions.
- P3 continua reservado para Tailscale Connect (não iniciado).

- **P3 (feito em dev):** Tailscale Connect. Pendentes: teste real Windows/macOS/Linux; capturas e2e responsivas; registro de instâncias remotas do Órbita (exige modelo multi-instância); opção de `tailscale web` no Linux; investigar `up` quando há flags não-padrão.

## Pendências Órbita P1.1
- Confirmar no changelog oficial os mínimos de Sonnet 5.5 / Haiku 5.5 / Fable 5.x (hoje só avisam).
- Validar `check_runtime_package.py` em build real macOS/Windows (detecção do módulo `claude_runtime` no pacote).
- Persistir `RUNS` (estado de execuções) para sobreviver a reinício do Órbita; hoje vira "Resultado desconhecido".
- Teste real de suspensão do computador / troca de aplicativo / queda de SSE (só lógica de reconciliação e backend testados).
- Procedimento da Marina (§10 do documento P1.1) a executar por ela; homologar em Mac real.
- Decidir release corretiva separada (rc16 → rc17/patch) vs. junto das demais funcionalidades.

## Órbita P1c.1 — pendências
- Homologar com bot de teste real (cartão, botões, arquivo .md/.txt com legenda).
- Analisar mensagens longas já na recepção (hoje o cartão aparece ao tocar em Executar prompt).
- Avaliar intenções adicionais (renomear/fechar aba) sob o mesmo cartão de confirmação.

## Órbita P3.1 — pendências
- Homologação manual: Conectar real no Windows, celular via Tailscale (firewall), macOS real, Telegram real com prompt sintético (roteiros nos docs P3 §13 e P1C1 §9).
- Atualizar o ambiente de CI/e2e para rodar `frontend/e2e/p3/check.py`.
- Corrigir as 5 falhas pré-existentes (`test_p34`, `test_p35`, `test_queue`, 2× `test_sessions`) e a intermitência de `test_appwindow` com o app aberto.
- Opcional: tom neutro (não vermelho) para o aviso "acesso sem integração local".
- Publicação da rc18: ver plano em `ORBITA_PROMPT_CONTROL.md`.

## Órbita P3.2 — pendências
- Homologação real: roteiro do Telegram (P1C1 §10) e do iPhone/Tailscale (P3 §15).
- Ampliar a lista de navegadores/WebViews reconhecidos em `cw/local_proof.py` conforme relatos (apps Electron e navegadores raros são recusados por segurança).
- Avaliar mover o guia de firewall para dentro do painel (hoje só no documento).
- Avaliar assinatura/notarização do app macOS (fora do escopo).

## Órbita P3.3 — pendências
- Homologação real da atualização remota: Windows instalado (rc19 → rc20), macOS arm64/Intel, iPhone/Safari/PWA, Android/Chrome, Tailscale e rede local (roteiro em `P3_3_REMOTE_UPDATE.md` §10).
- Descobrir de qual instância veio a “rc16” do celular (painel novo: host + versão do servidor).
- Instalador real em máquina/VM descartável (Windows e macOS) para validar `restarting → done` ponta a ponta.
- Autorização **por dispositivo** (hoje: qualquer sessão de administrador com senha confirmada; revogar o dispositivo ou a permissão corta).
- Opcional: política para terminais/dev servers que bloqueiam a espera (hoje contam como atividade e nunca são encerrados).
- Atualização da VPS segue **fora de escopo** (deploy próprio) — avaliar em prompt separado.
- Atualizar `ci` para rodar `frontend/e2e/p3-3/check.py`.

## Órbita P3.4 — pendências
- Homologar a instalação remota real (rc19 → rc20 legítima ou VM/perfil descartável), macOS arm64/Intel, iPhone/Safari, Telegram e Tailscale reais.
- Corrigir as 5 falhas pré-existentes (`test_p34` em `scripts/p63_compare.py`, `test_p35`, `test_queue`, `test_sessions` ×2).
- P4 não iniciado.

## Órbita P1.2 — itens abertos
- Validar encerramento forçado/tokens de início em macOS e Linux com sessões reais.
- Registrar em disco (JSONL sanitizado) o último evento/execução por aba para que o próximo incidente seja diagnosticável mesmo após reinício.
- Encerramento forçado para sessões Codex/Antigravity.
- Amostragem de filhos por evento de ferramenta (hoje a cada 15 s) para registrar órfãos de vida curta.
- Corrigir falhas pré-existentes: `test_p34` (`scripts/p63_compare.py` sem NOWIN), `test_p35`, `test_queue`, `test_sessions`, `bgTasks.test.mjs`.

## Órbita P1.2.1 — itens abertos
- Homologação real do encerramento forçado e da instalação remota (P3.4) com sessão e aparelho reais.
- Encerramento forçado seguro para Codex/Antigravity (hoje indisponível por desenho).
- macOS: eliminar a janela residual entre conferir o token e o SIGKILL (sem `pidfd`).
- Corrigir as 5 falhas pré-existentes (`test_p34` em `scripts/p63_compare.py`, `test_p35`, `test_queue`, 2× `test_sessions`).
- Já resolvido no P1.2.1: diário persistente da execução (item do P1.2) e as 2 falhas de `bgTasks.test.mjs`.

## Órbita P1.3 — itens abertos
- Homologar a rc21 no computador de casa (Tailscale real, várias sessões) e só então fechar o incidente.
- `/api/ports/detect` ainda usa PowerShell (≈0,5–1 s em thread): trocar por leitura direta da linha de comando só dos PIDs em escuta.
- Fechar aba leva ≈0,7 s (encerramento do CLI): poderia ser fechado na hora e encerrado em segundo plano.
- Frontend: medir renderização (React Profiler) com 20 abas; `AppContext` é um estado global único. Sem otimização especulativa feita.
- Corrigir as 5 falhas preexistentes e os testes `test_p44`/`test_p45` no Windows.

## Órbita P1.4 — itens abertos
- Homologar em macOS (Apple Silicon e Intel), Linux (se vier janela nativa), vários monitores e DPIs reais; Cmd+N e o ciclo "fechar janela / Dock" no Cocoa.
- Compartilhar **uma só conexão SSE** entre janelas (Web Locks para eleger a janela líder + BroadcastChannel) para tirar o teto de 5 janelas e reduzir `hello`s; exige endpoint de `hello` sob demanda.
- Handles: ~20 por abrir/fechar janela (vem do pywebview); avaliar reaproveitar janelas escondidas.
- Janelas encobertas têm timers estrangulados pelo sistema: a reconexão SSE de uma janela escondida atrás de outra pode demorar até ~1 min (comportamento do navegador; mesmo para abas).
- Título da janela do SO com o nome da conversa e atalho para alternar janelas (Ctrl+`).
- "Copiar link da conversa" (não existia): só com link sem token (ex.: deep link `orbita://`).
- Testar atualização real (instalador) com várias janelas abertas e restauração ligada.

## Órbita P10.1 — itens abertos / próximos
- Homologar o Brain com o Claude real (conta do proprietário) e com um repositório GitHub privado real.
- **P10.2:** múltiplas bases por escopo com permissões, aprovação/revisão de conhecimento (PR), conflitos Git assistidos, backup agendado, sincronização corporativa.
- **P10.3:** enviar prompts às sessões de execução, retorno automático de relatórios, atualização do controle.
- **P10.4:** outros motores (Codex com sandbox somente-leitura verificado), troca de provedor, importação avançada de contexto.
- Anexos do Brain; FTS5/embeddings; streaming da resposta; atualização em tempo real entre janelas; soak do Brain; teste em celular/Tailscale reais.

## Órbita P10.1.1 — itens abertos / próximos
- Homologar com **compactação real** do Claude Code e com **limite de uso real**; troca de conta real.
- Compactação própria assistida (hoje: detecção + checkpoint do usuário); política automática de checkpoint (ex.: a cada N mensagens) com aprovação.
- Rascunho compartilhado entre janelas (hoje por janela/navegador); indicador de "outra janela está digitando".
- Publicação de memória aprovada em `MEMORY.md` da base (hoje: checkpoints e prompts publicáveis); índice incremental por inotify/watch (hoje: leitura por mtime a cada mensagem).
- Pendências herdadas: macOS/Linux, Tailscale/Telegram reais, atualização real, GitHub real, celular físico.
- `test_p35::test_duplicar_nunca_fecha_a_aba_original` e `test_sessions::test_provider_for_key_e_independente_por_aba` (falhas históricas fora do escopo do Brain).

## Pendências após P10.1.2
- A — Homologar o Brain com o Claude real após o merge (compactação, limite de uso, troca de conta).
- M — Incluir bases/associações (com remapeamento de caminhos) no backup criptografado.
- M — Validar assinatura do `latest.json`/updater num Release real da rc22 e macOS em máquina real.
- B — Investigar `test_pairing` intermitente sob carga.
- P10.2 (colaboração corporativa), P10.3 (orquestração), P10.4 (vários motores), P11, P12: fora de escopo.
- A — Homologação pessoal da rc22 (checklist em `P10_1_3_RC22_RELEASE.md`): Windows instalado, macOS, monitores, celular, Tailscale, Telegram, atualização com sessões ativas, Adapt Brain corporativo, compactação real, outro computador.

## Pendências após P10.1.4
- A — Homologar com GitHub real: autenticação, primeiro push, conflito real com colaborador, proposta do Claude real.
- M — Backup/portabilidade das bases e associações com remapeamento de caminhos no assistente.
- M — Criar repositório no GitHub pelo assistente (hoje só conecta um repositório vazio já criado, por segurança).
- B — Seletor de pasta no acesso remoto (celular/Tailscale).

## Roteiro futuro (preservado)
- P10.2 Colaboração corporativa · P10.3 Orquestração automática · P10.4 Múltiplos motores.
- P11 Remoção do NTFY; notificações exclusivamente de conclusão da execução.
- P12 Organização visual dos projetos, indicadores discretos, menu contextual de nova aba (agrupamento por projeto já antecipado no P10.1.4).
- P13 Visualizador integrado de arquivos e pastas clicáveis nas conversas, com acesso autorizado pelo celular/Tailscale.
- Backlog P10.1.5: botão "cancelar sincronização" na interface; homologação com GitHub real, macOS real e conflito real.

## Pendências após P10.1.6 (anexos do Brain)
- A — Homologar no Claude real DOCX/XLSX/PPTX/BMP e um PDF grande (≥10 MB), e usar anexos reais do dia a dia (a P10.1.6 só usou arquivos sintéticos).
- A — Testar no celular físico/Tailscale real (galeria, captura de tela, câmera) e em macOS/Linux reais.
- M — OCR/extração local de PDF e imagens (hoje a leitura é do modelo; sem busca por conteúdo nesses arquivos); conversão HEIC segura (`pillow-heif`).
- M — Visualizador de PDF integrado (reaproveitar `PdfViewer` depois do P13) e resumo rastreável persistido por anexo (hoje só propostas do modelo).
- M — Reenvio automático de imagens/PDFs antigos após perda de sessão (hoje só por pedido/referência inequívoca).
- B — Opção de versionar anexos compartilhados (hoje o `.gitignore` do modelo ignora `attachments/`); limpeza de anexos antigos por idade; exclusão de anexos já enviados.
- Preservado: P10.2, P10.3, P10.4, P11, P12, P13.

## Pendências após P10.1.7 (Brain unificado)
- A — Homologar com o Claude Code **real**: "Executar no Claude Code" de ponta a ponta (aba nomeada, relatório de volta) e instruções editadas pelo Obsidian; testar em macOS real e celular físico/Tailscale.
- M — Escolher modelo/ambiente por execução no diálogo; captura estruturada do relatório (hoje, a última resposta da aba, editável); detectar conclusão da aba para sugerir o envio do relatório.
- M — Branch/worktree: o diálogo só mostra o diretório; criação de worktree por prompt (autorizada) fica para o P10.3.
- M — Importar vários projetos de uma vez no cadastro; tela para consultar/mesclar cadastros duplicados com confirmação (hoje só `locate` com recusa de pasta de outro projeto).
- B — Opção de versionar `attachments/` privados (continua não recomendado); instruções por escopo corporativo (P10.2).
- Preservado: P10.2, P10.3, P10.4, P11 (NTFY), P12 (custos/execução/organização visual), P13 (visualizador de caminhos).


## P10.1.8 — pendências registradas (não implementadas)
* Observar/classificar o travamento isolado de 8,5 s do laço no soak de 60 min (diagnóstico agora preservado pelo harness).
* `hello` do SSE com ~100 abas abertas (histórico; sem refatoração ampla).
* Modelo/ambiente selecionáveis no diálogo de execução; reconciliação do estado `opened` ambíguo (mensagem possivelmente aceita).
* Teste intermitente `test_p1_2_1::test_force_kill_so_orfaos…` (launcher do venv no Windows) e `test_p3_4…::test_falha_local_descongela` sob carga.
* Continuam fora de escopo: P10.3 (orquestração multiagente), colaboração corporativa, novos motores, remoção do NTFY, notificações, indicadores de custo, P13.


## P10.1.9 — pendências registradas (não implementadas)
* **Homologação real do ZIP** com o Claude (um pacote sintético de contexto) — depende de autorização de interações reais.
* ZIP com **senha** (pedir senha e extrair) e formatos rar/7z/tar/gz — hoje recusados/bloqueados por segurança.
* **OCR local** para PDF/imagens de pacotes (hoje só visão do modelo, sem texto indexado).
* Manifesto paginado e pastas vazias na interface para pacotes de centenas de arquivos; incorporação seletiva (escolher arquivos) em vez de "todos os documentos de texto".
* Verificação em celular físico, macOS e Tailscale reais.
* Soak longo (60+ min) específico de ZIP (só foi medido desempenho curto: `p10-1-9-evidencias/bench.txt`).


## Órbita P10.1.10 — entregue e demandas futuras
Entregue (candidata rc26): memória automática, registro automático de prompts (com versões), instruções em 4 níveis, redesign da conversa. Itens abertos desta entrega: papéis/permissões granulares para o nível corporativo (depende do P10.2); tela de comparação de versões de prompt; extração de memória por segunda passada opcional (hoje só pelo bloco do modelo); homologação com Claude real, celular físico, macOS e Tailscale.

### Demandas futuras registradas (NÃO implementadas no P10.1.10)
* **P10.1.11 — [ENTREGUE na rc27; ver P10_1_11_BRAIN_FILE_ACCESS.md] Consulta seletiva de conhecimento entre projetos:** com autorização explícita por projeto/base, referências de origem em cada trecho usado, orçamento de contexto (limite de caracteres/trechos), busca sob demanda (o Brain pede, o Órbita consulta) e proteção de credenciais (varredura de segredos antes de enviar ao modelo). Hoje o isolamento entre projetos é total e deve continuar sendo o padrão.
* **P10.1.12 — [ENTREGUE na rc29; ver P10_1_12_BRAIN_EXECUTION_LOOP.md] Retorno automático de relatórios ao Brain de origem:** o relatório da execução volta sozinho ao Brain que gerou o prompt (confirmação configurável: sempre perguntar / enviar automaticamente), e acesso ao Brain pelo menu de projetos e pelas abas de execução. Continua valendo: relatório é dado a analisar, não aprova nem gera o próximo prompt sozinho.
* **P10.1.13 — Gravação e transcrição de áudio:** investigar a implementação existente no IAZAN Assistente do ERP (somente leitura; **sem copiar credenciais e sem modificar o ERP**), definir captura no navegador/celular, transcrição, limites e privacidade.
* **P10.1.14 — Brains avulsos:** conversas independentes de projetos, com histórico persistente e associação posterior opcional a um projeto (preservando o histórico e o isolamento).


### Pendências após o P10.1.11
* Papéis/permissões corporativas granulares para consulta entre projetos e pastas extras (P10.2); integração dos metadados de auditoria ao P14 (Analytics, sem dashboard ainda); busca semântica/índice persistente de arquivos grandes; homologação em macOS e celular/Tailscale reais; autorizar consulta entre projetos com um clique a partir da mensagem de bloqueio.

### Pendências após o P10.1.11.1
* Homologar o composer e o teclado virtual em **iPhone/Safari físico** (e via Tailscale) — a validação atual é emulada.
* Investigar a verificação intermitente "ZIP pendente preservado após recarregar" (E2E P10.1.9) e o teste antigo `p1011_e2e` "diretrizes: salvas" (editor global do P10.1.1 não corresponde mais ao seletor; falha também na rc27).
* Capturas adicionais para apresentação: consultar o proprietário.
* Demandas P10.1.12–P10.1.14 preservadas como estavam.

### Pendências após o P10.1.12
* Homologação com motor real (consome interações; precisa de autorização), iPhone/Safari, macOS e Tailscale.
* Paginação própria da saída ao vivo no painel (hoje: 60 eventos recentes; histórico completo na aba técnica).
* Reanálise quando a resposta do Brain a um relatório falha (hoje fica "encaminhado").
* P10.1.13 (áudio), P10.1.14 (Brains avulsos), P10.3, P10.4, P11–P14 preservados.

## Pendências após P10.1.12.1
* `create_prompt` no perfil extremo (1.500 prompts) ainda p99 ≈ 2,8 s; paginação da lista de prompts na interface.
* iPhone/Safari físico, macOS e Tailscale (sem dispositivo disponível).
* Capturas para apresentação só com autorização específica.
* P10.1.13 (áudio), P10.1.14 (Brains avulsos), P10.3, P10.4, P11–P14 preservados.


## Futuro (registrado na rc31)
- **P10.1.13.2** — instalação/gerenciamento guiado do Whisper (Python, torch, modelo) no app instalado. **Não implementado.**
- Worker Whisper persistente (evitar recarregar o modelo a cada ditado).
- `flush_transcripts` fora do event loop (snapshot imutável).
- Virtualização da lista de prompts e histórico de execuções por cursor na interface.

## Registrado na rc32
- **Feito (rc32):** P10.1.17/18, P10.1.19, P10.1.22, P10.1.13.2 (Groq; falta homologar com chave real), P10.1.23.3 (edge-tts).
- **Aberto:** passar `msg_id` também no cancelamento genérico das abas; remover `GROQ_API_KEY` do ambiente herdado por terminais/Claude; teste visual dos modais de anexos; `numpy` e `test_p10_1_4_onboarding` (trava) nos testes; revisão jurídica LGPL.

## Registrado na P10.1.29 (integração consolidada do Brain)
- **P10.1.20.2** — orquestração em backend independente do painel aberto. Hoje o modo automático é disparado pelo frontend e só age com o painel aberto (limitação explícita na UI); não há automação em segundo plano. Reservado, não iniciado.
- **P10.1.15.3** — consulta visual autorizada de evidências (enviar imagem ao modelo, por escopo e com revogação). Reservado, não iniciado.
- **P10.1.28** — backup privado de `MENSAGENS.md` e `orbita_brain/evidence/` (fora do Git); absorve a P10.1.27.2. Reservado, não iniciado.
- **P10.1.26** — estabilidade crítica. Registrado, escopo a definir. **P10.1.25** — backlog preservado (itens acima). Não iniciado.
- **Homologação real pendente:** Groq real, áudio M4A/ffmpeg no app instalado, Claude Code real (continuidade, orquestração, mensagens, evidências).

## Registrado na P10.1.27.3 (v2)
- **Restauração guiada das mensagens** a partir do backup criptografado para a base (hoje a restauração as grava em `backups/restored-mensagens/` para cópia manual, por segurança). Candidato a P10.1.27.4 ou à P10.1.28.
- **P10.1.28** passa a cobrir só `orbita_brain/evidence/` (as mensagens já entram no backup criptografado).
- Lembrete ativo (notificação) de mensagens aguardando há muitos dias; paginação da central para centenas de mensagens; comparação lado a lado de versões do texto.
- Homologação com Claude real e no app instalado (captura automática, “Analisar com o Brain”) segue pendente.

## Registrado na P10.1.25 (parte A)
- **Feito (parte A):** Home, alternador de modo, preferência de abertura, links diretos (`P10_1_25_HOME_MODOS.md`).
- **P10.1.25 parte B — pendente:** comandos naturais e voz (sub-IDs P10.1.25.x preservados, sem renumerar); preferência de abertura sincronizada pelo servidor (hoje por usuário/aparelho); aviso "Claude Code desatualizado" na Home; contagens do Brain sem depender de histórico já carregado; decidir se `?t=` sozinho deve pular a Home. Fora: P10.1.21 (reorganização de projetos), P10.1.16 (perfis).

## Após a rc39
- **P10.1.25 parte B:** comandos naturais e voz; preferência de abertura sincronizada pelo servidor (decisão do usuário: fica para a parte B; `?t=` sozinho continua abrindo a Home).
- **P10.1.30** integrada na rc40.
- Testes: `test_p10_1_4_onboarding.py` leva ~200 s (lento também na master); `scripts/p10112_e2e.py` etapa 6 defasada em relação à central de prompts (usar `p1012024_e2e.py`); instabilidade ocasional em `test_p1_2_1::test_force_kill...` e `test_p3_4::test_falha_local_descongela`.
- CI: o job macOS Intel travou no passo Homebrew na tag rc39 (sem relação com o código); considerar timeout no passo.

- **P10.1.30 (evolução)** — manifesto de modelos assinado junto ao `latest.json` como segunda fonte (hoje a fonte é o `initialize` do CLI instalado); seletor próprio de modelo no Brain; traduzir descrições vindas do CLI. Registrado, não iniciado.


## Pendências P10.1.32 (sugestão de encerramento de sessões)
- **P10.1.32.1 — fechamento automático opcional** (extensão possível, NÃO incluída): modo "Automático" na preferência *Sessões concluídas*, sempre com os mesmos critérios/bloqueios, registro auditável e desfazer; exige decisão explícita do proprietário.
- Mostrar o lote também na **Home** (P10.1.25-A) quando a rc39 estiver na master.
- Carregar as execuções por aba no cliente sem abrir o Brain (faixa dentro da aba após recarregar a página).
- Abas fechadas sem snapshot (vazias) continuam sem registro reabrível: avaliar guardar o vínculo mínimo.

## Pós-P10.1.33
- Teste com Claude real do cenário de aceite (roteiro de 6 passos em `P10_1_33_ESTADO_SESSOES.md`).
- Observar retomada por fora do Órbita (terminal) com mais sinais além do `mtime` da transcrição.
- Reaproveitar a consulta `exec` na Home (P10.1.25-A).
## Registrado na P10.1.34
- **Feito:** diagnóstico seguro de erro interno, "Copiar diagnóstico", degradação de contexto opcional, reinício de sessão do Brain com sugestão (`P10_1_34_BRAIN_ERRO_SESSAO.md`).
- **Pendente:** achar a causa exata do `ValueError` da ocorrência de 25/12 quando ele se repetir (agora o log e o diagnóstico trazem arquivo:linha); homologação com Claude real e no app instalado; opção de reiniciar também a partir do menu da conversa (hoje: aba Sessão e sugestão no topo).

## Registrado na integração rc40
- **Aviso na Home:** levar «N sessões concluídas podem ser fechadas» (P10.1.32) à Home da P10.1.25-A, reutilizando o endpoint existente (sem backend novo) e com E2E. **Não feito na rc40**; hoje só na central de prompts.
- **P10.1.32.1** fechamento automático opcional · **P10.1.35** Enviar ao Brain · **P10.1.36** barra lateral por modo · **P10.1.25 parte B** · **P10.1.20.2** fila com dependências — pendentes.
- **CI:** o job macOS Intel travou de novo no passo Homebrew (dry-run e/ou tag da rc40; reexecutado). Avaliar `timeout-minutes` no passo e cache.
- **Script antigo:** `scripts/p10112_e2e.py` etapa 6 falha também na master pura `c7f0000`; atualizar o roteiro ou aposentá-lo em favor de `p1012024_e2e.py`.
- **Porta/loopback:** homologar no app instalado (janela WebView/bandeja com porta local diferente da pública).
- **Dados sintéticos dos E2E:** o tempo "499523h" nos cartões é do carimbo fictício do harness; considerar fixar o relógio nos scripts.

## Registrado na P10.1.35
- **Feito:** «Enviar ao Brain» na aba (resposta final, mensagem ou trecho), vínculo com a execução, «Resultado recebido» sem vínculo, ajuda de «Recuperar relatório» (`P10_1_35_ENVIAR_AO_BRAIN.md`).
- **Pendente:** teste com Claude real do envio (aba de prompt e aba avulsa); homologar no app instalado e no iPhone/PWA; gravar o histórico da aba com flush mais curto no fim de turno para reduzir a janela perdida numa queda (hoje ~5 s); permitir escolher, no envio sem vínculo, um prompt existente para vincular depois («Vincular a uma execução»); Home: contador de «Resultados recebidos» aguardando confirmação.

## Registrado na P10.1.36
- **Feito (branch):** barra lateral por modo; «N sessões concluídas podem ser fechadas» levado ao Início (pendência do item "Aviso na Home" da rc40 resolvida na branch, ainda não integrada).
- **Pendente:** (a) endpoint agregado de leitura para as pendências do Início (hoje 3 leituras por Brain); (b) múltiplas conversas por Brain, se for desejado ("Nova conversa" real exige backend); (c) evento SSE de mensagens para atualizar a contagem sem depender de entrar no Início; (d) atualizar `scripts/p10*_e2e.py` (usam `nav-brain`/`sb-brain` na barra unificada); (e) homologar no app instalado, iPhone/PWA e com teclado virtual real; (f) o Tailwind lê `frontend/e2e/**` e emite avisos de CSS no build (excluir com `@source not`).

## Registrado na integração rc41
- **Sugestão de fechar após Retomar + Enviar ao Brain:** `attach_tab_report` mantém o `finished_at` da interrupção e a reabertura da sessão conta como atividade posterior (`activity_after`), então a sessão não é sugerida para fechar. Avaliar usar o horário do envio como `finished_at` ao concluir por relatório da aba.
- **E2E antigos `p101…p1019`:** só o caminho de navegação foi ajustado (rc41); `p101111_e2e.py` verifica a navegação lateral removida e deve ser reescrito/aposentado. `p10112_e2e.py` (FAIL «Processo concluído» + etapa 6) já falhava na rc40.
- **Pendente:** clique real em «Enviar ao Brain» contra servidor real (UI), homologação no app instalado e iPhone/PWA.

## Registrado na integração rc42
- **P10.1.38 publicado na rc42** (ordenação da barra do Brain). Limitação: o «Recentes» usa a última atividade da conversa (`conversations.updated_at`); Brain sem conversa fica por último.
- **Flaky conhecido:** `test_p10_1_12_2_performance.py::test_consulta_de_modelos_nao_trava_o_event_loop` falha sob carga da suíte completa e passa isolado.
- **Pendente:** homologação no app instalado e iPhone/PWA.

## Registrado na integração rc44
- **P10.1.43, P10.1.44 e P10.1.46 publicados na rc44.**
- **Pendente:** suíte completa, botão Ouvir nas abas, homologação no app instalado e iPhone/PWA.
