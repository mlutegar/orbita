import React, { useState } from 'react'
import Icon from '../Icon'

const MAX_CHARS = 20000

/**
 * Seção de "contexto fixo" (base do projeto ou global) que é injetado em toda mensagem.
 * Reutilizável — usada tanto para o contexto do projeto quanto para o contexto global.
 *
 * Props:
 *   icon, title       — cabeçalho da seção
 *   value             — texto salvo atual
 *   placeholder       — texto do campo vazio
 *   enabled           — se o contexto está ativo (injetado)
 *   onToggleEnabled   — (bool) => void  liga/desliga sem apagar o texto
 *   onSave            — (text) => void  salva o novo texto
 *   badgeTitle        — tooltip do selo "ativo"
 */
export default function ContextSection({
  icon, title, value = '', placeholder,
  enabled = true, onToggleEnabled, onSave, badgeTitle,
}) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')

  const has = !!(value && value.trim())
  const dirty = editing && draft !== (value ?? '')
  const over = draft.length > MAX_CHARS

  function startEdit() {
    setDraft(value ?? '')
    setEditing(true)
  }
  function save() {
    if (over) return
    onSave(draft)
    setEditing(false)
  }
  function onKeyDown(e) {
    if (e.key === 'Escape') { e.preventDefault(); setEditing(false) }
    else if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); save() }
  }

  return (
    <div className="term-ctx-section">
      <div className="term-ctx-label">
        {icon} {title}
        {has && enabled && (
          <span className="term-ctx-badge" title={badgeTitle}><Icon name="check" /> ativo</span>
        )}
        {has && !enabled && (
          <span className="term-ctx-badge" style={{ opacity: 0.55 }} title="Desligado — não é injetado"><Icon name="pause" /> desligado</span>
        )}
        {has && onToggleEnabled && (
          <label className="term-ctx-toggle" title="Ligar/desligar sem apagar o texto">
            <input
              type="checkbox"
              checked={enabled}
              onChange={e => onToggleEnabled(e.target.checked)}
            />
            <span>ativo</span>
          </label>
        )}
      </div>

      {editing ? (
        <div className="term-notes-edit">
          <textarea
            className="txt"
            rows={4}
            placeholder={placeholder}
            value={draft}
            onChange={e => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            autoFocus
          />
          <div className="term-ctx-editmeta">
            <span style={{ opacity: 0.6 }}>
              Variáveis: <code>{'{{nome_projeto}}'}</code> <code>{'{{data_hoje}}'}</code> <code>{'{{dia_semana}}'}</code> <code>{'{{caminho}}'}</code>
            </span>
            <span className={over ? 'term-ctx-count over' : 'term-ctx-count'}>
              {draft.length.toLocaleString('pt-BR')} / {MAX_CHARS.toLocaleString('pt-BR')}
            </span>
          </div>
          <div className="term-info-actions">
            <button onClick={save} disabled={over} style={{ background: 'var(--green)' }}>
              Salvar{dirty ? ' •' : ''}
            </button>
            <button onClick={() => setEditing(false)}>Cancelar</button>
            <span style={{ opacity: 0.45, fontSize: 11, alignSelf: 'center' }}>Ctrl+Enter salva · Esc cancela</span>
          </div>
        </div>
      ) : (
        <div className="term-notes" onClick={startEdit} title="Toque para editar">
          {has
            ? <span style={{ whiteSpace: 'pre-wrap', opacity: enabled ? 1 : 0.5 }}>{value}</span>
            : <span style={{ opacity: 0.5 }}>{placeholder}</span>}
        </div>
      )}
    </div>
  )
}
