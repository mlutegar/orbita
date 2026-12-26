import { useSyncExternalStore, useEffect } from 'react'
import { api, apiFetch } from '../api'
import { FALLBACK_MODEL_ID } from '../utils/tabName'

/**
 * Modelo padrão para abas novas (por usuário, salvo no banco — vale no PC e no celular)
 * e lista de modelos do Claude. Estado de módulo compartilhado entre Configurações,
 * lista "Modelo" do chat e modal de nome de aba.
 */
let state = { model: FALLBACK_MODEL_ID, warning: null, models: [], catalog: null, refreshing: false, loaded: false }
const subs = new Set()
let inflight = null

function set(patch) {
  state = { ...state, ...patch }
  subs.forEach(fn => fn())
}

export function refreshDefaultModel() {
  if (inflight) return inflight
  inflight = Promise.all([
    apiFetch('/api/default_model').then(r => r.json()).catch(() => null),
    apiFetch('/api/models').then(r => r.json()).catch(() => null),
  ]).then(([dm, md]) => {
    const patch = { loaded: true }
    if (dm && dm.model) { patch.model = dm.model; patch.warning = dm.warning || null }
    const list = md?.claude?.models
    if (Array.isArray(list)) patch.models = list
    if (md?.claude?.catalog) patch.catalog = md.claude.catalog
    set(patch)
  }).finally(() => { inflight = null })
  return inflight
}

/** "Atualizar modelos": o servidor consulta o Claude Code agora (com intervalo mínimo) e devolve a lista. */
export async function refreshModelCatalog() {
  set({ refreshing: true })
  try {
    const r = await api('/api/models/refresh', {}, { noRetry: true, timeout: 45000 })
    const d = await r.json().catch(() => null)
    const patch = { refreshing: false }
    if (r.ok && Array.isArray(d?.claude?.models)) { patch.models = d.claude.models; patch.catalog = d.claude.catalog || null }
    set(patch)
    return { ok: r.ok, data: d }
  } catch {
    set({ refreshing: false })
    return { ok: false, data: null }
  }
}

/** Salva o padrão no servidor; devolve { ok, error }. */
export async function saveDefaultModel(model, opts = {}) {
  try {
    const r = await api('/api/default_model', opts.custom ? { model, custom: true } : { model }, { noRetry: true, timeout: 15000 })
    const d = await r.json().catch(() => ({}))
    if (!r.ok) return { ok: false, error: d.error || 'Não foi possível salvar o modelo padrão' }
    set({ model: d.model || model, warning: null })
    if (opts.custom) refreshDefaultModel()          // o ID personalizado passa a constar na lista
    return { ok: true }
  } catch {
    return { ok: false, error: 'Sem resposta do Órbita ao salvar o modelo padrão' }
  }
}

const subscribe = fn => { subs.add(fn); return () => subs.delete(fn) }
const snapshot = () => state

export default function useDefaultModel() {
  const s = useSyncExternalStore(subscribe, snapshot)
  useEffect(() => { if (!state.loaded) refreshDefaultModel() }, [])
  return { defaultModel: s.model, warning: s.warning, models: s.models, catalog: s.catalog, refreshing: s.refreshing, loaded: s.loaded, refresh: refreshDefaultModel }
}
