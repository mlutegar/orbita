// P10.1 — conversa master do Brain (projeto ou global). O histórico é local e independe do provedor.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, copyText, fmtDate } from './obrainApi'
import BrainMarkdown from './BrainMarkdown'
import { BrainPromptCtx } from './PromptCard'
import ObrainSetup from './ObrainSetup'
import { useAttachmentDraft, DraftChips, AttachButtons, PreviousPicker, MessageAttachments, AttachmentViewer } from './ObrainAttachments'

function SourceList({ sources }) {
  const s = (sources || []).filter(x => x.type !== 'message')
  if (!s.length) return null
  return (
    <details className="ob-sources" data-testid="ob-sources">
      <summary>Origem do contexto ({s.length})</summary>
      <ul>{s.map((x, i) => <li key={i}>{x.type === 'attachment' ? <>anexo <code>{x.name}</code> <i>({x.mode === 'retrieved' ? 'trechos recuperados' : x.mode === 'vision' ? 'imagem' : x.mode === 'pdf' ? 'PDF' : 'texto'})</i></> : x.type === 'kb' ? <><code>{x.path}</code> <i>({x.scope === 'global' ? 'global' : 'projeto'})</i></> : <>memória <code>{x.id}</code> ({x.kind})</>}</li>)}</ul>
    </details>
  )
}

const newId = () => (crypto?.randomUUID ? crypto.randomUUID().replace(/-/g, '').slice(0, 24) : String(Date.now()) + Math.random().toString(36).slice(2, 10))
const upsert = (list, m) => {
  if (!m) return list
  const i = list.findIndex(x => x.id === m.id)
  if (i < 0) return [...list, m].sort((x, y) => (x.seq || 1e12) - (y.seq || 1e12))
  const c = list.slice(); c[i] = { ...c[i], ...m }; return c
}
const STATUS_NOTE = { partial: 'resposta parcial (interrompida)', cancelled: 'resposta cancelada', streaming: '' }

