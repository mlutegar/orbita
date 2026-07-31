import React, { useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

export default function PipelineKickoffPanel() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const pipeline = tab?.pipeline

  const [phase, setPhase] = useState('question') // 'question' | 'task'
  const [taskText, setTaskText] = useState('')

  // Só mostra quando pipeline acabou de iniciar e ainda não enviou tarefa
  if (!pipeline?.active || pipeline.stage !== 'criando_plano' || pipeline.kickoffDone) return null

  function chooseResume() {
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
    background: '#1a0a3b',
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
            <div style={{ fontSize: '32px', marginBottom: '8px' }}>🏭</div>
            <div style={{ fontSize: '17px', fontWeight: 800, color: '#d8b4fe' }}>
              Linha de Produção
            </div>
            <div style={{ fontSize: '13px', color: '#a78bfa', marginTop: '6px', lineHeight: 1.5 }}>
              Antes de planejar, quer que o Claude faça um resumo do projeto?
            </div>
          </div>

          <button
            onClick={chooseResume}
            style={{
              width: '100%', padding: '14px 0', borderRadius: '12px',
              background: '#2e1065', border: '2px solid #7c3aed',
              color: '#d8b4fe', cursor: 'pointer',
              fontWeight: 700, fontSize: '15px',
              display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px',
            }}
          >
            <span>📋</span> Sim, ver resumo primeiro
          </button>

          <button
            onClick={chooseTask}
            style={{
              width: '100%', padding: '14px 0', borderRadius: '12px',
              background: '#0f172a', border: '1px solid rgba(255,255,255,0.15)',
              color: '#94a3b8', cursor: 'pointer',
              fontWeight: 600, fontSize: '14px',
            }}
          >
            ✏️ Não, já sei o que quero fazer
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
          <div style={{ fontSize: '26px', marginBottom: '6px' }}>🎯</div>
          <div style={{ fontSize: '16px', fontWeight: 800, color: '#d8b4fe' }}>
            O que você quer implementar?
          </div>
          <div style={{ fontSize: '12px', color: '#a78bfa', marginTop: '4px' }}>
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
            background: '#0f0f1a', color: '#e2e8f0',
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
              background: 'rgba(255,255,255,0.06)',
              color: 'rgba(255,255,255,0.45)',
              border: '1px solid rgba(255,255,255,0.1)',
              cursor: 'pointer', fontSize: '13px',
            }}
          >← Voltar</button>
          <button
            onClick={submitTask}
            disabled={!taskText.trim()}
            style={{
              flex: 1, padding: '11px 0', borderRadius: '10px',
              background: taskText.trim() ? '#2e1065' : 'rgba(255,255,255,0.04)',
              border: `2px solid ${taskText.trim() ? '#7c3aed' : 'rgba(255,255,255,0.08)'}`,
              color: taskText.trim() ? '#d8b4fe' : 'rgba(255,255,255,0.2)',
              cursor: taskText.trim() ? 'pointer' : 'not-allowed',
              fontWeight: 700, fontSize: '14px',
            }}
          >
            🎯 Começar a planejar
          </button>
        </div>
        <div style={{ fontSize: '11px', color: 'rgba(255,255,255,0.25)', textAlign: 'center' }}>
          Ctrl+Enter para enviar
        </div>
      </div>
    </div>
  )
}
