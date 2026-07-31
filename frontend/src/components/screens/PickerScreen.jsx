import React, { useState, useEffect, useRef, useCallback } from 'react'
import { useApp } from '../../context/AppContext'
import { useUiActions } from '../../context/UiActionsContext'
import { api, apiFetch, T } from '../../api'

/* ── ícones ───────────────────────────────────────────────────────────────── */
const IcoChevLeft = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M15 18l-6-6 6-6"/>
  </svg>
)
const IcoPlus = () => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" strokeLinecap="round">
    <path d="M12 5v14M5 12h14"/>
  </svg>
)
const IcoDots = () => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round">
    <circle cx="12" cy="5" r=".6" fill="currentColor"/>
    <circle cx="12" cy="12" r=".6" fill="currentColor"/>
    <circle cx="12" cy="19" r=".6" fill="currentColor"/>
  </svg>
)
const IcoSearch = () => (
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
    <circle cx="11" cy="11" r="7"/>
    <path d="M20 20l-3.5-3.5"/>
  </svg>
)
const IcoChevRight = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M9 18l6-6-6-6"/>
  </svg>
)
const IcoPin = () => (
  <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
    <path d="M16 2l1.4 5.2L22 9l-3.8 3.3.9 5.7L13 15l-6.1 3 .9-5.7L4 9l4.6-1.8L10 2z" opacity=".85"/>
  </svg>
)
const IcoSortName = () => (
  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
    <path d="M3 6h18M7 12h10M11 18h2"/>
  </svg>
)
const IcoSortTime = () => (
  <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="9"/>
    <path d="M12 7v5l3 3"/>
  </svg>
)

/* ── helpers ──────────────────────────────────────────────────────────────── */
function relativeTime(iso) {
  if (!iso) return null
  try {
    const diff = Date.now() - new Date(iso).getTime()
    const min  = Math.floor(diff / 60000)
    if (min < 2)   return 'agora'
    if (min < 60)  return `há ${min} min`
    const h = Math.floor(min / 60)
    if (h < 24)    return `há ${h}h`
    const d = Math.floor(h / 24)
    if (d === 1)   return 'ontem'
    if (d < 7)     return `há ${d} dias`
    if (d < 30)    return `há ${Math.floor(d / 7)} sem.`
    return `há ${Math.floor(d / 30)} mês`
  } catch { return null }
}

function shortPath(path) {
  if (!path) return ''
  const parts = path.replace(/\\/g, '/').split('/')
  if (parts.length <= 3) return path
  // ~/…/parent/name
  return '~/…/' + parts.slice(-2).join('/')
}

