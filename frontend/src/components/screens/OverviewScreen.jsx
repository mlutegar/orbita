import React, { useState, useRef, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api, formatCost } from '../../api'
import BgBadge from '../BgBadge'
import PermissionButtons from '../chat/PermissionButtons'
import useTabActions from '../../hooks/useTabActions'
import useSwipeClose from '../../hooks/useSwipeClose'
import { haptic } from '../../utils/haptics'
import useIsMobile from '../../hooks/useIsMobile'

import { FILTERS, STATE_LABEL, lastReply, tabState, selectTabs, projectLabel } from '../../utils/overview'
import Icon from '../Icon'
import TabTag, { tagRest } from '../TabTag'
import ProjectGroupHeader from '../ProjectGroupHeader'
import useHideEmptyGroups from '../../hooks/useHideEmptyGroups'
import { visibleGroupIds } from '../../utils/emptyGroups'
import useGroupByProject from '../../hooks/useGroupByProject'
import { groupKeysByProject } from '../../utils/projectGroups'

const STATE_COLOR = { waiting: 'amber', working: 'blue', done: 'green', error: 'red' }

export default function OverviewScreen({ active }) {
  const { state, dispatch } = useApp()
  const { tabs, tabOrder, usageData, tabGroups = {}, tabGroupAssign = {}, tabGroupOrder = [] } = state

  const isMobile = useIsMobile()
  const byProject = useGroupByProject()   // P44: mesma opção da sidebar
  const hideEmpty = useHideEmptyGroups()  // P57
  // Voltar: para o chat da aba ativa; sem aba ativa, para Projetos
  function goBack() {
    const k = state.activeKey
    dispatch({ type: 'SET_SCREEN', screen: k && tabs[k] ? 'chat' : 'picker' })
  }

  const [filter, setFilter] = useState('all')
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState('order')   // 'order' (ordem das abas, com grupos) | 'recent'
  const flat = filter !== 'all' || query.trim() !== '' || sort === 'recent'
  const shown = selectTabs(tabOrder, tabs, { filter, query, sort })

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
  const lpFired = useRef(false)

  useEffect(() => {
    if (quickSendTarget) {
      setTimeout(() => textareaRef.current?.focus(), 100)
    }
  }, [quickSendTarget])

  function handlePressStart(k) {
    lpMoved.current = false
    lpFired.current = false
    lpTimer.current = setTimeout(() => {
      if (!lpMoved.current) {
        haptic(30)
        lpFired.current = true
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
    if (lpMoved.current || lpFired.current) { lpFired.current = false; return }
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
                  aria-label="Abrir barra lateral (abas)" title="Abas"><Icon name="menu" /></button>
        )}
        <span className="ov-title">Visão Geral</span>
        <span className="ov-count">
          {tabOrder.length} aba{tabOrder.length !== 1 ? 's' : ''}
        </span>
      </div>

      <div className="ov-filters" data-testid="ov-filters">
        <div className="ov-chips" role="tablist">
          {FILTERS.map(f => (
            <button key={f.id} role="tab" aria-selected={filter === f.id} data-testid={`ov-filter-${f.id}`}
              className={'ov-chip' + (filter === f.id ? ' on' : '')} onClick={() => setFilter(f.id)}>{f.label}</button>
          ))}
        </div>
        <div className="ov-tools">
          <input className="ov-search" data-testid="ov-search" type="search" placeholder="Buscar aba ou projeto…"
            value={query} onChange={e => setQuery(e.target.value)} aria-label="Buscar por nome" />
          <select className="ov-sort" data-testid="ov-sort" value={sort} onChange={e => setSort(e.target.value)} aria-label="Ordenar">
            <option value="order">Ordem das abas</option>
            <option value="recent">Atividade recente</option>
          </select>
        </div>
      </div>

      <div className="ov-grid" data-testid="ov-grid">
        {tabOrder.length === 0 && (
          <div className="ov-empty">Nenhuma aba aberta</div>
        )}
        {tabOrder.length > 0 && shown.length === 0 && (
          <div className="ov-empty" data-testid="ov-none">Nenhuma aba encontrada</div>
        )}

        {(() => {
          if (flat) return shown.map(k => renderCard(k))
          const ungroupedKeys = shown.filter(k => {
            const gid = tabGroupAssign[k]
            return !gid || !tabGroups[gid]
          })
          const groupedSegments = visibleGroupIds(tabGroupOrder, { groups: tabGroups, assign: tabGroupAssign, tabs, hide: hideEmpty.on, keep: state.pendingNewGroupId })
            .map(gid => ({
              gid,
              group: tabGroups[gid],
              keys: shown.filter(k => tabGroupAssign[k] === gid),
            }))
            .filter(seg => seg.keys.length > 0)

          const hasGroups = groupedSegments.length > 0

          function renderCard(k) {
            const tab = tabs[k]
            if (!tab) return null
            const st = tabState(tab)
            const cost = (usageData.tab_usd || {})[k]
            const preview = lastReply(tab)
            const proj = projectLabel(tab)
            return (
              <div
                key={k}
                data-testid="ov-card"
                className={
                  'ov-card' +
                  (st === 'waiting' ? ' ov-card--perm' : st === 'working' ? ' ov-card--busy' : st === 'error' ? ' ov-card--err' : '')
                }
                onClick={() => handleCardClick(k)}
                onContextMenu={e => { e.preventDefault(); setActionKey(k) }}
                onTouchStart={() => handlePressStart(k)}
                onTouchEnd={handlePressEnd}
                onTouchMove={handlePressMove}
                onMouseDown={() => handlePressStart(k)}
                onMouseUp={handlePressEnd}
                onMouseLeave={handlePressEnd}
              >
                <div className="ov-card-header">
                  <span className="ov-card-name"><TabTag name={tab.name} />{tagRest(tab.name)}</span>
                  <span className={`ov-status ov-status--${STATE_COLOR[st]}`} data-testid="ov-status">
                    <span className="ov-status-dot" />{STATE_LABEL[st]}
                  </span>
                </div>
                <div className="ov-card-meta">
                  {proj && proj !== tab.name && <span className="ov-proj" title={tab.path}>{proj}</span>}
                  <BgBadge tab={tab} size={12} />
                  {cost > 0 && (
                    <span className="ov-badge-cost">{formatCost(cost)}</span>
                  )}
                </div>
                {preview && (
                  <div className="ov-preview" data-testid="ov-preview">{preview}</div>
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
              {ungroupedKeys.length > 0 && byProject.on && groupKeysByProject(ungroupedKeys, tabs, { tabUsd: usageData.tab_usd || {} }).projects.map(pg => {
                const isCol = byProject.collapsed.includes(pg.id) && !query.trim()
                return (
                  <div key={pg.id} className="ov-pg" data-testid="pg-section">
                    <ProjectGroupHeader group={pg} collapsed={isCol} onToggle={() => byProject.toggleCollapsed(pg.id)} className="pg-head--ov" />
                    {!isCol && <div className="ov-pg-cards">{pg.keys.map(k => renderCard(k))}</div>}
                  </div>
                )
              })}
              {ungroupedKeys.length > 0 && !byProject.on && (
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
                <Icon name="edit" /> Envio rápido
              </button>
              <button className="menu-item" onClick={() => { openTerminal(k); close() }}>
                <Icon name="monitor" /> Abrir terminal {tabs[k].termRunning ? <Icon name="dot" /> : ''}
              </button>
              <button className="menu-item" onClick={() => { renameTab(k); close() }}>
                <Icon name="edit" /> Renomear aba
              </button>
              <button className="menu-item" onClick={() => { duplicateTab(k); close() }}>
                ⧉ Duplicar aba
              </button>
              <a className="menu-item" href={exportUrl(k)} download onClick={close}>
                <Icon name="upload" /> Exportar (.md)
              </a>
              <button className="menu-item menu-item--warn" onClick={() => { close(); clearChat(k) }}>
                <Icon name="eraser" /> Limpar mensagens
              </button>
              <button className="menu-item menu-item--danger" onClick={() => { close(); closeTab(k) }}>
                <Icon name="x" /> Fechar aba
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
                Enviar <Icon name="arrow-up" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
