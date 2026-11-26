import React, { useRef, useState, useEffect, useCallback } from 'react'
import useClosedTabs from '../hooks/useClosedTabs'
import { useApp } from '../context/AppContext'
import { GROUP_COLORS, TAG_ORDER } from '../context/AppContext'
import { api, formatCost } from '../api'
import { haptic } from '../utils/haptics'
import { copyToClipboard } from '../utils/clipboard'
import useSwipeClose from '../hooks/useSwipeClose'
import useTabActions from '../hooks/useTabActions'
import { PanelLeft, Plus, X, Search } from 'lucide-react'
import ContextModal from './ContextModal'

// Mapeia tag/busy → cor do dot de status no novo design
function resolveTabDot(tb, tag, isActive, hasDraft) {
  if (tb?.busy) return 'bg-emerald-400'
  if (tb?.permId && !isActive) return 'bg-amber-400'
  if (tb?.unread && !isActive) return 'bg-emerald-400'
  if (hasDraft && !isActive) return 'bg-blue-400'
  if (tag === 'implementando' || tag === 'planejando') return 'bg-amber-400'
  if (tag === 'testando' || tag === 'pensando melhorias' || tag === 'melhorando') return 'bg-amber-400'
  if (tag === 'finalizado') return 'bg-emerald-400'
  return 'bg-zinc-600'
}

// ── Badge de modelo ────────────────────────────────────────────────────────
const MODEL_META = {
  // Claude
  'haiku':  { label: 'Haiku',  color: '#22c55e', bg: '#14532d' },
  'sonnet': { label: 'Sonnet', color: '#60a5fa', bg: '#1e3a5f' },
  'opus':   { label: 'Opus',   color: '#c084fc', bg: '#3b1a6b' },
  'codex':  { label: 'Codex',  color: '#e2e8f0', bg: '#334155' },
  // Gemini
  'flash':  { label: 'Flash',  color: '#fbbf24', bg: '#451a03' },
  'pro':    { label: 'Pro',    color: '#fb923c', bg: '#431407' },
  'ultra':  { label: 'Ultra',  color: '#f472b6', bg: '#500724' },
}

function resolveModelMeta(model = '') {
  const lower = model.toLowerCase()
  for (const [key, meta] of Object.entries(MODEL_META)) {
    if (lower.includes(key)) return meta
  }
  // fallback genérico
  const short = model.replace(/^(claude|gemini)[^a-z0-9]*/i, '').replace(/-\d+(\.\d+)?(-\d+)?$/, '') || model
  return { label: short.slice(0, 8), color: '#94a3b8', bg: '#1e293b' }
}

// ── Tags de status por aba ──────────────────────────────────────────────────
// Vocabulário fixo (deve casar com TAG_VALUES no backend).
const TAG_META = {
  'planejando':         { label: 'Planejando',          color: '#a78bfa' }, // roxo
  'implementando':      { label: 'Implementando',       color: '#fbbf24' }, // amarelo
  'testando':           { label: 'Testando',            color: '#fb923c' }, // laranja
  'pensando melhorias': { label: 'Pensando Melhorias',  color: '#e879f9' }, // pink
  'melhorando':         { label: 'Melhorando',          color: '#38bdf8' }, // azul
  'finalizado':         { label: 'Finalizado',          color: '#22c55e' }, // verde
}
function ModelBadge({ model }) {
  if (!model) return null
  const { label, color, bg } = resolveModelMeta(model)
  return (
    <span
      className="model-badge"
      title={model}
      style={{ color, background: bg }}
    >
      {label}
    </span>
  )
}

// eslint-disable-next-line no-unused-vars
function ThemeToggle() {
  const { state, dispatch } = useApp()
  return (
    <button
      className="tadd"
      title={state.theme === 'dark' ? 'Modo claro' : 'Modo escuro'}
      onClick={() => dispatch({ type: 'SET_THEME', theme: state.theme === 'dark' ? 'light' : 'dark' })}
      style={{ fontSize: '16px', padding: '9px 12px' }}
    >
      {state.theme === 'dark' ? '☀️' : '🌙'}
    </button>
  )
}

