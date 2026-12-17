import { useSyncExternalStore } from 'react'
import { KEY, readGroupByProject } from './groupByProjectPref'

/**
 * P44 — "Agrupar abas do mesmo projeto automaticamente": opção POR APARELHO (localStorage),
 * LIGADA por padrão (P10.1.4: migração única das instalações existentes, ver groupByProjectPref.js). A lista de seções recolhidas também é lembrada por aparelho.
 * Configurações > Abas, o menu da sidebar, a Sidebar/drawer e a Visão Geral compartilham o mesmo valor.
 */
const COLLAPSED_KEY = 'group-by-project-collapsed'
const subs = new Set()
let cache = { on: null, collapsed: null }

function readOn() {
  try { return readGroupByProject(localStorage) } catch { return true }
}
function readCollapsed() {
  try {
    const v = JSON.parse(localStorage.getItem(COLLAPSED_KEY) || '[]')
    return Array.isArray(v) ? v : []
  } catch { return [] }
}
const emit = () => { cache = { on: null, collapsed: null }; subs.forEach(fn => fn()) }

export function getGroupByProject() { return readOn() }
export function setGroupByProject(v) {
  try { localStorage.setItem(KEY, v ? '1' : '0') } catch { /* modo privado */ }
  emit()
}
export function toggleProjectCollapsed(id) {
  const cur = readCollapsed()
  const next = cur.includes(id) ? cur.filter(x => x !== id) : [...cur, id]
  try { localStorage.setItem(COLLAPSED_KEY, JSON.stringify(next)) } catch { /* modo privado */ }
  emit()
}

const subscribe = fn => {
  subs.add(fn)
  const onStorage = e => { if (e.key === KEY || e.key === COLLAPSED_KEY || e.key === null) { cache = { on: null, collapsed: null }; fn() } }
  window.addEventListener('storage', onStorage)
  return () => { subs.delete(fn); window.removeEventListener('storage', onStorage) }
}

function snapOn() { return readOn() }
function snapCollapsed() {
  // useSyncExternalStore exige referência estável enquanto nada mudou
  if (cache.collapsed === null) cache.collapsed = readCollapsed()
  return cache.collapsed
}

export default function useGroupByProject() {
  const on = useSyncExternalStore(subscribe, snapOn)
  const collapsed = useSyncExternalStore(subscribe, snapCollapsed)
  return { on, setOn: setGroupByProject, collapsed, toggleCollapsed: toggleProjectCollapsed }
}
