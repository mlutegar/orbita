// P10.1.25 — alternador compacto Início | Abas | Brain | Arquivos (P10.1.42, só administrador). Só navega (SET_SCREEN): nenhuma tela é desmontada, então
// composer, rascunhos, rolagem, aba/projeto selecionado e execuções continuam exatamente como estavam.
import React from 'react'
import { House, LayoutGrid, FolderOpen } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { useAuthContext } from '../context/AuthContext'
import Icon from './Icon'
import { useBrainCfg } from './obrain/obrainStore'
import { abasTarget, uiModeOf } from '../utils/startScreen'
import { haptic } from '../utils/haptics'

export default function ModeSwitch({ className = '', onNavigate }) {
  const { state, dispatch } = useApp()
  const { denied } = useBrainCfg()
  const { user, dbEnabled } = useAuthContext()
  const mode = uiModeOf(state)
  const go = (screen) => { haptic(); dispatch({ type: 'SET_SCREEN', screen }); onNavigate?.() }
  const items = [
    { id: 'home', label: 'Início', icon: <House size={15} />, to: () => 'home' },
    { id: 'abas', label: 'Abas', icon: <LayoutGrid size={15} />, to: () => abasTarget({ lastAbasScreen: state.lastAbasScreen, activeKey: state.activeKey, tabs: state.tabs }) },
    ...(denied ? [] : [{ id: 'brain', label: 'Brain', icon: <Icon name="brain" size={15} />, to: () => 'obrain' }]),
    ...(dbEnabled && !user?.is_admin ? [] : [{ id: 'arquivos', label: 'Arquivos', icon: <FolderOpen size={15} />, to: () => 'arquivos' }]),
  ]
  return (
    <div className={`mode-switch ${className}`.trim()} role="tablist" aria-label="Modo do Órbita" data-testid="mode-switch">
      {items.map(it => (
        <button key={it.id} type="button" role="tab" aria-selected={mode === it.id} aria-label={it.label} title={it.label}
          className={mode === it.id ? 'on' : ''} data-testid={`mode-${it.id}`}
          onClick={() => { if (mode !== it.id || state.screen === 'settings') go(it.to()) }}>
          {it.icon}<span className="mode-switch-lbl">{it.label}</span>
        </button>
      ))}
    </div>
  )
}
