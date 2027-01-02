import BgBadge from './BgBadge'
import React, { useRef, useEffect, useLayoutEffect, useState } from 'react'
import { useApp } from '../context/AppContext'
import useNav from '../hooks/useNav'
import useTabActions from '../hooks/useTabActions'
import useNativeWindows from '../hooks/useNativeWindows'
import { withShortcut } from '../hooks/shortcuts'
import { MessageSquare, LayoutGrid, Plus, Terminal, Settings, Sun, Moon, Menu, Search, X, ChevronDown, ChevronRight, ChevronLeft, GripVertical, Pencil, Trash2, CheckSquare, Square, AlignLeft, User, Bot, MoreHorizontal, PanelLeft, Smartphone, House } from 'lucide-react'
import { formatCost, api } from '../api'
import useMediaQuery from '../hooks/useMediaQuery'
import useAutoHideScrollbar from '../hooks/useAutoHideScrollbar'
import { haptic } from '../utils/haptics'
import ClosedTabsSection from './ClosedTabsSection'
import { SidebarFileTabs } from './files/FileTabsList'
import { projectLabel as fileProjectLabel } from '../utils/overview'
import { useMobileLinkAvailable } from './MobileLinkModal'
import { useUiActions } from '../context/UiActionsContext'
import useUpdate from '../hooks/useUpdate'
import OrbitaIcon from './OrbitaIcon'
import MiddleEllipsis from './MiddleEllipsis'
import Icon from './Icon'
import TabTag, { tagRest } from './TabTag'
import ProjectGroupHeader from './ProjectGroupHeader'
import SidebarBrains from './obrain/SidebarBrains'
import { useAuthContext } from '../context/AuthContext'
import { FolderOpen as ArqFolderOpen } from 'lucide-react'
import ModeSwitch from './ModeSwitch'   // P10.1.25
import SidebarHome, { useHomePending } from './SidebarHome'   // P10.1.36
import SidebarArquivos, { RailArquivos } from './arquivos/SidebarArquivos'   // P10.1.42
import './arquivos/arquivos.css'
import { uiModeOf, abasTarget } from '../utils/startScreen'
import { useBrainCfg, obrainSet, useObrain } from './obrain/obrainStore'
import { useExecRuns } from './obrain/execStore'
import { brainTabCounts } from '../utils/sidebarModes'
import { indicatorLabels } from '../utils/brainTabs'
import { usePendingCounts, pendingCount } from './obrain/pendingCountStore'
import './obrain/obrain.css'
import useHideEmptyGroups from '../hooks/useHideEmptyGroups'
import { visibleGroupIds } from '../utils/emptyGroups'
import useGroupByProject from '../hooks/useGroupByProject'
import { groupKeysByProject } from '../utils/projectGroups'

// P10.1.36 — Início recolhido: Nova aba + pendências (o botão mostra o total e expande a barra, onde a lista é clicável).
// Componente de módulo (não definido dentro do render) para o hook de dados não remontar a cada pintura.
function RailHome({ railButton, onExpand, onNewTab }) {
  const { shown } = useHomePending()
  const total = shown.reduce((n, i) => n + i.count, 0)
  return (
    <div className="rail-section" data-testid="rail-home">
      {railButton({ k: 'h-nova', icon: <Plus size={20} />, tip: withShortcut('Nova aba', 'newTab'), onClick: onNewTab })}
      {railButton({ k: 'h-pend', icon: <CheckSquare size={20} />, tip: total ? `${total} pendência(s) — expandir a barra` : 'Nada pendente', onClick: onExpand, count: total })}
    </div>
  )
}

/**
 * Sidebar vertical — desktop (≥900px) sempre visível (colapsável),
 * mobile: overlay deslizante quando state.sidebarOpen === true.
 */
