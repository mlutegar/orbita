import React from 'react'
import useNav from '../../hooks/useNav'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'

/**
 * Barra de navegação inferior GLOBAL — visível no mobile (escondida no desktop
 * via CSS, onde a Sidebar assume). Lógica compartilhada em hooks/useNav.
 */
export default function BottomNav() {
  const { screen, activeKey, pending, badge, goChat, goOverview, newTab, openMenu } = useNav()
  const { state, dispatch } = useApp()
  const badgeClass = pending ? 'bn-badge bn-badge--warn' : 'bn-badge bn-badge--done'
  const activePipelineCount = Object.values(state.tabs || {}).filter(t => t?.pipeline?.active).length

  return (
    <nav className="bottom-nav">
      <button
        className={`bn-btn ${screen === 'chat' ? 'bn-active' : ''}`}
        onClick={goChat}
        disabled={!activeKey}
        title="Conversa ativa"
      >
        <span className="bn-icon"><Icon name="chat" /></span>
        <span className="bn-label">Chat</span>
      </button>

      <button
        className={`bn-btn ${screen === 'overview' ? 'bn-active' : ''}`}
        onClick={goOverview}
        title="Todas as abas"
      >
        {badge > 0 && <span className={badgeClass}>{badge}</span>}
        <span className="bn-icon">⊞</span>
        <span className="bn-label">Abas</span>
      </button>

      <button
        className={`bn-btn ${screen === 'pipeline_manager' ? 'bn-active' : ''}`}
        onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'pipeline_manager' })}
        title="Linha de Produção"
        style={{ position: 'relative' }}
      >
        {activePipelineCount > 0 && (
          <span className="bn-badge bn-badge--warn" style={{ fontSize: '10px', minWidth: '16px', height: '16px', lineHeight: '16px' }}>
            {activePipelineCount}
          </span>
        )}
        <span className="bn-icon"><Icon name="factory" /></span>
        <span className="bn-label">Produção</span>
      </button>

      <button className="bn-btn" onClick={newTab} title="Nova aba">
        <span className="bn-icon">＋</span>
        <span className="bn-label">Nova</span>
      </button>

      <button className="bn-btn" onClick={openMenu} title="Menu">
        <span className="bn-icon"><Icon name="menu" /></span>
        <span className="bn-label">Menu</span>
      </button>
    </nav>
  )
}
