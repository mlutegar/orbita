import React, { useState, useRef } from 'react'
import { useApp } from '../context/AppContext'
import Icon from './Icon'

export default function BrowserPanel() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const browserUrl = tab?.browserUrl || ''
  const [draft, setDraft] = useState('')
  const [draftActive, setDraftActive] = useState(false)
  const inputRef = useRef(null)

  if (!tab?.browserOpen) return null

  function close() {
    dispatch({ type: 'BROWSER_TOGGLE', key: activeKey })
  }

  function navigate(url) {
    if (!url.trim()) return
    let full = url.trim()
    if (!/^https?:\/\//i.test(full)) full = 'http://' + full
    dispatch({ type: 'BROWSER_URL', key: activeKey, url: full })
    setDraftActive(false)
  }

  function popout() {
    if (browserUrl) window.open(browserUrl, '_blank', 'noopener,noreferrer')
  }

  const displayUrl = draftActive ? draft : browserUrl

  return (
    <div style={{
      display: 'flex', flexDirection: 'column', flexShrink: 0,
      height: '45vh', minHeight: 200, maxHeight: '70vh',
      borderTop: '1px solid var(--z800)',
      background: 'var(--z950)',
    }}>
      {/* ── Barra de controles ──────────────────────────────────────────── */}
      <div style={{
        display: 'flex', alignItems: 'center', gap: 6,
        padding: '5px 8px', borderBottom: '1px solid var(--z800)',
        flexShrink: 0, background: 'var(--card2)',
      }}>
        {/* URL bar */}
        <input
          ref={inputRef}
          value={displayUrl}
          onChange={e => { setDraft(e.target.value); setDraftActive(true) }}
          onFocus={() => { setDraft(browserUrl); setDraftActive(true) }}
          onBlur={() => setDraftActive(false)}
          onKeyDown={e => {
            if (e.key === 'Enter') navigate(draft)
            if (e.key === 'Escape') { setDraftActive(false); inputRef.current?.blur() }
          }}
          placeholder="http://localhost:3000"
          style={{
            flex: 1, fontSize: 12, padding: '4px 8px',
            background: 'var(--card2)', color: 'var(--fg)',
            border: '1px solid var(--z700)', borderRadius: 6,
            outline: 'none', fontFamily: 'monospace',
          }}
        />

        {/* Ir */}
        {draftActive && (
          <button
            onMouseDown={e => { e.preventDefault(); navigate(draft) }}
            style={{
              fontSize: 12, padding: '4px 8px', borderRadius: 6, cursor: 'pointer',
              background: 'var(--green)', color: '#fff', border: 'none', flexShrink: 0,
            }}
          ><Icon name="enter" /></button>
        )}

        {/* Popout */}
        <button
          onClick={popout}
          title="Abrir em janela externa"
          disabled={!browserUrl}
          style={{
            fontSize: 14, padding: '4px 7px', borderRadius: 6, cursor: browserUrl ? 'pointer' : 'default',
            background: 'var(--card2)', color: browserUrl ? 'var(--muted)' : 'var(--z700)',
            border: '1px solid var(--z700)', flexShrink: 0, lineHeight: 1,
          }}
        ><Icon name="external" /></button>

        {/* Reload */}
        <button
          onClick={() => {
            // força recarga do iframe trocando a URL por um instante
            if (!browserUrl) return
            const tmp = browserUrl
            dispatch({ type: 'BROWSER_URL', key: activeKey, url: '' })
            setTimeout(() => dispatch({ type: 'BROWSER_URL', key: activeKey, url: tmp }), 50)
          }}
          title="Recarregar"
          disabled={!browserUrl}
          style={{
            fontSize: 14, padding: '4px 7px', borderRadius: 6, cursor: browserUrl ? 'pointer' : 'default',
            background: 'var(--card2)', color: browserUrl ? 'var(--muted)' : 'var(--z700)',
            border: '1px solid var(--z700)', flexShrink: 0, lineHeight: 1,
          }}
        >⟳</button>

        {/* Fechar */}
        <button
          onClick={close}
          title="Fechar browser"
          style={{
            fontSize: 14, padding: '4px 7px', borderRadius: 6, cursor: 'pointer',
            background: 'var(--card2)', color: 'var(--muted)',
            border: '1px solid var(--z700)', flexShrink: 0, lineHeight: 1,
          }}
        ><Icon name="x" /></button>
      </div>

      {/* ── Iframe ──────────────────────────────────────────────────────── */}
      <div style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>
        {browserUrl ? (
          <iframe
            key={browserUrl}
            src={browserUrl}
            title="Browser da aba"
            sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox"
            style={{ width: '100%', height: '100%', border: 'none', display: 'block', background: '#fff' }}
          />
        ) : (
          <div style={{
            display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
            height: '100%', gap: 12, color: 'var(--muted)', fontSize: 13,
          }}>
            <span style={{ fontSize: 32 }}><Icon name="globe" /></span>
            <span>Digite uma URL acima para abrir</span>
            {tab?.weburl && (
              <button
                onClick={() => navigate(tab.weburl)}
                style={{
                  fontSize: 12, padding: '6px 14px', borderRadius: 8, cursor: 'pointer',
                  background: 'var(--card2)', color: 'var(--fg)',
                  border: '1px solid var(--z700)',
                }}
              >
                Abrir {tab.weburl}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
