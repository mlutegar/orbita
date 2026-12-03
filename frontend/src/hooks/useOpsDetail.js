import { useSyncExternalStore } from 'react'
import { OPS_MODES } from '../utils/opsGroups'

/**
 * P59 — "Detalhes das operações no chat": Recolhido (padrão) / Expandido / Oculto.
 * Opção POR APARELHO (localStorage), como as outras de Aparência.
 */
const KEY = 'ops-detail'
const subs = new Set()

function read() {
  try {
    const v = localStorage.getItem(KEY)
    return OPS_MODES.includes(v) ? v : 'collapsed'
  } catch { return 'collapsed' }
}
export function setOpsDetail(v) {
  try { localStorage.setItem(KEY, OPS_MODES.includes(v) ? v : 'collapsed') } catch { /* modo privado */ }
  subs.forEach(fn => fn())
}
const subscribe = fn => {
  subs.add(fn)
  const onStorage = e => { if (e.key === KEY || e.key === null) fn() }
  window.addEventListener('storage', onStorage)
  return () => { subs.delete(fn); window.removeEventListener('storage', onStorage) }
}

export default function useOpsDetail() {
  const mode = useSyncExternalStore(subscribe, read)
  return { mode, setMode: setOpsDetail }
}