export default function ObrainChat({ project, projectName, engines, defaultEngine, onSaved }) {
  const [conv, setConv] = useState(null)
  const [msgs, setMsgs] = useState([])
  const [linked, setLinked] = useState(true)
  const [linkInfo, setLinkInfo] = useState(null)
  const [suggestion, setSuggestion] = useState(null)
  const [setupOpen, setSetupOpen] = useState(false)
  const [text, setText] = useState('')
  const [run, setRun] = useState(null)          // execução em andamento (vale para TODAS as janelas)
  const [session, setSession] = useState(null)
  const [engine, setEngine] = useState('')
  const [drafts, setDrafts] = useState([])
  const [proposals, setProposals] = useState([])
  const [err, setErr] = useState('')
  const [q, setQ] = useState('')
  const [hits, setHits] = useState(null)
  const end = useRef(null)
  const convRef = useRef(null)
  const textRef = useRef('')
  textRef.current = text
  const sendingRef = useRef(false)
  const epoch = useRef(0)   // cada mudança local/evento invalida respostas de consulta que já estavam em voo
  const msgsRef = useRef([])
  msgsRef.current = msgs
  const draftKey = conv ? `obrain_draft_${conv.id}` : ''
  const draft = useAttachmentDraft(conv?.id)
  const [viewer, setViewer] = useState(null)
  const [picker, setPicker] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const hasAtt = draft.ids.length > 0 || draft.reuseIds.length > 0

  const load = useCallback(async () => {
    const r = await oGet('conversation', { project })
    if (!r.ok) { setErr(r.error || 'Falha ao abrir a conversa.'); return }
    setErr(''); setConv(r.conversation); convRef.current = r.conversation.id
    setMsgs(r.messages); setLinked(r.linked); setLinkInfo(r.link || null); setSuggestion(r.suggestion || null); setSession(r.session || null); setRun(r.run || null)
    setEngine(e => e || r.conversation.engine || defaultEngine || '')
  }, [project, defaultEngine])
  useEffect(() => { setConv(null); convRef.current = null; setMsgs([]); setDrafts([]); setProposals([]); setHits(null); setQ(''); setRun(null); load() }, [load])

  // rascunho protegido: sobrevive a recarga/reconexão/troca de janela (por conversa; nunca sobrescreve o que está sendo digitado)
  useEffect(() => { if (draftKey && !textRef.current) { try { setText(localStorage.getItem(draftKey) || '') } catch { /* sem storage */ } } }, [draftKey])
  useEffect(() => { if (!draftKey) return; try { text ? localStorage.setItem(draftKey, text) : localStorage.removeItem(draftKey) } catch { /* sem storage */ } }, [text, draftKey])

  // sincroniza com o servidor (execução, mensagens novas feitas por outra janela)
  const sync = useCallback(async () => {
    const id = convRef.current; if (!id || sendingRef.current) return
    const e0 = epoch.current
    const r = await oGet('run', { conv: id, after_seq: Math.max(0, ...msgsRef.current.filter(m => typeof m.seq === 'number').map(m => m.seq)) })
    if (!r.ok || convRef.current !== id || sendingRef.current || e0 !== epoch.current) return
    setRun(r.run || null); setSession(r.session || null)
    setMsgs(cur => {
      let out = cur
      for (const m of r.messages || []) out = upsert(out, m)
      // mensagem local ainda "streaming" que o servidor já finalizou
      return out.map(m => (m.status === 'streaming' && !(r.messages || []).some(x => x.id === m.id && x.status === 'streaming') && !r.run ? { ...m, status: 'partial' } : m))
    })
    if (!r.run) { const f = await oGet('conversation', { project }); if (f.ok && convRef.current === id && e0 === epoch.current) { setMsgs(f.messages); setSession(f.session || null) } }
  }, [project])

  useEffect(() => {
    const onEv = (e) => {
      const m = e.detail || {}
      if (m.event === 'reconnected' || m.event === 'config') { load(); return }   // 'config': base associada/removida em QUALQUER janela
      if (!convRef.current || m.conv_id !== convRef.current) return
      epoch.current++
      if (m.event === 'run_start') { setRun({ id: m.run_id, status: 'running' }); setMsgs(c => upsert(upsert(c, m.user_message), m.assistant_message)); setErr('') }
      else if (m.event === 'delta') setMsgs(c => c.map(x => (x.id === m.msg_id ? { ...x, content: m.content, status: 'streaming' } : x)))
      else if (m.event === 'run_end') {
        setRun(null)
        if (m.assistant_message) setMsgs(c => upsert(c, m.assistant_message))   // sem janela em que a resposta pronta ainda aparece como "streaming"
        if (m.ok) { setDrafts(m.prompt_drafts || []); setProposals(m.memory_proposals || []); onSaved?.() }
        else if (m.code && m.code !== 'cancelled') setErr(`${m.error || 'Motor indisponível.'} A conversa foi preservada.`)
        sync()
      } else if (m.event === 'session' || m.event === 'checkpoint' || m.event === 'memory') sync()
    }
    window.addEventListener('orbita-obrain', onEv)
    return () => window.removeEventListener('orbita-obrain', onEv)
  }, [load, sync, onSaved])
  // plano B sem SSE: enquanto há execução, consulta a cada 2 s; ocioso, a cada 20 s e ao voltar o foco
  useEffect(() => {
    const t = setInterval(() => { if (document.visibilityState === 'visible') sync() }, run ? 2000 : 20000)
    const f = () => { if (document.visibilityState === 'visible') { sync(); draft.refresh() } }
    document.addEventListener('visibilitychange', f)
    return () => { clearInterval(t); document.removeEventListener('visibilitychange', f) }
  }, [run, sync, draft.refresh])
  useEffect(() => { end.current?.scrollIntoView?.({ block: 'end' }) }, [msgs.length, run])

  const busy = !!run
  const send = async (retryId) => {
    if (busy || !conv || draft.uploading || (!retryId && !text.trim() && !hasAtt)) return
    setErr('')
    const t0 = text
    const body = retryId ? { conv_id: conv.id, retry_message_id: retryId, engine, client_msg_id: newId() } : { conv_id: conv.id, text, engine, client_msg_id: newId(), attachment_ids: draft.ids, reuse_attachment_ids: draft.reuseIds }
    if (!retryId) setText('')
    epoch.current++
    setRun({ id: 'pending', status: 'running' })
    sendingRef.current = true
    const r = await oPost('send', body, 30000)
    sendingRef.current = false
    epoch.current++
    if (!r.ok) {
      setRun(null)
      if (!retryId) setText(cur => cur || t0)                 // nada foi enviado: devolve o rascunho
      setErr(r.code === 'busy' ? 'Outra janela já está aguardando uma resposta neste Brain.' : (r.error || 'Falha ao enviar.'))
      sync(); return
    }
    if (!retryId) draft.clear()
    setMsgs(c => upsert(upsert(c, r.user_message), r.assistant_message))
    setRun(r.duplicate ? null : (r.run || { id: 'pending', status: 'running' }))
    sync()
  }
  const cancel = async () => { await oPost('cancel', { conv_id: conv.id }); sync() }

  // P10.1.7: blocos orbita-prompt viram cartões; salvar é idempotente por texto (clique duplo não cria dois prompts)
  const savedByBody = useRef(new Map())
  const promptCtx = React.useMemo(() => ({
    project, canExecute: project !== 'global',
    save: async (d) => {
      if (savedByBody.current.has(d.body)) return savedByBody.current.get(d.body)
      // já salvo antes (outra montagem/janela)? reaproveita o mesmo prompt numerado em vez de criar outro
      const have = await oGet('prompts', { project })
      const same = (have.prompts || []).find(x => x.body === d.body)
      if (same) { const o = { code: same.code }; savedByBody.current.set(d.body, o); return o }
      const r = await oPost('prompts', { project, objective: d.objective, body: d.body, source_msg: undefined })
      const out = r.ok ? { code: r.prompt.code } : { error: r.error }
      if (r.ok) { savedByBody.current.set(d.body, out); onSaved?.(`${r.prompt.code} salvo em Prompts`) }
      return out
    },
  }), [project, onSaved])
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
    <BrainPromptCtx.Provider value={promptCtx}>
    <div className="ob-chat" data-testid="ob-chat">
      {!linked && project !== 'global' && (setupOpen || (suggestion && !setupOpen)
        ? <ObrainSetup project={project} projectName={projectName} suggestion={suggestion} onLater={() => { setSetupOpen(false); setSuggestion(null) }} onDone={() => { setSetupOpen(false); load() }} />
        : <div className="ob-linkbar" role="note" data-testid="ob-unlinked"><span className="st-row-desc">Este Brain ainda não tem base de conhecimento: a conversa funciona, mas sem documentos do projeto.</span>
          <button className="confirm-btn ob-primary" onClick={() => setSetupOpen(true)} data-testid="ob-associate-now"><Icon name="plus" /> Associar uma base</button></div>)}
      {!linked && project === 'global' && (setupOpen
        ? <ObrainSetup project={project} projectName={projectName} onLater={() => setSetupOpen(false)} onDone={() => { setSetupOpen(false); load() }} />
        : <div className="ob-linkbar" role="note" data-testid="ob-unlinked"><span className="st-row-desc">O Brain global ainda não tem base de conhecimento.</span>
          <button className="confirm-btn ob-primary" onClick={() => setSetupOpen(true)} data-testid="ob-associate-now"><Icon name="plus" /> Configurar base</button></div>)}
      {linked && linkInfo && <div className="ob-linkbar st-row-desc" data-testid="ob-linked"><Icon name="library" size={12} /> Base: <b>{linkInfo.base.name}</b>{project !== 'global' && <> · projeto <code>{linkInfo.project_id}</code></>}</div>}
      {session && <div className="ob-sessionbar st-row-desc" data-testid="ob-sessionbar">
        Conversa permanente · sessão Claude {session.active ? `ativa (${session.active.turns} turno${session.active.turns === 1 ? '' : 's'})` : 'será criada no próximo envio'}
        {session.lost > 0 && <> · contexto restaurado {session.lost}×</>}
        {session.needs_checkpoint && <b data-testid="ob-needs-ck"> · recomendado criar um checkpoint (aba Sessão)</b>}
      </div>}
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
            <div className={'ob-body' + (m.role === 'assistant' ? '' : ' ob-plain')} data-testid="ob-body">{m.role === 'assistant' ? <BrainMarkdown text={m.content} streaming={m.status === 'streaming'} /> : (m.attachments?.length && m.content === '(somente anexos)' ? <i className="st-row-desc">{m.attachments.length} anexo(s) enviado(s) sem texto</i> : m.content)}{m.status === 'streaming' && <span className="ob-caret" aria-hidden>▍</span>}</div>
            <MessageAttachments items={m.attachments} onOpen={setViewer} />
            {STATUS_NOTE[m.status] && <div className="st-row-desc" data-testid="ob-status-note">{STATUS_NOTE[m.status]}</div>}
            {m.role === 'assistant' && <div className="ob-actions"><button className="ob-link" onClick={() => copyText(m.content)}><Icon name="copy" size={12} /> copiar</button></div>}
            <SourceList sources={m.sources} />
          </div>
        ))}
        {busy && !msgs.some(m => m.status === 'streaming') && <div className="ob-msg ob-assistant ob-thinking" data-testid="ob-thinking">Brain pensando…</div>}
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
      {draft.err && <div className="st-msg err" role="alert" data-testid="ob-att-err">{draft.err}</div>}
      <div className={`ob-composer${dragOver ? ' ob-dragover' : ''}`} data-testid="ob-composer"
        onDragOver={e => { if (e.dataTransfer?.types?.includes('Files')) { e.preventDefault(); setDragOver(true) } }}
        onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget)) setDragOver(false) }}
        onDrop={e => { if (e.dataTransfer?.files?.length) { e.preventDefault(); draft.add(e.dataTransfer.files) } setDragOver(false) }}>
        <DraftChips draft={draft} onOpen={setViewer} />
        <textarea className="txt" rows={3} placeholder={`Mensagem para o ${projectName || 'Brain'}… (arraste ou cole imagens e arquivos)`} value={text} disabled={!conv}
          onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send() } }}
          onPaste={e => { const fs = Array.from(e.clipboardData?.files || []); if (fs.length) { e.preventDefault(); draft.add(fs) } }} data-testid="ob-input" />
        <div className="ob-actions">
          <AttachButtons draft={draft} disabled={!conv || busy} onPickPrevious={() => setPicker(true)} />
          {allowed.length > 1 && <select className="txt ob-engine" value={engine} onChange={e => setEngine(e.target.value)} aria-label="Motor" data-testid="ob-engine">
            {allowed.map(e => <option key={e.id} value={e.id}>{e.label}</option>)}</select>}
          <span className="st-row-desc ob-grow">Ctrl+Enter envia · o Brain lê anexos, mas não executa nada</span>
          {busy && <button className="confirm-btn" onClick={cancel} data-testid="ob-cancel"><Icon name="x" /> Cancelar resposta</button>}
          <button className="confirm-btn ob-primary" disabled={busy || draft.uploading || (!text.trim() && !hasAtt) || !conv} onClick={() => send()} data-testid="ob-send"><Icon name="send" /> {draft.uploading ? 'Enviando anexos…' : 'Enviar'}</button>
        </div>
      </div>
      {picker && <PreviousPicker project={project} onPick={draft.addReuse} onClose={() => setPicker(false)} />}
      {viewer && <AttachmentViewer att={viewer} onClose={() => setViewer(null)} onReuse={draft.addReuse}
        onSuggest={(t, a) => { setText(t); draft.addReuse(a) }} />}
    </div>
    </BrainPromptCtx.Provider>
  )
}
