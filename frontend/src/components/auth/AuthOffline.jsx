import React, { useState } from 'react'
import AuthShell, { AuthHead } from './AuthShell'
import Icon from '../Icon'

/** "Sem conexão com o servidor": o Órbita não respondeu (PC desligado, rede ou Tailscale fora). */
export default function AuthOffline({ onRetry }) {
  const [busy, setBusy] = useState(false)
  async function retry() {
    setBusy(true)
    try { await onRetry() } finally { setBusy(false) }
  }
  return (
    <AuthShell testId="auth-offline">
      <AuthHead icon={<Icon name="offline" size={40} />}
        title="Sem conexão com o servidor" subtitle="Não foi possível falar com o Órbita." />
      <p className="au-note">
        Confira se o computador onde o Órbita está instalado está ligado e com o Órbita aberto, e se a rede
        (ou o Tailscale) está conectada neste aparelho.
      </p>
      <button type="button" className="au-btn" onClick={retry} disabled={busy} data-testid="auth-retry">
        {busy ? <><Icon name="working" /> Tentando…</> : <><Icon name="refresh" /> Tentar de novo</>}
      </button>
    </AuthShell>
  )
}
