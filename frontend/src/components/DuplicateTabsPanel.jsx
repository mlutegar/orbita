import React, { useState } from 'react'
import { api, apiFetch } from '../api'
import { Card } from './settings/ui'

const fmt = ts => (ts ? new Date(ts * 1000).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—')

/** Configurações > Abas: mostra e fecha as abas duplicadas e vazias. Nada some: vão para "Fechadas recentemente". */
export default function DuplicateTabsPanel() {
  const [res, setRes] = useState(null)       // { total, candidates }
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  async function scan() {
    setBusy(true); setMsg('')
    try {
      const r = await apiFetch('/api/tabs/duplicates')
      const d = await r.json()
      if (!r.ok) throw new Error(d.error || 'erro')
      setRes(d)
      if (!d.candidates.length) setMsg('Nenhuma aba duplicada vazia encontrada.')
    } catch { setMsg('Não consegui listar as abas agora. Tente de novo.') }
    setBusy(false)
  }

  async function closeAll() {
    if (!res || !res.candidates.length) return
    setBusy(true)
    try {
      const r = await api('/api/tabs/close-duplicates', { keys: res.candidates.map(c => c.key) }, { noRetry: true })
      const d = await r.json()
      if (!r.ok) throw new Error(d.error || 'erro')
      setMsg(`${d.closed.length} aba${d.closed.length === 1 ? '' : 's'} fechada${d.closed.length === 1 ? '' : 's'}. Para desfazer, abra "Fechadas recentemente" na barra lateral.`)
      setRes(null)
    } catch { setMsg('Não consegui fechar as abas. Nada foi alterado.') }
    setBusy(false)
  }

  const n = res ? res.candidates.length : 0
  return (
    <Card icon="layers" title="Abas duplicadas" id="settings-dup-tabs" testId="dup-tabs"
      desc="Procura abas vazias (sem nenhuma mensagem) com o mesmo projeto e o mesmo nome de outra aba. A aba com conversa, ou a mais antiga, é mantida. As fechadas vão para “Fechadas recentemente” e podem ser reabertas.">
      <button className="st-btn" data-testid="dup-scan" onClick={scan} disabled={busy}>{busy && !res ? 'Procurando…' : 'Procurar duplicadas'}</button>
      {msg && <p className="st-desc" data-testid="dup-msg" role="status" style={{ marginTop: 8 }}>{msg}</p>}
      {n > 0 && (
        <div data-testid="dup-list" style={{ marginTop: 10 }}>
          <div className="st-row-label">{n} aba{n === 1 ? '' : 's'} para fechar (de {res.total} abertas):</div>
          <ul style={{ listStyle: 'none', padding: 0, margin: '8px 0', fontSize: 14 }}>
            {res.candidates.map(c => (
              <li key={c.key} data-testid="dup-item" style={{ padding: '6px 0', borderTop: '1px solid var(--z800)' }}>
                <strong>{c.name}</strong> <span style={{ color: 'var(--z400)' }}>· {c.path}</span>
                <div style={{ fontSize: 12, color: 'var(--z500)' }}>criada {fmt(c.created_at)} · {c.messages} mensagens · {c.key.split('::').pop()}</div>
              </li>
            ))}
          </ul>
          <button className="st-btn st-btn--danger" data-testid="dup-close" onClick={closeAll} disabled={busy}>
            Fechar {n} aba{n === 1 ? '' : 's'} duplicada{n === 1 ? '' : 's'} vazia{n === 1 ? '' : 's'}
          </button>
        </div>
      )}
    </Card>
  )
}
