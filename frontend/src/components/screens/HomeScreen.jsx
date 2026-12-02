import React from 'react'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'

export default function HomeScreen({ active }) {
  const { dispatch } = useApp()

  function goNormal() {
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  function goPipeline() {
    dispatch({ type: 'SET_PIPELINE_PENDING', value: true })
    dispatch({ type: 'SET_SCREEN', screen: 'picker' })
  }

  return (
    <div className={'scr' + (active ? ' on' : '')} id="home">
      <div style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center',
        justifyContent: 'center', height: '100%', gap: '24px', padding: '32px',
      }}>
        {/* Logo / título */}
        <div style={{ textAlign: 'center', marginBottom: '16px' }}>
          <div style={{ fontSize: '52px', marginBottom: '8px' }}><Icon name="bot" /></div>
          <div style={{ fontSize: '22px', fontWeight: 700, color: 'var(--fg)' }}>Claude Chat</div>
          <div style={{ fontSize: '13px', color: 'var(--muted)', marginTop: '4px' }}>
            Escolha como deseja trabalhar
          </div>
        </div>

        {/* Modo Normal */}
        <button
          onClick={goNormal}
          style={{
            width: '100%', maxWidth: '340px',
            padding: '20px 24px',
            borderRadius: '16px',
            background: 'var(--blue-dim)',
            border: '1px solid #3b82f6',
            color: 'var(--t-blue)',
            cursor: 'pointer',
            display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '4px',
            textAlign: 'left',
          }}
        >
          <span style={{ fontSize: '22px' }}><Icon name="chat" /></span>
          <span style={{ fontSize: '17px', fontWeight: 700, color: 'var(--t-blue2)' }}>Modo Normal</span>
          <span style={{ fontSize: '12px', color: 'var(--t-blue)', opacity: 0.8, lineHeight: 1.4 }}>
            Chat livre com o Claude. Você controla tudo manualmente.
          </span>
        </button>

        {/* Linha de Produção */}
        <button
          onClick={goPipeline}
          style={{
            width: '100%', maxWidth: '340px',
            padding: '20px 24px',
            borderRadius: '16px',
            background: 'var(--purple-dim)',
            border: '1px solid #7c3aed',
            color: 'var(--t-purple)',
            cursor: 'pointer',
            display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '4px',
            textAlign: 'left',
          }}
        >
          <span style={{ fontSize: '22px' }}><Icon name="factory" /></span>
          <span style={{ fontSize: '17px', fontWeight: 700, color: 'var(--t-purple2)' }}>Linha de Produção</span>
          <span style={{ fontSize: '12px', color: 'var(--t-purple)', opacity: 0.8, lineHeight: 1.4 }}>
            Fluxo guiado: Plano → Implementar → Testar → Melhorias → Commit/Push
          </span>
        </button>

        <div style={{ fontSize: '11px', color: 'var(--muted)', textAlign: 'center', marginTop: '8px' }}>
          Você pode sair de qualquer modo a qualquer momento
        </div>
      </div>
    </div>
  )
}
