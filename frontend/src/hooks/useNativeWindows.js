import { useEffect, useState, useCallback } from 'react'
import { useApp } from '../context/AppContext'
import { nativeWindowsAvailable, openWindow, reportWindow } from '../utils/nativeWindows'

const MSG = {
  limit: 'Limite de janelas abertas atingido. Feche alguma para abrir outra.',
  bad_key: 'Essa conversa não existe mais.',
  unavailable: 'Janelas extras só existem no aplicativo do Órbita neste computador.',
  failed: 'Não foi possível abrir a janela.',
}

/** Janelas nativas: `available` só é true no app desktop local (nunca no celular/Tailscale). */
export default function useNativeWindows() {
  const { state, dispatch } = useApp()
  const [available, setAvailable] = useState(false)
  useEffect(() => {
    let alive = true
    nativeWindowsAvailable().then(v => { if (alive) setAvailable(!!v) })
    return () => { alive = false }
  }, [])

  const flash = (text, kind = 'ok') => dispatch({ type: 'SET_FLASH', flash: { text, kind } })

  // key=null → janela nova vazia. mode: 'view' (abrir uma visualização a mais; esta janela
  // continua na conversa) | 'move' (esta janela passa para outra conversa). Em ambos os casos a
  // sessão do Claude é UMA SÓ e nada é reenviado: a janela nova só se conecta ao mesmo backend.
  const open = useCallback(async (key = null, mode = 'view') => {
    const r = await openWindow(key)
    if (!r.ok) { flash(MSG[r.code] || MSG.failed, 'err'); return false }
    if (key && mode === 'move' && state.activeKey === key) {
      const other = (state.tabOrder || []).find(k => k !== key && state.tabs[k])
      if (other) dispatch({ type: 'SWITCH_TAB', key: other })
      else dispatch({ type: 'SET_SCREEN', screen: 'picker' })
    }
    if (r.duplicate) flash('Essa janela já está abrindo…')
    return true
  }, [state.activeKey, state.tabOrder, state.tabs, dispatch])  // eslint-disable-line react-hooks/exhaustive-deps

  return { available, open, openNew: () => open(null), openTab: k => open(k, 'view'), moveTab: k => open(k, 'move') }
}

/** Informa ao app desktop qual conversa esta janela está mostrando (para a lista "Janelas" e a restauração). */
export function useReportWindow(available) {
  const { state } = useApp()
  const key = state.activeKey && state.tabs[state.activeKey] ? state.activeKey : null
  useEffect(() => {
    if (!available) return
    const t = setTimeout(() => { reportWindow(key) }, 400)
    return () => clearTimeout(t)
  }, [available, key])
}
