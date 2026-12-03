import React, { useEffect } from 'react'

/** Tema da tela de entrada (ela fica fora do AppProvider): tema salvo ou preferência do sistema. */
function applyTheme() {
  let light = false
  try {
    const saved = localStorage.getItem('theme')
    light = saved ? saved === 'light' : !!window.matchMedia?.('(prefers-color-scheme: light)').matches
  } catch { /* sem storage: escuro */ }
  document.body.classList.toggle('light', light)
}

/** Planeta com anel, estático e desfocado (SVG leve, sem animação) — a identidade do Órbita ao fundo. */
function Backdrop() {
  return (
    <div className="au-bg" aria-hidden="true">
      <svg className="au-planet" viewBox="0 0 400 400" width="560" height="560" focusable="false">
        <defs>
          <radialGradient id="au-pg" cx="35%" cy="30%" r="75%">
            <stop offset="0" stopColor="var(--au-p1)" />
            <stop offset="1" stopColor="var(--au-p2)" />
          </radialGradient>
        </defs>
        <g transform="rotate(-20 200 200)">
          <ellipse cx="200" cy="200" rx="190" ry="52" fill="none" stroke="var(--au-ring)" strokeWidth="14" />
          <circle cx="200" cy="200" r="104" fill="url(#au-pg)" />
          <path d="M10 200A190 52 0 0 0 390 200" fill="none" stroke="var(--au-ring)" strokeWidth="14" />
        </g>
      </svg>
    </div>
  )
}

/**
 * Casca das telas de entrada: fundo com a identidade do Órbita, card central (~400px; 16px de margem no celular,
 * respeitando a safe-area) e rodapé discreto com a versão e o servidor em que se está entrando.
 */
export default function AuthShell({ info, children, testId }) {
  useEffect(applyTheme, [])
  const host = (info && info.host) || (typeof location !== 'undefined' ? location.hostname : '')
  const version = info && info.version
  return (
    <div className="au-root" data-testid="auth-screen">
      <Backdrop />
      <main className="au-main">
        <div className="au-card" data-testid={testId || 'auth-card'}>{children}</div>
        <footer className="au-foot" data-testid="auth-footer">
          {version && <span>Órbita v{version}</span>}
          {version && host && <span aria-hidden="true"> · </span>}
          {host && <span>Conectado a: <b>{host}</b></span>}
        </footer>
      </main>
    </div>
  )
}

/** Cabeçalho do card: ícone, título e subtítulo. */
export function AuthHead({ icon, title = 'Órbita', subtitle }) {
  return (
    <div className="au-head">
      <div className="au-logo">{icon}</div>
      <h1 className="au-title">{title}</h1>
      {subtitle && <p className="au-sub">{subtitle}</p>}
    </div>
  )
}
