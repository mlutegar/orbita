import React from 'react'
import useUpdate, { stageText } from '../hooks/useUpdate'

function when(ts) {
  if (!ts) return 'nunca'
  try { return new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '—' }
}

const KIND_STYLE = {
  latest: { color: 'var(--t-green)', icon: '✅' },
  available: { color: 'var(--t-blue)', icon: '🆕' },
  error: { color: 'var(--t-red)', icon: '⚠️' },
}

/** Configurações → "Atualizações": versão atual, buscar (sempre responde), instalar, automático e canal. */
export default function UpdatePanel() {
  const { st, busy, offline, check, install, ack, setSettings } = useUpdate()
  if (!st) return null

  const card = { background: 'var(--card)', padding: '16px', borderRadius: '12px', scrollMarginTop: 8 }
  const working = ['downloading', 'verifying', 'preparing', 'closing'].includes(st.state)
  const av = st.available
  const cr = st.check_result

  if (!st.supported || st.local === false) {
    return (
      <div id="settings-updates" style={card}>
        <h3 style={{ margin: '0 0 6px 0' }}>Atualizações</h3>
        <div style={{ fontSize: 13 }}>Versão <b>{st.version}</b></div>
        <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 6 }}>{st.hint || 'A atualização é feita no computador onde o Órbita está instalado.'}</div>
      </div>
    )
  }

  const ks = cr && KIND_STYLE[cr.kind]
  return (
    <div id="settings-updates" style={card}>
      <h3 style={{ margin: '0 0 6px 0' }}>Atualizações</h3>
      <div style={{ fontSize: 13 }}>Versão atual: <b>{st.version}</b></div>
      <div style={{ fontSize: 12, color: 'var(--muted)', margin: '2px 0 10px' }}>
        Última busca: {when(st.last_check)}
      </div>

      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
        <button className="confirm-btn" disabled={busy || working || st.state === 'checking'} onClick={check}>
          {st.state === 'checking' || (busy && !working) ? 'Buscando…' : 'Buscar atualizações'}
        </button>
        {av && !working && (
          <button className="confirm-btn" disabled={busy} onClick={install}>
            {st.error ? 'Tentar de novo — ' : 'Atualizar para '}{av.version}
          </button>
        )}
      </div>

      {/* resultado da busca: sempre aparece (versão atual, nova versão ou o erro) */}
      {ks && !working && st.state !== 'checking' && (
        <div role="status" style={{ marginTop: 10, fontSize: 13, fontWeight: 600, color: ks.color }}>
          {ks.icon} {cr.message}
        </div>
      )}

      {working && (
        <div style={{ marginTop: 10, fontSize: 13 }}>
          <b>{stageText(st, offline)}</b>
          {st.state === 'downloading' && (
            <div style={{ height: 6, borderRadius: 3, background: 'var(--border, var(--z700))', marginTop: 6, overflow: 'hidden' }}>
              <div style={{ width: `${Math.round((st.progress || 0) * 100)}%`, height: '100%', background: '#3b82f6' }} />
            </div>
          )}
        </div>
      )}
      {av && (
        <div style={{ marginTop: 10, fontSize: 13 }}>
          <b>Versão {av.version}</b>{av.channel === 'rc' ? ' (teste)' : ''} disponível.
          {av.notes && <div style={{ whiteSpace: 'pre-wrap', fontSize: 12, color: 'var(--muted)', marginTop: 4, maxHeight: 160, overflow: 'auto' }}>{av.notes}</div>}
        </div>
      )}
      {st.error && !working && !(cr && cr.kind === 'error') && (
        <div style={{ marginTop: 10, fontSize: 13, color: 'var(--t-red)' }}>
          {st.error}
          {st.manual_url && <> <a href={st.manual_url} target="_blank" rel="noreferrer" style={{ color: 'inherit', textDecoration: 'underline' }}>Baixar manualmente</a></>}
        </div>
      )}
      {st.last_result && st.last_result.ok && (
        <div style={{ marginTop: 10, fontSize: 13, color: 'var(--t-green)' }}>
          Atualizado para {st.last_result.version}. <button className="confirm-btn" disabled={busy} onClick={ack} style={{ marginLeft: 6 }}>OK</button>
        </div>
      )}
      <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 10 }}>
        Registro detalhado: <code>%APPDATA%\Orbita\updater.log</code>
      </div>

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
