// P10.1.20 (complemento) — cartão de instrução de continuidade gerada pelo Brain (bloco ```orbita-continuacao```).
// Mostra o texto e a aba técnica de destino; "Enviar para aba" / "Editar e enviar" / "Copiar". NADA é enviado sem o clique do usuário.
// O envio vai para a sessão EXISTENTE (mesma aba, mesmo Claude Code): não cria aba e não reexecuta o prompt original.
import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import Icon from '../Icon'
import { api } from '../../api'
import { useApp } from '../../context/AppContext'
import { useMsgStates } from '../../utils/msgStates'
import { copyText, oPost } from './obrainApi'
import { BrainPromptCtx, StreamCtx } from './PromptCard'
import { sendWithRetry } from './promptExec'
import { putRun, loadRuns, runsFor, useExecRuns } from './execStore'
import { publishFollowup, removeFollowup } from './followupStore'
import { parseFollowupBlock, followupView, followupActive, followupReturnText, FU_TEXT } from './followupState'

const sleep = (ms) => new Promise(r => setTimeout(r, ms))
// id da mensagem do Brain que contém o bloco (origem da instrução; entra na identidade do envio e evita duplicidade)
export const MsgIdCtx = createContext('')
// hash curto e estável do texto ORIGINAL do bloco: distingue vários cartões na mesma mensagem (a identidade não muda se o usuário editar o texto)
const tinyHash = (s) => { let h = 5381; for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0; return h.toString(16).padStart(8, '0') }

