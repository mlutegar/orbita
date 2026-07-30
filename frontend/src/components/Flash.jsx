import React, { useEffect } from 'react'
import { useApp } from '../context/AppContext'

// Aviso transitório central (ex.: "Copiado ✓"). Some sozinho após delay customizável.
// kind: 'ok' (padrão, verde) | 'err' (vermelho) | 'info' (azul)
export default function Flash() {
  const { state, dispatch } = useApp()
  const flash = state.flash

  useEffect(() => {
    if (!flash) return
    const delay = flash.duration || 1600
    const id = setTimeout(() => dispatch({ type: 'SET_FLASH', flash: null }), delay)
    return () => clearTimeout(id)
  }, [flash, dispatch])

  if (!flash) return null

  const cls = flash.kind === 'err' ? ' err' : flash.kind === 'info' ? ' info' : ''
  return (
    <div className={'flash on' + cls} onClick={() => dispatch({ type: 'SET_FLASH', flash: null })}>
      {flash.text}
    </div>
  )
}
