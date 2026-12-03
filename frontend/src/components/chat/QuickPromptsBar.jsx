import React, { useMemo, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import useIsMobile from '../../hooks/useIsMobile'
import Icon from '../Icon'
import QpIcon from '../QpIcon'
import { visibleCards, filterCards } from '../../utils/quickPrompts'

/** Executa a ação do card na aba ativa (inserir na caixa / enviar direto / enfileirar). */
export function runQuickCard(card, { activeKey, busy, dispatch }) {
  const text = card.text || ''
  if (!text.trim()) return
  if (card.action === 'insert') {
    window.dispatchEvent(new CustomEvent('orbita:insert-text', { detail: { text } }))
    return
  }
  if (!activeKey) return
  if (card.action === 'queue' || busy) {
    api('/api/queue/add', { key: activeKey, text, attachments: [], device: navigator.userAgent.slice(0, 40) }).catch(() => {})
    dispatch({ type: 'SET_FLASH', flash: { text: busy && card.action === 'send' ? `Claude ocupado: "${card.name}" entrou na fila` : `"${card.name}" na fila`, kind: 'ok', duration: 2200 } })
    return
  }
  api('/api/send', { key: activeKey, text })
}

export default function QuickPromptsBar() {
  const isMobile = useIsMobile()
  const { state, dispatch } = useApp()
  const { quickPrompts, activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [sentId, setSentId] = useState(null)

  const cards = useMemo(
    () => visibleCards(quickPrompts, { isMobile, path: activeTab?.path }),
    [quickPrompts, isMobile, activeTab?.path],
  )

  // P55: aba sem mensagens mostra os cards no estado vazio (EmptyChat); a barra volta depois da 1ª mensagem
  if (state.focusMode || !activeTab || !cards.length || (activeTab.items || []).length === 0) return null

  function pick(card) {
    runQuickCard(card, { activeKey, busy: !!activeTab.busy, dispatch })
    setSentId(card.id)
    setTimeout(() => setSentId(null), 600)
    setOpen(false)
    setQ('')
  }

  const list = filterCards(cards, q)

  return (
    <div className="qp-wrap">
      {open && (
        <div className="qp-panel" role="dialog" aria-label="Todos os Quick Prompts">
          <div className="qp-panel-head">
            <Icon name="search" size="sm" />
            <input
              autoFocus value={q} onChange={e => setQ(e.target.value)} placeholder="Buscar prompt…"
              className="qp-search" aria-label="Buscar prompt"
            />
            <button className="qp-icon-btn" onClick={() => { setOpen(false); setQ('') }} title="Fechar" aria-label="Fechar">
              <Icon name="x" size="sm" />
            </button>
          </div>
          <div className="qp-panel-list">
            {list.length === 0 && <div className="qp-empty">Nenhum prompt encontrado</div>}
            {list.map(c => (
              <button key={c.id} className="qp-row" onClick={() => pick(c)} title={c.text}>
                <QpIcon name={c.icon} />
                <span className="qp-row-main">
                  <span className="qp-row-name">{c.name}</span>
                  <span className="qp-row-text">{(c.text || '').replace(/\s+/g, ' ').slice(0, 90)}</span>
                </span>
                <span className="qp-row-act">{c.action === 'insert' ? 'inserir' : c.action === 'queue' ? 'fila' : 'enviar'}</span>
              </button>
            ))}
          </div>
        </div>
      )}
      <div className="qp-chips" data-testid="qp-chips">
        {cards.map(c => (
          <button
            key={c.id} className={`qp-chip ${sentId === c.id ? 'qp-chip-sent' : ''}`}
            onClick={() => pick(c)} title={(c.text || '').slice(0, 300)}
          >
            <QpIcon name={c.icon} size="sm" />
            <span>{c.name}</span>
          </button>
        ))}
        <button className="qp-all" onClick={() => setOpen(v => !v)} aria-expanded={open}>
          ver todos ({cards.length})
        </button>
      </div>
    </div>
  )
}