export function FollowupBlock({ code: block }) {
  const ctx = useContext(BrainPromptCtx)
  const streaming = useContext(StreamCtx)
  const msgId = useContext(MsgIdCtx)
  const { state } = useApp()
  const ms = useMsgStates()
  const snap = useExecRuns()
  const parsed = useMemo(() => parseFollowupBlock(block), [block])
  const project = ctx?.project
  const origin = msgId ? `${String(msgId).slice(0, 50)}#${tinyHash(block || '')}` : ''
  const usable = !!ctx && project !== 'global' && !!(parsed.code || parsed.runId) && !!parsed.text.trim()
  const [target, setTarget] = useState(null)       // destino real (execução, aba, sessão) devolvido pelo servidor
  const [fid, setFid] = useState(null)             // id do registro da continuação
  const [fRun, setFRun] = useState(null)           // último registro conhecido (antes de o store ter o evento)
  const [terr, setTerr] = useState('')             // por que não há destino
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [step, setStep] = useState('')
  const [edit, setEdit] = useState(null)
  const [copied, setCopied] = useState(false)
  const lock = useRef(false)                       // trava síncrona: clique duplo nunca dispara dois envios

  const lookup = useCallback(async () => {
    if (!usable || streaming) return
    const r = await oPost('followups/lookup', { project, code: parsed.code, run_id: parsed.runId, source_msg: origin })
    if (r.ok) { setTarget(r.target); setTerr(''); if (r.followup) { setFid(r.followup.id); setFRun(r.followup); putRun(project, r.followup) } }
    else { setTarget(null); setTerr(r.error || 'Não foi possível identificar a aba de destino.') }
  }, [usable, streaming, project, parsed.code, parsed.runId, origin])

  useEffect(() => { lookup(); if (usable) loadRuns(project) }, [lookup]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {      // volta à janela/reconexão: o estado real da aba pode ter mudado (fechada, reaberta, ocupada)
    const f = () => { if (document.visibilityState === 'visible' && !lock.current) lookup() }
    document.addEventListener('visibilitychange', f)
    return () => document.removeEventListener('visibilitychange', f)
  }, [lookup])

  // P10.1.46: sem `fid` (enviada por outra janela), o evento de execução já traz o registro deste cartão pela origem
  const fr = (fid ? runsFor(snap, project).find(r => r.id === fid) : origin && runsFor(snap, project).filter(r => r.kind === 'followup' && r.source_msg === origin).pop()) || fRun
  const tabKey = fr?.tab_key || target?.tab_key
  const tab = tabKey ? state.tabs?.[tabKey] : null
  const view = followupView(fr, fr ? ms.items[fr.id] : null, tab)
  const active = followupActive(view)
  const tabOpen = !!tab
  const tabClosed = !tabOpen && !!target && (target.tab?.state === 'closed' || !!state.closedTabs?.some(c => c.key === target.tab_key))
  const tabBusy = tabOpen && !!tab.busy
  const sent = !!fr && !['failed', 'cancelled'].includes(fr.state) && view !== 'sending'      // já saiu: não há "enviar de novo" aqui
  const canSend = usable && !streaming && !!target && !sent && !busy && !active && (tabOpen || tabClosed)      // P10.1.52: sessão encerrada → um toque reabre e envia
  const label = target ? `${target.code}${target.attempt > 1 ? ` · tentativa ${target.attempt}` : ''}` : (parsed.code || '…')

  const fail = async (runId, message) => {
    if (runId) await oPost('prompts/exec/fail', { run_id: runId, state: 'failed', error: message }).then(r => { if (r.run) putRun(project, r.run) }).catch(() => {})
    setErr(message)      // o texto continua no cartão (e no registro do servidor): nada se perde
  }

  // '' = reaberta (ou já aberta); senão, o motivo
  const reopen = (key) => api('/api/closed/reopen', { key }, { timeout: 45000, noRetry: true })
    .then(async rr => { const j = await rr.json().catch(() => ({})); return rr.ok && !j.error ? '' : j.error || `erro ${rr.status}` })
    .catch(() => 'tempo esgotado ou sem conexão')

  const doSend = async (text) => {
    if (lock.current || !canSend || !text.trim()) return
    lock.current = true; setBusy(true); setErr('')
    let runId = null
    try {
      setStep('Registrando a instrução…')
      const p = await oPost('followups', { project, text, code: parsed.code, run_id: parsed.runId, source_msg: origin })
      if (!p.ok) { setErr(p.error || 'Não foi possível registrar a instrução.'); return }
      const run = p.run; runId = run.id
      putRun(project, run); setFid(run.id); setFRun(run); setTarget(p.target)
      if (run.existing && !['prepared', 'opened'].includes(run.state)) return        // mesma instrução já enviada: não duplica
      const key = run.tab_key
      if (!state.tabs?.[key]) {      // `p.target` é o estado do servidor agora: "open" = outra janela já reabriu
        if (p.target.tab.state === 'missing') { await fail(runId, 'A aba de destino não existe mais neste Órbita; nada foi enviado. Use "Copiar".'); return }
        if (p.target.tab.state === 'closed') {
          setStep('Reabrindo a aba na mesma sessão…')
          const x = await reopen(key)
          if (x) { await fail(runId, `Não foi possível reabrir a aba (${x}); nada foi enviado.`); return }
        }
      }
      setStep('Confirmando a aba e a sessão de destino…')
      let o = await oPost('prompts/exec/opened', { run_id: runId, tab_key: key })
      for (let i = 0; i < 30 && !o.ok && o.code === 'tab_not_ready'; i++) { await sleep(500); o = await oPost('prompts/exec/opened', { run_id: runId, tab_key: key }) }
      if (!o.ok) { await fail(runId, o.error || 'A aba de destino não confere; nada foi enviado.'); return }
      if (o.run) putRun(project, o.run)
      setStep('Enviando…')
      const s = await sendWithRetry(key, run.text, runId)
      if (!s.ok) { await fail(runId, s.error || 'O Órbita não confirmou o recebimento da instrução.'); return }
      const done = await oPost('prompts/exec/sent', { run_id: runId, msg_id: s.msg_id })
      if (done.run) { putRun(project, done.run); setFRun(done.run) }
      setEdit(null)
    } finally { lock.current = false; setBusy(false); setStep('') }
  }

  const reopenOnly = async () => {
    if (lock.current || !target) return
    lock.current = true; setBusy(true); setErr(''); setStep('Reabrindo a aba na mesma sessão…')
    try {
      const x = await reopen(target.tab_key)
      if (x) setErr(`Não foi possível reabrir a aba: ${x}.`)
      else await lookup()
    } finally { lock.current = false; setBusy(false); setStep('') }
  }

  const copy = async () => { await copyText(edit ?? parsed.text); setCopied(true); setTimeout(() => setCopied(false), 1500) }
  const shown = parsed.text
  const failed = view === 'failed' || view === 'cancelled'

  // P10.1.46: o cartão publica o próprio estado para a faixa "Pendentes"
  const sendRef = useRef(null)
  sendRef.current = () => doSend(edit ?? shown)
  const send = useCallback(() => sendRef.current(), [])
  const pubKey = usable && !streaming && origin ? origin : ''
  useEffect(() => {
    if (pubKey) publishFollowup({ key: pubKey, project, code: parsed.code || target?.code || '', text: edit ?? shown, send,
      hasTarget: !!target, unsent: !busy && (!fr || ['failed', 'cancelled'].includes(fr.state)), sessionOpen: tabOpen, sessionClosed: tabClosed, tabBusy, failed })
  })
  useEffect(() => () => removeFollowup(pubKey), [pubKey])

  if (!usable && !streaming) {
    return <div className="ob-pcard ob-fucard" data-testid="ob-fu-unusable"><div className="ob-pcard-head"><span className="ob-pcard-title ob-grow">Instrução de continuidade</span></div>
      <pre className="ob-pcard-body">{shown || block}</pre>
      <div className="st-row-desc">{project === 'global' ? 'O Brain global não tem abas técnicas.' : 'O Brain não indicou o prompt de destino; copie o texto e envie manualmente.'}</div>
      <div className="ob-actions"><button className="confirm-btn" onClick={copy} data-testid="ob-fu-copy"><Icon name="copy" size={14} /> {copied ? 'Copiado' : 'Copiar'}</button></div></div>
  }

  return (
    <div className="ob-pcard ob-fucard" data-testid="ob-fu" data-origin={origin} data-code={parsed.code || ''} data-view={view || (busy ? 'sending' : 'draft')}>
      <div className="ob-pcard-head">
        <span className="ob-pcard-id" data-testid="ob-fu-id">{label}</span>
        <span className="ob-pcard-title ob-grow">Instrução de continuidade para a aba {parsed.code || target?.code}</span>
        <span className={'ob-badge ' + (failed ? 'ob-err' : view === 'answered' ? 'ob-ok' : active ? 'ob-warn' : 'ob-muted')} role="status" aria-live="polite" data-testid="ob-fu-state">
          {streaming ? 'recebendo…' : busy ? (step || 'Enviando…') : view ? FU_TEXT[view] : 'Não enviada'}</span>
      </div>
      {edit !== null
        ? <textarea className="txt ob-exec-ta" rows={10} value={edit} onChange={e => setEdit(e.target.value)} spellCheck={false} aria-label="Instrução (editável)" data-testid="ob-fu-edit-ta" />
        : <pre className="ob-pcard-body" data-testid="ob-fu-body">{shown}</pre>}
      {target && <dl className="ob-facts ob-fu-dest" data-testid="ob-fu-dest">
        <dt>Destino</dt><dd>Aba técnica <b>{target.code}</b> (execução {target.run_id.slice(-6)}){target.claude_session_id ? <> · sessão <code>{String(target.claude_session_id).slice(0, 8)}</code></> : null}</dd>
        <dt>Aba</dt><dd data-testid="ob-fu-tab">{tabOpen ? (tabBusy ? 'Aberta — executando agora' : 'Aberta') : tabClosed ? 'Fechada (pode ser reaberta na mesma sessão)' : 'Não encontrada neste Órbita'}</dd>
      </dl>}
      {terr && <div className="st-msg err" role="alert" data-testid="ob-fu-noerr">{terr}</div>}
      {tabBusy && !sent && <div className="st-msg" role="status" data-testid="ob-fu-busy">A aba está executando. Se você enviar agora, a instrução entra na fila da própria aba e só é processada quando a execução atual terminar; nada é interrompido. Você decide quando enviar.</div>}
      {tabClosed && !sent && <div className="st-row-desc" data-testid="ob-fu-closed">Sessão encerrada. Enviar reabre a mesma sessão do Claude Code (com o contexto) e entrega a instrução.</div>}
      {!!target && !tabOpen && !tabClosed && !sent && <div className="st-msg err" role="alert" data-testid="ob-fu-missing">A aba de destino não existe mais neste Órbita. Use «Copiar».</div>}
      {err && <div className="st-msg err" role="alert" data-testid="ob-fu-err">{err} O texto foi preservado.</div>}
      {fr && sent && <div className="st-row-desc" data-testid="ob-fu-return">{followupReturnText(fr) || 'A resposta do agente voltará ao Brain quando terminar.'}</div>}
      <div className="ob-actions ob-pcard-actions">
        {edit !== null
          ? <>
            <button className="confirm-btn ob-primary" disabled={!canSend || !edit.trim()} onClick={() => doSend(edit)} data-testid="ob-fu-send-edited"><Icon name="play" size={14} /> Enviar versão editada</button>
            <button className="confirm-btn" onClick={() => setEdit(null)} data-testid="ob-fu-edit-cancel">Cancelar edição</button></>
          : <>
            <button className="confirm-btn ob-primary" disabled={!canSend} onClick={() => doSend(shown)} data-testid="ob-fu-send">
              <Icon name="play" size={14} /> {tabClosed ? 'Reabrir aba e enviar' : failed ? 'Tentar enviar de novo' : tabBusy ? 'Enviar mesmo assim (entra na fila)' : 'Enviar para aba'}</button>
            <button className="confirm-btn" disabled={!canSend} onClick={() => setEdit(shown)} data-testid="ob-fu-edit"><Icon name="edit" size={14} /> Editar e enviar</button></>}
        <button className="confirm-btn" onClick={copy} data-testid="ob-fu-copy"><Icon name="copy" size={14} /> {copied ? 'Copiado' : 'Copiar'}</button>
        {tabClosed && !sent && edit === null && <button className="confirm-btn" disabled={busy} onClick={reopenOnly} data-testid="ob-fu-reopen">Só reabrir a aba</button>}
      </div>
    </div>
  )
}
