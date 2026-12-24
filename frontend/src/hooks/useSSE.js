import { useEffect, useRef, useState } from 'react'
import { T, apiFetch } from '../api'
import { setMsgState, reconcile } from '../utils/msgStates'
import { useApp } from '../context/AppContext'
import { createSseSlots } from '../utils/sseSlots'
import { noteEvent, noteStream } from '../utils/connState'
import { newRequestId } from '../utils/tabOrder'

// connectionStatus: 'connected' | 'reconnecting' | 'disconnected' | 'paused' (P10.1.26.1: cedeu a vaga; ver utils/sseSlots.js)
export default function useSSE() {
  const { dispatch } = useApp()
  const retryDelay = useRef(2000)
  const retryTimer = useRef(null)
  const esRef = useRef(null)
  const [connectionStatus, setConnectionStatus] = useState('disconnected')

  useEffect(() => {
    let cancelled = false
    // Rastreia se já conectou ao menos uma vez para diferenciar
    // 'reconnecting' (reconexão após queda) de 'disconnected' (nunca conectou).
    let everConnected = false
    // P1.3: conexão "meio aberta" (Tailscale/rede móvel que some sem fechar o socket) nunca dispara onerror: a tela parecia
    // conectada e parava de atualizar. O servidor manda um evento "ping" a cada 25 s; sem NADA por 70 s, reconecta.
    let lastMsgAt = Date.now()
    const SILENCE_MS = 70000
    let allowed = false        // P10.1.26.1: só conecta com vaga (o navegador limita as conexões somando todas as janelas)
    let resuming = false

    function connect() {
      if (cancelled || !allowed) return
      // Guard: fecha qualquer conexão anterior que ainda possa estar ativa
      // (evita duas conexões SSE simultâneas quando Tailscale reconecta rapidamente)
      if (esRef.current && esRef.current.readyState !== EventSource.CLOSED) {
        esRef.current.close()
      }
      const es = new EventSource('/api/events?t=' + encodeURIComponent(T))
      esRef.current = es
      lastMsgAt = Date.now()

      es.onopen = () => {
        retryDelay.current = 2000   // reset backoff ao conectar
        const wasReconnecting = everConnected && !resuming
        resuming = false
        everConnected = true
        noteStream(true)
        setConnectionStatus('connected')
        dispatch({ type: 'SET_DISCONNECTED', value: false })
        // Órbita P1.1: ao (re)conectar, o estado REAL das execuções vem do backend (nada é reenviado).
        window.dispatchEvent(new CustomEvent('orbita-obrain', { detail: { type: 'obrain', event: 'reconnected' } }))
        reconcile(async (key) => {
          const r = await apiFetch('/api/runs?key=' + encodeURIComponent(key), { timeout: 10000 })
          return r.ok ? r.json() : null
        })
        if (wasReconnecting) {
          // Flash de reconexão bem-sucedida (auto-dismiss em 3s)
          dispatch({ type: 'SET_FLASH', flash: { text: 'Reconectado', kind: 'ok', duration: 3000 } })
        }
      }

      es.onmessage = (e) => {
        lastMsgAt = Date.now()
        noteEvent()
        const m = JSON.parse(e.data)

        if (m.type === 'hello') {
          dispatch({ type: 'HANDLE_HELLO', m })
          if (Array.isArray(m.closed_tabs)) dispatch({ type: 'SET_CLOSED_TABS', items: m.closed_tabs })
          return
        }

        if (m.type === 'obrain') {   // P10.1.1: Órbita Brain — todas as janelas recebem a mesma execução/histórico
          window.dispatchEvent(new CustomEvent('orbita-obrain', { detail: m }))
          return
        }

        if (m.type === 'msg_state') {
          setMsgState(m.msg_id, m.key, m.state, m.error, m.wait)
          return
        }

        if (m.type === 'port_conflict') {
          dispatch({ type: 'ADD_PORT_CONFLICT', conflict: { key: m.key, ports: m.ports, conflicts: m.conflicts } })
          return
        }

        if (m.type === 'closed_tabs') {
          dispatch({ type: 'SET_CLOSED_TABS', items: m.items })
          return
        }

        if (m.type === 'open_failed') {
          dispatch({ type: 'SET_OPEN_FAILED', value: m })
          return
        }

        if (m.type === 'groups') {
          dispatch({ type: 'SYNC_GROUPS', groups: m.groups })
          return
        }

        dispatch({ type: 'HANDLE_EVENT', m })
      }

      es.onerror = () => {
        es.close()
        noteStream(false)
        if (cancelled || !allowed) return
        const newStatus = everConnected ? 'reconnecting' : 'disconnected'
        setConnectionStatus(newStatus)
        dispatch({ type: 'SET_DISCONNECTED', value: true })
        if (newStatus === 'reconnecting') {
          // Flash de perda de conexão
          dispatch({ type: 'SET_FLASH', flash: { text: 'Conexão perdida — reconectando…', kind: 'err', duration: 0 } })
        }
        // Retry com backoff exponencial até 30s
        retryTimer.current = setTimeout(() => {
          retryDelay.current = Math.min(retryDelay.current * 2, 30000)
          connect()
        }, retryDelay.current)
      }
    }

    // Volta do segundo plano / suspensão / troca de aplicativo: confere o estado real no backend.
    function onVisible() {
      if (document.visibilityState !== 'visible') return
      reconcile(async (key) => {
        const r = await apiFetch('/api/runs?key=' + encodeURIComponent(key), { timeout: 10000 })
        return r.ok ? r.json() : null
      })
    }
    document.addEventListener('visibilitychange', onVisible)
    window.addEventListener('online', onVisible)

    const watchdog = setInterval(() => {
      if (cancelled || document.visibilityState === 'hidden') return   // aba em segundo plano: o navegador pausa timers/eventos
      const es = esRef.current
      if (es && es.readyState !== EventSource.CLOSED && Date.now() - lastMsgAt > SILENCE_MS) {
        es.close()
        clearTimeout(retryTimer.current)
        retryDelay.current = 2000
        lastMsgAt = Date.now()
        setConnectionStatus(everConnected ? 'reconnecting' : 'disconnected')
        connect()
      }
    }, 10000)

    // P10.1.26.1: pausar não é queda de conexão — sem alarme numa janela oculta; ao voltar, o `hello` refaz o estado.
    function onSlot(live) {
      allowed = live
      clearTimeout(retryTimer.current)
      if (live) {
        retryDelay.current = 2000
        connect()
        return
      }
      esRef.current?.close()
      noteStream(false)
      resuming = everConnected
      setConnectionStatus('paused')
      if (document.visibilityState === 'visible') {
        dispatch({ type: 'SET_FLASH', flash: { text: 'Há muitas janelas do Órbita abertas neste navegador: as atualizações desta foram pausadas. Clique nela para retomar.', kind: 'warn', duration: 8000 } })
      }
    }
    const channel = typeof BroadcastChannel === 'function' ? new BroadcastChannel('orbita-sse') : null
    const slots = createSseSlots({ id: newRequestId(), channel, visible: document.visibilityState === 'visible', onChange: onSlot })
    const onSlotVisibility = () => slots.setVisible(document.visibilityState === 'visible')
    const onTouch = () => slots.touch()
    const onLeave = () => slots.leave()
    document.addEventListener('visibilitychange', onSlotVisibility)
    document.addEventListener('freeze', onLeave)
    document.addEventListener('resume', onSlotVisibility)
    window.addEventListener('pagehide', onLeave)
    window.addEventListener('pageshow', onSlotVisibility)
    window.addEventListener('focus', onTouch)
    window.addEventListener('pointerdown', onTouch)
    slots.start()

    return () => {
      document.removeEventListener('visibilitychange', onSlotVisibility)
      document.removeEventListener('freeze', onLeave)
      document.removeEventListener('resume', onSlotVisibility)
      window.removeEventListener('pagehide', onLeave)
      window.removeEventListener('pageshow', onSlotVisibility)
      window.removeEventListener('focus', onTouch)
      window.removeEventListener('pointerdown', onTouch)
      slots.stop()
      channel?.close()
      document.removeEventListener('visibilitychange', onVisible)
      window.removeEventListener('online', onVisible)
      cancelled = true
      clearInterval(watchdog)
      clearTimeout(retryTimer.current)
      esRef.current?.close()
    }
  }, [dispatch])

  return { connectionStatus }
}
