// P10.1 — histórico de prompts numerados do Brain (P0, P1, P1.1…). P10.1.7: execução por clique + relatório de volta ao Brain.
import React, { useCallback, useEffect, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, copyText, PROMPT_STATUS_LABEL, fmtDate } from './obrainApi'
import { apiFetch } from '../../api'
import PromptCard from './PromptCard'
import { usePromptExec } from './promptExec'
import { obrainSet } from './obrainStore'

const STATUSES = Object.keys(PROMPT_STATUS_LABEL)
const RUN_LABEL = { prepared: 'preparada', opened: 'aba aberta', sent: 'enviada', failed: 'falhou', cancelled: 'cancelada' }

// Retorno do relatório (primeiro passo do P10.3): o usuário REVISA o texto; o Brain o recebe como dado a analisar, sem aprovar nem gerar o próximo prompt.
function ReportBox({ run, onDone }) {
  const [text, setText] = useState('')
  const [msg, setMsg] = useState({ k: '', t: '' })
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let alive = true
    apiFetch(`/api/history?key=${encodeURIComponent(run.tab_key)}&limit=30`).then(r => r.json()).then(d => {
      if (!alive) return
      const last = [...(d.items || [])].reverse().find(i => i.type === 'assistant' && (i.text || '').trim())
      setText(last ? last.text : '')
    }).catch(() => {})
    return () => { alive = false }
  }, [run.tab_key])
  const send = async () => {
    setBusy(true)
    const r = await oPost('prompts/exec/report', { run_id: run.id, report: text })
    setBusy(false)
    if (r.ok) { setMsg({ k: 'ok', t: 'Relatório enviado ao Brain para análise (não aprovado automaticamente).' }); onDone() } else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }
  return (
    <div className="ob-report" data-testid="ob-report">
      <label className="ob-field"><span className="st-row-label">Relatório da execução {run.code} (revise antes de enviar)</span>
        <textarea className="txt" rows={8} value={text} onChange={e => setText(e.target.value)} data-testid="ob-report-text" placeholder="Cole ou ajuste o relatório do agente de execução." /></label>
      {msg.t && <div className={'st-msg ' + msg.k} role="status" data-testid="ob-report-msg">{msg.t}</div>}
      <div className="ob-actions">
        <button className="confirm-btn ob-primary" disabled={busy || !text.trim()} onClick={send} data-testid="ob-report-send">Enviar relatório ao Brain</button>
        <button className="confirm-btn" onClick={() => copyText(text)}>Copiar relatório</button>
        {msg.k === 'ok' && <button className="confirm-btn" onClick={() => obrainSet({ tab: 'chat' })}>Ver na conversa</button>}
      </div>
    </div>
  )
}

export default function ObrainPrompts({ project }) {
  const execApi = usePromptExec()
  const [runs, setRuns] = useState([])
  const [editing, setEditing] = useState(null)
  const [reporting, setReporting] = useState(null)
  const [data, setData] = useState({ prompts: [], conflicts: [], next: 'P0' })
  const [sel, setSel] = useState(null)
  const [form, setForm] = useState(null)
  const [err, setErr] = useState('')
  const [info, setInfo] = useState('')
  const [editing_text, setEditingText] = useState('')

  const load = useCallback(async () => { const r = await oGet('prompts', { project }); if (r.prompts) setData(r) }, [project])
  useEffect(() => { setSel(null); setForm(null); setEditing(null); setReporting(null); load() }, [load])
  const loadRuns = useCallback(async () => { const r = await oGet('prompts/runs', { project }); if (r.ok) setRuns(r.runs || []) }, [project])
  useEffect(() => { loadRuns() }, [loadRuns, data.prompts.length])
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
          {editing === cur.code
            ? <div className="ob-form"><textarea className="txt ob-exec-ta" rows={14} value={editing_text} onChange={e => setEditingText(e.target.value)} data-testid="ob-p-edit-text" />
              <div className="ob-actions"><button className="confirm-btn ob-primary" onClick={async () => { await update({ body: editing_text }); setEditing(null) }} data-testid="ob-p-edit-save">Salvar</button>
                <button className="confirm-btn" onClick={() => setEditing(null)}>Cancelar</button></div></div>
            : <PromptCard project={project} code={cur.code} title={cur.objective} text={cur.body} status={cur.status} sourceMsg={cur.source_msg}
              runs={runs.filter(r => r.code === cur.code)} onChanged={() => { load(); loadRuns() }}
              onEdit={() => { setEditingText(cur.body); setEditing(cur.code) }} canExecute={project !== 'global'} />}
          {runs.filter(r => r.code === cur.code).length > 0 && <div className="ob-runs" data-testid="ob-runs"><b>Execuções</b>
            {runs.filter(r => r.code === cur.code).map(r => <div key={r.id} className="ob-line ob-run" data-testid="ob-run">
              <span>Tentativa {r.attempt} · {RUN_LABEL[r.state] || r.state} · {fmtDate(r.created_at)}</span>
              {r.tab_key && <button className="ob-link" onClick={() => execApi.openTab(r.tab_key)}>Abrir aba</button>}
              {r.state === 'sent' && <button className="ob-link" onClick={() => setReporting(reporting === r.id ? null : r.id)} data-testid="ob-run-report">Enviar relatório ao Brain</button>}
              {r.report_sent_at && <span className="ob-badge ob-muted">relatório enviado</span>}
            </div>)}
            {reporting && runs.find(r => r.id === reporting) && <ReportBox run={runs.find(r => r.id === reporting)} onDone={loadRuns} />}</div>}
          <div className="ob-actions">
            <select className="txt" value={cur.status} onChange={e => update({ status: e.target.value })} aria-label="Status">{STATUSES.map(s => <option key={s} value={s}>{PROMPT_STATUS_LABEL[s]}</option>)}</select>
            <button className="confirm-btn" onClick={() => publish(false)}><Icon name="upload" /> Publicar na base</button>
          </div>
          {['dependencies', 'decisions', 'report', 'commits', 'pending'].map(f => (
            <label key={f} className="ob-field"><span className="st-row-label">{{ dependencies: 'Dependências', decisions: 'Decisões', report: 'Relatório', commits: 'Commits relacionados', pending: 'Pendências' }[f]}</span>
              <textarea className="txt" rows={f === 'report' ? 4 : 2} defaultValue={cur[f] || ''} onBlur={e => { if (e.target.value !== (cur[f] || '')) update({ [f]: e.target.value }) }} /></label>))}
          <div className="st-row-desc">&ldquo;Executar no Claude Code&rdquo; abre uma aba nomeada {cur.code} neste projeto e envia o texto completo. A orquestração autônoma de vários agentes é o P10.3.</div>
        </div>}
      </div>
    </div>
  )
}
