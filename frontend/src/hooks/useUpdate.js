import { useCallback, useEffect, useRef, useState } from 'react'
import { api, apiFetch } from '../api'
import { useUiActions } from '../context/UiActionsContext'

const WORKING = ['checking', 'downloading', 'verifying', 'preparing', 'closing']

/** Texto da etapa atual da atualização (ou '' se parado). `offline` = o servidor sumiu no meio. */
export function stageText(st, offline = false) {
  if (!st) return ''
  if (offline && ['preparing', 'closing', 'verifying'].includes(st.state)) {
    return 'O Órbita fechou para instalar — ele reabre sozinho em instantes.'
  }
  switch (st.state) {
    case 'downloading': return `Baixando… ${Math.round((st.progress || 0) * 100)}%`
    case 'verifying': return 'Verificando o arquivo baixado…'
    case 'preparing': return 'Preparando a instalação…'
    case 'closing': return 'Fechando o Órbita… ele reabre sozinho já atualizado.'
    default: return ''
  }
}

/**
 * Estado da atualização automática (GET /api/update/status).
 * `poll`: consulta de tempos em tempos (a verificação diária roda no servidor;
 * aqui só lemos o resultado). Enquanto baixa/instala consulta mais rápido.
 */
export default function useUpdate({ poll = false } = {}) {
  const { invoke } = useUiActions()
  const [st, setSt] = useState(null)
  const [busy, setBusy] = useState(false)
  const [offline, setOffline] = useState(false)
  const alive = useRef(true)

  const load = useCallback(async () => {
    try {
      const r = await apiFetch('/api/update/status')
      if (r.ok && alive.current) { setSt(await r.json()); setOffline(false) }
    } catch {
      // servidor fechando/reiniciando durante a atualização: mantém a última etapa conhecida
      if (alive.current) setOffline(true)
    }
  }, [])

  useEffect(() => {
    alive.current = true
    load()
    return () => { alive.current = false }
  }, [load])

  const working = !!st && WORKING.includes(st.state)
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

  const check = useCallback(async () => {
    const r = await post('/api/update/check', {})
    if (!r.ok && alive.current) {
      const message = `Não foi possível buscar atualizações: ${r.data.error || 'sem resposta do Órbita'}.`
      setSt(s => ({ ...(s || {}), check_result: { kind: 'error', message, ts: Date.now() / 1000 } }))
    }
    return r
  }, [post])
  const setSettings = useCallback((patch) => post('/api/update/settings', patch), [post])
  const later = useCallback(() => post('/api/update/settings', { dismiss: true }), [post])
  const ack = useCallback(() => post('/api/update/settings', { ack: true }), [post])

  const install = useCallback(async () => {
    let r = await post('/api/update/install', {})
    if (r.status === 409 && r.data.code === 'activity_unknown') {
      // não sabemos se há trabalho em andamento: nada é instalado, nem com confirmação
      if (alive.current) setSt(s => ({ ...(s || {}), error: r.data.error || 'Não foi possível saber se há execuções ativas. Tente de novo em instantes.' }))
      return r
    }
    if (r.status === 409 && r.data.code !== 'already_active') {
      const waiting = r.data.activity?.waiting_bg || []
      const n = r.data.busy || (waiting.length ? 0 : 1)
      const what = [
        n ? `Há ${n} aba${n > 1 ? 's' : ''} com o Claude trabalhando.` : '',
        waiting.length ? `Aguardando tarefa em segundo plano (${waiting.length}): ${waiting.join('; ')}.` : '',
      ].filter(Boolean).join(' ')
      const ok = await invoke('confirm', {
        title: 'Claude trabalhando',
        message: `${what} Atualizar agora fecha o Órbita e interrompe esse trabalho. Atualizar mesmo assim?`,
        confirmLabel: 'Atualizar mesmo assim', cancelLabel: 'Esperar', danger: true,
      })
      if (!ok) return r
      r = await post('/api/update/install', { force: true })
    }
    if (!r.ok && alive.current) setSt(s => ({ ...(s || {}), error: r.data.error || 'Falha ao atualizar.' }))
    return r
  }, [post, invoke])

  return { st, busy, offline, load, check, install, later, ack, setSettings }
}