/* ── estilos scoped — tokens exatos do mockup ────────────────────────────── */
const CSS = `
#picker {
  --pk-bg:         #0E0F14;
  --pk-surface:    #171922;
  --pk-surface-2:  #1E212C;
  --pk-line:       #272B38;
  --pk-text:       #E9EAF0;
  --pk-muted:      #7E8496;
  --pk-accent:     #7C5CFF;
  --pk-accent-dim: #241E45;
  --pk-ok:         #46D39A;
  --pk-warn:       #F2B44C;
  background: var(--pk-bg);
  color: var(--pk-text);
}

/* ---- cabeçalho ---- */
.pk-head {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px 8px;
  flex-shrink: 0;
}
.pk-head h1 {
  margin: 0;
  flex: 1;
  font: 650 20px/1.1 inherit;
  letter-spacing: -.01em;
  color: var(--pk-text);
}

/* ---- botões de ícone ---- */
.pk-icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px; height: 36px;
  flex-shrink: 0;
  border-radius: 10px;
  border: 1px solid var(--pk-line) !important;
  background: var(--pk-surface);
  color: var(--pk-text);
  cursor: pointer;
  padding: 0;
  transition: border-color .15s;
}
.pk-icon-btn:hover { border-color: #343A4A !important; }
.pk-icon-btn:focus-visible { outline: 2px solid var(--pk-accent); outline-offset: 2px; }
.pk-icon-btn.pk-primary {
  background: var(--pk-accent);
  border-color: var(--pk-accent) !important;
  color: #fff;
}

/* ---- trilho de estado ---- */
.pk-rail {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 16px 10px;
  font: 500 11px/1 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  color: var(--pk-muted);
  letter-spacing: .02em;
  flex-shrink: 0;
}
.pk-rail .pk-led {
  width: 6px; height: 6px;
  border-radius: 50%;
  background: var(--pk-ok);
  box-shadow: 0 0 0 3px rgba(70,211,154,.14);
  flex-shrink: 0;
  transition: background .3s, box-shadow .3s;
}
.pk-rail.pk-rail--warn .pk-led {
  background: var(--pk-warn);
  box-shadow: 0 0 0 3px rgba(242,180,76,.14);
}
.pk-rail .pk-sep { color: #3A3F4E; }
.pk-rail .pk-cost { margin-left: auto; color: #9AA0B2; }

/* ---- busca + sort ---- */
.pk-search-wrap {
  flex-shrink: 0;
  padding: 0 14px 12px;
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
}
.pk-search-outer {
  flex: 1;
  position: relative;
}
.pk-search-ico {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--pk-muted);
  pointer-events: none;
  display: flex;
}
.pk-search {
  width: 100%;
  height: 42px;
  padding: 0 12px 0 36px;
  background: var(--pk-surface);
  border: 1px solid var(--pk-line);
  border-radius: 12px;
  color: var(--pk-text);
  font: 400 14px/1 inherit;
}
.pk-search::placeholder { color: #5C6274; }
.pk-search:focus { outline: none; border-color: var(--pk-accent); }

/* sort toggle */
.pk-sort-btn {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 5px;
  height: 42px;
  padding: 0 10px;
  border-radius: 12px;
  border: 1px solid var(--pk-line) !important;
  background: var(--pk-surface);
  color: var(--pk-muted);
  font: 600 10px/1 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  letter-spacing: .06em;
  text-transform: uppercase;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color .15s, color .15s;
}
.pk-sort-btn:hover { border-color: #343A4A !important; }
.pk-sort-btn.pk-sort-active { color: var(--pk-accent); border-color: rgba(124,92,255,.4) !important; }

/* ---- lista ---- */
.pk-list {
  flex: 1;
  overflow-y: auto;
  padding: 0 14px 8px;
  -webkit-overflow-scrolling: touch;
}
.pk-section {
  font: 600 10px/1 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  letter-spacing: .14em;
  text-transform: uppercase;
  color: #5C6274;
  padding: 12px 4px 8px;
}
.pk-row {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  padding: 11px 12px 11px 10px;
  margin-bottom: 6px;
  background: var(--pk-surface);
  border: 1px solid var(--pk-line);
  border-radius: 14px;
  cursor: pointer;
  text-align: left;
  position: relative;
  overflow: hidden;
  transition: border-color .15s, background .15s, opacity .15s;
}
.pk-row:hover { border-color: #343A4A; }
.pk-row:focus-visible { outline: 2px solid var(--pk-accent); outline-offset: 2px; }

/* spine */
.pk-spine {
  position: absolute;
  left: 0; top: 9px; bottom: 9px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: transparent;
  transition: background .2s;
}
.pk-row.pk-live .pk-spine { background: var(--pk-accent); }

/* opening feedback — spine pulsa */
.pk-row.pk-opening { opacity: .75; }
.pk-row.pk-opening .pk-spine {
  background: var(--pk-accent);
  animation: pk-spine-pulse 1s ease-in-out infinite;
}
@keyframes pk-spine-pulse {
  0%, 100% { opacity: 1; }
  50%       { opacity: .25; }
}

.pk-pin { flex-shrink: 0; color: var(--pk-muted); opacity: .55; display: flex; }
.pk-pin-placeholder { width: 12px; flex-shrink: 0; }
.pk-body { flex: 1; min-width: 0; }
.pk-name {
  font: 600 15px/1.25 inherit;
  letter-spacing: -.01em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--pk-text);
}
.pk-meta {
  margin-top: 3px;
  font: 400 11px/1.2 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  color: var(--pk-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  display: flex;
  align-items: center;
  gap: 4px;
}
.pk-meta-time {
  color: #5C6274;
  flex-shrink: 0;
}

/* chip sessão ativa */
.pk-chip {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  gap: 5px;
  padding: 4px 8px;
  border-radius: 7px;
  background: var(--pk-accent-dim);
  color: #B7A8FF;
  font: 600 10px/1 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  letter-spacing: .03em;
}
.pk-chip .pk-chip-dot {
  width: 5px; height: 5px;
  border-radius: 50%;
  background: var(--pk-accent);
}

/* spinner de abertura */
@keyframes pk-spin { to { transform: rotate(360deg); } }
.pk-spinner {
  width: 14px; height: 14px;
  border: 2px solid var(--pk-accent-dim);
  border-top-color: var(--pk-accent);
  border-radius: 50%;
  animation: pk-spin .7s linear infinite;
  flex-shrink: 0;
}

.pk-chev { flex-shrink: 0; color: #4B5163; display: flex; }

/* ---- empty ---- */
.pk-empty {
  padding: 34px 18px;
  text-align: center;
  color: var(--pk-muted);
  font: 400 13px/1.5 inherit;
}
.pk-empty b {
  display: block;
  color: var(--pk-text);
  font-weight: 600;
  margin-bottom: 4px;
}

/* ---- dock ---- */
.pk-dock {
  flex-shrink: 0;
  display: flex;
  gap: 8px;
  padding: 10px 14px;
  padding-bottom: max(10px, env(safe-area-inset-bottom));
  border-top: 1px solid var(--pk-line);
  background: var(--pk-bg);
}
.pk-dock-input {
  flex: 1;
  height: 42px;
  padding: 0 12px;
  background: var(--pk-surface);
  border: 1px solid var(--pk-line);
  border-radius: 12px;
  color: var(--pk-text);
  font: 400 13px/1 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  min-width: 0;
}
.pk-dock-input::placeholder { color: #5C6274; }
.pk-dock-input:focus { outline: none; border-color: var(--pk-accent); }
.pk-dock-btn {
  flex-shrink: 0;
  height: 42px;
  padding: 0 18px;
  border-radius: 12px;
  border: 0;
  background: var(--pk-accent);
  color: #fff;
  font: 600 14px/1 inherit;
  cursor: pointer;
}
.pk-dock-btn:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }

/* ---- menu de contexto (long-press / right-click) ---- */
.pk-ctx-overlay {
  position: fixed;
  inset: 0;
  z-index: 200;
}
.pk-ctx-menu {
  position: fixed;
  z-index: 201;
  background: var(--pk-surface-2);
  border: 1px solid var(--pk-line);
  border-radius: 14px;
  overflow: hidden;
  box-shadow: 0 12px 40px rgba(0,0,0,.6);
  min-width: 210px;
}
.pk-ctx-title {
  padding: 12px 16px 8px;
  font: 600 12px/1 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  color: var(--pk-muted);
  letter-spacing: .05em;
  text-transform: uppercase;
  border-bottom: 1px solid var(--pk-line);
}
.pk-ctx-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 13px 16px;
  background: none;
  border: 0 !important;
  color: var(--pk-text);
  font: 500 14px/1 inherit;
  cursor: pointer;
  text-align: left;
  transition: background .1s;
}
.pk-ctx-item + .pk-ctx-item { border-top: 1px solid var(--pk-line) !important; }
.pk-ctx-item:hover { background: var(--pk-surface); }
.pk-ctx-item.pk-ctx-accent { color: #A78BFF; }
`

