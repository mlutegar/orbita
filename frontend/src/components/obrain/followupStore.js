// P10.1.46 — continuações dos cartões visíveis na conversa, publicadas pelo próprio cartão para a faixa "Pendentes".
// Não é um registro de envio: o estado vem do cartão (registro do servidor + aba).
// P10.1.52: "dispensar" é gravado no servidor (vale em todos os aparelhos). Dispensas antigas do localStorage continuam respeitadas
// neste aparelho e saem dele ao restaurar.
import { useSyncExternalStore } from 'react'
import { oGet, oPost } from './obrainApi'

const LS = 'obrain_fu_dismissed'
const read = () => { try { return new Set(JSON.parse(localStorage.getItem(LS)) || []) } catch { return new Set() } }
const server = {}      // projeto -> chaves dispensadas no servidor
const union = () => new Set([...read(), ...Object.values(server).flat()])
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
export async function loadDismissed(project) {
  const r = await oGet('followups/dismissed', { project }).catch(() => null)
  if (r?.keys) { server[project] = r.keys; emit({ dismissed: union() }) }
}
export async function setDismissed(project, key, on) {
  const r = await oPost('followups/dismissed', { project, key, dismissed: on }).catch(() => null)
  if (!r?.ok) return { ok: false, error: r?.error || 'Sem conexão: nada foi alterado.' }
  if (!on) { const old = read(); if (old.delete(key)) { try { localStorage.setItem(LS, JSON.stringify([...old])) } catch { /* sem storage */ } } }
  server[project] = r.keys
  emit({ dismissed: union() })
  return { ok: true }
}
export const useFollowups = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f) }, () => snapshot)
