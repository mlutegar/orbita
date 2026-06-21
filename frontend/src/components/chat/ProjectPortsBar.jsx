import React, { useState, useRef, useEffect } from 'react'
import { useApp } from '../../context/AppContext'
import { api } from '../../api'

/**
 * Exibe as portas detectadas do projeto ativo como chips clicáveis.
 * Clicar numa porta abre localhost:PORT no navegador.
 * Quando nenhuma porta é encontrada, mostra botão "+ porta" para entrada manual.
 */
export default function ProjectPortsBar() {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state

  const tab = tabs[activeKey]
  const ports = tab?.ports || []

  const [adding, setAdding] = useState(false)
  const [inputVal, setInputVal] = useState('')
  const [saving, setSaving] = useState(false)
  const inputRef = useRef(null)

  // foca o input quando abre
  useEffect(() => {
    if (adding && inputRef.current) inputRef.current.focus()
  }, [adding])

  async function handleSave() {
    const raw = inputVal.trim()
    if (!raw) { setAdding(false); return }

    // aceita "3000", "3000,8080", "3000 8080"
    const parsed = raw
      .split(/[\s,;]+/)
      .map(s => parseInt(s, 10))
      .filter(n => !isNaN(n) && n > 0 && n < 65536)

    if (!parsed.length) { setAdding(false); setInputVal(''); return }

    setSaving(true)
    try {
      await api('/api/ports/project', { key: activeKey, ports: parsed })
      dispatch({ type: 'UPDATE_TAB_PORTS', key: activeKey, ports: parsed })
    } catch (e) {
      console.error('Erro ao salvar portas:', e)
    } finally {
      setSaving(false)
      setAdding(false)
      setInputVal('')
    }
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter') handleSave()
    if (e.key === 'Escape') { setAdding(false); setInputVal('') }
  }

  // Projeto sem porta conhecida → botão de adicionar
  if (!ports.length) {
    return (
      <div className="project-ports-bar">
        {adding ? (
          <>
            <span className="project-ports-label">🔌</span>
            <input
              ref={inputRef}
              className="project-ports-input"
              placeholder="ex: 3000 ou 3000,8080"
              value={inputVal}
              onChange={e => setInputVal(e.target.value)}
              onKeyDown={handleKeyDown}
              disabled={saving}
            />
            <button
              className="project-ports-save-btn"
              onClick={handleSave}
              disabled={saving}
            >
              {saving ? '…' : '✓'}
            </button>
            <button
              className="project-ports-cancel-btn"
              onClick={() => { setAdding(false); setInputVal('') }}
              disabled={saving}
            >
              ✕
            </button>
          </>
        ) : (
          <button
            className="project-ports-add-btn"
            onClick={() => setAdding(true)}
            title="Definir porta do projeto manualmente"
          >
            🔌 + porta
          </button>
        )}
      </div>
    )
  }

  return (
    <div className="project-ports-bar">
      <span className="project-ports-label">🔌</span>
      {ports.map(port => (
        <a
          key={port}
          className="project-ports-chip"
          href={`http://localhost:${port}`}
          target="_blank"
          rel="noopener noreferrer"
        >
          :{port}
        </a>
      ))}
      <button
        className="project-ports-add-btn project-ports-add-btn--inline"
        onClick={() => setAdding(true)}
        title="Adicionar outra porta"
      >
        +
      </button>
      {adding && (
        <div className="project-ports-inline-add">
          <input
            ref={inputRef}
            className="project-ports-input"
            placeholder="porta"
            value={inputVal}
            onChange={e => setInputVal(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={saving}
          />
          <button className="project-ports-save-btn" onClick={handleSave} disabled={saving}>
            {saving ? '…' : '✓'}
          </button>
          <button className="project-ports-cancel-btn" onClick={() => { setAdding(false); setInputVal('') }} disabled={saving}>
            ✕
          </button>
        </div>
      )}
    </div>
  )
}
