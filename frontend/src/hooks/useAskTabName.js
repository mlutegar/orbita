import { useSyncExternalStore } from 'react'

/**
 * "Perguntar o nome ao abrir aba nova?" — preferência POR DISPOSITIVO (localStorage).
 * Antes cada tela lia o localStorage sozinha e só o ícone 🏷 da tela Projetos religava;
 * agora Configurações > Abas e a tela Projetos compartilham o mesmo valor.
 */
const KEY = 'picker-ask-name'
const subs = new Set()

export function getAskTabName() {
  try { return localStorage.getItem(KEY) !== '0' } catch { return true }
}

export function setAskTabName(v) {
  try { localStorage.setItem(KEY, v ? '1' : '0') } catch { /* modo privado */ }
  subs.forEach(fn => fn())
}

const subscribe = fn => {
  subs.add(fn)
  const onStorage = e => { if (e.key === KEY || e.key === null) fn() }
  window.addEventListener('storage', onStorage)
  return () => { subs.delete(fn); window.removeEventListener('storage', onStorage) }
}

export default function useAskTabName() {
  const ask = useSyncExternalStore(subscribe, getAskTabName)
  return [ask, setAskTabName]
}
