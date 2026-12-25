import { useEffect, useRef } from 'react'
import { useApp } from '../context/AppContext'

/**
 * Faz o botão/gesto "voltar" do navegador (e do celular) voltar para a tela anterior do app
 * em vez de sair dele. Cada tela cheia aberta por cima do chat empilha uma entrada no
 * histórico; o popstate desempilha e mostra a tela anterior. Voltar ao chat/início
 * descarta as entradas empilhadas.
 */
const BASE = new Set(['chat', 'picker', 'home'])

export default function useBrowserBack() {
  const { state, dispatch } = useApp()
  const screen = state.screen
  const stack = useRef([])          // telas anteriores (a de cima é a que o "voltar" mostra)
  const prev = useRef(screen)
  const fromPop = useRef(null)      // tela aplicada por um popstate (não empilhar de novo)
  const unwinding = useRef(0)       // popstates gerados por history.go(-n) feito por nós

  useEffect(() => {
    function onPop() {
      if (unwinding.current > 0) { unwinding.current -= 1; return }
      if (stack.current.length === 0) return
      const target = stack.current.pop()
      fromPop.current = target
      dispatch({ type: 'SET_SCREEN', screen: target })
    }
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [dispatch])

  useEffect(() => {
    const before = prev.current
    prev.current = screen
    if (before === screen) return
    if (fromPop.current === screen) { fromPop.current = null; return }
    fromPop.current = null
    if (BASE.has(screen)) {
      const n = stack.current.length
      stack.current = []
      if (n > 0) { unwinding.current += 1; try { window.history.go(-n) } catch { unwinding.current = 0 } }
      return
    }
    stack.current.push(before)
    try { window.history.pushState({ orbita: screen }, '') } catch { /* sem history */ }
  }, [screen])
}
