import React, { useEffect } from 'react'
import { useApp } from '../context/AppContext'
import { IconText } from './Icon'

// Aviso transitório central (ex.: "Copiado ✓"). Some sozinho após delay customizável.
// kind: 'ok' (padrão, verde) | 'err' (vermelho) | 'info' (azul)
// action: { label: string, fn: () => void } — botão opcional de ação (ex: "Desfazer")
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

  const dismiss = () => dispatch({ type: 'SET_FLASH', flash: null })
  const cls = flash.kind === 'err' ? ' err' : flash.kind === 'info' ? ' info' : ''

  return (
    <div className={'flash on' + cls} onClick={flash.action ? undefined : dismiss}
      style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: flash.action ? 'default' : 'pointer' }}>
      <span style={{ flex: 1 }}><IconText text={flash.text} /></span>
      {flash.action && (
        <button
          onClick={e => { e.stopPropagation(); flash.action.fn(); dismiss() }}
          style={{
            background: 'rgba(var(--ov), 0.15)', border: 'none', borderRadius: 4,
            color: 'inherit', fontSize: 11, fontWeight: 600, padding: '2px 8px',
            cursor: 'pointer', flexShrink: 0, letterSpacing: '0.03em',
          }}
        >
          {flash.action.label}
        </button>
      )}
      {flash.action && (
        <button
          onClick={e => { e.stopPropagation(); dismiss() }}
          style={{ background: 'none', border: 'none', color: 'rgba(var(--ov), 0.5)', fontSize: 14, cursor: 'pointer', padding: '0 2px', flexShrink: 0, lineHeight: 1 }}
          title="Fechar"
        >×</button>
      )}
    </div>
  )
}
