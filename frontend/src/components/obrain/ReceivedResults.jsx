// P10.1.35 — "Resultado recebido" SEM vínculo com uma execução: enviado de uma aba técnica ao Brain do projeto, com a origem (aba, pasta, data).
// Nada é analisado sozinho: "Analisar com o Brain" é uma confirmação explícita (uma interação do Brain). Texto = dado não confiável (renderizado escapado).
import React, { useCallback, useEffect, useState } from 'react'
import { oGet, oPost, copyText, fmtDate } from './obrainApi'
import BrainMarkdown from './BrainMarkdown'
import { RECEIVED_STATE } from './brainSendStore'

const OPEN = ['received', 'forwarding', 'forwarded', 'analysis_failed', 'analysis_cancelled', 'analysis_uncertain']

function Card({ it, onChange }) {
  const [show, setShow] = useState(false)
  const [full, setFull] = useState(null)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const view = async () => {
    const next = !show
    setShow(next)
    if (next && !full) { const r = await oGet('received/get', { id: it.id }); if (r.ok) setFull(r.item); else setMsg({ k: 'err', t: r.error || 'Não foi possível carregar.' }) }
  }
  const analyze = async () => {
    setBusy(true); setMsg(null)
    const r = await oPost('received/analyze', { id: it.id, confirm: it.state === 'analyzed' || it.state === 'analysis_uncertain' }, 60000)
    setBusy(false)
    if (r.ok) { setMsg({ k: 'ok', t: r.duplicate ? 'Já está sendo analisado.' : 'Enviado ao Brain para análise (não é aprovação da entrega).' }); onChange() } else setMsg({ k: 'err', t: r.error || 'Falhou.' })
  }
  const dismiss = async () => { const r = await oPost('received/dismiss', { id: it.id }); if (r.ok) onChange(); else setMsg({ k: 'err', t: r.error || 'Falhou.' }) }
  const st = it.state
  const canAnalyze = ['received', 'analysis_failed', 'analysis_cancelled', 'analysis_uncertain', 'analyzed'].includes(st)
  return (
    <div className="ob-rr" data-testid="ob-rr" data-state={st} data-id={it.id}>
      <div className="ob-xrephead">
        <b>{it.complete ? 'Resultado recebido' : 'Resultado parcial recebido'} — {it.tab_name || 'aba técnica'}</b>
        <span className={'ob-badge ' + (st === 'analyzed' ? 'ob-ok' : st === 'received' || st.startsWith('analysis_') ? 'ob-warn' : 'ob-muted')} data-testid="ob-rr-state">{RECEIVED_STATE[st] || st}</span>
        {!it.complete && <span className="ob-badge ob-warn">parcial</span>}
        {it.redacted ? <span className="ob-badge ob-muted" title="Segredos foram redigidos antes do envio">segredos redigidos</span> : null}
      </div>
      <div className="ob-rr-meta" data-testid="ob-rr-origin">Origem: aba “{it.tab_name || '—'}”{it.cwd ? ` · pasta ${it.cwd.replace(/[\\/]+$/, '').split(/[\\/]/).pop()}` : ''} · enviado em {fmtDate(it.created_at)} · sem vínculo com uma execução · {it.chars.toLocaleString('pt-BR')} caracteres</div>
      {st === 'received' && <div className="st-row-desc">Guardado no Brain. Nada foi analisado: confirme para o Brain ler este resultado (uma interação). Confirmar não aprova a entrega e nenhum prompt é executado.</div>}
      {st === 'forwarded' && <div className="st-row-desc" role="status">Analisando — a resposta do Brain aparece na conversa.</div>}
      {(st === 'analysis_failed' || st === 'analysis_cancelled' || st === 'analysis_uncertain') && <div className="st-row-desc" role="status">{it.analysis_error || 'A análise não terminou.'} O resultado continua guardado.</div>}
      {show && <div className="ob-rr-md" data-testid="ob-rr-view">{full ? <BrainMarkdown text={full.text} /> : 'Carregando…'}</div>}
      {msg && <div className={'st-msg ' + msg.k} role="status">{msg.t}</div>}
      <div className="ob-actions ob-xactions">
        <button className="confirm-btn ob-xbtn" onClick={view} aria-expanded={show} data-testid="ob-rr-view-btn">{show ? 'Ocultar' : 'Ver resultado'}</button>
        {canAnalyze && <button className={'confirm-btn ob-xbtn' + (st === 'received' ? ' ob-primary' : '')} disabled={busy} onClick={analyze} data-testid="ob-rr-analyze">{st === 'analyzed' ? 'Analisar de novo' : st === 'received' ? 'Analisar com o Brain' : 'Tentar analisar novamente'}</button>}
        <button className="confirm-btn ob-xbtn" onClick={async () => { const r = full || (await oGet('received/get', { id: it.id })).item; if (r) copyText(r.text) }} data-testid="ob-rr-copy">Copiar</button>
        {st !== 'forwarding' && st !== 'forwarded' && <button className="confirm-btn ob-xbtn" onClick={dismiss} data-testid="ob-rr-dismiss">Dispensar</button>}
      </div>
    </div>
  )
}

export default function ReceivedResults({ project }) {
  const [items, setItems] = useState([])
  const load = useCallback(() => { oGet('received', { project }).then(r => { if (r.ok) setItems(r.items || []) }).catch(() => {}) }, [project])
  useEffect(() => { load() }, [load])
  useEffect(() => {
    const f = (e) => { const m = e.detail || {}; if (m.event === 'received_update' || m.event === 'reconnected') load() }
    window.addEventListener('orbita-obrain', f)
    return () => window.removeEventListener('orbita-obrain', f)
  }, [load])
  if (!items.length) return null
  const open = items.filter(i => OPEN.includes(i.state))
  const done = items.filter(i => i.state === 'analyzed')
  return (
    <div className="ob-rr-list" data-testid="ob-rr-list">
      {open.map(i => <Card key={i.id} it={i} onChange={load} />)}
      {done.length > 0 && <details className="ob-rr-done"><summary>{done.length} resultado(s) recebido(s) já analisado(s)</summary>{done.map(i => <Card key={i.id} it={i} onChange={load} />)}</details>}
    </div>
  )
}
