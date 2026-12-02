import React from 'react'
import Icon from './Icon'
import MiddleEllipsis from './MiddleEllipsis'
import { formatCost } from '../api'

/** Cabeçalho de uma seção "por projeto": recolher/expandir, nome de exibição, contagem e indicadores. */
export default function ProjectGroupHeader({ group, collapsed, onToggle, className = '' }) {
  const n = group.keys.length
  return (
    <button
      type="button" className={`pg-head ${className}`} onClick={onToggle} aria-expanded={!collapsed}
      data-testid="pg-head" title={group.path || group.name}
    >
      <Icon name={collapsed ? 'chevron-right' : 'chevron-down'} size="sm" />
      <Icon name={collapsed ? 'folder' : 'folder-open'} size="sm" className="pg-folder" />
      <span className="pg-name"><MiddleEllipsis text={group.name} /></span>
      <span className="pg-ind">
        {group.working > 0 && (
          <span className="pg-badge pg-working" data-testid="pg-working" title={`${group.working} trabalhando`}>
            <Icon name="working" size={12} />{group.working}
          </span>
        )}
        {group.bg > 0 && (
          <span className="pg-badge pg-bg" data-testid="pg-bg" title={`${group.bg} em segundo plano`}>
            <Icon name="settings" size={12} />{group.bg}
          </span>
        )}
        {group.cost > 0 && <span className="pg-badge pg-cost" data-testid="pg-cost" title="Custo somado das abas">{formatCost(group.cost)}</span>}
        <span className="pg-count" data-testid="pg-count">{n}</span>
      </span>
    </button>
  )
}
