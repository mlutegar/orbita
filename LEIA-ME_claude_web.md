# Claude Web 🌐📱 — controlar o Claude do PC pelo navegador do celular

O PC roda um servidor; o celular abre um endereço no navegador e controla o
Claude (projetos, chat, aprovar/negar, prompts) — igual ao app, mas via web.

## Ligar no PC
Dê duplo-clique em **`Claude Web.bat`**. A janela preta mostra os endereços.
**Deixe essa janela aberta** enquanto estiver usando pelo celular.

## Seu endereço (FIXO) pra usar na RUA
```
http://100.118.191.64:8765/?t=mlute-7q2x9k
```
Salve isso nos **favoritos do celular**. (O `?t=...` é a senha; sem ela ninguém entra.)

> Em casa, no mesmo Wi-Fi, também funciona o endereço `192.168.x.x:8765/...`
> que aparece na janela preta. O endereço `100.x` (Tailscale) funciona de qualquer lugar.

## Configurar o celular (uma vez só) — Tailscale
O Tailscale já está instalado e ligado no PC (IP `100.118.191.64`). No celular:
1. Instale o app **Tailscale** (Play Store / App Store).
2. **Entre com a mesma conta** que está logada no PC.
3. Deixe o Tailscale **ligado** (conectado).
4. Abra o endereço acima no navegador. Pronto — funciona de qualquer rede (4G/5G/Wi-Fi).

## Dia a dia
- Antes de sair de casa: ligue o PC e abra o **`Claude Web.bat`** (deixe rodando).
- Na rua: Tailscale ligado no celular → abra o favorito.
- Quando o Claude pedir pra rodar algo, toque **✓ APROVAR** ou **✗ NEGAR**.
- Se o Claude subir um servidor (`localhost`), aparece **🌐 Abrir site** já
  apontando pro IP certo do PC.

## Segurança
- Só seus aparelhos no Tailscale enxergam o servidor, e ainda tem o token na URL.
- Quer trocar a senha? Edite `TOKEN` no topo de `claude_web.py` (a URL muda junto).

## Problemas
- "Não abre na rua": confira se o Tailscale está **ligado** no celular E no PC,
  e se a janela preta (servidor) está **aberta** no PC.
- Logs em `claude_web.log` na mesma pasta.
