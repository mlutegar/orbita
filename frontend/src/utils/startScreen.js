// P10.1.25 (parte A) — tela inicial e modos Abas/Brain. Funções PURAS (testáveis em Node, sem React/DOM).
// "Modo" é derivado da tela: 'home' (neutra) | 'brain' (screen 'obrain') | 'arquivos' (P10.1.42) | 'abas' (qualquer outra).

export const START_PREFS = ['home', 'abas', 'brain', 'resume']
export const DEFAULT_START_PREF = 'home'
export const START_PREF_LABEL = {
  home: 'Mostrar tela inicial',
  abas: 'Abrir Abas',
  brain: 'Abrir Brain',
  resume: 'Retomar onde parei',
}

const PREF_KEY = 'orbita_start_pref'
const LAST_KEY = 'orbita_last_mode'
const userSuffix = (userId) => (userId === undefined || userId === null || userId === '' ? 'local' : String(userId))
export const startPrefKey = (userId) => `${PREF_KEY}:${userSuffix(userId)}`
export const lastModeKey = (userId) => `${LAST_KEY}:${userSuffix(userId)}`

export const isStartPref = (v) => START_PREFS.includes(v)

/** 'home' | 'brain' | 'abas' a partir da tela atual. */
export function modeOfScreen(screen) {
  if (screen === 'home') return 'home'
  if (screen === 'obrain') return 'brain'
  if (screen === 'arquivos') return 'arquivos'
  return 'abas'
}

/** P10.1.36: modo da barra lateral (estado `uiMode`; Configurações mantém o modo de origem). */
export const uiModeOf = (state) => (state && state.uiMode) || modeOfScreen(state && state.screen)

export function readStartPref(storage, userId) {
  try {
    const v = storage.getItem(startPrefKey(userId))
    return isStartPref(v) ? v : DEFAULT_START_PREF
  } catch { return DEFAULT_START_PREF }
}
export function writeStartPref(storage, userId, pref) {
  if (!isStartPref(pref)) return false
  try { storage.setItem(startPrefKey(userId), pref); return true } catch { return false }
}
export function readLastMode(storage, userId) {
  try { const v = storage.getItem(lastModeKey(userId)); return v === 'brain' || v === 'abas' || v === 'arquivos' ? v : null } catch { return null }
}
export function writeLastMode(storage, userId, mode) {
  if (mode !== 'abas' && mode !== 'brain' && mode !== 'arquivos') return false
  try { storage.setItem(lastModeKey(userId), mode); return true } catch { return false }
}

const DIRECT_PARAMS = ['key', 'orbita_file', 'orbita_files', 'tab']
const DIRECT_HASHES = ['#pair', '#updates']

/** O endereço aponta para um destino específico (aba, arquivo, pareamento, atualizações)? Então a Home é ignorada. */
export function hasDirectLink(search = '', hash = '') {
  try {
    const q = new URLSearchParams(search)
    if (DIRECT_PARAMS.some(p => q.has(p) && q.get(p) !== '')) return true
  } catch { /* search inválido */ }
  return DIRECT_HASHES.includes(hash)
}

/**
 * Tela inicial ao abrir: 'home' | 'obrain' | 'picker' ('picker' = comportamento anterior; o HELLO leva ao chat da aba ativa).
 * Janelas secundárias (?w=) e links diretos nunca passam pela Home.
 */
export function resolveStartScreen({ pref, lastMode, search = '', hash = '', secondary = false } = {}) {
  if (secondary || hasDirectLink(search, hash)) return 'picker'
  const p = isStartPref(pref) ? pref : DEFAULT_START_PREF
  if (p === 'abas') return 'picker'
  if (p === 'brain') return 'obrain'
  if (p === 'resume') return lastMode === 'brain' ? 'obrain' : lastMode === 'arquivos' ? 'arquivos' : 'picker'
  return 'home'
}

/** Tela de destino ao escolher o modo Abas: a última tela de Abas (se ainda válida) ou o chat/Projetos. */
export function abasTarget({ lastAbasScreen, activeKey, tabs }) {
  const hasTab = !!(activeKey && tabs && tabs[activeKey])
  const s = lastAbasScreen
  if (s && s !== 'home' && s !== 'obrain' && s !== 'arquivos') {
    if ((s === 'chat' || s === 'terminal') && !hasTab) return 'picker'
    return s
  }
  return hasTab ? 'chat' : 'picker'
}
