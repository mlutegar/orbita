import React from 'react'
import Icon from '../Icon'

/** Cartão de Configurações: título, descrição curta e conteúdo. `danger` = bloco vermelho separado. */
export function Card({ title, desc, danger, children, id, testId, icon }) {
  return (
    <section className={'st-card' + (danger ? ' st-card--danger' : '')} id={id} data-testid={testId}>
      {title && <h3 className="st-card-title">{icon && <Icon name={icon} className="st-card-ic" />}{title}</h3>}
      {desc && <p className="st-desc">{desc}</p>}
      {children}
    </section>
  )
}

/** Linha com texto à esquerda e controle à direita (toggle, select, botão). */
export function Row({ label, desc, children, stack }) {
  return (
    <div className={'st-row' + (stack ? ' st-row--stack' : '')}>
      <div className="st-row-text">
        <div className="st-row-label">{label}</div>
        {desc && <div className="st-row-desc">{desc}</div>}
      </div>
      <div className="st-row-ctl">{children}</div>
    </div>
  )
}

/** Toggle padronizado (checkbox com role=switch). */
export function Toggle({ checked, onChange, label, desc, testId }) {
  return (
    <label className="st-row st-row--click" data-testid={testId ? testId + '-row' : undefined}>
      <div className="st-row-text">
        <div className="st-row-label">{label}</div>
        {desc && <div className="st-row-desc">{desc}</div>}
      </div>
      <input type="checkbox" role="switch" className="st-switch" data-testid={testId}
        checked={!!checked} onChange={e => onChange(e.target.checked)} />
    </label>
  )
}

export function Select({ value, onChange, options, testId, label }) {
  return (
    <select className="txt st-select" data-testid={testId} aria-label={label} value={value} onChange={e => onChange(e.target.value)}>
      {options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  )
}

export function Field({ label, children, hint }) {
  return (
    <label className="st-field">
      <span className="st-field-label">{label}</span>
      {children}
      {hint && <span className="st-row-desc">{hint}</span>}
    </label>
  )
}

export function Message({ msg }) {
  if (!msg) return null
  return <div className={'st-msg ' + (msg.ok ? 'ok' : 'err')} role="status">{msg.text}</div>
}
