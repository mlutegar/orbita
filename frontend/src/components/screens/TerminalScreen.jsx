import React, { useEffect, useMemo, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { api, apiFetch } from '../../api'
import { haptic } from '../../utils/haptics'
import { parseAnsi } from '../../utils/ansi'

const GLOBAL_KEY = '__global__'

/**
 * Terminal por projeto — roda comandos na pasta do projeto (dev server, git, etc.)
 * SEM passar pelo Claude (sem gasto de token). Saída ao vivo via SSE (canal 'term').
 */
export default function TerminalScreen({ active }) {
  const { state, dispatch } = useApp()
  const { activeKey, tabs } = state
  const tab = activeKey ? tabs[activeKey] : null

  // ── Slots (vários terminais por aba: dev, git, livre…) ───────────────────
  const termsMap = tab?.terms || {}
  const slots = ['main', ...Object.keys(termsMap).filter(k => k !== 'main')]
  const [slot, setSlot] = useState('main')
  useEffect(() => { if (!slots.includes(slot)) setSlot('main') }, [slots.join(','), slot])
  const slotState = termsMap[slot] || { lines: [], running: false }
  const term = slotState.lines
  const running = !!slotState.running

  const [cmd, setCmd] = useState('')
  const [histIdx, setHistIdx] = useState(-1)
  const logRef = useRef(null)
  const inputRef = useRef(null)
  const stickRef = useRef(true)  // auto-scroll só se o usuário está no fim

  // ── Busca, cópia, timestamps ─────────────────────────────────────────────
  const [showSearch, setShowSearch] = useState(false)
  const [search, setSearch] = useState('')
  const [showTs, setShowTs] = useState(() => {
    try { return localStorage.getItem('termShowTs') === '1' } catch { return false }
  })
  useEffect(() => {
    try { localStorage.setItem('termShowTs', showTs ? '1' : '0') } catch {}
  }, [showTs])
  const matchCount = useMemo(() => {
    if (!search) return 0
    const q = search.toLowerCase()
    return term.reduce((n, l) => n + (l.text.toLowerCase().includes(q) ? 1 : 0), 0)
  }, [search, term])

  // ── Histórico de comandos (persistido por projeto) ───────────────────────
  const projectPath = tab?.path || (activeKey ? activeKey.split('::')[0] : '')
  const npath = projectPath.toLowerCase()
  const histKey = 'termHist:' + npath
  const [history, setHistory] = useState([])
  useEffect(() => {
    try { setHistory(JSON.parse(localStorage.getItem(histKey) || '[]')) } catch { setHistory([]) }
  }, [histKey])

  // ── Observações + atalhos (por projeto + globais, compartilhados) ────────
  // (projectPath/npath definidos acima — norm()==lowercase(abspath) no Windows.)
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

  // Hidrata buffer do terminal (do slot atual) sempre que muda aba/slot
  useEffect(() => {
    if (!active || !activeKey) return
    apiFetch('/api/term/output?key=' + encodeURIComponent(activeKey) + '&slot=' + encodeURIComponent(slot))
      .then(r => r.json())
      .then(j => dispatch({ type: 'TERM_SET', key: activeKey, slot, output: j.output, running: j.running }))
      .catch(() => {})
  }, [active, activeKey, slot]) // eslint-disable-line react-hooks/exhaustive-deps

  // Hidrata observações/atalhos (projeto e globais)
  useEffect(() => {
    if (!active || !activeKey) return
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
    api('/api/term/run', { key: activeKey, slot, cmd: c }).catch(() => {})
    setHistory(h => {
      const nh = h[h.length - 1] === c ? h : [...h, c].slice(-100)
      try { localStorage.setItem(histKey, JSON.stringify(nh)) } catch {}
      return nh
    })
    setHistIdx(-1)
  }

  function runShortcut(s) {
    if (s.confirm && !window.confirm(`Rodar "${s.name}"?\n\n${s.cmd}`)) return
    runCmd(s.cmd)
  }

  // Auto-scroll pro fim só se o usuário já estava no fim (não atrapalha leitura)
  const lastText = term.length ? term[term.length - 1].text : ''
  useEffect(() => {
    const el = logRef.current
    if (el && stickRef.current) el.scrollTop = el.scrollHeight
  }, [term.length, lastText, slot])

  function onLogScroll() {
    const el = logRef.current
    if (!el) return
    stickRef.current = (el.scrollHeight - el.scrollTop - el.clientHeight) < 48
  }

  function run() {
    const c = cmd.trim()
    if (!c) return
    runCmd(c)
    setCmd('')
  }

  function stop() {
    if (!activeKey) return
    api('/api/term/stop', { key: activeKey, slot }).catch(() => {})
  }

  function clearLog() {
    if (!activeKey) return
    api('/api/term/clear', { key: activeKey, slot }).catch(() => {})
  }

  function copyLog() {
    const txt = term.map(l => l.text).join('\n')
    if (!txt) return
    navigator.clipboard?.writeText(txt).then(() => haptic(8)).catch(() => {})
  }

  // ── Slots: adicionar / fechar ────────────────────────────────────────────
  function addSlot() {
    if (!activeKey) return
    const existing = new Set(slots)
    let i = 2; let name = 't' + i
    while (existing.has(name)) { i++; name = 't' + i }
    dispatch({ type: 'TERM_SET', key: activeKey, slot: name, output: [], running: false })
    setSlot(name)
  }
  function closeSlot(s) {
    if (s === 'main' || !activeKey) return
    api('/api/term/stop', { key: activeKey, slot: s }).catch(() => {})
    api('/api/term/clear', { key: activeKey, slot: s }).catch(() => {})
    dispatch({ type: 'TERM_SLOT_CLOSE', key: activeKey, slot: s })
    if (slot === s) setSlot('main')
  }
  const slotLabel = (s) => s === 'main' ? 'Terminal' : s

  // Mata todos os processos (portas em uso + órfãos Python/Node), mantendo o
  // gerenciar_claude (is_self). Reaproveita os endpoints da aba de Portas.
  async function killAllProcesses() {
    let ports = []
    let orphans = []
    try {
      const r = await apiFetch('/api/ports')
      const d = await r.json()
      ports = d.ports || []
    } catch { /* segue com o que tiver */ }
    try {
      const r2 = await apiFetch('/api/ports/orphans')
      const d2 = await r2.json()
      orphans = d2.orphans || []
    } catch { /* órfãos é extra */ }

    // Junta PIDs de portas (exceto o próprio servidor) + órfãos, deduplicado.
    const byPid = new Map()
    for (const p of ports) {
      if (p.is_self) continue
      byPid.set(p.pid, `• :${p.port} — ${p.process} (PID ${p.pid})`)
    }
    for (const o of orphans) {
      if (!byPid.has(o.pid)) byPid.set(o.pid, `• ${o.name} (PID ${o.pid})`)
    }

    if (byPid.size === 0) {
      alert('Nenhum processo para fechar (só o gerenciar_claude está rodando).')
      return
    }
    const lines = [...byPid.values()].join('\n')
    if (!confirm(`Fechar ${byPid.size} processo(s), mantendo apenas o gerenciar_claude?\n\n${lines}`)) return

    haptic(12)
    const r = await api('/api/ports/kill_many', { pids: [...byPid.keys()] })
    const d = await r.json()
    if (!d.ok) {
      alert('Alguns processos não puderam ser finalizados:\n' + JSON.stringify(d.errors, null, 2))
    }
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

  const streamColor = (s) =>
    s === 'in' ? '#7dd3fc'
    : s === 'ok' ? '#4ade80'
    : s === 'err' ? '#f87171'
    : s === 'exit' ? '#fbbf24'
    : 'inherit'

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
        <button
          className={'icon-btn' + (showSearch ? ' on' : '')}
          onClick={() => setShowSearch(v => !v)}
          title="Buscar na saída"
        >🔎</button>
        <button
          className={'icon-btn' + (showTs ? ' on' : '')}
          onClick={() => setShowTs(v => !v)}
          title="Mostrar horário de cada linha"
        >🕑</button>
        <button className="icon-btn" onClick={copyLog} title="Copiar saída">📋</button>
        <button
          className="icon-btn"
          onClick={killAllProcesses}
          title="Fechar todos os processos (mantém o gerenciar_claude)"
          style={{ background: 'var(--red, #dc2626)' }}
        >🛑</button>
        <button className="icon-btn" onClick={clearLog} title="Limpar terminal">🧹</button>
      </div>

      {/* ── Slots (terminais) ─────────────────────────── */}
      <div className="term-slots">
        {slots.map(s => (
          <span key={s} className={'term-slot' + (s === slot ? ' on' : '')}>
            <button className="term-slot-btn" onClick={() => setSlot(s)}>
              {termsMap[s]?.running ? '● ' : ''}{slotLabel(s)}
            </button>
            {s !== 'main' && (
              <button className="term-slot-x" onClick={() => closeSlot(s)} title="Fechar terminal">×</button>
            )}
          </span>
        ))}
        <button className="term-slot-add" onClick={addSlot} title="Novo terminal nesta aba">＋</button>
      </div>

      {showSearch && (
        <div className="term-search">
          <input
            className="txt"
            placeholder="buscar na saída…"
            value={search}
            onChange={e => setSearch(e.target.value)}
            autoCapitalize="off" autoCorrect="off" spellCheck={false}
            autoFocus
          />
          <span className="term-search-count">{search ? `${matchCount} linha(s)` : ''}</span>
          {search && <button className="icon-btn" onClick={() => setSearch('')} title="Limpar busca">×</button>}
        </div>
      )}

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

      <div ref={logRef} className="term-log" onScroll={onLogScroll}>
        {term.length === 0 ? (
          <div style={{ opacity: 0.5 }}>
            Terminal do projeto. Rode comandos direto na pasta — ex.: <b>npm run dev</b>, <b>git status</b>.
            {'\n'}Sem gasto de token do Claude.
          </div>
        ) : term.map((l, i) => (
          <TermLine
            key={i}
            line={l}
            baseColor={streamColor(l.stream)}
            query={search}
            showTs={showTs}
          />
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

const URL_RE = /(https?:\/\/[^\s()<>"']+)/g
const TS = (ms) => {
  try {
    const d = new Date(ms)
    const p = (n) => String(n).padStart(2, '0')
    return `${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
  } catch { return '' }
}

/** Quebra um texto em nós React: links clicáveis + destaque de busca. */
function decorate(text, keyBase, query) {
  // 1) fatia por URL
  const parts = []
  let last = 0, m
  URL_RE.lastIndex = 0
  while ((m = URL_RE.exec(text)) !== null) {
    if (m.index > last) parts.push({ t: text.slice(last, m.index), url: null })
    parts.push({ t: m[1], url: m[1] })
    last = URL_RE.lastIndex
  }
  if (last < text.length) parts.push({ t: text.slice(last), url: null })

  const nodes = []
  parts.forEach((p, pi) => {
    if (p.url) {
      nodes.push(
        <a key={`${keyBase}-u${pi}`} href={p.url} target="_blank" rel="noreferrer" className="term-link">
          {p.t}
        </a>,
      )
      return
    }
    if (!query) { nodes.push(p.t); return }
    // 2) destaca ocorrências da busca (case-insensitive)
    const q = query.toLowerCase()
    const low = p.t.toLowerCase()
    let idx = 0, from = 0, sub = 0
    while ((idx = low.indexOf(q, from)) !== -1) {
      if (idx > from) nodes.push(p.t.slice(from, idx))
      nodes.push(<mark key={`${keyBase}-h${pi}-${sub++}`} className="term-mark">{p.t.slice(idx, idx + q.length)}</mark>)
      from = idx + q.length
    }
    if (from < p.t.length) nodes.push(p.t.slice(from))
  })
  return nodes
}

/**
 * Uma linha do terminal. Para saída `out`/`err` interpreta os códigos ANSI
 * (cores, negrito) em <span>s; para linhas próprias usa a cor-base. Também
 * transforma URLs em links, destaca a busca e (opcional) mostra horário.
 */
function TermLine({ line, baseColor, query, showTs }) {
  const segs = useMemo(
    () => (line.stream === 'out' ? parseAnsi(line.text) : null),
    [line.stream, line.text],
  )
  const dimmed = query && !line.text.toLowerCase().includes(query.toLowerCase())
  const ts = showTs && line.ts ? <span className="term-ts">{TS(line.ts)} </span> : null

  if (!segs) {
    return (
      <div className={'term-row' + (dimmed ? ' dim' : '')} style={{ color: baseColor, whiteSpace: 'pre-wrap' }}>
        {ts}{decorate(line.text, 'b', query)}
      </div>
    )
  }
  return (
    <div className={'term-row' + (dimmed ? ' dim' : '')} style={{ whiteSpace: 'pre-wrap' }}>
      {ts}
      {segs.map((s, i) => (
        <span key={i} style={s.style}>{decorate(s.text, 's' + i, query)}</span>
      ))}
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
