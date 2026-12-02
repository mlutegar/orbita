import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'
import Icon from '../Icon'

export default function PipelineKickoffPanel() {
  const { state, dispatch } = useApp()
  const { activeKey } = state
  const [phase, setPhase] = useState('question') // 'question' | 'task'
  const [taskText, setTaskText] = useState('')

  // Modal desativado — indicação feita pelo placeholder do InputBar
  return null
  /* eslint-disable no-unreachable */
  function chooseResume() { // NOSONAR
    // Vai resumo → fecha painel e envia prompt de resumo
    dispatch({ type: 'PIPELINE_KICKOFF_DONE', key: activeKey })
    api('/api/send', {
      key: activeKey,
      text: 'Me dê um resumo do projeto: arquivos principais, funcionalidades já implementadas, stack tecnológica e estado atual do desenvolvimento.',
    })
  }

  function chooseTask() {
    // Sem resumo → vai para fase de descrição da tarefa
    setPhase('task')
  }

  function submitTask() {
    const text = taskText.trim()
    if (!text) return
    dispatch({ type: 'PIPELINE_SET_TASK', key: activeKey, task: text })
    dispatch({ type: 'PIPELINE_KICKOFF_DONE', key: activeKey })
    api('/api/send', { key: activeKey, text })
  }

  const overlayStyle = {
    position: 'absolute', inset: 0,
    background: 'rgba(0,0,0,0.65)',
    backdropFilter: 'blur(4px)',
    display: 'flex', alignItems: 'center', justifyContent: 'center',
    zIndex: 50, padding: '24px',
  }

  const cardStyle = {
    background: 'var(--purple-dim)',
    border: '1px solid #7c3aed',
    borderRadius: '20px',
    padding: '28px 24px',
    maxWidth: '340px', width: '100%',
    display: 'flex', flexDirection: 'column', gap: '16px',
    boxShadow: '0 8px 40px rgba(124,58,237,0.3)',
  }

  if (phase === 'question') {
    return (
      <div style={overlayStyle}>
        <div style={cardStyle}>
          <div style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '32px', marginBottom: '8px' }}><Icon name="factory" /></div>
            <div style={{ fontSize: '17px', fontWeight: 800, color: 'var(--t-purple2)' }}>
              Linha de Produção
            </div>
            <div style={{ fontSize: '13px', color: 'var(--t-violet)', marginTop: '6px', lineHeight: 1.5 }}>
              Antes de planejar, quer que o Claude faça um resumo do projeto?
            </div>
          </div>

          <button
            onClick={chooseResume}
            style={{
              width: '100%', padding: '14px 0', borderRadius: '12px',
              background: 'var(--purple-dim)', border: '2px solid #7c3aed',
              color: 'var(--t-purple2)', cursor: 'pointer',
              fontWeight: 700, fontSize: '15px',
              display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px',
            }}
          >
            <span><Icon name="copy" /></span> Sim, ver resumo primeiro
          </button>

          <button
            onClick={chooseTask}
            style={{
              width: '100%', padding: '14px 0', borderRadius: '12px',
              background: 'var(--card2)', border: '1px solid rgba(var(--ov), 0.15)',
              color: '#94a3b8', cursor: 'pointer',
              fontWeight: 600, fontSize: '14px',
            }}
          >
            <Icon name="edit" /> Não, já sei o que quero fazer
          </button>
        </div>
      </div>
    )
  }

  // Fase de descrição da tarefa
  return (
    <div style={overlayStyle}>
      <div style={cardStyle}>
        <div style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '26px', marginBottom: '6px' }}><Icon name="target" /></div>
          <div style={{ fontSize: '16px', fontWeight: 800, color: 'var(--t-purple2)' }}>
            O que você quer implementar?
          </div>
          <div style={{ fontSize: '12px', color: 'var(--t-violet)', marginTop: '4px' }}>
            Descreva a tarefa — o Claude vai criar um plano.
          </div>
        </div>

        <textarea
          value={taskText}
          onChange={e => setTaskText(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) submitTask() }}
          placeholder={'Ex: Adicionar tela de login com e-mail e senha\nEx: Corrigir o bug onde a lista não atualiza ao salvar\nEx: Criar endpoint para exportar relatório em PDF'}
          autoFocus
          rows={5}
          style={{
            width: '100%', padding: '12px',
            borderRadius: '10px', resize: 'none',
            background: 'var(--card2)', color: 'var(--z300)',
            border: '1px solid #7c3aed',
            fontSize: '13px', lineHeight: 1.6,
            boxSizing: 'border-box', outline: 'none',
          }}
        />

        <div style={{ display: 'flex', gap: '8px' }}>
          <button
            onClick={() => setPhase('question')}
            style={{
              padding: '11px 16px', borderRadius: '10px',
              background: 'rgba(var(--ov), 0.06)',
              color: 'rgba(var(--ov), 0.45)',
              border: '1px solid rgba(var(--ov), 0.1)',
              cursor: 'pointer', fontSize: '13px',
            }}
          ><Icon name="arrow-left" /> Voltar</button>
          <button
            onClick={submitTask}
            disabled={!taskText.trim()}
            style={{
              flex: 1, padding: '11px 0', borderRadius: '10px',
              background: taskText.trim() ? 'var(--purple-dim)' : 'rgba(var(--ov), 0.04)',
              border: `2px solid ${taskText.trim() ? '#7c3aed' : 'rgba(var(--ov), 0.08)'}`,
              color: taskText.trim() ? '#d8b4fe' : 'rgba(var(--ov), 0.2)',
              cursor: taskText.trim() ? 'pointer' : 'not-allowed',
              fontWeight: 700, fontSize: '14px',
            }}
          >
            <Icon name="target" /> Começar a planejar
          </button>
        </div>
        <div style={{ fontSize: '11px', color: 'rgba(var(--ov), 0.25)', textAlign: 'center' }}>
          Ctrl+Enter para enviar
        </div>
      </div>
    </div>
  )
}
