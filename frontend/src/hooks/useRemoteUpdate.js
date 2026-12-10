import { useCallback, useEffect, useRef, useState } from 'react'
import { T } from '../api'
import { ACTIVE, reconnectDelay, isStaleFrontend, randomId, refreshPwa } from '../utils/remoteUpdate'

const BUILT = typeof __APP_VERSION__ !== 'undefined' ? __APP_VERSION__ : 'dev'
const url = p => p + (T ? (p.includes('?') ? '&' : '?') + 't=' + encodeURIComponent(T) : '')

/**
 * Atualização remota (P3.3): estado REAL do servidor (GET /api/update/remote/status) + ações.
 * - `offline`: a consulta falhou. Durante `restarting/installing` isso é ESPERADO ("Reconectando"): tenta de novo com
 *   recuo progressivo, sem o usuário fechar/abrir o navegador. Voltar a conectar não é sucesso: só `state=done` do servidor.
 * - Quando o backend tem versão diferente do front em cache (PWA antiga), limpa os caches e recarrega (uma vez por versão).
 */
export default function useRemoteUpdate() {
  const [v, setV] = useState(null)
  const [offline, setOffline] = useState(false)
  const [since, setSince] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const alive = useRef(true)
  const attempt = useRef(0)
  const csrf = useRef('')
  const lastOp = useRef(null)
  const wasActive = useRef(false)

  const call = useCallback(async (path, method = 'GET', body) => {
    const r = await fetch(url(path), {
      method, credentials: 'same-origin', cache: 'no-store',
      headers: { 'Content-Type': 'application/json', 'X-Orbita-CSRF': csrf.current },
      body: method === 'GET' ? undefined : JSON.stringify(body || {}),
    })
    const d = await r.json().catch(() => ({}))
    return { ok: r.ok, status: r.status, data: d }
  }, [])

  const load = useCallback(async () => {
    try {
      const r = await call('/api/update/remote/status')
      if (!alive.current) return
      if (r.status === 401) { setOffline(false); return }
      if (!r.ok) { setError(r.data.error || 'Não foi possível consultar o Órbita.'); return }
      attempt.current = 0
      setOffline(false); setSince(0); setError('')
      csrf.current = r.data.csrf || csrf.current
      lastOp.current = r.data.op
      setV(r.data)
      // reconectou depois de reiniciar: front antigo em cache => troca os assets e o cache da PWA
      if (wasActive.current && r.data.op && r.data.op.state === 'done' && isStaleFrontend(BUILT, r.data.version)) {
        const flag = 'orbita-pwa-refreshed-' + r.data.version
        if (!sessionStorage.getItem(flag)) { sessionStorage.setItem(flag, '1'); refreshPwa() }
      }
      wasActive.current = !!(r.data.op && ACTIVE.includes(r.data.op.state))
    } catch {
      if (!alive.current) return
      attempt.current += 1
      setOffline(true)
      setSince(s => s || Date.now())
    }
  }, [call])

  const active = !!(v && v.op && ACTIVE.includes(v.op.state))
  useEffect(() => {
    alive.current = true
    let timer
    const tick = async () => {
      await load()
      if (!alive.current) return
      const wait = offline || attempt.current > 0 ? reconnectDelay(attempt.current) : (active ? 1500 : 30000)
      timer = setTimeout(tick, wait)
    }
    tick()
    return () => { alive.current = false; clearTimeout(timer) }
  }, [load, active, offline])

  const act = useCallback(async (path, body) => {
    setBusy(true); setError('')
    try {
      const r = await call(path, 'POST', body)
      if (!r.ok) setError(r.data.error || 'Falha na solicitação.')
      await load()
      return r
    } catch {
      setError('Sem resposta do Órbita.')
      return { ok: false, status: 0, data: {} }
    } finally {
      if (alive.current) setBusy(false)
    }
  }, [call, load])

  const check = useCallback(() => act('/api/update/remote/check'), [act])
  const cancel = useCallback(() => act('/api/update/remote/cancel'), [act])
  const ack = useCallback(() => act('/api/update/remote/ack'), [act])

  /** Senha → ticket de uso único → pedido. Chave de idempotência e nonce novos por tentativa confirmada. */
  const install = useCallback(async ({ mode, password }) => {
    setBusy(true); setError('')
    try {
      const a = await call('/api/update/remote/authorize', 'POST', { password })
      if (!a.ok) { setError(a.data.error || 'Senha incorreta.'); return a }
      const r = await call('/api/update/remote/install', 'POST', {
        mode, ticket: a.data.ticket, nonce: randomId(), idempotency_key: randomId(),
        confirm_host: a.data.host, confirm_version: a.data.version,
      })
      if (!r.ok) setError(r.data.error || 'Não foi possível iniciar a atualização.')
      await load()
      return r
    } catch {
      setError('Sem resposta do Órbita.')
      return { ok: false, status: 0, data: {} }
    } finally {
      if (alive.current) setBusy(false)
    }
  }, [call, load])

  const [devices, setDevices] = useState(null)
  const loadDevices = useCallback(async () => {
    try {
      const r = await call('/api/update/remote/devices')
      if (alive.current && r.ok) setDevices(r.data.devices || [])
    } catch { /* offline: mantém a lista anterior */ }
  }, [call])
  const deviceAction = useCallback(async (path, body) => {
    const r = await act(path, body)
    await loadDevices()
    return r
  }, [act, loadDevices])
  const authorizeDevice = useCallback(ref => deviceAction('/api/update/remote/devices/authorize', { ref }), [deviceAction])
  const revokeDevice = useCallback(ref => deviceAction('/api/update/remote/devices/revoke', { ref }), [deviceAction])
  const revokeAllDevices = useCallback(() => deviceAction('/api/update/remote/devices/revoke-all', {}), [deviceAction])

  const setPermission = useCallback(async (enabled) => {
    const r = await act('/api/update/remote/permission', { enabled })
    return r
  }, [act])

  return { v, offline, since, busy, error, load, check, cancel, ack, install, setPermission, devices, loadDevices, authorizeDevice, revokeDevice, revokeAllDevices, builtVersion: BUILT }
}