export default function TabBar() {
  const { state, dispatch } = useApp()
  const {
    tabs, tabOrder, activeKey, usageData, tabDrafts, tabServerDrafts = {},
    tabGroups = {}, tabGroupAssign = {}, tabGroupOrder = [],
    // eslint-disable-next-line no-unused-vars
    collapsedGroups = [],
    tabTags = {}, tagFilters = {}, closedTabs: recentlyClosed = [], focusMode = false,
    contexts = { global: [], projects: {} },
  } = state
  const [newTabSheetOpen, setNewTabSheetOpen] = useState(false)
  const [contextModalKey, setContextModalKey] = useState(null) // abre ContextModal para esta aba
  const [overflowOpen, setOverflowOpen] = useState(false)
  const [overflowSearch, setOverflowSearch] = useState('')
  const overflowRef = useRef(null)
  const overflowBtnRef = useRef(null)

  // P08: reabre a última aba fechada (servidor) retomando a mesma sessão
  const { reopen: reopenClosed } = useClosedTabs()
  const reopenLastClosed = () => reopenClosed()

  const dragKey = useRef(null)
  const dragGroupKey = useRef(null)
  const dragHoldTimer = useRef(null)
  // Long-press no chip de grupo (mobile): abre o mesmo menu do botão direito.
  const groupHoldTimer = useRef(null)
  const groupLongPressed = useRef(false)
  const dragStartX = useRef(0)
  const dragStartY = useRef(0)
  const dragMoved = useRef(false)

  // Action sheet mobile (long-press numa aba): key da aba alvo, ou null
  const [actionKey, setActionKey] = useState(null)
  const actionSwipe = useSwipeClose(() => setActionKey(null))
  // Aba "armada" pelo long-press (feedback visual antes de soltar/arrastar)
  const [armedKey, setArmedKey] = useState(null)

  // Ações de aba unificadas (fecha/limpa/terminal/duplica/exporta) por key.
  const { closeTab, clearChat: clearTab, openTerminal, duplicateTab, exportUrl } = useTabActions()

  // Nome da pasta do projeto (basename do caminho), p/ subtítulo nos menus.
  function folderName(k) {
    const p = tabs[k]?.path || ''
    return p.split(/[\\/]/).filter(Boolean).pop() || ''
  }

  // Copia o caminho do projeto p/ a área de transferência (desktop).
  async function copyPath(k) {
    const p = tabs[k]?.path
    if (!p) return
    const ok = await copyToClipboard(p)
    if (ok) haptic(8)
    dispatch({ type: 'SET_FLASH', flash: { text: ok ? 'Caminho copiado ✓' : 'Falha ao copiar', kind: ok ? 'ok' : 'err' } })
  }

  // Lista única de ações de aba, reutilizada pelo menu de contexto (desktop)
  // e pela action sheet (mobile) — evita divergência entre os dois lugares.
  function tabActionItems(k, close) {
    const tb = tabs[k]
    return [
      { icon: '🖥', label: `Abrir terminal${tb?.termRunning ? ' ●' : ''}`, onClick: () => { openTerminal(k); close() } },
      { icon: '✏️', label: 'Renomear aba', onClick: () => { startRename(k); close() } },
      { icon: '⧉', label: 'Duplicar aba', onClick: () => { duplicateTab(k); close() } },
      { icon: '📤', label: 'Exportar (.md)', href: exportUrl(k) },
      { icon: '📌', label: 'Gerenciar contextos', sepBefore: true, onClick: () => { close(); setContextModalKey(k) } },
      { icon: '🧹', label: 'Limpar mensagens', warn: true, onClick: () => { close(); clearTab(k) } },
      { icon: '✕', label: 'Fechar aba', danger: true, onClick: () => { close(); closeTab(k) } },
    ]
  }

  // Itens de grupo compartilhados entre o menu de contexto (desktop) e a
  // action sheet (mobile). Retorna dados; a renderização fica em renderGroupItems.
  function groupMenuItems(k, close) {
    const currentGroupId = tabGroupAssign[k]
    const currentGroup = currentGroupId && tabGroups[currentGroupId]
    const otherGroups = tabGroupOrder.filter(gid => tabGroups[gid] && gid !== currentGroupId)
    const items = [
      { type: 'header', label: currentGroup ? currentGroup.name : 'Sem grupo', color: currentGroup ? currentGroup.color : null },
    ]
    for (const gid of otherGroups) {
      items.push({
        type: 'move', label: tabGroups[gid].name, color: tabGroups[gid].color,
        onClick: () => { dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: k, groupId: gid }); haptic(8); close() },
      })
    }
    items.push({ type: 'create', label: 'Criar novo grupo', onClick: () => createGroupWithTab(k) })
    if (currentGroup) {
      items.push({
        type: 'remove', label: 'Remover do grupo',
        onClick: () => { dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: k, groupId: null }); haptic(8); close() },
      })
    }
    return items
  }

  // Renderiza os itens de grupo em duas variantes visuais: 'ctx' (desktop) e
  // 'menu' (sheet mobile).
  function renderGroupItems(items, variant) {
    const isCtx = variant === 'ctx'
    const itemCls = isCtx ? 'ctx-item' : 'menu-item'
    const hasMove = items.some(it => it.type === 'move')
    return (
      <>
        {isCtx && <div className="ctx-sep" />}
        {items.map((it, i) => {
          if (it.type === 'header') {
            return (
              <React.Fragment key={i}>
                <div className={isCtx ? 'ctx-header' : 'menu-group-header'}>
                  {it.color && <span className="ctx-dot" style={{ background: it.color }} />}
                  {it.label}
                </div>
                {hasMove && <div className={isCtx ? 'ctx-label' : 'menu-section-title'}>Mover para</div>}
              </React.Fragment>
            )
          }
          if (it.type === 'move') {
            return (
              <button key={i} className={itemCls} onClick={it.onClick}>
                <span className="ctx-dot" style={{ background: it.color }} />
                {it.label}
              </button>
            )
          }
          if (it.type === 'create') {
            return (
              <button key={i} className={itemCls + (isCtx ? ' ctx-new' : ' menu-item--new')} onClick={it.onClick}>
                ＋ {it.label}
              </button>
            )
          }
          return (
            <button key={i} className={itemCls + (isCtx ? ' ctx-muted' : ' menu-item--muted')} onClick={it.onClick}>
              {it.label}
            </button>
          )
        })}
      </>
    )
  }

  const [dragOverGroupId, setDragOverGroupId] = useState(null)

  // Ordenar abas por status (dentro de cada grupo e entre as sem grupo).
  const [sortByStatus, setSortByStatus] = useState(() => {
    try { return localStorage.getItem('sortByStatus') === '1' } catch { return false }
  })
  // eslint-disable-next-line no-unused-vars
  function toggleSortByStatus() {
    setSortByStatus(v => {
      const nv = !v
      try { localStorage.setItem('sortByStatus', nv ? '1' : '0') } catch {}
      return nv
    })
  }

  // Tab rename
  const [editingKey, setEditingKey] = useState(null)
  const [editingValue, setEditingValue] = useState('')
  const renameInputRef = useRef(null)
  // Rename via modal (consistente com a criação) — #1
  const [renameModal, setRenameModal] = useState(null)   // key | null
  const [renameValue, setRenameValue] = useState('')
  const [renameRemember, setRenameRemember] = useState(false)
  const renameModalRef = useRef(null)
  const RENAME_MAX = 60
  const RENAME_EMOJIS = ['🐛', '✨', '🔧', '📝', '🚀', '🔍', '🧪', '🔥']

  // Group rename
  const [editingGroupId, setEditingGroupId] = useState(null)
  const [editingGroupValue, setEditingGroupValue] = useState('')
  const groupRenameInputRef = useRef(null)

  const tabbarRef = useRef(null)
  // eslint-disable-next-line no-unused-vars
  const [canScrollLeft, setCanScrollLeft] = useState(false)
  // eslint-disable-next-line no-unused-vars
  const [canScrollRight, setCanScrollRight] = useState(false)

  // Context menu: { x, y, tabKey? } ou { x, y, groupId? }
  const [ctxMenu, setCtxMenu] = useState(null)

  // Define/limpa o status de uma aba (persistido no servidor, sincronizado).
  function setTag(k, tag) {
    haptic(8)
    api('/api/tag', { key: k, tag: tag || '' }).catch(() => {})
    setCtxMenu(null)
  }

  // ── Scroll indicators ──────────────────────────────────────────────────
  const updateScrollState = useCallback(() => {
    const el = tabbarRef.current
    if (!el) return
    setCanScrollLeft(el.scrollLeft > 4)
    setCanScrollRight(el.scrollLeft + el.clientWidth < el.scrollWidth - 4)
  }, [])

  useEffect(() => {
    const el = tabbarRef.current
    if (!el) return
    updateScrollState()
    el.addEventListener('scroll', updateScrollState, { passive: true })
    const ro = new ResizeObserver(updateScrollState)
    ro.observe(el)
    return () => {
      el.removeEventListener('scroll', updateScrollState)
      ro.disconnect()
    }
  }, [updateScrollState, tabOrder])

  useEffect(() => {
    if (!activeKey) return
    const el = tabbarRef.current
    if (!el) return
    const activeEl = el.querySelector(`.tab[data-key="${activeKey}"]`)
    if (activeEl) activeEl.scrollIntoView({ behavior: 'smooth', inline: 'nearest', block: 'nearest' })
  }, [activeKey])

  // Converte scroll vertical do mouse em scroll horizontal (scrollbar está oculta via CSS)
  useEffect(() => {
    const el = tabbarRef.current
    if (!el) return
    const onWheel = (e) => {
      if (e.deltaY !== 0) {
        e.preventDefault()
        el.scrollLeft += e.deltaY
      }
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [])

  // ── Ctrl+Tab / Ctrl+Shift+Tab para trocar de aba ───────────────────────
  useEffect(() => {
    function handleKeyDown(e) {
      if (!e.ctrlKey || e.key !== 'Tab') return
      if (tabOrder.length < 2) return
      e.preventDefault()
      const currentIdx = tabOrder.indexOf(activeKey)
      if (currentIdx === -1) return
      let nextIdx
      if (e.shiftKey) {
        // Ctrl+Shift+Tab → aba anterior (circular)
        nextIdx = (currentIdx - 1 + tabOrder.length) % tabOrder.length
      } else {
        // Ctrl+Tab → próxima aba (circular)
        nextIdx = (currentIdx + 1) % tabOrder.length
      }
      dispatch({ type: 'SWITCH_TAB', key: tabOrder[nextIdx] })
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [tabOrder, activeKey, dispatch])

  // ── Fechar context menu ao clicar fora ─────────────────────────────────
  useEffect(() => {
    if (!ctxMenu) return
    const close = () => setCtxMenu(null)
    document.addEventListener('mousedown', close)
    document.addEventListener('touchstart', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('touchstart', close)
    }
  }, [!!ctxMenu])

  // ── Fechar painel overflow ao clicar fora ──────────────────────────────
  useEffect(() => {
    if (!overflowOpen) return
    const close = (e) => {
      if (overflowRef.current?.contains(e.target)) return
      if (overflowBtnRef.current?.contains(e.target)) return
      setOverflowOpen(false)
      setOverflowSearch('')
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('touchstart', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('touchstart', close)
    }
  }, [overflowOpen])

  // ── Funções de scroll ──────────────────────────────────────────────────
  // eslint-disable-next-line no-unused-vars
  function scrollTabs(dir) {
    const el = tabbarRef.current
    if (!el) return
    el.scrollBy({ left: dir * 200, behavior: 'smooth' })
  }

  // ── Tab rename (modal) ────────────────────────────────────────────────────
  function projFolderOf(k) {
    const p = tabs[k]?.path || ''
    return p.replace(/[\\/]+$/, '').split(/[\\/]/).pop() || ''
  }

  function startRename(k) {
    if (!tabs[k]) return
    setRenameModal(k)
    setRenameValue(tabs[k]?.name || '')
    setRenameRemember(false)
    setTimeout(() => { renameModalRef.current?.select() }, 60)
  }

  function commitRename(k) {
    const tb = tabs[k]
    if (!tb) { setRenameModal(null); return }
    const label = (renameValue || '').trim().slice(0, RENAME_MAX)
    api('/api/rename', { key: k, label, remember: renameRemember }).catch(() => {})
    setRenameModal(null)
  }

  function renamePrefixEmoji(emoji) {
    setRenameValue(prev => {
      const rest = prev.replace(/^\p{Extended_Pictographic}+\s*/u, '').trimStart()
      return `${emoji} ${rest}`.slice(0, RENAME_MAX)
    })
    renameModalRef.current?.focus()
  }

  function renameClear() {
    setRenameValue('')
    renameModalRef.current?.focus()
  }

  // ── Group rename ────────────────────────────────────────────────────────
  function startGroupRename(gid) {
    const group = tabGroups[gid]
    if (!group) return
    setEditingGroupId(gid)
    setEditingGroupValue(group.name)
    setTimeout(() => { groupRenameInputRef.current?.select() }, 50)
  }

  function commitGroupRename(gid) {
    const name = editingGroupValue.trim()
    if (name) dispatch({ type: 'GROUP_RENAME', groupId: gid, name })
    setEditingGroupId(null)
  }

  // ── Tab actions ─────────────────────────────────────────────────────────
  function switchTab(key) {
    dispatch({ type: 'SWITCH_TAB', key })
  }

  function newTab(pipeline = false) {
    if (pipeline) dispatch({ type: 'SET_PIPELINE_PENDING', value: true })
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
    setNewTabSheetOpen(false)
  }

  // ── Sufixo "(2)" para abas do mesmo projeto ─────────────────────────────
  const pathKeys = React.useMemo(() => {
    const map = {}
    tabOrder.forEach(k => {
      const p = tabs[k]?.path
      if (p) (map[p] = map[p] || []).push(k)
    })
    return map
  }, [tabOrder, tabs])

  const displayName = React.useCallback((k) => {
    const tb = tabs[k]
    if (!tb) return ''
    const arr = pathKeys[tb.path] || []
    if (arr.length <= 1) return tb.name
    const idx = arr.indexOf(k)
    return idx === 0 ? tb.name : `${tb.name} (${idx + 1})`
  }, [tabs, pathKeys])

  // ── Drag & drop ─────────────────────────────────────────────────────────
  function onDragOver(overKey) {
    if (!dragKey.current || dragKey.current === overKey) return
    const newOrder = tabOrder.filter(k => k !== dragKey.current)
    const idx = newOrder.indexOf(overKey)
    newOrder.splice(idx, 0, dragKey.current)
    if (newOrder.join() !== tabOrder.join()) {
      dispatch({ type: 'TAB_REORDER', tabOrder: newOrder })
    }
  }

  function startTouchDrag(e, key) {
    const t = e.touches[0]
    dragStartX.current = t.clientX
    dragStartY.current = t.clientY
    dragMoved.current = false
    dragHoldTimer.current = setTimeout(() => {
      dragKey.current = key
      setArmedKey(key)
      dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] })
      haptic(30)
    }, 300)
  }

  useEffect(() => {
    function handleTouchMove(e) {
      if (!dragKey.current) {
        if (dragHoldTimer.current && e.touches.length) {
          const t = e.touches[0]
          if (Math.abs(t.clientX - dragStartX.current) > 8 || Math.abs(t.clientY - dragStartY.current) > 8) {
            clearTimeout(dragHoldTimer.current)
            dragHoldTimer.current = null
            setArmedKey(null)
          }
        }
        return
      }
      e.preventDefault()
      const t = e.touches[0]
      const tabEls = [...document.querySelectorAll('.tab')]
      let insertBefore = null
      for (const el of tabEls) {
        if (el.dataset.key === dragKey.current) continue
        const r = el.getBoundingClientRect()
        if (t.clientX < r.left + r.width / 2) { insertBefore = el.dataset.key; break }
      }
      const newOrder = tabOrder.filter(k => k !== dragKey.current)
      if (insertBefore) { newOrder.splice(newOrder.indexOf(insertBefore), 0, dragKey.current) }
      else { newOrder.push(dragKey.current) }
      if (newOrder.join() !== tabOrder.join()) {
        dragMoved.current = true
        dispatch({ type: 'TAB_REORDER', tabOrder: newOrder })
      }
    }

    function handleTouchEnd() {
      clearTimeout(dragHoldTimer.current)
      dragHoldTimer.current = null
      setArmedKey(null)
      if (dragKey.current) {
        const key = dragKey.current
        dragKey.current = null
        dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] })
        // Segurou (armou) mas NÃO arrastou → abre o menu de ações rápidas.
        if (!dragMoved.current) {
          haptic(15)
          setActionKey(key)
        }
      }
    }

    document.addEventListener('touchmove', handleTouchMove, { passive: false })
    document.addEventListener('touchend', handleTouchEnd)
    return () => {
      document.removeEventListener('touchmove', handleTouchMove)
      document.removeEventListener('touchend', handleTouchEnd)
    }
  }, [tabOrder, dispatch])

  // ── Context menu helpers ────────────────────────────────────────────────
  function openTabCtx(e, tabKey) {
    e.preventDefault()
    e.stopPropagation()
    setCtxMenu({ x: e.clientX, y: e.clientY, tabKey })
  }

  function openGroupCtx(e, groupId) {
    e.preventDefault()
    e.stopPropagation()
    setCtxMenu({ x: e.clientX, y: e.clientY, groupId })
  }

  // ── Long-press no chip de grupo (mobile) ────────────────────────────────
  // Segurar o grupo abre o mesmo menu do clique-direito (cor, nova aba,
  // renomear, filtros de status, excluir).
  function startGroupTouch(e, gid) {
    const t = e.touches[0]
    dragStartX.current = t.clientX
    dragStartY.current = t.clientY
    groupLongPressed.current = false
    clearTimeout(groupHoldTimer.current)
    groupHoldTimer.current = setTimeout(() => {
      groupHoldTimer.current = null
      groupLongPressed.current = true
      haptic(30)
      setCtxMenu({ x: t.clientX, y: t.clientY, groupId: gid })
    }, 350)
  }
  function moveGroupTouch(e) {
    if (!groupHoldTimer.current || !e.touches.length) return
    const t = e.touches[0]
    if (Math.abs(t.clientX - dragStartX.current) > 8 || Math.abs(t.clientY - dragStartY.current) > 8) {
      clearTimeout(groupHoldTimer.current)
      groupHoldTimer.current = null
    }
  }
  function endGroupTouch() {
    clearTimeout(groupHoldTimer.current)
    groupHoldTimer.current = null
  }

  function createGroupWithTab(tabKey) {
    const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
    dispatch({ type: 'GROUP_CREATE', groupId, name: 'Novo grupo', tabKey })
    setCtxMenu(null)
    setActionKey(null)
    setTimeout(() => startGroupRename(groupId), 80)
  }

  // ── Ordenação por status ────────────────────────────────────────────────
  // Ativos primeiro (planejando→melhorando), depois não iniciados, finalizados
  // por último. Sort estável preserva a ordem manual dentro do mesmo status.
  const STATUS_SORT_RANK = { planejando: 0, implementando: 1, melhorando: 2, finalizado: 4 }
  function statusRankOf(k) {
    const t = tabTags[k]
    return t ? (STATUS_SORT_RANK[t] ?? 3) : 3
  }
  // eslint-disable-next-line no-unused-vars
  function orderTabs(keys) {
    if (!sortByStatus) return keys
    return keys
      .map((k, i) => [k, i])
      .sort((a, b) => (statusRankOf(a[0]) - statusRankOf(b[0])) || (a[1] - b[1]))
      .map(([k]) => k)
  }

  // Conta quantas abas há em cada status dentro de um conjunto de keys.
  const countStatuses = React.useCallback((keys) => {
    const c = {}
    for (const k of keys) { const t = tabTags[k]; if (t) c[t] = (c[t] || 0) + 1 }
    return c
  }, [tabTags])

  // Modo foco: oculta a barra de abas (depois de todos os hooks acima —
  // hooks não podem ser condicionais/pulados entre renders).
  if (focusMode) return null

  // (ungroupedKeys e groupSegments foram substituídos por visibleTabKeys/hiddenTabCount abaixo)

  // Contagem global de status (para o resumo no topo).
  // eslint-disable-next-line no-unused-vars
  const globalStatusCounts = countStatuses(tabOrder)

  // ── Detecta se uma aba está "antiga" (sem atividade há mais de 7 dias) ──
  function tabIsOld(k) {
    const items = tabs[k]?.items || []
    const lastTs = [...items].reverse().find(i => i.ts)?.ts
    if (!lastTs) return false
    return (Date.now() / 1000 - lastTs) > 7 * 24 * 3600
  }

  // ── Render de uma aba ───────────────────────────────────────────────────
  function renderTab(k, groupColor) {
    const tb = tabs[k]
    if (!tb) return null
    const isActive = k === activeKey
    const isDragging = k === dragKey.current
    const hasDraft = !isActive && tabDrafts?.[k]
    const hasRemoteDraft = !isActive && !!tabServerDrafts?.[k]
    const tabCost = (usageData.tab_usd || {})[k]
    const isOld = !isActive && tabIsOld(k)
    // Verifica se há contextos ativos para esta aba (global, projeto ou sessão)
    const hasGlobalCtx = (contexts.global || []).some(c => c.enabled)
    const tabPathNorm = (tb.path || '').toLowerCase().replace(/\//g, '\\')
    const projectCtxList = Object.entries(contexts.projects || {}).find(([np]) =>
      np.toLowerCase() === tabPathNorm
    )
    const hasProjectCtx = projectCtxList ? projectCtxList[1].some(c => c.enabled) : false
    const hasSessionCtx = ((contexts.sessions || {})[k] || []).some(c => c.enabled)
    const hasActiveContexts = hasGlobalCtx || hasProjectCtx || hasSessionCtx

    // Prefixo de emoji para badges de estado (manter para a lógica de exibição)
    let pre = ''
    if (tb.busy) pre = '⏳ '
    else if (tb.unread && !isActive) pre = '🟢 '
    else if (tb.permId && !isActive) pre = '⚠ '
    else if (hasRemoteDraft) pre = '✏️ '  // outro dispositivo está digitando nesta aba
    else if (hasDraft) pre = '✏️ '

    const dotColor = resolveTabDot(tb, tabTags[k], isActive, hasDraft || hasRemoteDraft)

    const baseCls = [
      'tab', // mantém para querySelector do drag-drop
      'group flex min-w-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-sm transition-colors',
      'focus:outline-none cursor-pointer select-none',
      isActive
        ? 'tab--active bg-zinc-800 text-zinc-100'
        : 'text-zinc-400 hover:bg-zinc-900 hover:text-zinc-200',
      isDragging ? 'opacity-40' : '',
      k === armedKey ? 'opacity-60' : '',
    ].filter(Boolean).join(' ')

    // Tooltip: nome + primeira mensagem + custo
    const tooltipParts = [tb.name]
    if (tb.firstMessage) tooltipParts.push(`💬 "${tb.firstMessage.slice(0, 80)}${tb.firstMessage.length > 80 ? '…' : ''}"`)
    if (tabCost > 0) tooltipParts.push(`💰 gasto: ${formatCost(tabCost)}`)
    if (isOld) tooltipParts.push('🕰 conversa antiga (>7 dias)')
    const tabTitle = tooltipParts.join('\n')

    return (
      <div
        key={k}
        className={baseCls}
        data-key={k}
        draggable
        title={tabTitle}
        style={groupColor ? { '--group-color': groupColor, borderLeft: `2px solid ${groupColor}`, paddingLeft: '8px' } : undefined}
        onClick={() => { if (!dragKey.current) switchTab(k) }}
        onContextMenu={e => openTabCtx(e, k)}
        onDragStart={e => {
          dragKey.current = k
          e.dataTransfer.effectAllowed = 'move'
          setTimeout(() => dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] }), 0)
        }}
        onDragOver={e => { e.preventDefault(); onDragOver(k) }}
        onDrop={e => e.preventDefault()}
        onDragEnd={() => { dragKey.current = null; dispatch({ type: 'TAB_REORDER', tabOrder: [...tabOrder] }) }}
        onTouchStart={e => startTouchDrag(e, k)}
      >
        {/* Dot de status */}
        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dotColor}`} />

        {/* Label / input de rename */}
        {editingKey === k ? (
          <input
            ref={renameInputRef}
            className="trename-input"
            value={editingValue}
            onChange={e => setEditingValue(e.target.value)}
            onBlur={() => commitRename(k)}
            onKeyDown={e => {
              if (e.key === 'Enter') { e.preventDefault(); commitRename(k) }
              if (e.key === 'Escape') setEditingKey(null)
            }}
            onClick={e => e.stopPropagation()}
          />
        ) : (
          <>
            <span
              className="truncate max-w-[9rem]"
              onDoubleClick={e => { e.stopPropagation(); startRename(k) }}
              title="Duplo clique para renomear"
            >
              {pre + displayName(k)}
              {tb.ports && tb.ports.length > 0 && (
                <span className="tab-port-dot" title={tb.ports.map(p => ':' + p).join(', ')}>🔌</span>
              )}
              {tb.termRunning && (
                <span className="tab-term-dot" title="Terminal rodando"> ●</span>
              )}
              {hasActiveContexts && (
                <span className="tab-ctx-dot" title="Contextos fixos ativos"> 📌</span>
              )}
            </span>
            {/* Referência do projeto — sempre visível quando a aba foi renomeada */}
            {(() => {
              const projFolder = (tb.path || '').replace(/[\\/]+$/, '').split(/[\\/]/).pop() || ''
              if (!projFolder || projFolder === tb.name) return null
              return (
                <span
                  className="tab-proj"
                  title={`Projeto: ${projFolder}\n${tb.path || ''}`}
                  onDoubleClick={e => { e.stopPropagation(); startRename(k) }}
                >
                  {projFolder}
                </span>
              )
            })()}
            {/* Badge de custo da sessão */}
            {tabCost > 0 && (
              <span className="tab-cost-badge" title={`Gasto desta sessão: ${formatCost(tabCost)}`}>
                {formatCost(tabCost)}
              </span>
            )}
            {/* Badge de sessão antiga (>7 dias sem atividade) */}
            {isOld && (
              <span className="tab-old-badge" title="Sem atividade há mais de 7 dias">🕰</span>
            )}
          </>
        )}

        {/* Botão fechar — sempre visível na aba ativa, hover nas outras */}
        <button
          className={[
            'shrink-0 rounded p-0.5 transition-colors',
            'text-zinc-500 hover:text-zinc-200',
            isActive ? 'opacity-100' : 'opacity-0 group-hover:opacity-100',
          ].join(' ')}
          onClick={e => { e.stopPropagation(); if (!dragKey.current) closeTab(k) }}
          title="Fechar aba"
        >
          <X size={12} />
        </button>
      </div>
    )
  }

  // ── Render do chip de grupo (mantido para contexto/menus futuros) ───────
  // eslint-disable-next-line no-unused-vars
  function renderGroupChip(gid, group, tabCount, collapsed, hiddenCount = 0) {
    return (
      <div
        key={`chip-${gid}`}
        className={`tab-group-chip${collapsed ? ' collapsed' : ''}${dragOverGroupId === gid ? ' drag-over' : ''}`}
        style={{ '--group-color': group.color }}
        title={collapsed ? `${group.name} — clique para expandir` : `${group.name} — clique para recolher`}
        draggable
        onClick={() => {
          if (groupLongPressed.current) { groupLongPressed.current = false; return }
          dispatch({ type: 'GROUP_TOGGLE_COLLAPSE', groupId: gid })
        }}
        onContextMenu={e => openGroupCtx(e, gid)}
        onTouchStart={e => startGroupTouch(e, gid)}
        onTouchMove={moveGroupTouch}
        onTouchEnd={endGroupTouch}
        onDragStart={e => { e.stopPropagation(); dragGroupKey.current = gid; e.dataTransfer.effectAllowed = 'move' }}
        onDragOver={e => {
          e.preventDefault()
          if (dragGroupKey.current && dragGroupKey.current !== gid) {
            const newOrder = tabGroupOrder.filter(g => g !== dragGroupKey.current)
            const idx = newOrder.indexOf(gid)
            newOrder.splice(idx, 0, dragGroupKey.current)
            dispatch({ type: 'GROUP_REORDER', tabGroupOrder: newOrder })
          } else if (dragKey.current) {
            setDragOverGroupId(gid)
          }
        }}
        onDragLeave={() => setDragOverGroupId(null)}
        onDrop={e => {
          e.preventDefault()
          dragGroupKey.current = null
          if (dragKey.current) {
            dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: dragKey.current, groupId: gid })
            dragKey.current = null
          }
          setDragOverGroupId(null)
        }}
        onDragEnd={() => {
          dragGroupKey.current = null
          dispatch({ type: 'GROUP_REORDER', tabGroupOrder: [...tabGroupOrder] })
        }}
      >
        <span className="tgchip-dot" />
        {editingGroupId === gid ? (
          <input
            ref={groupRenameInputRef}
            className="tgchip-rename"
            value={editingGroupValue}
            onChange={e => setEditingGroupValue(e.target.value)}
            onBlur={() => commitGroupRename(gid)}
            onKeyDown={e => {
              if (e.key === 'Enter') { e.preventDefault(); commitGroupRename(gid) }
              if (e.key === 'Escape') setEditingGroupId(null)
            }}
            onClick={e => e.stopPropagation()}
          />
        ) : (
          <span
            className="tgchip-name"
            onDoubleClick={e => { e.stopPropagation(); startGroupRename(gid) }}
          >
            {group.name}
          </span>
        )}
        {collapsed && <span className="tgchip-count">({tabCount})</span>}
        {(() => {
          const counts = countStatuses(tabOrder.filter(k => tabGroupAssign[k] === gid))
          const present = TAG_ORDER.filter(t => counts[t])
          if (!present.length) return null
          return (
            <span className="tgchip-status" title={present.map(t => `${counts[t]} ${TAG_META[t].label}`).join(' · ')}>
              {present.map(t => (
                <span key={t} className="tgchip-status-dot" style={{ background: TAG_META[t].color }}>
                  {counts[t] > 1 ? counts[t] : ''}
                </span>
              ))}
            </span>
          )
        })()}
        {hiddenCount > 0 && (
          <span
            className="tgchip-filter"
            title={`${hiddenCount} aba(s) oculta(s) por filtro de tag — clique com o botão direito para ajustar`}
          >
            👁️{hiddenCount}
          </span>
        )}
        <span className="tgchip-arrow">{collapsed ? '▸' : '▾'}</span>
      </div>
    )
  }

  // ── Context menu ────────────────────────────────────────────────────────
  function renderCtxMenu() {
    if (!ctxMenu) return null
    const menuW = 200
    const menuH = 240
    const x = Math.min(ctxMenu.x, window.innerWidth - menuW - 8)
    const y = ctxMenu.y + menuH > window.innerHeight ? ctxMenu.y - menuH : ctxMenu.y

    return (
      <div
        className="ctx-menu"
        style={{ left: x, top: y }}
        onMouseDown={e => e.stopPropagation()}
        onTouchStart={e => e.stopPropagation()}
      >
        {ctxMenu.tabKey && (() => {
          const k = ctxMenu.tabKey
          const tb = tabs[k]
          const cost = (usageData.tab_usd || {})[k]
          return (
            <>
              <div className="ctx-tabinfo">
                <div className="ctx-tabinfo-name">{tb?.name || displayName(k)}</div>
                {folderName(k) && folderName(k) !== tb?.name && (
                  <div className="ctx-proj-folder">📁 {folderName(k)}</div>
                )}
                {tb?.path && (
                  <div className="ctx-proj-path" title="Clique para copiar" onClick={() => copyPath(k)}>
                    {tb.path} <span className="ctx-copy">⧉</span>
                  </div>
                )}
                <div className="ctx-meta">
                  <ModelBadge model={tb?.model} />
                  {cost > 0 && <span className="ctx-cost" title="Gasto desta sessão">{formatCost(cost)}</span>}
                </div>
              </div>
              {renderGroupItems(groupMenuItems(k, () => setCtxMenu(null)), 'ctx')}
              <div className="ctx-sep" />
              <div className="ctx-label">Status</div>
              {TAG_ORDER.map(t => (
                <button
                  key={t}
                  className={`ctx-item${tabTags[k] === t ? ' ctx-active' : ''}`}
                  onClick={() => setTag(k, tabTags[k] === t ? '' : t)}
                >
                  <span className="ctx-dot" style={{ background: TAG_META[t].color }} />
                  {TAG_META[t].label}
                  {tabTags[k] === t && <span className="ctx-check">✓</span>}
                </button>
              ))}
              {tabTags[k] && (
                <button className="ctx-item ctx-muted" onClick={() => setTag(k, '')}>
                  Remover status
                </button>
              )}
              <div className="ctx-sep" />
              {tabActionItems(k, () => setCtxMenu(null)).map((a, i) => (
                <React.Fragment key={i}>
                  {a.sepBefore && <div className="ctx-sep" />}
                  {a.href ? (
                    <a className="ctx-item" href={a.href} download onClick={() => setCtxMenu(null)}>
                      {a.icon} {a.label}
                    </a>
                  ) : (
                    <button className={`ctx-item${a.danger ? ' ctx-danger' : ''}`} onClick={a.onClick}>
                      {a.icon} {a.label}
                    </button>
                  )}
                </React.Fragment>
              ))}
            </>
          )
        })()}

        {ctxMenu.groupId && (() => {
          const gid = ctxMenu.groupId
          const group = tabGroups[gid]
          if (!group) return null
          return (
            <>
              <div className="ctx-header">
                <span className="ctx-dot" style={{ background: group.color }} />
                {group.name}
              </div>
              <div className="ctx-colors">
                {GROUP_COLORS.map(c => (
                  <button
                    key={c}
                    className={'ctx-color-dot' + (group.color === c ? ' active' : '')}
                    style={{ background: c }}
                    onClick={() => { dispatch({ type: 'GROUP_SET_COLOR', groupId: gid, color: c }); setCtxMenu(null) }}
                    title={c}
                  />
                ))}
              </div>
              <button className="ctx-item ctx-new" onClick={() => {
                dispatch({ type: 'SET_PENDING_NEW_GROUP', groupId: gid })
                dispatch({ type: 'SET_OPENING_NEW', value: true })
                dispatch({ type: 'SET_SCREEN', screen: 'picker' })
                setCtxMenu(null)
              }}>
                ＋ Nova aba neste grupo
              </button>
              <button className="ctx-item" onClick={() => { startGroupRename(gid); setCtxMenu(null) }}>
                ✏️ Renomear grupo
              </button>
              <div className="ctx-sep" />
              <div className="ctx-section-label">Ocultar abas por status</div>
              {TAG_ORDER.map(t => {
                const hidden = (tagFilters[gid] || []).includes(t)
                return (
                  <button
                    key={t}
                    className={`ctx-item${hidden ? ' ctx-active' : ''}`}
                    onClick={() => dispatch({ type: 'TOGGLE_GROUP_TAG_FILTER', groupId: gid, tag: t })}
                  >
                    <span className="ctx-dot" style={{ background: TAG_META[t].color }} />
                    {hidden ? 'Mostrar' : 'Ocultar'} {TAG_META[t].label}
                    {hidden && <span className="ctx-check">✓</span>}
                  </button>
                )
              })}
              {(tagFilters[gid] || []).length > 0 && (
                <button className="ctx-item ctx-muted" onClick={() => dispatch({ type: 'CLEAR_GROUP_TAG_FILTERS', groupId: gid })}>
                  Mostrar todas as abas
                </button>
              )}
              <div className="ctx-sep" />
              <button className="ctx-item ctx-danger" onClick={() => {
                if (confirm(`Excluir grupo "${group.name}"? As abas permanecem abertas.`)) {
                  dispatch({ type: 'GROUP_DELETE', groupId: gid })
                }
                setCtxMenu(null)
              }}>
                🗑 Excluir grupo
              </button>
            </>
          )
        })()}
      </div>
    )
  }

  // ── Action sheet de long-press (mobile) ─────────────────────────────────
  function renderActionSheet() {
    if (!actionKey) return null
    const tb = tabs[actionKey]
    if (!tb) return null
    const k = actionKey
    const close = () => setActionKey(null)
    return (
      <div className="menu-overlay" onClick={close}>
        <div className="menu-sheet" onClick={e => e.stopPropagation()} {...actionSwipe}>
          <div className="menu-handle" />
          <div className="menu-tabinfo">
            <div className="menu-section-title">{tb.name}</div>
            {folderName(k) && folderName(k) !== tb.name && (
              <div className="menu-proj-folder">📁 {folderName(k)}</div>
            )}
            {tb.path && (
              <div className="menu-proj-path" title="Tocar para copiar" onClick={() => copyPath(k)}>
                {tb.path} <span className="ctx-copy">⧉</span>
              </div>
            )}
            <div className="menu-meta">
              <ModelBadge model={tb.model} />
              {(usageData.tab_usd || {})[k] > 0 && (
                <span className="menu-cost" title="Gasto desta sessão">
                  {formatCost((usageData.tab_usd || {})[k])}
                </span>
              )}
            </div>
          </div>
          {renderGroupItems(groupMenuItems(k, close), 'menu')}
          <div className="menu-status-row">
            {TAG_ORDER.map(t => {
              const on = tabTags[k] === t
              return (
                <button
                  key={t}
                  className={`menu-status-chip${on ? ' on' : ''}`}
                  style={on ? { background: TAG_META[t].color, borderColor: TAG_META[t].color } : { borderColor: TAG_META[t].color }}
                  onClick={() => { api('/api/tag', { key: k, tag: on ? '' : t }).catch(() => {}); haptic(8) }}
                >
                  {TAG_META[t].label}
                </button>
              )
            })}
          </div>
          {tabActionItems(k, close).map((a, i) => (
            a.href ? (
              <a key={i} className="menu-item" href={a.href} download onClick={close}>
                {a.icon} {a.label}
              </a>
            ) : (
              <button
                key={i}
                className={`menu-item${a.warn ? ' menu-item--warn' : ''}${a.danger ? ' menu-item--danger' : ''}`}
                onClick={a.onClick}
              >
                {a.icon} {a.label}
              </button>
            )
          ))}
        </div>
      </div>
    )
  }

  // Banner de sugestão de status (auto-avanço): pede um toque para confirmar.
  function renderTagSuggest() {
    const s = state.tagSuggest
    if (!s || !tabs[s.key] || !TAG_META[s.tag]) return null
    const meta = TAG_META[s.tag]
    const tabName = tabs[s.key].name || 'aba'
    return (
      <div className="tag-suggest" role="status">
        <span className="tag-suggest-dot" style={{ background: meta.color }} />
        <span className="tag-suggest-msg">
          Marcar <b>{tabName}</b> como <b>{meta.label}</b>?
        </span>
        <button
          className="tag-suggest-yes"
          style={{ background: meta.color }}
          onClick={() => { setTag(s.key, s.tag); dispatch({ type: 'TAG_SUGGEST_CLEAR' }) }}
        >
          Sim
        </button>
        <button
          className="tag-suggest-no"
          title="Agora não"
          onClick={() => dispatch({ type: 'TAG_SUGGEST_DISMISS' })}
        >
          ✕
        </button>
      </div>
    )
  }

  if (tabOrder.length === 0) return null

  // eslint-disable-next-line no-unused-vars
  const totalCost = Object.values(usageData.tab_usd || {}).reduce((s, v) => s + (Number(v) || 0), 0)

  // ── Janela de 3 abas visíveis centrada na aba ativa ────────────────────
  const MAX_VISIBLE = 3
  const computeVisibleTabKeys = () => {
    if (tabOrder.length <= MAX_VISIBLE) return tabOrder
    const activeIdx = tabOrder.indexOf(activeKey)
    if (activeIdx === -1) return tabOrder.slice(0, MAX_VISIBLE)
    let start = Math.max(0, activeIdx - 1)
    let end = start + MAX_VISIBLE
    if (end > tabOrder.length) { end = tabOrder.length; start = Math.max(0, end - MAX_VISIBLE) }
    return tabOrder.slice(start, end)
  }
  const visibleTabKeys = computeVisibleTabKeys()
  const hiddenTabCount = tabOrder.length - visibleTabKeys.length

  // ── Painel de overflow com todas as abas ───────────────────────────────
  function renderOverflowPanel() {
    const query = overflowSearch.toLowerCase().trim()
    const filtered = tabOrder.filter(k => {
      if (!query) return true
      const name = (tabs[k]?.name || '').toLowerCase()
      const first = (tabs[k]?.firstMessage || '').toLowerCase()
      return name.includes(query) || first.includes(query)
    })
    const ungroupedFiltered = filtered.filter(k => {
      const gid = tabGroupAssign[k]
      return !gid || !tabGroups[gid]
    })
    const groupedFiltered = tabGroupOrder
      .filter(gid => tabGroups[gid])
      .map(gid => ({
        gid,
        group: tabGroups[gid],
        keys: filtered.filter(k => tabGroupAssign[k] === gid),
      }))
      .filter(g => g.keys.length > 0)

    return (
      <div
        ref={overflowRef}
        style={{
          position: 'absolute',
          top: 'calc(100% + 6px)',
          left: '50%',
          transform: 'translateX(-50%)',
          zIndex: 300,
          background: 'rgb(24 24 27)',
          border: '1px solid rgb(63 63 70)',
          borderRadius: 10,
          padding: 8,
          minWidth: 240,
          maxWidth: 320,
          maxHeight: '70vh',
          overflowY: 'auto',
          boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
        }}
        onMouseDown={e => e.stopPropagation()}
        onTouchStart={e => e.stopPropagation()}
      >
        {/* Campo de busca */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 8, padding: '5px 8px', background: 'rgb(39 39 42)', borderRadius: 7 }}>
          <Search size={13} style={{ color: 'rgb(113 113 122)', flexShrink: 0 }} />
          <input
            autoFocus
            value={overflowSearch}
            onChange={e => setOverflowSearch(e.target.value)}
            placeholder="Buscar aba…"
            style={{ flex: 1, background: 'transparent', border: 'none', outline: 'none', fontSize: 13, color: 'rgb(228 228 231)' }}
            onKeyDown={e => { if (e.key === 'Escape') { setOverflowOpen(false); setOverflowSearch('') } }}
          />
          {overflowSearch && (
            <button
              onClick={() => setOverflowSearch('')}
              style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(113 113 122)', padding: 0, display: 'flex' }}
            >
              <X size={12} />
            </button>
          )}
        </div>

        {/* Abas sem grupo */}
        {ungroupedFiltered.map(k => {
          const tb = tabs[k]
          if (!tb) return null
          const isActive = k === activeKey
          const dot = resolveTabDot(tb, tabTags[k], isActive)
          return (
            <button
              key={k}
              onClick={() => { switchTab(k); setOverflowOpen(false); setOverflowSearch('') }}
              style={{
                display: 'flex', alignItems: 'center', gap: 8,
                width: '100%', padding: '7px 8px', borderRadius: 7,
                background: isActive ? 'rgb(39 39 42)' : 'transparent',
                border: 'none', cursor: 'pointer', textAlign: 'left',
                color: isActive ? 'rgb(228 228 231)' : 'rgb(161 161 170)',
                fontSize: 13,
              }}
              className={!isActive ? 'hover:bg-zinc-800 hover:text-zinc-200' : ''}
            >
              <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dot}`} style={{ width: 6, height: 6, flexShrink: 0 }} />
              <span style={{ flex: 1, overflow: 'hidden', minWidth: 0 }}>
                <span style={{ display: 'block', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {displayName(k)}
                </span>
                {tabs[k]?.firstMessage && (
                  <span style={{ display: 'block', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontSize: 11, color: 'rgb(82 82 91)', fontStyle: 'italic' }}>
                    {tabs[k].firstMessage.slice(0, 60)}{tabs[k].firstMessage.length > 60 ? '…' : ''}
                  </span>
                )}
              </span>
              {tabTags[k] && (
                <span style={{ fontSize: 10, color: TAG_META[tabTags[k]]?.color, flexShrink: 0 }}>
                  {TAG_META[tabTags[k]]?.label}
                </span>
              )}
            </button>
          )
        })}

        {/* Abas agrupadas */}
        {groupedFiltered.map(({ gid, group, keys }) => (
          <React.Fragment key={gid}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '6px 8px 3px', marginTop: ungroupedFiltered.length > 0 ? 4 : 0 }}>
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: group.color, flexShrink: 0 }} />
              <span style={{ fontSize: 11, fontWeight: 600, color: 'rgb(113 113 122)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                {group.name}
              </span>
            </div>
            {keys.map(k => {
              const tb = tabs[k]
              if (!tb) return null
              const isActive = k === activeKey
              const dot = resolveTabDot(tb, tabTags[k], isActive)
              return (
                <button
                  key={k}
                  onClick={() => { switchTab(k); setOverflowOpen(false); setOverflowSearch('') }}
                  style={{
                    display: 'flex', alignItems: 'center', gap: 8,
                    width: '100%', padding: '7px 8px 7px 16px', borderRadius: 7,
                    background: isActive ? 'rgb(39 39 42)' : 'transparent',
                    border: 'none', cursor: 'pointer', textAlign: 'left',
                    color: isActive ? 'rgb(228 228 231)' : 'rgb(161 161 170)',
                    fontSize: 13,
                    borderLeft: `2px solid ${group.color}`,
                    marginLeft: 8,
                  }}
                  className={!isActive ? 'hover:bg-zinc-800 hover:text-zinc-200' : ''}
                >
                  <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dot}`} style={{ width: 6, height: 6, flexShrink: 0 }} />
                  <span style={{ flex: 1, overflow: 'hidden', minWidth: 0 }}>
                    <span style={{ display: 'block', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {displayName(k)}
                    </span>
                    {tb.firstMessage && (
                      <span style={{ display: 'block', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontSize: 11, color: 'rgb(82 82 91)', fontStyle: 'italic' }}>
                        {tb.firstMessage.slice(0, 60)}{tb.firstMessage.length > 60 ? '…' : ''}
                      </span>
                    )}
                  </span>
                  {tabTags[k] && (
                    <span style={{ fontSize: 10, color: TAG_META[tabTags[k]]?.color, flexShrink: 0 }}>
                      {TAG_META[tabTags[k]]?.label}
                    </span>
                  )}
                </button>
              )
            })}
          </React.Fragment>
        ))}

        {filtered.length === 0 && (
          <div style={{ padding: '12px 8px', textAlign: 'center', color: 'rgb(82 82 91)', fontSize: 13 }}>
            Nenhuma aba encontrada
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="tabbar-wrap on" style={{ flexDirection: 'column', alignItems: 'stretch' }}>
      {/* ── Linha principal de abas ────────────────────────────────────── */}
      <div
        className="flex items-center gap-1 pr-2 pl-0 py-1.5"
        style={{ borderBottom: '1px solid rgb(39 39 42)', background: 'rgb(9 9 11)', minHeight: 40 }}
      >
        {/* Botão de toggle do sidebar */}
        <button
          onClick={() => {
            if (window.innerWidth < 900) {
              dispatch({ type: 'SIDEBAR_TOGGLE' })
            } else {
              dispatch({ type: 'SET_SIDEBAR' })
            }
          }}
          title="Alternar painel lateral"
          aria-label="Alternar painel lateral"
          className="shrink-0 rounded-md p-1.5 text-zinc-500 transition-colors hover:bg-zinc-800 hover:text-zinc-300 focus:outline-none"
          style={{ background: 'transparent', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center' }}
        >
          <PanelLeft size={16} />
        </button>

        {/* Abas visíveis — overflow:hidden garante que não extravasem para fora */}
        <div style={{ flex: 1, minWidth: 0, overflow: 'hidden', display: 'flex', alignItems: 'center', gap: 4 }}>
          {visibleTabKeys.map(k => {
            const gid = tabGroupAssign[k]
            const groupColor = (gid && tabGroups[gid]) ? tabGroups[gid].color : null
            return renderTab(k, groupColor)
          })}
        </div>

        {/* Botão +N — fora do container overflow:hidden para dropdown não ser cortado */}
        {hiddenTabCount > 0 && (
          <div style={{ position: 'relative', flexShrink: 0 }}>
            <button
              ref={overflowBtnRef}
              onClick={() => { setOverflowOpen(v => !v); setOverflowSearch('') }}
              title={`${hiddenTabCount} aba(s) oculta(s) — clique para ver todas`}
              style={{
                padding: '3px 9px', borderRadius: 8, fontSize: 12, fontWeight: 600,
                background: overflowOpen ? 'rgb(63 63 70)' : 'rgb(39 39 42)',
                border: '1px solid rgb(63 63 70)',
                color: 'rgb(161 161 170)', cursor: 'pointer',
                transition: 'background 0.15s, color 0.15s',
                whiteSpace: 'nowrap',
              }}
              className="hover:bg-zinc-700 hover:text-zinc-200"
            >
              +{hiddenTabCount}
            </button>
            {overflowOpen && renderOverflowPanel()}
          </div>
        )}

        {/* Aba fechada recentemente */}
        {recentlyClosed.length > 0 && (
          <button
            onClick={reopenLastClosed}
            title={'↩ Reabrir: ' + (recentlyClosed[0]?.name || 'aba fechada')}
            className="shrink-0 rounded-md border border-zinc-800 px-2 py-1 text-xs text-zinc-500 hover:border-zinc-700 hover:text-zinc-300 transition-colors focus:outline-none"
            style={{ background: 'transparent', cursor: 'pointer', whiteSpace: 'nowrap', flexShrink: 0 }}
          >
            ↩ {(recentlyClosed[0]?.name || 'aba').slice(0, 14)}
          </button>
        )}

        {/* Nova aba */}
        <button
          onClick={() => setNewTabSheetOpen(true)}
          title="Nova aba"
          className="shrink-0 rounded-md p-1.5 text-zinc-500 transition-colors hover:bg-zinc-800 hover:text-zinc-300 focus:outline-none"
          style={{ background: 'transparent', border: 'none', cursor: 'pointer', display: 'flex', alignItems: 'center' }}
        >
          <Plus size={16} />
        </button>
      </div>

      {/* Sheet nova aba */}
      {newTabSheetOpen && (
        <div className="menu-overlay" onClick={() => setNewTabSheetOpen(false)}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()}>
            <div className="menu-handle" />
            <div className="menu-section-title">Abrir novo projeto como…</div>
            <button className="menu-item" onClick={() => newTab(false)}>
              🗨️ Modo Normal
            </button>
            <button className="menu-item" onClick={() => newTab(true)} style={{ color: '#d8b4fe' }}>
              🏭 Linha de Produção
            </button>
          </div>
        </div>
      )}

      {renderCtxMenu()}
      {renderActionSheet()}
      {renderTagSuggest()}

      {/* Modal de contextos fixos */}
      {contextModalKey && (
        <ContextModal
          tabKey={contextModalKey}
          onClose={() => setContextModalKey(null)}
        />
      )}

      {/* Modal de renomear aba (#1/#2/#5/#6) */}
      {renameModal && tabs[renameModal] && (
        <>
          <div className="trn-overlay" onClick={() => setRenameModal(null)} />
          <div className="trn-modal" role="dialog" aria-modal="true" aria-labelledby="trn-title">
            <div className="trn-title" id="trn-title">Renomear aba</div>
            <div className="trn-proj" title={tabs[renameModal].path}>
              📁 Projeto: {projFolderOf(renameModal)}
            </div>
            <div className="trn-chips" aria-label="Emojis">
              {RENAME_EMOJIS.map(e => (
                <button key={e} type="button" className="trn-chip"
                        onClick={() => renamePrefixEmoji(e)} aria-label={`Emoji ${e}`}>{e}</button>
              ))}
            </div>
            <div className="trn-inrow">
              <input
                ref={renameModalRef}
                className="trn-input"
                type="text"
                value={renameValue}
                maxLength={RENAME_MAX}
                autoFocus
                autoCapitalize="off"
                autoCorrect="off"
                spellCheck={false}
                placeholder={projFolderOf(renameModal)}
                onChange={e => setRenameValue(e.target.value.slice(0, RENAME_MAX))}
                onKeyDown={e => {
                  if (e.key === 'Enter') { e.preventDefault(); commitRename(renameModal) }
                  if (e.key === 'Escape') setRenameModal(null)
                }}
                aria-label="Nome da aba"
              />
              {renameValue && (
                <button type="button" className="trn-clear" onClick={renameClear}
                        aria-label="Limpar nome (voltar ao nome da pasta)">×</button>
              )}
            </div>
            <label className="trn-check">
              <input type="checkbox" checked={renameRemember}
                     onChange={e => setRenameRemember(e.target.checked)} />
              Lembrar este nome para o projeto
            </label>
            <div className="trn-actions">
              <button className="trn-btn" onClick={() => setRenameModal(null)}>Cancelar</button>
              <button className="trn-btn trn-primary" onClick={() => commitRename(renameModal)}>Salvar</button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
