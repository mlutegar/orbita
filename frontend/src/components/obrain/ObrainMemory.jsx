// P10.1 — memória estruturada: decisões, pendências e demais itens (fato, hipótese, plano, resultado).
import React, { useCallback, useEffect, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, KIND_LABEL, STATUS_LABEL, fmtDate } from './obrainApi'

export default function ObrainMemory({ project, kinds, title, defaultKind }) {
  const [items, setItems] = useState([])
  const [text, setText] = useState('')
  const [kind, setKind] = useState(defaultKind || kinds[0])
  const [edit, setEdit] = useState(null)
  const [err, setErr] = useState('')

  const load = useCallback(async () => {
    const r = await oGet('memory', { project })
    setItems((r.items || []).filter(i => kinds.includes(i.kind)))
  }, [project, kinds])
  useEffect(() => { load() }, [load])

  const call = async (path, body) => { setErr(''); const r = await oPost(path, body); if (!r.ok) setErr(r.error || 'Falhou.'); else await load(); return r }
  const add = async () => { if (!text.trim()) return; const r = await call('memory', { project, kind, text }); if (r.ok) setText('') }
  const proposed = items.filter(i => i.status === 'proposed')   // só o que exige confirmação (sensível/comercial); o resto é automático
  const rest = items.filter(i => i.status !== 'proposed' && i.status !== 'rejected')

  const Row = ({ it }) => (
    <div className={`ob-mem ob-k-${it.kind} ob-s-${it.status}`} data-testid="ob-mem">
      <div className="ob-meta"><span className="ob-badge ob-muted">{KIND_LABEL[it.kind]}</span> {STATUS_LABEL[it.status]}{it.origin === 'auto' ? ' · registrado automaticamente' : ''} · {fmtDate(it.updated_at)}</div>
      {edit?.id === it.id
        ? <><textarea className="txt" rows={3} value={edit.text} onChange={e => setEdit({ ...edit, text: e.target.value })} />
          <div className="ob-actions"><button className="confirm-btn" onClick={async () => { const r = await call('memory/update', { id: it.id, text: edit.text }); if (r.ok) setEdit(null) }}>Salvar</button>
            <button className="confirm-btn" onClick={() => setEdit(null)}>Cancelar</button></div></>
        : <div className="ob-body">{it.text}</div>}
      <div className="ob-actions">
        {it.status === 'proposed' && <><button className="ob-link" onClick={() => call('memory/update', { id: it.id, status: 'active' })}>aceitar</button>
          <button className="ob-link" onClick={() => call('memory/update', { id: it.id, status: 'rejected' })}>rejeitar</button></>}
        {it.kind === 'hypothesis' && it.status !== 'proposed' && <button className="ob-link" data-testid="ob-confirm-fact"
          onClick={() => { if (window.confirm('Confirmar esta hipótese como FATO? Faça isso só com evidência.')) call('memory/update', { id: it.id, kind: 'fact', confirm_fact: true }) }}>confirmar como fato</button>}
        {it.kind === 'pending' && it.status === 'active' && <button className="ob-link" onClick={() => call('memory/update', { id: it.id, status: 'done' })}>concluir</button>}
        {it.status === 'done' && <button className="ob-link" onClick={() => call('memory/update', { id: it.id, status: 'active' })}>reabrir</button>}
        <button className="ob-link" onClick={() => setEdit({ id: it.id, text: it.text })}><Icon name="edit" size={12} /> corrigir</button>
        <button className="ob-link" onClick={() => { if (window.confirm('Excluir este item?')) call('memory/delete', { id: it.id }) }}><Icon name="trash" size={12} /> excluir</button>
      </div>
    </div>
  )

  return (
    <div className="ob-pane" data-testid="ob-memory">
      <h3 className="ob-h">{title}</h3>
      <div className="ob-composer">
        {kinds.length > 1 && <select className="txt" value={kind} onChange={e => setKind(e.target.value)} aria-label="Tipo">{kinds.map(k => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}</select>}
        <input className="txt" placeholder={`Adicionar ${KIND_LABEL[kind].toLowerCase()}…`} value={text} onChange={e => setText(e.target.value)} onKeyDown={e => e.key === 'Enter' && add()} data-testid="ob-mem-input" />
        <button className="confirm-btn" onClick={add} disabled={!text.trim()} data-testid="ob-mem-add"><Icon name="plus" /> Adicionar</button>
      </div>
      {err && <div className="st-msg err" role="alert">{err}</div>}
      {proposed.length > 0 && <><div className="st-row-label">Aguardando sua confirmação (informação sensível ou compartilhável)</div>{proposed.map(i => <Row key={i.id} it={i} />)}</>}
      {rest.length === 0 && proposed.length === 0 && <div className="ob-empty">Nada registrado ainda.</div>}
      {rest.map(i => <Row key={i.id} it={i} />)}
    </div>
  )
}
