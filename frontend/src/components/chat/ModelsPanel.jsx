import React, { useState, useEffect, useCallback } from 'react'
import { apiFetch } from '../../api'

/**
 * Exibe lista de modelos disponíveis para Claude e OpenAI/Codex.
 * Atualiza via GET /api/models (tenta API real, fallback hardcoded).
 */
export default function ModelsPanel() {
  const [data, setData]       = useState(null)
  const [loading, setLoading] = useState(false)
  const [open, setOpen]       = useState(false)
  const [tab, setTab]         = useState('claude') // 'claude' | 'openai'
  const [copied, setCopied]   = useState(null)

  const load = useCallback(() => {
    setLoading(true)
    apiFetch('/api/models')
      .then(r => r.json())
      .then(d => { setData(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  useEffect(() => { if (open && !data) load() }, [open, data, load])

  function copy(id) {
    navigator.clipboard.writeText(id).then(() => {
      setCopied(id)
      setTimeout(() => setCopied(null), 1500)
    })
  }

  const models = data?.[tab === 'claude' ? 'claude' : 'openai']

  return (
    <div style={{ background: 'var(--card)', borderRadius: 12, padding: 16 }}>
      <button
        onClick={() => setOpen(v => !v)}
        style={{
          width: '100%', background: 'none', border: 'none', cursor: 'pointer',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: 0, color: 'var(--fg)',
        }}
      >
        <span style={{ fontWeight: 700, fontSize: 15 }}>📋 Modelos Disponíveis</span>
        <span style={{ fontSize: 18, color: 'var(--muted)' }}>{open ? '▲' : '▼'}</span>
      </button>

      {open && (
        <div style={{ marginTop: 14 }}>
          {/* tabs */}
          <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
            {['claude', 'openai'].map(t => (
              <button key={t} onClick={() => setTab(t)} style={{
                flex: 1, padding: '8px 0', borderRadius: 8, border: 'none',
                cursor: 'pointer', fontWeight: 700, fontSize: 13,
                background: tab === t ? (t === 'claude' ? '#4f46e5' : '#166534') : 'var(--card2)',
                color: tab === t ? '#fff' : 'var(--muted)',
              }}>
                {t === 'claude' ? '🔑 Claude (Anthropic)' : '🤖 OpenAI / Codex'}
              </button>
            ))}
          </div>

          {loading && (
            <div style={{ color: 'var(--muted)', fontSize: 13, textAlign: 'center', padding: '16px 0' }}>
              Carregando…
            </div>
          )}

          {!loading && models && (
            <>
              {models.source === 'fallback' && (
                <div style={{ fontSize: 11, color: 'var(--muted)', marginBottom: 10, textAlign: 'center' }}>
                  ℹ️ Lista padrão — adicione uma API Key para ver os modelos reais da sua conta
                </div>
              )}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {models.models.map(m => (
                  <div key={m.id} style={{
                    background: 'var(--card2)', borderRadius: 8,
                    padding: '10px 12px', display: 'flex', alignItems: 'center', gap: 10,
                  }}>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--fg)' }}>{m.name}</div>
                      <div style={{ fontSize: 11, color: '#6b7280', fontFamily: 'monospace', marginTop: 2 }}>{m.id}</div>
                      {m.description && (
                        <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 2 }}>{m.description}</div>
                      )}
                    </div>
                    <button
                      onClick={() => copy(m.id)}
                      title="Copiar ID"
                      style={{
                        background: copied === m.id ? '#166534' : '#374151',
                        color: '#fff', border: 'none', borderRadius: 6,
                        padding: '6px 10px', fontSize: 12, cursor: 'pointer', whiteSpace: 'nowrap',
                      }}
                    >
                      {copied === m.id ? '✓' : '📋'}
                    </button>
                  </div>
                ))}
              </div>
            </>
          )}

          <button
            onClick={load}
            style={{
              marginTop: 10, width: '100%', background: 'var(--card2)',
              border: 'none', borderRadius: 8, padding: '8px 0',
              color: 'var(--muted)', fontSize: 12, cursor: 'pointer',
            }}
          >
            🔄 Atualizar lista
          </button>
        </div>
      )}
    </div>
  )
}
