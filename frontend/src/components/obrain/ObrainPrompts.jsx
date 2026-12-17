// P10.1 — histórico de prompts numerados do Brain (P0, P1, P1.1…). Envio direto às sessões fica para o P10.3.
import React, { useCallback, useEffect, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, copyText, PROMPT_STATUS_LABEL, fmtDate } from './obrainApi'

const STATUSES = Object.keys(PROMPT_STATUS_LABEL)

export default function ObrainPrompts({ project }) {
  const [data, setData] = useState({ prompts: [], conflicts: [], next: 'P0' })
  const [sel, setSel] = useState(null)
  const [form, setForm] = useState(null)
  const [err, setErr] = useState('')
  const [info, setInfo] = useState('')

  const load = useCallback(async () => { const r = await oGet('prompts', { project }); if (r.prompts) setData(r) }, [project])
  useEffect(() => { setSel(null); setForm(null); load() }, [load])
  const cur = data.prompts.find(p => p.code === sel)

  const create = async () => {
    const r = await oPost('prompts', { project, objective: form.objective, body: form.body, parent: form.parent || undefined })
    if (!r.ok) { setErr(r.error || 'Falhou.'); return }
    setForm(null); setErr(''); setSel(r.prompt.code); load()
  }
  const update = async (fields) => {
    const r = await oPost('prompts/update', { project, code: cur.code, rev: cur.rev, ...fields })
    if (!r.ok) setErr(r.error || 'Falhou.'); else { setErr(''); load() }
  }
  const publish = async (overwrite) => {
    const r = await oPost('prompts/publish', { project, code: cur.code, overwrite })
    if (r.ok) setInfo(`Publicado em ${r.rel}`)
    else { setInfo(''); setErr(r.error || 'Falhou.') }
    load()
  }

  return (
    <div className="ob-pane ob-prompts" data-testid="ob-prompts">
      <div className="ob-line"><h3 className="ob-h ob-grow">Prompts</h3>
        <button className="confirm-btn" onClick={() => setForm({ objective: '', body: '', parent: '' })} data-testid="ob-new-prompt"><Icon name="plus" /> Novo (próximo: {data.next})</button></div>
      {data.conflicts.length > 0 && <div className="st-msg err" role="alert" data-testid="ob-prompt-conflicts">
        Conflito de numeração com a base (outro colaborador/janela): {data.conflicts.map(c => `${c.code} (${c.kind === 'remote_only' ? 'só na base' : 'diverge'})`).join(', ')}. Novos códigos já pulam os ocupados; revise antes de publicar.</div>}
      {err && <div className="st-msg err" role="alert">{err}</div>}
      {info && <div className="st-msg ok" role="status">{info}</div>}
      {form && <div className="ob-form">
        <input className="txt" placeholder="Objetivo" value={form.objective} onChange={e => setForm({ ...form, objective: e.target.value })} data-testid="ob-p-obj" />
        <input className="txt" placeholder="Subprompt de… (ex.: P1 → P1.1; vazio = próximo nível 0)" value={form.parent} onChange={e => setForm({ ...form, parent: e.target.value.toUpperCase() })} />
        <textarea className="txt" rows={8} placeholder="Prompt completo" value={form.body} onChange={e => setForm({ ...form, body: e.target.value })} data-testid="ob-p-body" />
        <div className="ob-actions"><button className="confirm-btn ob-primary" disabled={!form.objective.trim() || !form.body.trim()} onClick={create} data-testid="ob-p-create">Criar</button>
          <button className="confirm-btn" onClick={() => setForm(null)}>Cancelar</button></div></div>}
      <div className="ob-split">
        <div className="ob-list" role="list">
          {data.prompts.length === 0 && <div className="ob-empty">Nenhum prompt. O Brain pode propor blocos que você salva aqui.</div>}
          {data.prompts.map(p => <button key={p.code} role="listitem" className={'ob-item' + (sel === p.code ? ' on' : '')} onClick={() => { setSel(p.code); setErr(''); setInfo('') }} data-testid="ob-prompt-item">
            <b>{p.code}</b> <span className="ob-grow">{p.objective}</span><span className="ob-badge ob-muted">{PROMPT_STATUS_LABEL[p.status]}</span></button>)}
        </div>
        {cur && <div className="ob-detail" data-testid="ob-prompt-detail" key={cur.code + cur.rev}>
          <div className="ob-line"><h4 className="ob-h ob-grow">{cur.code} — {cur.objective}</h4><span className="st-row-desc">{fmtDate(cur.created_at)} · rev {cur.rev}</span></div>
          <pre className="ob-pre">{cur.body}</pre>
          <div className="ob-actions">
            <button className="confirm-btn" onClick={() => copyText(cur.body)} data-testid="ob-p-copy"><Icon name="copy" /> Copiar prompt completo</button>
            <select className="txt" value={cur.status} onChange={e => update({ status: e.target.value })} aria-label="Status">{STATUSES.map(s => <option key={s} value={s}>{PROMPT_STATUS_LABEL[s]}</option>)}</select>
            <button className="confirm-btn" onClick={() => publish(false)}><Icon name="upload" /> Publicar na base</button>
          </div>
          {['dependencies', 'decisions', 'report', 'commits', 'pending'].map(f => (
            <label key={f} className="ob-field"><span className="st-row-label">{{ dependencies: 'Dependências', decisions: 'Decisões', report: 'Relatório', commits: 'Commits relacionados', pending: 'Pendências' }[f]}</span>
              <textarea className="txt" rows={f === 'report' ? 4 : 2} defaultValue={cur[f] || ''} onBlur={e => { if (e.target.value !== (cur[f] || '')) update({ [f]: e.target.value }) }} /></label>))}
          <div className="st-row-desc">Prompt enviado às sessões de execução: P10.3. Por ora, copie e cole na sessão desejada.</div>
        </div>}
      </div>
    </div>
  )
}
