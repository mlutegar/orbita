// P10.1 — seleção atual do Órbita Brain (projeto/aba). Fora do AppContext; só preferências leves em localStorage.
// P10.1.7 — cadastro de Brains compartilhado (barra lateral única + tela do Brain) e preferência da seção BRAINS.
import { useSyncExternalStore } from 'react'
import { oGet } from './obrainApi'

const LS = 'obrain_ui_v1'
function load() {
  try {
    const o = JSON.parse(localStorage.getItem(LS) || '{}')
    // 'chosen': o usuário já abriu algum Brain (preferências antigas com projeto salvo contam como escolha)
    return { project: 'global', tab: 'chat', sbOpen: true, ...o, chosen: o.chosen !== undefined ? !!o.chosen : !!o.project }
  } catch { return { project: 'global', tab: 'chat', sbOpen: true, chosen: false } }
}
let state = load()
const subs = new Set()
export function obrainSet(patch) {
  state = { ...state, ...patch, ...(patch.project !== undefined ? { chosen: true } : {}) }
  try { localStorage.setItem(LS, JSON.stringify({ project: state.project, tab: state.tab, sbOpen: state.sbOpen, chosen: state.chosen })) } catch { /* sem localStorage */ }
  subs.forEach(f => f())
}
export const obrainGet = () => state
export const useObrain = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, obrainGet)

// ── cadastro de Brains: UMA requisição em andamento por vez, compartilhada por todos os componentes ──
let cfgState = { cfg: null, denied: '', loading: false }
const cfgSubs = new Set()
let inflight = null
let lastLoad = 0
const emitCfg = () => cfgSubs.forEach(f => f())

export function refreshBrainCfg({ force = false } = {}) {
  if (inflight) return inflight
  if (!force && cfgState.cfg && Date.now() - lastLoad < 4000) return Promise.resolve(cfgState.cfg)
  cfgState = { ...cfgState, loading: true }
  inflight = oGet('config').then(r => {
    if (r.status === 403) cfgState = { cfg: null, denied: r.error || 'Apenas o administrador usa o Órbita Brain.', loading: false }
    else if (r.ok !== false) cfgState = { cfg: r, denied: '', loading: false }
    else cfgState = { ...cfgState, loading: false }
    lastLoad = Date.now()
    emitCfg()
    return cfgState.cfg
  }).catch(() => { cfgState = { ...cfgState, loading: false }; emitCfg(); return cfgState.cfg })
    .finally(() => { inflight = null })
  return inflight
}
export const useBrainCfg = () => useSyncExternalStore(f => { cfgSubs.add(f); return () => cfgSubs.delete(f) }, () => cfgState)
export function _resetBrainCfgForTests() { cfgState = { cfg: null, denied: '', loading: false }; inflight = null; lastLoad = 0 }
