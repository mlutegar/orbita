import React, { useState, useEffect, useCallback } from 'react'
import { apiFetch } from '../../api'
import useDefaultModel, { saveDefaultModel, refreshModelCatalog } from '../../hooks/useDefaultModel'
import ModelCatalogBar from './ModelCatalogBar'
import Icon from '../Icon'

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
  const { defaultModel, warning, models: claudeList, catalog, refreshing } = useDefaultModel()
  const [saveMsg, setSaveMsg] = useState(null)

  async function chooseDefault(id, opts) {
    const r = await saveDefaultModel(id, opts)
    setSaveMsg(r.ok ? { ok: true, text: 'Modelo padrão salvo — vale no PC e no celular.' } : { ok: false, text: r.error })
    setTimeout(() => setSaveMsg(null), 4000)
  }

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
    <div style={{ background: 'var(--card)', borderRadius: 12, padding: 16 }} id="settings-models">
      <div style={{ marginBottom: 14, paddingBottom: 14, borderBottom: '1px solid var(--card2)' }}>
        <label htmlFor="default-model-select" style={{ display: 'block', fontWeight: 700, fontSize: 15, marginBottom: 6 }}>
          Modelo padrão para abas novas
        </label>
        <select
          id="default-model-select"
          value={defaultModel}
          onChange={e => chooseDefault(e.target.value)}
          style={{ width: '100%', padding: '10px 12px', borderRadius: 8, border: '1px solid var(--card2)', background: 'var(--card2)', color: 'var(--fg)', fontSize: 14 }}
        >
          {claudeList.length === 0 && <option value={defaultModel}>{defaultModel}</option>}
          {claudeList.map(m => <option key={m.id} value={m.id} disabled={m.available === false && m.id !== defaultModel}>{m.name}{m.is_new ? ' — novo' : ''}{m.verified === false ? ' (não verificado)' : ''}{m.available === false ? ' — Indisponível na sua conta' : ''}</option>)}
        </select>
        <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 6 }}>
          Vale para toda aba nova (inclusive duplicada, a menos que você troque no modal). Abas já abertas mantêm o modelo que têm.
        </div>
        {warning && <div role="alert" style={{ fontSize: 12, color: 'var(--t-amber)', marginTop: 6 }}><Icon name="warn" /> {warning}</div>}
        <ModelCatalogBar
          catalog={catalog}
          refreshing={refreshing}
          onRefresh={async () => { await refreshModelCatalog(); load() }}
          useLabel="Definir como padrão"
          onUseCustom={id => chooseDefault(id, { custom: true })}
        />
        {saveMsg && <div role="status" style={{ fontSize: 12, marginTop: 6, color: saveMsg.ok ? '#4ade80' : '#f87171' }}>{saveMsg.text}</div>}
      </div>
      <button
        onClick={() => setOpen(v => !v)}
        style={{
          width: '100%', background: 'none', border: 'none', cursor: 'pointer',
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: 0, color: 'var(--fg)',
        }}
      >
        <span style={{ fontWeight: 700, fontSize: 15 }}><Icon name="copy" /> Modelos Disponíveis</span>
        <span style={{ fontSize: 18, color: 'var(--muted)' }}>{open ? <Icon name="chevron-up" /> : <Icon name="chevron-down" />}</span>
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
                {t === 'claude' ? <><Icon name="key" />{" Claude (Anthropic)"}</> : <><Icon name="bot" />{" OpenAI / Codex"}</>}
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
                  <Icon name="info" /> Lista padrão — adicione uma API Key para ver os modelos reais da sua conta
                </div>
              )}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {models.models.map(m => (
                  <div key={m.id} style={{
                    background: 'var(--card2)', borderRadius: 8,
                    padding: '10px 12px', display: 'flex', alignItems: 'center', gap: 10,
                  }}>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--fg)' }}>
                        {m.name}
                        {tab === 'claude' && m.id === defaultModel && (
                          <span style={{ fontSize: 10, color: 'var(--blue)', marginLeft: 6, border: '1px solid var(--blue)', borderRadius: 6, padding: '1px 5px' }}>padrão</span>
                        )}
                        {tab === 'claude' && m.available === false && (
                          <span data-testid="unavailable-badge" style={{ fontSize: 10, color: 'var(--t-red)', marginLeft: 6, border: '1px solid #f87171', borderRadius: 6, padding: '1px 5px' }}>Indisponível na sua conta</span>
                        )}
                      </div>
                      <div style={{ fontSize: 11, color: '#6b7280', fontFamily: 'monospace', marginTop: 2 }}>{m.id}</div>
                      {m.description && (
                        <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 2 }}>{m.description}</div>
                      )}
                    </div>
                    {tab === 'claude' && m.id !== defaultModel && m.available !== false && (
                      <button
                        onClick={() => chooseDefault(m.id)}
                        title="Usar como modelo padrão das abas novas"
                        style={{ background: 'none', color: 'var(--blue)', border: '1px solid var(--blue)', borderRadius: 6, padding: '6px 8px', fontSize: 11, cursor: 'pointer', whiteSpace: 'nowrap' }}
                      >
                        Definir como padrão
                      </button>
                    )}
                    <button
                      onClick={() => copy(m.id)}
                      title="Copiar ID"
                      style={{
                        background: copied === m.id ? '#166534' : '#374151',
                        color: '#fff', border: 'none', borderRadius: 6,
                        padding: '6px 10px', fontSize: 12, cursor: 'pointer', whiteSpace: 'nowrap',
                      }}
                    >
                      {copied === m.id ? <Icon name="check" /> : <Icon name="copy" />}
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
            <Icon name="refresh" /> Atualizar lista
          </button>
        </div>
      )}
    </div>
  )
}
