// P10.1 — seleção atual do Órbita Brain (projeto/aba). Fora do AppContext; só preferências leves em localStorage.
import { useSyncExternalStore } from 'react'

const LS = 'obrain_ui_v1'
function load() {
  try { return { project: 'global', tab: 'chat', ...JSON.parse(localStorage.getItem(LS) || '{}') } } catch { return { project: 'global', tab: 'chat' } }
}
let state = load()
const subs = new Set()
export function obrainSet(patch) {
  state = { ...state, ...patch }
  try { localStorage.setItem(LS, JSON.stringify({ project: state.project, tab: state.tab })) } catch { /* sem localStorage */ }
  subs.forEach(f => f())
}
export const obrainGet = () => state
export const useObrain = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, obrainGet)
