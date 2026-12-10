# Claude + Codex Web 🌐📱 — controlar os agentes do PC pelo celular

O PC roda um servidor; o celular abre um endereço no navegador e controla o
Claude Code ou Codex (projetos, chat, aprovar/negar, prompts) — igual ao app,
mas via web. Cada aba guarda separadamente a sessão dos dois agentes.

## Alternar entre Claude e Codex

1. No PC, deixe os dois CLIs autenticados (`claude` e `codex login`).
2. Abra uma aba de projeto normalmente.
3. No cabeçalho do chat, toque em **◆ Claude** ou **◉ Codex** para trocar.

A troca vale somente para aquela aba. Ao voltar ao agente anterior, a sessão
nativa dele é retomada; o contexto visual recente também é compartilhado na
primeira mensagem depois da troca. Não é preciso encerrar nem substituir um pelo
outro.

Na primeira instalação (ou depois de atualizar as dependências), rode:

```bash
pip install -r requirements.txt
codex login
```

## Ligar no Mac
Não precisa fazer nada: o serviço **`com.mlute.orbita`** (LaunchAgent) sobe o
servidor sozinho quando o Mac liga e o reinicia se ele cair.

Comandos, se precisar mexer:
```bash
launchctl kickstart -k gui/$(id -u)/com.mlute.orbita   # reiniciar (pegar código novo)
launchctl bootout   gui/$(id -u)/com.mlute.orbita      # parar
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.mlute.orbita.plist   # subir
```

Pra rodar na mão (modo dev, recarrega ao salvar o `.py`), pare o serviço antes —
senão a porta 8765 fica ocupada:
```bash
launchctl bootout gui/$(id -u)/com.mlute.orbita
cd ~/orbita && .venv/bin/python claude_web.py --reload
```

> No Windows é o `Claude Web.bat` (duplo-clique, deixa a janela preta aberta).

## Seu endereço (FIXO) pra usar na RUA
```
http://100.92.34.20:8765/?t=<seu-token>
```
Salve isso nos **favoritos do celular**. (O `?t=...` é a senha; sem ela ninguém entra.)

> Em casa, no mesmo Wi-Fi, também funciona o endereço `192.168.x.x:8765/...`.
> O endereço `100.x` (Tailscale) funciona de qualquer lugar.
> Os endereços atuais ficam salvos em `claude_web_url.txt`.

## Login (e-mail + senha)
Além do token `?t=` (atalho rápido do PC), o Órbita tem **login de verdade** com
e-mail e senha, guardado num PostgreSQL. Útil pra acessar do celular sem expor o
token na URL.

**Ligar o login (uma vez):**
1. Suba o banco: `docker compose up -d db` (confira com `docker compose ps` — tem
   que ficar `healthy`). O `.env` já aponta pra ele (`DATABASE_URL=...localhost:5432`).
2. Reinicie o Órbita. No log deve aparecer `✅ Banco de dados PostgreSQL conectado.`
3. Abra a UI **sem** `?t=`. Vai aparecer a tela de login. No **primeiro acesso**,
   clique em "Criar conta" e registre seu usuário admin (senha ≥ 8 caracteres).
   Depois o registro fica desativado — só login.

**Usar:** a sessão fica guardada num cookie por 30 dias. Pra sair, use ☰ → Conta → **Sair**.

> O token `?t=<seu-token>` (definido em `CLAUDE_WEB_TOKEN`; sem a variável, o app gera um
> aleatório e o guarda em `claude_web_token.txt` no data dir) continua funcionando como acesso rápido do PC, mesmo
> com o login ligado. Se o Postgres não estiver no ar, o Órbita cai no modo
> só-token automaticamente (sem tela de login).

## Configurar o celular (uma vez só) — Tailscale
O Tailscale já está instalado e ligado no Mac (IP `100.92.34.20`). No celular:
1. Instale o app **Tailscale** (Play Store / App Store).
2. **Entre com a mesma conta** que está logada no Mac.
3. Deixe o Tailscale **ligado** (conectado).
4. Abra o endereço acima no navegador. Pronto — funciona de qualquer rede (4G/5G/Wi-Fi).

## Não deixar o Mac dormir
Se o Mac dormir, o servidor some da rede e o celular não conecta. O serviço
**`com.mlute.orbita.caffeinate`** (roda `caffeinate -s`) segura isso — mas só
**na tomada**; na bateria o Mac dorme normal, pra não descarregar.

⚠️ **Fechar a tampa faz o MacBook dormir de qualquer jeito** — nem o
`caffeinate` nem o `pmset` impedem. Deixe a **tampa aberta**. A tela apaga
sozinha, e isso não derruba o servidor.

```bash
launchctl bootout   gui/$(id -u)/com.mlute.orbita.caffeinate   # deixar dormir de novo
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.mlute.orbita.caffeinate.plist
pmset -g assertions | grep caffeinate                          # conferir se está ativo
```

## Dia a dia
- Antes de sair de casa: deixe o Mac **na tomada, tampa aberta** (o serviço
  sobe sozinho).
- Na rua: Tailscale ligado no celular → abra o favorito.
- Quando o Claude pedir pra rodar algo, toque **✓ APROVAR** ou **✗ NEGAR**.
- Se o Claude subir um servidor (`localhost`), aparece **🌐 Abrir site** já
  apontando pro IP certo do Mac.

## Segurança
- Só seus aparelhos no Tailscale enxergam o servidor, e ainda tem o token na URL.
- Quer trocar a senha? Edite `TOKEN` no topo de `claude_web.py` (a URL muda junto).

## Problemas
- "Não abre na rua": confira se o Tailscale está **ligado** no celular E no Mac,
  e se o servidor está no ar (`curl -sI http://127.0.0.1:8765/`).
- Logs em `claude_web.log` (app) e `launchagent.log` (serviço), na mesma pasta.

### Suporte: mensagem não executa / "Claude Code desatualizado" (Órbita P1.1)
1. Abra a aba → faixa de estado acima do campo (Enviando, Na fila, Em execução, Falha, Resultado desconhecido...).
2. Em falha/desconhecido: **Recuperar sessão** (mostra o estado real; nada é reenviado sozinho).
3. Configurações → Diagnóstico → **Motor Claude** mostra qual Claude Code está em uso e a compatibilidade por modelo.
4. Para pedir ajuda: **Copiar diagnóstico da sessão** (sem conversa, tokens ou arquivos). Guia completo em `docs/brain/P1_1_CLAUDE_RUNTIME_RECOVERY.md`.
