import React, { useEffect, useMemo, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { GripVertical } from 'lucide-react'
import { useApp } from '../context/AppContext'
import { api, apiFetch } from '../api'
import Icon from './Icon'
import QpIcon, { QP_ICONS } from './QpIcon'
import { Card } from './settings/ui'
import { ACTIONS, DEVICES, newCard, parseImport, exportJson, samePath } from '../utils/quickPrompts'

/** P44 — Configurações > Quick Prompts: lista de cards (nome, ícone, texto, ação, onde aparece, ativo, aparelho). */
export default function QuickPromptsPanel() {
  const { state, dispatch } = useApp()
  const [cards, setCards] = useState(null)
  const [openId, setOpenId] = useState(null)
  const [preview, setPreview] = useState({})
  const [undo, setUndo] = useState(null)        // { card, index }
  const [saved, setSaved] = useState('')
  const [drag, setDrag] = useState(null)        // { from, over }
  const saveT = useRef(null)
  const undoT = useRef(null)
  const fileRef = useRef(null)
  const dragRef = useRef(null)

  useEffect(() => {
    apiFetch('/api/quick_prompts').then(r => r.json()).then(d => setCards(d.cards || [])).catch(() => setCards([]))
    return () => { clearTimeout(saveT.current); clearTimeout(undoT.current) }
  }, [])

  const projects = useMemo(() => {
    const m = new Map()
    for (const f of state.folders || []) if (f?.path) m.set(f.path, f.name || f.path)
    for (const t of Object.values(state.tabs || {})) if (t?.path && ![...m.keys()].some(p => samePath(p, t.path))) m.set(t.path, t.projectName || t.name || t.path)
    for (const c of cards || []) for (const p of c.projects || []) if (![...m.keys()].some(x => samePath(x, p))) m.set(p, p)
    return [...m.entries()].map(([path, name]) => ({ path, name }))
  }, [state.folders, state.tabs, cards])

  function persist(next, now = false) {
    setCards(next)
    dispatch({ type: 'SET_QUICK_PROMPTS', quickPrompts: next })
    clearTimeout(saveT.current)
    setSaved('Salvando…')
    const run = async () => {
      try {
        await api('/api/quick_prompts', { cards: next })
        setSaved('Salvo')
        setTimeout(() => setSaved(''), 1800)
      } catch { setSaved('Falha ao salvar') }
    }
    if (now) run(); else saveT.current = setTimeout(run, 500)
  }

  if (cards === null) return <Card icon="zap" title="Quick Prompts" desc="Carregando…" />

  const patch = (id, p, now) => persist(cards.map(c => (c.id === id ? { ...c, ...p } : c)), now)

  function add() {
    const c = newCard({ name: 'Novo prompt' })
    persist([...cards, c], true)
    setOpenId(c.id)
  }
  function duplicate(c) {
    const i = cards.findIndex(x => x.id === c.id)
    const copy = { ...c, id: newCard().id, name: `${c.name} (cópia)` }
    const next = [...cards]
    next.splice(i + 1, 0, copy)
    persist(next, true)
    setOpenId(copy.id)
  }
  function remove(c) {
    const index = cards.findIndex(x => x.id === c.id)
    persist(cards.filter(x => x.id !== c.id), true)
    if (openId === c.id) setOpenId(null)
    clearTimeout(undoT.current)
    setUndo({ card: c, index })
    undoT.current = setTimeout(() => setUndo(null), 8000)
  }
  function doUndo() {
    if (!undo) return
    const next = [...cards]
    next.splice(Math.min(undo.index, next.length), 0, undo.card)
    persist(next, true)
    setUndo(null)
  }

  // ── Reordenar arrastando (ponteiro: mouse e toque) ──────────────────────────
  function startDrag(e, from) {
    e.preventDefault()
    dragRef.current = { from, over: from }
    setDrag({ from, over: from })
    const move = ev => {
      // rolagem automática ao arrastar perto da borda da tela (listas longas, principalmente no celular)
      const sc = document.querySelector('[data-testid=settings-content]')
      const box = sc?.getBoundingClientRect()
      if (sc && box) {
        if (ev.clientY < box.top + 56) sc.scrollTop -= 14
        else if (ev.clientY > box.bottom - 56) sc.scrollTop += 14
      }
      // alvo = primeiro card cujo fundo está abaixo do ponteiro (funciona também nos espaços entre cards)
      const els = [...document.querySelectorAll('[data-qpe-idx]')]
      if (!els.length) return
      let over = els.length - 1
      for (let k = 0; k < els.length; k++) {
        if (ev.clientY < els[k].getBoundingClientRect().bottom) { over = Number(els[k].getAttribute('data-qpe-idx')); break }
      }
      if (over !== dragRef.current.over) { dragRef.current.over = over; setDrag({ from, over }) }
    }
    const up = () => {
      window.removeEventListener('pointermove', move)
      window.removeEventListener('pointerup', up)
      const { from: f, over } = dragRef.current
      dragRef.current = null
      setDrag(null)
      if (f !== over) {
        const next = [...cards]
        const [it] = next.splice(f, 1)
        next.splice(over, 0, it)
        persist(next, true)
      }
    }
    window.addEventListener('pointermove', move)
    window.addEventListener('pointerup', up)
  }

  // ── Exportar / importar JSON ────────────────────────────────────────────────
  function exportCards() {
    const blob = new Blob([exportJson(cards)], { type: 'application/json' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = 'orbita-quick-prompts.json'
    document.body.appendChild(a); a.click(); document.body.removeChild(a)
    setTimeout(() => URL.revokeObjectURL(a.href), 4000)
  }
  async function importFile(e) {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    try {
      const added = parseImport(await f.text(), cards)
      persist([...cards, ...added], true)
      dispatch({ type: 'SET_FLASH', flash: { text: `${added.length} prompt(s) importado(s)`, kind: 'ok' } })
    } catch (err) {
      dispatch({ type: 'SET_FLASH', flash: { text: err.message || 'Falha ao importar', kind: 'err' } })
    }
  }

  return (
    <>
      <Card icon="zap" title="Quick Prompts" desc="Atalhos que aparecem como chips acima da caixa de texto. Cada um tem nome curto, ícone, texto (markdown) e o que acontece ao tocar.">
        <div className="qpe-bar">
          <button className="qpe-btn primary" onClick={add} data-testid="qp-add"><Icon name="plus" size="sm" /> Novo</button>
          <button className="qpe-btn" onClick={exportCards} data-testid="qp-export"><Icon name="download" size="sm" /> Exportar JSON</button>
          <button className="qpe-btn" onClick={() => fileRef.current?.click()} data-testid="qp-import"><Icon name="upload" size="sm" /> Importar JSON</button>
          <input ref={fileRef} type="file" accept="application/json,.json" style={{ display: 'none' }} onChange={importFile} data-testid="qp-import-file" />
          <span className="st-row-desc" style={{ alignSelf: 'center' }} aria-live="polite">{saved}</span>
        </div>
        {cards.length === 0 && <div className="st-row-desc">Nenhum prompt. Toque em “Novo” ou importe um JSON.</div>}
        {cards.map((c, i) => {
          const open = openId === c.id
          return (
            <div key={c.id} data-qpe-idx={i} data-testid="qp-card"
              className={`qpe-card${c.enabled ? '' : ' off'}${drag?.from === i ? ' dragging' : ''}${drag && drag.over === i && drag.from !== i ? ' dragover' : ''}`}>
              <div className="qpe-head">
                <span className="qpe-grip" onPointerDown={e => startDrag(e, i)} title="Arrastar para reordenar" data-testid="qp-grip"><GripVertical size={16} /></span>
                <QpIcon name={c.icon} />
                <button className="qpe-head-name" onClick={() => setOpenId(open ? null : c.id)} aria-expanded={open}>{c.name || 'Sem nome'}</button>
                <button className="qp-icon-btn" onClick={() => duplicate(c)} title="Duplicar" aria-label="Duplicar" data-testid="qp-dup"><Icon name="copy" size="sm" /></button>
                <button className="qp-icon-btn" onClick={() => remove(c)} title="Excluir" aria-label="Excluir" data-testid="qp-del"><Icon name="trash" size="sm" /></button>
                <input type="checkbox" role="switch" className="st-switch" checked={!!c.enabled} aria-label="Ativo"
                  onChange={e => patch(c.id, { enabled: e.target.checked }, true)} />
              </div>
              {open && (
                <div className="qpe-body">
                  <div className="qpe-field">
                    <label>Nome (aparece no chip)</label>
                    <input className="qpe-input" value={c.name} maxLength={80} onChange={e => patch(c.id, { name: e.target.value })} data-testid="qp-name" />
                  </div>
                  <div className="qpe-field">
                    <label>Ícone</label>
                    <div className="qpe-icons" role="listbox" aria-label="Ícone">
                      {Object.keys(QP_ICONS).map(k => (
                        <button key={k} className={`qpe-icon${c.icon === k ? ' sel' : ''}`} onClick={() => patch(c.id, { icon: k }, true)} title={k} aria-label={k} aria-selected={c.icon === k}>
                          <QpIcon name={k} />
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="qpe-field">
                    <label>Texto do prompt (markdown)
                      <button className="qpe-btn" style={{ marginLeft: 8, height: 24, padding: '0 8px', fontSize: 11 }}
                        onClick={() => setPreview(p => ({ ...p, [c.id]: !p[c.id] }))}>{preview[c.id] ? 'Editar' : 'Prévia'}</button>
                    </label>
                    {preview[c.id]
                      ? <div className="qpe-preview msg-md"><ReactMarkdown remarkPlugins={[remarkGfm]}>{c.text || '*vazio*'}</ReactMarkdown></div>
                      : <textarea className="qpe-text" value={c.text} onChange={e => patch(c.id, { text: e.target.value })} data-testid="qp-text" />}
                  </div>
                  <div className="qpe-row2">
                    <div className="qpe-field">
                      <label>Ao tocar</label>
                      <select className="qpe-select" value={c.action} onChange={e => patch(c.id, { action: e.target.value }, true)} data-testid="qp-action">
                        {ACTIONS.map(a => <option key={a.key} value={a.key}>{a.label}</option>)}
                      </select>
                    </div>
                    <div className="qpe-field">
                      <label>Aparece em</label>
                      <select className="qpe-select" value={c.devices} onChange={e => patch(c.id, { devices: e.target.value }, true)} data-testid="qp-devices">
                        {DEVICES.map(a => <option key={a.key} value={a.key}>{a.label}</option>)}
                      </select>
                    </div>
                  </div>
                  <div className="qpe-field">
                    <label>Projetos</label>
                    <select className="qpe-select" value={c.scope} onChange={e => patch(c.id, { scope: e.target.value }, true)} data-testid="qp-scope">
                      <option value="all">Todos os projetos</option>
                      <option value="projects">Só projetos escolhidos</option>
                    </select>
                    {c.scope === 'projects' && (
                      <div className="qpe-projects" style={{ marginTop: 8 }}>
                        {projects.length === 0 && <span className="st-row-desc">Nenhum projeto conhecido ainda.</span>}
                        {projects.map(p => {
                          const on = (c.projects || []).some(x => samePath(x, p.path))
                          return (
                            <label key={p.path} className="qpe-check">
                              <input type="checkbox" checked={on}
                                onChange={e => patch(c.id, { projects: e.target.checked ? [...(c.projects || []), p.path] : (c.projects || []).filter(x => !samePath(x, p.path)) }, true)} />
                              <span title={p.path}>{p.name}</span>
                            </label>
                          )
                        })}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          )
        })}
        {undo && (
          <div className="qpe-undo" role="status" data-testid="qp-undo">
            <span>“{undo.card.name}” excluído</span>
            <button className="qpe-btn" onClick={doUndo} data-testid="qp-undo-btn"><Icon name="undo" size="sm" /> Desfazer</button>
          </div>
        )}
      </Card>
    </>
  )
}
