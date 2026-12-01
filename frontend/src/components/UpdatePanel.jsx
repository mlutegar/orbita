import React from 'react'
import useUpdate from '../hooks/useUpdate'

function when(ts) {
  if (!ts) return 'nunca'
  try { return new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '—' }
}

/** Settings → "Atualizações": versão atual, buscar, automático e canal. */
export default function UpdatePanel() {
  const { st, busy, check, install, setSettings } = useUpdate()
  if (!st) return null

  const card = { background: 'var(--card)', padding: '16px', borderRadius: '12px' }
  const working = st.state === 'downloading' || st.state === 'installing'
  const av = st.available

  if (!st.supported || st.local === false) {
    return (
      <div style={card}>
        <h3 style={{ margin: '0 0 6px 0' }}>Atualizações</h3>
        <div style={{ fontSize: 13 }}>Versão <b>{st.version}</b></div>
        <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 6 }}>{st.hint || 'A atualização é feita no computador onde o Órbita está instalado.'}</div>
      </div>
    )
  }

  return (
    <div style={card}>
      <h3 style={{ margin: '0 0 6px 0' }}>Atualizações</h3>
      <div style={{ fontSize: 13 }}>Versão atual: <b>{st.version}</b></div>
      <div style={{ fontSize: 12, color: 'var(--muted)', margin: '2px 0 10px' }}>
        Última busca: {when(st.last_check)}
      </div>

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <button className="confirm-btn" disabled={busy || working || st.state === 'checking'} onClick={check}>
          {st.state === 'checking' ? 'Buscando…' : 'Buscar atualizações'}
        </button>
        {av && !working && (
          <button className="confirm-btn" disabled={busy} onClick={install}>Atualizar para {av.version}</button>
        )}
      </div>

      {working && (
        <div style={{ marginTop: 10, fontSize: 13 }}>
          {st.state === 'downloading'
            ? `Baixando… ${Math.round((st.progress || 0) * 100)}%`
            : 'Instalando — o Órbita vai fechar e reabrir sozinho.'}
        </div>
      )}
      {!working && !av && !st.error && st.last_check > 0 && (
        <div style={{ marginTop: 10, fontSize: 13, color: 'var(--muted)' }}>Você está na versão mais recente.</div>
      )}
      {av && (
        <div style={{ marginTop: 10, fontSize: 13 }}>
          <b>Versão {av.version}</b>{av.channel === 'rc' ? ' (teste)' : ''} disponível.
          {av.notes && <div style={{ whiteSpace: 'pre-wrap', fontSize: 12, color: 'var(--muted)', marginTop: 4, maxHeight: 160, overflow: 'auto' }}>{av.notes}</div>}
        </div>
      )}
      {st.error && (
        <div style={{ marginTop: 10, fontSize: 13, color: '#f87171' }}>
          {st.error}
          {st.manual_url && <> <a href={st.manual_url} target="_blank" rel="noreferrer" style={{ color: 'inherit', textDecoration: 'underline' }}>Baixar manualmente</a></>}
        </div>
      )}
      {st.last_result && st.last_result.ok && (
        <div style={{ marginTop: 10, fontSize: 13, color: '#4ade80' }}>Atualizado para {st.last_result.version}.</div>
      )}

      <div style={{ marginTop: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <label style={{ fontSize: 14 }}>
          <input type="checkbox" checked={st.settings.auto} onChange={e => setSettings({ auto: e.target.checked })} />
          {' '}Verificar automaticamente <span style={{ color: 'var(--muted)', fontSize: 12 }}>(no máximo 1 vez por dia, ao abrir)</span>
        </label>
        <label style={{ fontSize: 14 }}>
          Canal:{' '}
          <select className="txt" style={{ padding: '6px 8px' }} value={st.settings.channel}
                  onChange={e => setSettings({ channel: e.target.value })}>
            <option value="stable">Estável</option>
            <option value="rc">Teste (rc)</option>
          </select>
        </label>
      </div>
    </div>
  )
}
