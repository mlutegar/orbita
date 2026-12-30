// P10.1.46 — continuações dos cartões visíveis na conversa, publicadas pelo próprio cartão para a faixa "Pendentes".
// Não é um registro de envio: o estado vem do cartão (registro do servidor + aba). Só o "dispensar" é guardado aqui (por aparelho, reversível).
import { useSyncExternalStore } from 'react'

const LS = 'obrain_fu_dismissed'
const read = () => { try { return new Set(JSON.parse(localStorage.getItem(LS)) || []) } catch { return new Set() } }
let snapshot = { entries: new Map(), dismissed: read() }
const subs = new Set()
const emit = (patch) => { snapshot = { ...snapshot, ...patch }; subs.forEach(f => f()) }

export function publishFollowup(entry) {
  const prev = snapshot.entries.get(entry.key)
  if (prev && Object.keys(entry).every(k => prev[k] === entry[k])) return
  emit({ entries: new Map(snapshot.entries).set(entry.key, entry) })
}
export function removeFollowup(key) {
  if (!snapshot.entries.has(key)) return
  const entries = new Map(snapshot.entries); entries.delete(key); emit({ entries })
}
export function setDismissed(key, on) {
  const dismissed = read(); on ? dismissed.add(key) : dismissed.delete(key)
  try { localStorage.setItem(LS, JSON.stringify([...dismissed])) } catch { /* sem storage */ }
  emit({ dismissed })
}
export const useFollowups = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snapshot)
