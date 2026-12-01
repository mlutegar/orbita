import { useCallback, useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { useUiActions } from '../context/UiActionsContext'

/**
 * Estado da atualização automática (GET /api/update/status).
 * `poll`: consulta de tempos em tempos (a verificação diária roda no servidor;
 * aqui só lemos o resultado). Enquanto baixa/instala consulta mais rápido.
 */
export default function useUpdate({ poll = false } = {}) {
  const { invoke } = useUiActions()
  const [st, setSt] = useState(null)
  const [busy, setBusy] = useState(false)
  const alive = useRef(true)

  const load = useCallback(async () => {
    try {
      const r = await apiFetch('/api/update/status')
      if (r.ok && alive.current) setSt(await r.json())
    } catch { /* servidor reiniciando durante a atualização */ }
  }, [])

  useEffect(() => {
    alive.current = true
    load()
    return () => { alive.current = false }
  }, [load])

  const working = !!st && (st.state === 'downloading' || st.state === 'installing' || st.state === 'checking')
  useEffect(() => {
    if (!poll && !working) return undefined
    const id = setInterval(load, working ? 1000 : 5 * 60 * 1000)
    return () => clearInterval(id)
  }, [poll, working, load])

  const post = useCallback(async (path, body) => {
    setBusy(true)
    try {
      const r = await api(path, body, { noRetry: true, timeout: 60000 })
      const d = await r.json().catch(() => ({}))
      if (alive.current && r.ok) setSt(d)
      return { ok: r.ok, status: r.status, data: d }
    } catch {
      return { ok: false, status: 0, data: { error: 'sem resposta do Órbita' } }
    } finally {
      if (alive.current) setBusy(false)
    }
  }, [])

  const check = useCallback(() => post('/api/update/check', {}), [post])
  const setSettings = useCallback((patch) => post('/api/update/settings', patch), [post])
  const later = useCallback(() => post('/api/update/settings', { dismiss: true }), [post])

  const install = useCallback(async () => {
    let r = await post('/api/update/install', {})
    if (r.status === 409) {
      const n = r.data.busy || 1
      const ok = await invoke('confirm', {
        title: 'Claude trabalhando',
        message: `Há ${n} aba${n > 1 ? 's' : ''} com o Claude trabalhando. Atualizar agora fecha o Órbita e interrompe esse trabalho. Atualizar mesmo assim?`,
        confirmLabel: 'Atualizar mesmo assim', cancelLabel: 'Esperar', danger: true,
      })
      if (!ok) return r
      r = await post('/api/update/install', { force: true })
    }
    if (!r.ok && alive.current) setSt(s => ({ ...(s || {}), error: r.data.error || 'Falha ao atualizar.' }))
    return r
  }, [post, invoke])

  return { st, busy, load, check, install, later, setSettings }
}