/* ══════════════════════════════════════════════════════════════════════════
   ProjectRow — componente externo (não recriado a cada render do pai)
   ══════════════════════════════════════════════════════════════════════════ */
function ProjectRow({ f, isOpening, tabs, onOpen, onContextMenu }) {
  const liveTabs = Object.values(tabs).filter(t => t && t.path === f.path)
  const isLive   = liveTabs.length > 0
  const tabLabel = liveTabs.length === 1 ? '1 aba' : `${liveTabs.length} abas`
  const timeAgo  = relativeTime(f.last_active || f.modified_at || null)
  const path     = shortPath(f.path)

  // long-press para mobile
  const touchTimer = useRef(null)
  const touchPos   = useRef({ x: 0, y: 0 })

  function handleTouchStart(e) {
    touchPos.current = { x: e.touches[0].clientX, y: e.touches[0].clientY }
    touchTimer.current = setTimeout(() => {
      onContextMenu(f, touchPos.current.x, touchPos.current.y)
    }, 500)
  }
  function handleTouchEnd()   { clearTimeout(touchTimer.current) }
  function handleTouchMove()  { clearTimeout(touchTimer.current) }
  function handleCtxMenu(e)   { e.preventDefault(); onContextMenu(f, e.clientX, e.clientY) }

  return (
    <button
      className={'pk-row' + (isLive ? ' pk-live' : '') + (isOpening ? ' pk-opening' : '')}
      onClick={() => !isOpening && onOpen(f.path)}
      onContextMenu={handleCtxMenu}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
      onTouchMove={handleTouchMove}
    >
      <span className="pk-spine" />
      {f.recent
        ? <span className="pk-pin"><IcoPin /></span>
        : <span className="pk-pin-placeholder" />
      }
      <span className="pk-body">
        <span className="pk-name">{f.name}</span>
        <span className="pk-meta">
          <span style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{path}</span>
          {timeAgo && <><span style={{ color: '#3A3F4E', flexShrink: 0 }}>·</span><span className="pk-meta-time">{timeAgo}</span></>}
        </span>
      </span>
      {isLive && (
        <span className="pk-chip">
          <span className="pk-chip-dot" />
          {tabLabel}
        </span>
      )}
      {isOpening
        ? <span className="pk-spinner" />
        : <span className="pk-chev"><IcoChevRight /></span>
      }
    </button>
  )
}

