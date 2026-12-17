import { useEffect } from 'react'
import { useApp } from '../context/AppContext'
import { api } from '../api'
import useClosedTabs from './useClosedTabs'

/**
 * Atalhos de teclado (desktop):
 *   Ctrl/Cmd+B          → colapsar/expandir a sidebar
 *   Ctrl/Cmd+T          → nova aba
 *   Ctrl/Cmd+Shift+T    → reabrir a última aba fechada (mesma sessão do Claude)
 *   Ctrl/Cmd+1..9       → trocar para a N-ésima aba
 *   Ctrl+Tab            → próxima aba   |  Ctrl+Shift+Tab → aba anterior
 *   Alt+P               → ligar/desligar Plan mode
 *   Esc                 → interromper (quando a aba está ocupada)
 *
 * As definições/labels dos atalhos ficam em ./shortcuts.js.
 */
export default function useKeyboardShortcuts() {
  const { state, dispatch } = useApp()
  const { reopen } = useClosedTabs()

  useEffect(() => {
    function onKey(e) {
      const k = e.key.toLowerCase()
      const activeKey = state.activeKey

      // ── Esc: prioridade em cascata ────────────────────────────────────
      // 1º fecha o menu/painel aberto; só chega ao interrupt se nada estiver aberto.
      if (e.key === 'Escape') {
        if (state.menuOpen) return // GlobalMenu trata por conta própria
        if (state.promptHistoryOpen) {
          e.preventDefault()
          dispatch({ type: 'SET_PROMPT_HISTORY', open: false })
          return
        }
        // TerminalScreen trata infoOpen em capture — se chegou aqui, pode interromper
        if (activeKey && state.tabs[activeKey]?.busy) {
          e.preventDefault()
          api('/api/interrupt', { key: activeKey }).catch(() => {})
        }
        return
      }

      // ── Alt+P → toggle Plan mode ───────────────────────────────────────
      if (e.altKey && !e.ctrlKey && !e.metaKey && k === 'p') {
        if (!activeKey) return
        e.preventDefault()
        const on = !(state.tabs[activeKey]?.planOn)
        dispatch({ type: 'SET_PLAN', key: activeKey, on })
        api('/api/plan', { key: activeKey, on }).catch(() => {})
        return
      }

      // ── Ctrl/Cmd+Tab → próxima/anterior aba ────────────────────────────
      if ((e.ctrlKey || e.metaKey) && e.key === 'Tab') {
        const order = state.tabOrder
        const n = order.length
        if (n < 2) return
        e.preventDefault()
        const i = Math.max(0, order.indexOf(activeKey))
        const next = e.shiftKey ? (i - 1 + n) % n : (i + 1) % n
        dispatch({ type: 'SWITCH_TAB', key: order[next] })
        return
      }

      const mod = e.ctrlKey || e.metaKey
      if (!mod) return

      if (k === 'b') {
        e.preventDefault()
        dispatch({ type: 'SET_SIDEBAR' })
        return
      }
      if (k === 'k') {
        e.preventDefault()
        dispatch({ type: 'SET_MENU', open: !state.menuOpen })
        return
      }
      // ── Ctrl+Shift+F → modo sem distrações ────────────────────────────
      if (e.shiftKey && k === 'f') {
        e.preventDefault()
        dispatch({ type: 'TOGGLE_FOCUS_MODE' })
        return
      }
      if (k === 'h') {
        e.preventDefault()
        dispatch({ type: 'SET_PROMPT_HISTORY', open: !state.promptHistoryOpen })
        return
      }
      if (e.key === ',') {
        e.preventDefault()
        dispatch({ type: 'SET_SCREEN', screen: 'settings' })
        return
      }
      // ── Ctrl/Cmd+Shift+T → reabrir a última aba fechada ───────────────
      if (e.shiftKey && k === 't') {
        e.preventDefault()
        reopen()
        return
      }
      // P1.4: Ctrl/Cmd+N → nova janela nativa (só no app desktop; no navegador o atalho é do navegador)
      if (k === 'n' && !e.shiftKey && !e.altKey && window.__orbitaNativeWindows) {
        e.preventDefault()
        window.dispatchEvent(new CustomEvent('orbita-new-window'))
        return
      }
      if (k === 't') {
        e.preventDefault()
        dispatch({ type: 'SET_OPENING_NEW', value: true })
        dispatch({ type: 'SET_SCREEN', screen: 'picker' })
        return
      }
      if (k >= '1' && k <= '9') {
        const idx = Number(k) - 1
        const key = state.tabOrder[idx]
        if (key) {
          e.preventDefault()
          dispatch({ type: 'SWITCH_TAB', key })
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [state.tabOrder, state.activeKey, state.tabs, state.menuOpen, state.promptHistoryOpen, state.closedTabs]) // eslint-disable-line react-hooks/exhaustive-deps
}
