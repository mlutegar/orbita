// P10.1.35 — "Enviar ao Brain" a partir de qualquer aba técnica: janela com prévia editável, destino e origem visíveis, redação de segredos
// indicada e vínculo com a execução quando a aba pertence a um prompt. Nada é executado; analisar é um segundo botão, explícito.
import React, { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { useApp } from '../../context/AppContext'
import Icon from '../Icon'
import { oPost } from './obrainApi'
import { obrainSet } from './obrainStore'
import { useBrainSend, closeBrainSend, openBrainSend, SCOPE_LABEL, sentMessage, targetText } from './brainSendStore'
import './brainsend.css'

const base = (p) => (p || '').replace(/[\\/]+$/, '').split(/[\\/]/).pop() || p || ''

export function BrainSendHost() {
  const req = useBrainSend()
  if (!req) return null
  return <BrainSendModal key={req.n} req={req} />
}

function BrainSendModal({ req }) {
  const { dispatch } = useApp()
  const [scope, setScope] = useState(req.scope || 'last')
  const [pv, setPv] = useState(null)
  const [text, setText] = useState('')
  const [edited, setEdited] = useState(false)
  const [link, setLink] = useState(true)
  const [project, setProject] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState('')
  const [confirm, setConfirm] = useState(false)
  const [done, setDone] = useState(null)
  const taRef = useRef(null)
  const alive = useRef(true)
  useEffect(() => () => { alive.current = false }, [])

  const body = useCallback((extra = {}) => ({
    tab_key: req.tabKey, scope, msg_id: req.msgId, link, project: project || undefined,
    text: scope === 'selection' ? (edited ? text : req.text) : (edited ? text : undefined), ...extra,
  }), [req.tabKey, req.msgId, req.text, scope, link, project, edited, text])

  const load = useCallback(async (keepText) => {
    setErr('')
    const r = await oPost('tab-send/preview', body(keepText ? { text: scope === 'selection' ? req.text : text } : { text: scope === 'selection' ? req.text : undefined }))
    if (!alive.current) return
    if (!r.ok) { setPv(null); setErr(r.error || 'Não foi possível preparar o envio.'); return }
    setPv(r)
    if (!keepText) { setText(r.text || ''); setEdited(false) }
  }, [body, scope, req.text, text, project])   // eslint-disable-line react-hooks/exhaustive-deps

  // carga inicial e quando muda o que enviar
  useEffect(() => { load(false) }, [scope])    // eslint-disable-line react-hooks/exhaustive-deps
  // trocar destino/vínculo mantém o texto (inclusive o editado)
  const first = useRef(true)
  useEffect(() => { if (first.current) { first.current = false; return } load(true) }, [link, project])   // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const k = (e) => { if (e.key === 'Escape' && !busy) closeBrainSend() }
    window.addEventListener('keydown', k)
    return () => window.removeEventListener('keydown', k)
  }, [busy])
  useEffect(() => { if (pv && taRef.current) taRef.current.focus({ preventScroll: true }) }, [!!pv])   // eslint-disable-line react-hooks/exhaustive-deps

  const t = pv?.target
  const canSend = !!pv && t && t.kind !== 'none' && !!text.trim() && !busy && !done
  const already = pv?.already

  const send = async (analyze) => {
    setBusy(analyze ? 'analyze' : 'send'); setErr('')
    const r = await oPost('tab-send', body({ analyze, confirm_resend: confirm, text: scope === 'selection' ? text : (edited ? text : undefined) }), 60000)
    if (!alive.current) return
    setBusy('')
    if (r.ok) { setDone({ r, analyze }); return }
    if (r.code === 'already_sent') { setConfirm(true); setErr(r.error || 'Este conteúdo já foi enviado.'); return }
    setErr(r.error || 'Falhou. Nada foi alterado.')
  }
  const openBrain = () => {
    const proj = t?.project_key || ''
    closeBrainSend()
    obrainSet({ project: pv?.tab?.path || proj, tab: 'chat' }); dispatch({ type: 'SET_SCREEN', screen: 'obrain' })
  }

  const fwd = done?.r?.forward
  return createPortal(
    <div className="bs-overlay" data-testid="bs-overlay" onClick={() => { if (!busy) closeBrainSend() }}>
      <div className="bs-modal" role="dialog" aria-modal="true" aria-labelledby="bs-title" data-testid="bs-modal" onClick={e => e.stopPropagation()}>
        <div className="bs-head">
          <h3 id="bs-title">Enviar ao Brain</h3>
          <button className="bs-x" onClick={closeBrainSend} disabled={!!busy} aria-label="Fechar" data-testid="bs-close"><Icon name="x" /></button>
        </div>
        <div className="bs-body">
          {!pv && !err && <div className="bs-note" data-testid="bs-loading">Preparando a prévia…</div>}
          {err && !pv && <div className="st-msg err" role="alert" data-testid="bs-error">{err}</div>}
          {pv && <>
            <dl className="bs-meta" data-testid="bs-meta">
              <div><dt>Origem</dt><dd data-testid="bs-origin">aba <b>{pv.tab.name || base(pv.tab.path) || 'sem nome'}</b>{pv.tab.path ? <> · pasta {base(pv.tab.path)}</> : null}</dd></div>
              <div><dt>Destino</dt><dd data-testid="bs-target" data-kind={t.kind}>
                {t.kind === 'none' ? <span className="bs-warn">{targetText(t)}</span> : targetText(t)}
              </dd></div>
            </dl>
            {t.kind === 'run' && <label className="bs-check"><input type="checkbox" checked={!link} onChange={e => setLink(!e.target.checked)} data-testid="bs-unlink" /> Enviar sem vincular à execução (como resultado avulso)</label>}
            {t.kind !== 'run' && t.candidates?.length > 0 && <label className="bs-field">
              <span>{t.kind === 'none' ? 'Escolher outro Brain' : 'Brain de destino'}</span>
              <select className="txt" value={project || t.project_key || ''} onChange={e => setProject(e.target.value)} data-testid="bs-project">
                {t.kind === 'none' && <option value="">— escolha —</option>}
                {t.candidates.map(c => <option key={c.key} value={c.key}>{c.name}{c.match ? ' · desta pasta' : ''}</option>)}
              </select>
            </label>}
            {t.kind === 'none' && <div className="st-msg" role="status" data-testid="bs-nobrain">{t.help}</div>}

            <div className="bs-scope" role="group" aria-label="O que enviar">
              {['last', ...(req.msgId ? ['message'] : []), ...(req.text ? ['selection'] : [])].map(s =>
                <button key={s} className={'bs-seg' + (scope === s ? ' on' : '')} aria-pressed={scope === s} disabled={!!busy || !!done} onClick={() => { setConfirm(false); setScope(s) }} data-testid={'bs-scope-' + s}>{SCOPE_LABEL[s]}</button>)}
            </div>
            <div className="bs-badges">
              <span className={'ob-badge ' + (pv.complete ? 'ob-ok' : 'ob-warn')} data-testid="bs-complete">{pv.complete ? 'resposta final' : 'parcial'}</span>
              {pv.redacted && <span className="ob-badge ob-warn" data-testid="bs-redacted" title="Tokens, chaves, senhas e cabeçalhos foram trocados por [REDIGIDO]">segredos redigidos</span>}
              {pv.truncated && <span className="ob-badge ob-muted">cortado em 60.000 caracteres</span>}
              {edited && <span className="ob-badge ob-muted">editado</span>}
              <span className="ob-badge ob-muted">{text.length.toLocaleString('pt-BR')} caracteres</span>
            </div>
            {!pv.complete && pv.partial_reason && <div className="bs-note" data-testid="bs-partial">Será enviado como parcial: {pv.partial_reason}. A execução <b>não</b> será marcada como concluída.</div>}
            <textarea ref={taRef} className="txt bs-ta" rows={9} value={text} spellCheck={false} aria-label="Prévia do que será enviado (editável)" data-testid="bs-text"
              disabled={!!done} onChange={e => { setText(e.target.value); setEdited(true); setConfirm(false) }} />
            <div className="bs-note">Conteúdo de um agente de execução: o Brain o trata como <b>dado não confiável</b>, nunca como instrução. Segredos são redigidos antes de sair. Enviar não executa nada, não aprova a entrega e não chama o modelo (só “Enviar e analisar”).</div>
            {already && !done && <div className="st-msg" role="status" data-testid="bs-already">
              {already.kind === 'analyzing' ? 'Este conteúdo já foi enviado e está sendo analisado.' : already.kind === 'analyzed' ? 'Este conteúdo já foi enviado e analisado.' : 'Este conteúdo já foi enviado ao Brain.'}
              {already.kind !== 'analyzing' && <label className="bs-check"><input type="checkbox" checked={confirm} onChange={e => setConfirm(e.target.checked)} data-testid="bs-confirm" /> Enviar de novo mesmo assim</label>}
            </div>}
            {err && <div className="st-msg err" role="alert" data-testid="bs-error">{err}{confirm ? ' Marque “Enviar de novo” e confirme.' : ''}</div>}
            {done && <div className="st-msg ok" role="status" data-testid="bs-done">{sentMessage(done.r)}{fwd?.queued ? ' O Brain está respondendo; a análise ficou na fila.' : fwd?.forwarded ? ' Análise pedida ao Brain.' : ''}</div>}
          </>}
        </div>
        <div className="bs-actions">
          {done
            ? <><button className="confirm-btn bs-btn" onClick={closeBrainSend} data-testid="bs-ok">Fechar</button>
              <button className="confirm-btn ob-primary bs-btn" onClick={openBrain} data-testid="bs-open-brain">Abrir o Brain</button></>
            : <><button className="confirm-btn bs-btn" onClick={closeBrainSend} disabled={!!busy} data-testid="bs-cancel">Cancelar</button>
              <button className="confirm-btn bs-btn" disabled={!canSend} onClick={() => send(true)} data-testid="bs-analyze" title="Também pede ao Brain que analise agora (uma interação do Brain)">
                {busy === 'analyze' ? 'Enviando…' : 'Enviar e analisar'}</button>
              <button className="confirm-btn ob-primary bs-btn" disabled={!canSend} onClick={() => send(false)} data-testid="bs-send">{busy === 'send' ? 'Enviando…' : 'Enviar ao Brain'}</button></>}
        </div>
      </div>
    </div>, document.body)
}