/* ══════════════════════════════════════════════════════════════════════════
   PickerScreen
   ══════════════════════════════════════════════════════════════════════════ */
export default function PickerScreen({ active }) {
  const { state, dispatch } = useApp()
  const { invoke } = useUiActions()
  const { folders, activeKey, tabs, usage } = state

  // 11 — busca persistida em sessionStorage
  const [search, setSearch] = useState(() => {
    try { return sessionStorage.getItem('picker-search') || '' } catch { return '' }
  })
  const [customPath,   setCustomPath]   = useState('')
  const [menuOpen,     setMenuOpen]     = useState(false)
  const [lastSaved,    setLastSaved]    = useState('')
  const [saving,       setSaving]       = useState(false)
  const [defaultParent,setDefaultParent]= useState('')
  // 2 — feedback de abertura
  const [openingPath,  setOpeningPath]  = useState(null)
  // 6 — ordenação ('recent' | 'name')
  const [sortBy, setSortBy] = useState(() => {
    try { return localStorage.getItem('picker-sort') || 'recent' } catch { return 'recent' }
  })
  // 4 — menu de contexto
  const [ctxMenu, setCtxMenu] = useState(null)  // { folder, x, y }

  // 10 — AbortController para loadProjects
  const loadingRef = useRef(false)
  const abortRef   = useRef(null)

  // ── persistir busca ──────────────────────────────────────────────────────
  function handleSearchChange(v) {
    setSearch(v)
    try { sessionStorage.setItem('picker-search', v) } catch {}
  }

  // ── persistir sort ───────────────────────────────────────────────────────
  function toggleSort() {
    const next = sortBy === 'recent' ? 'name' : 'recent'
    setSortBy(next)
    try { localStorage.setItem('picker-sort', next) } catch {}
  }

  // ── fetchLastSaved ───────────────────────────────────────────────────────
  useEffect(() => { if (active) fetchLastSaved() }, [active])

  async function fetchLastSaved() {
    try {
      const r = await apiFetch('/api/last_saved')
      const d = await r.json()
      if (d.saved_at) setLastSaved(d.saved_at)
    } catch {}
  }

  async function saveStateNow() {
    setSaving(true)
    try {
      const r = await api('/api/save_state', {})
      const d = await r.json()
      if (d.saved_at) setLastSaved(d.saved_at)
    } catch {}
    setSaving(false)
  }

  function formatSavedTime(iso) {
    if (!iso) return ''
    try {
      return new Date(iso).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
    } catch { return iso }
  }

  // 10 — loadProjects com abort controller
  useEffect(() => {
    if (active) loadProjects()
    return () => { abortRef.current?.abort() }
  }, [active])

  async function loadProjects() {
    if (loadingRef.current) { abortRef.current?.abort() }
    abortRef.current = new AbortController()
    loadingRef.current = true
    try {
      const r = await apiFetch('/api/projects', { signal: abortRef.current.signal })
      const d = await r.json()
      dispatch({ type: 'SET_FOLDERS', folders: d.folders })
      dispatch({ type: 'SET_QUICK_PROMPTS', quickPrompts: d.quick || [] })
      if (d.default_parent) setDefaultParent(d.default_parent)
    } catch (e) {
      if (e.name !== 'AbortError') console.warn('loadProjects error', e)
    } finally {
      loadingRef.current = false
    }
  }

  // 2 — abertura com feedback
  function openPath(p) {
    setOpeningPath(p)
    dispatch({ type: 'SET_OPENING_NEW', value: true })
    api('/api/open', { path: p }).catch(() => {})
    // limpa o estado de abertura após 4s (fallback caso SSE não chegue)
    setTimeout(() => setOpeningPath(v => v === p ? null : v), 4000)
  }

  function openCustom() {
    const p = customPath.trim()
    if (p) { setCustomPath(''); openPath(p) }
  }

  async function createFolder() {
    const parent = (customPath.trim() || defaultParent).trim()
    if (!parent) { alert('Não foi possível determinar a pasta onde criar.'); return }
    const name = prompt('Nome da nova pasta:')
    if (!name || !name.trim()) return
    if (!confirm(`Criar a pasta "${name.trim()}" em:\n${parent}?`)) return
    try {
      const r = await api('/api/create_folder', { parent_path: parent, name: name.trim() })
      const d = await r.json()
      if (d.ok) {
        setCustomPath('')
        await loadProjects()
        openPath(d.path)
      } else {
        alert('Erro: ' + (d.error || 'não foi possível criar a pasta'))
      }
    } catch { alert('Erro ao criar a pasta.') }
  }

  function back() {
    if (activeKey && tabs[activeKey]) dispatch({ type: 'SET_SCREEN', screen: 'chat' })
  }

  function shutdown() {
    if (!confirm('Encerrar a aplicação? O servidor no PC vai desligar e você precisará iniciá-lo de novo.')) return
    api('/api/shutdown', {}).catch(() => {})
    document.body.innerHTML = '<div style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">⏻ Aplicação encerrada.<br><br>Você já pode fechar esta aba.</div>'
  }

  function restartApp() {
    if (!confirm('Reiniciar a aplicação? O servidor vai recarregar com as últimas alterações.')) return
    api('/api/restart', {}).catch(() => {})
    document.body.innerHTML = '<div id="restartmsg" style="padding:40px;text-align:center;font-size:22px;color:#e8eaf0">🔄 Reiniciando...<br><br><span style="font-size:16px;color:#8bc34a">Reconectando automaticamente...</span></div>'
    const deadline = Date.now() + 120_000
    function pollRestart() {
      if (Date.now() > deadline) {
        document.body.innerHTML = '<div style="padding:40px;text-align:center;font-size:18px;color:#ef4444">❌ Não foi possível reconectar.<br><br><button onclick="location.reload()" style="margin-top:16px;padding:10px 24px;font-size:16px;background:#3b82f6;color:#fff;border:none;border-radius:10px;cursor:pointer">Tentar novamente</button></div>'
        return
      }
      fetch('/api/projects?t=' + encodeURIComponent(T))
        .then(() => location.reload())
        .catch(() => setTimeout(pollRestart, 1500))
    }
    setTimeout(pollRestart, 1000)
  }

  function openUsage() { invoke('openUsage') }
  function closeMenu() { setMenuOpen(false) }

  // 4 — handler do menu de contexto
  const handleContextMenu = useCallback((folder, x, y) => {
    // posiciona o menu sem sair da tela
    const menuW = 210, menuH = 110
    const cx = Math.min(x, window.innerWidth  - menuW - 8)
    const cy = Math.min(y, window.innerHeight - menuH - 8)
    setCtxMenu({ folder, x: cx, y: cy })
  }, [])

  function closeCtx() { setCtxMenu(null) }

  function ctxOpen() {
    if (!ctxMenu) return
    openPath(ctxMenu.folder.path)
    closeCtx()
  }

  function ctxPipeline() {
    if (!ctxMenu) return
    dispatch({ type: 'SET_PIPELINE_PENDING', value: true })
    openPath(ctxMenu.folder.path)
    closeCtx()
  }

  // ── filtro + ordenação ────────────────────────────────────────────────────
  const q = search.trim().toLowerCase()
  // 7 — filtra por nome E path
  const filtered = folders.filter(f =>
    f.name.toLowerCase().includes(q) ||
    f.path.toLowerCase().includes(q)
  )

  // 6 — ordena
  function sortedList(list) {
    if (sortBy === 'name') return [...list].sort((a, b) => a.name.localeCompare(b.name, 'pt-BR'))
    return list  // 'recent' = ordem da API
  }

  const pinned  = sortedList(filtered.filter(f => f.recent))
  const recents = sortedList(filtered.filter(f => !f.recent))

  // custo do dia
  const todayKey  = new Date().toISOString().slice(0, 10)
  const todayCost = usage?.by_day?.[todayKey] ?? usage?.total_usd ?? null
  const costLabel = todayCost != null
    ? 'US$ ' + todayCost.toFixed(2).replace('.', ',') + ' hoje'
    : null

  const hasActive = activeKey && tabs[activeKey]
  const showBack  = hasActive || Object.keys(tabs).length > 0

  return (
    <div className={'scr' + (active ? ' on' : '')} id="picker">
      <style>{CSS}</style>

      {/* ── Header ── */}
      <div className="pk-head">
        {showBack && (
          <button className="pk-icon-btn" onClick={back} aria-label="Voltar">
            <IcoChevLeft />
          </button>
        )}
        <h1>Projetos</h1>
        <button className="pk-icon-btn pk-primary" onClick={createFolder} aria-label="Nova pasta">
          <IcoPlus />
        </button>
        <button className="pk-icon-btn" onClick={() => setMenuOpen(true)} aria-label="Mais opções">
          <IcoDots />
        </button>
      </div>

      {/* ── Trilho de status ── */}
      <div className={'pk-rail' + (!lastSaved && !saving ? ' pk-rail--warn' : '')}>
        <span className="pk-led" />
        {saving
          ? <span>salvando…</span>
          : lastSaved
            ? <span>salvo {formatSavedTime(lastSaved)}</span>
            : <span>ainda não salvo</span>
        }
        {costLabel && (
          <>
            <span className="pk-sep">·</span>
            <span className="pk-cost">{costLabel}</span>
          </>
        )}
      </div>

      {/* ── Busca + sort ── */}
      <div className="pk-search-wrap">
        <div className="pk-search-outer">
          <span className="pk-search-ico"><IcoSearch /></span>
          <input
            className="pk-search"
            type="search"
            placeholder="Buscar projeto ou caminho"
            value={search}
            onChange={e => handleSearchChange(e.target.value)}
            aria-label="Buscar projeto"
          />
        </div>
        {/* 6 — toggle de ordenação */}
        <button
          className={'pk-sort-btn' + (sortBy === 'name' ? ' pk-sort-active' : '')}
          onClick={toggleSort}
          title={sortBy === 'recent' ? 'Ordenado por recência — clique para ordenar por nome' : 'Ordenado por nome — clique para ordenar por recência'}
        >
          {sortBy === 'name' ? <IcoSortName /> : <IcoSortTime />}
          {sortBy === 'name' ? 'A–Z' : 'Rec.'}
        </button>
      </div>

      {/* ── Lista ── */}
      <div className="pk-list">
        {filtered.length === 0 && (
          <div className="pk-empty">
            <b>Nenhum projeto encontrado.</b>
            Cole o caminho da pasta abaixo para abrir.
          </div>
        )}

        {pinned.length > 0 && (
          <>
            <div className="pk-section">Fixados</div>
            {pinned.map(f => (
              <ProjectRow
                key={f.path}
                f={f}
                tabs={tabs}
                isOpening={openingPath === f.path}
                onOpen={openPath}
                onContextMenu={handleContextMenu}
              />
            ))}
          </>
        )}

        {recents.length > 0 && (
          <>
            <div className="pk-section">Recentes</div>
            {recents.map(f => (
              <ProjectRow
                key={f.path}
                f={f}
                tabs={tabs}
                isOpening={openingPath === f.path}
                onOpen={openPath}
                onContextMenu={handleContextMenu}
              />
            ))}
          </>
        )}
      </div>

      {/* ── Dock ── */}
      <div className="pk-dock">
        <input
          className="pk-dock-input"
          type="text"
          placeholder="~/caminho/da/pasta"
          value={customPath}
          onChange={e => setCustomPath(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && openCustom()}
          aria-label="Caminho da pasta"
        />
        <button className="pk-dock-btn" onClick={openCustom}>Abrir</button>
      </div>

      {/* ── Menu sheet ── */}
      {menuOpen && (
        <div className="menu-overlay" onClick={closeMenu}>
          <div className="menu-sheet" onClick={e => e.stopPropagation()}>
            <div className="menu-handle" />
            <button className="menu-item" onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'settings' }) }}>
              ⚙️ Configurações
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'ports' }) }}>
              🔌 Portas do sistema
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); dispatch({ type: 'SET_SCREEN', screen: 'project_ports' }) }}>
              📋 Portas dos projetos
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); openUsage() }}>
              💰 Ver uso / custo
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); createFolder() }}>
              📁 Criar nova pasta
            </button>
            <button className="menu-item" onClick={() => { closeMenu(); saveStateNow() }}>
              💾 Salvar estado agora
            </button>
            <button className="menu-item menu-item--warn" onClick={() => { closeMenu(); restartApp() }}>
              🔄 Reiniciar aplicação
            </button>
            <button className="menu-item menu-item--danger" onClick={() => { closeMenu(); shutdown() }}>
              ⏻ Encerrar aplicação
            </button>
          </div>
        </div>
      )}

      {/* 4 — Menu de contexto (long-press / right-click) ── */}
      {ctxMenu && (
        <>
          <div className="pk-ctx-overlay" onClick={closeCtx} onContextMenu={e => { e.preventDefault(); closeCtx() }} />
          <div className="pk-ctx-menu" style={{ left: ctxMenu.x, top: ctxMenu.y }}>
            <div className="pk-ctx-title">{ctxMenu.folder.name}</div>
            <button className="pk-ctx-item" onClick={ctxOpen}>
              ▶ Abrir projeto
            </button>
            <button className="pk-ctx-item pk-ctx-accent" onClick={ctxPipeline}>
              🏭 Abrir em Linha de Produção
            </button>
          </div>
        </>
      )}
    </div>
  )
}
