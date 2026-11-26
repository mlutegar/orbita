import React, { useState } from 'react'
import { ChevronDown, ChevronRight, RotateCcw, History } from 'lucide-react'
import { useApp } from '../context/AppContext'
import useClosedTabs, { timeAgoShort } from '../hooks/useClosedTabs'
import useMediaQuery from '../hooks/useMediaQuery'
import { withShortcut } from '../hooks/shortcuts'

const LS_KEY = 'closedSectionOpen'
const MAX_ITEMS = 10

/**
 * "Fechadas recentemente" — seção recolhível da sidebar (desktop e drawer mobile),
 * logo abaixo da lista de abas. Um clique reabre a aba com a mesma sessão do Claude.
 * No celular os alvos de toque têm 44px.
 */
export default function ClosedTabsSection({ onNavigate, pushDown = false }) {
  const { dispatch } = useApp()
  const { closedTabs, reopen } = useClosedTabs()
  const isPhone = useMediaQuery('(max-width: 767px)')
  const [open, setOpen] = useState(() => {
    try { return localStorage.getItem(LS_KEY) !== '0' } catch { return true }
  })
  const [busyKey, setBusyKey] = useState(null)

  const toggle = () => {
    setOpen(o => {
      try { localStorage.setItem(LS_KEY, o ? '0' : '1') } catch {}
      return !o
    })
  }

  const rowMin = isPhone ? 44 : 30
  const recent = closedTabs.slice(0, MAX_ITEMS)

  async function onReopen(key) {
    if (busyKey) return
    setBusyKey(key)
    const r = await reopen(key)
    setBusyKey(null)
    if (r.ok) onNavigate?.()
  }

  function openHistory() {
    dispatch({ type: 'SET_SCREEN', screen: 'tab_history' })
    onNavigate?.()
  }

  return (
    <div
      data-testid="closed-tabs-section"
      style={{ borderTop: '1px solid rgb(39 39 42)', padding: '4px 6px', flexShrink: 0, marginTop: pushDown ? 'auto' : 0 }}
    >
      <button
        onClick={toggle}
        aria-expanded={open}
        title={withShortcut('Fechadas recentemente', 'reopenTab')}
        style={{
          display: 'flex', alignItems: 'center', gap: 6, width: '100%', minHeight: rowMin,
          background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left',
          color: 'rgb(113 113 122)', fontSize: 11, fontWeight: 600,
          textTransform: 'uppercase', letterSpacing: '0.05em', padding: '0 6px',
        }}
      >
        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
        <span style={{ flex: 1 }}>Fechadas recentemente</span>
        {closedTabs.length > 0 && (
          <span style={{ fontSize: 10, background: 'rgb(39 39 42)', borderRadius: 8, padding: '1px 6px', color: 'rgb(161 161 170)' }}>
            {closedTabs.length}
          </span>
        )}
      </button>

      {open && (
        <div className="sb-scroll" style={{ maxHeight: isPhone ? '38vh' : 260, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 1 }}>
          {recent.length === 0 && (
            <div style={{ fontSize: 12, color: 'rgb(82 82 91)', padding: '4px 8px 6px' }}>
              Nenhuma aba fechada ainda.
            </div>
          )}
          {recent.map(c => (
            <button
              key={c.key}
              onClick={() => onReopen(c.key)}
              disabled={busyKey === c.key}
              title={`Reabrir "${c.name}"\n${c.path}${c.path_exists === false ? '\n⚠ a pasta não existe mais' : ''}`}
              className="hover:bg-zinc-900"
              style={{
                display: 'flex', alignItems: 'center', gap: 8, width: '100%', minHeight: rowMin,
                padding: '4px 8px', borderRadius: 7, background: 'transparent', border: 'none',
                cursor: busyKey === c.key ? 'wait' : 'pointer', textAlign: 'left',
                color: 'rgb(161 161 170)', opacity: busyKey === c.key ? 0.5 : 1,
              }}
            >
              <RotateCcw size={12} style={{ flexShrink: 0, color: 'rgb(113 113 122)' }} />
              <span style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
                <span style={{ fontSize: isPhone ? 14 : 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', color: 'rgb(212 212 216)' }}>
                  {c.name}
                </span>
                <span style={{ fontSize: 10, color: 'rgb(82 82 91)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {c.project_name}{c.group_name ? ` · ${c.group_name}` : ''} · {timeAgoShort(c.closed_at)}
                </span>
              </span>
            </button>
          ))}
          <button
            onClick={openHistory}
            className="hover:text-zinc-200"
            style={{
              display: 'flex', alignItems: 'center', gap: 8, width: '100%', minHeight: rowMin,
              padding: '4px 8px', background: 'none', border: 'none', cursor: 'pointer',
              textAlign: 'left', color: 'rgb(113 113 122)', fontSize: isPhone ? 13 : 12,
            }}
          >
            <History size={12} /> Histórico de abas…
          </button>
        </div>
      )}
    </div>
  )
}
