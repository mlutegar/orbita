import React, { useState } from 'react'
import Icon from '../Icon'

/**
 * Lista editável de atalhos de terminal (add / editar / remover / reordenar).
 *
 * Props:
 *   label      — título da seção (ex.: "Atalhos do projeto")
 *   shortcuts  — array de { name, cmd, confirm? }
 *   running    — se algum comando está rodando (desabilita botões de run)
 *   disabled   — se o grupo está desabilitado (ex.: sem projeto aberto)
 *   onRun(s)   — callback ao clicar em ▶
 *   onChange(list) — callback com a nova lista ao editar
 */
export default function ShortcutGroup({ label, shortcuts, running, onRun, onChange, disabled }) {
  const [form, setForm] = useState(null) // null | { idx, name, cmd, confirm }

  function openAdd() { setForm({ idx: -1, name: '', cmd: '', confirm: false }) }
  function openEdit(i) {
    const s = shortcuts[i]
    setForm({ idx: i, name: s.name, cmd: s.cmd, confirm: !!s.confirm })
  }
  function cancel() { setForm(null) }

  function save() {
    const name = form.name.trim()
    const cmd  = form.cmd.trim()
    if (!name || !cmd) return
    const entry = { name, cmd, confirm: !!form.confirm }
    const list = [...shortcuts]
    if (form.idx >= 0) list[form.idx] = entry
    else list.push(entry)
    onChange(list)
    setForm(null)
  }

  function remove(i) {
    onChange(shortcuts.filter((_, idx) => idx !== i))
  }

  function move(i, dir) {
    const j = i + dir
    if (j < 0 || j >= shortcuts.length) return
    const list = [...shortcuts]
    ;[list[i], list[j]] = [list[j], list[i]]
    onChange(list)
  }

  return (
    <div className="term-sc-group">
      <div className="term-sc-label">{label}</div>
      <div className="term-shortcuts">
        {shortcuts.map((s, i) => (
          <span key={i} className="term-chip">
            <button
              className="term-chip-run"
              disabled={running || disabled}
              onClick={() => onRun(s)}
              title={s.cmd}
            >
              <Icon name="play" /> {s.name}{s.confirm ? <>{" "}<Icon name="warn" /></> : ''}
            </button>
            <button className="term-chip-mv" onClick={() => move(i, -1)} disabled={i === 0} title="Mover"><Icon name="arrow-up" /></button>
            <button className="term-chip-mv" onClick={() => move(i, 1)} disabled={i === shortcuts.length - 1} title="Mover"><Icon name="arrow-down" /></button>
            <button className="term-chip-ed" onClick={() => openEdit(i)} title="Editar"><Icon name="edit" /></button>
            <button className="term-chip-x" onClick={() => remove(i)} title="Remover">×</button>
          </span>
        ))}
        {!form && !disabled && (
          <button className="term-chip-add" onClick={openAdd}>＋ atalho</button>
        )}
        {disabled && shortcuts.length === 0 && (
          <span style={{ opacity: 0.4, fontSize: 12 }}>abra um projeto para adicionar</span>
        )}
      </div>

      {form && (
        <div className="term-sc-add">
          <input
            className="txt"
            placeholder="nome (ex.: Subir)"
            value={form.name}
            onChange={e => setForm({ ...form, name: e.target.value })}
            autoCapitalize="off"
            spellCheck={false}
          />
          <input
            className="txt"
            placeholder="comando (ex.: npm run dev)"
            value={form.cmd}
            onChange={e => setForm({ ...form, cmd: e.target.value })}
            autoCapitalize="off"
            autoCorrect="off"
            spellCheck={false}
            onKeyDown={e => { if (e.key === 'Enter') save() }}
          />
          <label className="term-sc-confirm">
            <input
              type="checkbox"
              checked={form.confirm}
              onChange={e => setForm({ ...form, confirm: e.target.checked })}
            />
            pedir confirmação antes de rodar (comandos perigosos)
          </label>
          <div className="term-info-actions">
            <button onClick={save} style={{ background: 'var(--green)' }}>
              {form.idx >= 0 ? 'Salvar' : 'Adicionar'}
            </button>
            <button onClick={cancel}>Cancelar</button>
          </div>
        </div>
      )}
    </div>
  )
}
