# P10.1.13.5 — HTTPS privado e microfone remoto

## Causa comprovada
O navegador só libera `getUserMedia` em **contexto seguro** (HTTPS ou localhost). O celular acessa o Órbita por
`http://<IP ou nome Tailscale>:8765`, que **não** é seguro: `isSecureContext === false`, `navigator.mediaDevices` fica indefinido
e o botão de ditado só podia oferecer o upload de arquivo (P10.1.13). Verificado com Chromium real (host fora de localhost, sem simular nada).

## Estado real encontrado neste PC (somente leitura, nada foi alterado)
- Tailscale 1.104.5, MagicDNS ligado (sufixo `tailf4225c.ts.net`), certificados HTTPS disponíveis (`CertDomains` contém o nome da máquina).
- Órbita desktop escuta em `0.0.0.0:8765` (HTTP).
- **Serve já em uso** na 443 (tailnet only), com rotas **de outros sistemas**: `/ → 127.0.0.1:8080` e `/api → 127.0.0.1:3333/api`.
  Por isso **não se deve usar a 443 nem `tailscale serve reset`**: a proposta usa uma porta HTTPS livre (8443) e deixa a 443 intacta.

## Configuração assistida (o usuário aplica; o Órbita nunca executa `serve`)
```
# 1) backup (guarda a configuração atual do Serve)
tailscale serve status --json > serve-backup.json

# 2) aplicar — privado na tailnet (--bg mantém após fechar o terminal). NÃO use "funnel".
tailscale serve --bg --https=8443 http://127.0.0.1:8765

# 3) conferir (a 443 e as rotas de 8080/3333 devem continuar iguais)
tailscale serve status
```
Endereço resultante: `https://mlutegar.tailf4225c.ts.net:8443/`. Depois disso, no celular, ao tocar no microfone em HTTP aparece
**Abrir em HTTPS (microfone)**; o login precisa ser refeito uma vez nesse endereço (cookies são por host, e o HTTPS usa cookie `Secure`).

**Rollback** (remove só a rota 8443; não toca nas rotas alheias):
```
tailscale serve --https=8443 off
```
Se algo estranho ocorrer, `serve-backup.json` mostra o estado anterior para recriar manualmente.
Pré-requisitos, se faltarem: MagicDNS e "HTTPS Certificates" ligados em https://login.tailscale.com/admin/dns (ação do administrador da tailnet).
Portas HTTPS aceitas pelo Tailscale Serve: 443, 8443 e 10000.

## O que foi implementado
- `cw/https_access.py` (somente leitura): lê `tailscale status --json` e `tailscale serve status --json`; decide `ready` / `needs_serve` /
  `needs_certs` / `unavailable` / `funnel_blocked`; só aceita como destino uma rota `/` que aponte para a porta local do Órbita **em nome da
  própria máquina** (`CertDomains`); rota pública (Funnel) **nunca** vira destino; sugere porta HTTPS livre sem tocar nas existentes.
- `GET /api/https-access` (sessão exigida; comandos sugeridos só para administrador; cache de 20 s; `no-store`). O destino **não** usa o `Host` da requisição.
- Frontend: quando o microfone é bloqueado por contexto inseguro, o aviso mostra o botão **Abrir em HTTPS (microfone)** — link `target=_blank rel=noopener`:
  **nunca redireciona sozinho**, a página/rascunho original ficam intactos, e o link leva só o caminho (sem `?t=`/hash). `httpsTarget()` revalida
  https, host == DNS da máquina, porta == porta do Serve. Sem rota válida: orientação (e o upload de arquivo de áudio continua).
- Erros de captura distintos: `insecure` (HTTP), `denied` (permissão negada), `capture` (sem microfone / em uso / falha) — `data-code` no aviso.
- **Correção de segurança descoberta no caminho:** o Serve entrega a requisição ao backend pelo **loopback**; `_is_local_request` (só IP do par)
  trataria o celular da tailnet como "este PC", liberando operações exclusivas do desktop (ex.: primeiro administrador, instalar/atualizar).
  Agora loopback **com** cabeçalho de proxy (`X-Forwarded-*`, `Tailscale-User-*`, `CF-*` …) **não** é local (`cw/client_ip.PROXY_HEADERS`).
  Sem isso, ligar o Serve seria inseguro. Navegador no próprio PC (sem esses cabeçalhos) segue local.

