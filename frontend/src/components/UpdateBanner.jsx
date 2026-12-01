import React from 'react'
import useUpdate from '../hooks/useUpdate'

/** Aviso discreto (canto inferior) quando há versão nova: Atualizar agora / Depois. */
export default function UpdateBanner() {
  const { st, busy, install, later } = useUpdate({ poll: true })
  if (!st || !st.supported || st.local === false || !st.available) return null
  const working = st.state === 'downloading' || st.state === 'installing'
  if (st.dismissed && !working && !st.error) return null
  const av = st.available
  const first = (av.notes || '').split('\n').find(l => l.trim()) || ''

  return (
    <div role="status" style={{
      position: 'fixed', right: 16, bottom: 16, zIndex: 9000, maxWidth: 340,
      background: 'var(--card)', border: '1px solid var(--border, #333)', borderRadius: 12,
      padding: '12px 14px', boxShadow: '0 6px 24px rgba(0,0,0,.35)', fontSize: 13,
    }}>
      <div style={{ fontWeight: 700 }}>Órbita {av.version} disponível</div>
      {first && <div style={{ color: 'var(--muted)', fontSize: 12, margin: '4px 0' }}>{first.replace(/^[-*]\s*/, '').slice(0, 160)}</div>}
      {working && <div style={{ margin: '6px 0' }}>{st.state === 'downloading' ? `Baixando… ${Math.round((st.progress || 0) * 100)}%` : 'Instalando…'}</div>}
      {st.error && !working && (
        <div style={{ color: '#f87171', margin: '6px 0' }}>
          {st.error}{st.manual_url && <> <a href={st.manual_url} target="_blank" rel="noreferrer" style={{ color: 'inherit', textDecoration: 'underline' }}>Baixar manualmente</a></>}
        </div>
      )}
      {!working && (
        <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
          <button className="confirm-btn" disabled={busy} onClick={install}>Atualizar agora</button>
          <button className="confirm-btn" disabled={busy} onClick={later}>Depois</button>
        </div>
      )}
    </div>
  )
}
