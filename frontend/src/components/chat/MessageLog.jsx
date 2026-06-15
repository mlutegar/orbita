import React, { useEffect, useRef, useState, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import Message from './Message'

export default function MessageLog() {
  const { state } = useApp()
  const { activeKey, tabs } = state
  const logRef = useRef(null)

  // Controla se o usuário está "preso" no fundo (auto-scroll ativo)
  const pinnedRef = useRef(true)
  const [showScrollBtn, setShowScrollBtn] = useState(false)

  const activeTab = activeKey ? tabs[activeKey] : null
  const items = activeTab?.items || []

  // Rola pro fundo se estiver pinned
  const scrollToBottom = useCallback((force = false) => {
    const el = logRef.current
    if (!el) return
    if (force || pinnedRef.current) {
      el.scrollTop = el.scrollHeight
    }
  }, [])

  // Detecta se o usuário rolou pra cima (desativa auto-scroll)
  function handleScroll() {
    const el = logRef.current
    if (!el) return
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
    const atBottom = distanceFromBottom < 80
    pinnedRef.current = atBottom
    setShowScrollBtn(!atBottom)
  }

  // Auto-scroll quando chegam novas mensagens
  useEffect(() => {
    scrollToBottom()
  }, [items, scrollToBottom])

  // Fix iOS: quando o teclado abre, o visualViewport encolhe.
  // Reposicionamos o scroll pra compensar.
  useEffect(() => {
    const vv = window.visualViewport
    if (!vv) return

    function onViewportResize() {
      // Só reage se o usuário estava no fundo
      if (pinnedRef.current) {
        // Pequeno delay pra garantir que o DOM já ajustou
        requestAnimationFrame(() => scrollToBottom(true))
      }
    }

    vv.addEventListener('resize', onViewportResize)
    vv.addEventListener('scroll', onViewportResize)
    return () => {
      vv.removeEventListener('resize', onViewportResize)
      vv.removeEventListener('scroll', onViewportResize)
    }
  }, [scrollToBottom])

  return (
    <div style={{ position: 'relative', flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
      <div
        id="log"
        className="log"
        ref={logRef}
        onScroll={handleScroll}
      >
        {items.map((item, i) => (
          <Message key={i} item={item} />
        ))}
      </div>

      {/* Botão "↓ voltar ao fim" */}
      {showScrollBtn && (
        <button
          className="scroll-to-bottom"
          onClick={() => { pinnedRef.current = true; scrollToBottom(true); setShowScrollBtn(false) }}
          title="Ir para o fim"
        >
          ↓
        </button>
      )}
    </div>
  )
}
