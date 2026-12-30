// P10.1 — conversa master do Brain (projeto ou global). O histórico é local e independe do provedor.
import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import Icon from '../Icon'
import { oGet, oPost, copyText, fmtDate, fmtFriendly, fmtFull, GLOBAL } from './obrainApi'
import OrbitaIcon from '../OrbitaIcon'
import BrainMarkdown, { AttachRefCtx } from './BrainMarkdown'
import { SaveAsMessage } from './MensagemCard'
import { BrainPromptCtx, PendingResults } from './PromptCard'
import ReceivedResults from './ReceivedResults'
import { KIND_LABEL } from './obrainApi'
import ObrainSetup from './ObrainSetup'
import PendingStrip from './PendingStrip'
import { RestartSuggestion, DiagnosticButton } from './SessionRestart'
import { obrainSet, useObrain } from './obrainStore'
import TtsButton from '../TtsButton'
import { useVoiceInput, VoiceButton, VoiceStrip } from './ObrainVoice'
import { isAudioDrop } from '../../utils/voiceUtil'
import { useAttachmentDraft, DraftChips, AttachButtons, PreviousPicker, MessageAttachments, AttachmentViewer } from './ObrainAttachments'

const FILE_STATUS = { lido: 'lido', listado: 'listado', encontrado: 'encontrado', nao_encontrado: 'não encontrado', bloqueado: 'bloqueado', limitado: 'limitado', ambiguo: 'ambíguo', erro: 'erro' }

const shownSources = (sources) => (sources || []).filter(x => x.type !== 'message')
const shownMemory = (items) => (items || []).filter(i => i.status !== 'rejected' && i.kind !== 'activity')
function SourceList({ sources }) {
  const s = shownSources(sources)
  if (!s.length) return null
  return (
    <details className="ob-sources" data-testid="ob-sources">
      <summary className="ob-act">Origem do contexto ({s.length}) <Icon name="chevron-down" size={14} /></summary>
      <ul>{s.map((x, i) => <li key={i}>{x.type === 'attachment' ? <>anexo <code>{x.name}</code> <i>({x.mode === 'retrieved' ? 'trechos recuperados' : x.mode === 'vision' ? 'imagem' : x.mode === 'pdf' ? 'PDF' : 'texto'})</i></> : x.type === 'kb' ? <><code>{x.path}</code> <i>({x.scope === 'global' ? 'global' : 'projeto'})</i></> : x.type === 'file' ? <><code>{x.path || '—'}</code> <i>({[x.origin === 'outro_projeto' ? `Brain de ${x.project}` : x.root, x.lines && `linhas ${x.lines}`, FILE_STATUS[x.status] || x.status].filter(Boolean).join(' · ')})</i></> : <>memória <code>{x.id}</code> ({x.kind})</>}</li>)}</ul>
    </details>
  )
}

