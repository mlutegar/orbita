import { useSyncExternalStore } from 'react'

/**
 * P57 — "Ocultar grupos vazios": opção POR APARELHO (localStorage), desligada por padrão.
 * Só esconde na lista; o grupo continua existindo e aparece nos menus "Mover para o grupo".
 */
const KEY = 'hide-empty-groups'
const subs = new Set()

function read() {
  try { return localStorage.getItem(KEY) === '1' } catch { return false }
}
export function setHideEmptyGroups(v) {
  try { localStorage.setItem(KEY, v ? '1' : '0') } catch { /* modo privado */ }
  subs.forEach(fn => fn())
}
const subscribe = fn => {
  subs.add(fn)
  const onStorage = e => { if (e.key === KEY || e.key === null) fn() }
  window.addEventListener('storage', onStorage)
  return () => { subs.delete(fn); window.removeEventListener('storage', onStorage) }
}

export default function useHideEmptyGroups() {
  const on = useSyncExternalStore(subscribe, read)
  return { on, setOn: setHideEmptyGroups }
}
