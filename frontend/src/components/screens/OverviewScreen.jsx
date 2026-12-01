import React, { useState, useRef, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, formatCost } from '../../api'
import BgBadge from '../BgBadge'
import PermissionButtons from '../chat/PermissionButtons'
import useTabActions from '../../hooks/useTabActions'
import useSwipeClose from '../../hooks/useSwipeClose'
import { haptic } from '../../utils/haptics'
import useIsMobile from '../../hooks/useIsMobile'

// planOn agora é por aba — lido de tab.planOn em cada card.

function getStatus(tab) {
  if (tab.permId) return { label: 'Aguardando confirmação', color: 'amber', icon: '⚠️' }
  if (tab.busy)   return { label: 'Em progresso',           color: 'blue',  icon: '⏳' }
  return                  { label: 'Finalizado',            color: 'green', icon: '✓'  }
}

function getPreviewText(item) {
  if (!item) return ''
  const text = item.text || ''
  switch (item.type) {
    case 'tool':   return `[ferramenta: ${item.name || ''}]`
    case 'user':
    case 'assistant':
    case 'sys':
    case 'error':
    default:       return text.slice(0, 200)
  }
}

export default function OverviewScreen({ active }) {
  const { state, dispatch } = useApp()
  const { tabs, tabOrder, usageData, tabGroups = {}, tabGroupAssign = {}, tabGroupOrder = [] } = state

  const isMobile = useIsMobile()
  // Voltar: para o chat da aba ativa; sem aba ativa, para Projetos
  function goBack() {
    const k = state.activeKey
    dispatch({ type: 'SET_SCREEN', screen: k && tabs[k] ? 'chat' : 'picker' })
  }

  const [quickSendTarget, setQuickSendTarget] = useState(null)
  const [quickSendText, setQuickSendText] = useState('')
  const textareaRef = useRef(null)

  // Action sheet do long-press (fecha/limpa/terminal/duplica/exporta/envio)
  const [actionKey, setActionKey] = useState(null)
  const actionSwipe = useSwipeClose(() => setActionKey(null))
  const { closeTab, clearChat, openTerminal, duplicateTab, renameTab, exportUrl } = useTabActions()

  // Timer para long-press
  const lpTimer = useRef(null)
  const lpMoved = useRef(false)

  useEffect(() => {
    if (quickSendTarget) {
      setTimeout(() => textareaRef.current?.focus(), 100)
    }
  }, [quickSendTarget])

  function handlePressStart(k) {
    lpMoved.current = false
    lpTimer.current = setTimeout(() => {
      if (!lpMoved.current) {
        haptic(30)
        setActionKey(k)
      }
    }, 500)
  }

  function handlePressEnd() {
    clearTimeout(lpTimer.current)
  }

  function handlePressMove() {
    lpMoved.current = true
    clearTimeout(lpTimer.current)
  }

  function handleCardClick(k) {
    if (lpMoved.current) return
    dispatch({ type: 'SWITCH_TAB', key: k })
  }

  function handleSend() {
    if (!quickSendText.trim()) return
    api('/api/send', { key: quickSendTarget, text: quickSendText.trim() }).catch(() => {})
    setQuickSendTarget(null)
    setQuickSendText('')
  }

  function handlePermission(e, id, allow) {
    e.stopPropagation()
    api('/api/permission', { id, allow }).catch(() => {})
  }

  return (
    <div className={`scr${active ? ' on' : ''}`} id="overview-scr">
      <div className="ov-header">
        <button className="ov-back" data-testid="ov-back" onClick={goBack} aria-label="Voltar" title="Voltar">‹</button>
        {isMobile && (
          <button className="ov-back" data-testid="ov-drawer" onClick={() => dispatch({ type: 'SIDEBAR_TOGGLE' })}
                  aria-label="Abrir barra lateral (abas)" title="Abas">☰</button>
        )}
        <span className="ov-title">Visão Geral</span>
        <span className="ov-count">
          {tabOrder.length} aba{tabOrder.length !== 1 ? 's' : ''}
        </span>
      </div>

      <div className="ov-grid">
        {tabOrder.length === 0 && (
          <div className="ov-empty">Nenhuma aba aberta</div>
        )}

        {(() => {
          const ungroupedKeys = tabOrder.filter(k => {
            const gid = tabGroupAssign[k]
            return !gid || !tabGroups[gid]
          })
          const groupedSegments = tabGroupOrder
            .filter(gid => tabGroups[gid])
            .map(gid => ({
              gid,
              group: tabGroups[gid],
              keys: tabOrder.filter(k => tabGroupAssign[k] === gid),
            }))
            .filter(seg => seg.keys.length > 0)

          const hasGroups = groupedSegments.length > 0

          function renderCard(k) {
            const tab = tabs[k]
            if (!tab) return null
            const status = getStatus(tab)
            const cost = (usageData.tab_usd || {})[k]
            const lastItem = tab.items[tab.items.length - 1]
            const preview = getPreviewText(lastItem)
            return (
              <div
                key={k}
                className={
                  'ov-card' +
                  (tab.permId ? ' ov-card--perm' : tab.busy ? ' ov-card--busy' : '')
                }
                onClick={() => handleCardClick(k)}
                onTouchStart={() => handlePressStart(k)}
                onTouchEnd={handlePressEnd}
                onTouchMove={handlePressMove}
                onMouseDown={() => handlePressStart(k)}
                onMouseUp={handlePressEnd}
                onMouseLeave={handlePressEnd}
              >
                <div className="ov-card-header">
                  <span className="ov-card-name">{tab.name}</span>
                  <span className={`ov-status ov-status--${status.color}`}>
                    {status.icon} {status.label}
                  </span>
                </div>
                <div className="ov-card-meta">
                  {tab.planOn && <span className="ov-badge-plan">📋 Plano</span>}
                  <BgBadge tab={tab} size={12} />
                  {cost > 0 && (
                    <span className="ov-badge-cost">{formatCost(cost)}</span>
                  )}
                </div>
                {preview && (
                  <div className="ov-preview">{preview}</div>
                )}
                {tab.permId && (
                  <div
                    onClick={e => e.stopPropagation()}
                    onMouseDown={e => e.stopPropagation()}
                    onTouchStart={e => e.stopPropagation()}
                  >
                    <PermissionButtons
                      permId={tab.permId}
                      permName={tab.permName}
                      permSummary={tab.permSummary}
                      onAnswer={allow => handlePermission({ stopPropagation: () => {} }, tab.permId, allow)}
                      compact
                    />
                  </div>
                )}
              </div>
            )
          }

          return (
            <>
              {ungroupedKeys.length > 0 && (
                <>
                  {hasGroups && (
                    <div className="ov-ungrouped-header">Sem grupo</div>
                  )}
                  {ungroupedKeys.map(k => renderCard(k))}
                </>
              )}
              {groupedSegments.map(({ gid, group, keys }) => (
                <React.Fragment key={gid}>
                  <div className="ov-section-header" style={{ '--group-color': group.color }}>
                    <span className="ov-section-dot" />
                    {group.name}
                    <span className="ov-section-count">{keys.length} aba{keys.length !== 1 ? 's' : ''}</span>
                  </div>
                  {keys.map(k => renderCard(k))}
                </React.Fragment>
              ))}
            </>
          )
        })()}
      </div>

      {/* Action sheet do long-press */}
      {actionKey && tabs[actionKey] && (() => {
        const k = actionKey
        const close = () => setActionKey(null)
        return (
          <div className="menu-overlay" onClick={close}>
            <div className="menu-sheet" onClick={e => e.stopPropagation()} {...actionSwipe}>
              <div className="menu-handle" />
              <div className="menu-section-title">{tabs[k].name}</div>
              <button className="menu-item" onClick={() => { close(); setQuickSendTarget(k); setQuickSendText('') }}>
                ✍️ Envio rápido
              </button>
              <button className="menu-item" onClick={() => { openTerminal(k); close() }}>
                🖥 Abrir terminal {tabs[k].termRunning ? '●' : ''}
              </button>
              <button className="menu-item" onClick={() => { renameTab(k); close() }}>
                ✏️ Renomear aba
              </button>
              <button className="menu-item" onClick={() => { duplicateTab(k); close() }}>
                ⧉ Duplicar aba
              </button>
              <a className="menu-item" href={exportUrl(k)} download onClick={close}>
                📤 Exportar (.md)
              </a>
              <button className="menu-item menu-item--warn" onClick={() => { close(); clearChat(k) }}>
                🧹 Limpar mensagens
              </button>
              <button className="menu-item menu-item--danger" onClick={() => { close(); closeTab(k) }}>
                ✕ Fechar aba
              </button>
            </div>
          </div>
        )
      })()}

      {/* Modal de envio rápido (long-press) */}
      {quickSendTarget && (
        <div
          className="ov-modal-overlay"
          onClick={() => setQuickSendTarget(null)}
        >
          <div
            className="ov-modal-sheet"
            onClick={e => e.stopPropagation()}
          >
            <div className="menu-handle" />
            <div className="ov-modal-target">
              Enviando para: <strong>{tabs[quickSendTarget]?.name}</strong>
            </div>
            <textarea
              ref={textareaRef}
              className="txt ov-modal-input"
              placeholder="Digite sua mensagem..."
              value={quickSendText}
              onChange={e => setQuickSendText(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  handleSend()
                }
              }}
              rows={4}
            />
            <div className="ov-modal-actions">
              <button
                className="ov-modal-cancel"
                onClick={() => setQuickSendTarget(null)}
              >
                Cancelar
              </button>
              <button
                className="ov-modal-send"
                disabled={!quickSendText.trim()}
                onClick={handleSend}
              >
                Enviar ↑
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