## Testes
- `test_p10_1_13_5_https.py` (12): decisão, rotas alheias preservadas, Funnel, sem certificados, validação de destino, só leituras, endurecimento do "local", endpoint/admin.
- `frontend/src/utils/voiceUtil.test.mjs` (+2): `voiceErrorCode`, `httpsTarget` (host/porta/usuário/esquema/token).
- E2E real `scripts/p1011135_e2e.py` (Chromium + backend reais; motor de voz FALSO; `GROQ_API_KEY`/`OPENAI_API_KEY` removidas do processo; áudio sintético;
  proxy TLS `scripts/p1011135_tls_proxy.py` imitando o Serve, certificado autoassinado gerado na hora e descartado, escuta só em 127.0.0.1):
  HTTP inseguro real → botão → nova aba HTTPS; Brain e aba normal com microfone concedido; permissão negada; falha de captura; SSE; upload multipart;
  Origin alheio = 403; upload de áudio como fallback; queda/retorno de rede com sessão; estados sem rota/certificado/Funnel/Tailscale parado;
  backend só executou `status` e `serve status`; retorno ao HTTP funcional. **Todas as verificações passaram.**

## Lacunas (declaradas)
- **Não homologado:** iPhone/Safari real, Tailscale/Serve real (nenhum comando de escrita foi executado), certificado Let's Encrypt real, fala humana real.
  O proxy de teste reproduz Host preservado + `X-Forwarded-*` + TLS, mas não é o Serve. **Microfone remoto só será homologado depois do teste no iPhone.**
- Nenhum áudio real foi enviado, nenhuma API paga usada.
- A configuração do Serve na tailnet real **não foi aplicada** (falta autorização); os comandos acima são para o usuário.

## Passos manuais para homologar
1. Rodar o backup e o comando `serve` acima; conferir `tailscale serve status`.
2. No iPhone (Tailscale ligado), abrir `https://mlutegar.tailf4225c.ts.net:8443/`, entrar, abrir o Brain, tocar no microfone e aceitar a permissão do Safari.
3. Repetir numa aba normal; testar também permissão negada (Ajustes › Safari › Microfone) e retorno ao endereço HTTP.

## Publicação (canal Teste)
- Tag `v0.2.0-rc38` (anotada) em `fdc46cc` (master integrada por fast-forward, sem force push). Dry-run oficial prévio no mesmo commit: windows, mac arm64 e mac Intel verdes (run 51675061788); pipeline da tag: run 51679581256, todos os jobs verdes, incluindo `release`.
- Pré-lançamento com `latest.json` + `latest.json.sig`. Assinatura Ed25519 verificada com `cw.updater.verify_signature` (sem exceção); `is_newer(rc38, rc37)` = verdadeiro.
- SHA256 (conferidos contra o manifesto):
  - `Orbita-Setup-0.2.0-rc38.exe` — `d5a16befb5649ffdb47b39cc104052f915f72c44bcd577cd2990b2f3365eb1ba` (28 720 757 B)
  - `Orbita-0.2.0-rc38-arm64.dmg` — `cb1cb26dbde5989c1584db502706157b20bf1c62589036624e3ec1bf3588cb7b`
  - `Orbita-0.2.0-rc38-intel.dmg` — `9aa3c628d0ce56c876469653abda0a991626c9a99475fca5e7a78c16e347fd2c`
- **Não instalado** automaticamente; o app em uso (rc37) segue como está.
- Rollback: reinstalar a rc37 (release `v0.2.0-rc37` mantida). Tags publicadas não são movidas. A rota Serve nunca foi criada pelo Órbita (ver rollback acima).
- Suíte completa: 2034 passaram; falhas: `test_resample_estereo_44k` (ambiente sem `numpy`, sem relação com a mudança) e 2 de `test_p48` (build antigo do front frente ao `VERSION`; passam após `npm run build`, 22/22).