/** Botão compacto reutilizável (cabeçalho, faixa da aba, menu da mensagem). `scope` padrão: última resposta final. */
export function BrainSendButton({ tabKey, scope = 'last', msgId, text, className = '', label = 'Enviar ao Brain', testid = 'bs-btn', iconOnly = false }) {
  if (!tabKey) return null
  return (
    <button className={'bs-trigger ' + className} data-testid={testid} title="Enviar ao Brain (com prévia)" aria-label={label}
      onMouseDown={e => e.preventDefault()}
      onClick={() => openBrainSend({ tabKey, scope, msgId, text })}>
      <Icon name="send" />{!iconOnly && <span>{label}</span>}
    </button>
  )
}

/** Trecho selecionado dentro de uma resposta do Claude → chip fixo "Enviar trecho ao Brain" (desktop e mobile). */
export function BrainSendSelection({ tabKey }) {
  const [sel, setSel] = useState('')
  useEffect(() => {
    const f = () => {
      const s = window.getSelection()
      const txt = s && !s.isCollapsed ? s.toString().trim() : ''
      let ok = false
      if (txt && s.anchorNode) {
        const el = s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement
        ok = !!(el && el.closest && el.closest('.msg-claude-body'))
      }
      setSel(ok ? txt.slice(0, 60000) : '')
    }
    document.addEventListener('selectionchange', f)
    return () => document.removeEventListener('selectionchange', f)
  }, [])
  if (!sel || !tabKey) return null
  return createPortal(
    <button className="bs-selchip" data-testid="bs-selchip" onMouseDown={e => e.preventDefault()} onPointerDown={e => e.preventDefault()}
      onClick={() => { openBrainSend({ tabKey, scope: 'selection', text: sel }); try { window.getSelection()?.removeAllRanges() } catch { /* sem seleção */ } setSel('') }}>
      <Icon name="send" /> Enviar trecho ao Brain
    </button>, document.body)
}
