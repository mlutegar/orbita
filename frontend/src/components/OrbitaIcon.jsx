import React, { useId } from 'react'

/**
 * Ícone do Órbita (planeta com anel). Vetorial, desenhado para ler bem em 16px.
 * Mesma geometria de build/icon/orbita-*.svg (fonte dos ícones do app).
 *
 * Cores: planeta = `currentColor` (roxo de destaque no tema) e anel mais claro,
 * derivado da mesma cor — funciona no tema claro e no escuro sem trocar de arquivo.
 */
const FRONT = 'M3 32A29 15 0 0 0 61 32'
const BACK = 'M3 32A29 15 0 0 1 61 32'

export default function OrbitaIcon({ size = 20, style, className, title }) {
  const id = useId().replace(/:/g, '')
  const maskId = `orbita-cut-${id}`
  return (
    <svg
      width={size} height={size} viewBox="0 0 64 64" fill="none"
      className={className} style={{ flexShrink: 0, ...style }}
      role={title ? 'img' : undefined} aria-label={title} aria-hidden={title ? undefined : true}
      data-testid="orbita-icon"
    >
      <defs>
        <mask id={maskId} maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64">
          <rect width="64" height="64" fill="#fff" />
          <path d={FRONT} transform="rotate(-20 32 32)" stroke="#000" strokeWidth="8.5" strokeLinecap="round" />
        </mask>
      </defs>
      <g style={{ color: 'inherit' }}>
        <path d={BACK} transform="rotate(-20 32 32)" stroke="currentColor" strokeOpacity="0.55" strokeWidth="4.5" strokeLinecap="round" />
        <circle cx="32" cy="32" r="17" fill="currentColor" mask={`url(#${maskId})`} />
        <path d={FRONT} transform="rotate(-20 32 32)" stroke="currentColor" strokeOpacity="0.55" strokeWidth="4.5" strokeLinecap="round" />
      </g>
    </svg>
  )
}
