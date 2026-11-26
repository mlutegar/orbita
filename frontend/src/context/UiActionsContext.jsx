import React, { createContext, useContext, useRef, useCallback } from 'react'

/**
 * Registro central de ações de UI que vivem dentro de um componente específico
 * (ex.: abrir o painel de uso, editar a URL do front, abrir o preview de arquivo)
 * mas precisam ser disparadas de outros lugares (menu, listas, etc.).
 *
 * Substitui os antigos handlers globais `window.__xxx` — que eram implícitos,
 * não tipados e dependiam de ordem de montagem. Aqui o registro é explícito e
 * testável, e usa um ref (sem re-render ao registrar/desregistrar).
 */
const UiActionsContext = createContext(null)

export function UiActionsProvider({ children }) {
  const registry = useRef({})

  const register = useCallback((name, fn) => {
    registry.current[name] = fn
    return () => { if (registry.current[name] === fn) delete registry.current[name] }
  }, [])

  const invoke = useCallback((name, ...args) => {
    const fn = registry.current[name]
    if (!fn) {
      // Ajuda a depurar ordem de montagem / nomes trocados — antes falhava em silêncio.
      console.warn(`[UiActions] invoke("${name}") ignorado: nenhum handler registrado.`)
      return undefined
    }
    return fn(...args)
  }, [])

  const value = useRef({ register, invoke }).current
  return <UiActionsContext.Provider value={value}>{children}</UiActionsContext.Provider>
}

export function useUiActions() {
  const v = useContext(UiActionsContext)
  if (!v) throw new Error('useUiActions precisa estar dentro de <UiActionsProvider>')
  return v
}
