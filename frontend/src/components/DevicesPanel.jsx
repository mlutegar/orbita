import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../api'
import { useAuthContext } from '../context/AuthContext'
import { useUiActions } from '../context/UiActionsContext'

function fmt(iso) {
  if (!iso) return '—'
  try { return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) } catch { return '—' }
}

/** Settings → "Dispositivos": celulares pareados por QR Code (desconectar um ou todos). */
export default function DevicesPanel() {
  const { user, dbEnabled, logout } = useAuthContext()
  const { invoke } = useUiActions()
  const [devs, setDevs] = useState(null)
  const [msg, setMsg] = useState('')

  const load = useCallback(async () => {
    try {
      const r = await apiFetch('/api/devices')
      if (r.ok) setDevs((await r.json()).devices || [])
    } catch { setMsg('Não foi possível carregar os dispositivos.') }
  }, [])
  useEffect(() => { if (dbEnabled && user) load() }, [dbEnabled, user, load])

  if (!dbEnabled || !user) return null

  async function after(wasCurrent) {
    // Desconectou a própria sessão (este aparelho foi pareado): volta para o login
    if (wasCurrent) { try { await logout() } catch { location.reload() } return }
    load()
  }
  async function revoke(d) {
    const ok = await invoke('confirm', {
      title: 'Desconectar dispositivo', danger: true, confirmLabel: 'Desconectar',
      message: `“${d.name}” precisará ser pareado de novo com um QR Code.` + (d.current ? ' É este aparelho: você será desconectado.' : ''),
    })
    if (!ok) return
    const r = await api('/api/devices/revoke', { id: d.id }, { noRetry: true })
    if (!r.ok) setMsg('Não foi possível desconectar.')
    after(d.current)
  }
  async function revokeAll() {
    const ok = await invoke('confirm', {
      title: 'Desconectar todos', danger: true, confirmLabel: 'Desconectar todos',
      message: 'Todos os celulares pareados precisarão ser pareados de novo.',
    })
    if (!ok) return
    const r = await api('/api/devices/revoke-all', {}, { noRetry: true })
    if (!r.ok) setMsg('Não foi possível desconectar.')
    after((devs || []).some(d => d.current))
  }

  return (
    <div style={{ background: 'var(--card)', padding: '16px', borderRadius: '12px' }}>
      <h3 style={{ margin: '0 0 6px 0' }}>Dispositivos</h3>
      <p style={{ fontSize: 12, color: 'var(--muted)', margin: '0 0 10px' }}>
        Celulares conectados por QR Code (“Abrir no celular”). Cada um fica conectado por 30 dias.
      </p>
      {devs && devs.length === 0 && <div style={{ fontSize: 13, color: 'var(--muted)' }}>Nenhum dispositivo pareado.</div>}
      {(devs || []).map(d => (
        <div key={d.id} style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 0', borderTop: '1px solid var(--border, var(--z700))' }}>
          <div style={{ flex: 1, fontSize: 13 }}>
            <div><b>{d.name}</b>{d.current ? ' (este aparelho)' : ''}</div>
            <div style={{ fontSize: 11, color: 'var(--muted)' }}>Pareado em {fmt(d.paired_at)} · último acesso {fmt(d.last_seen_at)}</div>
          </div>
          <button className="confirm-btn" style={{ padding: '4px 10px', fontSize: 12 }} onClick={() => revoke(d)}>Desconectar</button>
        </div>
      ))}
      {devs && devs.length > 0 && (
        <div style={{ marginTop: 10 }}>
          <button className="confirm-btn" onClick={revokeAll}>Desconectar todos</button>
        </div>
      )}
      {msg && <div style={{ fontSize: 12, color: 'var(--t-red)', marginTop: 8 }}>{msg}</div>}
    </div>
  )
}
