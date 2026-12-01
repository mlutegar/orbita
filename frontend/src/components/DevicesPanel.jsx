import React, { useCallback, useEffect, useState } from 'react'
import { api, apiFetch } from '../api'
import { useAuthContext } from '../context/AuthContext'
import { useUiActions } from '../context/UiActionsContext'
import { Card } from './settings/ui'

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
    <>
      <Card title="Celulares pareados" desc="Conectados por QR Code (“Abrir no celular”). Cada um fica conectado por 30 dias.">
        {devs && devs.length === 0 && <div className="st-row-desc" data-testid="devices-empty">Nenhum dispositivo pareado.</div>}
        {(devs || []).map(d => (
          <div key={d.id} className="st-list-item" data-testid="device-row">
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 14, display: 'flex', alignItems: 'center', gap: 6, minWidth: 0 }}>
                <b className="st-ellipsis">{d.name}</b>
                {d.current && <span className="st-badge st-badge--ok" data-testid="device-current">este aparelho</span>}
              </div>
              <div className="st-row-desc">Último acesso {fmt(d.last_seen_at)} · pareado em {fmt(d.paired_at)}</div>
            </div>
            <button className="st-btn st-btn--sm st-btn--danger" onClick={() => revoke(d)}>Desconectar</button>
          </div>
        ))}
        {msg && <div className="st-msg err">{msg}</div>}
      </Card>
      {devs && devs.length > 0 && (
        <Card danger title="Desconectar todos" desc="Todos os celulares pareados precisarão ser pareados de novo com um QR Code.">
          <button className="st-btn st-btn--danger" onClick={revokeAll}>Desconectar todos</button>
        </Card>
      )}
    </>
  )
}
