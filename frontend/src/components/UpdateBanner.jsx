import React from 'react'
import useUpdate, { stageText } from '../hooks/useUpdate'

const box = {
  position: 'fixed', right: 16, bottom: 16, zIndex: 9000, maxWidth: 340,
  background: 'var(--card)', border: '1px solid var(--border, var(--z700))', borderRadius: 12,
  padding: '12px 14px', boxShadow: '0 6px 24px rgba(0,0,0,.35)', fontSize: 13,
}

// Botão (âncora com cara de botão): abre a página da release no navegador.
function ManualButton({ url }) {
  if (!url) return null
  return <a className="confirm-btn" href={url} target="_blank" rel="noreferrer"
            style={{ textDecoration: 'none', display: 'inline-block' }}>Baixar manualmente</a>
}

/** Aviso discreto (canto inferior): versão nova (Atualizar agora / Depois), etapas da
 *  instalação e, na abertura seguinte a uma atualização que falhou, o motivo. */
export default function UpdateBanner() {
  const { st, busy, offline, install, later, ack } = useUpdate({ poll: true })
  if (!st || !st.supported || st.local === false) return null
  const working = ['downloading', 'verifying', 'preparing', 'closing'].includes(st.state)

  // A atualização anterior falhou: o auxiliar reabriu a versão antiga e deixou o motivo.
  if (!working && !st.available && st.last_result && st.last_result.ok === false) {
    return (
      <div role="alert" style={box}>
        <div style={{ fontWeight: 700 }}>Não foi possível atualizar para {st.last_result.version || 'a nova versão'}</div>
        <div style={{ color: 'var(--t-red)', margin: '6px 0' }}>
          {st.error || `Falha ao instalar: ${st.last_result.error || 'o instalador não terminou'}.`}{' '}
          O Órbita continua funcionando.
        </div>
        <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
          <ManualButton url={st.manual_url} />
          <button className="confirm-btn" disabled={busy} onClick={ack}>Entendi</button>
        </div>
      </div>
    )
  }

  if (!st.available) return null
  if (st.dismissed && !working && !st.error) return null
  const av = st.available
  const first = (av.notes || '').split('\n').find(l => l.trim()) || ''

  return (
    <div role="status" style={box}>
      <div style={{ fontWeight: 700 }}>Órbita {av.version} disponível</div>
      {first && <div style={{ color: 'var(--muted)', fontSize: 12, margin: '4px 0' }}>{first.replace(/^[-*]\s*/, '').slice(0, 160)}</div>}
      {working && <div style={{ margin: '6px 0' }}>{stageText(st, offline)}</div>}
      {st.error && !working && (
        <div style={{ color: 'var(--t-red)', margin: '6px 0' }}>
          {st.error}
        </div>
      )}
      {!working && (
        <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
          <button className="confirm-btn" disabled={busy} onClick={install}>{st.error ? 'Tentar de novo' : 'Atualizar agora'}</button>
          <button className="confirm-btn" disabled={busy} onClick={later}>Depois</button>
          {st.error && <ManualButton url={st.manual_url} />}
        </div>
      )}
    </div>
  )
}
