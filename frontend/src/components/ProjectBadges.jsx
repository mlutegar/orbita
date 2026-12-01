import React from 'react'

const LABEL = {
  git: 'git', node: 'node', python: 'python', rust: 'rust', go: 'go', java: 'java', dotnet: '.net',
}

/** Selos de tipo de projeto (git, node, python…). Vazio = pasta comum. */
export function BadgeList({ badges }) {
  if (!badges || badges.length === 0) return null
  return (
    <span style={{ display: 'inline-flex', gap: 4, flexShrink: 0 }}>
      {badges.map(b => (
        <span key={b} style={{
          font: '600 10px/1 ui-monospace, Menlo, Consolas, monospace', letterSpacing: '.04em',
          padding: '3px 6px', borderRadius: 6, textTransform: 'lowercase',
          background: b === 'git' ? 'rgba(52,211,153,.14)' : 'rgba(124,92,255,.16)',
          color: b === 'git' ? '#6ee7b7' : '#b7a8ff',
        }}>{LABEL[b] || b}</span>
      ))}
    </span>
  )
}
