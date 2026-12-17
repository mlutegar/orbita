// P10.1 — conversa master do Brain (projeto ou global). O histórico é local e independe do provedor.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, copyText, fmtDate } from './obrainApi'

function SourceList({ sources }) {
  const s = (sources || []).filter(x => x.type !== 'message')
  if (!s.length) return null
  return (
    <details className="ob-sources" data-testid="ob-sources">
      <summary>Origem do contexto ({s.length})</summary>
      <ul>{s.map((x, i) => <li key={i}>{x.type === 'kb' ? <><code>{x.path}</code> <i>({x.scope === 'global' ? 'global' : 'projeto'})</i></> : <>memória <code>{x.id}</code> ({x.kind})</>}</li>)}</ul>
    </details>
  )
}

export default function ObrainChat({ project, projectName, engines, defaultEngine, onSaved }) {
  const [conv, setConv] = useState(null)
  const [msgs, setMsgs] = useState([])
  const [linked, setLinked] = useState(true)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [engine, setEngine] = useState('')
  const [drafts, setDrafts] = useState([])
  const [proposals, setProposals] = useState([])
  const [err, setErr] = useState('')
  const [q, setQ] = useState('')
  const [hits, setHits] = useState(null)
  const end = useRef(null)

  const load = useCallback(async () => {
    const r = await oGet('conversation', { project })
    if (!r.ok) { setErr(r.error || 'Falha ao abrir a conversa.'); return }
    setErr(''); setConv(r.conversation); setMsgs(r.messages); setLinked(r.linked); setEngine(e => e || r.conversation.engine || defaultEngine || '')
  }, [project, defaultEngine])
  useEffect(() => { setConv(null); setMsgs([]); setDrafts([]); setProposals([]); setHits(null); setQ(''); load() }, [load])
  // outra janela pode ter escrito: relê ao voltar o foco
  useEffect(() => { const f = () => { if (document.visibilityState === 'visible') load() }; document.addEventListener('visibilitychange', f); return () => document.removeEventListener('visibilitychange', f) }, [load])
  useEffect(() => { end.current?.scrollIntoView?.({ block: 'end' }) }, [msgs.length])

  const send = async (retryId) => {
    if (busy || !conv || (!retryId && !text.trim())) return
    setBusy(true); setErr('')
    const body = retryId ? { conv_id: conv.id, retry_message_id: retryId, engine } : { conv_id: conv.id, text, engine }
    const t0 = text
    if (!retryId) setMsgs(m => [...m, { id: 'tmp', role: 'user', content: text, created_at: Date.now() / 1000, pending: true }])
    if (!retryId) setText('')
    const r = await oPost('send', body, 200000)
    setBusy(false)
    if (!r.ok && !r.user_message) { setErr(r.error || 'Falha ao enviar.'); setText(t0); setMsgs(m => m.filter(x => x.id !== 'tmp')); return }
    const fresh = await oGet('conversation', { project })
    if (fresh.ok) setMsgs(fresh.messages)
    if (r.ok) { setDrafts(r.prompt_drafts || []); setProposals(r.memory_proposals || []); onSaved?.() }
    else setErr(`${r.error || 'Motor indisponível.'} A conversa foi preservada.`)
  }

  const saveDraft = async (d) => {
    const r = await oPost('prompts', { project, objective: d.objective, body: d.body })
    if (r.ok) { setDrafts(x => x.filter(y => y !== d)); onSaved?.(`${r.prompt.code} salvo em Prompts`) } else setErr(r.error || 'Falhou.')
  }
  const decide = async (item, status) => {
    const r = await oPost('memory/update', { id: item.id, status })
    if (r.ok) { setProposals(x => x.filter(y => y.id !== item.id)); onSaved?.() }
  }
  const search = async () => { if (!q.trim()) { setHits(null); return } const r = await oGet('search', { q, project }); setHits(r.results || []) }

  const allowed = (engines || []).filter(e => e.allowed)
  const lastErrUser = [...msgs].reverse().find(m => m.role === 'system' && m.status === 'error')
  const retryTarget = lastErrUser && [...msgs].reverse().find(m => m.role === 'user' && m.seq < lastErrUser.seq)

  return (
    <div className="ob-chat" data-testid="ob-chat">
      {!linked && <div className="st-msg err" role="note" data-testid="ob-unlinked">Este Brain ainda não tem base de conhecimento associada. A conversa funciona, mas sem conhecimento recuperado. Configure em Configurações → Órbita Brain.</div>}
      <div className="ob-searchbar">
        <input className="txt" placeholder="Pesquisar neste Brain…" value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && search()} data-testid="ob-search" />
        <button className="confirm-btn" onClick={search} aria-label="Pesquisar"><Icon name="search" /></button>
        <a className="confirm-btn" href={`/api/obrain/export?format=md&project=${encodeURIComponent(project)}`} download title="Exportar esta conversa"><Icon name="download" /></a>
      </div>
      {hits && <div className="ob-hits" data-testid="ob-hits">
        {hits.length === 0 ? <div className="st-row-desc">Nada encontrado.</div> : hits.map(h => <div key={h.type + h.id} className="ob-hit"><b>{h.type === 'prompt' ? h.code : h.type}</b> {h.snippet}</div>)}
        <button className="ob-link" onClick={() => setHits(null)}>fechar resultados</button></div>}
      <div className="ob-msgs" role="log" aria-live="polite">
        {msgs.length === 0 && <div className="ob-empty">Comece descrevendo a demanda. O Brain planeja, gera prompts numerados e registra decisões — não executa comandos nem altera código.</div>}
        {msgs.map(m => (
          <div key={m.id} className={`ob-msg ob-${m.role}${m.status === 'error' ? ' ob-errmsg' : ''}`} data-testid={`ob-msg-${m.role}`}>
            <div className="ob-meta">{m.role === 'user' ? 'Você' : m.role === 'assistant' ? `Brain${m.engine ? ' · ' + m.engine : ''}` : 'Sistema'} · {fmtDate(m.created_at)}</div>
            <div className="ob-body">{m.content}</div>
            {m.role === 'assistant' && <div className="ob-actions"><button className="ob-link" onClick={() => copyText(m.content)}><Icon name="copy" size={12} /> copiar</button></div>}
            <SourceList sources={m.sources} />
          </div>
        ))}
        {busy && <div className="ob-msg ob-assistant ob-thinking" data-testid="ob-thinking">Brain pensando…</div>}
        <div ref={end} />
      </div>
      {retryTarget && !busy && <div className="ob-actions"><button className="confirm-btn" onClick={() => send(retryTarget.id)} data-testid="ob-retry"><Icon name="refresh" /> Tentar de novo</button>
        {allowed.length > 1 && <span className="st-row-desc">ou escolha outro motor autorizado abaixo</span>}</div>}
      {proposals.length > 0 && <div className="ob-proposals" data-testid="ob-proposals"><b>Memória proposta pelo Brain (revise):</b>
        {proposals.map(p => <div key={p.id} className="ob-prop"><span className="ob-badge ob-muted">{p.kind}</span> {p.text}
          <button className="ob-link" onClick={() => decide(p, 'active')}>aceitar</button><button className="ob-link" onClick={() => decide(p, 'rejected')}>rejeitar</button></div>)}</div>}
      {drafts.length > 0 && <div className="ob-proposals" data-testid="ob-drafts"><b>Prompts propostos:</b>
        {drafts.map((d, i) => <div key={i} className="ob-prop">{d.objective}<button className="ob-link" onClick={() => saveDraft(d)} data-testid="ob-save-draft">salvar como prompt numerado</button><button className="ob-link" onClick={() => copyText(d.body)}>copiar</button></div>)}</div>}
      {err && <div className="st-msg err" role="alert" data-testid="ob-err">{err}</div>}
      <div className="ob-composer">
        <textarea className="txt" rows={3} placeholder={`Mensagem para o ${projectName || 'Brain'}…`} value={text} disabled={!conv}
          onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send() } }} data-testid="ob-input" />
        <div className="ob-actions">
          {allowed.length > 1 && <select className="txt ob-engine" value={engine} onChange={e => setEngine(e.target.value)} aria-label="Motor" data-testid="ob-engine">
            {allowed.map(e => <option key={e.id} value={e.id}>{e.label}</option>)}</select>}
          <span className="st-row-desc ob-grow">Ctrl+Enter envia · só texto: o Brain não executa nada</span>
          <button className="confirm-btn ob-primary" disabled={busy || !text.trim() || !conv} onClick={() => send()} data-testid="ob-send"><Icon name="send" /> Enviar</button>
        </div>
      </div>
    </div>
  )
}