// P10.1.10: indicação discreta de memória atualizada (sem cartões). Itens sensíveis aguardam confirmação inline; o resto já está registrado.
function MemoryNote({ items, onConfirm }) {
  const list = shownMemory(items)
  if (!list.length) return null
  const pending = list.filter(i => i.status === 'proposed')
  return (
    <details className="ob-memnote" data-testid="ob-memnote">
      <summary className="ob-act"><Icon name="check" size={14} /> Memória atualizada · {list.length - pending.length} registro{list.length - pending.length === 1 ? '' : 's'}{pending.length > 0 && <b> · {pending.length} aguardando confirmação</b>}</summary>
      <ul>{list.map(i => <li key={i.id}><span className="ob-badge ob-muted">{KIND_LABEL[i.kind] || i.kind}</span> {i.text}
        {i.status === 'proposed' && <> <button className="ob-link" onClick={() => onConfirm(i, true)} data-testid="ob-mem-confirm">confirmar</button> <button className="ob-link" onClick={() => onConfirm(i, false)}>descartar</button></>}</li>)}</ul>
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
  const [consulta, setConsulta] = useState('')    // P10.1.11: etapa discreta de consulta a arquivos/outro Brain
  const [run, setRun] = useState(null)          // execução em andamento (vale para TODAS as janelas)
  const [session, setSession] = useState(null)
  const [engine, setEngine] = useState('')
  const [err, setErr] = useState('')
  const [q, setQ] = useState('')
  const [hits, setHits] = useState(null)
  const scroller = useRef(null)
  const stick = useRef(true)      // P10.1.11.1: só acompanha o final se o usuário já estava perto dele
  const [away, setAway] = useState(false)
  const taRef = useRef(null)
  const [searchOpen, setSearchOpen] = useState(false)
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
  const voice = useVoiceInput({ convId: conv?.id || null, textRef, setText, taRef })
  const hasAtt = draft.ids.length > 0 || draft.reuseIds.length > 0

  const load = useCallback(async () => {
    const r = await oGet('conversation', { project })
    if (!r.ok) { setErr(r.error || 'Falha ao abrir a conversa.'); return }
    setErr(''); setConv(r.conversation); convRef.current = r.conversation.id
    setMsgs(r.messages); setLinked(r.linked); setLinkInfo(r.link || null); setSuggestion(r.suggestion || null); setSession(r.session || null); setRun(r.run || null)
    setEngine(e => e || r.conversation.engine || defaultEngine || '')
  }, [project, defaultEngine])
  useEffect(() => { setConv(null); convRef.current = null; setMsgs([]); setHits(null); setQ(''); setRun(null); load() }, [load])

  // rascunho protegido: sobrevive a recarga/reconexão/troca de janela (por conversa; nunca sobrescreve o que está sendo digitado)
  useEffect(() => { if (draftKey && !textRef.current) { try { setText(localStorage.getItem(draftKey) || '') } catch { /* sem storage */ } } }, [draftKey])
  // P10.1.27.3: "Analisar com o Brain" só PREENCHE o campo de texto; o envio ao modelo continua sendo uma ação explícita do usuário
  const { prefill } = useObrain()
  useEffect(() => { if (prefill && conv?.id) { setText(prefill); obrainSet({ prefill: '' }); setTimeout(() => taRef.current?.focus(), 50) } }, [prefill, conv?.id])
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
      else if (m.event === 'consulta') { if (!m.auto) setConsulta(m.stage === 'start' ? m.label : 'Analisando as fontes consultadas') }
      else if (m.event === 'delta') { setConsulta(''); setMsgs(c => c.map(x => (x.id === m.msg_id ? { ...x, content: m.content, status: 'streaming' } : x))) }
      else if (m.event === 'run_end') {
        setRun(null); setConsulta('')
        if (m.assistant_message) setMsgs(c => upsert(c, m.assistant_message))   // sem janela em que a resposta pronta ainda aparece como "streaming"
        if (m.ok) onSaved?.(m.prompts_registered?.length ? `${m.prompts_registered.map(p => p.code).join(', ')} registrado${m.prompts_registered.length > 1 ? 's' : ''} em Prompts` : undefined)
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
  // rolagem: abre no final; durante a resposta acompanha só se o usuário está perto do final; senão oferece "ir ao final"
  const toBottom = useCallback((smooth) => { const el = scroller.current; if (!el) return; el.scrollTo ? el.scrollTo({ top: el.scrollHeight, behavior: smooth ? 'smooth' : 'auto' }) : (el.scrollTop = el.scrollHeight); stick.current = true; setAway(false) }, [])
  const onScroll = useCallback(() => { const el = scroller.current; if (!el) return; const near = el.scrollHeight - el.scrollTop - el.clientHeight < 80; stick.current = near; setAway(a => (a === !near ? a : !near)) }, [])
  useEffect(() => { stick.current = true; setAway(false) }, [conv?.id])
  // P10.1.41: rola só o histórico (nunca o documento) até o bloco do prompt; false = bloco não carregado nesta conversa
  const goToPrompt = useCallback((code) => {
    const el = scroller.current
    const node = el && [...el.querySelectorAll(`[data-testid=ob-pdraft][data-code="${code}"]`)].pop()
    if (!node) return false
    stick.current = false; setAway(true)
    el.scrollTop += node.getBoundingClientRect().top - el.getBoundingClientRect().top - 8
    return true
  }, [])
  // P10.1.46: mesmo salto para o cartão de continuidade, com destaque passageiro
  const goToCard = useCallback((origin) => {
    const el = scroller.current
    const node = el?.querySelector(`[data-testid=ob-fu][data-origin="${origin}"]`)
    if (!node) return
    stick.current = false; setAway(true)
    el.scrollTop += node.getBoundingClientRect().top - el.getBoundingClientRect().top - 8
    node.classList.add('ob-flash'); setTimeout(() => node.classList.remove('ob-flash'), 2000)
  }, [])
  const lastContent = msgs.length ? `${msgs[msgs.length - 1].id}:${(msgs[msgs.length - 1].content || '').length}:${msgs[msgs.length - 1].status || ''}` : ''
  useLayoutEffect(() => { if (stick.current) toBottom(false); else setAway(true) }, [lastContent, msgs.length, run, consulta, toBottom])
  // mudança de tamanho do histórico/teclado/orientação com o usuário no final: mantém o final visível
  useEffect(() => {
    const el = scroller.current; if (!el || typeof ResizeObserver === 'undefined') return undefined
    const ro = new ResizeObserver(() => { if (stick.current) { el.scrollTop = el.scrollHeight } })
    ro.observe(el); if (el.firstElementChild) ro.observe(el.firstElementChild)
    return () => ro.disconnect()
  }, [conv?.id])
  // campo de texto cresce até um limite (depois rola por dentro)
  useLayoutEffect(() => { const t = taRef.current; if (!t) return; t.style.height = 'auto'; t.style.height = `${Math.min(t.scrollHeight, Math.round((window.visualViewport?.height || window.innerHeight) * 0.3), 220)}px` }, [text, conv?.id])

  const busy = !!run
  const send = async (retryId) => {
    if (busy || !conv || draft.uploading || (!retryId && !text.trim() && !hasAtt)) return
    setErr('')
    stick.current = true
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

  // P10.1.10: os blocos orbita-prompt já chegam registrados pelo servidor (código/título/estado em m.prompt_refs); aqui só se executa, com clique.
  const promptCtx = React.useMemo(() => ({ project, canExecute: project !== 'global' }), [project])
  // anexos conhecidos da conversa: troca [anexo:ID] pelo nome do arquivo e abre o visualizador ao clicar
  const attMap = React.useMemo(() => { const o = {}; for (const m of msgs) for (const a of m.attachments || []) o[a.id] = a; return o }, [msgs])
  const openAttRef = useCallback(async (id) => {
    if (attMap[id]) { setViewer(attMap[id]); return }
    const r = await oGet('attachments/info', { id })
    if (r.ok && r.attachment) setViewer(r.attachment); else setErr('Este anexo não está mais disponível.')
  }, [attMap])
  const attCtx = React.useMemo(() => ({ byId: attMap, open: openAttRef }), [attMap, openAttRef])
  const confirmMem = async (item, ok) => {
    const r = await oPost('memory/update', { id: item.id, status: ok ? 'active' : 'rejected' })
    if (r.ok) { sync(); onSaved?.() }
  }
  const search = async () => { if (!q.trim()) { setHits(null); return } const r = await oGet('search', { q, project }); setHits(r.results || []) }

  const allowed = (engines || []).filter(e => e.allowed)
  const lastErrUser = [...msgs].reverse().find(m => m.role === 'system' && m.status === 'error')
  const retryTarget = lastErrUser && [...msgs].reverse().find(m => m.role === 'user' && m.seq < lastErrUser.seq)

  return (
    <BrainPromptCtx.Provider value={promptCtx}>
    <AttachRefCtx.Provider value={attCtx}>
    <div className="ob-chat" data-testid="ob-chat">
      {project !== GLOBAL && <PendingStrip key={project} project={project} onGoTo={goToPrompt} onGoToCard={goToCard} />}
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
      <RestartSuggestion conv={conv} session={session} onDone={load} />
      <div className="ob-searchrow">
        <button type="button" className="ob-iconbtn" onClick={() => setSearchOpen(o => !o)} aria-expanded={searchOpen} aria-label="Pesquisar neste Brain" title="Pesquisar neste Brain" data-testid="ob-search-toggle"><Icon name="search" size={14} /></button>
        <a className="ob-iconbtn" href={`/api/obrain/export?format=md&project=${encodeURIComponent(project)}`} download title="Exportar esta conversa" aria-label="Exportar esta conversa"><Icon name="download" size={14} /></a>
      </div>
      {searchOpen && <div className="ob-searchbar">
        <input className="txt" placeholder="Pesquisar neste Brain…" value={q} onChange={e => setQ(e.target.value)} onKeyDown={e => e.key === 'Enter' && search()} data-testid="ob-search" aria-label="Pesquisar neste Brain" />
        <button className="confirm-btn" onClick={search} aria-label="Pesquisar"><Icon name="search" /></button>
      </div>}
      {hits && <div className="ob-hits" data-testid="ob-hits">
        {hits.length === 0 ? <div className="st-row-desc">Nada encontrado.</div> : hits.map(h => <div key={h.type + h.id} className="ob-hit"><b>{h.type === 'prompt' ? h.code : h.type}</b> {h.snippet}</div>)}
        <button className="ob-link" onClick={() => setHits(null)}>fechar resultados</button></div>}
      <div className="ob-scrollwrap">
      <div className="ob-scroll" ref={scroller} onScroll={onScroll} data-testid="ob-scroll">
      <div className="ob-msgs" role="log" aria-live="polite">
        {msgs.length === 0 && <div className="ob-empty">Comece descrevendo a demanda. O Brain planeja, gera prompts numerados e registra decisões — não executa comandos nem altera código.</div>}
        {msgs.map((m, i) => (
          <div key={m.id} className={`ob-msg ob-${m.role}${m.status === 'error' ? ' ob-errmsg' : ''}${m.role === 'system' && /^Sessão do Brain reiniciada/.test(m.content || '') ? ' ob-sysevent' : ''}`} data-testid={`ob-msg-${m.role}`}>
            {m.role === 'assistant' ? (msgs[i - 1]?.role !== 'assistant' && <>
              <span className="ob-avatar" data-testid="ob-avatar" aria-hidden="true"><OrbitaIcon /></span>
              <div className="ob-meta"><b>Órbita Brain</b> <time data-testid="ob-date" title={[fmtFull(m.created_at), m.engine].filter(Boolean).join(' · ')}>{fmtFriendly(m.created_at)}</time></div>
            </>) : <div className="ob-meta">{m.role === 'user' ? 'Você' : 'Sistema'} · {fmtDate(m.created_at)}</div>}
            <div className={'ob-body' + (m.role === 'assistant' ? '' : ' ob-plain')} data-testid="ob-body">{m.role === 'assistant' ? <BrainMarkdown text={m.content} streaming={m.status === 'streaming'} refs={m.prompt_refs} attachments={attMap} msgId={m.id} /> : (m.attachments?.length && m.content === '(somente anexos)' ? <i className="st-row-desc">{m.attachments.length} anexo(s) enviado(s) sem texto</i> : m.content)}{m.status === 'streaming' && <span className="ob-caret" aria-hidden>▍</span>}</div>
            {m.role === 'system' && <DiagnosticButton conv={conv} content={m.content} />}
            <MessageAttachments items={m.attachments} onOpen={setViewer} />
            {STATUS_NOTE[m.status] && <div className="st-row-desc" data-testid="ob-status-note">{STATUS_NOTE[m.status]}</div>}
            {m.role === 'assistant' ? <div className="ob-actions ob-acts" data-testid="ob-acts">
              <button type="button" className="ob-act" onClick={() => copyText(m.content)} aria-label="Copiar" title="Copiar" data-testid="ob-copy"><Icon name="copy" size={14} /><span className="ob-act-t">Copiar</span></button>
              {m.content && m.status !== 'streaming' && project !== GLOBAL && <SaveAsMessage text={m.content} project={project} msgId={m.id} convId={conv?.id || ''} className="ob-act" ariaLabel="Salvar como mensagem" label={<><Icon name="bookmark" size={14} /><span className="ob-act-t">Salvar como mensagem</span></>} />}
              {m.content && m.status !== 'error' && <TtsButton id={'ob:' + m.id} text={m.content} streaming={m.status === 'streaming'} />}
              {(shownMemory(m.memory_refs).length > 0 || shownSources(m.sources).length > 0) && <span className="ob-sep" aria-hidden="true" />}
              <MemoryNote items={m.memory_refs} onConfirm={confirmMem} />
              <SourceList sources={m.sources} />
            </div> : <><MemoryNote items={m.memory_refs} onConfirm={confirmMem} /><SourceList sources={m.sources} /></>}
          </div>
        ))}
        {project !== GLOBAL && <PendingResults project={project} />}
        {project !== GLOBAL && <ReceivedResults project={project} />}
        {busy && consulta && <div className="ob-consulta" role="status" data-testid="ob-consulta"><Icon name="search" size={11} /> {consulta}…</div>}
        {busy && !consulta && !msgs.some(m => m.status === 'streaming') && <div className="ob-msg ob-assistant ob-thinking" data-testid="ob-thinking">Brain pensando…</div>}
      </div>
      </div>
      {away && <button type="button" className="ob-tobottom" onClick={() => toBottom(false)} aria-label="Ir para o final da conversa" title="Ir para o final" data-testid="ob-tobottom"><Icon name="chevron-down" size={18} /></button>}
      </div>
      {retryTarget && !busy && <div className="ob-actions"><button className="confirm-btn" onClick={() => send(retryTarget.id)} data-testid="ob-retry"><Icon name="refresh" /> Tentar de novo</button>
        {allowed.length > 1 && <span className="st-row-desc">ou escolha outro motor autorizado abaixo</span>}</div>}
      {err && <div className="st-msg err" role="alert" data-testid="ob-err">{err}</div>}
      {draft.err && <div className="st-msg err" role="alert" data-testid="ob-att-err">{draft.err}</div>}
      <div className="ob-dock">
      <div className={`ob-composer${dragOver ? ' ob-dragover' : ''}`} data-testid="ob-composer"
        onDragOver={e => { if (e.dataTransfer?.types?.includes('Files')) { e.preventDefault(); setDragOver(true) } }}
        onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget)) setDragOver(false) }}
        onDrop={e => { const fs = Array.from(e.dataTransfer?.files || []); if (fs.length) { e.preventDefault(); const au = fs.find(isAudioDrop); const rest = au ? fs.filter(f => f !== au) : fs; if (au) voice.pickFile(au); if (rest.length) draft.add(rest) } setDragOver(false) }}>
        <DraftChips draft={draft} onOpen={setViewer} />
        <VoiceStrip v={voice} />
        <div className="ob-bar">
          <AttachButtons draft={draft} disabled={!conv} onPickPrevious={() => setPicker(true)} onTranscribe={voice.openFile} onVoiceSettings={voice.toggleSettings}>
            {allowed.length > 1 && <label className="ob-menu-engine">Motor<select className="txt ob-engine" value={engine} onChange={e => setEngine(e.target.value)} aria-label="Motor" data-testid="ob-engine">
              {allowed.map(e => <option key={e.id} value={e.id}>{e.label}</option>)}</select></label>}
          </AttachButtons>
          <textarea ref={taRef} className="ob-ta" rows={1} placeholder={`Mensagem para o ${projectName || 'Brain'}`} aria-label={`Mensagem para o ${projectName || 'Brain'}`} value={text} disabled={!conv}
            enterKeyHint="enter"
            onChange={e => setText(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send() } }}
            onPaste={e => { const fs = Array.from(e.clipboardData?.files || []); if (fs.length) { e.preventDefault(); draft.add(fs) } }} data-testid="ob-input" />
          <VoiceButton v={voice} disabled={!conv} />
          {busy && <button type="button" className="ob-stop" onClick={cancel} aria-label="Cancelar resposta" title="Cancelar resposta" data-testid="ob-cancel"><Icon name="x" size={18} /></button>}
          <button type="button" className="ob-sendbtn" hidden={busy} disabled={busy || draft.uploading || (!text.trim() && !hasAtt) || !conv} onClick={() => send()}
            aria-label={draft.uploading ? 'Enviando anexos…' : 'Enviar mensagem'} title={draft.uploading ? 'Enviando anexos…' : 'Enviar (Ctrl+Enter)'} data-testid="ob-send"><Icon name="send" size={18} /></button>
        </div>
      </div>
      <div className="ob-hint st-row-desc" aria-hidden="true">{draft.uploading ? 'Enviando anexos…' : 'Ctrl+Enter envia · o Brain lê anexos, mas não executa nada'}</div>
      </div>
      {picker && <PreviousPicker project={project} onPick={draft.addReuse} onClose={() => setPicker(false)} />}
      {viewer && <AttachmentViewer att={viewer} onClose={() => setViewer(null)} onReuse={draft.addReuse}
        onSuggest={(t, a) => { setText(t); draft.addReuse(a) }} />}
    </div>
    </AttachRefCtx.Provider>
    </BrainPromptCtx.Provider>
  )
}
