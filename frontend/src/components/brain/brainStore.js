// Brain-P2 — estado de UI do Brain Connect (painel aberto, largura, modais, rascunho de importação).
// Store mínimo fora do AppContext; só guarda preferências de layout no localStorage (nunca a URL da conversa).
import { useSyncExternalStore } from 'react'

const LS = 'brain_ui_v1'
const DEFAULTS = { open: false, width: 420, maximized: false, minimized: false, mobileView: 'session' }

function load() {
  try { return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(LS) || '{}'), modal: null, draft: null, selection: '', autoPaste: false } }
  catch { return { ...DEFAULTS, modal: null, draft: null, selection: '', autoPaste: false } }
}

let state = load()
const subs = new Set()

function persist() {
  try {
    const { open, width, maximized, minimized, mobileView } = state
    localStorage.setItem(LS, JSON.stringify({ open, width, maximized, minimized, mobileView }))
  } catch { /* sem localStorage: segue só em memória */ }
}

export function brainSet(patch) {
  state = { ...state, ...patch }
  persist()
  subs.forEach(f => f())
}
export const brainGet = () => state
export const useBrainUi = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, brainGet)

export const clampWidth = (w, total) => Math.max(300, Math.min(Math.round(w), Math.max(320, Math.round((total || 1200) * 0.7))))

export const brainActions = {
  open: () => brainSet({ open: true, minimized: false, mobileView: 'brain' }),
  close: () => brainSet({ open: false, maximized: false, minimized: false, mobileView: 'session' }),
  toggle: () => brainSet(state.open ? { open: false, maximized: false, minimized: false, mobileView: 'session' } : { open: true, minimized: false, mobileView: 'brain' }),
  maximize: () => brainSet({ maximized: !state.maximized, minimized: false }),
  minimize: () => brainSet({ minimized: !state.minimized, maximized: false }),
  resize: (w) => brainSet({ width: w }),
  showSession: () => brainSet({ mobileView: 'session' }),
  showBrain: () => brainSet({ open: true, mobileView: 'brain' }),
  modal: (name, extra) => brainSet({ modal: name, autoPaste: false, ...(extra || {}) }),
  // A seleção é capturada ANTES de abrir o modal (o clique no botão não pode apagá-la).
  captureSelection: () => {
    let s = ''
    try { s = String(window.getSelection?.()?.toString() || '') } catch { /* ignora */ }
    brainSet({ selection: s })
  },
  setDraft: (draft) => brainSet({ draft }),
}
