import React, { useState } from 'react'
import { api } from '../api'
import FolderBrowserModal from './FolderBrowserModal'

/**
 * Primeira execução: "Onde ficam seus projetos?" — sugestões detectadas + escolher outra.
 * onDone() é chamado ao salvar ou pular (o pai recarrega a lista).
 */
export default function RootsWizard({ suggestions = [], onDone }) {
  const [picked, setPicked] = useState(() => new Set(suggestions.slice(0, 1)))
  const [browsing, setBrowsing] = useState(false)
  const [extra, setExtra] = useState([])
  const [busy, setBusy] = useState(false)
  const all = [...suggestions, ...extra.filter(p => !suggestions.includes(p))]

  function toggle(p) {
    setPicked(s => { const n = new Set(s); n.has(p) ? n.delete(p) : n.add(p); return n })
  }
  async function save() {
    setBusy(true)
    try {
      for (const p of picked) await api('/api/add_scan_root', { path: p })
      if (picked.size === 0) await api('/api/scan_roots/dismiss', {})
    } finally { setBusy(false); onDone() }
  }
  async function skip() {
    setBusy(true)
    try { await api('/api/scan_roots/dismiss', {}) } finally { setBusy(false); onDone() }
  }

  return (
    <div className="modal-overlay confirm-overlay">
      <div className="confirm-box" role="dialog" aria-modal="true" aria-label="Onde ficam seus projetos?"
           style={{ maxWidth: 480, maxHeight: '90vh', overflowY: 'auto' }}>
        <div className="confirm-title">📁 Onde ficam seus projetos?</div>
        <div className="confirm-msg">
          O Órbita lista as subpastas dessas pastas na tela Projetos. Você pode mudar isso depois em Configurações.
        </div>

        {all.length === 0 && (
          <div className="confirm-msg" style={{ color: 'var(--muted)' }}>
            Não encontrei pastas comuns (Projetos, GitHub, repos…). Escolha uma abaixo.
          </div>
        )}
        {all.map(p => (
          <label key={p} style={{ display: 'flex', gap: 8, alignItems: 'center', padding: '8px 2px', fontSize: 14, wordBreak: 'break-all' }}>
            <input type="checkbox" checked={picked.has(p)} onChange={() => toggle(p)} />
            <span>{p}</span>
          </label>
        ))}

        <div className="confirm-actions" style={{ flexWrap: 'wrap' }}>
          <button className="confirm-btn" onClick={() => setBrowsing(true)}>Escolher outra…</button>
          <button className="confirm-btn confirm-btn--cancel" onClick={skip} disabled={busy}>Pular</button>
          <button className="confirm-btn confirm-btn--primary" onClick={save} disabled={busy || picked.size === 0}>Salvar</button>
        </div>
      </div>

      {browsing && (
        <FolderBrowserModal
          mode="root"
          onClose={() => setBrowsing(false)}
          onAddRoot={p => { setExtra(e => [...e, p]); setPicked(s => new Set(s).add(p)) }}
        />
      )}
    </div>
  )
}
