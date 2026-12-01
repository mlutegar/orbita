import React from 'react'

/**
 * Aviso quando o modelo da aba não está disponível (aposentado ou sem acesso na conta).
 * ev: { model, model_name, default_model, default_name, on_open, can_resend, text }
 */
export default function ModelUnavailableCard({ ev, busy, onSwitchDefault, onChoose, onDismiss }) {
  if (!ev) return null
  return (
    <div role="alert" data-testid="model-unavailable" className="model-unavail">
      <div className="model-unavail-title">⚠ {ev.text || `O modelo ${ev.model_name || ev.model} não está disponível para a sua conta.`}</div>
      <div className="model-unavail-sub">
        {ev.can_resend
          ? 'Escolha outro modelo e a sua última mensagem será reenviada automaticamente.'
          : 'Troque o modelo desta aba para continuar a conversa.'}
      </div>
      <div className="model-unavail-actions">
        <button className="btn-primary" disabled={busy} onClick={() => onSwitchDefault(ev)}>
          Trocar para {ev.default_name || ev.default_model}
        </button>
        <button disabled={busy} onClick={() => onChoose(ev)}>Escolher outro modelo</button>
        <button className="model-unavail-x" onClick={onDismiss} aria-label="Dispensar aviso">✕</button>
      </div>
    </div>
  )
}