export default function Sidebar() {
  const nw = useNativeWindows()   // P1.4: janelas nativas (só no app desktop local)
  const { state, dispatch } = useApp()
  const {
    theme, tabs, tabOrder, activeKey, usageData,
    sseDisconnected, sidebarCollapsed, sidebarWidth, sidebarOpen,
    tabGroups = {}, tabGroupAssign = {}, tabGroupOrder = [], collapsedGroups = [],
  } = state
  const { screen, badge, goChat, goOverview, newTab, openMenu } = useNav()
  const mode = uiModeOf(state)   // P10.1.36: cada modo (Início | Abas | Brain) tem a sua barra; rodapé e cabeçalho são comuns
  const byProject = useGroupByProject()   // P44: agrupar abas do mesmo projeto (por aparelho)
  const hideEmpty = useHideEmptyGroups()  // P57: ocultar grupos vazios (por aparelho)
  const shownGroupIds = visibleGroupIds(tabGroupOrder, { groups: tabGroups, assign: tabGroupAssign, tabs, hide: hideEmpty.on, keep: state.pendingNewGroupId })
  const { closeTab, duplicateTab, renameTab, renameProject } = useTabActions()
  const { invoke } = useUiActions()
  // Versao nova disponivel: bolinha discreta no icone de Configuracoes (a secao Atualizacoes fica la)
  const { st: updSt } = useUpdate({ poll: true })
  const updNew = !!(updSt && updSt.supported && updSt.local !== false && updSt.available)
  const settingsTip = updNew ? `Configurações — nova versão ${updSt.available.version} em Atualizações` : 'Configurações'
  const settingsIcon = (size) => (
    <span style={{ position: 'relative', display: 'inline-flex' }}>
      <Settings size={size} />
      {updNew && <span aria-label="Nova versão disponível" style={{
        position: 'absolute', top: -2, right: -3, width: 8, height: 8, borderRadius: '50%',
        background: '#3b82f6', boxShadow: '0 0 0 2px var(--bg, var(--z900))' }} />}
    </span>
  )
  const mobileLinkOk = useMobileLinkAvailable()
  const openMobileLink = () => invoke('openMobileLink')
  const dragging = useRef(false)
  const sidebarRef = useRef(null)
  const listScrollRef = useAutoHideScrollbar()   // auto-hide da scrollbar da lista

  // ── Busca e criação de grupo ───────────────────────────────────────────
  const [search, setSearch] = useState('')
  const [searchMode, setSearchMode] = useState('tabs') // 'tabs' | 'messages'
  const [msgScope, setMsgScope] = useState('active')   // 'active' | 'all'
  const [creatingGroup, setCreatingGroup] = useState(false)
  const [newGroupName, setNewGroupName] = useState('')
  const newGroupInputRef = useRef(null)

  // ── Rail (sidebar colapsada) ───────────────────────────────────────────
  const [railGroupPopover, setRailGroupPopover] = useState(null) // { gid, rect }
  const [railSearchOpen, setRailSearchOpen] = useState(null)     // { rect } | null
  const [railSearchTerm, setRailSearchTerm] = useState('')
  const railSearchInputRef = useRef(null)

  // ── Renomear grupo inline ──────────────────────────────────────────────
  const [renamingGroupId, setRenamingGroupId] = useState(null)
  const [renameValue, setRenameValue] = useState('')
  const renameInputRef = useRef(null)

  const startRename = (gid, currentName, e) => {
    e?.preventDefault()
    e?.stopPropagation()
    setRenamingGroupId(gid)
    setRenameValue(currentName)
    setTimeout(() => { renameInputRef.current?.focus(); renameInputRef.current?.select() }, 30)
  }

  const commitRename = (gid) => {
    const name = renameValue.trim()
    if (name) dispatch({ type: 'GROUP_RENAME', groupId: gid, name })
    setRenamingGroupId(null)
  }

  // ── Hover nos grupos ───────────────────────────────────────────────────
  const [hoveredGroupId, setHoveredGroupId] = useState(null)

  // ── Drag-and-drop: reordenar GRUPOS ───────────────────────────────────
  const [dragGroupId, setDragGroupId] = useState(null)
  const [dragOverGroupId, setDragOverGroupId] = useState(null)

  const onGroupDragStart = (e, gid) => {
    setDragGroupId(gid)
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/plain', 'grp:' + gid)
  }

  const onGroupDragOver = (e, gid) => {
    e.preventDefault()
    if (gid !== dragGroupId) setDragOverGroupId(gid)
  }

  const onGroupDrop = (e, targetGid) => {
    e.preventDefault()
    if (!dragGroupId || dragGroupId === targetGid) {
      setDragGroupId(null); setDragOverGroupId(null); return
    }
    const newOrder = [...tabGroupOrder]
    const from = newOrder.indexOf(dragGroupId)
    const to = newOrder.indexOf(targetGid)
    if (from < 0 || to < 0) { setDragGroupId(null); setDragOverGroupId(null); return }
    newOrder.splice(from, 1)
    newOrder.splice(to, 0, dragGroupId)
    dispatch({ type: 'GROUP_REORDER', tabGroupOrder: newOrder })
    setDragGroupId(null); setDragOverGroupId(null)
  }

  const onGroupDragEnd = () => {
    setDragGroupId(null); setDragOverGroupId(null)
  }

  // ── Drag-and-drop: reordenar ABAS ─────────────────────────────────────
  const [dragTabKey, setDragTabKey] = useState(null)
  const [dragOverTabKey, setDragOverTabKey] = useState(null)

  const onTabDragStart = (e, key) => {
    e.stopPropagation()
    setDragTabKey(key)
    e.dataTransfer.effectAllowed = 'move'
    e.dataTransfer.setData('text/plain', 'tab:' + key)
  }

  const onTabDragOver = (e, key) => {
    e.preventDefault()
    e.stopPropagation()
    if (key !== dragTabKey) setDragOverTabKey(key)
  }

  const onTabDrop = (e, targetKey) => {
    e.preventDefault()
    e.stopPropagation()
    if (!dragTabKey || dragTabKey === targetKey) {
      setDragTabKey(null); setDragOverTabKey(null); return
    }
    const newOrder = tabOrder.filter(k => k !== dragTabKey)
    const idx = newOrder.indexOf(targetKey)
    if (idx < 0) { setDragTabKey(null); setDragOverTabKey(null); return }
    newOrder.splice(idx, 0, dragTabKey)
    dispatch({ type: 'TAB_REORDER', tabOrder: newOrder })
    setDragTabKey(null); setDragOverTabKey(null)
  }

  const onTabDragEnd = () => {
    setDragTabKey(null); setDragOverTabKey(null)
  }

  // ── Multi-seleção de abas ──────────────────────────────────────────────
  const [selectMode, setSelectMode] = useState(false)
  const [selected, setSelected] = useState(new Set())
  const [showMoveMenu, setShowMoveMenu] = useState(false)
  const lastSelectedKey = useRef(null)

  const toggleSelect = (key, shiftKey = false) => {
    setSelected(prev => {
      const next = new Set(prev)
      if (shiftKey && lastSelectedKey.current) {
        // Shift+Click: seleciona range entre último clicado e este
        const allKeys = tabOrder
        const fromIdx = allKeys.indexOf(lastSelectedKey.current)
        const toIdx = allKeys.indexOf(key)
        if (fromIdx >= 0 && toIdx >= 0) {
          const [start, end] = fromIdx < toIdx ? [fromIdx, toIdx] : [toIdx, fromIdx]
          for (let i = start; i <= end; i++) next.add(allKeys[i])
        }
      } else {
        if (next.has(key)) next.delete(key)
        else next.add(key)
      }
      lastSelectedKey.current = key
      return next
    })
  }

  const cancelSelectMode = () => {
    setSelectMode(false)
    setSelected(new Set())
    setShowMoveMenu(false)
    lastSelectedKey.current = null
  }

  const deleteSelected = async () => {
    if (selected.size === 0) return
    const count = selected.size
    const keys = [...selected]
    cancelSelectMode()
    for (const key of keys) {
      await closeTab(key, { silent: true })
    }
    dispatch({
      type: 'SET_FLASH',
      flash: { text: `${count} aba${count > 1 ? 's' : ''} fechada${count > 1 ? 's' : ''} — reabra em "Fechadas recentemente"`, duration: 5000 },
    })
  }

  const moveSelectedToGroup = (groupId) => {
    for (const key of selected) {
      dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: key, groupId })
    }
    const count = selected.size
    const groupName = tabGroups[groupId]?.name || 'grupo'
    dispatch({
      type: 'SET_FLASH',
      flash: { text: `${count} aba${count > 1 ? 's' : ''} movida${count > 1 ? 's' : ''} para "${groupName}"`, duration: 3000 },
    })
    cancelSelectMode()
  }

  // ── Hover nas abas ─────────────────────────────────────────────────────
  const [hoveredTabKey, setHoveredTabKey] = useState(null)

  // ── Menu de contexto (botão direito / long press nas abas) ─────────────
  // mobile (<768px): bottom sheet ; desktop: popover com detecção de colisão
  const isPhone = useMediaQuery('(max-width: 767px)')
  const [ctxMenu, setCtxMenu] = useState(null) // { x, y, key }
  const [ctxGroup, setCtxGroup] = useState(null) // menu de contexto de GRUPO { x, y, gid }
  const [sheetView, setSheetView] = useState('main') // 'main' | 'groups' | 'confirmClose' | 'newgroup'
  const [pressedKey, setPressedKey] = useState(null) // feedback visual durante long press
  const [sheetDragY, setSheetDragY] = useState(0) // arrasto elástico do bottom-sheet
  const sheetDragStart = useRef(null)
  const longPressTimer = useRef(null)
  const longPressActive = useRef(false)
  const longPressStart = useRef(null) // { x, y } posição inicial do toque
  const ctxMenuOpenedAt = useRef(0) // timestamp para ignorar eventos imediatos após abrir

  const openCtxMenu = (e, key) => {
    e.preventDefault()
    e.stopPropagation()
    ctxMenuOpenedAt.current = Date.now()
    setSheetView('main')
    setCtxMenu({ x: e.clientX, y: e.clientY, key })
  }

  // Abre o menu a partir de um elemento (botão "⋯"), ancorando no retângulo dele
  const openCtxMenuFromEl = (el, key) => {
    const r = el?.getBoundingClientRect?.()
    ctxMenuOpenedAt.current = Date.now()
    setSheetView('main')
    setCtxMenu({ x: r ? r.right : 0, y: r ? r.bottom : 0, key })
  }

  const startLongPress = (key, touchX, touchY) => {
    longPressActive.current = false
    longPressStart.current = { x: touchX, y: touchY }
    setPressedKey(key)
    longPressTimer.current = setTimeout(() => {
      longPressActive.current = true
      haptic(10)
      ctxMenuOpenedAt.current = Date.now()
      setPressedKey(null)
      setSheetView('main')
      setCtxMenu({ x: touchX, y: touchY, key })
    }, 450)
  }

  const cancelLongPress = () => {
    clearTimeout(longPressTimer.current)
    longPressTimer.current = null
    longPressStart.current = null
    setPressedKey(null)
  }

  // Cancela o long press só se o dedo mover mais de ~10px (não conflita com scroll)
  const maybeCancelLongPress = (touchX, touchY) => {
    const s = longPressStart.current
    if (!s) return
    if (Math.abs(touchX - s.x) > 10 || Math.abs(touchY - s.y) > 10) cancelLongPress()
  }

  // Fecha o menu — mas ignora eventos que chegam nos 400ms após abrir (touch sintético)
  const closeCtxMenu = () => {
    if (Date.now() - ctxMenuOpenedAt.current < 400) return
    setCtxMenu(null)
    setCtxGroup(null)
    setSheetView('main')
  }

  // Fecha o sheet imediatamente (overlay / swipe / escolha de ação), resetando estado
  const hardCloseSheet = () => {
    setCtxMenu(null)
    setCtxGroup(null)
    setSheetView('main')
    setSheetDragY(0)
  }

  // ── Menu de contexto de GRUPO (long press / ⋯ no cabeçalho do grupo) ────
  const openCtxGroupFromEl = (el, gid) => {
    const r = el?.getBoundingClientRect?.()
    ctxMenuOpenedAt.current = Date.now()
    setSheetView('main')
    setCtxGroup({ x: r ? r.right : 0, y: r ? r.bottom : 0, gid })
  }
  const startLongPressGroup = (gid, touchX, touchY) => {
    longPressActive.current = false
    longPressStart.current = { x: touchX, y: touchY }
    longPressTimer.current = setTimeout(() => {
      longPressActive.current = true
      haptic(10)
      ctxMenuOpenedAt.current = Date.now()
      setSheetView('main')
      setCtxGroup({ x: touchX, y: touchY, gid })
    }, 450)
  }

  // ── Arrasto elástico do bottom-sheet (handle segue o dedo) ─────────────
  const sheetDrag = {
    onTouchStart(e) { sheetDragStart.current = e.touches[0].clientY; setSheetDragY(0) },
    onTouchMove(e) {
      if (sheetDragStart.current == null) return
      const dy = e.touches[0].clientY - sheetDragStart.current
      setSheetDragY(Math.max(0, dy))
    },
    onTouchEnd() {
      if (sheetDragStart.current != null && sheetDragY > 100) { hardCloseSheet(); return }
      sheetDragStart.current = null
      setSheetDragY(0)
    },
  }

  // ── Renomear aba inline ────────────────────────────────────────────────
  const [renamingTabKey, setRenamingTabKey] = useState(null)
  const [renameTabValue, setRenameTabValue] = useState('')
  const renameTabInputRef = useRef(null)

  const startTabRename = (key, e) => {
    e?.preventDefault(); e?.stopPropagation()
    closeCtxMenu()
    setRenamingTabKey(key)
    setRenameTabValue(tabs[key]?.name || '')
    setTimeout(() => { renameTabInputRef.current?.focus(); renameTabInputRef.current?.select() }, 30)
  }

  const commitTabRename = (key) => {
    const label = renameTabValue.trim()
    if (label) api('/api/rename', { key, label }).catch(() => {})
    setRenamingTabKey(null)
  }

  useEffect(() => {
    if (!ctxMenu && !ctxGroup) return
    const close = () => closeCtxMenu()
    const onKey = e => { if (e.key === 'Escape') close() }
    window.addEventListener('mousedown', close)
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('mousedown', close)
      window.removeEventListener('keydown', onKey)
    }
  }, [ctxMenu, ctxGroup]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Popover desktop: detecção de colisão (flip + shift + size) ──────────
  // Equivalente a Floating UI flip+shift+size, sem dependência externa.
  function computeCollision(anchor, el) {
    const M = 8 // margem da viewport
    const vw = window.innerWidth, vh = window.innerHeight
    const rect = el.getBoundingClientRect()
    const w = rect.width, h = rect.height
    // Horizontal: abre à direita; se não couber, alinha à esquerda do ponto
    let left = anchor.x
    if (left + w > vw - M) left = anchor.x - w
    left = Math.max(M, Math.min(left, vw - w - M))
    // Vertical: abre abaixo; se não couber (e houver mais espaço acima), abre acima
    const below = vh - anchor.y
    const above = anchor.y
    let top, maxHeight
    if (h <= below - M || below >= above) {
      top = anchor.y
      maxHeight = vh - top - M
    } else {
      maxHeight = above - M
      top = Math.max(M, anchor.y - Math.min(h, maxHeight))
    }
    top = Math.max(M, Math.min(top, vh - M - Math.min(h, maxHeight)))
    return { left, top, maxHeight }
  }

  // Popover de ABA
  const ctxPopRef = useRef(null)
  const [popPos, setPopPos] = useState(null)
  useLayoutEffect(() => {
    if (!ctxMenu || isPhone) { setPopPos(null); return }
    const recalc = () => { if (ctxPopRef.current) setPopPos(computeCollision(ctxMenu, ctxPopRef.current)) }
    recalc()
    window.addEventListener('resize', recalc)
    return () => window.removeEventListener('resize', recalc)
  }, [ctxMenu, isPhone])

  // Popover de GRUPO
  const ctxGroupPopRef = useRef(null)
  const [groupPopPos, setGroupPopPos] = useState(null)
  useLayoutEffect(() => {
    if (!ctxGroup || isPhone) { setGroupPopPos(null); return }
    const recalc = () => { if (ctxGroupPopRef.current) setGroupPopPos(computeCollision(ctxGroup, ctxGroupPopRef.current)) }
    recalc()
    window.addEventListener('resize', recalc)
    return () => window.removeEventListener('resize', recalc)
  }, [ctxGroup, isPhone])

  // Foco no bottom-sheet ao abrir (acessibilidade / focus trap básico)
  const sheetRef = useRef(null)
  useEffect(() => {
    if (isPhone && (ctxMenu || ctxGroup)) {
      const t = setTimeout(() => sheetRef.current?.focus(), 40)
      return () => clearTimeout(t)
    }
  }, [isPhone, ctxMenu, ctxGroup, sheetView])
  // Mantém o foco dentro do sheet (Tab circula entre os botões)
  const trapSheetTab = (e) => {
    if (e.key !== 'Tab' || !sheetRef.current) return
    const f = sheetRef.current.querySelectorAll('button, input, [tabindex]:not([tabindex="-1"])')
    if (!f.length) return
    const first = f[0], last = f[f.length - 1]
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
  }

  // ── Misc ───────────────────────────────────────────────────────────────
  const collapsed = sidebarCollapsed
  // eslint-disable-next-line no-unused-vars
  const toggleCollapse = () => dispatch({ type: 'SET_SIDEBAR' })
  const closeMobile = () => dispatch({ type: 'SIDEBAR_CLOSE' })
  const toggleTheme = () =>
    dispatch({ type: 'SET_THEME', theme: theme === 'light' ? 'dark' : 'light' })

  // eslint-disable-next-line no-unused-vars
  const activeTab = activeKey ? tabs[activeKey] : null

  useEffect(() => {
    if (!sidebarOpen) return
    function onKey(e) { if (e.key === 'Escape') closeMobile() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [sidebarOpen]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!selectMode) return
    function onKey(e) { if (e.key === 'Escape') cancelSelectMode() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selectMode]) // eslint-disable-line react-hooks/exhaustive-deps

  // Fecha popovers do rail com Esc / clique fora
  useEffect(() => {
    if (!railGroupPopover && !railSearchOpen) return
    function closeAll() { setRailGroupPopover(null); setRailSearchOpen(null) }
    function onKey(e) { if (e.key === 'Escape') closeAll() }
    function onDown(e) {
      if (e.target.closest?.('[data-rail-popover]') || e.target.closest?.('[data-rail-btn]')) return
      closeAll()
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener('mousedown', onDown)
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('mousedown', onDown) }
  }, [railGroupPopover, railSearchOpen])

  useEffect(() => {
    if (railSearchOpen) setTimeout(() => railSearchInputRef.current?.focus(), 30)
    else setRailSearchTerm('')
  }, [railSearchOpen])

  // Fecha popovers do rail ao expandir a sidebar
  useEffect(() => {
    if (!collapsed) { setRailGroupPopover(null); setRailSearchOpen(null) }
  }, [collapsed])

  // ── Resize por arraste da borda direita (desktop) ──────────────────────
  function onDragStart(e) {
    e.preventDefault()
    dragging.current = true
    const move = ev => {
      if (!dragging.current) return
      dispatch({ type: 'SET_SIDEBAR_WIDTH', width: ev.clientX })
    }
    const up = () => {
      dragging.current = false
      window.removeEventListener('mousemove', move)
      window.removeEventListener('mouseup', up)
    }
    window.addEventListener('mousemove', move)
    window.addEventListener('mouseup', up)
  }

  function switchTo(key) {
    dispatch({ type: 'SWITCH_TAB', key })
    closeMobile()
  }

  // Cor por fase do pipeline (usada no dot da aba)
  const PIPELINE_STAGE_COLOR = {
    criando_plano: '#93c5fd',
    implementando:  '#fdba74',
    testando:       '#c084fc',
    sugerindo:      '#fde68a',
    melhorias:      '#d8b4fe',
    finalizado:     '#86efac',
  }

  function tabDotStyle(tb, isActive) {
    if (tb.busy) return { cls: 'bg-emerald-400', color: null }
    if (tb.pipeline?.active && tb.pipeline?.stage) {
      const c = PIPELINE_STAGE_COLOR[tb.pipeline.stage]
      if (c) return { cls: '', color: c }
    }
    if (tb.unread && !isActive) return { cls: 'bg-emerald-400', color: null }
    if (tb.permId && !isActive) return { cls: 'bg-amber-400', color: null }
    return { cls: isActive ? 'bg-zinc-500' : 'bg-zinc-700', color: null }
  }

  // ── Busca de mensagens ─────────────────────────────────────────────────
  function getMessageResults(query, scope) {
    const q = query.toLowerCase().trim()
    if (!q) return []
    const keys = scope === 'active' ? (activeKey ? [activeKey] : []) : tabOrder
    const results = []
    for (const key of keys) {
      const tab = tabs[key]
      if (!tab) continue
      for (let i = 0; i < (tab.items || []).length; i++) {
        const item = tab.items[i]
        if (item.type !== 'user' && item.type !== 'assistant') continue
        const text = typeof item.text === 'string' ? item.text : ''
        const idx = text.toLowerCase().indexOf(q)
        if (idx < 0) continue
        results.push({ tabKey: key, tabName: tab.name || key, itemIndex: i, text, type: item.type, matchIdx: idx })
        if (results.length >= 60) return results
      }
    }
    return results
  }

  function highlightSnippet(text, query, matchIdx) {
    const RADIUS = 60
    const start = Math.max(0, matchIdx - RADIUS)
    const end = Math.min(text.length, matchIdx + query.length + RADIUS)
    const snippet = (start > 0 ? '…' : '') + text.slice(start, end) + (end < text.length ? '…' : '')
    const relIdx = matchIdx - start + (start > 0 ? 1 : 0) // +1 for "…"
    const before = snippet.slice(0, relIdx)
    const match = snippet.slice(relIdx, relIdx + query.length)
    const after = snippet.slice(relIdx + query.length)
    return { before, match, after }
  }

  const msgResults = searchMode === 'messages' && search.trim()
    ? getMessageResults(search, msgScope)
    : []

  // ── Render de uma linha de aba (reutilizado em grouped e ungrouped) ────
  function renderTab(key, { indented = false, groupColor = null } = {}) {
    const tb = tabs[key]
    if (!tb) return null
    const isActive = key === activeKey && screen !== 'files'
    const cost = (usageData.tab_usd || {})[key]
    const { cls: dotCls, color: dotColor } = tabDotStyle(tb, isActive)
    const isHov = hoveredTabKey === key
    const isDragging = dragTabKey === key
    const isDragOver = dragOverTabKey === key && dragTabKey !== key

    return (
      <div
        key={key}
        data-tab-key={key}
        draggable
        onDragStart={e => onTabDragStart(e, key)}
        onDragOver={e => onTabDragOver(e, key)}
        onDrop={e => onTabDrop(e, key)}
        onDragEnd={onTabDragEnd}
        onMouseEnter={() => setHoveredTabKey(key)}
        onMouseLeave={() => setHoveredTabKey(null)}
        onContextMenu={e => openCtxMenu(e, key)}
        onTouchStart={e => {
          const t = e.touches[0]
          startLongPress(key, t.clientX, t.clientY)
        }}
        onTouchEnd={e => {
          cancelLongPress()
          // Se foi long press, bloqueia o clique/mousedown sintético do browser
          if (longPressActive.current) {
            e.preventDefault()
            e.stopPropagation()
            longPressActive.current = false
          }
        }}
        onTouchMove={e => {
          const t = e.touches[0]
          maybeCancelLongPress(t.clientX, t.clientY)
        }}
        style={{
          position: 'relative',
          opacity: isDragging ? 0.4 : 1,
          transition: 'opacity 0.15s, transform 0.12s',
          transform: pressedKey === key ? 'scale(0.98)' : 'none',
          userSelect: 'none',
          WebkitUserSelect: 'none',
          WebkitTouchCallout: 'none',
          touchAction: 'pan-y',
        }}
      >
        {/* Indicador de drop */}
        {isDragOver && (
          <div style={{ height: 2, background: groupColor || 'var(--z500)', borderRadius: 2, margin: '1px 4px' }} />
        )}
        <div
          onClick={e => {
            if (selectMode) { toggleSelect(key, e.shiftKey); return }
            switchTo(key)
          }}
          title={tb.path || tb.name}
          style={{
            display: 'flex', alignItems: 'center', gap: indented ? 7 : 8,
            padding: indented ? '5px 6px 5px 20px' : '6px 6px',
            borderRadius: 7, cursor: 'pointer',
            background: selectMode && selected.has(key) ? 'var(--purple-dim)' : isActive ? 'var(--z800)' : isHov ? 'var(--z900)' : 'transparent',
            color: isActive ? 'var(--z200)' : 'var(--z500)',
            fontSize: indented ? 12 : 13,
            transition: 'background 0.15s, color 0.15s',
            borderLeft: indented && groupColor ? `2px solid ${groupColor}` : undefined,
            marginLeft: indented ? 8 : 0,
            boxSizing: 'border-box',
            outline: selectMode && selected.has(key) ? '1px solid rgb(139 92 246 / 0.5)' : undefined,
          }}
        >
          {selectMode ? (
            selected.has(key)
              ? <CheckSquare size={13} style={{ color: 'rgb(167 139 250)', flexShrink: 0 }} />
              : <Square size={13} style={{ color: 'var(--z600)', flexShrink: 0 }} />
          ) : (
            <span
              className={`shrink-0 rounded-full ${dotCls}`}
              style={{ width: indented ? 5 : 6, height: indented ? 5 : 6, flexShrink: 0, ...(dotColor ? { background: dotColor } : {}) }}
            />
          )}
          {renamingTabKey === key ? (
            <input
              ref={renameTabInputRef}
              value={renameTabValue}
              onChange={e => setRenameTabValue(e.target.value)}
              onClick={e => e.stopPropagation()}
              onKeyDown={e => {
                e.stopPropagation()
                if (e.key === 'Enter') commitTabRename(key)
                if (e.key === 'Escape') setRenamingTabKey(null)
              }}
              onBlur={() => commitTabRename(key)}
              style={{
                flex: 1, background: 'var(--z800)', border: '1px solid var(--z600)',
                borderRadius: 4, padding: '1px 5px', fontSize: 12, color: 'var(--z200)',
                outline: 'none', minWidth: 0,
              }}
            />
          ) : (
            <span
              onDoubleClick={e => { e.stopPropagation(); startTabRename(key, e) }}
              style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', cursor: 'text' }}
            >
              {tb.busy ? <><Icon name="working" />{" "}</> : tb.unread && !isActive ? <><Icon name="dot-ok" />{" "}</> : tb.permId && !isActive ? <><Icon name="warn" />{" "}</> : ''}
              <TabTag name={tb.name} /><MiddleEllipsis text={tagRest(tb.name)} />
              {(() => {
                const runningAgents = Object.values(tb.agents || {}).filter(a => a.status === 'running').length
                return runningAgents > 0 ? <span style={{ marginLeft: 4, fontSize: 10, color: 'rgb(99 102 241)', fontWeight: 600 }}>⟳{runningAgents}</span> : null
              })()}
            </span>
          )}
          {renamingTabKey !== key && <BgBadge tab={tb} />}
          {/* Custo */}
          {cost > 0 && (
            <span style={{ fontSize: 10, color: 'var(--z600)', flexShrink: 0 }}>{formatCost(cost)}</span>
          )}
          {/* Botão "⋯" — alternativa ao long press (sempre no phone, no hover no desktop) */}
          {!selectMode && renamingTabKey !== key && (isPhone || isHov) && (
            <button
              onClick={e => { e.stopPropagation(); openCtxMenuFromEl(e.currentTarget, key) }}
              onContextMenu={e => { e.preventDefault(); e.stopPropagation() }}
              title="Opções da aba"
              style={{
                background: 'none', border: 'none', cursor: 'pointer',
                color: 'var(--z500)', padding: '2px 2px', borderRadius: 4,
                display: 'flex', alignItems: 'center', flexShrink: 0,
              }}
              className="hover:text-zinc-200"
            >
              <MoreHorizontal size={14} />
            </button>
          )}
        </div>
      </div>
    )
  }

  // ── Menu de contexto das abas ──────────────────────────────────────────
  const ctxTabKey = ctxMenu?.key
  const ctxTab = ctxTabKey ? tabs[ctxTabKey] : null
  const ctxCurrentGroup = ctxTabKey ? tabGroupAssign[ctxTabKey] : null
  const hasGroups = tabGroupOrder.some(gid => tabGroups[gid])
  const ctxGroupList = tabGroupOrder.filter(gid => tabGroups[gid])

  // Menu de contexto de GRUPO
  const ctxGroupId = ctxGroup?.gid
  const ctxGroupData = ctxGroupId ? tabGroups[ctxGroupId] : null

  // ── Ações de ABA (lógica inalterada) ──────────────────────────────────
  const actAssignGroup = (gid, isCurrent) => {
    dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: ctxTabKey, groupId: isCurrent ? null : gid })
    closeCtxMenu()
  }
  const actRemoveFromGroup = () => {
    const prevGroupId = ctxCurrentGroup
    dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: ctxTabKey, groupId: null })
    dispatch({
      type: 'SET_FLASH',
      flash: {
        text: 'Aba removida do grupo', duration: 4000,
        action: { label: 'Desfazer', fn: () => dispatch({ type: 'GROUP_ASSIGN_TAB', tabKey: ctxTabKey, groupId: prevGroupId }) },
      },
    })
    closeCtxMenu()
  }
  // Desktop: prompt() nativo ; Mobile: sub-tela com input inline (sem prompt)
  const actCreateGroupPrompt = () => {
    const name = prompt('Nome do novo grupo:')
    if (!name?.trim()) return
    const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
    dispatch({ type: 'GROUP_CREATE', groupId, name: name.trim(), tabKey: ctxTabKey })
    closeCtxMenu()
  }
  const submitNewGroup = () => {
    const name = newGroupName.trim() || 'Novo grupo'
    const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
    dispatch({ type: 'GROUP_CREATE', groupId, name, tabKey: ctxTabKey })
    setNewGroupName('')
    hardCloseSheet()
  }
  const actDuplicate = () => { duplicateTab(ctxTabKey); closeCtxMenu(); closeMobile() }
  const actOpenWindow = () => { nw.openTab(ctxTabKey); closeCtxMenu(); closeMobile() }
  const actMoveWindow = () => { nw.moveTab(ctxTabKey); closeCtxMenu(); closeMobile() }
  // P45: "Abrir arquivos" -> aba Arquivos do projeto desta aba (uma por projeto; se já existir, foca nela)
  const actOpenFiles = () => {
    if (ctxTab?.path) dispatch({ type: 'FILES_OPEN', project: ctxTab.path, name: fileProjectLabel(ctxTab) })
    hardCloseSheet(); closeCtxMenu(); closeMobile()
  }
  // Menu/sheet: modal global de nome (bottom sheet no celular). O inline fica no duplo clique (PC).
  const actRename = () => { renameTab(ctxTabKey); closeCtxMenu(); closeMobile() }
  const actRenameProject = () => { renameProject(ctxTabKey); closeCtxMenu(); closeMobile() }
  // Fecha aba: no mobile mostra confirmação dentro do sheet quando há histórico/ocupada
  const actCloseTab = () => {
    const needConfirm = !!ctxTab?.busy   // fechar não perde mais nada; só confirma se ocupada
    if (isPhone && needConfirm) { setSheetView('confirmClose'); return }
    closeTab(ctxTabKey); closeCtxMenu()
  }
  const actCloseConfirmed = () => { closeTab(ctxTabKey, { skipConfirm: true }); hardCloseSheet() }

  // ── Ações de GRUPO ────────────────────────────────────────────────────
  const actGroupNewTab = () => { dispatch({ type: 'SET_PENDING_NEW_GROUP', groupId: ctxGroupId }); newTab(); closeCtxMenu(); closeMobile() }
  // Grupo cujas abas são todas do mesmo projeto: "Renomear projeto" vale para ele
  const groupProjectTabKey = (() => {
    if (!ctxGroupId) return null
    const keys = tabOrder.filter(k => tabGroupAssign[k] === ctxGroupId && tabs[k]?.path)
    if (!keys.length) return null
    const first = String(tabs[keys[0]].path).toLowerCase()
    return keys.every(k => String(tabs[k].path).toLowerCase() === first) ? keys[0] : null
  })()
  const actGroupRenameProject = () => { if (groupProjectTabKey) renameProject(groupProjectTabKey); closeCtxMenu(); closeMobile() }
  const actGroupRename = () => { const g = ctxGroupData; closeCtxMenu(); if (g) startRename(ctxGroupId, g.name) }
  const actGroupDelete = () => {
    const g = ctxGroupData
    if (g && window.confirm(`Excluir grupo "${g.name}"?`)) dispatch({ type: 'GROUP_DELETE', groupId: ctxGroupId })
    closeCtxMenu()
  }

  // ── Popover desktop (flip/shift/size) ─────────────────────────────────
  const menuBtnStyle = (color = 'var(--z400)') => ({
    display: 'flex', alignItems: 'center', gap: 8, width: '100%', padding: '6px 12px',
    background: 'none', border: 'none', cursor: 'pointer', textAlign: 'left', color, fontSize: 12,
  })
  const popChrome = (pos, ref) => ({
    ref,
    className: 'sb-scroll',
    onMouseDown: e => e.stopPropagation(),
    role: 'menu',
    style: {
      position: 'fixed', zIndex: 9999,
      left: (pos?.left ?? 0), top: (pos?.top ?? 0),
      width: 200, maxHeight: pos?.maxHeight, overflowY: 'auto',
      visibility: pos ? 'visible' : 'hidden',
      background: 'var(--z900)', border: '1px solid var(--z700)', borderRadius: 8,
      padding: '4px 0', boxShadow: '0 8px 24px rgba(0,0,0,0.5)', fontSize: 12,
    },
  })
  const desktopPopover = ctxMenu && ctxTab && !isPhone && (
    <div {...popChrome(popPos, ctxPopRef)} aria-label={`Opções da aba ${ctxTab.name}`}>
      <div style={{ padding: '5px 12px 6px', color: 'var(--z600)', fontSize: 11, borderBottom: '1px solid var(--z800)', marginBottom: 3, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
        {ctxTab.name}
      </div>
      {hasGroups && (
        <>
          <div style={{ padding: '3px 12px 2px', fontSize: 10, color: 'var(--z700)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Mover para grupo</div>
          {ctxGroupList.map(gid => {
            const g = tabGroups[gid]
            const isCurrent = ctxCurrentGroup === gid
            return (
              <button key={gid} role="menuitem" onClick={() => actAssignGroup(gid, isCurrent)} style={menuBtnStyle(isCurrent ? 'var(--z200)' : 'var(--z400)')} className="hover:bg-zinc-800">
                <span style={{ width: 8, height: 8, borderRadius: '50%', background: g.color, flexShrink: 0 }} />
                <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{g.name}</span>
                {isCurrent && <span style={{ fontSize: 10, color: 'var(--z600)' }}><Icon name="check" /> atual</span>}
              </button>
            )
          })}
          {ctxCurrentGroup && (
            <button role="menuitem" onClick={actRemoveFromGroup} style={menuBtnStyle()} className="hover:bg-zinc-800">
              <span style={{ width: 8, height: 8, borderRadius: '50%', background: 'var(--z700)', flexShrink: 0 }} />
              Remover do grupo
            </button>
          )}
          <div style={{ height: 1, background: 'var(--z800)', margin: '3px 0' }} />
        </>
      )}
      <button role="menuitem" onClick={actCreateGroupPrompt} style={menuBtnStyle()} className="hover:bg-zinc-800"><Plus size={12} />Criar novo grupo</button>
      <button role="menuitem" onClick={actDuplicate} style={menuBtnStyle()} className="hover:bg-zinc-800"><Plus size={12} />Duplicar aba</button>
      {nw.available && (
        <>
          <button role="menuitem" onClick={actOpenWindow} style={menuBtnStyle()} className="hover:bg-zinc-800" data-testid="ctx-open-window"><Icon name="external" />Abrir em nova janela</button>
          <button role="menuitem" onClick={actMoveWindow} style={menuBtnStyle()} className="hover:bg-zinc-800" data-testid="ctx-move-window"><Icon name="shuffle" />Mover para nova janela</button>
        </>
      )}
      <button role="menuitem" onClick={actOpenFiles} style={menuBtnStyle()} className="hover:bg-zinc-800" data-testid="ctx-open-files"><Icon name="folder-open" />Abrir arquivos</button>
      <button role="menuitem" onClick={actRename} style={menuBtnStyle()} className="hover:bg-zinc-800"><Pencil size={12} />Renomear aba</button>
      <button role="menuitem" onClick={actRenameProject} style={menuBtnStyle()} className="hover:bg-zinc-800" data-testid="ctx-rename-project"><Pencil size={12} />Renomear projeto</button>
      <div style={{ height: 1, background: 'var(--z800)', margin: '3px 0' }} />
      <button role="menuitem" onClick={actCloseTab} style={menuBtnStyle('rgb(248 113 113)')} className="hover:bg-zinc-800"><X size={12} />Fechar aba</button>
    </div>
  )

  const desktopGroupPopover = ctxGroup && ctxGroupData && !isPhone && (
    <div {...popChrome(groupPopPos, ctxGroupPopRef)} aria-label={`Opções do grupo ${ctxGroupData.name}`}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '5px 12px 6px', color: 'var(--z600)', fontSize: 11, borderBottom: '1px solid var(--z800)', marginBottom: 3 }}>
        <span style={{ width: 8, height: 8, borderRadius: '50%', background: ctxGroupData.color, flexShrink: 0 }} />
        <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{ctxGroupData.name}</span>
      </div>
      <button role="menuitem" onClick={actGroupNewTab} style={menuBtnStyle()} className="hover:bg-zinc-800"><Plus size={12} />Nova aba no grupo</button>
      <button role="menuitem" onClick={actGroupRename} style={menuBtnStyle()} className="hover:bg-zinc-800"><Pencil size={12} />Renomear grupo</button>
      {groupProjectTabKey && <button role="menuitem" onClick={actGroupRenameProject} style={menuBtnStyle()} className="hover:bg-zinc-800"><Pencil size={12} />Renomear projeto</button>}
      <div style={{ height: 1, background: 'var(--z800)', margin: '3px 0' }} />
      <button role="menuitem" onClick={actGroupDelete} style={menuBtnStyle('rgb(248 113 113)')} className="hover:bg-zinc-800"><Trash2 size={12} />Excluir grupo</button>
    </div>
  )

  // ── Bottom sheet mobile (<768px) ───────────────────────────────────────
  const sheetAction = (icon, label, onClick, danger = false) => (
    <button
      onClick={onClick}
      style={{
        display: 'flex', alignItems: 'center', gap: 12, width: '100%',
        padding: '15px 14px', margin: '4px 0', background: 'var(--z900)',
        border: '1px solid var(--z800)', borderRadius: 12, textAlign: 'left',
        color: danger ? 'rgb(248 113 113)' : 'var(--z200)', fontSize: 16, fontWeight: 500, cursor: 'pointer',
      }}
    >
      {icon}
      <span style={{ flex: 1 }}>{label}</span>
    </button>
  )
  const sheetBackHeader = (title, onBack) => (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '0 4px 10px' }}>
      <button onClick={onBack} style={{ display: 'flex', alignItems: 'center', gap: 4, background: 'none', border: 'none', color: 'var(--z400)', fontSize: 15, cursor: 'pointer', padding: '4px 6px' }}>
        <ChevronLeft size={20} /> Voltar
      </button>
      <span style={{ flex: 1, textAlign: 'center', paddingRight: 48, color: 'var(--z200)', fontSize: 15, fontWeight: 600 }}>{title}</span>
    </div>
  )
  // transform segue o dedo; transição suave no release
  const sheetStyle = {
    transform: sheetDragY ? `translateY(${sheetDragY}px)` : undefined,
    transition: sheetDragStart.current != null ? 'none' : 'transform .2s ease',
  }
  const mobileSheetWrap = (label, children) => (
    <div className="menu-overlay" onClick={hardCloseSheet}>
      <div
        ref={sheetRef}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-label={label}
        className="menu-sheet"
        style={sheetStyle}
        onClick={e => e.stopPropagation()}
        onMouseDown={e => e.stopPropagation()}
        onKeyDown={trapSheetTab}
      >
        {/* Área de arrasto: só o handle+título fecham por swipe (não conflita com scroll) */}
        <div {...sheetDrag} style={{ cursor: 'grab' }}>
          <div className="menu-handle" />
        </div>
        <div className="sheet-view" key={sheetView}>
          {children}
        </div>
      </div>
    </div>
  )

  // Sheet de ABA
  const mobileSheet = ctxMenu && ctxTab && isPhone && mobileSheetWrap(
    `Opções da aba ${ctxTab.name}`,
    sheetView === 'groups' ? (
      <>
        {sheetBackHeader('Mover para grupo', () => setSheetView('main'))}
        {ctxGroupList.map(gid => {
          const g = tabGroups[gid]
          const isCurrent = ctxCurrentGroup === gid
          return (
            <button
              key={gid}
              onClick={() => actAssignGroup(gid, isCurrent)}
              style={{
                display: 'flex', alignItems: 'center', gap: 12, width: '100%', padding: '14px 14px', margin: '4px 0',
                background: 'var(--z900)', border: `1px solid ${isCurrent ? 'var(--z700)' : 'var(--z800)'}`, borderRadius: 12,
                textAlign: 'left', color: 'var(--z200)', fontSize: 15, cursor: 'pointer',
              }}
            >
              <span style={{ width: 12, height: 12, borderRadius: '50%', background: g.color, flexShrink: 0 }} />
              <span style={{ flex: 1, wordBreak: 'break-word' }}>{g.name}</span>
              {isCurrent && <span style={{ fontSize: 12, color: 'var(--z600)' }}><Icon name="check" /> atual</span>}
            </button>
          )
        })}
        {ctxCurrentGroup && sheetAction(<X size={18} />, 'Remover do grupo', actRemoveFromGroup)}
        {sheetAction(<Plus size={18} />, 'Criar novo grupo', () => setSheetView('newgroup'))}
      </>
    ) : sheetView === 'newgroup' ? (
      <>
        {sheetBackHeader('Novo grupo', () => setSheetView('groups'))}
        <input
          autoFocus
          value={newGroupName}
          onChange={e => setNewGroupName(e.target.value)}
          placeholder="Nome do grupo…"
          onKeyDown={e => { if (e.key === 'Enter') submitNewGroup() }}
          style={{
            width: '100%', padding: '14px', margin: '4px 0', borderRadius: 12, fontSize: 16,
            background: 'var(--z900)', border: '1px solid var(--z700)', color: 'var(--z200)', outline: 'none', boxSizing: 'border-box',
          }}
        />
        {sheetAction(<Plus size={18} />, 'Criar e mover para cá', submitNewGroup)}
      </>
    ) : sheetView === 'confirmClose' ? (
      <>
        {sheetBackHeader('Fechar aba?', () => setSheetView('main'))}
        <div style={{ padding: '0 8px 12px', color: 'var(--z400)', fontSize: 14, lineHeight: 1.4 }}>
          {ctxTab.busy ? 'Esta aba está ocupada (Claude trabalhando). ' : ''}
          Fechar interrompe a tarefa. A conversa fica salva em &ldquo;Fechadas recentemente&rdquo;.
        </div>
        {sheetAction(<X size={18} />, 'Fechar aba', actCloseConfirmed, true)}
        {sheetAction(<ChevronLeft size={18} />, 'Cancelar', () => setSheetView('main'))}
      </>
    ) : (
      <>
        {/* Nome completo da aba (sem truncar) */}
        <div style={{ padding: '0 8px 10px', color: 'var(--z400)', fontSize: 14, fontWeight: 600, wordBreak: 'break-word', whiteSpace: 'normal', lineHeight: 1.35 }}>
          {ctxTab.name}
        </div>
        {sheetAction(<Pencil size={18} />, 'Renomear aba', actRename)}
        {sheetAction(<Pencil size={18} />, 'Renomear projeto', actRenameProject)}
        {sheetAction(<Plus size={18} />, 'Duplicar aba', actDuplicate)}
        {sheetAction(<Icon name="folder-open" size="lg" />, 'Abrir arquivos', actOpenFiles)}
        {sheetAction(<LayoutGrid size={18} />, 'Mover para grupo', () => setSheetView(hasGroups ? 'groups' : 'newgroup'))}
        <div style={{ height: 1, background: 'var(--z800)', margin: '8px 0 4px' }} />
        {sheetAction(<X size={18} />, 'Fechar aba', actCloseTab, true)}
      </>
    )
  )

  // Sheet de GRUPO
  const mobileGroupSheet = ctxGroup && ctxGroupData && isPhone && mobileSheetWrap(
    `Opções do grupo ${ctxGroupData.name}`,
    <>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '0 8px 10px', color: 'var(--z400)', fontSize: 14, fontWeight: 600 }}>
        <span style={{ width: 12, height: 12, borderRadius: '50%', background: ctxGroupData.color, flexShrink: 0 }} />
        <span style={{ flex: 1, wordBreak: 'break-word' }}>{ctxGroupData.name}</span>
      </div>
      {sheetAction(<Plus size={18} />, 'Nova aba no grupo', actGroupNewTab)}
      {sheetAction(<Pencil size={18} />, 'Renomear grupo', actGroupRename)}
      {groupProjectTabKey && sheetAction(<Pencil size={18} />, 'Renomear projeto', actGroupRenameProject)}
      <div style={{ height: 1, background: 'var(--z800)', margin: '8px 0 4px' }} />
      {sheetAction(<Trash2 size={18} />, 'Excluir grupo', actGroupDelete, true)}
    </>
  )

  const ctxMenuEl = <>{desktopPopover}{desktopGroupPopover}{mobileSheet}{mobileGroupSheet}</>

  // ── Conteúdo do sidebar (compartilhado desktop/mobile) ─────────────────
  const content = (
    <div
      ref={sidebarRef}
      data-testid="sidebar"
      data-mode={mode}
      className={`sidebar-mode-${mode}`}
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        background: 'var(--z950)',
        borderRight: '1px solid var(--z800)',
        width: collapsed ? 0 : sidebarWidth,
        minWidth: collapsed ? 0 : 180,
        transition: 'width 0.2s ease',
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* ── Header ──────────────────────────────────────────────────── */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          boxSizing: 'border-box',
          height: 'var(--hdr-h)',
          padding: '0 10px',
          borderBottom: '1px solid var(--z800)',
          flexShrink: 0,
        }}
      >
        <OrbitaIcon size={20} style={{ flexShrink: 0, color: 'var(--purple)' }} />
        {!collapsed && (
          <span style={{ flex: 1, fontWeight: 700, fontSize: 14, color: 'var(--z200)', letterSpacing: '0.03em' }}>
            Órbita
          </span>
        )}
        {!collapsed && mobileLinkOk && (
          <button
            onClick={openMobileLink}
            title="Abrir no celular"
            aria-label="Abrir no celular"
            style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 4, display: 'flex', color: 'var(--z400)' }}
          ><Smartphone size={16} /></button>
        )}
        {!collapsed && (
          <span
            style={{
              width: 7, height: 7, borderRadius: '50%', flexShrink: 0,
              background: sseDisconnected ? 'rgb(248 113 113)' : 'rgb(52 211 153)',
            }}
            title={sseDisconnected ? 'Desconectado' : 'Conectado'}
          />
        )}
      </div>
      {!collapsed && <ModeSwitch className="mode-switch--sidebar" onNavigate={closeMobile} />}

      {/* ── Navegação ───────────────────────────────────────────────── */}
      {mode === 'abas' && <nav data-testid="sb-nav-abas" style={{ display: 'flex', flexDirection: 'column', gap: 2, padding: '8px 6px', flexShrink: 0 }}>
        {[
          { icon: <MessageSquare size={16} />, label: 'Chat', action: () => { goChat(); closeMobile() }, active: screen === 'chat', disabled: !activeKey, tip: 'Conversa ativa' },
          { icon: <LayoutGrid size={16} />, label: 'Todas as abas', action: () => { goOverview(); closeMobile() }, active: screen === 'overview', badge, tip: 'Todas as abas' },
          { icon: <Plus size={16} />, label: 'Nova', action: () => { newTab(); closeMobile() }, active: false, tip: withShortcut('Nova aba', 'newTab') },
          { icon: <Terminal size={16} />, label: 'Terminal', action: () => { dispatch({ type: 'SET_SCREEN', screen: 'terminal' }); closeMobile() }, active: screen === 'terminal', disabled: !activeKey, tip: 'Terminal do projeto', badgeCount: 0 },
        ].map(({ icon, label, action, active: isActive, disabled, badge: hasBadge, badgeCount, tip, testid }) => (
          <button
            key={label}
            data-testid={testid}
            aria-current={isActive ? 'page' : undefined}
            onClick={action}
            disabled={disabled}
            title={tip}
            style={{
              display: 'flex', alignItems: 'center', gap: 10,
              padding: collapsed ? '8px' : '7px 10px',
              borderRadius: 8, cursor: disabled ? 'default' : 'pointer',
              background: isActive ? 'var(--z800)' : 'transparent',
              border: 'none', width: '100%', textAlign: 'left',
              color: isActive ? 'var(--z200)' : 'var(--z500)',
              fontSize: 13, fontWeight: isActive ? 500 : 400,
              justifyContent: collapsed ? 'center' : 'flex-start',
              opacity: disabled ? 0.4 : 1,
              position: 'relative',
              transition: 'background 0.15s, color 0.15s',
            }}
            className={`${!disabled ? 'hover:text-zinc-200 hover:bg-zinc-900' : ''}`}
          >
            <span style={{ flexShrink: 0 }}>{icon}</span>
            {!collapsed && <span style={{ flex: 1 }}>{label}</span>}
            {(typeof badgeCount === 'number' && badgeCount > 0) && (
              <span style={{
                fontSize: 10, minWidth: 16, height: 16, borderRadius: 8,
                background: 'rgb(245 158 11)', color: '#000', fontWeight: 700,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                padding: '0 4px', lineHeight: 1,
              }}>
                {badgeCount}
              </span>
            )}
            {hasBadge && !(typeof badgeCount === 'number' && badgeCount > 0) && (
              <span style={{
                width: 6, height: 6, borderRadius: '50%',
                background: 'rgb(245 158 11)', flexShrink: 0,
              }} />
            )}
          </button>
        ))}
      </nav>}

      {/* P10.1.36: modo Início — pendências gerais, recentes e atalhos */}
      {!collapsed && mode === 'home' && <SidebarHome onNavigate={closeMobile} updateVersion={updNew ? updSt.available.version : null}
        onOpenUpdates={() => { dispatch({ type: 'SET_SCREEN', screen: 'settings' }); closeMobile(); setTimeout(() => window.dispatchEvent(new CustomEvent('orbita-settings-section', { detail: 'atualizacoes' })), 0) }} />}

      {/* P10.1.7/P10.1.36: modo Brain — só os Brains (independente das abas abertas) */}
      {!collapsed && mode === 'brain' && <SidebarBrains full onNavigate={closeMobile} />}
      {!collapsed && mode === 'arquivos' && <SidebarArquivos onNavigate={closeMobile} />}

      {/* ── Lista de abas abertas com busca e grupos (modo Abas) ─────── */}
      {!collapsed && mode === 'abas' && tabOrder.length > 0 && (
        <div ref={listScrollRef} className="sb-scroll" style={{ flex: 1, overflowY: 'auto', borderTop: '1px solid var(--z800)', padding: '8px 6px', display: 'flex', flexDirection: 'column', gap: 2 }}>

          {/* Indicador de modo de seleção */}
          {selectMode && (
            <div style={{ fontSize: 11, color: 'rgb(139 92 246)', fontWeight: 600, padding: '2px 6px 4px', letterSpacing: '0.04em', flexShrink: 0 }}>
              <Icon name="checked" /> Modo de seleção — Shift+Click para range
            </div>
          )}

          {/* Campo de busca + botões */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 4, marginBottom: 4, flexShrink: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
              <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: 5, padding: '5px 8px', background: 'var(--z900)', borderRadius: 8, border: `1px solid ${searchMode === 'messages' ? 'rgb(99 102 241 / 0.5)' : 'var(--z800)'}` }}>
                {searchMode === 'messages'
                  ? <AlignLeft size={12} style={{ color: 'rgb(129 140 248)', flexShrink: 0 }} />
                  : <Search size={12} style={{ color: 'var(--z600)', flexShrink: 0 }} />
                }
                <input
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                  placeholder={searchMode === 'messages' ? 'Buscar nas mensagens…' : 'Buscar aba ou grupo…'}
                  style={{ flex: 1, background: 'transparent', border: 'none', outline: 'none', fontSize: 12, color: 'var(--z200)', minWidth: 0 }}
                />
                {search && (
                  <button
                    onClick={() => setSearch('')}
                    style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--z600)', padding: 0, display: 'flex', flexShrink: 0 }}
                  >
                    <X size={11} />
                  </button>
                )}
              </div>
              {/* Toggle modo mensagens */}
              <button
                onClick={() => { setSearchMode(m => m === 'tabs' ? 'messages' : 'tabs'); setSearch('') }}
                title={searchMode === 'messages' ? 'Modo abas' : 'Buscar dentro das mensagens'}
                style={{
                  background: searchMode === 'messages' ? 'rgb(67 56 202 / 0.35)' : 'none',
                  border: searchMode === 'messages' ? '1px solid rgb(99 102 241 / 0.5)' : '1px solid transparent',
                  cursor: 'pointer', color: searchMode === 'messages' ? 'rgb(165 180 252)' : 'var(--z600)',
                  padding: '5px 6px', borderRadius: 7, display: 'flex', alignItems: 'center', flexShrink: 0,
                  transition: 'all 0.15s',
                }}
                className="hover:text-zinc-300"
              >
                <AlignLeft size={13} />
              </button>
              <button
                onClick={() => { setSelectMode(s => !s); setSelected(new Set()); setShowMoveMenu(false); lastSelectedKey.current = null }}
                title={selectMode ? 'Cancelar seleção (Esc)' : 'Selecionar abas — Shift+Click para range'}
                style={{
                  background: selectMode ? 'rgb(88 28 135 / 0.4)' : 'none',
                  border: selectMode ? '1px solid rgb(139 92 246 / 0.5)' : '1px solid transparent',
                  cursor: 'pointer', color: selectMode ? 'rgb(167 139 250)' : 'var(--z600)',
                  padding: '5px 6px', borderRadius: 7, display: 'flex', alignItems: 'center', flexShrink: 0,
                  transition: 'all 0.15s', position: 'relative',
                }}
                className="hover:text-zinc-300"
              >
                <CheckSquare size={13} />
                {selected.size > 0 && (
                  <span style={{
                    position: 'absolute', top: -5, right: -5,
                    background: 'rgb(139 92 246)', color: 'white',
                    borderRadius: '50%', fontSize: 9, fontWeight: 700,
                    width: 15, height: 15, display: 'flex', alignItems: 'center', justifyContent: 'center',
                    lineHeight: 1, border: '1px solid var(--z950)',
                  }}>
                    {selected.size > 9 ? '9+' : selected.size}
                  </span>
                )}
              </button>
            </div>

            {/* Toggle de escopo (só aparece no modo mensagens) */}
            {searchMode === 'messages' && (
              <div style={{ display: 'flex', gap: 4, padding: '0 2px' }}>
                {[
                  { key: 'active', label: 'Aba ativa' },
                  { key: 'all', label: 'Todas as abas' },
                ].map(({ key: k, label }) => (
                  <button
                    key={k}
                    onClick={() => setMsgScope(k)}
                    style={{
                      flex: 1, fontSize: 11, padding: '3px 0', borderRadius: 6, border: 'none',
                      cursor: 'pointer', fontWeight: msgScope === k ? 600 : 400,
                      background: msgScope === k ? 'rgb(67 56 202 / 0.4)' : 'var(--z900)',
                      color: msgScope === k ? 'rgb(199 210 254)' : 'var(--z500)',
                      transition: 'all 0.15s',
                    }}
                  >
                    {label}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Barra de ações de seleção múltipla */}
          {selectMode && (
            <div style={{ marginBottom: 4, flexShrink: 0 }}>
              {/* Linha 1: selecionar todas + contador + apagar */}
              <div style={{
                display: 'flex', alignItems: 'center', gap: 4,
                padding: '6px 8px',
                background: 'var(--purple-dim)', border: '1px solid rgb(88 28 135 / 0.5)',
                borderRadius: showMoveMenu || hasGroups ? '8px 8px 0 0' : 8,
              }}>
                <button
                  onClick={() => {
                    if (selected.size === tabOrder.length) setSelected(new Set())
                    else setSelected(new Set(tabOrder))
                  }}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(167 139 250)', fontSize: 11, padding: '2px 4px', borderRadius: 4, flexShrink: 0, whiteSpace: 'nowrap' }}
                  className="hover:bg-purple-900/30"
                >
                  {selected.size === tabOrder.length ? 'Desmarcar' : 'Todas'}
                </button>
                <span style={{ fontSize: 11, color: 'var(--z500)', flex: 1, textAlign: 'center', whiteSpace: 'nowrap' }}>
                  {selected.size > 0 ? `${selected.size} sel.` : 'Nenhuma'}
                </span>
                {/* Botão mover para grupo */}
                {hasGroups && (
                  <button
                    onClick={() => setShowMoveMenu(s => !s)}
                    disabled={selected.size === 0}
                    title="Mover selecionadas para grupo"
                    style={{
                      background: showMoveMenu ? 'var(--z800)' : 'none',
                      border: 'none', cursor: selected.size > 0 ? 'pointer' : 'default',
                      color: selected.size > 0 ? 'var(--z400)' : 'var(--z700)',
                      fontSize: 11, padding: '3px 6px', borderRadius: 5, flexShrink: 0,
                      display: 'flex', alignItems: 'center', gap: 3,
                      transition: 'all 0.15s',
                    }}
                  >
                    <LayoutGrid size={11} />
                    Grupo
                  </button>
                )}
                <button
                  onClick={deleteSelected}
                  disabled={selected.size === 0}
                  style={{
                    background: selected.size > 0 ? 'rgb(127 29 29 / 0.6)' : 'none',
                    border: 'none', cursor: selected.size > 0 ? 'pointer' : 'default',
                    color: selected.size > 0 ? 'rgb(248 113 113)' : 'var(--z700)',
                    fontSize: 11, padding: '3px 8px', borderRadius: 5, flexShrink: 0,
                    display: 'flex', alignItems: 'center', gap: 4,
                    transition: 'all 0.15s',
                  }}
                >
                  <Trash2 size={11} />
                  Apagar
                </button>
              </div>

              {/* Linha 2: submenu de grupos (aparece ao clicar "Grupo") */}
              {showMoveMenu && hasGroups && (
                <div className="sb-scroll" style={{
                  background: 'var(--z900)', border: '1px solid rgb(88 28 135 / 0.3)',
                  borderTop: 'none', borderRadius: '0 0 8px 8px',
                  padding: '4px 0', maxHeight: 140, overflowY: 'auto',
                }}>
                  {tabGroupOrder.filter(gid => tabGroups[gid]).map(gid => {
                    const g = tabGroups[gid]
                    return (
                      <button
                        key={gid}
                        onClick={() => moveSelectedToGroup(gid)}
                        style={{
                          display: 'flex', alignItems: 'center', gap: 8,
                          width: '100%', padding: '6px 12px', background: 'none', border: 'none',
                          cursor: 'pointer', textAlign: 'left', color: 'var(--z400)', fontSize: 12,
                        }}
                        className="hover:bg-zinc-800"
                      >
                        <span style={{ width: 8, height: 8, borderRadius: '50%', background: g.color, flexShrink: 0 }} />
                        <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{g.name}</span>
                      </button>
                    )
                  })}
                </div>
              )}
            </div>
          )}

          {/* ── Resultados de busca em mensagens ──────────────────── */}
          {searchMode === 'messages' && (
            <div className="sb-scroll" style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 2 }}>
              {!search.trim() ? (
                <div style={{ padding: '20px 8px', textAlign: 'center', color: 'var(--z600)', fontSize: 12 }}>
                  Digite para buscar nas mensagens
                </div>
              ) : msgResults.length === 0 ? (
                <div style={{ padding: '20px 8px', textAlign: 'center', color: 'var(--z600)', fontSize: 12 }}>
                  Nenhum resultado encontrado
                </div>
              ) : (
                <>
                  <div style={{ fontSize: 11, color: 'var(--z600)', padding: '2px 6px 4px', flexShrink: 0 }}>
                    {msgResults.length}{msgResults.length === 60 ? '+' : ''} resultado{msgResults.length !== 1 ? 's' : ''}
                  </div>
                  {msgResults.map((r, i) => {
                    const { before, match, after } = highlightSnippet(r.text, search.trim(), r.matchIdx)
                    return (
                      <button
                        key={i}
                        onClick={() => {
                          dispatch({ type: 'SWITCH_TAB', key: r.tabKey })
                          closeMobile()
                          setTimeout(() => {
                            window.dispatchEvent(new CustomEvent('scrollToMessageIndex', { detail: { tabKey: r.tabKey, index: r.itemIndex } }))
                          }, 80)
                        }}
                        style={{
                          display: 'flex', flexDirection: 'column', gap: 3,
                          padding: '7px 8px', borderRadius: 7, border: 'none',
                          background: 'var(--z900)', cursor: 'pointer', textAlign: 'left',
                          transition: 'background 0.12s', flexShrink: 0,
                        }}
                        className="hover:bg-zinc-800"
                      >
                        {msgScope === 'all' && (
                          <span style={{ fontSize: 10, color: 'rgb(99 102 241)', fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                            {r.tabName}
                          </span>
                        )}
                        <div style={{ display: 'flex', gap: 5, alignItems: 'flex-start' }}>
                          <span style={{ flexShrink: 0, marginTop: 1, color: r.type === 'user' ? 'rgb(99 102 241)' : 'rgb(52 211 153)' }}>
                            {r.type === 'user' ? <User size={10} /> : <Bot size={10} />}
                          </span>
                          <span style={{ fontSize: 11, color: 'var(--z400)', lineHeight: '1.45', wordBreak: 'break-word', minWidth: 0 }}>
                            {before}
                            <mark style={{ background: 'rgb(250 204 21 / 0.3)', color: 'var(--t-amber)', borderRadius: 2, padding: '0 1px', fontWeight: 600 }}>{match}</mark>
                            {after}
                          </span>
                        </div>
                      </button>
                    )
                  })}
                </>
              )}
            </div>
          )}

          {/* ── Seção de grupos + abas sem grupo (só no modo abas) ─── */}
          {searchMode === 'tabs' && (<><div style={{ flexShrink: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '2px 6px 4px' }}>
              <span style={{ fontSize: 11, color: 'var(--z700)', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Grupos</span>
              <button
                onClick={() => { setCreatingGroup(true); setTimeout(() => newGroupInputRef.current?.focus(), 50) }}
                title="Criar novo grupo"
                style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--z600)', padding: '2px 4px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                className="hover:text-zinc-300 hover:bg-zinc-800"
              >
                <Plus size={13} />
              </button>
            </div>

            {/* Input inline para criar grupo */}
            {creatingGroup && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '5px 8px', background: 'var(--z900)', borderRadius: 7, border: '1px solid var(--z700)', marginBottom: 4 }}>
                <input
                  ref={newGroupInputRef}
                  value={newGroupName}
                  onChange={e => setNewGroupName(e.target.value)}
                  placeholder="Nome do grupo…"
                  style={{ flex: 1, background: 'transparent', border: 'none', outline: 'none', fontSize: 12, color: 'var(--z200)' }}
                  onKeyDown={e => {
                    if (e.key === 'Enter') {
                      const name = newGroupName.trim() || 'Novo grupo'
                      const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
                      dispatch({ type: 'GROUP_CREATE', groupId, name })
                      setCreatingGroup(false)
                      setNewGroupName('')
                    }
                    if (e.key === 'Escape') { setCreatingGroup(false); setNewGroupName('') }
                  }}
                  onBlur={() => { setCreatingGroup(false); setNewGroupName('') }}
                />
                <button
                  onMouseDown={e => {
                    e.preventDefault()
                    const name = newGroupName.trim() || 'Novo grupo'
                    const groupId = 'grp_' + Math.random().toString(36).slice(2, 8)
                    dispatch({ type: 'GROUP_CREATE', groupId, name })
                    setCreatingGroup(false)
                    setNewGroupName('')
                  }}
                  style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'rgb(34 197 94)', padding: 0, fontSize: 14 }}
                ><Icon name="check" /></button>
              </div>
            )}

            {/* Lista de grupos */}
            {(() => {
              const tabMatchesQuery = (key, query) => {
                if (!query) return true
                const tab = tabs[key]
                if (!tab) return false
                if ((tab.name || '').toLowerCase().includes(query)) return true
                return (tab.items || []).some(item =>
                  typeof item.text === 'string' && item.text.toLowerCase().includes(query)
                )
              }
              return shownGroupIds.map(gid => {
              const group = tabGroups[gid]
              const groupKeys = tabOrder.filter(k => tabGroupAssign[k] === gid)
              const query = search.toLowerCase()
              const groupMatchesSearch = !query || group.name.toLowerCase().includes(query) || groupKeys.some(k => tabMatchesQuery(k, query))
              if (!groupMatchesSearch) return null
              const filteredGroupKeys = query
                ? groupKeys.filter(k => tabMatchesQuery(k, query) || group.name.toLowerCase().includes(query))
                : groupKeys
              const isCollapsed = collapsedGroups.includes(gid)
              const isDraggingOver = dragOverGroupId === gid && dragGroupId !== gid
              const isBeingDragged = dragGroupId === gid
              const isHovered = hoveredGroupId === gid
              return (
                <div
                  key={gid}
                  style={{ marginBottom: 2, opacity: isBeingDragged ? 0.4 : 1, transition: 'opacity 0.15s' }}
                  onDragOver={e => onGroupDragOver(e, gid)}
                  onDrop={e => onGroupDrop(e, gid)}
                  onDragEnd={onGroupDragEnd}
                >
                  {isDraggingOver && (
                    <div style={{ height: 2, background: group.color, borderRadius: 2, margin: '2px 4px' }} />
                  )}
                  {/* Header do grupo */}
                  <div
                    onMouseEnter={() => setHoveredGroupId(gid)}
                    onMouseLeave={() => setHoveredGroupId(null)}
                    onContextMenu={e => { e.preventDefault(); e.stopPropagation(); openCtxGroupFromEl(e.currentTarget, gid) }}
                    onTouchStart={e => { const t = e.touches[0]; startLongPressGroup(gid, t.clientX, t.clientY) }}
                    onTouchEnd={e => { cancelLongPress(); if (longPressActive.current) { e.preventDefault(); e.stopPropagation(); longPressActive.current = false } }}
                    onTouchMove={e => { const t = e.touches[0]; maybeCancelLongPress(t.clientX, t.clientY) }}
                    style={{
                      display: 'flex', alignItems: 'center', gap: 4,
                      width: '100%', padding: '5px 4px 5px 2px', borderRadius: 7,
                      color: 'var(--z400)', fontSize: 12, fontWeight: 500,
                      background: isHovered ? 'var(--z900)' : 'transparent',
                      transition: 'background 0.15s',
                      userSelect: 'none', WebkitUserSelect: 'none', WebkitTouchCallout: 'none',
                    }}
                  >
                    {/* Handle arrastar grupo */}
                    <span
                      draggable
                      onDragStart={e => onGroupDragStart(e, gid)}
                      title="Arrastar para reordenar"
                      style={{
                        cursor: 'grab', color: 'var(--z600)', flexShrink: 0,
                        display: 'flex', alignItems: 'center', padding: '0 2px',
                        opacity: isHovered ? 1 : 0, transition: 'opacity 0.15s',
                      }}
                    >
                      <GripVertical size={12} />
                    </span>

                    <button
                      onClick={() => dispatch({ type: 'GROUP_TOGGLE_COLLAPSE', groupId: gid })}
                      style={{ display: 'flex', alignItems: 'center', gap: 5, flex: 1, background: 'none', border: 'none', cursor: 'pointer', color: 'inherit', textAlign: 'left', minWidth: 0, padding: 0 }}
                    >
                      <span style={{ width: 8, height: 8, borderRadius: '50%', background: group.color, flexShrink: 0 }} />
                      {renamingGroupId === gid ? (
                        <input
                          ref={renameInputRef}
                          value={renameValue}
                          onChange={e => setRenameValue(e.target.value)}
                          onClick={e => e.stopPropagation()}
                          onKeyDown={e => {
                            e.stopPropagation()
                            if (e.key === 'Enter') commitRename(gid)
                            if (e.key === 'Escape') setRenamingGroupId(null)
                          }}
                          onBlur={() => commitRename(gid)}
                          style={{
                            flex: 1, background: 'var(--z800)', border: '1px solid var(--z600)',
                            borderRadius: 4, padding: '1px 5px', fontSize: 12, color: 'var(--z200)',
                            outline: 'none', minWidth: 0,
                          }}
                        />
                      ) : (
                        <span
                          onDoubleClick={e => startRename(gid, group.name, e)}
                          title="Duplo clique para renomear"
                          style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}
                        >
                          {group.name}
                        </span>
                      )}
                      {groupKeys.length === 0
                        ? <span style={{ fontSize: 10, color: 'var(--z700)', flexShrink: 0, fontStyle: 'italic' }}>vazio</span>
                        : <span style={{ fontSize: 10, color: 'var(--z600)', flexShrink: 0 }}>{groupKeys.length}</span>
                      }
                      {isCollapsed
                        ? <ChevronRight size={12} style={{ color: 'var(--z600)', flexShrink: 0 }} />
                        : <ChevronDown size={12} style={{ color: 'var(--z600)', flexShrink: 0 }} />
                      }
                    </button>

                    {/* Botão "⋯" no mobile — abre o sheet de opções do grupo */}
                    {isPhone && (
                      <button
                        onClick={e => { e.stopPropagation(); openCtxGroupFromEl(e.currentTarget, gid) }}
                        onContextMenu={e => { e.preventDefault(); e.stopPropagation() }}
                        title="Opções do grupo"
                        style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--z500)', padding: '2px 3px', borderRadius: 4, display: 'flex', alignItems: 'center', flexShrink: 0 }}
                      >
                        <MoreHorizontal size={14} />
                      </button>
                    )}

                    {/* Ações do grupo no hover (desktop) */}
                    {isHovered && !isPhone && (
                      <span style={{ display: 'flex', gap: 2, flexShrink: 0 }}>
                        <button
                          onClick={e => { e.stopPropagation(); dispatch({ type: 'SET_PENDING_NEW_GROUP', groupId: gid }); newTab() }}
                          title="Nova aba neste grupo"
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--z400)', padding: '2px 3px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                        >
                          <Plus size={11} />
                        </button>
                        <button
                          onClick={e => startRename(gid, group.name, e)}
                          title="Renomear"
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--z400)', padding: '2px 3px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                        >
                          <Pencil size={11} />
                        </button>
                        <button
                          onClick={e => { e.stopPropagation(); if (window.confirm(`Excluir grupo "${group.name}"?`)) dispatch({ type: 'GROUP_DELETE', groupId: gid }) }}
                          title="Excluir grupo"
                          style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--z400)', padding: '2px 3px', borderRadius: 4, display: 'flex', alignItems: 'center' }}
                        >
                          <Trash2 size={11} />
                        </button>
                      </span>
                    )}
                  </div>

                  {/* Abas do grupo */}
                  {!isCollapsed && filteredGroupKeys.map(key => renderTab(key, { indented: true, groupColor: group.color }))}
                </div>
              )
            })
            })()}

            {tabGroupOrder.filter(gid => tabGroups[gid]).length === 0 && !creatingGroup && (
              <div style={{ padding: '4px 8px 6px', fontSize: 11, color: 'var(--z700)', fontStyle: 'italic' }}>
                Nenhum grupo ainda
              </div>
            )}
          </div>

          {/* ── Abas sem grupo ─────────────────────────────────────── */}
          {(() => {
            const query = search.toLowerCase()
            const tabMatchesQuery = (key) => {
              if (!query) return true
              const tab = tabs[key]
              if (!tab) return false
              if ((tab.name || '').toLowerCase().includes(query)) return true
              return (tab.items || []).some(item =>
                typeof item.text === 'string' && item.text.toLowerCase().includes(query)
              )
            }
            const ungroupedKeys = tabOrder.filter(k => {
              const gid = tabGroupAssign[k]
              if (gid && tabGroups[gid]) return false
              if (query && !tabMatchesQuery(k)) return false
              return true
            })
            if (ungroupedKeys.length === 0) return null
            if (byProject.on) {
              // P44: o que não está em grupo manual se agrupa por projeto (grupos manuais ficam como estão)
              const { projects } = groupKeysByProject(ungroupedKeys, tabs, { tabUsd: usageData?.tab_usd || {} })
              return (
                <>
                  <div style={{ fontSize: 11, color: 'var(--z700)', fontWeight: 600, padding: '6px 6px 4px', textTransform: 'uppercase', letterSpacing: '0.05em', flexShrink: 0 }}>
                    {hasGroups ? 'Por projeto' : 'Abas por projeto'}
                  </div>
                  {projects.map(pg => {
                    const isCol = byProject.collapsed.includes(pg.id) && !query
                    return (
                      <div key={pg.id} data-testid="pg-section" style={{ marginBottom: 2 }}>
                        <ProjectGroupHeader group={pg} collapsed={isCol} onToggle={() => byProject.toggleCollapsed(pg.id)} />
                        {!isCol && pg.keys.map(key => renderTab(key, { indented: true }))}
                      </div>
                    )
                  })}
                </>
              )
            }
            return (
              <>
                <div style={{ fontSize: 11, color: 'var(--z700)', fontWeight: 600, padding: '6px 6px 4px', textTransform: 'uppercase', letterSpacing: '0.05em', flexShrink: 0 }}>
                  {hasGroups ? 'Sem grupo' : 'Abas abertas'}
                </div>
                {ungroupedKeys.map(key => renderTab(key))}
              </>
            )
          })()}
        </>)}
        </div>
      )}
      {!collapsed && mode === 'abas' && <SidebarFileTabs onNavigate={closeMobile} />}
      {!collapsed && mode === 'abas' && <ClosedTabsSection pushDown={tabOrder.length === 0} onNavigate={closeMobile} />}
      {collapsed && <div style={{ flex: 1 }} />}

      {/* ── Rodapé: menu + tema ─────────────────────────────────────── */}
      <div style={{ borderTop: '1px solid var(--z800)', padding: '8px 6px', display: 'flex', flexDirection: 'column', gap: 2, flexShrink: 0 }}>
        {[
          { icon: settingsIcon(16), label: 'Configurações', action: () => { dispatch({ type: 'SET_SCREEN', screen: 'settings' }); closeMobile() }, tip: settingsTip },
          ...(mobileLinkOk ? [{ icon: <Smartphone size={16} />, label: 'Abrir no celular', action: () => { openMobileLink(); closeMobile() }, tip: 'Abrir no celular (QR Code)' }] : []),
          { icon: <Menu size={16} />, label: 'Menu', action: () => { openMenu(); closeMobile() }, tip: 'Menu global' },
          { icon: theme === 'light' ? <Moon size={16} /> : <Sun size={16} />, label: theme === 'light' ? 'Tema escuro' : 'Tema claro', action: toggleTheme, tip: 'Alternar tema' },
        ].map(({ icon, label, action, tip }) => (
          <button
            key={label}
            onClick={action}
            title={tip}
            style={{
              display: 'flex', alignItems: 'center', gap: 10,
              padding: collapsed ? '8px' : '7px 10px',
              borderRadius: 8, cursor: 'pointer',
              background: 'transparent', border: 'none', width: '100%',
              color: 'var(--z600)', fontSize: 13,
              justifyContent: collapsed ? 'center' : 'flex-start',
              transition: 'color 0.15s',
            }}
            className="hover:text-zinc-300"
          >
            <span style={{ flexShrink: 0 }}>{icon}</span>
            {!collapsed && <span>{label}</span>}
          </button>
        ))}
      </div>

      {/* Handle de resize */}
      {!collapsed && (
        <div
          className="sb-resize"
          onMouseDown={onDragStart}
          title="Arraste para redimensionar"
        />
      )}
    </div>
  )

  // ── Rail (sidebar colapsada, só desktop) ───────────────────────────────
  const fmtBadge = (n) => (n > 99 ? '99+' : String(n))

  function railButton({ k, icon, tip, onClick, onContextMenu, active, disabled, dot, count }) {
    return (
      <button
        key={k}
        data-rail-btn
        data-tip={tip}
        onClick={disabled ? undefined : onClick}
        onContextMenu={onContextMenu}
        disabled={disabled}
        aria-label={tip}
        aria-current={active ? 'page' : undefined}
        className={'rail-btn' + (active ? ' active' : '') + (disabled ? ' disabled' : '')}
      >
        {active && <span className="rail-active-bar" />}
        <span style={{ display: 'flex' }}>{icon}</span>
        {count > 0 && <span className="rail-badge">{fmtBadge(count)}</span>}
        {dot && !(count > 0) && <span className="rail-dot" />}
      </button>
    )
  }

  const railGroups = shownGroupIds

  // P10.1.36: dados da barra recolhida por modo
  const { cfg: brainCfg, denied: brainDenied } = useBrainCfg()
  const { user: authUser, dbEnabled: authDb } = useAuthContext()   // P10.1.42
  const brainUi = useObrain()
  const execRuns = useExecRuns()
  const brainPend = usePendingCounts()
  const goMode = (m) => {
    if (m === 'home') dispatch({ type: 'SET_SCREEN', screen: 'home' })
    else if (m === 'brain') dispatch({ type: 'SET_SCREEN', screen: 'obrain' })
    else if (m === 'arquivos') dispatch({ type: 'SET_SCREEN', screen: 'arquivos' })
    else dispatch({ type: 'SET_SCREEN', screen: abasTarget({ lastAbasScreen: state.lastAbasScreen, activeKey, tabs }) })
  }
  const rail = (
    <div className="rail-inner">
      {/* Topo: planeta + status + expandir */}
      <div className="rail-section rail-top">
        <button
          data-rail-btn
          data-tip="Expandir sidebar"
          onClick={toggleCollapse}
          aria-label="Expandir sidebar"
          className="rail-btn rail-logo"
        >
          <OrbitaIcon size={26} style={{ color: 'var(--purple)' }} />
          <span
            className="rail-status"
            style={{ background: sseDisconnected ? 'rgb(248 113 113)' : 'rgb(52 211 153)' }}
            title={sseDisconnected ? 'Desconectado' : 'Conectado'}
          />
        </button>
      </div>

      {/* P10.1.36: alternador de modo (recolhido): Início | Abas | Brain */}
      <div className="rail-section" data-testid="rail-modes">
        {[
          { k: 'mode-home', icon: <House size={20} />, tip: 'Início', onClick: () => goMode('home'), active: mode === 'home' },
          { k: 'mode-abas', icon: <LayoutGrid size={20} />, tip: 'Abas', onClick: () => goMode('abas'), active: mode === 'abas', dot: badge },
          ...(brainDenied ? [] : [{ k: 'mode-brain', icon: <Icon name="brain" />, tip: 'Brain', onClick: () => goMode('brain'), active: mode === 'brain' }]),
          ...(authDb && !authUser?.is_admin ? [] : [{ k: 'mode-arquivos', icon: <ArqFolderOpen size={20} />, tip: 'Arquivos', onClick: () => goMode('arquivos'), active: mode === 'arquivos' }]),
        ].map(railButton)}
      </div>

      <div className="rail-divider" />

      {mode === 'home' && <RailHome railButton={railButton} onExpand={toggleCollapse} onNewTab={newTab} />}

      {mode === 'brain' && (
        <div className="rail-section rail-scroll" data-testid="rail-brains">
          {[{ path: 'global', name: 'Brain global', global: true }, ...(brainCfg?.projects || []).map(p => ({ ...p, name: `${p.name} Brain` }))].map(b => {
            const n = b.global ? { open: 0, running: 0 } : brainTabCounts(execRuns.byProject, state.tabs, tabOrder, b)
            const pending = b.global ? 0 : pendingCount(brainPend, execRuns, b.path)
            const label = indicatorLabels({ tabs: n.open, running: n.running, pending })
            const tip = [b.name, n.open > 0 && label.tabs, pending > 0 && label.pending].filter(Boolean).join(' · ')
            return railButton({ k: 'b:' + b.path, icon: <Icon name="brain" size={18} />, tip, active: screen === 'obrain' && brainUi.project === b.path,
              count: pending, dot: n.running > 0, onClick: () => { obrainSet({ project: b.path, tab: 'chat' }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' }) } })
          })}
        </div>
      )}

      {mode === 'arquivos' && <RailArquivos railButton={railButton} />}

      {mode === 'abas' && (<>
      <div className="rail-section">
        {[
          { k: 'chat', icon: <MessageSquare size={20} />, tip: 'Chat', onClick: goChat, active: screen === 'chat', disabled: !activeKey },
          { k: 'abas', icon: <LayoutGrid size={20} />, tip: 'Todas as abas', onClick: goOverview, active: screen === 'overview' },
          { k: 'nova', icon: <Plus size={20} />, tip: withShortcut('Nova aba', 'newTab'), onClick: newTab, active: false },
          { k: 'term', icon: <Terminal size={20} />, tip: 'Terminal', onClick: () => dispatch({ type: 'SET_SCREEN', screen: 'terminal' }), active: screen === 'terminal', disabled: !activeKey },
        ].map(railButton)}
      </div>

      <div className="rail-divider" />

      {/* Grupos (área rolável) */}
      <div className="rail-section rail-scroll">
        {railGroups.map(gid => {
          const group = tabGroups[gid]
          const groupKeys = tabOrder.filter(k => tabGroupAssign[k] === gid)
          const hasBusy = groupKeys.some(k => tabs[k]?.busy)
          const hasActive = groupKeys.includes(activeKey)
          return (
            <button
              key={gid}
              data-rail-btn
              data-tip={group.name}
              aria-label={group.name}
              className={'rail-btn rail-group' + (hasActive ? ' active' : '')}
              onClick={e => setRailGroupPopover({ gid, rect: e.currentTarget.getBoundingClientRect() })}
              onContextMenu={e => { e.preventDefault(); e.stopPropagation(); openCtxGroupFromEl(e.currentTarget, gid) }}
            >
              {hasActive && <span className="rail-active-bar" style={{ background: group.color }} />}
              <span className="rail-group-dot" style={{ background: group.color }}>
                {hasBusy && <span className="rail-group-ring" style={{ borderColor: group.color }} />}
              </span>
            </button>
          )
        })}
      </div>

      <div className="rail-divider" />

      {/* Busca */}
      <div className="rail-section">
        {railButton({
          k: 'busca', icon: <Search size={20} />, tip: 'Buscar aba ou grupo',
          active: !!railSearchOpen,
          onClick: e => setRailSearchOpen({ rect: e.currentTarget.getBoundingClientRect() }),
        })}
      </div>
      </>)}

      {mode !== 'abas' && <div style={{ flex: 1 }} />}

      {/* Rodapé fixo */}
      <div className="rail-section rail-footer">
        {[
          { k: 'settings', icon: settingsIcon(20), tip: settingsTip, onClick: () => dispatch({ type: 'SET_SCREEN', screen: 'settings' }), active: screen === 'settings' },
          ...(mobileLinkOk ? [{ k: 'celular', icon: <Smartphone size={20} />, tip: 'Abrir no celular', onClick: openMobileLink }] : []),
          { k: 'menu', icon: <Menu size={20} />, tip: 'Menu global', onClick: openMenu },
          { k: 'tema', icon: theme === 'light' ? <Moon size={20} /> : <Sun size={20} />, tip: theme === 'light' ? 'Tema escuro' : 'Tema claro', onClick: toggleTheme },
          { k: 'expandir', icon: <PanelLeft size={20} />, tip: withShortcut('Expandir sidebar', 'toggleSidebar'), onClick: toggleCollapse },
        ].map(railButton)}
      </div>
    </div>
  )

  // Popover das abas de um grupo (rail)
  const railGroupPopoverEl = railGroupPopover && (() => {
    const group = tabGroups[railGroupPopover.gid]
    if (!group) return null
    const keys = tabOrder.filter(k => tabGroupAssign[k] === railGroupPopover.gid)
    const top = Math.min(railGroupPopover.rect.top, window.innerHeight - 320)
    return (
      <div
        data-rail-popover
        className="rail-popover"
        style={{ left: railGroupPopover.rect.right + 8, top: Math.max(8, top) }}
      >
        <div className="rail-popover-title">
          <span className="rail-group-dot" style={{ background: group.color, position: 'static' }} />
          {group.name}
        </div>
        {keys.length === 0 && <div className="rail-popover-empty">Nenhuma aba</div>}
        {keys.map(key => {
          const tb = tabs[key]
          if (!tb) return null
          const cost = (usageData.tab_usd || {})[key]
          return (
            <button
              key={key}
              className={'rail-popover-item' + (key === activeKey ? ' active' : '')}
              onClick={() => { switchTo(key); goChat(); setRailGroupPopover(null) }}
            >
              <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {tb.busy ? <><Icon name="working" />{" "}</> : ''}<TabTag name={tb.name} /><MiddleEllipsis text={tagRest(tb.name)} />
              </span>
              <BgBadge tab={tb} size={10} />
              {cost > 0 && <span className="rail-popover-cost">{formatCost(cost)}</span>}
            </button>
          )
        })}
      </div>
    )
  })()

  // Popover de busca (rail)
  const railSearchPopoverEl = railSearchOpen && (() => {
    const q = railSearchTerm.toLowerCase().trim()
    const matchedGroups = railGroups.filter(gid => (tabGroups[gid].name || '').toLowerCase().includes(q))
    const matchedTabs = tabOrder.filter(k => (tabs[k]?.name || '').toLowerCase().includes(q))
    const top = Math.min(railSearchOpen.rect.top, window.innerHeight - 360)
    return (
      <div
        data-rail-popover
        className="rail-popover"
        style={{ left: railSearchOpen.rect.right + 8, top: Math.max(8, top), width: 240 }}
      >
        <input
          ref={railSearchInputRef}
          value={railSearchTerm}
          onChange={e => setRailSearchTerm(e.target.value)}
          placeholder="Buscar aba ou grupo…"
          className="rail-search-input"
        />
        <div className="rail-popover-scroll">
          {q && matchedGroups.map(gid => (
            <button
              key={'g' + gid}
              className="rail-popover-item"
              onClick={() => { setRailGroupPopover({ gid, rect: railSearchOpen.rect }); setRailSearchOpen(null) }}
            >
              <span className="rail-group-dot" style={{ background: tabGroups[gid].color, position: 'static' }} />
              <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{tabGroups[gid].name}</span>
            </button>
          ))}
          {q && matchedTabs.map(key => (
            <button
              key={'t' + key}
              className={'rail-popover-item' + (key === activeKey ? ' active' : '')}
              onClick={() => { switchTo(key); goChat(); setRailSearchOpen(null) }}
            >
              <span style={{ flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{tabs[key]?.name}</span>
            </button>
          ))}
          {q && matchedGroups.length === 0 && matchedTabs.length === 0 && (
            <div className="rail-popover-empty">Nada encontrado</div>
          )}
        </div>
      </div>
    )
  })()

  return (
    <>
      {/* Versão desktop */}
      <aside className={'sidebar' + (collapsed ? ' rail' : '')} style={collapsed ? undefined : { width: sidebarWidth + 'px' }}>
        {collapsed ? rail : content}
      </aside>
      {collapsed && railGroupPopoverEl}
      {collapsed && railSearchPopoverEl}

      {/* Versão mobile */}
      {sidebarOpen && (
        <>
          <div
            onClick={closeMobile}
            style={{ position: 'fixed', inset: 0, zIndex: 48, background: 'rgba(0,0,0,0.6)' }}
          />
          <div
            style={{
              position: 'fixed', left: 0, top: 0, bottom: 0, zIndex: 49,
              paddingTop: 'var(--sat, 0px)', background: 'var(--sb-bg)',
              width: Math.min(sidebarWidth, 280),
              display: 'flex', flexDirection: 'column',
              boxShadow: '4px 0 24px rgba(0,0,0,0.5)',
            }}
          >
            {content}
          </div>
        </>
      )}

      {/* Menu de contexto das abas (portal fora do sidebar) */}
      {ctxMenuEl}
    </>
  )
}
