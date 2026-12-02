import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import useIsMobile from '../../hooks/useIsMobile'
import Icon from '../Icon'

export default function QuickPromptsBar() {
  const isMobile = useIsMobile()
  const { state, dispatch } = useApp()
  const { quickPrompts, activeKey, tabs } = state
  const activeTab = activeKey ? tabs[activeKey] : null
  const [paletteOpen, setPaletteOpen] = useState(false)
  const [sentIdx, setSentIdx] = useState(null) // eslint-disable-line no-unused-vars -- usado abaixo nos estilos

  if (isMobile) return null
  if (state.focusMode) return null

  // Prompts específicos do projeto sobrescrevem os globais se definidos
  const projectPrompts = activeTab?.projectQuickPrompts || []
  const prompts = projectPrompts.length > 0 ? projectPrompts : quickPrompts

  function sendText(text, idx) {
    if (!activeTab) return
    if (activeTab.busy) {
      const it = { type: 'sys', text: '(aguarde a resposta atual desta aba)' }
      dispatch({ type: 'UPSERT_TAB', tab: { ...activeTab, items: [...(activeTab.items || []), it] } })
      return
    }
    api('/api/send', { key: activeKey, text })
    setPaletteOpen(false)
    // Feedback visual: destaca o botão por 600ms
    if (idx !== undefined) {
      setSentIdx(idx)
      setTimeout(() => setSentIdx(null), 600)
    }
  }

  if (!prompts.length) return null

  // Mostra até 3 pills + botão "ver todos"
  const visible = prompts.slice(0, 3)

  return (
    <div style={{ maxWidth: 768, margin: '0 auto', width: '100%', padding: '0 12px' }}>
      {/* Paleta completa */}
      {paletteOpen && (
        <div
          className="mb-2 overflow-hidden rounded-lg"
          style={{ border: '1px solid var(--z800)', background: 'var(--z900)', maxHeight: '40vh', overflowY: 'auto' }}
        >
          <div
            className="px-3 py-1.5 text-xs"
            style={{ borderBottom: '1px solid var(--z800)', color: 'var(--z500)', position: 'sticky', top: 0, background: 'var(--z900)', zIndex: 1 }}
          >
            {projectPrompts.length > 0 ? <><Icon name="pin" />{" Prompts do projeto"}</> : 'Snippets salvos'}
          </div>
          {prompts.map((p, i) => (
            <button
              key={i}
              onClick={() => sendText(p, i)}
              title={p}
              className="flex w-full flex-col gap-0.5 px-3 py-2 text-left transition-colors hover:bg-zinc-800 focus:outline-none"
              style={{
                background: sentIdx === i ? 'rgb(22 101 52)' : 'transparent',
                border: 'none', cursor: 'pointer', color: 'inherit',
                transition: 'background 0.15s',
              }}
            >
              <span className="text-sm" style={{ color: sentIdx === i ? '#4ade80' : 'var(--z300)' }}>
                {p.length > 40 ? p.slice(0, 39) + '…' : p}
              </span>
              {p.length > 40 && (
                <span className="truncate text-xs" style={{ color: 'var(--z500)' }}>{p}</span>
              )}
            </button>
          ))}
        </div>
      )}

      {/* Pills visíveis + botão ver todos */}
      <div className="flex items-center gap-2 pb-2 overflow-x-auto" style={{ scrollbarWidth: 'none' }}>
        {visible.map((p, i) => (
          <button
            key={i}
            onClick={() => sendText(p, i)}
            title={p}
            className="shrink-0 rounded-full border border-zinc-800 px-3 py-1 text-xs transition-colors hover:border-zinc-700 hover:text-zinc-200 focus:outline-none"
            style={{
              background: sentIdx === i ? 'rgb(22 101 52)' : 'transparent',
              color: sentIdx === i ? '#4ade80' : 'var(--z400)',
              cursor: 'pointer', whiteSpace: 'nowrap',
              transition: 'background 0.15s, color 0.15s',
            }}
          >
            {p.length > 24 ? p.slice(0, 23) + '…' : p}
          </button>
        ))}
        {prompts.length > 3 && (
          <button
            onClick={() => setPaletteOpen(v => !v)}
            className="shrink-0 px-2 py-1 text-xs transition-colors hover:text-zinc-300 focus:outline-none"
            style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'var(--z600)', whiteSpace: 'nowrap' }}
          >
            {paletteOpen ? <><Icon name="x" />{" fechar"}</> : `/ ver todos (${prompts.length})`}
          </button>
        )}
      </div>
    </div>
  )
}
