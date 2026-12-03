import React, { useState } from 'react'
import { api } from '../../api'
import Icon from '../Icon'
import FolderBrowserModal from '../FolderBrowserModal'

/**
 * P62 — a pasta da aba sumiu (ex.: apagada num rebuild). A aba e o histórico ficam; aqui o usuário
 * tenta de novo (pasta restaurada/recriada), aponta para outra pasta ou fecha a aba.
 */
export default function MissingFolderCard({ tabKey, path, onClose }) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [browsing, setBrowsing] = useState(false)

  async function call(url, body) {
    setBusy(true); setErr('')
    try {
      const r = await api(url, body, { noRetry: true })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) setErr(d.error || 'Não foi possível concluir (erro ' + r.status + ').')
    } catch { setErr('Não consegui falar com o Órbita.') }
    setBusy(false)
  }

  return (
    <div role="alert" data-testid="missing-folder" className="model-unavail">
      <div className="model-unavail-title"><Icon name="warn" /> Pasta não encontrada</div>
      <div className="model-unavail-sub" style={{ overflowWrap: 'anywhere' }}>
        {path || 'A pasta desta aba'} não existe mais neste servidor. O histórico da conversa está guardado;
        para o Claude voltar a trabalhar aqui, restaure a pasta e toque em “Tentar de novo”, ou aponte para outra pasta.
      </div>
      {err && <div className="model-unavail-sub" data-testid="missing-err" style={{ color: 'var(--t-red2, #f87171)' }}>{err}</div>}
      <div className="model-unavail-actions">
        <button className="btn-primary" data-testid="missing-retry" disabled={busy} onClick={() => call('/api/tab/retry', { key: tabKey })}>Tentar de novo</button>
        <button data-testid="missing-repoint" disabled={busy} onClick={() => setBrowsing(true)}>Reapontar para outra pasta</button>
        <button data-testid="missing-close" disabled={busy} onClick={onClose}>Fechar aba</button>
      </div>
      {browsing && (
        <FolderBrowserModal mode="open" onClose={() => setBrowsing(false)}
          onOpen={p => call('/api/tab/repoint', { key: tabKey, path: p })} />
      )}
    </div>
  )
}
