import React, { useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { haptic } from '../../utils/haptics'

const GLOBAL_KEY = '__global__'

/**
 * Terminal por projeto — roda comandos na pasta do projeto (dev server, git, etc.)
 * SEM passar pelo Claude (sem gasto de token). Saída ao vivo via SSE (canal 'term').
 */
export default function TerminalScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null
  const term = tab?.term || []
  const running = !!tab?.termRunning
  const [cmd, setCmd] = useState('')
  const [history, setHistory] = useState([])
  const [histIdx, setHistIdx] = useState(-1)
  const logRef = useRef(null)
  const inputRef = useRef(null)

  // ── Observações + atalhos (por projeto + globais, compartilhados) ────────
  const projectPath = tab?.path || (activeKey ? activeKey.split('::')[0] : '')
  // No Windows norm() == lowercase(abspath); como o path já vem absoluto do
  // backend, lowercase reproduz a chave do servidor. (Ver claude_web.py:norm)
  const npath = projectPath.toLowerCase()
  const pn = state.projectNotes[npath] || { notes: '', shortcuts: [] }
  const gpn = state.projectNotes[GLOBAL_KEY] || { notes: '', shortcuts: [] }

  const [infoOpen, setInfoOpen] = useState(() => {
    try { return localStorage.getItem('termInfoOpen') !== '0' } catch { return true }
  })
  const [editingNotes, setEditingNotes] = useState(false)
  const [notesDraft, setNotesDraft] = useState('')

  useEffect(() => {
    try { localStorage.setItem('termInfoOpen', infoOpen ? '1' : '0') } catch {}
  }, [infoOpen])

  // Hidrata buffer do terminal + observações/atalhos (projeto e globais)
  useEffect(() => {
    if (!active || !activeKey) return
    apiFetch('/api/term/output?key=' + encodeURIComponent(activeKey))
      .then(r => r.json())
      .then(j => dispatch({ type: 'TERM_SET', key: activeKey, output: j.output, running: j.running }))
      .catch(() => {})
    if (projectPath) {
      apiFetch('/api/project-notes?path=' + encodeURIComponent(projectPath))
        .then(r => r.json())
        .then(j => dispatch({ type: 'PROJECT_NOTES_SET', npath: j.npath || npath, notes: j.notes, shortcuts: j.shortcuts }))
        .catch(() => {})
    }
    apiFetch('/api/project-notes?path=' + encodeURIComponent(GLOBAL_KEY))
      .then(r => r.json())
      .then(j => dispatch({ type: 'PROJECT_NOTES_SET', npath: GLOBAL_KEY, notes: j.notes, shortcuts: j.shortcuts }))
      .catch(() => {})
    setTimeout(() => inputRef.current?.focus(), 50)
  }, [active, activeKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // scope: 'project' | 'global'
  function persist(scope, notes, shortcuts) {
    if (scope === 'global') {
      dispatch({ type: 'PROJECT_NOTES_SET', npath: GLOBAL_KEY, notes, shortcuts })
      api('/api/project-notes', { path: GLOBAL_KEY, notes, shortcuts }).catch(() => {})
      return
    }
    if (!projectPath) return
    dispatch({ type: 'PROJECT_NOTES_SET', npath, notes, shortcuts })
    api('/api/project-notes', { path: projectPath, notes, shortcuts }).catch(() => {})
  }

  function saveNotes() {
    persist('project', notesDraft, pn.shortcuts)
    setEditingNotes(false)
  }

  function runCmd(c) {
    if (!c || !activeKey || running) return
    haptic(12)
    api('/api/term/run', { key: activeKey, cmd: c }).catch(() => {})
    setHistory(h => (h[h.length - 1] === c ? h : [...h, c]))
    setHistIdx(-1)
  }

  function runShortcut(s) {
    if (s.confirm && !window.confirm(`Rodar "${s.name}"?\n\n${s.cmd}`)) return
    runCmd(s.cmd)
  }

  // Auto-scroll pro fim quando chega saída nova
  useEffect(() => {
    const el = logRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [term.length])

  function run() {
    const c = cmd.trim()
    if (!c) return
    runCmd(c)
    setCmd('')
  }

  function stop() {
    if (!activeKey) return
    api('/api/term/stop', { key: activeKey }).catch(() => {})
  }

  function clearLog() {
    if (!activeKey) return
    api('/api/term/clear', { key: activeKey }).catch(() => {})
  }

  function onKeyDown(e) {
    if (e.key === 'Enter') { e.preventDefault(); run(); return }
    if (e.key === 'ArrowUp' && history.length) {
      e.preventDefault()
      const idx = histIdx < 0 ? history.length - 1 : Math.max(0, histIdx - 1)
      setHistIdx(idx); setCmd(history[idx])
    }
    if (e.key === 'ArrowDown' && histIdx >= 0) {
      e.preventDefault()
      const idx = histIdx + 1
      if (idx >= history.length) { setHistIdx(-1); setCmd('') }
      else { setHistIdx(idx); setCmd(history[idx]) }
    }
  }

  const streamColor = (s) => s === 'in' ? '#7dd3fc' : s === 'exit' ? '#fbbf24' : 'inherit'

  return (
    <div className={'scr' + (active ? ' on' : '')} id="terminal">
      <div className="top">
        <button
          className="icon-btn"
          onClick={() => dispatch({ type: 'SET_SCREEN', screen: 'chat' })}
          title="Voltar ao chat"
          style={{ fontWeight: 700 }}
        >‹</button>
        <div className="title">🖥 Terminal — {tab?.name || 'projeto'}</div>
        {running && (
          <span style={{
            fontSize: '11px', fontWeight: 700, padding: '2px 7px', borderRadius: '10px',
            background: '#14532d', color: '#4ade80', whiteSpace: 'nowrap', flexShrink: 0,
          }}>● rodando</span>
        )}
        <button className="icon-btn" onClick={clearLog} title="Limpar terminal">🧹</button>
      </div>

      <div className="term-info">
        <button
          className="term-info-head"
          onClick={() => setInfoOpen(o => !o)}
          title="Observações e atalhos do projeto"
        >
          <span>{infoOpen ? '▾' : '▸'} 📌 Observações & atalhos</span>
          {(pn.shortcuts.length + gpn.shortcuts.length) > 0 && (
            <span className="term-info-count">{pn.shortcuts.length + gpn.shortcuts.length}</span>
          )}
        </button>

        {infoOpen && (
          <div className="term-info-body">
            {/* ── Observações ─────────────────────────── */}
            {editingNotes ? (
              <div className="term-notes-edit">
                <textarea
                  className="txt"
                  rows={3}
                  placeholder="Ex.: sobe na porta 3000; rodar o backend antes…"
                  value={notesDraft}
                  onChange={e => setNotesDraft(e.target.value)}
                />
                <div className="term-info-actions">
                  <button onClick={saveNotes} style={{ background: 'var(--green)' }}>Salvar</button>
                  <button onClick={() => setEditingNotes(false)}>Cancelar</button>
                </div>
              </div>
            ) : (
              <div
                className="term-notes"
                onClick={() => { setNotesDraft(pn.notes); setEditingNotes(true) }}
                title="Toque para editar"
              >
                {pn.notes
                  ? <span style={{ whiteSpace: 'pre-wrap' }}>{pn.notes}</span>
                  : <span style={{ opacity: 0.5 }}>+ Adicionar observação (ex.: porta 3000)</span>}
              </div>
            )}

            {/* ── Atalhos do projeto ──────────────────── */}
            <ShortcutGroup
              label="Atalhos do projeto"
              disabled={!projectPath}
              shortcuts={pn.shortcuts}
              running={running}
              onRun={runShortcut}
              onChange={(list) => persist('project', pn.notes, list)}
            />

            {/* ── Atalhos globais ─────────────────────── */}
            <ShortcutGroup
              label="Atalhos globais (todos os projetos)"
              shortcuts={gpn.shortcuts}
              running={running}
              onRun={runShortcut}
              onChange={(list) => persist('global', gpn.notes, list)}
            />
          </div>
        )}
      </div>

      <div ref={logRef} className="term-log">
        {term.length === 0 ? (
          <div style={{ opacity: 0.5 }}>
            Terminal do projeto. Rode comandos direto na pasta — ex.: <b>npm run dev</b>, <b>git status</b>.
            {'\n'}Sem gasto de token do Claude.
          </div>
        ) : term.map((l, i) => (
          <div key={i} style={{ color: streamColor(l.stream), whiteSpace: 'pre-wrap' }}>{l.text}</div>
        ))}
      </div>

      <div className="term-input-row">
        <span className="term-prompt">$</span>
        <input
          ref={inputRef}
          className="txt"
          placeholder={running ? 'Aguarde o processo terminar ou toque em Parar…' : 'digite um comando e Enter'}
          value={cmd}
          onChange={e => setCmd(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={running}
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
        />
        {running ? (
          <button onClick={stop} style={{ background: 'var(--red, #dc2626)' }} title="Parar processo">■ Parar</button>
        ) : (
          <button onClick={run} style={{ background: 'var(--green)' }} title="Executar">▶</button>
        )}
      </div>
    </div>
  )
}

/**
 * Lista editável de atalhos (add / editar / remover / reordenar), com flag
 * de confirmação. `shortcuts` é a lista atual; `onChange(novaLista)` persiste.
 */
function ShortcutGroup({ label, shortcuts, running, onRun, onChange, disabled }) {
  const [form, setForm] = useState(null) // null | {idx, name, cmd, confirm}

  function openAdd() { setForm({ idx: -1, name: '', cmd: '', confirm: false }) }
  function openEdit(i) {
    const s = shortcuts[i]
    setForm({ idx: i, name: s.name, cmd: s.cmd, confirm: !!s.confirm })
  }
  function cancel() { setForm(null) }

  function save() {
    const name = form.name.trim(); const cmd = form.cmd.trim()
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
            >▶ {s.name}{s.confirm ? ' ⚠' : ''}</button>
            <button className="term-chip-mv" onClick={() => move(i, -1)} disabled={i === 0} title="Mover ↑">↑</button>
            <button className="term-chip-mv" onClick={() => move(i, 1)} disabled={i === shortcuts.length - 1} title="Mover ↓">↓</button>
            <button className="term-chip-ed" onClick={() => openEdit(i)} title="Editar">✎</button>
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
            className="txt" placeholder="nome (ex.: Subir)"
            value={form.name} onChange={e => setForm({ ...form, name: e.target.value })}
            autoCapitalize="off" spellCheck={false}
          />
          <input
            className="txt" placeholder="comando (ex.: npm run dev)"
            value={form.cmd} onChange={e => setForm({ ...form, cmd: e.target.value })}
            autoCapitalize="off" autoCorrect="off" spellCheck={false}
            onKeyDown={e => { if (e.key === 'Enter') save() }}
          />
          <label className="term-sc-confirm">
            <input
              type="checkbox" checked={form.confirm}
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
