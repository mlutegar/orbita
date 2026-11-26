# 🐞 Causa raiz

Voltar ao [[painel]].

## Sintoma
Header mostrava **"Sonnet 4.5"**, mas a sessão rodava outro modelo. A resposta do próprio
modelo sobre sua identidade **não é confiável** — a fonte de verdade é o metadado técnico.

## Causas confirmadas
1. **Header mostrava o modelo CONFIGURADO, não o real.**
   `frontend/src/components/screens/ChatScreen.jsx`:
   ```js
   const currentModelId = (tabProvider === 'claude')
     ? (activeTab?.model || state.claudeModel) : null
   ```
   `state.claudeModel` caía no default global `CLAUDE_MODEL = "claude-sonnet-4-5"`
   (`claude_web.py:18` e `claude_web_config.json`). Daí "Sonnet 4.5".

2. **O backend DESCARTAVA o modelo real.** No evento de init do SDK
   (`SystemMessage`, `subtype == "init"`, `msg.data`) só era lido `session_id`:
   ```python
   if getattr(msg, "subtype", None) == "init":
       set_claude_session_id(key, (msg.data or {}).get("session_id"))
   ```
   O campo `data["model"]` nunca era capturado/persistido/enviado.

3. **"Auto" em Órbita não é modo de modelo** — `autoLevel` é auto-aprovação de permissão.
   Tratamos "Auto" como: aba sem modelo escolhido explicitamente (usa default global).

4. **Custo já estava correto** — vem de `ResultMessage.total_cost_usd` (SDK), calculado
   sobre o modelo real, independente do rótulo do header. Ver [[fonte-de-verdade]].

Próximo: [[fonte-de-verdade]].
